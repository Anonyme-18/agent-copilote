"""Étape 0 — un appel LLM, sans outils."""

from __future__ import annotations

from llm import get_client
from schemas import ChatResponse

SYSTEM = "Tu es un assistant. Réponds en français. Tu n'as aucun outil ni source externe."


def run_plain_llm(session_id: str, user_message: str) -> ChatResponse:
    history = _HISTORY.setdefault(session_id, [])
    history.append({"role": "user", "content": user_message})
    completion = get_client().chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "system", "content": SYSTEM}, *history],
    )
    reply = completion.choices[0].message.content or ""
    history.append({"role": "assistant", "content": reply})
    return ChatResponse(reply=reply)


_HISTORY: dict[str, list[dict[str, str]]] = {}
