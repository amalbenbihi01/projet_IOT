from datetime import timedelta
import logging
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.utils import timezone
import telebot
from .models import (
    Incident,
    MeasurementSource,
    Notification,
    Reglages,
    RoleChoices,
)

logger = logging.getLogger(__name__)
User = get_user_model()

# Paliers d'escalade par nombre de relevés hors plage :
# 1..3 -> Technicien, 4..6 -> Technicien + Manager, >=7 -> Technicien + Manager + CEO.
ESCALATION_COUNT_RULES = (
    (1, 3, 1, (RoleChoices.TECHNICIAN,)),
    (4, 6, 2, (RoleChoices.TECHNICIAN, RoleChoices.MANAGER)),
    (7, None, 3, (RoleChoices.TECHNICIAN, RoleChoices.MANAGER, RoleChoices.CEO)),
)

DEMO_REAL_ALERT_COUNTS = (1, 4, 7)

ROLE_EMAIL_SETTING_MAP = {
    RoleChoices.TECHNICIAN: "EMAIL_TECHNICIAN",
    RoleChoices.MANAGER: "EMAIL_MANAGER",
    RoleChoices.CEO: "EMAIL_CEO",
}

ROLE_TELEGRAM_SETTING_MAP = {
    RoleChoices.TECHNICIAN: "TELEGRAM_TECHNICIAN_CHAT_ID",
    RoleChoices.MANAGER: "TELEGRAM_MANAGER_CHAT_ID",
    RoleChoices.CEO: "TELEGRAM_CEO_CHAT_ID",
}

DEFAULT_PENDING_TIMEOUT_SECONDS = 300


def ensure_role_groups():
    """Crée de manière idempotente les groupes Django TECHNICIAN, MANAGER et CEO."""
    for role in (RoleChoices.TECHNICIAN, RoleChoices.MANAGER, RoleChoices.CEO):
        Group.objects.get_or_create(name=role)


def resolve_escalation_for_count(out_of_range_count):
    """Retourne (escalation_level, tuple_des_roles) selon le compteur hors plage."""
    count = max(1, int(out_of_range_count or 1))
    if count <= 3:
        return 1, (RoleChoices.TECHNICIAN,)
    if count <= 6:
        return 2, (RoleChoices.TECHNICIAN, RoleChoices.MANAGER)
    return 3, (RoleChoices.TECHNICIAN, RoleChoices.MANAGER, RoleChoices.CEO)


def _is_valid_email(value):
    if not value:
        return False
    try:
        validate_email(value)
        return True
    except DjangoValidationError:
        return False


def get_email_recipients(role):
    """Retourne [(email, user|None), ...] selon les membres actifs du groupe ou le fallback .env."""
    group, _ = Group.objects.get_or_create(name=role)
    recipients = []
    seen = set()

    active_users = User.objects.filter(groups=group, is_active=True).order_by("id")
    for user in active_users:
        email = (user.email or "").strip()
        lower_email = email.lower()
        if _is_valid_email(email) and lower_email not in seen:
            seen.add(lower_email)
            recipients.append((email, user))

    if recipients:
        return recipients

    setting_name = ROLE_EMAIL_SETTING_MAP.get(role)
    fallback_email = (getattr(settings, setting_name, "") or "").strip() if setting_name else ""
    if _is_valid_email(fallback_email):
        return [(fallback_email, None)]
    return []


def get_telegram_recipients(role):
    """Retourne [(chat_id, user|None), ...] depuis OperatorProfile ou fallback .env."""
    group, _ = Group.objects.get_or_create(name=role)
    recipients = []
    seen = set()

    active_users = (
        User.objects.filter(groups=group, is_active=True)
        .select_related("operator_profile")
        .order_by("id")
    )
    for user in active_users:
        profile = getattr(user, "operator_profile", None)
        chat_id = (profile.telegram_chat_id if profile else "") or ""
        chat_id = chat_id.strip()
        if chat_id and chat_id not in seen:
            seen.add(chat_id)
            recipients.append((chat_id, user))

    if recipients:
        return recipients

    setting_name = ROLE_TELEGRAM_SETTING_MAP.get(role)
    chat_id = (getattr(settings, setting_name, "") or "").strip() if setting_name else ""
    if chat_id:
        return [(chat_id, None)]
    return []


def _get_sender_email():
    default_from = (getattr(settings, "DEFAULT_FROM_EMAIL", "") or "").strip()
    if default_from:
        return default_from
    mailers = getattr(settings, "MAILERS", {})
    return (
        mailers.get("default", {}).get("OPTIONS", {}).get("username", "") or ""
    ).strip()


def _sanitize_error(exc):
    """Masque d'éventuels secrets dans le texte d'erreur avant journalisation."""
    detail = f"{type(exc).__name__}: {exc}"
    secrets = [
        (getattr(settings, "TELEGRAM_TOKEN", "") or "").strip(),
        (
            getattr(settings, "MAILERS", {})
            .get("default", {})
            .get("OPTIONS", {})
            .get("password", "")
            or ""
        ).strip(),
    ]
    for secret in secrets:
        if secret:
            detail = detail.replace(secret, "***")
    return detail[:1000]


def _format_duration_human(total_seconds):
    sec = max(0, int(total_seconds or 0))
    hours, rem = divmod(sec, 3600)
    minutes, seconds = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def _build_incident_url(incident):
    base = (getattr(settings, "SITE_BASE_URL", "") or "").strip().rstrip("/")
    path = f"/archivage/?incident={incident.pk}"
    return f"{base}{path}" if base else path


def _deliver_notification(
    *,
    incident,
    measurement=None,
    notification_type,
    escalation_level,
    recipient_role,
    channel,
    recipient_address,
    recipient_user,
    subject,
    message,
):
    """Envoie et journalise de façon idempotente une notification sur un canal donné."""
    if not recipient_address:
        return None

    if measurement is not None:
        already_sent = Notification.objects.filter(
            incident=incident,
            measurement=measurement,
            notification_type=notification_type,
            recipient_role=recipient_role,
            channel=channel,
            recipient_address=recipient_address,
            delivery_status__in=[
                Notification.DeliveryStatus.SENT,
                Notification.DeliveryStatus.SIMULATED,
            ],
        ).exists()
    else:
        already_sent = Notification.objects.filter(
            incident=incident,
            measurement__isnull=True,
            notification_type=notification_type,
            escalation_level=escalation_level,
            channel=channel,
            recipient_address=recipient_address,
            delivery_status=Notification.DeliveryStatus.SENT,
        ).exists()

    if already_sent:
        return None

    if measurement is None:
        pending_timeout = getattr(
            settings,
            "NOTIFICATION_PENDING_TIMEOUT_SECONDS",
            DEFAULT_PENDING_TIMEOUT_SECONDS,
        )
        stale_cutoff = timezone.now() - timedelta(seconds=pending_timeout)
        Notification.objects.filter(
            incident=incident,
            measurement__isnull=True,
            notification_type=notification_type,
            escalation_level=escalation_level,
            channel=channel,
            recipient_address=recipient_address,
            delivery_status=Notification.DeliveryStatus.PENDING,
            attempted_at__lte=stale_cutoff,
        ).update(
            delivery_status=Notification.DeliveryStatus.FAILED,
            completed_at=timezone.now(),
            error_detail="Tentative PENDING expirée (interruption inattendue).",
        )

    try:
        with transaction.atomic():
            notif = Notification.objects.create(
                incident=incident,
                measurement=measurement,
                recipient_user=recipient_user,
                notification_type=notification_type,
                escalation_level=escalation_level,
                recipient_role=recipient_role,
                channel=channel,
                recipient_address=recipient_address,
                message=message,
                delivery_status=Notification.DeliveryStatus.PENDING,
            )
    except IntegrityError:
        return None

    try:
        if channel == Notification.Channel.EMAIL:
            sender_email = _get_sender_email()
            if not sender_email:
                raise ValueError("Expéditeur Gmail (DEFAULT_FROM_EMAIL) non configuré.")
            send_mail(
                subject,
                message,
                sender_email,
                [recipient_address],
            )
        elif channel == Notification.Channel.TELEGRAM:
            token = (getattr(settings, "TELEGRAM_TOKEN", "") or "").strip()
            if not token:
                raise ValueError("TELEGRAM_TOKEN non configuré.")
            bot = telebot.TeleBot(token)
            bot.send_message(recipient_address, message)
        else:
            raise ValueError(f"Canal de notification non supporté : {channel}")
    except Exception as exc:
        sanitized = _sanitize_error(exc)
        logger.warning(
            "Échec d'envoi %s (incident #%s, niveau %s): %s",
            channel,
            incident.pk,
            escalation_level,
            sanitized,
        )
        Notification.objects.filter(
            pk=notif.pk,
            delivery_status=Notification.DeliveryStatus.PENDING,
        ).update(
            delivery_status=Notification.DeliveryStatus.FAILED,
            completed_at=timezone.now(),
            error_detail=sanitized,
        )
        return Notification.objects.get(pk=notif.pk)

    Notification.objects.filter(
        pk=notif.pk,
        delivery_status=Notification.DeliveryStatus.PENDING,
    ).update(
        delivery_status=Notification.DeliveryStatus.SENT,
        completed_at=timezone.now(),
        error_detail="",
    )
    return Notification.objects.get(pk=notif.pk)


def _record_simulated_notification(
    *,
    incident,
    measurement=None,
    notification_type,
    escalation_level,
    recipient_role,
    message,
):
    """Journalise une notification simulée sans effectuer aucun envoi réel."""
    target_address = f"simulation:{recipient_role.lower()}"
    try:
        with transaction.atomic():
            return Notification.objects.create(
                incident=incident,
                measurement=measurement,
                recipient_user=None,
                notification_type=notification_type,
                escalation_level=escalation_level,
                recipient_role=recipient_role,
                channel=Notification.Channel.SIMULATION,
                recipient_address=target_address,
                message=message,
                delivery_status=Notification.DeliveryStatus.SIMULATED,
                completed_at=timezone.now(),
                error_detail="",
            )
    except IntegrityError:
        return None


def _build_alert_message(incident, role, level, measurement=None, now=None):
    fridge = incident.refrigerator
    current_temp = (
        measurement.temperature if measurement is not None else incident.trigger_temp
    )
    duration_sec = incident.get_effective_duration_seconds(now=now)
    opened_str = timezone.localtime(incident.opened_at).strftime("%Y-%m-%d %H:%M:%S")
    source_tag = " [SIMULATION]" if incident.source == MeasurementSource.SIMULATION else ""
    incident_url = _build_incident_url(incident)
    return (
        f"[Alerte N{level} - {role}{source_tag}] Incident #{incident.pk} | "
        f"Réfrigérateur {fridge.code} ({fridge.name}) : "
        f"température actuelle={current_temp:.1f} °C "
        f"(min/max observés {incident.min_temp_observed:.1f}..{incident.max_temp_observed:.1f} °C, "
        f"plage autorisée {fridge.min_temp:.1f}..{fridge.max_temp:.1f} °C, "
        f"relevé hors plage #{incident.out_of_range_count}). "
        f"Début : {opened_str}, durée : {_format_duration_human(duration_sec)} ({duration_sec} s). "
        f"Lien : {incident_url}"
    )


def _build_resolution_message(incident):
    fridge = incident.refrigerator
    duration_sec = incident.get_effective_duration_seconds()
    opened_str = timezone.localtime(incident.opened_at).strftime("%Y-%m-%d %H:%M:%S")
    source_tag = " [SIMULATION]" if incident.source == MeasurementSource.SIMULATION else ""
    incident_url = _build_incident_url(incident)
    return (
        f"[Retour à la normale{source_tag}] Incident #{incident.pk} clôturé | "
        f"Réfrigérateur {fridge.code} ({fridge.name}) : "
        f"plage {fridge.min_temp:.1f}..{fridge.max_temp:.1f} °C, "
        f"début {opened_str}, durée {_format_duration_human(duration_sec)} ({duration_sec} s). "
        f"Lien : {incident_url}"
    )


def process_incident_escalations(incident, measurement=None, now=None):
    """Déclenche les alertes selon le compteur hors plage (1-3 Tech, 4-6 +Mgr, >=7 +CEO)."""
    incident.refresh_from_db()
    if incident.status != Incident.Status.OPEN:
        return 0

    current_time = now or timezone.now()
    count = max(1, int(incident.out_of_range_count or 1))
    level, target_roles = resolve_escalation_for_count(count)

    is_simulation = incident.source == MeasurementSource.SIMULATION
    send_real_in_sim = False
    reglages = None
    if is_simulation:
        reglages = Reglages.get_solo()
        send_real_in_sim = bool(
            reglages.alertes_reelles and count in DEMO_REAL_ALERT_COUNTS
        )

    sent_count = 0
    for role in target_roles:
        subject = f"Alerte Cold Chain N{level} - {incident.refrigerator.code} (Incident #{incident.pk})"
        message = _build_alert_message(
            incident, role, level, measurement=measurement, now=current_time
        )

        if is_simulation and not send_real_in_sim:
            sim_notif = _record_simulated_notification(
                incident=incident,
                measurement=measurement,
                notification_type=Notification.NotificationType.ALERT,
                escalation_level=level,
                recipient_role=role,
                message=message,
            )
            if sim_notif is not None:
                sent_count += 1
            continue

        for email_address, user in get_email_recipients(role):
            result = _deliver_notification(
                incident=incident,
                measurement=measurement,
                notification_type=Notification.NotificationType.ALERT,
                escalation_level=level,
                recipient_role=role,
                channel=Notification.Channel.EMAIL,
                recipient_address=email_address,
                recipient_user=user,
                subject=subject,
                message=message,
            )
            if result and result.delivery_status == Notification.DeliveryStatus.SENT:
                sent_count += 1

        for chat_id, user in get_telegram_recipients(role):
            result = _deliver_notification(
                incident=incident,
                measurement=measurement,
                notification_type=Notification.NotificationType.ALERT,
                escalation_level=level,
                recipient_role=role,
                channel=Notification.Channel.TELEGRAM,
                recipient_address=chat_id,
                recipient_user=user,
                subject=subject,
                message=message,
            )
            if result and result.delivery_status == Notification.DeliveryStatus.SENT:
                sent_count += 1

    if send_real_in_sim and count >= 7 and reglages is not None:
        Reglages.objects.filter(pk=reglages.pk, alertes_reelles=True).update(
            alertes_reelles=False
        )

    if level > incident.escalation_level:
        Incident.objects.filter(
            pk=incident.pk,
            escalation_level__lt=level,
        ).update(escalation_level=level)
        incident.refresh_from_db()

    return sent_count


def send_resolution_notifications(incident, measurement=None):
    """Envoie ou simule la notification Retour à la normale à la clôture d'un incident."""
    incident.refresh_from_db()
    if incident.status != Incident.Status.CLOSED:
        return 0

    sent_alerts = (
        Notification.objects.filter(
            incident=incident,
            notification_type=Notification.NotificationType.ALERT,
            delivery_status=Notification.DeliveryStatus.SENT,
        )
        .select_related("recipient_user")
        .order_by("escalation_level", "id")
    )

    unique_targets = {}
    for alert in sent_alerts:
        key = (alert.channel, alert.recipient_address)
        if key not in unique_targets:
            unique_targets[key] = alert

    subject = f"Retour à la normale - {incident.refrigerator.code} (Incident #{incident.pk})"
    message = _build_resolution_message(incident)
    sent_count = 0

    for alert in unique_targets.values():
        already_resolved = Notification.objects.filter(
            incident=incident,
            notification_type=Notification.NotificationType.RESOLUTION,
            channel=alert.channel,
            recipient_address=alert.recipient_address,
            delivery_status=Notification.DeliveryStatus.SENT,
        ).exists()
        if already_resolved:
            continue

        result = _deliver_notification(
            incident=incident,
            measurement=measurement,
            notification_type=Notification.NotificationType.RESOLUTION,
            escalation_level=0,
            recipient_role=alert.recipient_role,
            channel=alert.channel,
            recipient_address=alert.recipient_address,
            recipient_user=alert.recipient_user,
            subject=subject,
            message=message,
        )
        if result and result.delivery_status == Notification.DeliveryStatus.SENT:
            sent_count += 1

    if incident.source == MeasurementSource.SIMULATION and not unique_targets:
        sim_roles = (
            Notification.objects.filter(
                incident=incident,
                notification_type=Notification.NotificationType.ALERT,
                delivery_status=Notification.DeliveryStatus.SIMULATED,
            )
            .values_list("recipient_role", flat=True)
            .distinct()
        )
        for role in sim_roles:
            already_sim_res = Notification.objects.filter(
                incident=incident,
                notification_type=Notification.NotificationType.RESOLUTION,
                recipient_role=role,
                channel=Notification.Channel.SIMULATION,
                delivery_status=Notification.DeliveryStatus.SIMULATED,
            ).exists()
            if not already_sim_res:
                sim_res = _record_simulated_notification(
                    incident=incident,
                    measurement=measurement,
                    notification_type=Notification.NotificationType.RESOLUTION,
                    escalation_level=0,
                    recipient_role=role,
                    message=message,
                )
                if sim_res is not None:
                    sent_count += 1

    return sent_count
