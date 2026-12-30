import csv
from datetime import datetime, time, timedelta
import logging
import secrets
from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.db import IntegrityError, transaction
from django.http import HttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from rest_framework import generics, status
from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import api_view
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import (
    Acknowledgment,
    Comment,
    Incident,
    Measurement,
    MeasurementSource,
    Refrigerator,
    Reglages,
    RoleChoices,
    Sensor,
)
from .ml_service import predict_temperature_15m
from .serializers import (
    AcknowledgmentCreateSerializer,
    AcknowledgmentSerializer,
    ArchivedIncidentSerializer,
    CommentCreateSerializer,
    CommentSerializer,
    DHT11serialize,
    IncidentDetailSerializer,
    LoginSerializer,
    MeasurementHistorySerializer,
    OpenIncidentSummarySerializer,
    RefrigeratorSummarySerializer,
)
from .services import (
    InactiveEntityError,
    SIMULATION_TICK_SECONDS,
    SensorNotFoundError,
    get_effective_sensor_period_seconds,
    ingest_measurement,
    trigger_simulation_tick,
)
from .ml_service import clear_c1_model_cache

logger = logging.getLogger(__name__)
DEFAULT_DASHBOARD_LIMIT = 100
MAX_MEASUREMENTS_LIMIT = 5000

RANGE_DELTAS = {
    "1h": timedelta(hours=1),
    "6h": timedelta(hours=6),
    "24h": timedelta(hours=24),
    "7d": timedelta(days=7),
    "30d": timedelta(days=30),
}


def _active_source():
    reglages = Reglages.get_solo()
    return (
        MeasurementSource.SIMULATION
        if reglages.mode_simulation
        else MeasurementSource.REAL
    )


def _parse_datetime_param(raw_value, param_name, *, end_of_day=False):
    dt = parse_datetime(raw_value)
    if dt is None:
        parsed_date = parse_date(raw_value)
        if parsed_date is not None:
            dt = datetime.combine(
                parsed_date,
                time.max if end_of_day else time.min,
            )
    if dt is None:
        raise ValidationError(
            {
                param_name: (
                    f"Format de date invalide pour '{param_name}'. "
                    "Utilisez ISO 8601 (ex: 2026-11-12T09:00:00Z) ou YYYY-MM-DD."
                )
            }
        )
    if timezone.is_naive(dt):
        dt = timezone.make_aware(dt, timezone.get_current_timezone())
    return dt


def _resolve_refrigerator(code, *, fallback_to_default=False):
    if code is not None:
        code = code.strip()
        if not code:
            raise ValidationError({"refrigerator": "Le code du réfrigérateur ne peut pas être vide."})
        refrigerator = Refrigerator.objects.filter(code=code).first()
        if refrigerator is None:
            raise ValidationError(
                {"refrigerator": f"Réfrigérateur '{code}' introuvable."}
            )
        return refrigerator

    if not fallback_to_default:
        return None

    return (
        Refrigerator.objects.filter(is_active=True).order_by("id").first()
        or Refrigerator.objects.order_by("id").first()
    )


def _filter_measurements(request, *, default_range="all"):
    refrigerator_code = request.query_params.get("refrigerator")
    refrigerator = _resolve_refrigerator(refrigerator_code, fallback_to_default=False)

    range_param = request.query_params.get("range")
    start_raw = request.query_params.get("start")
    end_raw = request.query_params.get("end")
    order_param = (request.query_params.get("order") or "asc").lower()

    if order_param not in ("asc", "desc"):
        raise ValidationError({"order": "Valeurs autorisées : asc, desc."})

    if range_param is not None:
        range_param = range_param.strip().lower()
        if range_param not in (*RANGE_DELTAS.keys(), "all"):
            raise ValidationError(
                {"range": "Valeurs autorisées : 1h, 6h, 24h, 7d, 30d, all."}
            )
    else:
        range_param = default_range

    start_dt = (
        _parse_datetime_param(start_raw.strip(), "start", end_of_day=False)
        if start_raw
        else None
    )
    end_dt = (
        _parse_datetime_param(end_raw.strip(), "end", end_of_day=True)
        if end_raw
        else None
    )

    if start_dt and end_dt and start_dt > end_dt:
        raise ValidationError(
            {"start": "La date de début doit être antérieure ou égale à la date de fin."}
        )

    source_param = (request.query_params.get("source") or "").strip().upper()
    if source_param in (MeasurementSource.REAL, MeasurementSource.SIMULATION):
        active_src = source_param
    elif source_param == "ALL":
        active_src = None
    else:
        active_src = _active_source()

    queryset = Measurement.objects.select_related("refrigerator", "sensor")
    if active_src is not None:
        queryset = queryset.filter(source=active_src)
    if refrigerator is not None:
        queryset = queryset.filter(refrigerator=refrigerator)

    if start_dt or end_dt:
        if start_dt:
            queryset = queryset.filter(recorded_at__gte=start_dt)
        if end_dt:
            queryset = queryset.filter(recorded_at__lte=end_dt)
    elif range_param != "all":
        since = timezone.now() - RANGE_DELTAS[range_param]
        queryset = queryset.filter(recorded_at__gte=since)

    if order_param == "desc":
        queryset = queryset.order_by("-recorded_at", "-id")
    else:
        queryset = queryset.order_by("recorded_at", "id")

    return queryset, refrigerator, range_param, order_param


def _parse_limit_param(request, default_limit=None):
    raw_limit = request.query_params.get("limit")
    if raw_limit is None:
        return default_limit
    try:
        limit = int(raw_limit)
    except ValueError as exc:
        raise ValidationError({"limit": "Le paramètre 'limit' doit être un entier positif."}) from exc
    if limit <= 0 or limit > MAX_MEASUREMENTS_LIMIT:
        raise ValidationError(
            {"limit": f"Le paramètre 'limit' doit être compris entre 1 et {MAX_MEASUREMENTS_LIMIT}."}
        )
    return limit


def _build_chart_payload(measurements, refrigerator, range_value):
    return {
        "range": range_value,
        "min_temp": refrigerator.min_temp if refrigerator else None,
        "max_temp": refrigerator.max_temp if refrigerator else None,
        "timestamps": [m.recorded_at.isoformat() for m in measurements],
        "temperatures": [m.temperature for m in measurements],
        "humidities": [m.humidity for m in measurements],
    }


def _sanitize_csv_text(value):
    text = "" if value is None else str(value)
    if text.startswith(("=", "+", "-", "@")):
        return f"'{text}"
    return text


@api_view(["GET"])
def Dlist(request):
    all_data = Measurement.objects.all().order_by("id")
    data = DHT11serialize(all_data, many=True).data
    return Response({"data": data})


def _require_sensor_api_key(request):
    """Vérifie X-API-Key contre settings.SENSOR_API_KEY en temps constant."""
    configured_key = (getattr(settings, "SENSOR_API_KEY", "") or "").strip()
    provided_key = (request.headers.get("X-API-Key") or "").strip()
    if not configured_key or not provided_key or not secrets.compare_digest(
        provided_key, configured_key
    ):
        return Response(
            {"detail": "Clé API capteur manquante ou invalide."},
            status=status.HTTP_401_UNAUTHORIZED,
        )
    return None


class Dhtviews(generics.CreateAPIView):
    queryset = Measurement.objects.all()
    serializer_class = DHT11serialize
    authentication_classes = []
    permission_classes = [AllowAny]

    def create(self, request, *args, **kwargs):
        if not settings.DEBUG:
            auth_error = _require_sensor_api_key(request)
            if auth_error is not None:
                return auth_error
        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        try:
            instance = ingest_measurement(
                temperature=serializer.validated_data["temperature"],
                humidity=serializer.validated_data["humidity"],
                device_uid=serializer.validated_data.get("device_uid"),
                allow_default_device=True,
            )
        except SensorNotFoundError as exc:
            raise NotFound(detail=str(exc)) from exc
        except InactiveEntityError as exc:
            raise ValidationError({exc.field: exc.message}) from exc

        serializer.instance = instance


class ReleveCreateAPIView(APIView):
    """Endpoint capteur protégé par clé API HTTP (X-API-Key) avec retour de période."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        auth_error = _require_sensor_api_key(request)
        if auth_error is not None:
            return auth_error

        if not isinstance(request.data, dict):
            raise ValidationError({"detail": "Le corps JSON doit être un objet."})
        if "temperature" not in request.data:
            raise ValidationError({"temperature": "Ce champ est obligatoire."})
        if "humidity" not in request.data:
            raise ValidationError({"humidity": "Ce champ est obligatoire."})

        device_uid = request.data.get("device_uid")
        try:
            instance = ingest_measurement(
                temperature=request.data.get("temperature"),
                humidity=request.data.get("humidity"),
                device_uid=device_uid,
                allow_default_device=True,
                source=MeasurementSource.REAL,
            )
        except SensorNotFoundError as exc:
            raise NotFound(detail=str(exc)) from exc
        except InactiveEntityError as exc:
            raise ValidationError({exc.field: exc.message}) from exc

        period_seconds = get_effective_sensor_period_seconds()
        return Response(
            {
                "id": instance.id,
                "refrigerator_code": instance.refrigerator.code,
                "sensor_uid": instance.sensor.device_uid if instance.sensor else None,
                "temperature": instance.temperature,
                "humidity": instance.humidity,
                "source": instance.source,
                "recorded_at": instance.recorded_at.isoformat(),
                "periode": period_seconds,
                "period_seconds": period_seconds,
            },
            status=status.HTTP_201_CREATED,
        )


class SimulationTickAPIView(APIView):
    """Déclenche un pas de simulation serveur (anti-doublon 20 s) lorsque mode_simulation=True."""

    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        code = request.data.get("refrigerator") if isinstance(request.data, dict) else None
        refrigerator = _resolve_refrigerator(code, fallback_to_default=True)
        result = trigger_simulation_tick(refrigerator=refrigerator)
        return Response(result, status=status.HTTP_200_OK)


class DashboardAPIView(APIView):
    """Synthèse temps réel du dashboard pour un réfrigérateur."""

    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        reglages = Reglages.get_solo()
        active_source = (
            MeasurementSource.SIMULATION
            if reglages.mode_simulation
            else MeasurementSource.REAL
        )
        sensor_period = get_effective_sensor_period_seconds()

        refrigerators_qs = Refrigerator.objects.filter(is_active=True).order_by("id")
        refrigerators_data = RefrigeratorSummarySerializer(refrigerators_qs, many=True).data

        selected_code = request.query_params.get("refrigerator")
        refrigerator = _resolve_refrigerator(selected_code, fallback_to_default=True)

        range_param = (request.query_params.get("range") or "all").strip().lower()
        if range_param not in (*RANGE_DELTAS.keys(), "all"):
            raise ValidationError(
                {"range": "Valeurs autorisées : 1h, 6h, 24h, 7d, 30d, all."}
            )
        limit = _parse_limit_param(request, default_limit=DEFAULT_DASHBOARD_LIMIT)

        if refrigerator is None:
            return Response(
                {
                    "refrigerator": None,
                    "refrigerators": refrigerators_data,
                    "latest_measurement": None,
                    "status": "NO_DATA",
                    "open_incident": None,
                    "chart": _build_chart_payload([], None, range_param),
                    "recent_measurements": [],
                    "prediction_15m": None,
                    "prediction_15m_status": "UNAVAILABLE",
                    "mode_simulation": reglages.mode_simulation,
                    "active_source": active_source,
                    "sensor_period_seconds": sensor_period,
                    "simulation_interval_seconds": SIMULATION_TICK_SECONDS,
                    "is_offline": False,
                    "seconds_since_last": None,
                }
            )

        latest = (
            Measurement.objects.filter(refrigerator=refrigerator, source=active_source)
            .select_related("refrigerator", "sensor")
            .order_by("-recorded_at", "-id")
            .first()
        )
        open_incident = (
            Incident.objects.filter(
                refrigerator=refrigerator,
                source=active_source,
                status=Incident.Status.OPEN,
            )
            .prefetch_related("acknowledgments__user", "comments__user__groups")
            .first()
        )

        latest_data = None
        seconds_since_last = None
        is_offline = False
        if latest is not None:
            seconds_since_last = max(
                0, int((timezone.now() - latest.recorded_at).total_seconds())
            )
            offline_threshold = (
                2 * SIMULATION_TICK_SECONDS
                if active_source == MeasurementSource.SIMULATION
                else 2 * sensor_period
            )
            is_offline = seconds_since_last > offline_threshold
            latest_data = {
                **MeasurementHistorySerializer(latest).data,
                "in_range": refrigerator.min_temp <= latest.temperature <= refrigerator.max_temp,
                "seconds_since_last": seconds_since_last,
            }

        if open_incident is not None:
            dashboard_status = "ALERT"
        elif latest_data is not None:
            dashboard_status = "NORMAL" if latest_data["in_range"] else "ALERT"
        else:
            dashboard_status = "NO_DATA"

        series_qs = Measurement.objects.filter(
            refrigerator=refrigerator, source=active_source
        ).select_related("refrigerator", "sensor")
        if range_param != "all":
            series_qs = series_qs.filter(
                recorded_at__gte=timezone.now() - RANGE_DELTAS[range_param]
            )

        recent_desc = list(series_qs.order_by("-recorded_at", "-id")[:limit])
        chart_measurements = list(reversed(recent_desc))

        prediction_15m = predict_temperature_15m(refrigerator, source=active_source)
        if prediction_15m is None:
            prediction_status = "UNAVAILABLE"
        elif refrigerator.min_temp <= prediction_15m <= refrigerator.max_temp:
            prediction_status = "IN_RANGE"
        else:
            prediction_status = "OUT_OF_RANGE"

        return Response(
            {
                "refrigerator": RefrigeratorSummarySerializer(refrigerator).data,
                "refrigerators": refrigerators_data,
                "latest_measurement": latest_data,
                "status": dashboard_status,
                "open_incident": (
                    OpenIncidentSummarySerializer(open_incident).data
                    if open_incident is not None
                    else None
                ),
                "chart": _build_chart_payload(chart_measurements, refrigerator, range_param),
                "recent_measurements": MeasurementHistorySerializer(
                    recent_desc, many=True
                ).data,
                "prediction_15m": prediction_15m,
                "prediction_15m_status": prediction_status,
                "mode_simulation": reglages.mode_simulation,
                "active_source": active_source,
                "sensor_period_seconds": sensor_period,
                "simulation_interval_seconds": SIMULATION_TICK_SECONDS,
                "is_offline": is_offline,
                "seconds_since_last": seconds_since_last,
            }
        )


class MeasurementListAPIView(APIView):
    """Historique filtrable des mesures adapté aux tableaux et graphiques ECharts."""

    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        queryset, refrigerator, range_param, order_param = _filter_measurements(
            request, default_range="all"
        )
        limit = _parse_limit_param(request, default_limit=None)

        if limit is not None:
            if order_param == "asc":
                latest_subset = list(queryset.order_by("-recorded_at", "-id")[:limit])
                measurements = list(reversed(latest_subset))
            else:
                measurements = list(queryset[:limit])
        else:
            measurements = list(queryset)

        chart_measurements = (
            list(reversed(measurements)) if order_param == "desc" else measurements
        )

        return Response(
            {
                "count": len(measurements),
                "refrigerator": (
                    RefrigeratorSummarySerializer(refrigerator).data
                    if refrigerator is not None
                    else None
                ),
                "chart": _build_chart_payload(chart_measurements, refrigerator, range_param),
                "results": MeasurementHistorySerializer(measurements, many=True).data,
            }
        )


class MeasurementExportCSVView(APIView):
    """Export CSV des mesures filtrées selon les mêmes critères que l'historique."""

    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        queryset, refrigerator, _, _ = _filter_measurements(request, default_range="all")
        limit = _parse_limit_param(request, default_limit=None)
        if limit is not None:
            queryset = queryset[:limit]

        filename_suffix = refrigerator.code if refrigerator is not None else "all"
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = (
            f'attachment; filename="measurements_{filename_suffix}.csv"'
        )
        response.write("\ufeff")

        writer = csv.writer(response)
        writer.writerow(
            [
                "id",
                "refrigerator_code",
                "refrigerator_name",
                "sensor_uid",
                "temperature",
                "humidity",
                "recorded_at",
            ]
        )
        for m in queryset.iterator():
            writer.writerow(
                [
                    m.id,
                    _sanitize_csv_text(m.refrigerator.code),
                    _sanitize_csv_text(m.refrigerator.name),
                    _sanitize_csv_text(m.sensor.device_uid if m.sensor else ""),
                    m.temperature,
                    m.humidity,
                    m.recorded_at.isoformat(),
                ]
            )
        return response


def _resolve_user_role(user):
    group_names = set(user.groups.values_list("name", flat=True))
    for role in (RoleChoices.CEO, RoleChoices.MANAGER, RoleChoices.TECHNICIAN):
        if role in group_names:
            return role
    return RoleChoices.TECHNICIAN


def _resolve_user_initial(user):
    source = (getattr(user, "first_name", "") or getattr(user, "username", "") or "?").strip()
    return source[0].upper() if source else "?"


class LoginAPIView(APIView):
    """Authentifie un opérateur via la session Django standard."""

    authentication_classes = [SessionAuthentication]
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = authenticate(
            request,
            username=serializer.validated_data["username"],
            password=serializer.validated_data["password"],
        )
        if user is None or not user.is_active:
            return Response(
                {"detail": "Identifiant ou mot de passe invalide."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        login(request, user)
        return Response(
            {
                "authenticated": True,
                "username": user.username,
                "role": _resolve_user_role(user),
                "initial": _resolve_user_initial(user),
            },
            status=status.HTTP_200_OK,
        )


class LogoutAPIView(APIView):
    """Déconnecte la session Django active."""

    authentication_classes = [SessionAuthentication]
    permission_classes = [AllowAny]

    def post(self, request):
        logout(request)
        return Response(
            {"authenticated": False, "detail": "Déconnexion réussie."},
            status=status.HTTP_200_OK,
        )


class CurrentUserAPIView(APIView):
    """Retourne l'état d'authentification de la session courante."""

    authentication_classes = [SessionAuthentication]
    permission_classes = [AllowAny]

    def get(self, request):
        if not request.user.is_authenticated:
            return Response(
                {"authenticated": False, "username": None, "role": None, "initial": None}
            )
        return Response(
            {
                "authenticated": True,
                "username": request.user.username,
                "role": _resolve_user_role(request.user),
                "initial": _resolve_user_initial(request.user),
            }
        )


class IncidentAckAPIView(APIView):
    """Enregistre un ACK opérateur sur un incident OPEN sans le fermer."""

    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        incident = Incident.objects.filter(pk=pk).first()
        if incident is None:
            raise NotFound(detail="Incident introuvable.")
        if incident.status != Incident.Status.OPEN:
            raise ValidationError(
                {"status": "Seul un incident OPEN peut être acquitté."}
            )

        serializer = AcknowledgmentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        role = _resolve_user_role(request.user)
        if Acknowledgment.objects.filter(incident=incident, role_at_ack=role).exists():
            raise ValidationError(
                {"role": f"Le rôle {role} a déjà acquitté cet incident."}
            )

        try:
            with transaction.atomic():
                ack = Acknowledgment.objects.create(
                    incident=incident,
                    user=request.user,
                    role_at_ack=role,
                    note=serializer.validated_data["note"],
                )
                Incident.objects.filter(pk=incident.pk, is_acknowledged=False).update(
                    is_acknowledged=True
                )
        except IntegrityError as exc:
            raise ValidationError(
                {"role": f"Le rôle {role} a déjà acquitté cet incident."}
            ) from exc

        incident.refresh_from_db()
        return Response(
            {
                **AcknowledgmentSerializer(ack).data,
                "incident_status": incident.status,
                "is_acknowledged": incident.is_acknowledged,
            },
            status=status.HTTP_201_CREATED,
        )


class IncidentCommentAPIView(APIView):
    """Ajoute un commentaire horodaté d'un opérateur authentifié sur un incident."""

    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        incident = Incident.objects.filter(pk=pk).first()
        if incident is None:
            raise NotFound(detail="Incident introuvable.")

        serializer = CommentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        comment = Comment.objects.create(
            incident=incident,
            user=request.user,
            content=serializer.validated_data["content"],
        )
        return Response(
            CommentSerializer(comment).data,
            status=status.HTTP_201_CREATED,
        )


class IncidentArchiveAPIView(APIView):
    """Archive un incident CLOSED vers ARCHIVED sans supprimer l'historique."""

    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        incident = Incident.objects.filter(pk=pk).first()
        if incident is None:
            raise NotFound(detail="Incident introuvable.")
        if incident.status != Incident.Status.CLOSED:
            raise ValidationError(
                {"status": "Seul un incident CLOSED peut être archivé."}
            )

        archived_at = timezone.now()
        if incident.closed_at and archived_at < incident.closed_at:
            archived_at = incident.closed_at

        updated = Incident.objects.filter(
            pk=incident.pk,
            status=Incident.Status.CLOSED,
        ).update(
            status=Incident.Status.ARCHIVED,
            archived_at=archived_at,
            archived_by=request.user,
        )
        if updated == 0:
            raise ValidationError(
                {"status": "Seul un incident CLOSED peut être archivé."}
            )

        incident.refresh_from_db()
        return Response(
            ArchivedIncidentSerializer(incident).data,
            status=status.HTTP_200_OK,
        )


class IncidentListAPIView(APIView):
    """Liste filtrable des incidents avec leurs ACK et commentaires."""

    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        refrigerator_code = request.query_params.get("refrigerator")
        refrigerator = _resolve_refrigerator(
            refrigerator_code, fallback_to_default=False
        )
        status_param = request.query_params.get("status")
        if status_param is not None:
            status_param = status_param.strip().upper()
            valid_statuses = {c[0] for c in Incident.Status.choices} | {"CLOSED_ALL"}
            if status_param not in valid_statuses:
                raise ValidationError(
                    {"status": "Valeurs autorisées : OPEN, CLOSED, ARCHIVED, CLOSED_ALL."}
                )

        source_param = (request.query_params.get("source") or "").strip().upper()
        if source_param in (MeasurementSource.REAL, MeasurementSource.SIMULATION):
            active_src = source_param
        elif source_param == "ALL":
            active_src = None
        else:
            active_src = _active_source()

        queryset = (
            Incident.objects.select_related("refrigerator", "archived_by")
            .prefetch_related(
                "acknowledgments__user",
                "comments__user__groups",
                "notifications",
            )
            .order_by("-opened_at", "-id")
        )
        if active_src is not None:
            queryset = queryset.filter(source=active_src)
        if refrigerator is not None:
            queryset = queryset.filter(refrigerator=refrigerator)

        open_count = queryset.filter(status=Incident.Status.OPEN).count()
        closed_count = queryset.filter(
            status__in=[Incident.Status.CLOSED, Incident.Status.ARCHIVED]
        ).count()

        if status_param:
            if status_param == "CLOSED_ALL":
                queryset = queryset.filter(
                    status__in=[Incident.Status.CLOSED, Incident.Status.ARCHIVED]
                )
            else:
                queryset = queryset.filter(status=status_param)

        limit = _parse_limit_param(request, default_limit=50)
        incidents = list(queryset[:limit])
        return Response(
            {
                "count": len(incidents),
                "open_count": open_count,
                "closed_count": closed_count,
                "active_source": active_src or "ALL",
                "results": IncidentDetailSerializer(incidents, many=True).data,
            }
        )
