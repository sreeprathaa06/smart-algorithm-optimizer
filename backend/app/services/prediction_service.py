"""
Prediction service layer bridging FastAPI routes and the ML integration module.

Keeps model loading (Joblib) isolated and handles missing model artifacts
gracefully without creating dummy models or hardcoded predictions.
"""

from pathlib import Path
from typing import Any, Optional

import joblib
from fastapi import HTTPException

from app.ml.ml_service import (
    ModelNotIntegratedError,
    get_ml_status,
    predict_rain_tomorrow,
)

MODELS_DIR = Path(__file__).resolve().parents[3] / "models"


def load_model_artifact(filename: str) -> Optional[Any]:
    """
    Safely load a Joblib model artifact from backend/../models/.
    Returns None if the artifact has not been supplied yet.
    """
    artifact_path = MODELS_DIR / filename
    if not artifact_path.exists() or not artifact_path.is_file():
        return None
    return joblib.load(artifact_path)


def get_prediction_status() -> dict[str, Any]:
    """Return current ML integration status for both planned models."""
    status = get_ml_status()
    return {
        "success": True,
        "ready": False,
        "models_directory": str(MODELS_DIR.name),
        "models": status,
        "note": (
            "Random Forest is the supervised rain-tomorrow (YES/NO) classifier. "
            "K-Means is a separate unsupervised weather-pattern clustering model."
        ),
    }


def request_rain_prediction(payload: dict[str, Any]) -> dict[str, Any]:
    """
    Invoke the rain-tomorrow prediction contract once integrated.
    Until the real model artifact and contract are provided, raises HTTP 503.
    """
    try:
        return predict_rain_tomorrow(payload)
    except ModelNotIntegratedError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        )
