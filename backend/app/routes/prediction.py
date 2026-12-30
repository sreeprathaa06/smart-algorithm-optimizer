from fastapi import APIRouter, HTTPException

from app.ml.ml_service import (
    ModelNotIntegratedError,
    ModelPredictionError,
    get_ml_status,
    is_rain_model_loaded,
    predict_rain_tomorrow,
)
from app.schemas.prediction import RainPredictionRequest, RainPredictionResponse

router = APIRouter(
    prefix="/api",
    tags=["Prediction"],
)


@router.get("/prediction/status")
def prediction_status():
    """Check whether the Random Forest rain model loaded successfully."""
    return {
        "success": True,
        "ready": is_rain_model_loaded(),
        "models": get_ml_status(),
    }


@router.post(
    "/predict",
    response_model=RainPredictionResponse,
    responses={
        503: {"description": "Model not loaded or unavailable."},
        500: {"description": "Unexpected prediction error."},
    },
)
def predict_rain(payload: RainPredictionRequest):
    """
    Predict rain (YES / NO) using the loaded Random Forest pipeline.

    Exact input feature order preserved:
    Humidity, Pressure, Temperature, WindSpeed.
    """
    try:
        return predict_rain_tomorrow(
            humidity=payload.Humidity,
            pressure=payload.Pressure,
            temperature=payload.Temperature,
            wind_speed=payload.WindSpeed,
        )
    except ModelNotIntegratedError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except ModelPredictionError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
