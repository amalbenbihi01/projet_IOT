"""Service d'inférence en mémoire pour la prédiction IA C1 à +15 minutes."""

from datetime import timedelta
import logging
import math
from pathlib import Path
import threading
import joblib
import pandas as pd
from django.conf import settings
from .ml_features_c1 import (
    FEATURE_NAMES,
    FREQUENCIES_MINUTES,
    compute_c1_features_from_pair,
)
from .models import Measurement, MeasurementSource

logger = logging.getLogger(__name__)

DEFAULT_MODEL_C1_PATH = Path(__file__).resolve().parent / "ml" / "rf_temp_15m_c1.joblib"

_CACHE_LOCK = threading.Lock()
_CACHED_ARTIFACT = None
_CACHED_MODEL_PATH = None


def clear_c1_model_cache():
    """Réinitialise le cache mémoire de l'artefact C1 (utile pour les tests)."""
    global _CACHED_ARTIFACT, _CACHED_MODEL_PATH
    with _CACHE_LOCK:
        _CACHED_ARTIFACT = None
        _CACHED_MODEL_PATH = None


def _resolve_model_path(model_path=None):
    raw_path = (
        model_path
        if model_path is not None
        else getattr(settings, "ML_MODEL_C1_PATH", DEFAULT_MODEL_C1_PATH)
    )
    return Path(raw_path)


def _validate_artifact(artifact):
    if not isinstance(artifact, dict):
        return False
    model = artifact.get("model")
    if model is None or not callable(getattr(model, "predict", None)):
        return False
    if list(artifact.get("feature_names") or []) != list(FEATURE_NAMES):
        return False
    freqs = artifact.get("frequencies_minutes")
    if freqs is not None and tuple(int(f) for f in freqs) != tuple(FREQUENCIES_MINUTES):
        return False
    return True


def load_c1_artifact(model_path=None):
    """Charge l'artefact C1 depuis le disque une seule fois par processus WSGI."""
    global _CACHED_ARTIFACT, _CACHED_MODEL_PATH
    resolved_path = _resolve_model_path(model_path)

    with _CACHE_LOCK:
        if _CACHED_ARTIFACT is not None and _CACHED_MODEL_PATH == resolved_path:
            return _CACHED_ARTIFACT

        if not resolved_path.is_file():
            logger.warning("Artefact IA C1 introuvable : %s", resolved_path)
            return None

        try:
            artifact = joblib.load(resolved_path)
        except Exception:
            logger.exception("Échec du chargement de l'artefact IA C1 : %s", resolved_path)
            return None

        if not _validate_artifact(artifact):
            logger.warning("Artefact IA C1 invalide ou incompatible : %s", resolved_path)
            return None

        _CACHED_ARTIFACT = artifact
        _CACHED_MODEL_PATH = resolved_path
        return artifact


def _is_valid_number(value):
    if value is None or isinstance(value, bool):
        return False
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return False
    return math.isfinite(numeric)


def predict_temperature_15m(
    refrigerator, model_path=None, source=MeasurementSource.REAL
):
    """Prédit la température à +15 min depuis les 2 dernières mesures réelles ou simulées."""
    try:
        if refrigerator is None or not refrigerator.is_active:
            return None

        last_two = list(
            Measurement.objects.filter(refrigerator=refrigerator, source=source)
            .only("id", "temperature", "humidity", "recorded_at")
            .order_by("-recorded_at", "-id")[:2]
        )
        if len(last_two) < 2:
            return None

        curr, prev = last_two[0], last_two[1]
        if curr.recorded_at is None or prev.recorded_at is None:
            return None

        if not (
            _is_valid_number(curr.temperature)
            and _is_valid_number(curr.humidity)
            and _is_valid_number(prev.temperature)
            and _is_valid_number(prev.humidity)
        ):
            return None

        delta_seconds = (curr.recorded_at - prev.recorded_at).total_seconds()
        if not math.isfinite(delta_seconds) or delta_seconds <= 0:
            return None

        dt_minutes = delta_seconds / 60.0
        allowed_frequencies = {float(freq) for freq in FREQUENCIES_MINUTES}

        prev_ts = prev.recorded_at
        curr_ts = curr.recorded_at
        if source == MeasurementSource.SIMULATION and dt_minutes not in allowed_frequencies:
            # En simulation : 20 s réelles représentent 20 minutes simulées (dt = 20 min)
            if 15.0 <= delta_seconds <= 35.0:
                curr_ts = prev_ts + timedelta(minutes=20)
            else:
                return None
        elif dt_minutes not in allowed_frequencies:
            return None

        artifact = load_c1_artifact(model_path=model_path)
        if artifact is None:
            return None

        feature_vector = compute_c1_features_from_pair(
            prev_ts,
            float(prev.temperature),
            float(prev.humidity),
            curr_ts,
            float(curr.temperature),
            float(curr.humidity),
        )
        features_df = pd.DataFrame([feature_vector], columns=FEATURE_NAMES)
        prediction = float(artifact["model"].predict(features_df)[0])
        if not math.isfinite(prediction):
            return None

        return prediction
    except Exception:
        logger.exception("Erreur isolée lors de la prédiction IA C1.")
        return None
