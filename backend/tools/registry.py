"""Registre des outils : schémas OpenAI, validation Pydantic, exécution sans exception."""

from __future__ import annotations

import json
from typing import Any, Callable

from pydantic import BaseModel, ValidationError

from approvals import create_pending
from schemas import (
    CalendarEventArgs,
    SaveOfferArgs,
    SearchOffersArgs,
    SendEmailArgs,
    WeatherArgs,
    WebSearchArgs,
)
from tools.memory_tool import save_offer
from tools.tavily import search_offers, web_search
from tools.weather import get_weather

ToolFn = Callable[..., dict[str, Any]]


def _schema(name: str, description: str, model: type[BaseModel]) -> dict[str, Any]:
    raw = model.model_json_schema()
    raw.pop("title", None)
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": raw,
        },
    }


TOOL_SCHEMAS: list[dict[str, Any]] = [
    _schema(
        "search_offers",
        "Recherche des offres d'emploi, missions freelance ou stages. Retourne titre, source, url, résumé.",
        SearchOffersArgs,
    ),
    _schema("web_search", "Recherche web générale pour contextualiser une offre ou une entreprise.", WebSearchArgs),
    _schema("get_weather", "Météo actuelle et prévision courte pour une ville.", WeatherArgs),
    _schema("save_offer", "Enregistre une offre dans la short-list de la session.", SaveOfferArgs),
    _schema(
        "send_email",
        "Prépare un email. N'envoie rien : crée une demande de validation humaine.",
        SendEmailArgs,
    ),
    _schema(
        "create_calendar_event",
        "Prépare un événement Google Calendar. Ne crée rien : demande une validation humaine.",
        CalendarEventArgs,
    ),
]

ARG_MODELS: dict[str, type[BaseModel]] = {
    "search_offers": SearchOffersArgs,
    "web_search": WebSearchArgs,
    "get_weather": WeatherArgs,
    "save_offer": SaveOfferArgs,
    "send_email": SendEmailArgs,
    "create_calendar_event": CalendarEventArgs,
}


def execute_tool(session_id: str, name: str, raw_arguments: str) -> dict[str, Any]:
    try:
        parsed = json.loads(raw_arguments or "{}")
        if not isinstance(parsed, dict):
            return {"ok": False, "error": "les arguments doivent être un objet JSON"}
    except json.JSONDecodeError:
        return {"ok": False, "error": "arguments JSON invalides"}

    model = ARG_MODELS.get(name)
    if model is None:
        return {"ok": False, "error": f"outil inconnu: {name}"}

    try:
        args = model.model_validate(parsed)
    except ValidationError as exc:
        return {
            "ok": False,
            "error": "arguments invalides",
            "details": json.loads(exc.json()),
        }

    try:
        return _dispatch(session_id, name, args)
    except Exception as exc:  # la boucle agent ne doit jamais casser
        return {"ok": False, "error": f"échec outil {name}: {exc}"}


def _dispatch(session_id: str, name: str, args: BaseModel) -> dict[str, Any]:
    data = args.model_dump()
    if name == "search_offers":
        return search_offers(**data)
    if name == "web_search":
        return web_search(**data)
    if name == "get_weather":
        return get_weather(**data)
    if name == "save_offer":
        return save_offer(session_id, **data)
    if name == "send_email":
        return create_pending(session_id, "send_email", data)
    if name == "create_calendar_event":
        return create_pending(session_id, "create_calendar_event", data)
    return {"ok": False, "error": f"outil inconnu: {name}"}
