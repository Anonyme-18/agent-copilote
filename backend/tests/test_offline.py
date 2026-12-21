from fastapi.testclient import TestClient

from config import settings
from main import app
from tools.calendar_tool import execute_calendar_event
from tools.email_tool import execute_send_email
from tools.tavily import search_offers, web_search
from tools.weather import get_weather


def test_offline_tools_return_mocked_payloads(db_path):
    settings.demo_offline = True
    offers = search_offers("Full Stack IA", "Afrique de l'Ouest", True)
    web = web_search("emploi tech Cotonou")
    weather = get_weather("Cotonou")
    mail = execute_send_email("demo@example.com", "Sujet", "Corps")
    event = execute_calendar_event("Point candidatures", "2026-12-22T09:00:00+01:00", 45, "Postuler")

    assert offers["ok"] and offers["mocked"] is True
    assert offers["offers"]
    assert any("Full Stack" in item["title"] or "IA" in item["title"] for item in offers["offers"])
    assert web["ok"] and web["mocked"] is True
    assert weather["ok"] and weather["city"] == "Cotonou"
    assert weather["forecast"]
    assert mail["ok"] and mail["mocked"] is True
    assert event["ok"] and event["mocked"] is True


def test_health_and_chat_offline_demo_prompt(db_path):
    client = TestClient(app)
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["mode"] == "offline"

    prompt = (
        "Trouve-moi 3 offres développeur Full Stack ou IA en remote ou en Afrique de l'Ouest, "
        "enregistre les meilleures dans ma short-list, donne-moi la météo à Cotonou pour demain, "
        "prépare un email récapitulatif à m'envoyer et programme un créneau de 45 minutes demain à 9h "
        "dans mon Google Calendar pour postuler."
    )
    chat = client.post("/api/chat", json={"session_id": "sess-demo", "message": prompt})
    assert chat.status_code == 200
    payload = chat.json()
    names = [item["name"] for item in payload["trace"]]
    assert "search_offers" in names
    assert "save_offer" in names
    assert "get_weather" in names
    assert "send_email" in names
    assert "create_calendar_event" in names
    assert payload["saved_offers"]
    assert len(payload["pending_approvals"]) == 2
