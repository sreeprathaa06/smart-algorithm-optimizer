from typing import Any

from fastapi import APIRouter, Body

from app.services.prediction_service import (
    get_prediction_status,
    request_rain_prediction,
)

router = APIRouter(
    prefix="/api/prediction",
    tags=["Prediction"],
)


@router.get("/status")
def prediction_status():
    """
    Check whether the Random Forest rain prediction model and the separate
    K-Means weather-pattern clustering model have been integrated.
    """
    return get_prediction_status()


@router.post(
    "/rain-tomorrow",
    responses={
        503: {
            "description": "ML model is not yet integrated; awaiting model contract."
        }
    },
)
def predict_rain(payload: dict[str, Any] = Body(default_factory=dict)):
    """
    Reserved endpoint for predicting whether it will rain tomorrow (YES/NO).

    Returns HTTP 503 until the ML teammate supplies the finalized Random Forest
    artifact, feature order, preprocessing pipeline, and class mapping.
    Never returns dummy predictions or uses future actual weather as input.
    """
    return request_rain_prediction(payload)
