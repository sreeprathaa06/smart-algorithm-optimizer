"""Reusable validation helpers for weather coordinates and Open-Meteo payloads."""

import math
from typing import Any, Optional

from fastapi import HTTPException


def validate_coordinates(latitude: float, longitude: float) -> None:
    """Validate latitude (-90..90) and longitude (-180..180)."""
    if (
        not isinstance(latitude, (int, float))
        or isinstance(latitude, bool)
        or not math.isfinite(latitude)
        or not -90 <= latitude <= 90
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid latitude: must be a finite number between -90 and 90",
        )

    if (
        not isinstance(longitude, (int, float))
        or isinstance(longitude, bool)
        or not math.isfinite(longitude)
        or not -180 <= longitude <= 180
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid longitude: must be a finite number between -180 and 180",
        )


def safe_numeric(value: Any) -> Optional[float]:
    """Return value as float if it is a finite non-boolean number, else None."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)) and math.isfinite(value):
        return float(value)
    return None


def validate_hourly_payload(data: Any) -> dict[str, Any]:
    """Validate that an Open-Meteo JSON response contains a usable hourly dict."""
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

    times = hourly.get("time")
    if not isinstance(times, list) or not times:
        raise HTTPException(
            status_code=404,
            detail="No weather data available for the requested range",
        )

    return hourly


def unique_timestamp_indices(times: list[Any]) -> list[tuple[int, str]]:
    """Return (index, timestamp) pairs excluding empty or duplicate timestamps."""
    seen: set[str] = set()
    valid: list[tuple[int, str]] = []

    for index, timestamp in enumerate(times):
        if not isinstance(timestamp, str):
            continue
        cleaned = timestamp.strip()
        if not cleaned or cleaned in seen:
            continue
        seen.add(cleaned)
        valid.append((index, cleaned))

    return valid


def validate_daily_records(daily_records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Validate that daily summary records are non-empty and have unique dates."""
    if not daily_records:
        raise HTTPException(
            status_code=404,
            detail="No valid daily weather records available",
        )

    seen_dates: set[str] = set()
    for record in daily_records:
        day = record.get("date")
        if not isinstance(day, str) or not day.strip():
            raise HTTPException(
                status_code=502,
                detail="Weather summary contains an invalid date entry",
            )
        if day in seen_dates:
            raise HTTPException(
                status_code=502,
                detail=f"Duplicate date detected in weather summary: {day}",
            )
        seen_dates.add(day)

    return daily_records
