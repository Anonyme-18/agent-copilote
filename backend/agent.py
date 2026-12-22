"""Boucle tool-calling avec mémoire SQLite — étape 2."""

from __future__ import annotations

import json
import time
from typing import Any

from config import settings
from llm import get_client
from memory import list_offers, load_history, save_history
from schemas import ChatResponse, TraceItem
from tools.registry import TOOL_SCHEMAS, execute_tool

SYSTEM_PROMPT = (
    "Tu es le Copilote Opportunités & Agenda. "
    "Utilise search_offers, web_search, get_weather et save_offer. "
    "Réponds en français, en citant tes sources."
)


def run_agent(session_id: str, user_message: str) -> ChatResponse:
    history = load_history(session_id)
    history.append({"role": "user", "content": user_message})
    trace: list[TraceItem] = []
    client = get_client()

    for _ in range(settings.agent_max_steps):
        completion = client.chat.completions.create(
            model=settings.openai_model,
            messages=[{"role": "system", "content": SYSTEM_PROMPT}, *history],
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
            return ChatResponse(reply=reply, trace=trace, saved_offers=list_offers(session_id))

        history.append(
            {
                "role": "assistant",
                "content": message.content or "",
                "tool_calls": [
                    {
                        "id": call.id,
                        "type": "function",
                        "function": {"name": call.function.name, "arguments": call.function.arguments},
                    }
                    for call in tool_calls
                ],
            }
        )
        for call in tool_calls:
            started = time.perf_counter()
            result = execute_tool(session_id, call.function.name, call.function.arguments or "{}")
            duration_ms = int((time.perf_counter() - started) * 1000)
            trace.append(
                TraceItem(
                    name=call.function.name,
                    arguments=_parse_args(call.function.arguments),
                    duration_ms=duration_ms,
                    status="error" if result.get("ok") is False else "ok",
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

    reply = "Plafond d'étapes atteint."
    history.append({"role": "assistant", "content": reply})
    save_history(session_id, history)
    return ChatResponse(reply=reply, trace=trace, saved_offers=list_offers(session_id))


def _parse_args(raw: str | None) -> dict[str, Any]:
    try:
        parsed = json.loads(raw or "{}")
        return parsed if isinstance(parsed, dict) else {"value": parsed}
    except json.JSONDecodeError:
        return {"raw": raw}
