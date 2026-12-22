from fastapi.testclient import TestClient

from main import app
from memory import get_approval, load_history
from tools.registry import execute_tool


def test_sensitive_actions_blocked_until_human_confirm(db_path):
    session_id = "sess-hitl"
    email = execute_tool(
        session_id,
        "send_email",
        '{"to":"demo@example.com","subject":"Recap","body":"Voici la short-list."}',
    )
    calendar = execute_tool(
        session_id,
        "create_calendar_event",
        '{"title":"Candidatures","start_iso":"2026-12-22T09:00:00+01:00","duration_minutes":45,"description":"Postuler"}',
    )

    assert email["status"] == "pending_approval"
    assert calendar["status"] == "pending_approval"
    assert "message_id" not in email
    assert "event_id" not in calendar
    assert "token" not in email
    assert "token" not in calendar

    client = TestClient(app)
    state = client.get(f"/api/sessions/{session_id}").json()
    assert len(state["pending_approvals"]) == 2
    tokens = {item["action"]: item["token"] for item in state["pending_approvals"]}

    confirm_mail = client.post(f"/api/approvals/{tokens['send_email']}/confirm")
    assert confirm_mail.status_code == 200
    body = confirm_mail.json()
    assert body["status"] == "confirmed"
    assert body["detail"]["ok"] is True
    assert body["detail"].get("mocked") is True

    reuse = client.post(f"/api/approvals/{tokens['send_email']}/confirm")
    assert reuse.status_code == 409

    reject_after_confirm = client.post(f"/api/approvals/{tokens['send_email']}/reject")
    assert reject_after_confirm.status_code == 409

    reject_cal = client.post(f"/api/approvals/{tokens['create_calendar_event']}/reject")
    assert reject_cal.status_code == 200
    assert reject_cal.json()["status"] == "rejected"

    confirm_after_reject = client.post(f"/api/approvals/{tokens['create_calendar_event']}/confirm")
    assert confirm_after_reject.status_code == 409

    leftover = client.get(f"/api/sessions/{session_id}").json()
    assert leftover["pending_approvals"] == []

    record = get_approval(tokens["send_email"])
    assert record is not None
    assert record["status"] == "confirmed"

    cal_record = get_approval(tokens["create_calendar_event"])
    assert cal_record is not None
    assert cal_record["status"] == "rejected"


def test_unknown_token_is_404(db_path):
    client = TestClient(app)
    assert client.post("/api/approvals/jeton-inconnu/confirm").status_code == 404
    assert client.post("/api/approvals/jeton-inconnu/reject").status_code == 404


def test_tokens_never_leaked_in_tool_history(db_path):
    client = TestClient(app)
    session_id = "sess-no-leak"
    chat = client.post(
        "/api/chat",
        json={
            "session_id": session_id,
            "message": "Prépare un email récapitulatif et un créneau Google Calendar demain à 9h.",
        },
    )
    assert chat.status_code == 200
    pending = chat.json()["pending_approvals"]
    assert len(pending) == 2

    tool_blob = " ".join(
        str(msg.get("content") or "")
        for msg in load_history(session_id)
        if msg.get("role") == "tool"
    )
    for item in pending:
        assert item["token"] not in tool_blob


def test_validation_rejects_unsafe_arguments(db_path):
    bad_url = execute_tool(
        "sess-val",
        "save_offer",
        '{"title":"X","source":"S","url":"javascript:alert(1)"}',
    )
    assert bad_url["ok"] is False

    bad_iso = execute_tool(
        "sess-val",
        "create_calendar_event",
        '{"title":"RDV","start_iso":"demain-matin","duration_minutes":30}',
    )
    assert bad_iso["ok"] is False

    bad_subject = execute_tool(
        "sess-val",
        "send_email",
        '{"to":"demo@example.com","subject":"Recap\r\nBcc: evil@example.com","body":"hi"}',
    )
    assert bad_subject["ok"] is False

    bad_email = execute_tool(
        "sess-val",
        "send_email",
        '{"to":"not an email@example.com","subject":"Hi","body":"hi"}',
    )
    assert bad_email["ok"] is False

    client = TestClient(app)
    bad_session = client.post("/api/chat", json={"session_id": "../evil", "message": "salut"})
    assert bad_session.status_code == 422
