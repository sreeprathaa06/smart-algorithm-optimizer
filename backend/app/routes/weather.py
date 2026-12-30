from datetime import date, datetime, timedelta
import logging
from zoneinfo import ZoneInfo

import httpx
from fastapi import APIRouter, HTTPException, Query

logger = logging.getLogger(__name__)

from app.services.weather_service import (
    get_daily_weather_summary,
    get_recent_weather,
    get_weather_by_date,
)

router = APIRouter(
    prefix="/api/weather",
    tags=["Weather"],
)


@router.get("/search")
async def search_location(name: str):
    if len(name.strip()) < 2:
        raise HTTPException(
            status_code=400,
            detail="Enter at least 2 characters",
        )

    url = "https://geocoding-api.open-meteo.com/v1/search"

    params = {
        "name": name,
        "count": 10,
        "language": "en",
        "format": "json",
        "countryCode": "IN",
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            data = response.json()

    except httpx.HTTPStatusError:
        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve location information",
        )
    except httpx.RequestError:
        raise HTTPException(
            status_code=503,
            detail="Unable to connect to the location provider",
        )
    except ValueError:
        raise HTTPException(
            status_code=502,
            detail="Location provider returned an invalid response",
        )

    results = data.get("results", []) if isinstance(data, dict) else []

    if not results:
        return {
            "success": True,
            "message": "No locations found",
            "locations": [],
        }

    locations = []

    for place in results:
        locations.append({
            "name": place.get("name"),
            "district": place.get("admin2"),
            "state": place.get("admin1"),
            "country": place.get("country"),
            "latitude": place.get("latitude"),
            "longitude": place.get("longitude"),
            "timezone": place.get("timezone"),
        })

    return {
        "success": True,
        "locations": locations,
    }


@router.get("/recent")
async def recent_weather(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
):
    """Fetch 7 days of hourly weather data for the given coordinates."""
    return await get_recent_weather(latitude, longitude)


@router.get("/daily")
async def daily_weather(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
):
    """
    Fetch a daily weather summary (averages per day) for the past 7 days.

    Units:
    - temperature_avg: °C
    - humidity_avg: %
    - pressure_avg: hPa
    - wind_speed_avg: km/h
    """
    return await get_daily_weather_summary(latitude, longitude)


@router.get("/by-date")
async def weather_by_date(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    selected_date: date = Query(..., description="Target date in YYYY-MM-DD format"),
):
    """
    Fetch daily average weather data for the selected date and the preceding 6 days.

    Automatically routes recent dates (within 90 days) to the Open-Meteo Forecast API
    and older dates to the Open-Meteo Archive API. Future dates are rejected.
    """
    logger.info(
        "GET /api/weather/by-date latitude=%s longitude=%s selected_date=%s",
        latitude,
        longitude,
        selected_date.isoformat(),
    )
    try:
        return await get_weather_by_date(latitude, longitude, selected_date, days=7)
    except HTTPException:
        raise
    except Exception:
        logger.exception("Unhandled error in /api/weather/by-date")
        raise HTTPException(
            status_code=500,
            detail="Internal server error while fetching weather data",
        )


@router.get("/history")
async def get_weather_history(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    end_date: date = Query(...),
    days: int = Query(7, ge=1, le=30),
):
    """
    Fetch hourly weather data for a selected date
    and the preceding days.
    """

    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()

    # Do not request dates beyond today for this endpoint.
    if end_date > today:
        raise HTTPException(
            status_code=400,
            detail="End date cannot be in the future",
        )

    start_date = end_date - timedelta(days=days - 1)

    # Select the appropriate Open-Meteo data source.
    if end_date >= today - timedelta(days=90):
        url = "https://api.open-meteo.com/v1/forecast"
        source = "forecast_api"
    else:
        url = "https://archive-api.open-meteo.com/v1/archive"
        source = "historical_weather_api"

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "hourly": (
            "temperature_2m,"
            "relative_humidity_2m,"
            "pressure_msl,"
            "wind_speed_10m,"
            "precipitation"
        ),
        "temperature_unit": "celsius",
        "wind_speed_unit": "kmh",
        "precipitation_unit": "mm",
        "timezone": "Asia/Kolkata",
    }

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            weather_data = response.json()

    except httpx.HTTPStatusError:
        raise HTTPException(
            status_code=502,
            detail="Weather provider returned an error for this date range",
        )
    except httpx.RequestError:
        raise HTTPException(
            status_code=503,
            detail="Unable to connect to the weather provider",
        )
    except ValueError:
        raise HTTPException(
            status_code=502,
            detail="Weather provider returned an invalid response",
        )

    hourly = weather_data.get("hourly") if isinstance(weather_data, dict) else None

    if not hourly or not hourly.get("time"):
        raise HTTPException(
            status_code=404,
            detail="No hourly weather data found for this date range",
        )

    return {
        "success": True,
        "message": "Weather data retrieved successfully",
        "location": {
            "latitude": latitude,
            "longitude": longitude,
        },
        "date_range": {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "timezone": weather_data.get("timezone", "Asia/Kolkata"),
        },
        "data_source": source,
        "units": weather_data.get("hourly_units", {}),
        "hourly": hourly,
    }
