
import asyncio
import logging
import os
import time

from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Any, Optional
from zoneinfo import ZoneInfo

import httpx
from fastapi import HTTPException


logger = logging.getLogger(__name__)

TIMEZONE = "Asia/Kolkata"

CACHE_TTL_SECONDS = 1800
MAX_RETRIES = 2

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}

_weather_cache: dict[
    tuple[float, float, str, int],
    tuple[float, dict]
] = {}


WEATHER_UNITS = {
    "temperature": "°C",
    "humidity": "%",
    "pressure": "hPa",
    "wind_speed": "km/h",
}


def validate_coordinates(latitude: float, longitude: float) -> None:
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
    if not isinstance(values, list) or index >= len(values):
        return None

    value = values[index]

    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)

    return None


def _safe_average(values: list[Optional[float]]) -> Optional[float]:
    valid_values = [
        value
        for value in values
        if isinstance(value, (int, float))
        and not isinstance(value, bool)
    ]

    if not valid_values:
        return None

    return round(sum(valid_values) / len(valid_values), 2)


async def _fetch_open_meteo_with_retry(
    url: str,
    params: dict[str, Any],
    source: str,
) -> dict[str, Any]:

    async with httpx.AsyncClient(timeout=20.0) as client:

        for attempt in range(MAX_RETRIES + 1):

            try:
                logger.info(
                    "Calling Open-Meteo source=%s attempt=%s",
                    source,
                    attempt + 1,
                )

                response = await client.get(url, params=params)

                logger.info(
                    "Open-Meteo status=%s",
                    response.status_code,
                )

                if (
                    response.status_code in RETRYABLE_STATUS_CODES
                    and attempt < MAX_RETRIES
                ):
                    await asyncio.sleep(2 ** attempt)
                    continue

                response.raise_for_status()

                return response.json()

            except httpx.HTTPStatusError:
                raise

            except httpx.RequestError:
                if attempt == MAX_RETRIES:
                    raise

                await asyncio.sleep(2 ** attempt)

    raise RuntimeError("Open-Meteo request failed")


async def get_recent_weather(
    latitude: float,
    longitude: float,
) -> dict:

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
        "temperature_unit": "celsius",
        "wind_speed_unit": "kmh",
        "timezone": TIMEZONE,
    }

    try:
        data = await _fetch_open_meteo_with_retry(
            url,
            params,
            "recent_weather",
        )

    except httpx.HTTPStatusError as exc:
        logger.exception("Recent Open-Meteo HTTP error")

        raise HTTPException(
            status_code=502,
            detail=f"Weather provider returned HTTP {exc.response.status_code}",
        )

    except httpx.RequestError:
        raise HTTPException(
            status_code=503,
            detail="Unable to connect to the weather provider",
        )

    except (ValueError, RuntimeError):
        raise HTTPException(
            status_code=502,
            detail="Weather provider returned invalid data",
        )

    hourly = data.get("hourly")

    if not isinstance(hourly, dict):
        raise HTTPException(
            status_code=502,
            detail="Weather provider response is missing hourly data",
        )

    times = hourly.get("time", [])

    if not times:
        raise HTTPException(
            status_code=404,
            detail="No weather data available",
        )

    temperatures = hourly.get("temperature_2m", [])
    humidities = hourly.get("relative_humidity_2m", [])
    pressures = hourly.get("pressure_msl", [])
    wind_speeds = hourly.get("wind_speed_10m", [])

    records = []

    for index, timestamp in enumerate(times):

        if not isinstance(timestamp, str):
            continue

        records.append({
            "time": timestamp,
            "temperature": _safe_value(temperatures, index),
            "humidity": _safe_value(humidities, index),
            "pressure": _safe_value(pressures, index),
            "wind_speed": _safe_value(wind_speeds, index),
        })

    if not records:
        raise HTTPException(
            status_code=404,
            detail="No valid weather records available",
        )

    return {
        "success": True,
        "latitude": latitude,
        "longitude": longitude,
        "units": WEATHER_UNITS,
        "total_records": len(records),
        "weather_data": records,
    }


async def get_daily_weather_summary(
    latitude: float,
    longitude: float,
) -> dict:

    recent = await get_recent_weather(latitude, longitude)

    grouped = defaultdict(
        lambda: {
            "temperature": [],
            "humidity": [],
            "pressure": [],
            "wind_speed": [],
        }
    )

    for record in recent.get("weather_data", []):

        timestamp = record.get("time")

        if not isinstance(timestamp, str) or "T" not in timestamp:
            continue

        day = timestamp.split("T", 1)[0]

        grouped[day]["temperature"].append(record.get("temperature"))
        grouped[day]["humidity"].append(record.get("humidity"))
        grouped[day]["pressure"].append(record.get("pressure"))
        grouped[day]["wind_speed"].append(record.get("wind_speed"))

    daily_data = []

    for day in sorted(grouped):

        metrics = grouped[day]

        daily_data.append({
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
        "total_days": len(daily_data),
        "daily_data": daily_data,
    }


def _build_selected_day_result(
    latitude: float,
    longitude: float,
    selected_date: date,
    records: list[dict],
    source: str,
    timezone: str = TIMEZONE,
) -> dict:

    if not records:
        raise ValueError("No hourly weather records available")

    metrics = {
        "temperature": [],
        "humidity": [],
        "pressure": [],
        "wind_speed": [],
    }

    for record in records:
        for metric in metrics:
            metrics[metric].append(record.get(metric))

    result = {
        "success": True,
        "selected_date": selected_date.isoformat(),
        "date_range": {
            "start_date": selected_date.isoformat(),
            "end_date": selected_date.isoformat(),
            "timezone": timezone,
        },
        "latitude": latitude,
        "longitude": longitude,
        "data_source": source,
        "units": WEATHER_UNITS,
        "total_days": 1,
        "daily_data": [{
            "date": selected_date.isoformat(),
            "record_count": len(records),
            "temperature_avg": _safe_average(metrics["temperature"]),
            "humidity_avg": _safe_average(metrics["humidity"]),
            "pressure_avg": _safe_average(metrics["pressure"]),
            "wind_speed_avg": _safe_average(metrics["wind_speed"]),
        }],
    }

    averages = result["daily_data"][0]

    required = [
        "temperature_avg",
        "humidity_avg",
        "pressure_avg",
        "wind_speed_avg",
    ]

    if any(averages[field] is None for field in required):
        raise ValueError(
            "Weather data is incomplete for one or more required metrics"
        )

    return result


async def _fetch_weatherapi_day(
    latitude: float,
    longitude: float,
    selected_date: date,
) -> dict:

    api_key = os.getenv("WEATHERAPI_KEY")

    if not api_key:
        raise RuntimeError("WEATHERAPI_KEY is not configured")

    today = datetime.now(ZoneInfo(TIMEZONE)).date()

    if selected_date < today:

        if selected_date != today - timedelta(days=1):
            raise ValueError(
                "WeatherAPI Free supports only yesterday's historical data"
            )

        endpoint = "https://api.weatherapi.com/v1/history.json"

    else:
        endpoint = "https://api.weatherapi.com/v1/forecast.json"

    params = {
        "key": api_key,
        "q": f"{latitude},{longitude}",
        "dt": selected_date.isoformat(),
        "days": 3,
        "aqi": "no",
        "alerts": "no",
    }

    async with httpx.AsyncClient(timeout=20.0) as client:

        response = await client.get(endpoint, params=params)

        response.raise_for_status()

        data = response.json()

    forecast_days = (
        data.get("forecast", {}).get("forecastday", [])
    )

    selected_day = next(
        (
            item
            for item in forecast_days
            if item.get("date") == selected_date.isoformat()
        ),
        None,
    )

    if not selected_day:
        raise ValueError(
            "WeatherAPI did not return the selected date"
        )

    hours = selected_day.get("hour", [])

    records = []

    for hour in hours:

        records.append({
            "temperature": hour.get("temp_c"),
            "humidity": hour.get("humidity"),
            "pressure": hour.get("pressure_mb"),
            "wind_speed": hour.get("wind_kph"),
        })

    return _build_selected_day_result(
        latitude,
        longitude,
        selected_date,
        records,
        "weatherapi",
        data.get("location", {}).get("tz_id", TIMEZONE),
    )


async def get_weather_by_date(
    latitude: float,
    longitude: float,
    selected_date: date,
    days: int = 1,
) -> dict:

    """
    Fetch weather averages for one selected date.

    Open-Meteo is the primary provider.
    WeatherAPI is the backup provider.

    Supports yesterday, today and tomorrow.
    """

    validate_coordinates(latitude, longitude)

    today = datetime.now(ZoneInfo(TIMEZONE)).date()

    yesterday = today - timedelta(days=1)
    tomorrow = today + timedelta(days=1)

    if selected_date > tomorrow:
        raise HTTPException(
            status_code=400,
            detail="You can select dates only up to tomorrow.",
        )

    cache_key = (
        round(latitude, 4),
        round(longitude, 4),
        selected_date.isoformat(),
        1,
    )

    cached = _weather_cache.get(cache_key)

    if cached and time.monotonic() - cached[0] < CACHE_TTL_SECONDS:
        logger.info("Returning cached weather for %s", selected_date)
        return cached[1]

    if selected_date >= yesterday:

        url = "https://api.open-meteo.com/v1/forecast"

        params = {
            "latitude": latitude,
            "longitude": longitude,
            "hourly": (
                "temperature_2m,"
                "relative_humidity_2m,"
                "surface_pressure,"
                "wind_speed_10m"
            ),
            "past_days": 1,
            "forecast_days": 2,
            "temperature_unit": "celsius",
            "wind_speed_unit": "kmh",
            "timezone": TIMEZONE,
        }

        source = "forecast_api"

    else:

        url = "https://archive-api.open-meteo.com/v1/archive"

        params = {
            "latitude": latitude,
            "longitude": longitude,
            "start_date": selected_date.isoformat(),
            "end_date": selected_date.isoformat(),
            "hourly": (
                "temperature_2m,"
                "relative_humidity_2m,"
                "surface_pressure,"
                "wind_speed_10m"
            ),
            "temperature_unit": "celsius",
            "wind_speed_unit": "kmh",
            "timezone": TIMEZONE,
        }

        source = "historical_weather_api"

    # First attempt: Open-Meteo.
    try:

        data = await _fetch_open_meteo_with_retry(
            url,
            params,
            source,
        )

        hourly = data.get("hourly")

        if not isinstance(hourly, dict):
            raise ValueError("Missing hourly weather data")

        times = hourly.get("time", [])

        temperatures = hourly.get("temperature_2m", [])
        humidities = hourly.get("relative_humidity_2m", [])

        pressures = (
            hourly.get("surface_pressure")
            or hourly.get("pressure_msl", [])
        )

        wind_speeds = hourly.get("wind_speed_10m", [])

        records = []

        for index, timestamp in enumerate(times):

            if not isinstance(timestamp, str):
                continue

            if timestamp.split("T", 1)[0] != selected_date.isoformat():
                continue

            records.append({
                "temperature": _safe_value(temperatures, index),
                "humidity": _safe_value(humidities, index),
                "pressure": _safe_value(pressures, index),
                "wind_speed": _safe_value(wind_speeds, index),
            })

        result = _build_selected_day_result(
            latitude,
            longitude,
            selected_date,
            records,
            source,
            data.get("timezone", TIMEZONE),
        )

        _weather_cache[cache_key] = (
            time.monotonic(),
            result,
        )

        logger.info(
            "Weather retrieved successfully from Open-Meteo for %s",
            selected_date,
        )

        return result

    except (
        httpx.HTTPError,
        ValueError,
        RuntimeError,
    ) as exc:

        logger.warning(
            "Open-Meteo failed for %s: %s",
            selected_date,
            exc,
        )

    # Second attempt: WeatherAPI.
    try:

        result = await _fetch_weatherapi_day(
            latitude,
            longitude,
            selected_date,
        )

        _weather_cache[cache_key] = (
            time.monotonic(),
            result,
        )

        logger.info(
            "Weather retrieved successfully from WeatherAPI for %s",
            selected_date,
        )

        return result

    except Exception as exc:

        logger.exception(
            "WeatherAPI fallback failed for %s",
            selected_date,
        )

        if selected_date < yesterday:
            detail = (
                "Open-Meteo failed. WeatherAPI Free cannot provide "
                "historical data for this older date."
            )
        else:
            detail = (
                "Both weather providers failed to provide data "
                "for the selected date. Please try again shortly."
            )

        raise HTTPException(
            status_code=503,
            detail=detail,
        )
