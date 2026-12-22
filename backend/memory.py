"""Mémoire de session SQLite — étape 2 : historique et short-list."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

from config import settings
from schemas import SavedOffer

_SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (
    session_id TEXT NOT NULL,
    position INTEGER NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (session_id, position)
);
CREATE TABLE IF NOT EXISTS offers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    title TEXT NOT NULL,
    source TEXT NOT NULL,
    url TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT ''
);
"""


def _connect() -> sqlite3.Connection:
    path = Path(settings.sqlite_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(_SCHEMA)
    return conn


def reset_db() -> None:
    """Utilisé pour repartir d'une base vide."""
    path = Path(settings.sqlite_path)
    if path.exists():
        path.unlink()
    with closing(_connect()):
        pass


def load_history(session_id: str) -> list[dict[str, Any]]:
    with closing(_connect()) as conn:
        rows = conn.execute(
            "SELECT payload FROM messages WHERE session_id = ? ORDER BY position",
            (session_id,),
        ).fetchall()
    return [json.loads(row["payload"]) for row in rows]


def save_history(session_id: str, messages: list[dict[str, Any]]) -> None:
    with closing(_connect()) as conn:
        with conn:
            conn.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
            conn.executemany(
                "INSERT INTO messages (session_id, position, payload) VALUES (?, ?, ?)",
                [
                    (session_id, index, json.dumps(message, ensure_ascii=False))
                    for index, message in enumerate(messages)
                ],
            )


def save_offer(session_id: str, title: str, source: str, url: str, notes: str = "") -> SavedOffer:
    with closing(_connect()) as conn:
        with conn:
            existing = conn.execute(
                "SELECT id, title, source, url, notes FROM offers WHERE session_id = ? AND url = ? ORDER BY id LIMIT 1",
                (session_id, url),
            ).fetchone()
            if existing is not None:
                return SavedOffer(**dict(existing))
            cursor = conn.execute(
                "INSERT INTO offers (session_id, title, source, url, notes) VALUES (?, ?, ?, ?, ?)",
                (session_id, title, source, url, notes),
            )
            offer_id = int(cursor.lastrowid)
    return SavedOffer(id=offer_id, title=title, source=source, url=url, notes=notes)


def list_offers(session_id: str) -> list[SavedOffer]:
    with closing(_connect()) as conn:
        rows = conn.execute(
            "SELECT id, title, source, url, notes FROM offers WHERE session_id = ? ORDER BY id",
            (session_id,),
        ).fetchall()
    return [SavedOffer(**dict(row)) for row in rows]
