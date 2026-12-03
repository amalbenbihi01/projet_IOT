from django.conf import settings
from django.core.mail import send_mail
import telebot
from rest_framework.decorators import api_view
from rest_framework import generics
from rest_framework.response import Response
from .models import Dht11
from .serializers import DHT11serialize


@api_view(["GET"])
def Dlist(request):
    all_data = Dht11.objects.all()
    data = DHT11serialize(all_data, many=True).data
    return Response({"data": data})


class Dhtviews(generics.CreateAPIView):
    queryset = Dht11.objects.all()
    serializer_class = DHT11serialize

    def perform_create(self, serializer):
        instance = serializer.save()
        temperature = instance.temperature

        if temperature > 25:
            message = f"Alerte ! Temperature = {temperature} °C"
            sender_email = (
                settings.DEFAULT_FROM_EMAIL
                or settings.MAILERS["default"]["OPTIONS"].get("username", "")
            )
            send_mail(
                "Alerte Temperature",
                message,
                sender_email,
                [sender_email],
            )
            bot = telebot.TeleBot(settings.TELEGRAM_TOKEN)
            bot.send_message(settings.TELEGRAM_CHAT_ID, message)
