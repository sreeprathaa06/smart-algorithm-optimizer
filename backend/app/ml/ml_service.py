"""
ML integration boundary for Smart Irrigation / Rain Prediction.

This module intentionally does NOT contain a fake model, dummy predictions,
or assumptions about:
- feature order
- preprocessing pipeline
- number of lookback days
- exact prediction function signature

Once the ML teammate finalizes the model contract, plug in:
1. Random Forest classifier for predicting rain tomorrow (YES / NO).
2. K-Means clustering model for weather-pattern clustering.

Important project rule:
- Never pass tomorrow's actual weather as an input to the model.
"""

from typing import Any


class ModelNotIntegratedError(NotImplementedError):
    """Raised when an ML operation is called before the real model is wired in."""


def get_ml_status() -> dict[str, Any]:
    """Return the integration status of the planned ML models."""
    return {
        "rain_prediction_model": {
            "type": "RandomForest",
            "integrated": False,
            "status": "awaiting_model_contract",
        },
        "weather_clustering_model": {
            "type": "KMeans",
            "integrated": False,
            "status": "awaiting_model_contract",
        },
    }


def predict_rain_tomorrow(*args: Any, **kwargs: Any) -> dict[str, Any]:
    """
    Placeholder for Random Forest rain-tomorrow prediction.
    Signature and preprocessing will be defined once the ML contract is ready.
    """
    raise ModelNotIntegratedError(
        "Random Forest rain prediction model is not yet integrated. "
        "Waiting for the finalized ML model contract."
    )


def cluster_weather_pattern(*args: Any, **kwargs: Any) -> dict[str, Any]:
    """
    Placeholder for K-Means weather-pattern clustering.
    Signature and preprocessing will be defined once the ML contract is ready.
    """
    raise ModelNotIntegratedError(
        "K-Means weather clustering model is not yet integrated. "
        "Waiting for the finalized ML model contract."
    )
