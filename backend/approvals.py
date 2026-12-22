"""Validation humaine : jeton unique, usage unique, exécution après confirmation."""

from __future__ import annotations

import secrets
from typing import Any

from memory import (
    claim_approval,
    insert_approval,
    list_offers,
    list_pending,
    reject_approval_atomic,
    set_approval_status,
)
from schemas import ApprovalResult


def create_pending(session_id: str, action: str, payload: dict[str, Any]) -> dict[str, Any]:
    token = secrets.token_urlsafe(24)
    insert_approval(token, session_id, action, payload)
    # Le jeton reste côté serveur / UI (pending_approvals) et n'est jamais exposé au LLM.
    return {
        "ok": True,
        "status": "pending_approval",
        "action": action,
        "preview": payload,
        "message": "Action sensible en attente de validation humaine. Rien n'a été exécuté.",
    }


def confirm(token: str) -> ApprovalResult:
    record = claim_approval(token)
    try:
        detail = _execute(record["action"], record["payload"])
    except Exception as exc:
        set_approval_status(token, "pending")
        raise RuntimeError(f"échec de l'exécution: {exc}") from exc
    if not detail.get("ok"):
        set_approval_status(token, "pending")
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
    detail = {"ok": True, "cancelled": True}
    record = reject_approval_atomic(token, detail)
    return ApprovalResult(
        token=token,
        status="rejected",
        action=record["action"],
        detail=detail,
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
