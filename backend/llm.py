"""Client LLM : OpenAI réel, ou planificateur local si DEMO_OFFLINE sans clé."""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from types import SimpleNamespace
from typing import Any
from zoneinfo import ZoneInfo

from openai import OpenAI

from config import settings


def _tz() -> ZoneInfo:
    return ZoneInfo(settings.timezone)


def get_client() -> Any:
    if settings.demo_offline and not settings.openai_api_key:
        return OfflineClient()
    kwargs: dict[str, Any] = {"api_key": settings.openai_api_key or "missing-key"}
    if settings.openai_base_url:
        kwargs["base_url"] = settings.openai_base_url
    return OpenAI(**kwargs)


class OfflineClient:
    """Imite client.chat.completions.create pour une démo sans réseau."""

    def __init__(self) -> None:
        self.chat = SimpleNamespace(completions=OfflineCompletions())


class OfflineCompletions:
    def create(self, **kwargs: Any) -> Any:
        messages: list[dict[str, Any]] = kwargs.get("messages") or []
        tools = kwargs.get("tools")
        if not tools:
            text = _plain_reply(messages)
            return _completion(content=text, tool_calls=None)

        plan = _plan(messages)
        if plan["type"] == "tools":
            return _completion(content="", tool_calls=plan["calls"])
        return _completion(content=plan["text"], tool_calls=None)


def _plain_reply(messages: list[dict[str, Any]]) -> str:
    user = _last_user(messages)
    return (
        "Je n'ai pas d'outil branché dans cette étape, donc je ne peux pas vérifier les offres. "
        f"Voici une réponse non sourcée à : « {user[:180]} ». "
        "Exemple typique d'hallucination : « 3 postes Senior Full Stack chez Google Cotonou, "
        "2 500 000 FCFA, candidature avant vendredi. »"
    )


def _plan(messages: list[dict[str, Any]]) -> dict[str, Any]:
    user = _last_user(messages).lower()
    done = _tool_names_since_user(messages)
    results = _tool_results_since_user(messages)

    is_recall = any(phrase in user for phrase in ("rappelle", "déjà dans ma short", "deja dans ma short", "ma short-list ?"))
    wants_offers = not is_recall and any(
        word in user for word in ("offre", "emploi", "full stack", "freelance", "stage")
    )
    wants_weather = "météo" in user or "meteo" in user or "temps" in user
    wants_email = "email" in user or "mail" in user or "récap" in user or "recap" in user
    wants_cal = "calendar" in user or "agenda" in user or "créneau" in user or "creneau" in user or "programme" in user
    wants_save = not is_recall and ("enregistr" in user or "short-list" in user or "short list" in user or wants_offers)

    if is_recall and not (wants_offers or wants_weather or wants_email or wants_cal):
        saved = _saved_offers_from_history(messages)
        if saved:
            lines = ["Voici les offres déjà enregistrées dans votre short-list :"]
            for offer in saved:
                lines.append(f"- {offer.get('title')} ({offer.get('source')}) — {offer.get('url')}")
            return {"type": "text", "text": "\n".join(lines)}
        return {"type": "text", "text": "Votre short-list est vide pour le moment."}

    if wants_offers and "search_offers" not in done:
        return {
            "type": "tools",
            "calls": [
                _call(
                    "call_search",
                    "search_offers",
                    {
                        "query": "développeur Full Stack IA",
                        "location": "Afrique de l'Ouest",
                        "remote_only": True,
                    },
                )
            ],
        }

    if wants_save and "search_offers" in done and "save_offer" not in done:
        offers = _offers_from(results.get("search_offers") or {})
        calls = []
        for index, offer in enumerate(offers[:3]):
            calls.append(
                _call(
                    f"call_save_{index}",
                    "save_offer",
                    {
                        "title": offer.get("title") or f"Offre {index + 1}",
                        "source": offer.get("source") or "web",
                        "url": offer.get("url") or "https://example.org",
                        "notes": "Retenue pour la short-list de démo.",
                    },
                )
            )
        if calls:
            return {"type": "tools", "calls": calls}

    if wants_weather and "get_weather" not in done:
        city = _guess_city(user)
        return {"type": "tools", "calls": [_call("call_weather", "get_weather", {"city": city})]}

    hitl_calls = []
    if wants_email and "send_email" not in done:
        hitl_calls.append(
            _call(
                "call_email",
                "send_email",
                {
                    "to": "candidat.demo@example.com",
                    "subject": "Récapitulatif short-list Full Stack / IA",
                    "body": _email_body(results),
                },
            )
        )
    if wants_cal and "create_calendar_event" not in done:
        hitl_calls.append(
            _call(
                "call_cal",
                "create_calendar_event",
                {
                    "title": "Candidatures Full Stack / IA",
                    "start_iso": _tomorrow_nine(),
                    "duration_minutes": 45,
                    "description": "Créneau pour postuler aux offres de la short-list.",
                },
            )
        )
    if hitl_calls:
        return {"type": "tools", "calls": hitl_calls}

    if not done and not wants_offers and not wants_weather:
        return {
            "type": "tools",
            "calls": [_call("call_web", "web_search", {"query": _last_user(messages)[:200]})],
        }

    return {"type": "text", "text": _final_text(results, wants_email, wants_cal)}


def _final_text(results: dict[str, Any], wants_email: bool, wants_cal: bool) -> str:
    lines = ["Voici le point de situation."]
    offers = _offers_from(results.get("search_offers") or {})
    if offers:
        lines.append("Offres retenues :")
        for offer in offers[:3]:
            lines.append(f"- {offer.get('title')} ({offer.get('source')})")
    weather = results.get("get_weather") or {}
    if weather.get("ok"):
        forecast = weather.get("forecast") or []
        tomorrow = forecast[1] if len(forecast) > 1 else (forecast[0] if forecast else {})
        lines.append(
            f"Météo {weather.get('city')}: {weather.get('current', {}).get('temp_c')}°C, "
            f"{weather.get('current', {}).get('condition')}. "
            f"Demain : {tomorrow.get('condition', 'n/a')} "
            f"({tomorrow.get('min_c')}–{tomorrow.get('max_c')}°C)."
        )
    if wants_email:
        lines.append("L'email récapitulatif est prêt : validez la carte à droite pour l'envoyer.")
    if wants_cal:
        lines.append("Le créneau agenda est prêt : validez la carte pour le créer dans Google Calendar.")
    return "\n".join(lines)


def _email_body(results: dict[str, Any]) -> str:
    offers = _offers_from(results.get("search_offers") or {})
    weather = results.get("get_weather") or {}
    lines = ["Bonjour,", "", "Voici le récapitulatif de la session :", ""]
    for offer in offers[:3]:
        lines.append(f"- {offer.get('title')} — {offer.get('url')}")
    if weather.get("ok"):
        lines.append("")
        lines.append(
            f"Météo {weather.get('city')}: {weather.get('current', {}).get('condition')} "
            f"{weather.get('current', {}).get('temp_c')}°C."
        )
    lines.extend(["", "Créneau proposé : demain 9h, 45 minutes, pour postuler.", "", "Copilote Opportunités & Agenda"])
    return "\n".join(lines)


def _saved_offers_from_history(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[str] = set()
    saved: list[dict[str, Any]] = []
    for message in messages:
        if message.get("role") != "tool":
            continue
        try:
            payload = json.loads(message.get("content") or "{}")
        except json.JSONDecodeError:
            continue
        offer = payload.get("saved")
        if isinstance(offer, dict) and offer.get("url") and offer["url"] not in seen:
            seen.add(offer["url"])
            saved.append(offer)
    return saved


def _offers_from(payload: dict[str, Any]) -> list[dict[str, Any]]:
    if payload.get("offers"):
        return list(payload["offers"])
    return list(payload.get("results") or [])


def _tool_names_since_user(messages: list[dict[str, Any]]) -> set[str]:
    names: set[str] = set()
    for message in _since_last_user(messages):
        if message.get("role") == "assistant":
            for call in message.get("tool_calls") or []:
                names.add(call.get("function", {}).get("name") or "")
    return names


def _tool_results_since_user(messages: list[dict[str, Any]]) -> dict[str, Any]:
    by_id: dict[str, str] = {}
    for message in _since_last_user(messages):
        if message.get("role") == "assistant":
            for call in message.get("tool_calls") or []:
                by_id[call.get("id")] = call.get("function", {}).get("name") or ""
    results: dict[str, Any] = {}
    for message in _since_last_user(messages):
        if message.get("role") != "tool":
            continue
        name = by_id.get(message.get("tool_call_id") or "")
        if not name:
            continue
        try:
            results[name] = json.loads(message.get("content") or "{}")
        except json.JSONDecodeError:
            results[name] = {"ok": False}
    return results


def _since_last_user(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    index = 0
    for i, message in enumerate(messages):
        if message.get("role") == "user":
            index = i
    return messages[index:]


def _last_user(messages: list[dict[str, Any]]) -> str:
    for message in reversed(messages):
        if message.get("role") == "user":
            return str(message.get("content") or "")
    return ""


def _guess_city(user: str) -> str:
    if "cotonou" in user:
        return "Cotonou"
    match = re.search(
        r"m[ée]t[ée]o\s+(?:à|a|pour)\s+([a-zàâéèêëïîôùûüç\- ]+?)(?:\s+(?:pour|demain|aujourd|ce|cette|et|,)|[.,?!]|$)",
        user,
    )
    if match:
        return match.group(1).strip().title()
    return "Cotonou"


def _tomorrow_nine() -> str:
    now = datetime.now(_tz())
    start = (now + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
    return start.isoformat()


def _call(call_id: str, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": call_id,
        "type": "function",
        "function": {"name": name, "arguments": json.dumps(arguments, ensure_ascii=False)},
    }


def _completion(content: str, tool_calls: list[dict[str, Any]] | None) -> Any:
    parsed_calls = None
    if tool_calls:
        parsed_calls = [
            SimpleNamespace(
                id=item["id"],
                function=SimpleNamespace(
                    name=item["function"]["name"],
                    arguments=item["function"]["arguments"],
                ),
            )
            for item in tool_calls
        ]
    message = SimpleNamespace(content=content, tool_calls=parsed_calls)
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])
