"""Validation humaine : jeton unique, usage unique, exécution après confirmation."""

from __future__ import annotations

import secrets
from typing import Any

from memory import get_approval, insert_approval, list_offers, list_pending, set_approval_status
from schemas import ApprovalResult


def create_pending(session_id: str, action: str, payload: dict[str, Any]) -> dict[str, Any]:
    token = secrets.token_urlsafe(24)
    insert_approval(token, session_id, action, payload)
    return {
        "ok": True,
        "status": "pending_approval",
        "action": action,
        "preview": payload,
        "message": "Action sensible en attente de validation humaine. Rien n'a été exécuté.",
    }


def confirm(token: str) -> ApprovalResult:
    record = _require_pending(token)
    detail = _execute(record["action"], record["payload"])
    if not detail.get("ok"):
        raise RuntimeError(detail.get("error") or "échec de l'exécution")
    set_approval_status(token, "confirmed", detail)
    return ApprovalResult(
        token=token,
        status="confirmed",
        action=record["action"],
        detail=detail,
        saved_offers=list_offers(record["session_id"]),
        pending_approvals=list_pending(record["session_id"]),
    )


def reject(token: str) -> ApprovalResult:
    record = _require_pending(token)
    set_approval_status(token, "rejected", {"ok": True, "cancelled": True})
    return ApprovalResult(
        token=token,
        status="rejected",
        action=record["action"],
        detail={"ok": True, "cancelled": True},
        saved_offers=list_offers(record["session_id"]),
        pending_approvals=list_pending(record["session_id"]),
    )


def _execute(action: str, payload: dict[str, Any]) -> dict[str, Any]:
    if action == "send_email":
        from tools.email_tool import execute_send_email

        return execute_send_email(**payload)
    if action == "create_calendar_event":
        from tools.calendar_tool import execute_calendar_event

        return execute_calendar_event(**payload)
    return {"ok": False, "error": "action inconnue"}


def _require_pending(token: str) -> dict[str, Any]:
    record = get_approval(token)
    if record is None:
        raise KeyError("jeton inconnu")
    if record["status"] != "pending":
        raise PermissionError("jeton déjà utilisé")
    return record
