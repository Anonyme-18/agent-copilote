"""Mémoire de session SQLite : historique, short-list, approbations."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

from config import settings
from schemas import PendingApproval, SavedOffer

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
CREATE TABLE IF NOT EXISTS approvals (
    token TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    action TEXT NOT NULL,
    payload TEXT NOT NULL,
    status TEXT NOT NULL,
    result TEXT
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
    """Utilisé par les tests pour repartir d'une base vide."""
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


def insert_approval(token: str, session_id: str, action: str, payload: dict[str, Any]) -> None:
    with closing(_connect()) as conn:
        with conn:
            conn.execute(
                "INSERT INTO approvals (token, session_id, action, payload, status) VALUES (?, ?, ?, ?, ?)",
                (token, session_id, action, json.dumps(payload, ensure_ascii=False), "pending"),
            )


def get_approval(token: str) -> dict[str, Any] | None:
    with closing(_connect()) as conn:
        row = conn.execute("SELECT * FROM approvals WHERE token = ?", (token,)).fetchone()
    if row is None:
        return None
    data = dict(row)
    data["payload"] = json.loads(data["payload"])
    data["result"] = json.loads(data["result"]) if data["result"] else None
    return data


def claim_approval(token: str) -> dict[str, Any]:
    """Réserve atomiquement un jeton en attente pour éviter toute double exécution."""
    with closing(_connect()) as conn:
        with conn:
            cursor = conn.execute(
                "UPDATE approvals SET status = 'executing' WHERE token = ? AND status = 'pending'",
                (token,),
            )
            if cursor.rowcount == 0:
                row = conn.execute("SELECT status FROM approvals WHERE token = ?", (token,)).fetchone()
                if row is None:
                    raise KeyError("jeton inconnu")
                raise PermissionError("jeton déjà utilisé")
            row = conn.execute("SELECT * FROM approvals WHERE token = ?", (token,)).fetchone()
    data = dict(row)
    data["payload"] = json.loads(data["payload"])
    data["result"] = json.loads(data["result"]) if data["result"] else None
    return data


def reject_approval_atomic(token: str, result: dict[str, Any]) -> dict[str, Any]:
    """Annule définitivement un jeton en attente de manière atomique."""
    with closing(_connect()) as conn:
        with conn:
            cursor = conn.execute(
                "UPDATE approvals SET status = 'rejected', result = ? WHERE token = ? AND status = 'pending'",
                (json.dumps(result, ensure_ascii=False), token),
            )
            if cursor.rowcount == 0:
                row = conn.execute("SELECT status FROM approvals WHERE token = ?", (token,)).fetchone()
                if row is None:
                    raise KeyError("jeton inconnu")
                raise PermissionError("jeton déjà utilisé")
            row = conn.execute("SELECT * FROM approvals WHERE token = ?", (token,)).fetchone()
    data = dict(row)
    data["payload"] = json.loads(data["payload"])
    data["result"] = json.loads(data["result"]) if data["result"] else None
    return data


def set_approval_status(token: str, status: str, result: dict[str, Any] | None = None) -> None:
    with closing(_connect()) as conn:
        with conn:
            conn.execute(
                "UPDATE approvals SET status = ?, result = ? WHERE token = ?",
                (status, json.dumps(result, ensure_ascii=False) if result else None, token),
            )


def list_pending(session_id: str) -> list[PendingApproval]:
    with closing(_connect()) as conn:
        rows = conn.execute(
            "SELECT token, action, status, payload FROM approvals "
            "WHERE session_id = ? AND status = 'pending' ORDER BY rowid",
            (session_id,),
        ).fetchall()
    pending: list[PendingApproval] = []
    for row in rows:
        pending.append(
            PendingApproval(
                token=row["token"],
                action=row["action"],
                status=row["status"],
                preview=json.loads(row["payload"]),
            )
        )
    return pending
