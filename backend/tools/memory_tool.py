"""Sauvegarde d'une offre dans la short-list de session."""

from __future__ import annotations

from typing import Any

from memory import save_offer as persist_offer


def save_offer(session_id: str, title: str, source: str, url: str, notes: str = "") -> dict[str, Any]:
    offer = persist_offer(session_id, title, source, url, notes)
    return {"ok": True, "saved": offer.model_dump()}
