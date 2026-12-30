import json
from pathlib import Path
from django.core.management.base import BaseCommand
from DHT.ml_train_c1 import DEFAULT_CSV_PATH, DEFAULT_MODEL_PATH, train_and_evaluate_c1


class Command(BaseCommand):
    help = "Entraîne hors-ligne le modèle IA C1 RandomForestRegressor à partir d'un dataset CSV."

    def add_arguments(self, parser):
        parser.add_argument("--csv", type=Path, default=DEFAULT_CSV_PATH)
        parser.add_argument("--out", type=Path, default=DEFAULT_MODEL_PATH)

    def handle(self, *args, **options):
        summary = train_and_evaluate_c1(
            csv_path=options["csv"],
            model_path=options["out"],
        )
        self.stdout.write(json.dumps(summary, indent=2, ensure_ascii=False))
