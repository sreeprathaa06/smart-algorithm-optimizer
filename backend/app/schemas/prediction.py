from pydantic import BaseModel, Field


class RainPredictionRequest(BaseModel):
    """Exact four features expected by salem_rain_model.joblib."""

    Humidity: float = Field(..., description="Relative humidity (%)", examples=[68.5])
    Pressure: float = Field(..., description="Atmospheric pressure (hPa)", examples=[1014.2])
    Temperature: float = Field(..., description="Temperature (°C)", examples=[25.4])
    WindSpeed: float = Field(..., description="Wind speed (km/h)", examples=[7.1])


class RainPredictionResponse(BaseModel):
    """Structured rain prediction response for farmers and frontend clients."""

    success: bool = True
    prediction: str = Field(..., description="YES or NO", examples=["NO"])
    prediction_code: int = Field(..., description="0 = NO, 1 = YES", examples=[0])
    message: str = Field(..., description="Farmer-friendly guidance message")
    inputs: RainPredictionRequest
