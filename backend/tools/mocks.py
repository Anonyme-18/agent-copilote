"""Réponses mockées réalistes pour DEMO_OFFLINE=1 (démo sans Wi-Fi)."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from config import settings

MOCK_OFFERS: list[dict[str, str]] = [
    {
        "title": "Développeur Full Stack React / Python — remote Afrique de l'Ouest",
        "source": "Talent2Africa",
        "url": "https://talent2africa.com/offres/fullstack-react-python-remote",
        "summary": "CDI remote, stack React, FastAPI et PostgreSQL. Équipe distribuée Cotonou–Dakar–Abidjan. 3+ ans d'expérience.",
    },
    {
        "title": "AI Engineer — agents LLM et RAG (remote)",
        "source": "Andela",
        "url": "https://andela.com/careers/ai-engineer-llm-remote",
        "summary": "Conception d'agents outillés, évaluation de prompts, mise en production FastAPI. Télétravail, fuseau WAT accepté.",
    },
    {
        "title": "Mission freelance Next.js / TypeScript — 3 mois",
        "source": "Malt",
        "url": "https://www.malt.fr/profile/mission-nextjs-afrique-ouest",
        "summary": "Refonte d'un portail RH. Next.js App Router, Tailwind, API REST. Remote, réunions calées sur Cotonou.",
    },
    {
        "title": "Stage développement Full Stack — Sèmè City, Cotonou",
        "source": "Sèmè City",
        "url": "https://semecity.bj/opportunites/stage-fullstack-2026",
        "summary": "Stage 6 mois au sein de l'incubateur. Python, JavaScript, bases SQL. Candidatures ouvertes aux profils Bénin.",
    },
    {
        "title": "Ingénieur logiciel backend — fintech, hybride Cotonou",
        "source": "Go Africa Online Jobs",
        "url": "https://www.goafricaonline.com/jobs/backend-fintech-cotonou",
        "summary": "APIs de paiement mobile money, Python, files d'attente, observabilité. 2 jours remote / semaine.",
    },
]


def mock_search_offers(query: str, location: str = "", remote_only: bool = False) -> dict[str, Any]:
    offers = list(MOCK_OFFERS)
    blob = f"{query} {location}".lower()
    if remote_only or "remote" in blob:
        offers = [
            item
            for item in offers
            if "remote" in (item["title"] + item["summary"]).lower() or "télétravail" in item["summary"].lower()
        ]
        if not offers:
            offers = list(MOCK_OFFERS[:3])
    if location:
        loc = location.lower()
        offers = sorted(
            offers,
            key=lambda item: loc not in (item["title"] + item["summary"] + item["source"]).lower(),
        )
    return {
        "ok": True,
        "mocked": True,
        "query": query,
        "location": location,
        "remote_only": remote_only,
        "offers": offers[:5],
    }


def mock_web_search(query: str) -> dict[str, Any]:
    return {
        "ok": True,
        "mocked": True,
        "query": query,
        "results": [
            {
                "title": "Marché de l'emploi tech en Afrique de l'Ouest — 2026",
                "url": "https://example.org/emploi-tech-afrique-ouest",
                "summary": "La demande Full Stack et IA reste forte à Cotonou, Abidjan, Dakar et Lagos, avec une hausse des postes remote.",
            },
            {
                "title": f"Résultats pour : {query}",
                "url": "https://example.org/search",
                "summary": "Synthèse mockée pour la démo hors-ligne de l'atelier Building AI Agents.",
            },
        ],
    }


def mock_weather(city: str) -> dict[str, Any]:
    now = datetime.now(ZoneInfo(settings.timezone))
    tomorrow = (now + timedelta(days=1)).date().isoformat()
    city_label = city.strip() or "Cotonou"
    return {
        "ok": True,
        "mocked": True,
        "city": city_label,
        "current": {
            "temp_c": 29.0,
            "condition": "Partiellement nuageux",
            "humidity": 78,
            "wind_kph": 14.0,
            "observed_at": now.strftime("%Y-%m-%d %H:%M"),
        },
        "forecast": [
            {
                "date": now.date().isoformat(),
                "max_c": 31.0,
                "min_c": 26.0,
                "condition": "Averses locales l'après-midi",
            },
            {
                "date": tomorrow,
                "max_c": 30.0,
                "min_c": 25.5,
                "condition": "Ciel voilé, humidité élevée, pas d'orage prévu le matin",
            },
        ],
    }


def mock_send_email(to: str, subject: str, body: str) -> dict[str, Any]:
    return {
        "ok": True,
        "mocked": True,
        "message_id": "offline-mail-cotonou-001",
        "to": to,
        "subject": subject,
        "bytes": len(body.encode("utf-8")),
    }


def mock_calendar_event(title: str, start_iso: str, duration_minutes: int, description: str = "") -> dict[str, Any]:
    return {
        "ok": True,
        "mocked": True,
        "event_id": "offline-cal-cotonou-001",
        "html_link": "https://calendar.google.com/calendar/event?eid=offline-demo",
        "title": title,
        "start_iso": start_iso,
        "duration_minutes": duration_minutes,
        "description": description,
    }
