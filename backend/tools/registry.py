"""Registre étape 1 : recherche et météo."""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, ValidationError

from schemas import SaveOfferArgs, SearchOffersArgs, WeatherArgs, WebSearchArgs
from tools.memory_tool import save_offer
from tools.tavily import search_offers, web_search
from tools.weather import get_weather


def _schema(name: str, description: str, model: type[BaseModel]) -> dict[str, Any]:
    raw = model.model_json_schema()
    raw.pop("title", None)
    return {"type": "function", "function": {"name": name, "description": description, "parameters": raw}}


TOOL_SCHEMAS: list[dict[str, Any]] = [
    _schema("search_offers", "Recherche des offres d'emploi, missions ou stages.", SearchOffersArgs),
    _schema("web_search", "Recherche web générale.", WebSearchArgs),
    _schema("get_weather", "Météo actuelle et prévision courte.", WeatherArgs),
    _schema("save_offer", "Enregistre une offre dans la short-list de la session.", SaveOfferArgs),
]

ARG_MODELS: dict[str, type[BaseModel]] = {
    "search_offers": SearchOffersArgs,
    "web_search": WebSearchArgs,
    "get_weather": WeatherArgs,
    "save_offer": SaveOfferArgs,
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
        return {"ok": False, "error": "arguments invalides", "details": json.loads(exc.json())}
    try:
        data = args.model_dump()
        if name == "search_offers":
            return search_offers(**data)
        if name == "web_search":
            return web_search(**data)
        if name == "get_weather":
            return get_weather(**data)
        if name == "save_offer":
            return save_offer(session_id, **data)
        return {"ok": False, "error": f"outil inconnu: {name}"}
    except Exception as exc:
        return {"ok": False, "error": f"échec outil {name}: {exc}"}
