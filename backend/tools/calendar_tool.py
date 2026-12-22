"""Google Calendar : préparation (HITL) puis création réelle après confirmation."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
from urllib.parse import quote
from zoneinfo import ZoneInfo

import httpx

from config import settings
from tools.mocks import mock_calendar_event

TOKEN_URL = "https://oauth2.googleapis.com/token"
EVENTS_URL = "https://www.googleapis.com/calendar/v3/calendars/{calendar_id}/events"


def execute_calendar_event(
    title: str,
    start_iso: str,
    duration_minutes: int,
    description: str = "",
) -> dict[str, Any]:
    if settings.demo_offline:
        return mock_calendar_event(title, start_iso, duration_minutes, description)

    if not (settings.google_client_id and settings.google_client_secret and settings.google_refresh_token):
        return {"ok": False, "error": "identifiants Google Calendar manquants"}

    try:
        start = datetime.fromisoformat(start_iso.replace("Z", "+00:00"))
    except ValueError:
        return {"ok": False, "error": "start_iso invalide, attendu ISO-8601"}

    if start.tzinfo is None:
        start = start.replace(tzinfo=ZoneInfo(settings.timezone))
    end = start + timedelta(minutes=duration_minutes)

    token = _access_token()
    if not token.get("ok"):
        return token

    body = {
        "summary": title,
        "description": description,
        "start": {"dateTime": start.isoformat(), "timeZone": settings.timezone},
        "end": {"dateTime": end.isoformat(), "timeZone": settings.timezone},
    }
    calendar_id = quote(settings.google_calendar_id or "primary", safe="")
    try:
        with httpx.Client(timeout=settings.http_timeout_seconds) as client:
            response = client.post(
                EVENTS_URL.format(calendar_id=calendar_id),
                headers={"Authorization": f"Bearer {token['access_token']}"},
                json=body,
            )
            response.raise_for_status()
            payload = response.json()
    except httpx.TimeoutException:
        return {"ok": False, "error": f"délai Google Calendar dépassé ({settings.http_timeout_seconds:g} s)"}
    except (httpx.HTTPError, ValueError) as exc:
        return {"ok": False, "error": f"erreur Google Calendar: {exc}"}

    return {
        "ok": True,
        "event_id": payload.get("id"),
        "html_link": payload.get("htmlLink"),
        "title": title,
        "start_iso": start.isoformat(),
        "duration_minutes": duration_minutes,
    }


def _access_token() -> dict[str, Any]:
    try:
        with httpx.Client(timeout=settings.http_timeout_seconds) as client:
            response = client.post(
                TOKEN_URL,
                data={
                    "client_id": settings.google_client_id,
                    "client_secret": settings.google_client_secret,
                    "refresh_token": settings.google_refresh_token,
                    "grant_type": "refresh_token",
                },
            )
            response.raise_for_status()
            payload = response.json()
    except httpx.TimeoutException:
        return {"ok": False, "error": f"délai OAuth Google dépassé ({settings.http_timeout_seconds:g} s)"}
    except (httpx.HTTPError, ValueError) as exc:
        return {"ok": False, "error": f"erreur OAuth Google: {exc}"}

    access = payload.get("access_token")
    if not access:
        return {"ok": False, "error": "access_token Google absent"}
    return {"ok": True, "access_token": access}
