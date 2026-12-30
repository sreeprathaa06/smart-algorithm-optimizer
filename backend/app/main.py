import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes.dataset import router as dataset_router
from app.routes.prediction import router as prediction_router
from app.routes.weather import router as weather_router

app = FastAPI(
    title="Smart Irrigation & Rain Prediction API",
    description=(
        "Backend API for Tamil Nadu farmers: search locations, fetch weather "
        "automatically from Open-Meteo, and integrate ML rainfall predictions."
    ),
    version="1.0.0",
)

# Configure allowed origins via CORS_ORIGINS env var (comma-separated) for deployment.
# Defaults to local Vite dev server + wildcard fallback during hackathon development.
_cors_env = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173,*")
allowed_origins = [origin.strip() for origin in _cors_env.split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials="*" not in allowed_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(weather_router)
app.include_router(dataset_router)
app.include_router(prediction_router)


@app.get("/")
def home():
    return {
        "success": True,
        "message": "Rain Prediction Backend is running!",
    }


@app.get("/health")
def health_check():
    return {
        "success": True,
        "status": "healthy",
    }
