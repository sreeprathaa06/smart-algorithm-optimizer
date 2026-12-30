import asyncio
from collections import defaultdict
from datetime import date, datetime, timedelta
import logging
import time
from typing import Any, Optional
from zoneinfo import ZoneInfo

import httpx
from fastapi import HTTPException

logger = logging.getLogger(__name__)

# Simple in-memory TTL cache to reduce duplicate Open-Meteo calls (30 minutes)
CACHE_TTL_SECONDS = 1800
_weather_cache: dict[tuple[float, float, str, int], tuple[float, dict]] = {}
MAX_RETRIES = 2
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


def _parse_retry_after(header_value: Optional[str]) -> Optional[float]:
    """Parse numeric Retry-After header (seconds), capped to keep requests responsive."""
    if not header_value:
        return None
    try:
        seconds = float(header_value.strip())
        if seconds < 0:
            return None
        return min(seconds, 5.0)
    except ValueError:
        return None


async def _fetch_open_meteo_with_retry(
    url: str,
    params: dict[str, Any],
    source: str,
) -> dict[str, Any]:
    """Fetch Open-Meteo JSON with limited retries and exponential backoff on 429/5xx."""
    last_exc: Optional[Exception] = None

    async with httpx.AsyncClient(timeout=20.0) as client:
        for attempt in range(MAX_RETRIES + 1):
            logger.info(
                "Calling Open-Meteo (%s) attempt=%d/%d url=%s",
                source,
                attempt + 1,
                MAX_RETRIES + 1,
                url,
            )
            response = await client.get(url, params=params)
            logger.info(
                "Open-Meteo responded (%s) status=%s url=%s",
                source,
                response.status_code,
                response.url,
            )

            if response.status_code in RETRYABLE_STATUS_CODES and attempt < MAX_RETRIES:
                retry_after = _parse_retry_after(response.headers.get("Retry-After"))
                delay = retry_after if retry_after is not None else float(2 ** attempt)
                logger.warning(
                    "Retryable Open-Meteo status=%s (%s); sleeping %.1fs before retry",
                    response.status_code,
                    source,
                    delay,
                )
                await asyncio.sleep(delay)
                continue

            response.raise_for_status()
            return response.json()

    if last_exc:
        raise last_exc
    raise RuntimeError("Open-Meteo request failed unexpectedly")

WEATHER_UNITS = {
    "temperature": "°C",
    "humidity": "%",
    "pressure": "hPa",
    "wind_speed": "km/h",
}


def validate_coordinates(latitude: float, longitude: float) -> None:
    """Validate that latitude and longitude are within valid geographic bounds."""
    if not -90 <= latitude <= 90:
        raise HTTPException(
            status_code=400,
            detail="Invalid latitude: must be between -90 and 90",
        )

    if not -180 <= longitude <= 180:
        raise HTTPException(
            status_code=400,
            detail="Invalid longitude: must be between -180 and 180",
        )


def _safe_value(values: Any, index: int) -> Optional[float]:
    """Safely read a value from a list by index, returning None if missing."""
    if not isinstance(values, list) or index >= len(values):
        return None

    value = values[index]
    if value is None:
        return None

    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return value

    return None


def _safe_average(values: list[Optional[float]]) -> Optional[float]:
    """Calculate the average of non-missing numeric values, rounded to 2 decimals."""
    valid_values = [
        v for v in values
        if isinstance(v, (int, float)) and not isinstance(v, bool)
    ]

    if not valid_values:
        return None

    return round(sum(valid_values) / len(valid_values), 2)


async def get_recent_weather(latitude: float, longitude: float) -> dict:
    """
    Fetch 7 days of recent hourly weather data from Open-Meteo.
    Returns temperature (°C), relative humidity (%), pressure (hPa), and wind speed (km/h).
    """
    validate_coordinates(latitude, longitude)

    url = "https://api.open-meteo.com/v1/forecast"

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "hourly": (
            "temperature_2m,"
            "relative_humidity_2m,"
            "pressure_msl,"
            "wind_speed_10m"
        ),
        "past_days": 7,
        "forecast_days": 0,
        "timezone": "Asia/Kolkata",
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            data = response.json()

    except httpx.HTTPStatusError:
        raise HTTPException(
            status_code=502,
            detail="Weather provider returned an error",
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

    if not isinstance(data, dict):
        raise HTTPException(
            status_code=502,
            detail="Weather provider returned an unexpected response format",
        )

    hourly = data.get("hourly")
    if not isinstance(hourly, dict):
        raise HTTPException(
            status_code=502,
            detail="Weather provider response is missing hourly data",
        )

    times = hourly.get("time", [])
    if not isinstance(times, list) or not times:
        raise HTTPException(
            status_code=404,
            detail="No weather data available",
        )

    temperatures = hourly.get("temperature_2m", [])
    humidities = hourly.get("relative_humidity_2m", [])
    pressures = hourly.get("pressure_msl", [])
    wind_speeds = hourly.get("wind_speed_10m", [])

    weather_records = []

    for i, timestamp in enumerate(times):
        if not isinstance(timestamp, str) or not timestamp.strip():
            continue

        weather_records.append({
            "time": timestamp,
            "temperature": _safe_value(temperatures, i),
            "humidity": _safe_value(humidities, i),
            "pressure": _safe_value(pressures, i),
            "wind_speed": _safe_value(wind_speeds, i),
        })

    if not weather_records:
        raise HTTPException(
            status_code=404,
            detail="No valid weather records available",
        )

    return {
        "success": True,
        "latitude": latitude,
        "longitude": longitude,
        "units": WEATHER_UNITS,
        "total_records": len(weather_records),
        "weather_data": weather_records,
    }


async def get_daily_weather_summary(latitude: float, longitude: float) -> dict:
    """
    Reuse recent hourly weather data and summarize it into daily averages.
    Missing hourly values are safely ignored; if a day has no valid values
    for a metric, that metric's average is returned as null.
    """
    recent = await get_recent_weather(latitude, longitude)
    hourly_records = recent.get("weather_data", [])

    grouped: dict[str, dict[str, list[Optional[float]]]] = defaultdict(
        lambda: {
            "temperature": [],
            "humidity": [],
            "pressure": [],
            "wind_speed": [],
        }
    )

    for record in hourly_records:
        timestamp = record.get("time")
        if not isinstance(timestamp, str) or "T" not in timestamp:
            continue

        day = timestamp.split("T", 1)[0]
        grouped[day]["temperature"].append(record.get("temperature"))
        grouped[day]["humidity"].append(record.get("humidity"))
        grouped[day]["pressure"].append(record.get("pressure"))
        grouped[day]["wind_speed"].append(record.get("wind_speed"))

    if not grouped:
        raise HTTPException(
            status_code=404,
            detail="No daily weather summary available",
        )

    daily_summary = []

    for day in sorted(grouped.keys()):
        metrics = grouped[day]
        daily_summary.append({
            "date": day,
            "record_count": len(metrics["temperature"]),
            "temperature_avg": _safe_average(metrics["temperature"]),
            "humidity_avg": _safe_average(metrics["humidity"]),
            "pressure_avg": _safe_average(metrics["pressure"]),
            "wind_speed_avg": _safe_average(metrics["wind_speed"]),
        })

    return {
        "success": True,
        "latitude": latitude,
        "longitude": longitude,
        "units": WEATHER_UNITS,
        "total_days": len(daily_summary),
        "daily_data": daily_summary,
    }


async def get_weather_by_date(
    latitude: float,
    longitude: float,
    selected_date: date,
    days: int = 7,
) -> dict:
    """
    Fetch daily average weather data for the selected date and the preceding
    (days - 1) days (default: 7 days total = selected date + preceding 6 days).

    Automatically chooses the Open-Meteo Forecast API for recent dates
    (within the last 90 days) and the Archive API for older historical dates.
    Future dates are rejected.
    """
    validate_coordinates(latitude, longitude)

    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    if selected_date > today:
        raise HTTPException(
            status_code=400,
            detail="selected_date cannot be in the future",
        )

    start_date = selected_date - timedelta(days=days - 1)
    cache_key = (round(latitude, 4), round(longitude, 4), selected_date.isoformat(), days)
    cached = _weather_cache.get(cache_key)
    if cached and (time.monotonic() - cached[0]) < CACHE_TTL_SECONDS:
        logger.info("Returning cached weather data for key=%s", cache_key)
        return cached[1]

    if selected_date >= today - timedelta(days=7):
        url = "https://api.open-meteo.com/v1/forecast"
        source = "forecast_api"
        params = {
            "latitude": latitude,
            "longitude": longitude,
            "hourly": (
                "temperature_2m,"
                "relative_humidity_2m,"
                "surface_pressure,"
                "wind_speed_10m"
            ),
            "past_days": 7,
            "forecast_days": 1,
            "temperature_unit": "celsius",
            "wind_speed_unit": "kmh",
            "timezone": "Asia/Kolkata",
        }
    else:
        if selected_date >= today - timedelta(days=90):
            url = "https://api.open-meteo.com/v1/forecast"
            source = "forecast_api"
        else:
            url = "https://archive-api.open-meteo.com/v1/archive"
            source = "historical_weather_api"

        params = {
            "latitude": latitude,
            "longitude": longitude,
            "start_date": start_date.isoformat(),
            "end_date": selected_date.isoformat(),
            "hourly": (
                "temperature_2m,"
                "relative_humidity_2m,"
                "surface_pressure,"
                "wind_speed_10m"
            ),
            "temperature_unit": "celsius",
            "wind_speed_unit": "kmh",
            "timezone": "Asia/Kolkata",
        }

    try:
        data = await _fetch_open_meteo_with_retry(url, params, source)

    except httpx.TimeoutException as exc:
        logger.warning(
            "Open-Meteo timeout (%s) url=%s start_date=%s end_date=%s: %s",
            source,
            url,
            start_date.isoformat(),
            selected_date.isoformat(),
            exc,
        )
        raise HTTPException(
            status_code=504,
            detail="Weather provider timed out. Please try again.",
        )
    except httpx.HTTPStatusError as exc:
        logger.warning(
            "Open-Meteo HTTP error (%s) status=%s url=%s body=%s",
            source,
            exc.response.status_code,
            exc.request.url,
            exc.response.text[:500],
        )
        if exc.response.status_code == 429:
            raise HTTPException(
                status_code=429,
                detail="Weather provider rate limit reached. Please try again shortly.",
            )
        raise HTTPException(
            status_code=502,
            detail=f"Weather provider returned HTTP {exc.response.status_code} for this date range",
        )
    except httpx.RequestError as exc:
        logger.warning(
            "Open-Meteo request error (%s) type=%s url=%s start_date=%s end_date=%s: %s",
            source,
            type(exc).__name__,
            url,
            start_date.isoformat(),
            selected_date.isoformat(),
            exc,
        )
        raise HTTPException(
            status_code=503,
            detail="Unable to connect to the weather provider",
        )
    except ValueError as exc:
        logger.warning(
            "Open-Meteo invalid JSON (%s) url=%s: %s",
            source,
            url,
            exc,
        )
        raise HTTPException(
            status_code=502,
            detail="Weather provider returned an invalid response",
        )

    if not isinstance(data, dict):
        raise HTTPException(
            status_code=502,
            detail="Weather provider returned an unexpected response format",
        )

    hourly = data.get("hourly")
    if not isinstance(hourly, dict):
        raise HTTPException(
            status_code=502,
            detail="Weather provider response is missing hourly data",
        )

    times = hourly.get("time", [])
    if not isinstance(times, list) or not times:
        raise HTTPException(
            status_code=404,
            detail="No weather data found for this date range",
        )

    temperatures = hourly.get("temperature_2m", [])
    humidities = hourly.get("relative_humidity_2m", [])
    pressures = hourly.get("surface_pressure") or hourly.get("pressure_msl", [])
    wind_speeds = hourly.get("wind_speed_10m", [])

    grouped: dict[str, dict[str, list[Optional[float]]]] = defaultdict(
        lambda: {
            "temperature": [],
            "humidity": [],
            "pressure": [],
            "wind_speed": [],
        }
    )

    start_iso = start_date.isoformat()
    end_iso = selected_date.isoformat()

    for i, timestamp in enumerate(times):
        if not isinstance(timestamp, str) or "T" not in timestamp:
            continue

        day = timestamp.split("T", 1)[0]
        if not (start_iso <= day <= end_iso):
            continue
        grouped[day]["temperature"].append(_safe_value(temperatures, i))
        grouped[day]["humidity"].append(_safe_value(humidities, i))
        grouped[day]["pressure"].append(_safe_value(pressures, i))
        grouped[day]["wind_speed"].append(_safe_value(wind_speeds, i))

    if not grouped:
        raise HTTPException(
            status_code=404,
            detail="No valid daily weather records found for this date range",
        )

    daily_summary = []

    for day in sorted(grouped.keys()):
        metrics = grouped[day]
        daily_summary.append({
            "date": day,
            "record_count": len(metrics["temperature"]),
            "temperature_avg": _safe_average(metrics["temperature"]),
            "humidity_avg": _safe_average(metrics["humidity"]),
            "pressure_avg": _safe_average(metrics["pressure"]),
            "wind_speed_avg": _safe_average(metrics["wind_speed"]),
        })

    result = {
        "success": True,
        "selected_date": selected_date.isoformat(),
        "date_range": {
            "start_date": start_date.isoformat(),
            "end_date": selected_date.isoformat(),
            "timezone": data.get("timezone", "Asia/Kolkata"),
        },
        "latitude": latitude,
        "longitude": longitude,
        "data_source": source,
        "units": WEATHER_UNITS,
        "total_days": len(daily_summary),
        "daily_data": daily_summary,
    }
    _weather_cache[cache_key] = (time.monotonic(), result)
    return result
