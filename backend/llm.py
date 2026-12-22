"""Client LLM : OpenAI réel, ou planificateur local étape 1 (recherche & météo)."""

from __future__ import annotations

import json
import re
from types import SimpleNamespace
from typing import Any

from openai import OpenAI

from config import settings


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
        plan = _plan(messages)
        if plan["type"] == "tools":
            return _completion(content="", tool_calls=plan["calls"])
        return _completion(content=plan["text"], tool_calls=None)


def _plan(messages: list[dict[str, Any]]) -> dict[str, Any]:
    user = _last_user(messages).lower()
    done = _tool_names_since_user(messages)
    results = _tool_results_since_user(messages)

    wants_offers = any(word in user for word in ("offre", "emploi", "full stack", "freelance", "stage"))
    wants_weather = "météo" in user or "meteo" in user or "temps" in user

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

    if wants_weather and "get_weather" not in done:
        return {"type": "tools", "calls": [_call("call_weather", "get_weather", {"city": _guess_city(user)})]}

    if not done:
        return {
            "type": "tools",
            "calls": [_call("call_web", "web_search", {"query": _last_user(messages)[:200]})],
        }

    return {"type": "text", "text": _final_text(results)}


def _final_text(results: dict[str, Any]) -> str:
    lines = ["Voici le point de situation (étape 1 : recherche et météo)."]
    offers = list((results.get("search_offers") or {}).get("offers") or [])
    if offers:
        lines.append("Offres trouvées :")
        for offer in offers[:3]:
            lines.append(f"- {offer.get('title')} ({offer.get('source')}) — {offer.get('url')}")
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
    web = list((results.get("web_search") or {}).get("results") or [])
    if web and not offers:
        lines.append("Résultats web :")
        for item in web[:2]:
            lines.append(f"- {item.get('title')} — {item.get('url')}")
    return "\n".join(lines)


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
