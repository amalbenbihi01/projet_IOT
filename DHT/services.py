import json
import logging
import math
from django.db import IntegrityError, transaction
from django.db.models import F, Value
from django.db.models.functions import Greatest, Least
from django.utils import timezone
from .models import Incident, Measurement, Sensor
from .notifications import process_incident_escalations, send_resolution_notifications

logger = logging.getLogger(__name__)
DEFAULT_DEVICE_UID = "esp8266-001"


class SensorNotFoundError(Exception):
    """Levée lorsque l'identifiant capteur (device_uid) est introuvable."""


class InactiveEntityError(Exception):
    """Levée lorsqu'une donnée ou entité (capteur/réfrigérateur) est invalide ou inactive."""

    def __init__(self, field, message):
        super().__init__(message)
        self.field = field
        self.message = message


class MqttPayloadError(InactiveEntityError):
    """Levée lorsqu'un payload JSON MQTT est malformé ou invalide."""


def _update_open_incident(refrigerator, temperature, severity):
    """Met à jour atomiquement l'incident OPEN d'un réfrigérateur."""
    return Incident.objects.filter(
        refrigerator=refrigerator,
        status=Incident.Status.OPEN,
    ).update(
        severity=severity,
        min_temp_observed=Least(F("min_temp_observed"), Value(temperature)),
        max_temp_observed=Greatest(F("max_temp_observed"), Value(temperature)),
        out_of_range_count=F("out_of_range_count") + 1,
    )


def process_measurement_incident_with_status(measurement):
    """Gère l'incident lié à une mesure et indique si une fermeture effective a eu lieu."""
    refrigerator = measurement.refrigerator
    temperature = measurement.temperature

    if temperature < refrigerator.min_temp:
        severity = Incident.Severity.LOW_TEMP
    elif temperature > refrigerator.max_temp:
        severity = Incident.Severity.HIGH_TEMP
    else:
        severity = None

    if severity is None:
        open_incident = Incident.objects.filter(
            refrigerator=refrigerator,
            status=Incident.Status.OPEN,
        ).first()
        if open_incident is None:
            return None, False

        closed_at = timezone.now()
        if closed_at < open_incident.opened_at:
            closed_at = open_incident.opened_at
        duration_seconds = max(
            0, int((closed_at - open_incident.opened_at).total_seconds())
        )

        updated = Incident.objects.filter(
            pk=open_incident.pk,
            status=Incident.Status.OPEN,
        ).update(
            status=Incident.Status.CLOSED,
            closed_at=closed_at,
            duration_seconds=duration_seconds,
        )
        return Incident.objects.get(pk=open_incident.pk), updated == 1

    updated = _update_open_incident(refrigerator, temperature, severity)
    if updated > 0:
        return (
            Incident.objects.filter(
                refrigerator=refrigerator,
                status=Incident.Status.OPEN,
            ).first(),
            False,
        )

    try:
        with transaction.atomic():
            return (
                Incident.objects.create(
                    refrigerator=refrigerator,
                    status=Incident.Status.OPEN,
                    severity=severity,
                    trigger_temp=temperature,
                    min_temp_observed=temperature,
                    max_temp_observed=temperature,
                    out_of_range_count=1,
                ),
                False,
            )
    except IntegrityError:
        _update_open_incident(refrigerator, temperature, severity)
        return (
            Incident.objects.filter(
                refrigerator=refrigerator,
                status=Incident.Status.OPEN,
            ).first(),
            False,
        )


def process_measurement_incident(measurement):
    """Crée, met à jour ou ferme l'incident d'un réfrigérateur selon la mesure."""
    incident, _ = process_measurement_incident_with_status(measurement)
    return incident


def _parse_finite_float(value, field_name, *, allow_string=True):
    if value is None or isinstance(value, bool):
        raise InactiveEntityError(field_name, f"La valeur '{field_name}' doit être un nombre fini.")
    if not allow_string and not isinstance(value, (int, float)):
        raise MqttPayloadError(field_name, f"La valeur '{field_name}' doit être numérique.")
    try:
        numeric = float(value)
    except (TypeError, ValueError) as exc:
        raise InactiveEntityError(field_name, f"La valeur '{field_name}' doit être un nombre fini.") from exc
    if not math.isfinite(numeric):
        raise InactiveEntityError(field_name, f"La valeur '{field_name}' doit être un nombre fini.")
    return numeric


def _normalize_device_uid(device_uid, *, allow_default=True):
    if device_uid is None:
        if not allow_default:
            raise InactiveEntityError("device_uid", "Le champ 'device_uid' est obligatoire.")
        return DEFAULT_DEVICE_UID
    if isinstance(device_uid, str):
        resolved_uid = device_uid.strip()
        if not resolved_uid:
            raise InactiveEntityError("device_uid", "Le champ 'device_uid' ne peut pas être vide.")
        return resolved_uid
    raise InactiveEntityError("device_uid", "Le champ 'device_uid' doit être une chaîne de caractères.")


def _reject_json_constant(constant):
    raise ValueError(f"Constante JSON non autorisée : {constant}")


def parse_mqtt_measurement_payload(raw_payload):
    """Valide strictement un message JSON MQTT avant ingestion."""
    if isinstance(raw_payload, (bytes, bytearray)):
        try:
            text = raw_payload.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise MqttPayloadError("payload", "Le payload MQTT doit être encodé en UTF-8.") from exc
    elif isinstance(raw_payload, str):
        text = raw_payload
    else:
        raise MqttPayloadError("payload", "Le payload MQTT doit être une chaîne JSON ou des octets UTF-8.")

    try:
        data = json.loads(text, parse_constant=_reject_json_constant)
    except (json.JSONDecodeError, ValueError) as exc:
        raise MqttPayloadError("payload", f"Payload JSON MQTT invalide : {exc}") from exc

    if not isinstance(data, dict):
        raise MqttPayloadError("payload", "Le payload MQTT doit être un objet JSON.")

    for required_field in ("temperature", "humidity", "device_uid"):
        if required_field not in data:
            raise MqttPayloadError(
                required_field,
                f"Le champ obligatoire '{required_field}' est manquant.",
            )

    temperature = _parse_finite_float(data["temperature"], "temperature", allow_string=False)
    humidity = _parse_finite_float(data["humidity"], "humidity", allow_string=False)
    device_uid = _normalize_device_uid(data["device_uid"], allow_default=False)

    return {
        "temperature": temperature,
        "humidity": humidity,
        "device_uid": device_uid,
    }


def ingest_measurement(
    *,
    temperature,
    humidity,
    device_uid=None,
    allow_default_device=True,
):
    """Valide, enregistre une mesure et déclenche incidents et notifications."""
    temp_val = _parse_finite_float(temperature, "temperature")
    hum_val = _parse_finite_float(humidity, "humidity")
    resolved_uid = _normalize_device_uid(device_uid, allow_default=allow_default_device)

    sensor = (
        Sensor.objects.select_related("refrigerator")
        .filter(device_uid=resolved_uid)
        .first()
    )
    if sensor is None:
        raise SensorNotFoundError(f"Capteur '{resolved_uid}' introuvable.")
    if not sensor.is_active:
        raise InactiveEntityError("device_uid", f"Le capteur '{resolved_uid}' est inactif.")
    if not sensor.refrigerator.is_active:
        raise InactiveEntityError(
            "refrigerator",
            f"Le réfrigérateur '{sensor.refrigerator.code}' est inactif.",
        )

    with transaction.atomic():
        instance = Measurement.objects.create(
            refrigerator=sensor.refrigerator,
            sensor=sensor,
            temperature=temp_val,
            humidity=hum_val,
        )
        Sensor.objects.filter(pk=sensor.pk).update(last_seen_at=instance.recorded_at)

    incident, closed_now = process_measurement_incident_with_status(instance)

    try:
        if closed_now and incident is not None:
            send_resolution_notifications(incident)
        elif incident is not None and incident.status == Incident.Status.OPEN:
            process_incident_escalations(incident)
    except Exception:
        logger.exception(
            "Erreur inattendue lors du traitement des notifications de l'incident."
        )

    return instance
