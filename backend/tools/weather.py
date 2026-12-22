"""Météo actuelle et prévision courte via WeatherAPI."""

from __future__ import annotations

from typing import Any

import httpx

from config import settings
from tools.mocks import mock_weather

WEATHER_URL = "https://api.weatherapi.com/v1/forecast.json"


def get_weather(city: str) -> dict[str, Any]:
    if settings.demo_offline:
        return mock_weather(city)
    if not settings.weather_api_key:
        return {"ok": False, "error": "WEATHER_API_KEY manquante"}

    try:
        with httpx.Client(timeout=settings.http_timeout_seconds) as client:
            response = client.get(
                WEATHER_URL,
                params={
                    "key": settings.weather_api_key,
                    "q": city,
                    "days": 2,
                    "lang": "fr",
                    "aqi": "no",
                    "alerts": "no",
                },
            )
            response.raise_for_status()
            payload = response.json()
    except httpx.TimeoutException:
        return {"ok": False, "error": f"délai WeatherAPI dépassé ({settings.http_timeout_seconds:g} s)"}
    except (httpx.HTTPError, ValueError) as exc:
        return {"ok": False, "error": f"erreur WeatherAPI: {exc}"}

    location = payload.get("location") or {}
    current = payload.get("current") or {}
    days = (payload.get("forecast") or {}).get("forecastday") or []
    forecast = []
    for day in days[:2]:
        info = day.get("day") or {}
        condition = (info.get("condition") or {}).get("text") or ""
        forecast.append(
            {
                "date": day.get("date"),
                "max_c": info.get("maxtemp_c"),
                "min_c": info.get("mintemp_c"),
                "condition": condition,
            }
        )
    return {
        "ok": True,
        "city": location.get("name") or city,
        "current": {
            "temp_c": current.get("temp_c"),
            "condition": (current.get("condition") or {}).get("text"),
            "humidity": current.get("humidity"),
            "wind_kph": current.get("wind_kph"),
            "observed_at": current.get("last_updated"),
        },
        "forecast": forecast,
    }
