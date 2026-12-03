from unittest.mock import patch
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase
from .models import Dht11


@override_settings(
    DEFAULT_FROM_EMAIL="test@example.com",
    TELEGRAM_TOKEN="fake-telegram-token",
    TELEGRAM_CHAT_ID="123456789",
)
class DhtAlertTests(APITestCase):
    @patch("DHT.api.telebot.TeleBot")
    @patch("DHT.api.send_mail")
    def test_no_alert_at_20_degrees(self, mock_send_mail, mock_telebot):
        response = self.client.post(
            "/post/",
            {"temperature": 20.0, "humidity": 50.0},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Dht11.objects.count(), 1)
        mock_send_mail.assert_not_called()
        mock_telebot.assert_not_called()

    @patch("DHT.api.telebot.TeleBot")
    @patch("DHT.api.send_mail")
    def test_no_alert_at_25_degrees(self, mock_send_mail, mock_telebot):
        response = self.client.post(
            "/post/",
            {"temperature": 25.0, "humidity": 50.0},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Dht11.objects.count(), 1)
        mock_send_mail.assert_not_called()
        mock_telebot.assert_not_called()

    @patch("DHT.api.telebot.TeleBot")
    @patch("DHT.api.send_mail")
    def test_alerts_sent_at_30_degrees(self, mock_send_mail, mock_telebot):
        response = self.client.post(
            "/post/",
            {"temperature": 30.0, "humidity": 50.0},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Dht11.objects.count(), 1)
        mock_send_mail.assert_called_once_with(
            "Alerte Temperature",
            "Alerte ! Temperature = 30.0 °C",
            "test@example.com",
            ["test@example.com"],
        )
        mock_telebot.assert_called_once_with("fake-telegram-token")
        mock_telebot.return_value.send_message.assert_called_once_with(
            "123456789",
            "Alerte ! Temperature = 30.0 °C",
        )
