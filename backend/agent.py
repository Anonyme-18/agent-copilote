"""Boucle principale de l'agent — à lire et coder en direct."""

from __future__ import annotations

import json
import time
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from config import settings
from llm import get_client
from memory import list_offers, list_pending, load_history, save_history
from schemas import ChatResponse, TraceItem
from tools.registry import TOOL_SCHEMAS, execute_tool

SYSTEM_PROMPT = """Tu es le Copilote Opportunités & Agenda.
Tu aides à trouver des offres (emploi, freelance, stage), à les enregistrer
dans une short-list, à consulter la météo, puis à préparer un email ou un
événement d'agenda. search_offers, web_search, get_weather et save_offer
s'exécutent tout de suite. send_email et create_calendar_event ne font que
préparer une action : n'affirme jamais qu'elles sont déjà envoyées ou créées.
Réponds en français, de façon concise et factuelle, en citant tes sources.
Date et heure actuelles : {now} (fuseau Africa/Porto-Novo).
"""


def run_agent(session_id: str, user_message: str) -> ChatResponse:
    history = load_history(session_id)
    history.append({"role": "user", "content": user_message})
    trace: list[TraceItem] = []
    client = get_client()
    now = datetime.now(ZoneInfo("Africa/Porto-Novo")).strftime("%Y-%m-%d %H:%M")

    for _ in range(settings.agent_max_steps):
        completion = client.chat.completions.create(
            model=settings.openai_model,
            messages=[{"role": "system", "content": SYSTEM_PROMPT.format(now=now)}, *history],
            tools=TOOL_SCHEMAS,
            tool_choice="auto",
            timeout=settings.http_timeout_seconds,
        )
        message = completion.choices[0].message
        tool_calls = message.tool_calls or []

        if not tool_calls:
            reply = message.content or ""
            history.append({"role": "assistant", "content": reply})
            save_history(session_id, history)
            return _pack(session_id, reply, trace)

        history.append(_assistant_payload(message))
        for call in tool_calls:
            started = time.perf_counter()
            result = execute_tool(session_id, call.function.name, call.function.arguments or "{}")
            duration_ms = int((time.perf_counter() - started) * 1000)
            status = "pending" if result.get("status") == "pending_approval" else (
                "error" if result.get("ok") is False else "ok"
            )
            trace.append(
                TraceItem(
                    name=call.function.name,
                    arguments=_parse_args(call.function.arguments),
                    duration_ms=duration_ms,
                    status=status,
                    result=result,
                )
            )
            history.append(
                {
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": json.dumps(result, ensure_ascii=False),
                }
            )

    reply = "Plafond d'étapes atteint. Voici ce qui a déjà été fait ; vous pouvez relancer."
    history.append({"role": "assistant", "content": reply})
    save_history(session_id, history)
    return _pack(session_id, reply, trace)


def run_plain_llm(session_id: str, user_message: str) -> ChatResponse:
    """Étape 0 : un appel LLM sans outils, pour montrer les hallucinations."""
    client = get_client()
    history = load_history(session_id)
    history.append({"role": "user", "content": user_message})
    completion = client.chat.completions.create(
        model=settings.openai_model,
        messages=[
            {
                "role": "system",
                "content": "Tu es un assistant. Réponds en français. Tu n'as aucun outil.",
            },
            *history,
        ],
        timeout=settings.http_timeout_seconds,
    )
    reply = completion.choices[0].message.content or ""
    history.append({"role": "assistant", "content": reply})
    save_history(session_id, history)
    return ChatResponse(reply=reply, trace=[], saved_offers=[], pending_approvals=[])


def _pack(session_id: str, reply: str, trace: list[TraceItem]) -> ChatResponse:
    return ChatResponse(
        reply=reply,
        trace=trace,
        saved_offers=list_offers(session_id),
        pending_approvals=list_pending(session_id),
    )


def _assistant_payload(message: Any) -> dict[str, Any]:
    return {
        "role": "assistant",
        "content": message.content or "",
        "tool_calls": [
            {
                "id": call.id,
                "type": "function",
                "function": {"name": call.function.name, "arguments": call.function.arguments},
            }
            for call in message.tool_calls
        ],
    }


def _parse_args(raw: str | None) -> dict[str, Any]:
    try:
        parsed = json.loads(raw or "{}")
        return parsed if isinstance(parsed, dict) else {"value": parsed}
    except json.JSONDecodeError:
        return {"raw": raw}
