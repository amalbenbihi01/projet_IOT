import csv
from datetime import timedelta
from io import StringIO
from pathlib import Path
import tempfile
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from django.conf import settings as django_settings
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import RequestFactory, override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase
from .admin import (
    AcknowledgmentInline,
    CommentInline,
    RefrigeratorAdminForm,
)
from .ml_features_c1 import FEATURE_NAMES, compute_c1_features_from_pair
from .ml_service import clear_c1_model_cache, load_c1_artifact, predict_temperature_15m
from .mqtt_subscriber import build_mqtt_client, process_mqtt_message, run_mqtt_subscriber
from .models import (
    Acknowledgment,
    Comment,
    Dht11,
    Incident,
    Measurement,
    MeasurementSource,
    Notification,
    OperatorProfile,
    Refrigerator,
    Reglages,
    RoleChoices,
    Sensor,
)
from .notifications import (
    ESCALATION_COUNT_RULES,
    ensure_role_groups,
    get_email_recipients,
    get_telegram_recipients,
    process_incident_escalations,
    resolve_escalation_for_count,
    send_resolution_notifications,
)
from .services import (
    InactiveEntityError,
    MqttPayloadError,
    SIMULATION_HUMIDITIES,
    SIMULATION_TEMPERATURES,
    SensorNotFoundError,
    ingest_measurement,
    parse_mqtt_measurement_payload,
    process_measurement_incident,
    trigger_simulation_tick,
)

User = get_user_model()


TEST_SETTINGS = {
    "DEBUG": True,
    "DEFAULT_FROM_EMAIL": "sender@example.com",
    "EMAIL_TECHNICIAN": "tech-fallback@example.com",
    "EMAIL_MANAGER": "manager-fallback@example.com",
    "EMAIL_CEO": "ceo-fallback@example.com",
    "TELEGRAM_TOKEN": "fake-telegram-token-secret",
    "TELEGRAM_TECHNICIAN_CHAT_ID": "1001",
    "TELEGRAM_MANAGER_CHAT_ID": "1002",
    "TELEGRAM_CEO_CHAT_ID": "1003",
    "NOTIFICATION_PENDING_TIMEOUT_SECONDS": 300,
}


@override_settings(**TEST_SETTINGS)
class ColdChainNotificationTests(APITestCase):
    def test_email_recipient_resolution_prefers_active_group_users_over_env_fallback(self):
        tech_group, _ = Group.objects.get_or_create(name=RoleChoices.TECHNICIAN)
        active_tech = User.objects.create_user(
            username="tech_active",
            email="active.tech@example.com",
            password="pass",
            is_active=True,
        )
        inactive_tech = User.objects.create_user(
            username="tech_inactive",
            email="inactive.tech@example.com",
            password="pass",
            is_active=False,
        )
        invalid_email_tech = User.objects.create_user(
            username="tech_bad_email",
            email="not-an-email",
            password="pass",
            is_active=True,
        )
        tech_group.user_set.add(active_tech, inactive_tech, invalid_email_tech)

        tech_recipients = get_email_recipients(RoleChoices.TECHNICIAN)
        self.assertEqual(tech_recipients, [("active.tech@example.com", active_tech)])

        manager_recipients = get_email_recipients(RoleChoices.MANAGER)
        self.assertEqual(manager_recipients, [("manager-fallback@example.com", None)])

    def test_telegram_recipients_by_role(self):
        self.assertEqual(get_telegram_recipients(RoleChoices.TECHNICIAN), [("1001", None)])
        self.assertEqual(get_telegram_recipients(RoleChoices.MANAGER), [("1002", None)])
        self.assertEqual(get_telegram_recipients(RoleChoices.CEO), [("1003", None)])

    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_immediate_technician_alert_on_incident_open(
        self, mock_send_mail, mock_telebot
    ):
        normal_resp = self.client.post(
            "/post/", {"temperature": 5.0, "humidity": 50.0}, format="json"
        )
        self.assertEqual(normal_resp.status_code, status.HTTP_201_CREATED)
        mock_send_mail.assert_not_called()
        mock_telebot.assert_not_called()

        alert_resp = self.client.post(
            "/post/", {"temperature": 10.0, "humidity": 55.0}, format="json"
        )
        self.assertEqual(alert_resp.status_code, status.HTTP_201_CREATED)

        incident = Incident.objects.get()
        self.assertEqual(incident.escalation_level, 1)
        mock_send_mail.assert_called_once()
        self.assertEqual(mock_send_mail.call_args.args[3], ["tech-fallback@example.com"])
        mock_telebot.assert_called_once_with("fake-telegram-token-secret")
        mock_telebot.return_value.send_message.assert_called_once()
        self.assertEqual(
            mock_telebot.return_value.send_message.call_args.args[0], "1001"
        )

        notifs = Notification.objects.filter(incident=incident).order_by("id")
        self.assertEqual(notifs.count(), 2)
        self.assertTrue(all(n.delivery_status == Notification.DeliveryStatus.SENT for n in notifs))
        self.assertTrue(all(n.completed_at is not None for n in notifs))
        self.assertTrue(all(n.escalation_level == 1 for n in notifs))
        self.assertIn("10.0 °C", notifs[0].message)
        self.assertIn(f"#{incident.pk}", notifs[0].message)
        self.assertIn(f"/archivage/?incident={incident.pk}", notifs[0].message)

    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_escalation_by_out_of_range_count_1_to_3_4_to_6_and_7_plus(
        self, mock_send_mail, mock_telebot
    ):
        # Relevés 1, 2, 3 : uniquement TECHNICIAN (aucune alerte Manager prématurée)
        for temp in (9.5, 10.0, 10.5):
            self.client.post("/post/", {"temperature": temp, "humidity": 50.0}, format="json")

        incident = Incident.objects.get()
        self.assertEqual(incident.out_of_range_count, 3)
        self.assertEqual(incident.escalation_level, 1)
        self.assertEqual(mock_send_mail.call_count, 3)
        for call_args in mock_send_mail.call_args_list:
            self.assertEqual(call_args.args[3], ["tech-fallback@example.com"])

        # Relevés 4, 5, 6 : TECHNICIAN + MANAGER (aucune alerte CEO prématurée)
        for temp in (10.8, 11.0, 10.6):
            self.client.post("/post/", {"temperature": temp, "humidity": 51.0}, format="json")

        incident.refresh_from_db()
        self.assertEqual(incident.out_of_range_count, 6)
        self.assertEqual(incident.escalation_level, 2)
        # 3 (N1) + 3 * 2 rôles (N2) = 9 emails
        self.assertEqual(mock_send_mail.call_count, 9)
        ceo_alerts_before_7 = Notification.objects.filter(
            incident=incident, recipient_role=RoleChoices.CEO
        ).count()
        self.assertEqual(ceo_alerts_before_7, 0)

        # Relevé 7 : TECHNICIAN + MANAGER + CEO
        self.client.post("/post/", {"temperature": 11.2, "humidity": 52.0}, format="json")
        incident.refresh_from_db()
        self.assertEqual(incident.out_of_range_count, 7)
        self.assertEqual(incident.escalation_level, 3)
        # 9 + 3 rôles = 12 emails, et 12 Telegrams
        self.assertEqual(mock_send_mail.call_count, 12)
        self.assertEqual(mock_telebot.return_value.send_message.call_count, 12)
        self.assertEqual(
            Notification.objects.filter(
                incident=incident, recipient_role=RoleChoices.CEO, delivery_status=Notification.DeliveryStatus.SENT
            ).count(),
            2,
        )

    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_escalation_continues_even_after_ack(self, mock_send_mail, mock_telebot):
        user = User.objects.create_user(username="tech_ack", password="secret")
        self.client.post("/post/", {"temperature": 1.0, "humidity": 50.0}, format="json")
        incident = Incident.objects.get()

        Acknowledgment.objects.create(
            incident=incident,
            user=user,
            role_at_ack=RoleChoices.TECHNICIAN,
            note="Pris en charge",
        )
        Incident.objects.filter(pk=incident.pk).update(is_acknowledged=True)

        # Même après ACK, les relevés suivants continuent à alerter et escalader
        for temp in (1.1, 1.2, 1.3, 1.4, 1.5, 1.6):
            self.client.post("/post/", {"temperature": temp, "humidity": 50.0}, format="json")

        incident.refresh_from_db()
        self.assertTrue(incident.is_acknowledged)
        self.assertEqual(incident.status, Incident.Status.OPEN)
        self.assertEqual(incident.out_of_range_count, 7)
        self.assertEqual(incident.escalation_level, 3)
        self.assertEqual(
            Notification.objects.filter(
                incident=incident,
                notification_type=Notification.NotificationType.ALERT,
                delivery_status=Notification.DeliveryStatus.SENT,
            ).count(),
            24,  # (3*1 + 3*2 + 1*3) * 2 canaux
        )

    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_closed_incident_does_not_escalate_and_no_duplicate_sent(
        self, mock_send_mail, mock_telebot
    ):
        self.client.post("/post/", {"temperature": 10.0, "humidity": 50.0}, format="json")
        incident = Incident.objects.get()
        meas = Measurement.objects.get()

        # Retraitement du même relevé -> aucun doublon SENT
        process_incident_escalations(incident, measurement=meas)
        self.assertEqual(mock_send_mail.call_count, 1)

        # Fermeture puis tentative d'escalade -> aucun envoi supplémentaire
        self.client.post("/post/", {"temperature": 5.0, "humidity": 50.0}, format="json")
        incident.refresh_from_db()
        self.assertEqual(incident.status, Incident.Status.CLOSED)
        calls_before = mock_send_mail.call_count
        process_incident_escalations(incident)
        self.assertEqual(mock_send_mail.call_count, calls_before)

    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_retry_after_failed_creates_new_row_without_overwriting_history(
        self, mock_send_mail, mock_telebot
    ):
        mock_send_mail.side_effect = RuntimeError("SMTP temporarily down")
        response = self.client.post(
            "/post/", {"temperature": 10.0, "humidity": 50.0}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        incident = Incident.objects.get()
        failed_email = Notification.objects.get(
            incident=incident, channel=Notification.Channel.EMAIL
        )
        self.assertEqual(failed_email.delivery_status, Notification.DeliveryStatus.FAILED)
        self.assertIsNotNone(failed_email.completed_at)
        self.assertIn("SMTP temporarily down", failed_email.error_detail)

        # Réessai avec SMTP rétabli : crée une nouvelle ligne SENT et garde l'historique FAILED
        mock_send_mail.side_effect = None
        process_incident_escalations(incident)

        email_notifs = Notification.objects.filter(
            incident=incident,
            channel=Notification.Channel.EMAIL,
            escalation_level=1,
        ).order_by("id")
        self.assertEqual(email_notifs.count(), 2)
        self.assertEqual(email_notifs[0].delivery_status, Notification.DeliveryStatus.FAILED)
        self.assertEqual(email_notifs[1].delivery_status, Notification.DeliveryStatus.SENT)

    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_stale_pending_recovery_and_active_pending_protection(
        self, mock_send_mail, mock_telebot
    ):
        frigo = Refrigerator.objects.get(code="FRIGO-01")
        incident = Incident.objects.create(
            refrigerator=frigo,
            status=Incident.Status.OPEN,
            severity=Incident.Severity.HIGH_TEMP,
            trigger_temp=10.0,
            min_temp_observed=10.0,
            max_temp_observed=10.0,
        )

        # 1) PENDING actif (récent) : bloque un envoi simultané pour EMAIL N1
        active_pending = Notification.objects.create(
            incident=incident,
            notification_type=Notification.NotificationType.ALERT,
            escalation_level=1,
            recipient_role=RoleChoices.TECHNICIAN,
            channel=Notification.Channel.EMAIL,
            recipient_address="tech-fallback@example.com",
            message="en cours",
            delivery_status=Notification.DeliveryStatus.PENDING,
        )
        process_incident_escalations(incident)
        mock_send_mail.assert_not_called()
        active_pending.refresh_from_db()
        self.assertEqual(active_pending.delivery_status, Notification.DeliveryStatus.PENDING)

        # 2) PENDING abandonné (expiré > 300s) : bascule en FAILED puis nouvelle tentative SENT
        old_time = timezone.now() - timedelta(minutes=10)
        Notification.objects.filter(pk=active_pending.pk).update(attempted_at=old_time)
        process_incident_escalations(incident)

        active_pending.refresh_from_db()
        self.assertEqual(active_pending.delivery_status, Notification.DeliveryStatus.FAILED)
        self.assertIsNotNone(active_pending.completed_at)
        mock_send_mail.assert_called_once()

        email_notifs = Notification.objects.filter(
            incident=incident,
            channel=Notification.Channel.EMAIL,
            escalation_level=1,
        ).order_by("id")
        self.assertEqual(email_notifs.count(), 2)
        self.assertEqual(email_notifs[1].delivery_status, Notification.DeliveryStatus.SENT)

    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_management_command_is_idempotent_and_isolates_errors(
        self, mock_send_mail, mock_telebot
    ):
        frigo1 = Refrigerator.objects.get(code="FRIGO-01")
        frigo2 = Refrigerator.objects.create(
            code="FRIGO-02", name="Frigo 2", min_temp=2.0, max_temp=8.0
        )
        old_opened = timezone.now() - timedelta(hours=2, minutes=10)

        inc1 = Incident.objects.create(
            refrigerator=frigo1,
            status=Incident.Status.OPEN,
            severity=Incident.Severity.HIGH_TEMP,
            trigger_temp=10.0,
            min_temp_observed=10.0,
            max_temp_observed=10.0,
            out_of_range_count=1,
        )
        inc2 = Incident.objects.create(
            refrigerator=frigo2,
            status=Incident.Status.OPEN,
            severity=Incident.Severity.LOW_TEMP,
            trigger_temp=0.5,
            min_temp_observed=0.5,
            max_temp_observed=0.5,
            out_of_range_count=7,
        )
        Incident.objects.filter(pk__in=[inc1.pk, inc2.pk]).update(opened_at=old_opened)

        out = StringIO()
        with patch(
            "DHT.management.commands.check_incident_escalations.process_incident_escalations",
            side_effect=[RuntimeError("incident 1 error"), process_incident_escalations(inc2)],
        ):
            call_command("check_incident_escalations", stdout=out, stderr=StringIO())

        self.assertTrue(
            Group.objects.filter(
                name__in=[RoleChoices.TECHNICIAN, RoleChoices.MANAGER, RoleChoices.CEO]
            ).count()
            == 3
        )
        inc2.refresh_from_db()
        self.assertEqual(inc2.escalation_level, 3)

        # Appel normal puis appel idempotent répété
        out1 = StringIO()
        call_command("check_incident_escalations", stdout=out1)
        sent_after_first = Notification.objects.filter(
            delivery_status=Notification.DeliveryStatus.SENT
        ).count()

        out2 = StringIO()
        call_command("check_incident_escalations", stdout=out2)
        sent_after_second = Notification.objects.filter(
            delivery_status=Notification.DeliveryStatus.SENT
        ).count()
        self.assertEqual(sent_after_first, sent_after_second)
        self.assertIn("notifications envoyées=0", out2.getvalue())

    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_resolution_notification_sent_only_to_sent_alert_recipients_and_once(
        self, mock_send_mail, mock_telebot
    ):
        # Aucune résolution si aucun incident ouvert lors d'une mesure normale
        self.client.post("/post/", {"temperature": 5.0, "humidity": 50.0}, format="json")
        self.assertEqual(
            Notification.objects.filter(
                notification_type=Notification.NotificationType.RESOLUTION
            ).count(),
            0,
        )

        # Ouverture (relevé 1..3) : N1 EMAIL et TELEGRAM réussissent (SENT)
        for temp in (10.0, 10.2, 10.4):
            self.client.post("/post/", {"temperature": temp, "humidity": 50.0}, format="json")
        incident = Incident.objects.get()

        # Au relevé 4 (N2) : EMAIL échoue (FAILED), TELEGRAM réussit (SENT)
        mock_send_mail.side_effect = RuntimeError("SMTP manager fail")
        self.client.post("/post/", {"temperature": 10.6, "humidity": 50.0}, format="json")
        mock_send_mail.side_effect = None

        # Retour à la normale : clôture et notification RESOLUTION
        mock_send_mail.reset_mock()
        mock_telebot.return_value.send_message.reset_mock()

        self.client.post("/post/", {"temperature": 5.0, "humidity": 50.0}, format="json")

        resolution_notifs = Notification.objects.filter(
            incident=incident,
            notification_type=Notification.NotificationType.RESOLUTION,
        )
        # Seuls tech-fallback@example.com (EMAIL), 1001 (TG), 1002 (TG) avaient reçu un ALERT SENT
        # manager-fallback@example.com n'a eu que FAILED donc ne reçoit PAS RESOLUTION
        targets = {(n.channel, n.recipient_address) for n in resolution_notifs}
        self.assertEqual(
            targets,
            {
                (Notification.Channel.EMAIL, "tech-fallback@example.com"),
                (Notification.Channel.TELEGRAM, "1001"),
                (Notification.Channel.TELEGRAM, "1002"),
            },
        )
        self.assertTrue(
            all(n.delivery_status == Notification.DeliveryStatus.SENT for n in resolution_notifs)
        )

        # Aucun doublon si send_resolution_notifications est rappelé
        second_count = send_resolution_notifications(incident)
        self.assertEqual(second_count, 0)
        self.assertEqual(resolution_notifs.count(), 3)

    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_notification_error_does_not_rollback_measurement_or_incident_and_masks_token(
        self, mock_send_mail, mock_telebot
    ):
        mock_send_mail.side_effect = RuntimeError("SMTP down")
        mock_telebot.return_value.send_message.side_effect = RuntimeError(
            "Error calling https://api.telegram.org/botfake-telegram-token-secret/sendMessage"
        )

        response = self.client.post(
            "/post/",
            {"temperature": 30.0, "humidity": 55.0},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Measurement.objects.count(), 1)
        self.assertEqual(Incident.objects.count(), 1)

        tg_notif = Notification.objects.get(channel=Notification.Channel.TELEGRAM)
        self.assertEqual(tg_notif.delivery_status, Notification.DeliveryStatus.FAILED)
        self.assertNotIn("fake-telegram-token-secret", tg_notif.error_detail)
        self.assertIn("***", tg_notif.error_detail)

    @override_settings(SITE_BASE_URL="http://127.0.0.1:8000")
    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_notification_messages_include_full_site_base_url(
        self, mock_send_mail, mock_telebot
    ):
        self.client.post("/post/", {"temperature": 10.5, "humidity": 55.0}, format="json")
        inc = Incident.objects.get()
        expected_url = f"http://127.0.0.1:8000/archivage/?incident={inc.pk}"

        alert_email_body = mock_send_mail.call_args_list[0][0][1]
        alert_tg_body = mock_telebot.return_value.send_message.call_args_list[0][0][1]
        self.assertIn(expected_url, alert_email_body)
        self.assertIn(expected_url, alert_tg_body)

        self.client.post("/post/", {"temperature": 5.0, "humidity": 55.0}, format="json")
        res_email_body = mock_send_mail.call_args_list[-1][0][1]
        res_tg_body = mock_telebot.return_value.send_message.call_args_list[-1][0][1]
        self.assertIn(expected_url, res_email_body)
        self.assertIn(expected_url, res_tg_body)

        from .notifications import _build_incident_url

        with override_settings(SITE_BASE_URL="https://example.pythonanywhere.com/"):
            self.assertEqual(
                _build_incident_url(inc),
                f"https://example.pythonanywhere.com/archivage/?incident={inc.pk}",
            )


@override_settings(**TEST_SETTINGS)
class LegacyCompatibilityTests(APITestCase):
    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_post_without_device_uid_uses_default_sensor_and_fridge(
        self, mock_send_mail, mock_telebot
    ):
        response = self.client.post(
            "/post/",
            {"temperature": 5.5, "humidity": 48.0},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            set(response.data.keys()),
            {"id", "temperature", "humidity", "date"},
        )

        measurement = Measurement.objects.get(pk=response.data["id"])
        default_sensor = Sensor.objects.get(device_uid="esp8266-001")
        self.assertEqual(measurement.sensor_id, default_sensor.id)
        self.assertEqual(measurement.refrigerator_id, default_sensor.refrigerator_id)
        self.assertEqual(measurement.refrigerator.code, "FRIGO-01")
        self.assertEqual(default_sensor.last_seen_at, measurement.recorded_at)
        mock_send_mail.assert_not_called()
        mock_telebot.assert_not_called()

    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_post_with_valid_device_uid_uses_sensors_refrigerator(
        self, mock_send_mail, mock_telebot
    ):
        frigo2 = Refrigerator.objects.create(
            code="FRIGO-02",
            name="Réfrigérateur Secondaire",
            min_temp=2.0,
            max_temp=8.0,
        )
        sensor2 = Sensor.objects.create(
            refrigerator=frigo2,
            device_uid="esp8266-002",
        )

        response = self.client.post(
            "/post/",
            {"temperature": 4.0, "humidity": 45.0, "device_uid": "esp8266-002"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            set(response.data.keys()),
            {"id", "temperature", "humidity", "date"},
        )

        measurement = Measurement.objects.get(pk=response.data["id"])
        sensor2.refresh_from_db()
        self.assertEqual(measurement.sensor_id, sensor2.id)
        self.assertEqual(measurement.refrigerator_id, frigo2.id)
        self.assertEqual(sensor2.last_seen_at, measurement.recorded_at)

    def test_post_with_unknown_device_uid_returns_404(self):
        response = self.client.post(
            "/post/",
            {"temperature": 5.0, "humidity": 50.0, "device_uid": "unknown-sensor"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(Measurement.objects.count(), 0)

    def test_post_with_inactive_device_uid_returns_400(self):
        frigo = Refrigerator.objects.get(code="FRIGO-01")
        Sensor.objects.create(
            refrigerator=frigo,
            device_uid="esp8266-off",
            is_active=False,
        )

        response = self.client.post(
            "/post/",
            {"temperature": 5.0, "humidity": 50.0, "device_uid": "esp8266-off"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Measurement.objects.count(), 0)

    def test_get_list_returns_200_and_historical_json_format(self):
        frigo = Refrigerator.objects.get(code="FRIGO-01")
        sensor = Sensor.objects.get(device_uid="esp8266-001")
        Dht11.objects.create(
            refrigerator=frigo,
            sensor=sensor,
            temperature=24.5,
            humidity=54.0,
        )

        response = self.client.get("/list/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("data", response.data)
        self.assertEqual(len(response.data["data"]), 1)
        item = response.data["data"][0]
        self.assertEqual(set(item.keys()), {"id", "temperature", "humidity", "date"})
        self.assertEqual(item["temperature"], 24.5)
        self.assertEqual(item["humidity"], 54.0)


@override_settings(**TEST_SETTINGS)
class IncidentManagementTests(APITestCase):
    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_normal_temperatures_create_no_incident(self, mock_send_mail, mock_telebot):
        for temp in (2.0, 5.0, 8.0):
            response = self.client.post(
                "/post/",
                {"temperature": temp, "humidity": 50.0},
                format="json",
            )
            self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        self.assertEqual(Measurement.objects.count(), 3)
        self.assertEqual(Incident.objects.count(), 0)

    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_first_low_temp_anomaly_creates_low_temp_incident(
        self, mock_send_mail, mock_telebot
    ):
        response = self.client.post(
            "/post/",
            {"temperature": 1.5, "humidity": 50.0},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Incident.objects.count(), 1)
        incident = Incident.objects.get()
        self.assertEqual(incident.status, Incident.Status.OPEN)
        self.assertEqual(incident.severity, Incident.Severity.LOW_TEMP)
        self.assertEqual(incident.trigger_temp, 1.5)
        self.assertEqual(incident.min_temp_observed, 1.5)
        self.assertEqual(incident.max_temp_observed, 1.5)
        self.assertEqual(incident.out_of_range_count, 1)

    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_first_high_temp_anomaly_creates_high_temp_incident(
        self, mock_send_mail, mock_telebot
    ):
        response = self.client.post(
            "/post/",
            {"temperature": 9.5, "humidity": 50.0},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Incident.objects.count(), 1)
        incident = Incident.objects.get()
        self.assertEqual(incident.status, Incident.Status.OPEN)
        self.assertEqual(incident.severity, Incident.Severity.HIGH_TEMP)
        self.assertEqual(incident.trigger_temp, 9.5)
        self.assertEqual(incident.min_temp_observed, 9.5)
        self.assertEqual(incident.max_temp_observed, 9.5)
        self.assertEqual(incident.out_of_range_count, 1)

    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_consecutive_anomalies_update_single_open_incident(
        self, mock_send_mail, mock_telebot
    ):
        for temp in (10.0, 12.5, 9.0):
            response = self.client.post(
                "/post/",
                {"temperature": temp, "humidity": 52.0},
                format="json",
            )
            self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        self.assertEqual(Incident.objects.count(), 1)
        incident = Incident.objects.get()
        self.assertEqual(incident.status, Incident.Status.OPEN)
        self.assertEqual(incident.severity, Incident.Severity.HIGH_TEMP)
        self.assertEqual(incident.trigger_temp, 10.0)
        self.assertEqual(incident.min_temp_observed, 9.0)
        self.assertEqual(incident.max_temp_observed, 12.5)
        self.assertEqual(incident.out_of_range_count, 3)

    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_switch_low_temp_to_high_temp_keeps_single_incident_and_updates_severity(
        self, mock_send_mail, mock_telebot
    ):
        self.client.post("/post/", {"temperature": 0.5, "humidity": 50.0}, format="json")
        self.client.post("/post/", {"temperature": 11.0, "humidity": 50.0}, format="json")

        self.assertEqual(Incident.objects.count(), 1)
        incident = Incident.objects.get()
        self.assertEqual(incident.status, Incident.Status.OPEN)
        self.assertEqual(incident.severity, Incident.Severity.HIGH_TEMP)
        self.assertEqual(incident.trigger_temp, 0.5)
        self.assertEqual(incident.min_temp_observed, 0.5)
        self.assertEqual(incident.max_temp_observed, 11.0)
        self.assertEqual(incident.out_of_range_count, 2)

    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_return_to_normal_closes_open_incident(self, mock_send_mail, mock_telebot):
        self.client.post("/post/", {"temperature": 10.0, "humidity": 50.0}, format="json")
        response = self.client.post(
            "/post/",
            {"temperature": 5.0, "humidity": 50.0},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        incident = Incident.objects.get()
        self.assertEqual(incident.status, Incident.Status.CLOSED)
        self.assertIsNotNone(incident.closed_at)
        self.assertGreaterEqual(incident.closed_at, incident.opened_at)
        self.assertIsNotNone(incident.duration_seconds)
        self.assertGreaterEqual(incident.duration_seconds, 0)

    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_ack_does_not_close_incident(self, mock_send_mail, mock_telebot):
        user = User.objects.create_user(username="tech1", password="secret")
        self.client.post("/post/", {"temperature": 9.5, "humidity": 50.0}, format="json")
        incident = Incident.objects.get()

        Acknowledgment.objects.create(
            incident=incident,
            user=user,
            role_at_ack="TECHNICIAN",
            note="Vérification en cours",
        )
        Incident.objects.filter(pk=incident.pk).update(is_acknowledged=True)

        self.client.post("/post/", {"temperature": 10.5, "humidity": 50.0}, format="json")
        incident.refresh_from_db()
        self.assertEqual(incident.status, Incident.Status.OPEN)
        self.assertTrue(incident.is_acknowledged)
        self.assertEqual(incident.out_of_range_count, 2)

        self.client.post("/post/", {"temperature": 4.5, "humidity": 50.0}, format="json")
        incident.refresh_from_db()
        self.assertEqual(incident.status, Incident.Status.CLOSED)
        self.assertTrue(incident.is_acknowledged)
        self.assertEqual(incident.acknowledgments.count(), 1)

    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_new_anomaly_after_close_creates_second_incident(
        self, mock_send_mail, mock_telebot
    ):
        self.client.post("/post/", {"temperature": 10.0, "humidity": 50.0}, format="json")
        self.client.post("/post/", {"temperature": 5.0, "humidity": 50.0}, format="json")
        self.client.post("/post/", {"temperature": 1.0, "humidity": 50.0}, format="json")

        self.assertEqual(Incident.objects.count(), 2)
        first = Incident.objects.order_by("id").first()
        second = Incident.objects.order_by("id").last()
        self.assertEqual(first.status, Incident.Status.CLOSED)
        self.assertEqual(second.status, Incident.Status.OPEN)
        self.assertEqual(second.severity, Incident.Severity.LOW_TEMP)

    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_multiple_refrigerators_are_isolated(self, mock_send_mail, mock_telebot):
        frigo2 = Refrigerator.objects.create(
            code="FRIGO-02",
            name="Réfrigérateur 2",
            min_temp=2.0,
            max_temp=8.0,
        )
        Sensor.objects.create(refrigerator=frigo2, device_uid="esp8266-002")

        self.client.post("/post/", {"temperature": 10.0, "humidity": 50.0}, format="json")
        self.client.post(
            "/post/",
            {"temperature": 5.0, "humidity": 50.0, "device_uid": "esp8266-002"},
            format="json",
        )
        self.assertEqual(Incident.objects.filter(refrigerator__code="FRIGO-01").count(), 1)
        self.assertEqual(Incident.objects.filter(refrigerator__code="FRIGO-02").count(), 0)

        self.client.post(
            "/post/",
            {"temperature": 0.5, "humidity": 50.0, "device_uid": "esp8266-002"},
            format="json",
        )
        self.assertEqual(
            Incident.objects.filter(
                refrigerator__code="FRIGO-01", status=Incident.Status.OPEN
            ).count(),
            1,
        )
        self.assertEqual(
            Incident.objects.filter(
                refrigerator__code="FRIGO-02", status=Incident.Status.OPEN
            ).count(),
            1,
        )

    def test_concurrency_integrity_error_recovers_and_updates_open_incident(self):
        frigo = Refrigerator.objects.get(code="FRIGO-01")
        sensor = Sensor.objects.get(device_uid="esp8266-001")
        measurement = Measurement.objects.create(
            refrigerator=frigo,
            sensor=sensor,
            temperature=11.5,
            humidity=50.0,
        )

        from . import services as dht_services

        real_update = dht_services._update_open_incident
        calls = {"count": 0}

        def concurrent_update(ref, temp, sev, source=MeasurementSource.REAL):
            calls["count"] += 1
            if calls["count"] == 1:
                Incident.objects.create(
                    refrigerator=frigo,
                    source=source,
                    status=Incident.Status.OPEN,
                    severity=Incident.Severity.HIGH_TEMP,
                    trigger_temp=9.2,
                    min_temp_observed=9.2,
                    max_temp_observed=9.2,
                    out_of_range_count=1,
                )
                return 0
            return real_update(ref, temp, sev, source=source)

        with patch("DHT.services._update_open_incident", side_effect=concurrent_update):
            incident = process_measurement_incident(measurement)

        self.assertEqual(calls["count"], 2)
        self.assertIsNotNone(incident)
        self.assertEqual(
            Incident.objects.filter(refrigerator=frigo, status=Incident.Status.OPEN).count(),
            1,
        )
        self.assertEqual(incident.trigger_temp, 9.2)
        self.assertEqual(incident.min_temp_observed, 9.2)
        self.assertEqual(incident.max_temp_observed, 11.5)
        self.assertEqual(incident.out_of_range_count, 2)

    def test_inactive_refrigerator_rejects_post_with_400(self):
        frigo = Refrigerator.objects.get(code="FRIGO-01")
        frigo.is_active = False
        frigo.save(update_fields=["is_active"])

        response = self.client.post(
            "/post/",
            {"temperature": 5.0, "humidity": 50.0},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Measurement.objects.count(), 0)
        self.assertEqual(Incident.objects.count(), 0)


@override_settings(**TEST_SETTINGS)
class DashboardReadAPITests(APITestCase):
    def setUp(self):
        self.frigo1 = Refrigerator.objects.get(code="FRIGO-01")
        self.sensor1 = Sensor.objects.get(device_uid="esp8266-001")
        self.frigo2 = Refrigerator.objects.create(
            code="FRIGO-02",
            name="Réfrigérateur Secondaire",
            location="Salle B",
            min_temp=2.0,
            max_temp=8.0,
        )
        self.sensor2 = Sensor.objects.create(
            refrigerator=self.frigo2,
            device_uid="esp8266-002",
        )
        self.reader = User.objects.create_user(
            username="dash_reader",
            email="dash_reader@example.com",
            password="reader-password-123",
        )
        self.client.force_login(self.reader)

    def test_dashboard_without_measurements_returns_empty_state(self):
        response = self.client.get("/api/dashboard/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["refrigerator"]["code"], "FRIGO-01")
        self.assertEqual(len(response.data["refrigerators"]), 2)
        self.assertIsNone(response.data["latest_measurement"])
        self.assertEqual(response.data["status"], "NO_DATA")
        self.assertIsNone(response.data["open_incident"])
        self.assertIsNone(response.data["prediction_15m"])
        self.assertEqual(response.data["chart"]["timestamps"], [])
        self.assertEqual(response.data["recent_measurements"], [])

    def test_dashboard_without_any_refrigerator_returns_clean_payload(self):
        Sensor.objects.all().delete()
        Refrigerator.objects.all().delete()

        response = self.client.get("/api/dashboard/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNone(response.data["refrigerator"])
        self.assertEqual(response.data["refrigerators"], [])
        self.assertIsNone(response.data["latest_measurement"])
        self.assertEqual(response.data["status"], "NO_DATA")
        self.assertIsNone(response.data["open_incident"])
        self.assertIsNone(response.data["prediction_15m"])

    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_dashboard_returns_latest_measurement_and_open_incident_with_range_isolation(
        self, mock_send_mail, mock_telebot
    ):
        old_m = Measurement.objects.create(
            refrigerator=self.frigo1,
            sensor=self.sensor1,
            temperature=9.8,
            humidity=60.0,
        )
        old_time = timezone.now() - timedelta(days=5)
        Measurement.objects.filter(pk=old_m.pk).update(recorded_at=old_time)

        inc = Incident.objects.create(
            refrigerator=self.frigo1,
            status=Incident.Status.OPEN,
            severity=Incident.Severity.HIGH_TEMP,
            trigger_temp=9.8,
            min_temp_observed=9.8,
            max_temp_observed=11.2,
            out_of_range_count=2,
        )
        Incident.objects.filter(pk=inc.pk).update(
            opened_at=timezone.now() - timedelta(minutes=15)
        )

        # Avec ?range=1h, la carte KPI doit toujours afficher la dernière mesure âgée de 5 jours
        response = self.client.get("/api/dashboard/?refrigerator=FRIGO-01&range=1h")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], "ALERT")
        self.assertIsNotNone(response.data["latest_measurement"])
        self.assertEqual(response.data["latest_measurement"]["temperature"], 9.8)
        self.assertEqual(response.data["latest_measurement"]["humidity"], 60.0)
        self.assertFalse(response.data["latest_measurement"]["in_range"])

        open_inc = response.data["open_incident"]
        self.assertIsNotNone(open_inc)
        self.assertEqual(open_inc["id"], inc.id)
        self.assertEqual(open_inc["min_temp_observed"], 9.8)
        self.assertEqual(open_inc["max_temp_observed"], 11.2)
        self.assertGreaterEqual(open_inc["duration_seconds"], 890)
        self.assertEqual(response.data["chart"]["timestamps"], [])
        self.assertIsNone(response.data["prediction_15m"])

    def test_measurements_filtering_by_refrigerator_period_and_all(self):
        m1 = Measurement.objects.create(
            refrigerator=self.frigo1, sensor=self.sensor1, temperature=4.5, humidity=50.0
        )
        m2 = Measurement.objects.create(
            refrigerator=self.frigo1, sensor=self.sensor1, temperature=5.2, humidity=51.0
        )
        Measurement.objects.create(
            refrigerator=self.frigo2, sensor=self.sensor2, temperature=6.1, humidity=52.0
        )

        # Vieillir m1 de 10 jours
        Measurement.objects.filter(pk=m1.pk).update(
            recorded_at=timezone.now() - timedelta(days=10)
        )

        # Filtre réfrigérateur + range=all
        resp_all = self.client.get("/api/measurements/?refrigerator=FRIGO-01&range=all")
        self.assertEqual(resp_all.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_all.data["count"], 2)
        self.assertEqual(resp_all.data["chart"]["temperatures"], [4.5, 5.2])
        self.assertEqual(resp_all.data["chart"]["min_temp"], 2.0)
        self.assertEqual(resp_all.data["chart"]["max_temp"], 8.0)

        # Filtre range=24h : ne garde que m2
        resp_24h = self.client.get("/api/measurements/?refrigerator=FRIGO-01&range=24h")
        self.assertEqual(resp_24h.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_24h.data["count"], 1)
        self.assertEqual(resp_24h.data["results"][0]["id"], m2.id)

        # Filtre range=all sans réfrigérateur : retourne les 3 mesures
        resp_global = self.client.get("/api/measurements/?range=all")
        self.assertEqual(resp_global.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_global.data["count"], 3)

        # Filtre start/end explicite
        start_iso = (timezone.now() - timedelta(days=12)).date().isoformat()
        end_iso = (timezone.now() - timedelta(days=8)).date().isoformat()
        resp_dates = self.client.get(
            f"/api/measurements/?refrigerator=FRIGO-01&start={start_iso}&end={end_iso}"
        )
        self.assertEqual(resp_dates.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_dates.data["count"], 1)
        self.assertEqual(resp_dates.data["results"][0]["id"], m1.id)

    def test_measurements_export_csv_format_and_filters(self):
        m1 = Measurement.objects.create(
            refrigerator=self.frigo1, sensor=self.sensor1, temperature=3.8, humidity=47.0
        )
        Measurement.objects.create(
            refrigerator=self.frigo2, sensor=self.sensor2, temperature=7.1, humidity=49.0
        )
        Measurement.objects.filter(pk=m1.pk).update(
            recorded_at=timezone.now() - timedelta(days=3)
        )

        # Export filtré sur FRIGO-01 et range=all
        resp = self.client.get("/api/measurements/export/csv/?refrigerator=FRIGO-01&range=all")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn("text/csv", resp["Content-Type"])
        self.assertIn("measurements_FRIGO-01.csv", resp["Content-Disposition"])

        content = resp.content.decode("utf-8-sig")
        rows = list(csv.reader(StringIO(content)))
        self.assertEqual(
            rows[0],
            [
                "id",
                "refrigerator_code",
                "refrigerator_name",
                "sensor_uid",
                "temperature",
                "humidity",
                "recorded_at",
            ],
        )
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1][1], "FRIGO-01")
        self.assertEqual(rows[1][3], "esp8266-001")
        self.assertEqual(rows[1][4], "3.8")
        self.assertEqual(rows[1][5], "47.0")

        # Export filtré sur 1h (aucune mesure pour FRIGO-01) -> en-tête seul
        resp_empty = self.client.get("/api/measurements/export/csv/?refrigerator=FRIGO-01&range=1h")
        self.assertEqual(resp_empty.status_code, status.HTTP_200_OK)
        empty_rows = list(csv.reader(StringIO(resp_empty.content.decode("utf-8-sig"))))
        self.assertEqual(len(empty_rows), 1)

    def test_invalid_query_parameters_return_400(self):
        for url in (
            "/api/dashboard/?refrigerator=UNKNOWN",
            "/api/dashboard/?range=invalid",
            "/api/dashboard/?limit=-5",
            "/api/measurements/?range=999h",
            "/api/measurements/?start=not-a-date",
            "/api/measurements/?start=2026-12-10&end=2026-12-01",
            "/api/measurements/?order=random",
            "/api/measurements/?limit=abc",
            "/api/measurements/export/csv/?range=bad",
            "/api/measurements/export/csv/?refrigerator=UNKNOWN",
        ):
            response = self.client.get(url)
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST, msg=url)


@override_settings(**TEST_SETTINGS)
class OperatorActionsAndAuthTests(APITestCase):
    def setUp(self):
        self.frigo = Refrigerator.objects.get(code="FRIGO-01")
        self.tech_group, _ = Group.objects.get_or_create(name=RoleChoices.TECHNICIAN)
        self.manager_group, _ = Group.objects.get_or_create(name=RoleChoices.MANAGER)

        self.tech_user = User.objects.create_user(
            username="tech_op",
            email="tech_op@example.com",
            password="tech-password-123",
        )
        self.tech_group.user_set.add(self.tech_user)

        self.manager_user = User.objects.create_user(
            username="manager_op",
            email="manager_op@example.com",
            password="manager-password-123",
        )
        self.manager_group.user_set.add(self.manager_user)

    def _create_open_incident(self):
        return Incident.objects.create(
            refrigerator=self.frigo,
            status=Incident.Status.OPEN,
            severity=Incident.Severity.HIGH_TEMP,
            trigger_temp=10.5,
            min_temp_observed=10.5,
            max_temp_observed=10.5,
            out_of_range_count=1,
        )

    def _create_closed_incident(self):
        opened_at = timezone.now() - timedelta(minutes=30)
        closed_at = timezone.now()
        inc = Incident.objects.create(
            refrigerator=self.frigo,
            status=Incident.Status.OPEN,
            severity=Incident.Severity.HIGH_TEMP,
            trigger_temp=10.5,
            min_temp_observed=10.5,
            max_temp_observed=11.0,
            out_of_range_count=2,
        )
        Incident.objects.filter(pk=inc.pk).update(
            opened_at=opened_at,
            status=Incident.Status.CLOSED,
            closed_at=closed_at,
            duration_seconds=1800,
        )
        inc.refresh_from_db()
        return inc

    def test_login_valid_invalid_and_logout(self):
        # Connexion invalide
        bad_resp = self.client.post(
            "/api/auth/login/",
            {"username": "tech_op", "password": "wrong-password"},
            format="json",
        )
        self.assertEqual(bad_resp.status_code, status.HTTP_401_UNAUTHORIZED)

        me_anon = self.client.get("/api/auth/me/")
        self.assertFalse(me_anon.data["authenticated"])

        # Connexion valide
        ok_resp = self.client.post(
            "/api/auth/login/",
            {"username": "tech_op", "password": "tech-password-123"},
            format="json",
        )
        self.assertEqual(ok_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(ok_resp.data["authenticated"])
        self.assertEqual(ok_resp.data["username"], "tech_op")
        self.assertEqual(ok_resp.data["role"], RoleChoices.TECHNICIAN)

        me_auth = self.client.get("/api/auth/me/")
        self.assertTrue(me_auth.data["authenticated"])
        self.assertEqual(me_auth.data["username"], "tech_op")

        # Déconnexion
        logout_resp = self.client.post("/api/auth/logout/")
        self.assertEqual(logout_resp.status_code, status.HTTP_200_OK)
        self.assertFalse(logout_resp.data["authenticated"])

        me_after = self.client.get("/api/auth/me/")
        self.assertFalse(me_after.data["authenticated"])

    def test_anonymous_access_is_rejected_on_all_operator_actions(self):
        inc = self._create_open_incident()
        for url, payload in (
            (f"/api/incidents/{inc.id}/ack/", {"note": "test"}),
            (f"/api/incidents/{inc.id}/comment/", {"content": "test"}),
            (f"/api/incidents/{inc.id}/archive/", {}),
        ):
            resp = self.client.post(url, payload, format="json")
            self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN, msg=url)

    def test_ack_open_incident_multiple_acks_and_refuse_closed_incident(self):
        inc = self._create_open_incident()

        # Premier ACK par le technicien via session login
        self.client.post(
            "/api/auth/login/",
            {"username": "tech_op", "password": "tech-password-123"},
            format="json",
        )
        ack1 = self.client.post(
            f"/api/incidents/{inc.id}/ack/",
            {"note": "Intervention démarrée"},
            format="json",
        )
        self.assertEqual(ack1.status_code, status.HTTP_201_CREATED)
        self.assertEqual(ack1.data["username"], "tech_op")
        self.assertEqual(ack1.data["role_at_ack"], RoleChoices.TECHNICIAN)
        self.assertEqual(ack1.data["note"], "Intervention démarrée")
        self.assertIsNotNone(ack1.data["acknowledged_at"])
        self.assertTrue(ack1.data["is_acknowledged"])
        self.assertEqual(ack1.data["incident_status"], Incident.Status.OPEN)

        # Deuxième ACK par le manager sur le même incident OPEN
        self.client.post("/api/auth/logout/")
        self.client.post(
            "/api/auth/login/",
            {"username": "manager_op", "password": "manager-password-123"},
            format="json",
        )
        ack2 = self.client.post(
            f"/api/incidents/{inc.id}/ack/",
            {"note": "Suivi manager"},
            format="json",
        )
        self.assertEqual(ack2.status_code, status.HTTP_201_CREATED)
        self.assertEqual(ack2.data["username"], "manager_op")
        self.assertEqual(ack2.data["role_at_ack"], RoleChoices.MANAGER)

        inc.refresh_from_db()
        self.assertEqual(inc.status, Incident.Status.OPEN)
        self.assertTrue(inc.is_acknowledged)
        self.assertEqual(inc.acknowledgments.count(), 2)

        # Refus ACK sur un incident fermé
        closed_at = timezone.now()
        Incident.objects.filter(pk=inc.pk).update(
            status=Incident.Status.CLOSED,
            closed_at=closed_at,
            duration_seconds=10,
        )
        ack_closed = self.client.post(
            f"/api/incidents/{inc.id}/ack/",
            {"note": "Trop tard"},
            format="json",
        )
        self.assertEqual(ack_closed.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(inc.acknowledgments.count(), 2)

    def test_comment_creation_and_history_traceability(self):
        inc = self._create_open_incident()
        self.client.login(username="tech_op", password="tech-password-123")

        empty_resp = self.client.post(
            f"/api/incidents/{inc.id}/comment/",
            {"content": "   "},
            format="json",
        )
        self.assertEqual(empty_resp.status_code, status.HTTP_400_BAD_REQUEST)

        c1 = self.client.post(
            f"/api/incidents/{inc.id}/comment/",
            {"content": "Porte entrouverte constatée"},
            format="json",
        )
        self.assertEqual(c1.status_code, status.HTTP_201_CREATED)
        self.assertEqual(c1.data["username"], "tech_op")
        self.assertEqual(c1.data["content"], "Porte entrouverte constatée")
        self.assertIsNotNone(c1.data["created_at"])

        self.client.login(username="manager_op", password="manager-password-123")
        c2 = self.client.post(
            f"/api/incidents/{inc.id}/comment/",
            {"content": "Joint de porte à remplacer"},
            format="json",
        )
        self.assertEqual(c2.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Comment.objects.filter(incident=inc).count(), 2)

    def test_comments_across_open_closed_archived_roles_and_history_reload(self):
        ceo_group, _ = Group.objects.get_or_create(name=RoleChoices.CEO)
        ceo_user = User.objects.create_user(
            username="ceo_op",
            email="ceo_op@example.com",
            password="ceo-password-123",
        )
        ceo_group.user_set.add(ceo_user)

        inc = self._create_open_incident()

        # 1) Commentaire sur incident OPEN (TECHNICIAN) + relecture via /api/dashboard/
        self.client.login(username="tech_op", password="tech-password-123")
        r_open = self.client.post(
            f"/api/incidents/{inc.id}/comment/",
            {"content": "Diagnostic initial technicien"},
            format="json",
        )
        self.assertEqual(r_open.status_code, status.HTTP_201_CREATED)
        self.assertEqual(r_open.data["username"], "tech_op")
        self.assertEqual(r_open.data["author_role"], RoleChoices.TECHNICIAN)
        self.assertIsNotNone(r_open.data["created_at"])

        dash = self.client.get("/api/dashboard/?refrigerator=FRIGO-01")
        self.assertEqual(dash.status_code, status.HTTP_200_OK)
        dash_comments = dash.data["open_incident"]["comments"]
        self.assertEqual(len(dash_comments), 1)
        self.assertEqual(dash_comments[0]["username"], "tech_op")
        self.assertEqual(dash_comments[0]["author_role"], RoleChoices.TECHNICIAN)

        # 2) Clôture puis commentaire sur incident CLOSED (MANAGER)
        Incident.objects.filter(pk=inc.pk).update(
            status=Incident.Status.CLOSED,
            closed_at=timezone.now(),
            duration_seconds=300,
        )
        self.client.login(username="manager_op", password="manager-password-123")
        r_closed = self.client.post(
            f"/api/incidents/{inc.id}/comment/",
            {"content": "Validation après clôture manager"},
            format="json",
        )
        self.assertEqual(r_closed.status_code, status.HTTP_201_CREATED)
        self.assertEqual(r_closed.data["username"], "manager_op")
        self.assertEqual(r_closed.data["author_role"], RoleChoices.MANAGER)
        self.assertIsNotNone(r_closed.data["created_at"])

        # 3) Archivage puis commentaire sur incident ARCHIVED (CEO)
        arch_resp = self.client.post(f"/api/incidents/{inc.id}/archive/")
        self.assertEqual(arch_resp.status_code, status.HTTP_200_OK)

        self.client.login(username="ceo_op", password="ceo-password-123")
        r_archived = self.client.post(
            f"/api/incidents/{inc.id}/comment/",
            {"content": "Revue finale direction"},
            format="json",
        )
        self.assertEqual(r_archived.status_code, status.HTTP_201_CREATED)
        self.assertEqual(r_archived.data["username"], "ceo_op")
        self.assertEqual(r_archived.data["author_role"], RoleChoices.CEO)
        self.assertIsNotNone(r_archived.data["created_at"])

        # 4) Persistance après relecture de l'historique (/api/incidents/)
        hist_resp = self.client.get("/api/incidents/?status=CLOSED_ALL")
        self.assertEqual(hist_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(hist_resp.data["count"], 1)
        comments = hist_resp.data["results"][0]["comments"]
        self.assertEqual(len(comments), 3)
        self.assertEqual(
            [(c["username"], c["author_role"], c["content"]) for c in comments],
            [
                ("tech_op", RoleChoices.TECHNICIAN, "Diagnostic initial technicien"),
                ("manager_op", RoleChoices.MANAGER, "Validation après clôture manager"),
                ("ceo_op", RoleChoices.CEO, "Revue finale direction"),
            ],
        )
        self.assertTrue(all(c["created_at"] for c in comments))

    def test_archive_refuses_open_and_archives_closed_incident_preserving_history(self):
        open_inc = self._create_open_incident()
        self.client.login(username="manager_op", password="manager-password-123")

        # Refus sur incident OPEN
        refuse_resp = self.client.post(f"/api/incidents/{open_inc.id}/archive/")
        self.assertEqual(refuse_resp.status_code, status.HTTP_400_BAD_REQUEST)
        open_inc.refresh_from_db()
        self.assertEqual(open_inc.status, Incident.Status.OPEN)
        self.assertIsNone(open_inc.archived_at)

        # Clôture puis ajout ACK + Commentaire historiques
        Acknowledgment.objects.create(
            incident=open_inc,
            user=self.tech_user,
            role_at_ack=RoleChoices.TECHNICIAN,
            note="ACK historique",
        )
        Comment.objects.create(
            incident=open_inc,
            user=self.tech_user,
            content="Commentaire historique",
        )
        closed_at = timezone.now()
        Incident.objects.filter(pk=open_inc.pk).update(
            status=Incident.Status.CLOSED,
            is_acknowledged=True,
            closed_at=closed_at,
            duration_seconds=120,
        )

        # Archivage autorisé sur incident CLOSED
        arch_resp = self.client.post(f"/api/incidents/{open_inc.id}/archive/")
        self.assertEqual(arch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(arch_resp.data["status"], Incident.Status.ARCHIVED)
        self.assertEqual(arch_resp.data["archived_by_username"], "manager_op")
        self.assertIsNotNone(arch_resp.data["archived_at"])
        self.assertEqual(arch_resp.data["duration_seconds"], 120)

        open_inc.refresh_from_db()
        self.assertEqual(open_inc.archived_by_id, self.manager_user.id)
        self.assertEqual(open_inc.acknowledgments.count(), 1)
        self.assertEqual(open_inc.comments.count(), 1)

        # Refus d'archiver une seconde fois un incident déjà ARCHIVED
        re_arch = self.client.post(f"/api/incidents/{open_inc.id}/archive/")
        self.assertEqual(re_arch.status_code, status.HTTP_400_BAD_REQUEST)

    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_ack_via_api_does_not_stop_notification_escalation(
        self, mock_send_mail, mock_telebot
    ):
        # Ouverture de l'incident via /post/ (alerte N1 TECHNICIAN)
        self.client.post("/post/", {"temperature": 10.0, "humidity": 50.0}, format="json")
        inc = Incident.objects.get()

        # ACK via /api/incidents/<id>/ack/
        self.client.login(username="tech_op", password="tech-password-123")
        ack_resp = self.client.post(
            f"/api/incidents/{inc.id}/ack/",
            {"note": "Vu par technicien"},
            format="json",
        )
        self.assertEqual(ack_resp.status_code, status.HTTP_201_CREATED)

        # Même après ACK, les relevés suivants (4..7) continuent d'alerter jusqu'à N3
        for temp in (10.2, 10.4, 10.6, 10.8, 11.0, 11.2):
            self.client.post("/post/", {"temperature": temp, "humidity": 50.0}, format="json")
        inc.refresh_from_db()
        self.assertEqual(inc.status, Incident.Status.OPEN)
        self.assertTrue(inc.is_acknowledged)
        self.assertEqual(inc.escalation_level, 3)
        self.assertEqual(
            Notification.objects.filter(
                incident=inc,
                notification_type=Notification.NotificationType.ALERT,
                delivery_status=Notification.DeliveryStatus.SENT,
            ).count(),
            24,
        )


@override_settings(**TEST_SETTINGS)
class DashboardFrontendAndSecurityTests(APITestCase):
    def setUp(self):
        self.frigo = Refrigerator.objects.get(code="FRIGO-01")
        self.tech_group, _ = Group.objects.get_or_create(name=RoleChoices.TECHNICIAN)
        self.user = User.objects.create_user(
            username="dash_tech",
            email="dash_tech@example.com",
            password="dash-password-123",
        )
        self.tech_group.user_set.add(self.user)

    def test_private_pages_and_read_apis_require_authentication(self):
        for url in ("/", "/dashboard/", "/archivage/"):
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, status.HTTP_302_FOUND, msg=url)
            self.assertTrue(resp["Location"].startswith("/login/"), msg=url)

        for url in (
            "/api/dashboard/",
            "/api/measurements/",
            "/api/measurements/export/csv/",
            "/api/incidents/",
        ):
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN, msg=url)

    def test_login_page_and_authenticated_dashboard_navigation_and_theme(self):
        login_get = self.client.get("/login/")
        self.assertEqual(login_get.status_code, status.HTTP_200_OK)
        self.assertIn("csrftoken", login_get.cookies)
        login_html = login_get.content.decode("utf-8")
        self.assertIn("toggle-password-btn", login_html)
        self.assertIn("login-theme-toggle", login_html)
        self.assertNotIn("temp-chart", login_html)
        self.assertNotIn("measurements-table-body", login_html)
        self.assertNotIn("nav-links", login_html)

        bad_login = self.client.post(
            "/login/",
            {"username": "dash_tech", "password": "wrong-password"},
        )
        self.assertEqual(bad_login.status_code, status.HTTP_200_OK)
        self.assertIn("Identifiant ou mot de passe invalide.", bad_login.content.decode("utf-8"))

        login_post = self.client.post(
            "/login/",
            {"username": "dash_tech", "password": "dash-password-123", "next": "/archivage/"},
        )
        self.assertEqual(login_post.status_code, status.HTTP_302_FOUND)
        self.assertEqual(login_post["Location"], "/archivage/")

        arch_resp = self.client.get("/archivage/")
        self.assertEqual(arch_resp.status_code, status.HTTP_200_OK)
        arch_html = arch_resp.content.decode("utf-8")
        self.assertIn("Suivi", arch_html)
        self.assertIn("Archivage", arch_html)
        self.assertIn("theme-toggle-btn", arch_html)
        self.assertIn("dash_tech (TECHNICIAN)", arch_html)
        self.assertIn("Journal des notifications", arch_html)
        self.assertIn("archive-displayed-count", arch_html)

        logout_resp = self.client.get("/logout/")
        self.assertEqual(logout_resp.status_code, status.HTTP_302_FOUND)
        self.assertEqual(logout_resp["Location"], "/login/")

    def test_dashboard_html_renders_and_sets_csrf_cookie(self):
        self.client.force_login(self.user)
        for url in ("/", "/dashboard/"):
            response = self.client.get(url)
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            self.assertIn("csrftoken", response.cookies)
            html = response.content.decode("utf-8")
            self.assertIn("Cold Chain Monitoring", html)
            self.assertIn("Tableau de bord", html)
            self.assertIn("Surveillance thermique médicale", html)
            self.assertIn("IA expérimentale", html)
            self.assertIn("meas-prev-btn", html)
            self.assertIn("echarts.min.js", html)
            self.assertIn("dashboard.js", html)
            self.assertIn("dashboard.css", html)
            self.assertNotIn("login-modal", html)

    def test_incidents_list_endpoint_returns_acks_and_comments_and_filters(self):
        self.client.force_login(self.user)
        inc = Incident.objects.create(
            refrigerator=self.frigo,
            status=Incident.Status.OPEN,
            severity=Incident.Severity.HIGH_TEMP,
            trigger_temp=10.0,
            min_temp_observed=10.0,
            max_temp_observed=10.0,
        )
        Acknowledgment.objects.create(
            incident=inc,
            user=self.user,
            role_at_ack=RoleChoices.TECHNICIAN,
            note="Prise en charge UI",
        )
        Comment.objects.create(
            incident=inc,
            user=self.user,
            content="Commentaire UI",
        )

        resp_all = self.client.get("/api/incidents/?refrigerator=FRIGO-01")
        self.assertEqual(resp_all.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_all.data["count"], 1)
        row = resp_all.data["results"][0]
        self.assertEqual(row["id"], inc.id)
        self.assertEqual(len(row["acknowledgments"]), 1)
        self.assertEqual(row["acknowledgments"][0]["note"], "Prise en charge UI")
        self.assertEqual(len(row["comments"]), 1)
        self.assertEqual(row["comments"][0]["content"], "Commentaire UI")

        resp_closed = self.client.get("/api/incidents/?status=CLOSED")
        self.assertEqual(resp_closed.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_closed.data["count"], 0)

        resp_bad = self.client.get("/api/incidents/?status=INVALID")
        self.assertEqual(resp_bad.status_code, status.HTTP_400_BAD_REQUEST)

    def test_csrf_protection_enforced_on_operator_actions(self):
        inc = Incident.objects.create(
            refrigerator=self.frigo,
            status=Incident.Status.OPEN,
            severity=Incident.Severity.HIGH_TEMP,
            trigger_temp=10.0,
            min_temp_observed=10.0,
            max_temp_observed=10.0,
        )

        csrf_client = APIClient(enforce_csrf_checks=True)
        get_resp = csrf_client.get("/")
        csrf_token = get_resp.cookies["csrftoken"].value

        # Connexion avec CSRF valide
        login_resp = csrf_client.post(
            "/api/auth/login/",
            {"username": "dash_tech", "password": "dash-password-123"},
            format="json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK)
        csrf_token_after_login = login_resp.cookies.get("csrftoken")
        if csrf_token_after_login:
            csrf_token = csrf_token_after_login.value

        # POST sans X-CSRFToken -> 403 Forbidden
        no_csrf = csrf_client.post(
            f"/api/incidents/{inc.id}/ack/",
            {"note": "Sans CSRF"},
            format="json",
        )
        self.assertEqual(no_csrf.status_code, status.HTTP_403_FORBIDDEN)

        # POST avec X-CSRFToken valide -> 201 Created
        with_csrf = csrf_client.post(
            f"/api/incidents/{inc.id}/ack/",
            {"note": "Avec CSRF"},
            format="json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(with_csrf.status_code, status.HTTP_201_CREATED)


@override_settings(**TEST_SETTINGS)
class PredictionC1IntegrationTests(APITestCase):
    def setUp(self):
        clear_c1_model_cache()
        self.frigo = Refrigerator.objects.get(code="FRIGO-01")
        self.sensor = Sensor.objects.get(device_uid="esp8266-001")
        self.c1_user = User.objects.create_user(
            username="c1_reader",
            email="c1_reader@example.com",
            password="c1-password-123",
        )
        self.client.force_login(self.c1_user)

    def tearDown(self):
        clear_c1_model_cache()

    def _create_pair(
        self,
        delta,
        *,
        prev_temp=4.5,
        prev_hum=50.0,
        curr_temp=4.8,
        curr_hum=51.0,
        curr_time=None,
    ):
        base_time = curr_time or timezone.now().replace(microsecond=0)
        prev_m = Measurement.objects.create(
            refrigerator=self.frigo,
            sensor=self.sensor,
            temperature=prev_temp,
            humidity=prev_hum,
        )
        curr_m = Measurement.objects.create(
            refrigerator=self.frigo,
            sensor=self.sensor,
            temperature=curr_temp,
            humidity=curr_hum,
        )
        Measurement.objects.filter(pk=prev_m.pk).update(recorded_at=base_time - delta)
        Measurement.objects.filter(pk=curr_m.pk).update(recorded_at=base_time)
        prev_m.refresh_from_db()
        curr_m.refresh_from_db()
        return prev_m, curr_m

    def test_nominal_interval_setting_is_20_minutes(self):
        self.assertEqual(django_settings.MEASUREMENT_INTERVAL_MINUTES, 20)

    def test_prediction_succeeds_for_all_four_trained_frequencies(self):
        import pandas as pd

        artifact = load_c1_artifact()
        self.assertIsNotNone(artifact)
        fixed_curr = timezone.now().replace(microsecond=0)

        for freq_minutes in (1, 5, 10, 20):
            with self.subTest(freq_minutes=freq_minutes):
                Measurement.objects.filter(refrigerator=self.frigo).delete()
                prev_m, curr_m = self._create_pair(
                    timedelta(minutes=freq_minutes),
                    curr_time=fixed_curr,
                )

                vec = compute_c1_features_from_pair(
                    prev_m.recorded_at,
                    prev_m.temperature,
                    prev_m.humidity,
                    curr_m.recorded_at,
                    curr_m.temperature,
                    curr_m.humidity,
                )
                expected = float(
                    artifact["model"].predict(
                        pd.DataFrame([vec], columns=FEATURE_NAMES)
                    )[0]
                )

                pred = predict_temperature_15m(self.frigo)
                self.assertIsInstance(pred, float)
                self.assertAlmostEqual(pred, expected, places=10)

                resp = self.client.get("/api/dashboard/?refrigerator=FRIGO-01")
                self.assertEqual(resp.status_code, status.HTTP_200_OK)
                self.assertAlmostEqual(resp.data["prediction_15m"], expected, places=10)

    def test_dashboard_prediction_is_independent_of_chart_range_filter(self):
        curr_time = timezone.now().replace(microsecond=0) - timedelta(minutes=50)
        self._create_pair(timedelta(minutes=20), curr_time=curr_time)

        # La mesure précédente (t - 70 min) est hors ?range=1h, mais la prédiction doit rester disponible
        resp = self.client.get("/api/dashboard/?refrigerator=FRIGO-01&range=1h")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data["chart"]["timestamps"]), 1)
        self.assertIsInstance(resp.data["prediction_15m"], float)

    def test_unsupported_intervals_return_none_without_extrapolation(self):
        for delta in (
            timedelta(seconds=30),
            timedelta(minutes=7),
            timedelta(minutes=15),
            timedelta(minutes=20, seconds=15),
            timedelta(minutes=45),
        ):
            with self.subTest(delta=delta):
                Measurement.objects.filter(refrigerator=self.frigo).delete()
                self._create_pair(delta)
                self.assertIsNone(predict_temperature_15m(self.frigo))

                resp = self.client.get("/api/dashboard/?refrigerator=FRIGO-01")
                self.assertEqual(resp.status_code, status.HTTP_200_OK)
                self.assertIsNone(resp.data["prediction_15m"])
                self.assertIsNotNone(resp.data["latest_measurement"])

    def test_fewer_than_two_measurements_returns_none(self):
        self.assertIsNone(predict_temperature_15m(self.frigo))

        Measurement.objects.create(
            refrigerator=self.frigo,
            sensor=self.sensor,
            temperature=5.0,
            humidity=50.0,
        )
        self.assertIsNone(predict_temperature_15m(self.frigo))

        resp = self.client.get("/api/dashboard/?refrigerator=FRIGO-01")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIsNone(resp.data["prediction_15m"])

    def test_identical_or_reversed_timestamps_return_none(self):
        curr_time = timezone.now().replace(microsecond=0)
        # Dates strictement identiques (dt = 0)
        self._create_pair(timedelta(seconds=0), curr_time=curr_time)
        self.assertIsNone(predict_temperature_15m(self.frigo))

        # Cas défensif : dates inversées simulées directement sur le jeu retourné
        m_newer = Measurement(
            id=1,
            refrigerator=self.frigo,
            sensor=self.sensor,
            temperature=4.8,
            humidity=51.0,
            recorded_at=curr_time - timedelta(minutes=20),
        )
        m_older = Measurement(
            id=2,
            refrigerator=self.frigo,
            sensor=self.sensor,
            temperature=4.5,
            humidity=50.0,
            recorded_at=curr_time,
        )
        with patch("DHT.ml_service.Measurement.objects") as mock_mgr:
            mock_qs = mock_mgr.filter.return_value.only.return_value.order_by.return_value
            mock_qs.__getitem__.return_value = [m_newer, m_older]
            self.assertIsNone(predict_temperature_15m(self.frigo))

    def test_invalid_non_finite_values_return_none(self):
        curr_time = timezone.now().replace(microsecond=0)
        for bad_temp, bad_hum in ((float("nan"), 50.0), (5.0, float("inf"))):
            with self.subTest(bad_temp=bad_temp, bad_hum=bad_hum):
                m_curr = Measurement(
                    id=2,
                    refrigerator=self.frigo,
                    sensor=self.sensor,
                    temperature=bad_temp,
                    humidity=bad_hum,
                    recorded_at=curr_time,
                )
                m_prev = Measurement(
                    id=1,
                    refrigerator=self.frigo,
                    sensor=self.sensor,
                    temperature=4.5,
                    humidity=50.0,
                    recorded_at=curr_time - timedelta(minutes=20),
                )
                with patch("DHT.ml_service.Measurement.objects") as mock_mgr:
                    mock_qs = mock_mgr.filter.return_value.only.return_value.order_by.return_value
                    mock_qs.__getitem__.return_value = [m_curr, m_prev]
                    self.assertIsNone(predict_temperature_15m(self.frigo))

    def test_missing_or_invalid_artifact_returns_none_without_blocking_dashboard(self):
        self._create_pair(timedelta(minutes=20))
        inc = Incident.objects.create(
            refrigerator=self.frigo,
            status=Incident.Status.OPEN,
            severity=Incident.Severity.HIGH_TEMP,
            trigger_temp=9.5,
            min_temp_observed=9.5,
            max_temp_observed=9.5,
            out_of_range_count=1,
        )

        # 1. Artefact absent
        with tempfile.TemporaryDirectory() as tmp_dir:
            missing_path = Path(tmp_dir) / "does_not_exist.joblib"
            with override_settings(ML_MODEL_C1_PATH=missing_path):
                clear_c1_model_cache()
                resp = self.client.get("/api/dashboard/?refrigerator=FRIGO-01")

            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            self.assertIsNone(resp.data["prediction_15m"])
            self.assertEqual(resp.data["status"], "ALERT")
            self.assertEqual(resp.data["latest_measurement"]["temperature"], 4.8)
            self.assertEqual(resp.data["open_incident"]["id"], inc.id)
            self.assertEqual(len(resp.data["chart"]["timestamps"]), 2)
            self.assertEqual(len(resp.data["recent_measurements"]), 2)

            # 2. Artefact corrompu
            corrupt_path = Path(tmp_dir) / "corrupt.joblib"
            corrupt_path.write_bytes(b"not-a-joblib-file")
            with override_settings(ML_MODEL_C1_PATH=corrupt_path):
                clear_c1_model_cache()
                self.assertIsNone(predict_temperature_15m(self.frigo))

        # 3. Artefact avec schéma incompatible
        with patch("DHT.ml_service.joblib.load", return_value={"feature_names": ["wrong"]}):
            clear_c1_model_cache()
            self.assertIsNone(predict_temperature_15m(self.frigo))

        # 4. Erreur lors de model.predict() isolée
        broken_model = type("BrokenModel", (), {"predict": lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom"))})()
        with patch(
            "DHT.ml_service.load_c1_artifact",
            return_value={"model": broken_model, "feature_names": list(FEATURE_NAMES)},
        ):
            resp_err = self.client.get("/api/dashboard/?refrigerator=FRIGO-01")
            self.assertEqual(resp_err.status_code, status.HTTP_200_OK)
            self.assertIsNone(resp_err.data["prediction_15m"])
            self.assertEqual(resp_err.data["latest_measurement"]["temperature"], 4.8)

    def test_artifact_is_cached_in_memory_across_requests(self):
        self._create_pair(timedelta(minutes=20))
        real_load = __import__("joblib").load

        with patch("DHT.ml_service.joblib.load", side_effect=real_load) as mock_load:
            clear_c1_model_cache()
            r1 = self.client.get("/api/dashboard/?refrigerator=FRIGO-01")
            r2 = self.client.get("/api/dashboard/?refrigerator=FRIGO-01")
            self.assertEqual(r1.status_code, status.HTTP_200_OK)
            self.assertEqual(r2.status_code, status.HTTP_200_OK)
            self.assertIsNotNone(r1.data["prediction_15m"])
            self.assertAlmostEqual(r1.data["prediction_15m"], r2.data["prediction_15m"], places=10)
            self.assertEqual(mock_load.call_count, 1)


@override_settings(**TEST_SETTINGS)
class DjangoAdminConfigurationTests(APITestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username="admin_audit",
            email="admin@example.com",
            password="admin-password-123",
        )
        self.frigo = Refrigerator.objects.get(code="FRIGO-01")
        self.sensor = Sensor.objects.get(device_uid="esp8266-001")
        self.factory = RequestFactory()

    def test_all_dht_models_are_registered_in_admin(self):
        expected_models = {
            Refrigerator,
            Sensor,
            Measurement,
            Incident,
            Acknowledgment,
            Comment,
            Notification,
            OperatorProfile,
            Reglages,
        }
        registered_dht_models = {
            model
            for model in admin.site._registry
            if model._meta.app_label == "DHT"
        }
        self.assertEqual(registered_dht_models, expected_models)

    def test_read_only_log_models_forbid_add_change_and_delete_in_admin(self):
        meas = Measurement.objects.create(
            refrigerator=self.frigo,
            sensor=self.sensor,
            temperature=5.0,
            humidity=50.0,
        )
        inc = Incident.objects.create(
            refrigerator=self.frigo,
            status=Incident.Status.OPEN,
            severity=Incident.Severity.HIGH_TEMP,
            trigger_temp=9.5,
            min_temp_observed=9.5,
            max_temp_observed=9.5,
            out_of_range_count=1,
        )
        ack = Acknowledgment.objects.create(
            incident=inc,
            user=self.superuser,
            role_at_ack=RoleChoices.TECHNICIAN,
            note="ACK admin test",
        )
        comm = Comment.objects.create(
            incident=inc,
            user=self.superuser,
            content="Commentaire admin test",
        )
        notif = Notification.objects.create(
            incident=inc,
            recipient_user=self.superuser,
            notification_type=Notification.NotificationType.ALERT,
            escalation_level=1,
            recipient_role=RoleChoices.TECHNICIAN,
            channel=Notification.Channel.EMAIL,
            recipient_address="admin@example.com",
            message="Alerte",
            delivery_status=Notification.DeliveryStatus.PENDING,
        )

        request = self.factory.get("/admin/")
        request.user = self.superuser
        self.client.force_login(self.superuser)

        log_objects = (meas, inc, ack, comm, notif)
        for obj in log_objects:
            model = type(obj)
            model_admin = admin.site._registry[model]
            model_name = model._meta.model_name
            with self.subTest(model=model_name):
                self.assertFalse(model_admin.has_add_permission(request))
                self.assertFalse(model_admin.has_change_permission(request, obj))
                self.assertFalse(model_admin.has_delete_permission(request, obj))

                list_resp = self.client.get(f"/admin/DHT/{model_name}/")
                self.assertEqual(list_resp.status_code, status.HTTP_200_OK)

                view_resp = self.client.get(f"/admin/DHT/{model_name}/{obj.pk}/change/")
                self.assertEqual(view_resp.status_code, status.HTTP_200_OK)

                add_resp = self.client.get(f"/admin/DHT/{model_name}/add/")
                self.assertEqual(add_resp.status_code, status.HTTP_403_FORBIDDEN)

                post_edit = self.client.post(f"/admin/DHT/{model_name}/{obj.pk}/change/", {})
                self.assertEqual(post_edit.status_code, status.HTTP_403_FORBIDDEN)

                del_resp = self.client.post(f"/admin/DHT/{model_name}/{obj.pk}/delete/", {"post": "yes"})
                self.assertEqual(del_resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_incident_inlines_are_strictly_read_only(self):
        incident_admin = admin.site._registry[Incident]
        self.assertEqual(
            tuple(incident_admin.inlines),
            (AcknowledgmentInline, CommentInline),
        )
        request = self.factory.get("/admin/")
        request.user = self.superuser
        for inline_cls in incident_admin.inlines:
            inline = inline_cls(Incident, admin.site)
            self.assertFalse(inline.can_delete)
            self.assertFalse(inline.has_add_permission(request))
            self.assertFalse(inline.has_change_permission(request))
            self.assertFalse(inline.has_delete_permission(request))

    def test_refrigerator_admin_validates_min_temp_lt_max_temp(self):
        bad_form = RefrigeratorAdminForm(
            data={
                "code": "FRIGO-BAD",
                "name": "Frigo Invalide",
                "location": "Labo",
                "min_temp": 8.0,
                "max_temp": 8.0,
                "is_active": True,
            }
        )
        self.assertFalse(bad_form.is_valid())
        self.assertIn(
            "La température minimale doit être strictement inférieure à la température maximale.",
            str(bad_form.errors),
        )

        self.client.force_login(self.superuser)
        resp_invalid = self.client.post(
            "/admin/DHT/refrigerator/add/",
            {
                "code": "FRIGO-BAD",
                "name": "Frigo Invalide",
                "location": "Labo",
                "min_temp": "9.0",
                "max_temp": "4.0",
                "is_active": "on",
            },
        )
        self.assertEqual(resp_invalid.status_code, status.HTTP_200_OK)
        self.assertContains(
            resp_invalid,
            "La température minimale doit être strictement inférieure à la température maximale.",
        )
        self.assertFalse(Refrigerator.objects.filter(code="FRIGO-BAD").exists())

        resp_valid = self.client.post(
            "/admin/DHT/refrigerator/add/",
            {
                "code": "FRIGO-02",
                "name": "Réfrigérateur 2",
                "location": "Annexe",
                "min_temp": "2.0",
                "max_temp": "8.0",
                "is_active": "on",
            },
        )
        self.assertEqual(resp_valid.status_code, status.HTTP_302_FOUND)
        self.assertTrue(Refrigerator.objects.filter(code="FRIGO-02").exists())

    def test_sensor_admin_allows_creating_sensor_with_read_only_timestamps(self):
        sensor_admin = admin.site._registry[Sensor]
        self.assertEqual(sensor_admin.readonly_fields, ("last_seen_at", "created_at"))

        self.client.force_login(self.superuser)
        list_resp = self.client.get("/admin/DHT/sensor/")
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)

        add_resp = self.client.post(
            "/admin/DHT/sensor/add/",
            {
                "refrigerator": self.frigo.pk,
                "device_uid": "esp8266-099",
                "sensor_type": "DHT11",
                "is_active": "on",
            },
        )
        self.assertEqual(add_resp.status_code, status.HTTP_302_FOUND)
        created_sensor = Sensor.objects.get(device_uid="esp8266-099")
        self.assertEqual(created_sensor.refrigerator_id, self.frigo.pk)
        self.assertIsNone(created_sensor.last_seen_at)


@override_settings(**TEST_SETTINGS)
class UsersAndGroupsParityTests(APITestCase):
    def setUp(self):
        self.frigo = Refrigerator.objects.get(code="FRIGO-01")

    def test_ensure_role_groups_is_idempotent_with_no_differentiated_permissions(self):
        existing_custom = Group.objects.create(name="CUSTOM_KEEP")
        ensure_role_groups()
        ensure_role_groups()

        expected_names = {
            RoleChoices.TECHNICIAN,
            RoleChoices.MANAGER,
            RoleChoices.CEO,
        }
        role_groups = Group.objects.filter(name__in=expected_names)
        self.assertEqual(role_groups.count(), 3)
        self.assertTrue(Group.objects.filter(pk=existing_custom.pk).exists())
        for grp in role_groups:
            self.assertEqual(grp.permissions.count(), 0)

    def test_django_admin_allows_creating_user_and_assigning_role_groups(self):
        ensure_role_groups()
        superuser = User.objects.create_superuser(
            username="admin_users",
            email="admin_users@example.com",
            password="admin-password-123",
        )
        self.client.force_login(superuser)

        self.assertIn(User, admin.site._registry)
        self.assertIn(Group, admin.site._registry)
        self.assertEqual(self.client.get("/admin/auth/user/").status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get("/admin/auth/group/").status_code, status.HTTP_200_OK)

        add_resp = self.client.post(
            "/admin/auth/user/add/",
            {
                "username": "op_manager",
                "usable_password": "true",
                "password1": "ComplexPass123!",
                "password2": "ComplexPass123!",
            },
        )
        self.assertEqual(add_resp.status_code, status.HTTP_302_FOUND)
        op_user = User.objects.get(username="op_manager")

        manager_group = Group.objects.get(name=RoleChoices.MANAGER)
        change_resp = self.client.post(
            f"/admin/auth/user/{op_user.pk}/change/",
            {
                "username": "op_manager",
                "first_name": "",
                "last_name": "",
                "email": "op_manager@example.com",
                "is_active": "on",
                "date_joined_0": op_user.date_joined.strftime("%Y-%m-%d"),
                "date_joined_1": op_user.date_joined.strftime("%H:%M:%S"),
                "groups": [str(manager_group.pk)],
            },
        )
        self.assertEqual(change_resp.status_code, status.HTTP_302_FOUND)
        op_user.refresh_from_db()
        self.assertTrue(op_user.groups.filter(name=RoleChoices.MANAGER).exists())

        self.client.logout()
        login_resp = self.client.post(
            "/api/auth/login/",
            {"username": "op_manager", "password": "ComplexPass123!"},
            format="json",
        )
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(login_resp.data["role"], RoleChoices.MANAGER)

    def test_all_three_roles_have_equal_functional_capabilities(self):
        ensure_role_groups()
        roles = (RoleChoices.TECHNICIAN, RoleChoices.MANAGER, RoleChoices.CEO)

        for idx, role in enumerate(roles, start=1):
            with self.subTest(role=role):
                username = f"user_{role.lower()}"
                user = User.objects.create_user(
                    username=username,
                    email=f"{username}@example.com",
                    password="RolePassword123!",
                )
                user.groups.add(Group.objects.get(name=role))

                open_inc = Incident.objects.create(
                    refrigerator=self.frigo,
                    status=Incident.Status.OPEN,
                    severity=Incident.Severity.HIGH_TEMP,
                    trigger_temp=10.0,
                    min_temp_observed=10.0,
                    max_temp_observed=10.0,
                    out_of_range_count=1,
                )

                self.client.force_login(user)

                dash_resp = self.client.get("/api/dashboard/")
                self.assertEqual(dash_resp.status_code, status.HTTP_200_OK)

                ack_resp = self.client.post(
                    f"/api/incidents/{open_inc.pk}/ack/",
                    {"note": f"ACK par {role}"},
                    format="json",
                )
                self.assertEqual(ack_resp.status_code, status.HTTP_201_CREATED)
                self.assertEqual(ack_resp.data["role_at_ack"], role)

                comm_resp = self.client.post(
                    f"/api/incidents/{open_inc.pk}/comment/",
                    {"content": f"Commentaire par {role}"},
                    format="json",
                )
                self.assertEqual(comm_resp.status_code, status.HTTP_201_CREATED)

                closed_at = timezone.now()
                Incident.objects.filter(pk=open_inc.pk).update(
                    status=Incident.Status.CLOSED,
                    is_acknowledged=True,
                    closed_at=closed_at,
                    duration_seconds=30 * idx,
                )
                arch_resp = self.client.post(f"/api/incidents/{open_inc.pk}/archive/")
                self.assertEqual(arch_resp.status_code, status.HTTP_200_OK)
                self.assertEqual(arch_resp.data["status"], Incident.Status.ARCHIVED)

    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_escalation_delays_and_role_routing_with_mocks(
        self, mock_send_mail, mock_telebot
    ):
        self.assertEqual(
            ESCALATION_COUNT_RULES,
            (
                (1, 3, 1, (RoleChoices.TECHNICIAN,)),
                (4, 6, 2, (RoleChoices.TECHNICIAN, RoleChoices.MANAGER)),
                (7, None, 3, (RoleChoices.TECHNICIAN, RoleChoices.MANAGER, RoleChoices.CEO)),
            ),
        )
        self.assertEqual(resolve_escalation_for_count(3), (1, (RoleChoices.TECHNICIAN,)))
        self.assertEqual(
            resolve_escalation_for_count(4),
            (2, (RoleChoices.TECHNICIAN, RoleChoices.MANAGER)),
        )
        self.assertEqual(
            resolve_escalation_for_count(7),
            (3, (RoleChoices.TECHNICIAN, RoleChoices.MANAGER, RoleChoices.CEO)),
        )
        ensure_role_groups()

        tech = User.objects.create_user(username="t1", email="t1@example.com", password="p")
        mgr = User.objects.create_user(username="m1", email="m1@example.com", password="p")
        ceo = User.objects.create_user(username="c1", email="c1@example.com", password="p")
        tech.groups.add(Group.objects.get(name=RoleChoices.TECHNICIAN))
        mgr.groups.add(Group.objects.get(name=RoleChoices.MANAGER))
        ceo.groups.add(Group.objects.get(name=RoleChoices.CEO))

        self.assertEqual(get_email_recipients(RoleChoices.TECHNICIAN), [("t1@example.com", tech)])
        self.assertEqual(get_email_recipients(RoleChoices.MANAGER), [("m1@example.com", mgr)])
        self.assertEqual(get_email_recipients(RoleChoices.CEO), [("c1@example.com", ceo)])
        self.assertEqual(get_telegram_recipients(RoleChoices.TECHNICIAN), [("1001", None)])
        self.assertEqual(get_telegram_recipients(RoleChoices.MANAGER), [("1002", None)])
        self.assertEqual(get_telegram_recipients(RoleChoices.CEO), [("1003", None)])

        inc = Incident.objects.create(
            refrigerator=self.frigo,
            status=Incident.Status.OPEN,
            severity=Incident.Severity.HIGH_TEMP,
            trigger_temp=10.5,
            min_temp_observed=10.5,
            max_temp_observed=10.5,
            out_of_range_count=7,
        )
        sent = process_incident_escalations(inc)
        self.assertEqual(sent, 6)
        self.assertEqual(mock_send_mail.call_count, 3)
        self.assertEqual(mock_telebot.return_value.send_message.call_count, 3)


class MqttConfigurationStep1Tests(APITestCase):
    def test_paho_mqtt_importable_and_default_settings_loaded(self):
        import paho.mqtt.client as mqtt
        from projet.settings import _get_int_env

        self.assertTrue(hasattr(mqtt, "Client"))
        self.assertEqual(django_settings.MQTT_BROKER_HOST, "127.0.0.1")
        self.assertEqual(django_settings.MQTT_BROKER_PORT, 1883)
        self.assertEqual(django_settings.MQTT_TOPIC, "coldchain/measurements")
        self.assertEqual(django_settings.MQTT_QOS, 0)
        self.assertEqual(django_settings.MQTT_KEEPALIVE, 60)
        self.assertEqual(django_settings.MQTT_CLIENT_ID, "coldchain-django-subscriber")
        with patch.dict("os.environ", {"MQTT_BROKER_PORT": ""}, clear=False):
            self.assertEqual(_get_int_env("MQTT_BROKER_PORT", 1883), 1883)


@override_settings(**TEST_SETTINGS)
class SharedIngestionServiceTests(APITestCase):
    def setUp(self):
        self.frigo = Refrigerator.objects.get(code="FRIGO-01")
        self.sensor = Sensor.objects.get(device_uid="esp8266-001")

    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_ingest_measurement_updates_sensor_and_manages_incident_lifecycle(
        self, mock_send_mail, mock_telebot
    ):
        # 1. Ouverture LOW_TEMP avec device_uid explicite
        m1 = ingest_measurement(
            temperature=1.2,
            humidity=52.0,
            device_uid="esp8266-001",
            allow_default_device=False,
        )
        self.sensor.refresh_from_db()
        self.assertEqual(m1.refrigerator_id, self.frigo.id)
        self.assertEqual(m1.sensor_id, self.sensor.id)
        self.assertEqual(self.sensor.last_seen_at, m1.recorded_at)
        inc = Incident.objects.get()
        self.assertEqual(inc.status, Incident.Status.OPEN)
        self.assertEqual(inc.severity, Incident.Severity.LOW_TEMP)
        self.assertEqual(mock_send_mail.call_count, 1)
        self.assertEqual(mock_telebot.return_value.send_message.call_count, 1)

        # 2. Mise à jour de l'incident ouvert (passage HIGH_TEMP)
        ingest_measurement(temperature=9.4, humidity=54.0, device_uid="esp8266-001")
        inc.refresh_from_db()
        self.assertEqual(inc.status, Incident.Status.OPEN)
        self.assertEqual(inc.severity, Incident.Severity.HIGH_TEMP)
        self.assertEqual(inc.out_of_range_count, 2)
        self.assertEqual(inc.min_temp_observed, 1.2)
        self.assertEqual(inc.max_temp_observed, 9.4)

        # 3. Fermeture automatique et notification de résolution mockée
        ingest_measurement(temperature=5.0, humidity=50.0, device_uid="esp8266-001")
        inc.refresh_from_db()
        self.assertEqual(inc.status, Incident.Status.CLOSED)
        self.assertIsNotNone(inc.closed_at)
        self.assertIsNotNone(inc.duration_seconds)
        self.assertEqual(mock_send_mail.call_count, 3)
        self.assertEqual(mock_telebot.return_value.send_message.call_count, 3)

    def test_ingest_measurement_rejects_unknown_inactive_and_invalid_inputs(self):
        with self.assertRaises(SensorNotFoundError):
            ingest_measurement(temperature=5.0, humidity=50.0, device_uid="unknown-999")

        with self.assertRaises(InactiveEntityError) as ctx_req:
            ingest_measurement(
                temperature=5.0,
                humidity=50.0,
                device_uid=None,
                allow_default_device=False,
            )
        self.assertEqual(ctx_req.exception.field, "device_uid")

        with self.assertRaises(InactiveEntityError) as ctx_nan:
            ingest_measurement(
                temperature=float("nan"),
                humidity=50.0,
                device_uid="esp8266-001",
            )
        self.assertEqual(ctx_nan.exception.field, "temperature")

        self.sensor.is_active = False
        self.sensor.save(update_fields=["is_active"])
        with self.assertRaises(InactiveEntityError) as ctx_sensor:
            ingest_measurement(temperature=5.0, humidity=50.0, device_uid="esp8266-001")
        self.assertEqual(ctx_sensor.exception.field, "device_uid")

        self.sensor.is_active = True
        self.sensor.save(update_fields=["is_active"])
        self.frigo.is_active = False
        self.frigo.save(update_fields=["is_active"])
        with self.assertRaises(InactiveEntityError) as ctx_fridge:
            ingest_measurement(temperature=5.0, humidity=50.0, device_uid="esp8266-001")
        self.assertEqual(ctx_fridge.exception.field, "refrigerator")

        self.assertEqual(Measurement.objects.count(), 0)
        self.assertEqual(Incident.objects.count(), 0)

    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_ingest_measurement_isolates_notification_failures(
        self, mock_send_mail, mock_telebot
    ):
        mock_send_mail.side_effect = RuntimeError("SMTP unavailable")
        mock_telebot.return_value.send_message.side_effect = RuntimeError("Telegram unavailable")

        m = ingest_measurement(temperature=10.5, humidity=55.0, device_uid="esp8266-001")
        self.assertEqual(Measurement.objects.count(), 1)
        self.assertEqual(m.temperature, 10.5)
        self.assertEqual(Incident.objects.filter(status=Incident.Status.OPEN).count(), 1)


class MqttPayloadValidationStep3Tests(APITestCase):
    def test_valid_mqtt_json_payload_bytes_and_str(self):
        parsed_str = parse_mqtt_measurement_payload(
            '{"temperature": 5.2, "humidity": 65.0, "device_uid": " esp8266-001 "}'
        )
        self.assertEqual(
            parsed_str,
            {"temperature": 5.2, "humidity": 65.0, "device_uid": "esp8266-001"},
        )

        parsed_bytes = parse_mqtt_measurement_payload(
            b'{"temperature": -10, "humidity": 120, "device_uid": "esp8266-001"}'
        )
        self.assertEqual(
            parsed_bytes,
            {"temperature": -10.0, "humidity": 120.0, "device_uid": "esp8266-001"},
        )

    def test_invalid_json_or_non_utf8_rejected(self):
        for bad_raw in ("{bad json", "", b"\xff\xfe", 123, None):
            with self.subTest(bad_raw=bad_raw):
                with self.assertRaises(MqttPayloadError) as ctx:
                    parse_mqtt_measurement_payload(bad_raw)
                self.assertEqual(ctx.exception.field, "payload")

    def test_non_object_json_rejected(self):
        for non_obj in ("[1, 2, 3]", '"hello"', "42", "true", "null"):
            with self.subTest(non_obj=non_obj):
                with self.assertRaises(MqttPayloadError) as ctx:
                    parse_mqtt_measurement_payload(non_obj)
                self.assertEqual(ctx.exception.field, "payload")

    def test_missing_required_fields_rejected(self):
        for missing_field, raw in (
            ("temperature", '{"humidity": 65.0, "device_uid": "esp8266-001"}'),
            ("humidity", '{"temperature": 5.2, "device_uid": "esp8266-001"}'),
            ("device_uid", '{"temperature": 5.2, "humidity": 65.0}'),
        ):
            with self.subTest(missing_field=missing_field):
                with self.assertRaises(MqttPayloadError) as ctx:
                    parse_mqtt_measurement_payload(raw)
                self.assertEqual(ctx.exception.field, missing_field)

    def test_boolean_string_nan_and_infinite_values_rejected(self):
        bad_cases = (
            ("temperature", '{"temperature": true, "humidity": 65.0, "device_uid": "esp8266-001"}'),
            ("humidity", '{"temperature": 5.2, "humidity": false, "device_uid": "esp8266-001"}'),
            ("temperature", '{"temperature": "5.2", "humidity": 65.0, "device_uid": "esp8266-001"}'),
            ("humidity", '{"temperature": 5.2, "humidity": "65.0", "device_uid": "esp8266-001"}'),
            ("payload", '{"temperature": NaN, "humidity": 65.0, "device_uid": "esp8266-001"}'),
            ("payload", '{"temperature": 5.2, "humidity": Infinity, "device_uid": "esp8266-001"}'),
            ("payload", '{"temperature": -Infinity, "humidity": 65.0, "device_uid": "esp8266-001"}'),
            ("temperature", '{"temperature": null, "humidity": 65.0, "device_uid": "esp8266-001"}'),
        )
        for expected_field, raw in bad_cases:
            with self.subTest(raw=raw):
                with self.assertRaises(InactiveEntityError) as ctx:
                    parse_mqtt_measurement_payload(raw)
                self.assertEqual(ctx.exception.field, expected_field)

    def test_empty_or_wrong_type_device_uid_rejected(self):
        for raw in (
            '{"temperature": 5.2, "humidity": 65.0, "device_uid": ""}',
            '{"temperature": 5.2, "humidity": 65.0, "device_uid": "   "}',
            '{"temperature": 5.2, "humidity": 65.0, "device_uid": 101}',
            '{"temperature": 5.2, "humidity": 65.0, "device_uid": null}',
            '{"temperature": 5.2, "humidity": 65.0, "device_uid": true}',
        ):
            with self.subTest(raw=raw):
                with self.assertRaises(InactiveEntityError) as ctx:
                    parse_mqtt_measurement_payload(raw)
                self.assertEqual(ctx.exception.field, "device_uid")


@override_settings(**TEST_SETTINGS)
class MqttSubscriberStep4Tests(APITestCase):
    def setUp(self):
        self.frigo = Refrigerator.objects.get(code="FRIGO-01")
        self.sensor = Sensor.objects.get(device_uid="esp8266-001")

    @patch("DHT.mqtt_subscriber.mqtt.Client")
    def test_build_client_subscribes_to_coldchain_topic_with_qos0_and_handles_disconnects(
        self, mock_client_cls
    ):
        import paho.mqtt.client as mqtt

        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client

        client = build_mqtt_client()
        self.assertIs(client, mock_client)
        mock_client_cls.assert_called_once_with(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id="coldchain-django-subscriber",
            reconnect_on_failure=True,
        )

        # Connexion acceptée (reason_code = 0) -> abonnement topic & QoS 0
        client.on_connect(mock_client, None, None, 0, None)
        mock_client.subscribe.assert_called_once_with("coldchain/measurements", qos=0)

        # Connexion refusée -> aucun abonnement
        mock_client.subscribe.reset_mock()
        client.on_connect(mock_client, None, None, 5, None)
        mock_client.subscribe.assert_not_called()

        # Déconnexions propre et inattendue -> ne relancent pas de nouvelle boucle
        client.on_disconnect(mock_client, None, None, 0, None)
        client.on_disconnect(mock_client, None, None, 7, None)
        mock_client.loop_forever.assert_not_called()
        mock_client.loop_start.assert_not_called()

    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    @patch("DHT.mqtt_subscriber.mqtt.Client")
    def test_on_message_ingests_valid_payload_via_shared_service_with_mocks(
        self, mock_client_cls, mock_send_mail, mock_telebot
    ):
        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client

        client = build_mqtt_client()
        msg = SimpleNamespace(
            topic="coldchain/measurements",
            payload=b'{"temperature": 10.2, "humidity": 58.0, "device_uid": "esp8266-001"}',
        )
        client.on_message(mock_client, None, msg)

        self.sensor.refresh_from_db()
        self.assertEqual(Measurement.objects.count(), 1)
        m = Measurement.objects.get()
        self.assertEqual(m.temperature, 10.2)
        self.assertEqual(m.humidity, 58.0)
        self.assertEqual(m.sensor_id, self.sensor.id)
        self.assertEqual(self.sensor.last_seen_at, m.recorded_at)
        self.assertEqual(Incident.objects.filter(status=Incident.Status.OPEN).count(), 1)
        mock_send_mail.assert_called_once()
        mock_telebot.return_value.send_message.assert_called_once()

    @patch("DHT.mqtt_subscriber.ingest_measurement")
    def test_invalid_payload_does_not_call_ingest_measurement(self, mock_ingest):
        result = process_mqtt_message(
            b'{"temperature": "not-a-number", "humidity": 50.0, "device_uid": "esp8266-001"}',
            topic="coldchain/measurements",
        )
        self.assertIsNone(result)
        mock_ingest.assert_not_called()
        self.assertEqual(Measurement.objects.count(), 0)

    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    @patch("DHT.mqtt_subscriber.close_old_connections")
    @patch("DHT.mqtt_subscriber.mqtt.Client")
    def test_ingestion_error_is_isolated_and_subsequent_valid_messages_still_process(
        self, mock_client_cls, mock_close_old, mock_send_mail, mock_telebot
    ):
        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client
        client = build_mqtt_client()

        # Message 1 : capteur inconnu -> ignoré proprement sans lever d'exception
        client.on_message(
            mock_client,
            None,
            SimpleNamespace(
                topic="coldchain/measurements",
                payload=b'{"temperature": 5.0, "humidity": 50.0, "device_uid": "unknown-sensor"}',
            ),
        )
        self.assertEqual(Measurement.objects.count(), 0)

        # Message 2 : erreur DB inattendue simulée -> isolée sans arrêter le subscriber
        with patch("DHT.mqtt_subscriber.ingest_measurement", side_effect=RuntimeError("DB locked")):
            client.on_message(
                mock_client,
                None,
                SimpleNamespace(
                    topic="coldchain/measurements",
                    payload=b'{"temperature": 5.0, "humidity": 50.0, "device_uid": "esp8266-001"}',
                ),
            )
        self.assertEqual(Measurement.objects.count(), 0)

        # Message 3 : message valide suivant toujours traité normalement
        client.on_message(
            mock_client,
            None,
            SimpleNamespace(
                topic="coldchain/measurements",
                payload=b'{"temperature": 5.4, "humidity": 51.0, "device_uid": "esp8266-001"}',
            ),
        )
        self.assertEqual(Measurement.objects.count(), 1)
        self.assertEqual(Measurement.objects.get().temperature, 5.4)
        self.assertGreaterEqual(mock_close_old.call_count, 6)

    @patch("DHT.mqtt_subscriber.close_old_connections")
    @patch("DHT.mqtt_subscriber.mqtt.Client")
    def test_run_mqtt_subscriber_command_connects_and_stops_cleanly_on_ctrl_c(
        self, mock_client_cls, mock_close_old
    ):
        mock_client = MagicMock()
        mock_client.loop_forever.side_effect = KeyboardInterrupt()
        mock_client_cls.return_value = mock_client

        out = StringIO()
        call_command("run_mqtt_subscriber", stdout=out)

        mock_client.connect.assert_called_once_with("127.0.0.1", 1883, keepalive=60)
        mock_client.loop_forever.assert_called_once_with()
        mock_client.disconnect.assert_called_once_with()


class Step1ModelsSettingsAndDemoTests(APITestCase):
    def test_reglages_singleton_defaults_and_admin_validation(self):
        from .admin import ReglagesAdminForm

        solo = Reglages.get_solo()
        self.assertEqual(solo.pk, 1)
        self.assertEqual(solo.t_min, 2.0)
        self.assertEqual(solo.t_max, 8.0)
        self.assertEqual(solo.periode, 1200)
        self.assertFalse(solo.mode_simulation)
        self.assertFalse(solo.alertes_reelles)

        second = Reglages(t_min=3.0, t_max=7.0, periode=600)
        second.save()
        self.assertEqual(second.pk, 1)
        self.assertEqual(Reglages.objects.count(), 1)

        bad_form = ReglagesAdminForm(
            data={"t_min": 8.0, "t_max": 2.0, "periode": 0}
        )
        self.assertFalse(bad_form.is_valid())

        superuser = User.objects.create_superuser(
            username="step1_admin",
            email="step1_admin@example.com",
            password="admin-password-123",
        )
        req = RequestFactory().get("/admin/")
        req.user = superuser
        reg_admin = admin.site._registry[Reglages]
        self.assertFalse(reg_admin.has_add_permission(req))
        self.assertFalse(reg_admin.has_delete_permission(req, solo))

    def test_acknowledgment_unique_per_incident_and_role(self):
        from django.db import IntegrityError

        frigo = Refrigerator.objects.get(code="FRIGO-01")
        user1 = User.objects.create_user(username="t_u1", password="pwd")
        user2 = User.objects.create_user(username="t_u2", password="pwd")
        inc = Incident.objects.create(
            refrigerator=frigo,
            source=MeasurementSource.REAL,
            status=Incident.Status.OPEN,
            severity=Incident.Severity.HIGH_TEMP,
            trigger_temp=10.0,
            min_temp_observed=10.0,
            max_temp_observed=10.0,
            out_of_range_count=1,
        )
        Acknowledgment.objects.create(
            incident=inc, user=user1, role_at_ack=RoleChoices.TECHNICIAN
        )
        with self.assertRaises(IntegrityError):
            Acknowledgment.objects.create(
                incident=inc, user=user2, role_at_ack=RoleChoices.TECHNICIAN
            )

    def test_open_incidents_isolated_by_source(self):
        frigo = Refrigerator.objects.get(code="FRIGO-01")
        inc_real = Incident.objects.create(
            refrigerator=frigo,
            source=MeasurementSource.REAL,
            status=Incident.Status.OPEN,
            severity=Incident.Severity.HIGH_TEMP,
            trigger_temp=9.5,
            min_temp_observed=9.5,
            max_temp_observed=9.5,
            out_of_range_count=1,
        )
        inc_sim = Incident.objects.create(
            refrigerator=frigo,
            source=MeasurementSource.SIMULATION,
            status=Incident.Status.OPEN,
            severity=Incident.Severity.HIGH_TEMP,
            trigger_temp=10.2,
            min_temp_observed=10.2,
            max_temp_observed=10.2,
            out_of_range_count=1,
        )
        self.assertNotEqual(inc_real.pk, inc_sim.pk)

    def test_create_demo_accounts_requires_env_passwords_and_is_idempotent(self):
        import os
        from django.core.management import CommandError

        env_clean = {
            "DEMO_TECH_PASSWORD": "",
            "DEMO_MANAGER_PASSWORD": "",
            "DEMO_CEO_PASSWORD": "",
        }
        with patch.dict(os.environ, env_clean, clear=False):
            with self.assertRaises(CommandError):
                call_command("create_demo_accounts")

        env_valid = {
            "DEMO_TECH_USERNAME": "tech_demo_test",
            "DEMO_TECH_EMAIL": "tech.demo@example.com",
            "DEMO_TECH_PASSWORD": "demo-tech-pass-123",
            "TELEGRAM_TECHNICIAN_CHAT_ID": "111001",
            "DEMO_MANAGER_USERNAME": "mgr_demo_test",
            "DEMO_MANAGER_EMAIL": "mgr.demo@example.com",
            "DEMO_MANAGER_PASSWORD": "demo-mgr-pass-123",
            "TELEGRAM_MANAGER_CHAT_ID": "111002",
            "DEMO_CEO_USERNAME": "ceo_demo_test",
            "DEMO_CEO_EMAIL": "ceo.demo@example.com",
            "DEMO_CEO_PASSWORD": "demo-ceo-pass-123",
            "TELEGRAM_CEO_CHAT_ID": "111003",
        }
        with patch.dict(os.environ, env_valid, clear=False):
            call_command("create_demo_accounts", stdout=StringIO())
            call_command("create_demo_accounts", stdout=StringIO())

        tech = User.objects.get(username="tech_demo_test")
        self.assertTrue(tech.check_password("demo-tech-pass-123"))
        self.assertEqual(tech.operator_profile.role, RoleChoices.TECHNICIAN)
        self.assertEqual(tech.operator_profile.telegram_chat_id, "111001")
        self.assertEqual(User.objects.get(username="mgr_demo_test").operator_profile.telegram_chat_id, "111002")
        self.assertEqual(User.objects.get(username="ceo_demo_test").operator_profile.telegram_chat_id, "111003")


class Step3SensorAPITests(APITestCase):
    def test_api_releves_rejects_missing_or_invalid_api_key(self):
        with override_settings(SENSOR_API_KEY="secret-sensor-key-123"):
            no_key = self.client.post(
                "/api/releves/",
                {"temperature": 5.0, "humidity": 65.0},
                format="json",
            )
            self.assertEqual(no_key.status_code, status.HTTP_401_UNAUTHORIZED)

            bad_key = self.client.post(
                "/api/releves/",
                {"temperature": 5.0, "humidity": 65.0},
                format="json",
                HTTP_X_API_KEY="wrong-key",
            )
            self.assertEqual(bad_key.status_code, status.HTTP_401_UNAUTHORIZED)

        with override_settings(SENSOR_API_KEY=""):
            unconfigured = self.client.post(
                "/api/releves/",
                {"temperature": 5.0, "humidity": 65.0},
                format="json",
                HTTP_X_API_KEY="anything",
            )
            self.assertEqual(unconfigured.status_code, status.HTTP_401_UNAUTHORIZED)

        self.assertEqual(Measurement.objects.count(), 0)

    def test_api_releves_rejects_impossible_values_and_missing_fields(self):
        with override_settings(SENSOR_API_KEY="secret-sensor-key-123"):
            for payload in (
                {"humidity": 50.0},
                {"temperature": 5.0},
                {"temperature": -51.0, "humidity": 50.0},
                {"temperature": 105.0, "humidity": 50.0},
                {"temperature": 5.0, "humidity": -0.5},
                {"temperature": 5.0, "humidity": 100.5},
            ):
                resp = self.client.post(
                    "/api/releves/",
                    payload,
                    format="json",
                    HTTP_X_API_KEY="secret-sensor-key-123",
                )
                self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST, msg=payload)

        self.assertEqual(Measurement.objects.count(), 0)

    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_api_releves_creates_real_measurement_and_returns_period(
        self, mock_send_mail, mock_telebot
    ):
        reg = Reglages.get_solo()
        reg.periode = 1200
        reg.save()

        with override_settings(SENSOR_API_KEY="secret-sensor-key-123"):
            resp = self.client.post(
                "/api/releves/",
                {"temperature": 5.2, "humidity": 68.0},
                format="json",
                HTTP_X_API_KEY="secret-sensor-key-123",
            )

        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data["source"], MeasurementSource.REAL)
        self.assertEqual(resp.data["periode"], 1200)
        self.assertEqual(resp.data["period_seconds"], 1200)
        self.assertEqual(Measurement.objects.count(), 1)
        self.assertEqual(Measurement.objects.get().source, MeasurementSource.REAL)

    def test_arduino_sketch_exists_with_expected_endpoint_and_header(self):
        ino_path = (
            Path(django_settings.BASE_DIR)
            / "arduino"
            / "coldchain_esp8266_dht11"
            / "coldchain_esp8266_dht11.ino"
        )
        self.assertTrue(ino_path.is_file())
        content = ino_path.read_text(encoding="utf-8")
        self.assertIn("/api/releves/", content)
        self.assertIn("X-API-Key", content)
        self.assertIn("DHT11", content)

    def test_legacy_post_requires_api_key_in_production_and_allows_debug_tp1(self):
        with override_settings(DEBUG=False, SENSOR_API_KEY="prod-sensor-key-xyz"):
            r_missing = self.client.post(
                "/post/",
                {"temperature": 5.2, "humidity": 60.0},
                format="json",
            )
            self.assertEqual(r_missing.status_code, status.HTTP_401_UNAUTHORIZED)

            r_bad = self.client.post(
                "/post/",
                {"temperature": 5.2, "humidity": 60.0},
                format="json",
                HTTP_X_API_KEY="wrong-key",
            )
            self.assertEqual(r_bad.status_code, status.HTTP_401_UNAUTHORIZED)

            r_ok = self.client.post(
                "/post/",
                {"temperature": 5.2, "humidity": 60.0},
                format="json",
                HTTP_X_API_KEY="prod-sensor-key-xyz",
            )
            self.assertEqual(r_ok.status_code, status.HTTP_201_CREATED)

        with override_settings(DEBUG=False, SENSOR_API_KEY=""):
            r_unconfigured = self.client.post(
                "/post/",
                {"temperature": 5.3, "humidity": 61.0},
                format="json",
                HTTP_X_API_KEY="any",
            )
            self.assertEqual(r_unconfigured.status_code, status.HTTP_401_UNAUTHORIZED)

        with override_settings(DEBUG=True, SENSOR_API_KEY=""):
            r_tp1 = self.client.post(
                "/post/",
                {"temperature": 5.4, "humidity": 62.0},
                format="json",
            )
            self.assertEqual(r_tp1.status_code, status.HTTP_201_CREATED)

        self.assertEqual(Measurement.objects.count(), 2)


@override_settings(**TEST_SETTINGS)
class Step4EscalationAndAckRulesTests(APITestCase):
    def setUp(self):
        ensure_role_groups()
        self.frigo = Refrigerator.objects.get(code="FRIGO-01")
        self.tech1 = User.objects.create_user(
            username="tech_s4_1", email="t1@example.com", password="pwd"
        )
        self.tech2 = User.objects.create_user(
            username="tech_s4_2", email="t2@example.com", password="pwd"
        )
        tech_grp = Group.objects.get(name=RoleChoices.TECHNICIAN)
        self.tech1.groups.add(tech_grp)
        self.tech2.groups.add(tech_grp)

    def test_ack_api_forbids_second_ack_from_same_role(self):
        inc = Incident.objects.create(
            refrigerator=self.frigo,
            source=MeasurementSource.REAL,
            status=Incident.Status.OPEN,
            severity=Incident.Severity.HIGH_TEMP,
            trigger_temp=9.5,
            min_temp_observed=9.5,
            max_temp_observed=9.5,
            out_of_range_count=1,
        )
        self.client.force_login(self.tech1)
        r1 = self.client.post(f"/api/incidents/{inc.pk}/ack/", {"note": "ACK 1"}, format="json")
        self.assertEqual(r1.status_code, status.HTTP_201_CREATED)

        self.client.force_login(self.tech2)
        r2 = self.client.post(f"/api/incidents/{inc.pk}/ack/", {"note": "ACK 2"}, format="json")
        self.assertEqual(r2.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(inc.acknowledgments.count(), 1)

    def test_temporal_severity_5_hours_threshold(self):
        inc = Incident.objects.create(
            refrigerator=self.frigo,
            source=MeasurementSource.REAL,
            status=Incident.Status.OPEN,
            severity=Incident.Severity.HIGH_TEMP,
            trigger_temp=9.5,
            min_temp_observed=9.5,
            max_temp_observed=9.5,
            out_of_range_count=1,
        )
        Incident.objects.filter(pk=inc.pk).update(
            opened_at=timezone.now() - timedelta(hours=4, minutes=59)
        )
        inc.refresh_from_db()
        self.assertEqual(inc.temporal_severity, "Moins de 5 h")

        Incident.objects.filter(pk=inc.pk).update(
            opened_at=timezone.now() - timedelta(hours=5, minutes=1)
        )
        inc.refresh_from_db()
        self.assertEqual(inc.temporal_severity, "Gravité élevée")

    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_simulation_logs_simulated_without_real_send_and_oneshot_fires_at_1_4_7(
        self, mock_send_mail, mock_telebot
    ):
        reg = Reglages.get_solo()
        reg.alertes_reelles = False
        reg.save()

        # Sans alertes_reelles : aucun envoi réel, uniquement canal SIMULATION / SIMULATED
        ingest_measurement(temperature=9.5, humidity=70.0, source=MeasurementSource.SIMULATION)
        mock_send_mail.assert_not_called()
        mock_telebot.assert_not_called()
        sim_notif = Notification.objects.get()
        self.assertEqual(sim_notif.channel, Notification.Channel.SIMULATION)
        self.assertEqual(sim_notif.delivery_status, Notification.DeliveryStatus.SIMULATED)

        # Clôture de ce premier incident simulé
        ingest_measurement(temperature=5.0, humidity=68.0, source=MeasurementSource.SIMULATION)
        mock_send_mail.assert_not_called()
        mock_telebot.assert_not_called()
        self.assertEqual(
            Notification.objects.filter(
                notification_type=Notification.NotificationType.RESOLUTION,
                channel=Notification.Channel.SIMULATION,
                delivery_status=Notification.DeliveryStatus.SIMULATED,
            ).count(),
            1,
        )

        # Activation one-shot : alertes réelles uniquement aux relevés 1, 4 et 7 puis reset auto
        Reglages.objects.filter(pk=1).update(alertes_reelles=True)
        for idx, temp in enumerate((8.4, 9.2, 10.1, 10.8, 11.2, 10.7, 10.3, 9.4), start=1):
            ingest_measurement(
                temperature=temp, humidity=70.0, source=MeasurementSource.SIMULATION
            )

        # Relevé 1 (2 Tech = 2 emails, 1 TG), relevé 4 (2 Tech + 1 Mgr = 3 emails, 2 TG),
        # relevé 7 (2 Tech + 1 Mgr + 1 CEO = 4 emails, 3 TG) => 9 emails + 6 Telegram
        self.assertEqual(mock_send_mail.call_count, 9)
        self.assertEqual(mock_telebot.return_value.send_message.call_count, 6)
        reg.refresh_from_db()
        self.assertFalse(reg.alertes_reelles)

        # Clôture : envoi réel de résolution aux destinataires alertés (4 emails + 3 TG = 7)
        ingest_measurement(temperature=7.1, humidity=69.0, source=MeasurementSource.SIMULATION)
        res_sent = Notification.objects.filter(
            notification_type=Notification.NotificationType.RESOLUTION,
            delivery_status=Notification.DeliveryStatus.SENT,
        ).count()
        self.assertEqual(res_sent, 7)


@override_settings(**TEST_SETTINGS)
class Step5SimulationAndAITests(APITestCase):
    def setUp(self):
        clear_c1_model_cache()
        ensure_role_groups()
        self.frigo = Refrigerator.objects.get(code="FRIGO-01")
        self.sensor = Sensor.objects.get(device_uid="esp8266-001")
        self.user = User.objects.create_user(
            username="sim_op", email="sim_op@example.com", password="pwd"
        )
        self.user.groups.add(Group.objects.get(name=RoleChoices.TECHNICIAN))
        self.client.force_login(self.user)

    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_simulation_cycle_15_steps_multi_tab_guard_and_strict_isolation(
        self, mock_send_mail, mock_telebot
    ):
        # Une mesure réelle préalable (reste strictement séparée)
        ingest_measurement(temperature=4.2, humidity=55.0, source=MeasurementSource.REAL)
        real_last_seen = Sensor.objects.get(pk=self.sensor.pk).last_seen_at

        reg = Reglages.get_solo()
        reg.mode_simulation = True
        reg.periode = 1200
        reg.alertes_reelles = False
        reg.save()

        base = timezone.now() - timedelta(minutes=10)
        results = []
        for step in range(len(SIMULATION_TEMPERATURES)):
            tick_time = base + timedelta(seconds=20 * step)
            res = trigger_simulation_tick(refrigerator=self.frigo, now=tick_time)
            self.assertTrue(res["created"], msg=f"step={step}")
            self.assertEqual(res["temperature"], SIMULATION_TEMPERATURES[step])
            self.assertEqual(res["humidity"], SIMULATION_HUMIDITIES[step])
            results.append(res)

            # Un 2e onglet appelle 5 secondes plus tard -> refusé sans doublon
            dup = trigger_simulation_tick(
                refrigerator=self.frigo, now=tick_time + timedelta(seconds=5)
            )
            self.assertFalse(dup["created"])
            self.assertEqual(dup["reason"], "cooldown_active")

        # Aucun envoi réel Gmail/Telegram, période réelle inchangée, last_seen_at réel inchangé
        mock_send_mail.assert_not_called()
        mock_telebot.assert_not_called()
        reg.refresh_from_db()
        self.assertEqual(reg.periode, 1200)
        self.assertEqual(Sensor.objects.get(pk=self.sensor.pk).last_seen_at, real_last_seen)

        # Bilan incident simulé : 1 seul incident, 9 hors plage, min 8.4, max 11.2, clôturé à 7.1
        self.assertEqual(Measurement.objects.filter(source=MeasurementSource.REAL).count(), 1)
        self.assertEqual(Measurement.objects.filter(source=MeasurementSource.SIMULATION).count(), 15)
        sim_inc = Incident.objects.get(source=MeasurementSource.SIMULATION)
        self.assertEqual(sim_inc.status, Incident.Status.CLOSED)
        self.assertEqual(sim_inc.out_of_range_count, 9)
        self.assertEqual(sim_inc.min_temp_observed, 8.4)
        self.assertEqual(sim_inc.max_temp_observed, 11.2)
        self.assertEqual(Incident.objects.filter(source=MeasurementSource.REAL).count(), 0)

        # Dashboard en mode simulation ne renvoie que la source SIMULATION + prédiction IA active
        dash = self.client.get("/api/dashboard/")
        self.assertEqual(dash.status_code, status.HTTP_200_OK)
        self.assertTrue(dash.data["mode_simulation"])
        self.assertEqual(dash.data["active_source"], MeasurementSource.SIMULATION)
        self.assertEqual(dash.data["sensor_period_seconds"], 1200)
        self.assertEqual(dash.data["latest_measurement"]["temperature"], 5.1)
        self.assertIsInstance(dash.data["prediction_15m"], float)
        self.assertIn(dash.data["prediction_15m_status"], ("IN_RANGE", "OUT_OF_RANGE"))

        # Test endpoint HTTP POST /api/simulation/tick/
        http_dup = self.client.post("/api/simulation/tick/", {}, format="json")
        self.assertEqual(http_dup.status_code, status.HTTP_200_OK)
        self.assertIn("created", http_dup.data)

    def test_train_ia_c1_management_command_exists(self):
        from django.core.management import get_commands

        self.assertIn("train_ia_c1", get_commands())


@override_settings(**TEST_SETTINGS)
class Step7ChecklistAndDemoTests(APITestCase):
    def setUp(self):
        ensure_role_groups()
        self.frigo = Refrigerator.objects.get(code="FRIGO-01")
        self.sensor = Sensor.objects.get(device_uid="esp8266-001")
        self.tech = User.objects.create_user(
            username="tech_s7", email="tech_s7@example.com", password="pwd"
        )
        self.tech.groups.add(Group.objects.get(name=RoleChoices.TECHNICIAN))

    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_exact_boundary_1_9_and_8_1_create_incidents(
        self, mock_send_mail, mock_telebot
    ):
        ingest_measurement(temperature=1.9, humidity=55.0)
        inc_low = Incident.objects.get()
        self.assertEqual(inc_low.severity, Incident.Severity.LOW_TEMP)
        ingest_measurement(temperature=2.0, humidity=55.0)
        inc_low.refresh_from_db()
        self.assertEqual(inc_low.status, Incident.Status.CLOSED)

        ingest_measurement(temperature=8.1, humidity=55.0)
        inc_high = Incident.objects.filter(status=Incident.Status.OPEN).get()
        self.assertEqual(inc_high.severity, Incident.Severity.HIGH_TEMP)

    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_no_premature_alert_before_4th_and_7th_reading(
        self, mock_send_mail, mock_telebot
    ):
        for temp in (9.0, 9.1, 9.2):
            ingest_measurement(temperature=temp, humidity=50.0)
        self.assertEqual(
            Notification.objects.filter(recipient_role=RoleChoices.MANAGER).count(), 0
        )
        for temp in (9.3, 9.4, 9.5):
            ingest_measurement(temperature=temp, humidity=50.0)
        self.assertGreater(
            Notification.objects.filter(recipient_role=RoleChoices.MANAGER).count(), 0
        )
        self.assertEqual(
            Notification.objects.filter(recipient_role=RoleChoices.CEO).count(), 0
        )

    def test_ack_uses_connected_user_role_and_ignores_spoofed_role(self):
        inc = Incident.objects.create(
            refrigerator=self.frigo,
            source=MeasurementSource.REAL,
            status=Incident.Status.OPEN,
            severity=Incident.Severity.HIGH_TEMP,
            trigger_temp=9.5,
            min_temp_observed=9.5,
            max_temp_observed=9.5,
            out_of_range_count=1,
        )
        self.client.force_login(self.tech)
        resp = self.client.post(
            f"/api/incidents/{inc.pk}/ack/",
            {"note": "Test rôle", "role_at_ack": RoleChoices.CEO, "role": RoleChoices.MANAGER},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data["role_at_ack"], RoleChoices.TECHNICIAN)

    @patch("DHT.notifications.telebot.TeleBot")
    @patch("DHT.notifications.send_mail")
    def test_dashboard_offline_badge_and_archive_api_fields(
        self, mock_send_mail, mock_telebot
    ):
        reg = Reglages.get_solo()
        reg.periode = 60
        reg.mode_simulation = False
        reg.save()

        m = ingest_measurement(temperature=9.0, humidity=55.0)
        Measurement.objects.filter(pk=m.pk).update(
            recorded_at=timezone.now() - timedelta(seconds=130)
        )
        self.client.force_login(self.tech)
        Comment.objects.create(incident=Incident.objects.get(), user=self.tech, content="Obs")

        dash = self.client.get("/api/dashboard/?range=6h")
        self.assertEqual(dash.status_code, status.HTTP_200_OK)
        self.assertTrue(dash.data["is_offline"])

        inc_resp = self.client.get("/api/incidents/?status=OPEN")
        self.assertEqual(inc_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(inc_resp.data["open_count"], 1)
        self.assertEqual(inc_resp.data["closed_count"], 0)
        row = inc_resp.data["results"][0]
        self.assertIn("temporal_severity", row)
        self.assertIn("notifications", row)
        self.assertGreaterEqual(len(row["notifications"]), 1)
        self.assertEqual(row["comments"][0]["author_role"], RoleChoices.TECHNICIAN)

        closed_filter = self.client.get("/api/incidents/?status=CLOSED_ALL")
        self.assertEqual(closed_filter.status_code, status.HTTP_200_OK)
        self.assertEqual(closed_filter.data["count"], 0)

    def test_prepare_demo_command_executes_cleanly(self):
        out = StringIO()
        call_command("prepare_demo", "--skip-accounts", stdout=out)
        self.assertIn("15 relevés simulés injectés", out.getvalue())
        self.assertEqual(
            Measurement.objects.filter(source=MeasurementSource.SIMULATION).count(), 15
        )
        sim_inc = Incident.objects.get(source=MeasurementSource.SIMULATION)
        self.assertEqual(sim_inc.status, Incident.Status.CLOSED)
        self.assertEqual(sim_inc.out_of_range_count, 9)



