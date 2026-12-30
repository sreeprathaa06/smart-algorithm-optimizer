"""
ML integration layer for Smart Irrigation / Rain Prediction.

Loads the trained Random Forest pipeline from:
    backend/app/ml/salem_rain_model.joblib

Exact feature contract (do not change names or order):
    ["Humidity", "Pressure", "Temperature", "WindSpeed"]

Output mapping:
    0 -> "NO"  (rain not predicted)
    1 -> "YES" (rain predicted)

K-Means remains a separate unsupervised weather-pattern clustering model and
is not yet integrated.
"""

import logging
from pathlib import Path
from typing import Any, Optional

import joblib
import pandas as pd

logger = logging.getLogger(__name__)

MODEL_PATH = Path(__file__).resolve().parent / "salem_rain_model.joblib"
FEATURE_COLUMNS = ["Humidity", "Pressure", "Temperature", "WindSpeed"]
CLASS_LABELS = {0: "NO", 1: "YES"}

_rain_model: Optional[Any] = None
_model_error: Optional[str] = None


class ModelNotIntegratedError(RuntimeError):
    """Raised when a model is not loaded or not yet integrated."""


class ModelPredictionError(RuntimeError):
    """Raised when model inference fails."""


def load_rain_model(model_path: Path = MODEL_PATH) -> bool:
    """Safely load the saved Joblib pipeline at application startup."""
    global _rain_model, _model_error

    if not model_path.exists() or not model_path.is_file():
        _rain_model = None
        _model_error = f"Model file not found: {model_path.name}"
        logger.warning(_model_error)
        return False

    try:
        loaded = joblib.load(model_path)
        _rain_model = loaded
        _model_error = None
        logger.info("Loaded rain prediction model from %s", model_path.name)
        return True
    except Exception as exc:
        _rain_model = None
        _model_error = f"{type(exc).__name__}: {exc}"
        logger.error("Failed to load rain prediction model: %s", _model_error)
        return False


def is_rain_model_loaded() -> bool:
    """Return True if the Random Forest pipeline is loaded and ready."""
    return _rain_model is not None


def get_ml_status() -> dict[str, Any]:
    """Return the load/integration status of all planned ML models."""
    return {
        "rain_prediction_model": {
            "type": "RandomForest",
            "artifact": MODEL_PATH.name,
            "loaded": _rain_model is not None,
            "status": "ready" if _rain_model is not None else "unavailable",
            "error": _model_error,
            "features": FEATURE_COLUMNS,
            "output_mapping": CLASS_LABELS,
        },
        "weather_clustering_model": {
            "type": "KMeans",
            "integrated": False,
            "status": "awaiting_model_contract",
        },
    }


def predict_rain_tomorrow(
    humidity: float,
    pressure: float,
    temperature: float,
    wind_speed: float,
) -> dict[str, Any]:
    """
    Run the loaded Random Forest pipeline on a single weather observation.
    Preserves the exact feature names, order, and preprocessing inside the pipeline.
    """
    if _rain_model is None:
        raise ModelNotIntegratedError(
            "Rain prediction model is not loaded. "
            f"Reason: {_model_error or 'Model not initialized at startup.'}"
        )

    input_df = pd.DataFrame(
        [[humidity, pressure, temperature, wind_speed]],
        columns=FEATURE_COLUMNS,
    )

    try:
        raw_prediction = _rain_model.predict(input_df)[0]
        predicted_class = int(raw_prediction)
    except Exception as exc:
        logger.error("Rain prediction inference failed: %s", exc)
        raise ModelPredictionError(f"Prediction failed: {type(exc).__name__}") from exc

    if predicted_class not in CLASS_LABELS:
        raise ModelPredictionError(
            f"Unexpected model output class: {predicted_class}"
        )

    label = CLASS_LABELS[predicted_class]
    message = (
        "Rain is predicted. Consider pausing or reducing irrigation."
        if label == "YES"
        else "Rain is not predicted. Plan irrigation according to soil moisture."
    )

    return {
        "success": True,
        "prediction": label,
        "prediction_code": predicted_class,
        "message": message,
        "inputs": {
            "Humidity": humidity,
            "Pressure": pressure,
            "Temperature": temperature,
            "WindSpeed": wind_speed,
        },
    }


def cluster_weather_pattern(*args: Any, **kwargs: Any) -> dict[str, Any]:
    """Placeholder for K-Means weather-pattern clustering (not yet integrated)."""
    raise ModelNotIntegratedError(
        "K-Means weather clustering model is not yet integrated. "
        "Waiting for the finalized ML model contract."
    )
