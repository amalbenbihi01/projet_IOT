from datetime import timedelta
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.utils import timezone
from DHT.models import Measurement, MeasurementSource, Refrigerator, Reglages, Sensor
from DHT.services import (
    SIMULATION_HUMIDITIES,
    SIMULATION_TEMPERATURES,
    ingest_measurement,
)


class Command(BaseCommand):
    help = (
        "Prépare une démonstration complète : comptes démo (.env), réglages par défaut "
        "et cycle complet de 15 relevés simulés."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--skip-accounts",
            action="store_true",
            help="Ne pas exécuter create_demo_accounts (utile si les mots de passe démo ne sont pas dans .env).",
        )
        parser.add_argument(
            "--real-alerts-once",
            action="store_true",
            help="Active l'option alertes_reelles=True avant d'injecter le cycle simulé.",
        )

    def handle(self, *args, **options):
        if not options["skip_accounts"]:
            call_command("create_demo_accounts", stdout=self.stdout, stderr=self.stderr)

        frigo, _ = Refrigerator.objects.get_or_create(
            code="FRIGO-01",
            defaults={
                "name": "Réfrigérateur Principal",
                "min_temp": 2.0,
                "max_temp": 8.0,
                "is_active": True,
            },
        )
        sensor, _ = Sensor.objects.get_or_create(
            device_uid="esp8266-001",
            defaults={
                "refrigerator": frigo,
                "sensor_type": "DHT11",
                "is_active": True,
            },
        )

        reg = Reglages.get_solo()
        reg.t_min = 2.0
        reg.t_max = 8.0
        reg.periode = 1200
        reg.mode_simulation = True
        if options["real_alerts_once"]:
            reg.alertes_reelles = True
        reg.save()

        base_time = timezone.now() - timedelta(
            seconds=20 * (len(SIMULATION_TEMPERATURES) - 1)
        )
        created_ids = []
        for idx, (temp, hum) in enumerate(
            zip(SIMULATION_TEMPERATURES, SIMULATION_HUMIDITIES)
        ):
            meas = ingest_measurement(
                temperature=temp,
                humidity=hum,
                device_uid=sensor.device_uid,
                allow_default_device=False,
                source=MeasurementSource.SIMULATION,
            )
            Measurement.objects.filter(pk=meas.pk).update(
                recorded_at=base_time + timedelta(seconds=20 * idx)
            )
            created_ids.append(meas.pk)

        self.stdout.write(
            f"Démonstration prête : {len(created_ids)} relevés simulés injectés "
            f"(mode_simulation={Reglages.get_solo().mode_simulation})."
        )
