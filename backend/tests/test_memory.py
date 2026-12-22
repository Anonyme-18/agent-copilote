from agent import run_agent
from memory import list_offers, load_history, save_offer


def test_save_offer_persists_per_session(db_path):
    save_offer("sess-a", "Full Stack", "Talent2Africa", "https://example.org/a", "note A")
    save_offer("sess-a", "Full Stack (dup)", "Talent2Africa", "https://example.org/a", "dup")
    save_offer("sess-b", "AI Engineer", "Andela", "https://example.org/b", "note B")

    offers_a = list_offers("sess-a")
    offers_b = list_offers("sess-b")
    assert len(offers_a) == 1
    assert offers_a[0].title == "Full Stack"
    assert len(offers_b) == 1
    assert offers_b[0].source == "Andela"


def test_shortlist_filled_by_agent_and_tool_results_kept(db_path):
    session_id = "sess-memory"
    response = run_agent(
        session_id,
        "Trouve-moi 3 offres Full Stack remote et enregistre les meilleures dans ma short-list.",
    )
    assert response.saved_offers
    assert len(response.saved_offers) >= 1
    initial_count = len(response.saved_offers)
    stored = list_offers(session_id)
    assert stored[0].url.startswith("http")

    history = load_history(session_id)
    assert any(message["role"] == "tool" for message in history)

    follow = run_agent(session_id, "Rappelle-moi ce qui est déjà dans ma short-list.")
    history_after = load_history(session_id)
    assert len(history_after) > len(history)
    assert len(follow.saved_offers) == initial_count
    assert stored[0].title in follow.reply
