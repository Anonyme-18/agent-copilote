from fastapi.testclient import TestClient

from main import app
from memory import get_approval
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

    reject_cal = client.post(f"/api/approvals/{tokens['create_calendar_event']}/reject")
    assert reject_cal.status_code == 200
    assert reject_cal.json()["status"] == "rejected"

    leftover = client.get(f"/api/sessions/{session_id}").json()
    assert leftover["pending_approvals"] == []

    record = get_approval(tokens["send_email"])
    assert record is not None
    assert record["status"] == "confirmed"


def test_unknown_token_is_404(db_path):
    client = TestClient(app)
    response = client.post("/api/approvals/jeton-inconnu/confirm")
    assert response.status_code == 404
