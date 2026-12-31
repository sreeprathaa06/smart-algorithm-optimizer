
from datetime import date, datetime, timedelta
import logging
from zoneinfo import ZoneInfo

import httpx
from fastapi import APIRouter, HTTPException, Query

from app.services.weather_service import (
    get_daily_weather_summary,
    get_recent_weather,
    get_weather_by_date,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/weather",
    tags=["Weather"],
)

OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
OPEN_METEO_ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"

WEATHER_TIMEZONE = "Asia/Kolkata"


@router.get("/search")
async def search_location(
    name: str = Query(..., min_length=2),
):
    """Search for Indian locations using Open-Meteo geocoding."""

    url = "https://geocoding-api.open-meteo.com/v1/search"

    params = {
        "name": name.strip(),
        "count": 10,
        "language": "en",
        "format": "json",
        "countryCode": "IN",
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            data = response.json()

    except httpx.HTTPStatusError:
        logger.exception("Location provider returned an HTTP error")
        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve location information",
        )

    except httpx.RequestError:
        logger.exception("Unable to connect to location provider")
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

    locations = [
        {
            "name": place.get("name"),
            "district": place.get("admin2"),
            "state": place.get("admin1"),
            "country": place.get("country"),
            "latitude": place.get("latitude"),
            "longitude": place.get("longitude"),
            "timezone": place.get("timezone"),
        }
        for place in results
    ]

    return {
        "success": True,
        "message": (
            "Locations found" if locations else "No locations found"
        ),
        "locations": locations,
    }


@router.get("/recent")
async def recent_weather(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
):
    """Fetch recent hourly weather data."""

    return await get_recent_weather(latitude, longitude)


@router.get("/daily")
async def daily_weather(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
):
    """Fetch daily weather averages."""

    return await get_daily_weather_summary(latitude, longitude)


@router.get("/by-date")
async def weather_by_date(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    selected_date: date = Query(
        ...,
        description="Target date in YYYY-MM-DD format",
    ),
):
    """
    Fetch average weather data for the selected date.

    Supports yesterday, today and tomorrow.
    The weather service handles provider selection and fallback.
    """

    today = datetime.now(
        ZoneInfo(WEATHER_TIMEZONE)
    ).date()

    yesterday = today - timedelta(days=1)
    tomorrow = today + timedelta(days=1)

    if selected_date < yesterday:
        raise HTTPException(
            status_code=400,
            detail="Select yesterday, today or tomorrow.",
        )

    if selected_date > tomorrow:
        raise HTTPException(
            status_code=400,
            detail="Weather data is available only up to tomorrow.",
        )

    logger.info(
        "Weather request: latitude=%s longitude=%s date=%s",
        latitude,
        longitude,
        selected_date.isoformat(),
    )

    try:
        result = await get_weather_by_date(
            latitude,
            longitude,
            selected_date,
            days=1,
        )

        return result

    except HTTPException:
        raise

    except Exception:
        logger.exception("Unexpected error fetching selected-date weather")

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
    Fetch hourly weather data for the selected date
    and preceding days.
    """

    today = datetime.now(
        ZoneInfo(WEATHER_TIMEZONE)
    ).date()

    if end_date > today:
        raise HTTPException(
            status_code=400,
            detail="End date cannot be in the future.",
        )

    start_date = end_date - timedelta(days=days - 1)

    # Recent data: use the forecast API's past_days parameter.
    # Older data: use the historical archive API.
    past_days = (today - start_date).days

    if past_days <= 92:
        url = OPEN_METEO_FORECAST_URL
        source = "forecast_api"

        params = {
            "latitude": latitude,
            "longitude": longitude,
            "past_days": max(1, past_days),
            "forecast_days": 0,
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
            "timezone": WEATHER_TIMEZONE,
        }

    else:
        url = OPEN_METEO_ARCHIVE_URL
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
            "timezone": WEATHER_TIMEZONE,
        }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            weather_data = response.json()

    except httpx.HTTPStatusError as exc:
        status_code = exc.response.status_code

        logger.exception(
            "Weather provider HTTP error: %s",
            status_code,
        )

        if status_code == 429:
            raise HTTPException(
                status_code=503,
                detail="Weather provider rate limit reached. Try again shortly.",
            )

        raise HTTPException(
            status_code=502,
            detail="Weather provider returned an error for this date range.",
        )

    except httpx.RequestError:
        logger.exception("Unable to connect to weather provider")

        raise HTTPException(
            status_code=503,
            detail="Unable to connect to the weather provider.",
        )

    except ValueError:
        raise HTTPException(
            status_code=502,
            detail="Weather provider returned an invalid response.",
        )

    if not isinstance(weather_data, dict):
        raise HTTPException(
            status_code=502,
            detail="Invalid weather provider response.",
        )

    hourly = weather_data.get("hourly")

    if not isinstance(hourly, dict) or not hourly.get("time"):
        raise HTTPException(
            status_code=404,
            detail="No hourly weather data found for this date range.",
        )

    # Keep only the requested date range.
    filtered_indices = [
        index
        for index, timestamp in enumerate(hourly["time"])
        if start_date.isoformat()
        <= timestamp[:10]
        <= end_date.isoformat()
    ]

    filtered_hourly = {
        key: [values[index] for index in filtered_indices]
        for key, values in hourly.items()
        if isinstance(values, list)
    }

    if not filtered_hourly.get("time"):
        raise HTTPException(
            status_code=404,
            detail="No weather records found for the requested dates.",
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
            "timezone": weather_data.get(
                "timezone",
                WEATHER_TIMEZONE,
            ),
        },
        "data_source": source,
        "units": weather_data.get("hourly_units", {}),
        "hourly": filtered_hourly,
    }
