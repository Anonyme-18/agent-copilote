from agent import run_agent
from memory import load_history


def test_tool_loop_records_trace_and_history(db_path):
    session_id = "sess-loop"
    response = run_agent(
        session_id,
        "Trouve-moi 3 offres développeur Full Stack ou IA en remote, donne-moi la météo à Cotonou.",
    )

    names = [item.name for item in response.trace]
    assert "search_offers" in names
    assert "get_weather" in names
    assert all(item.duration_ms >= 0 for item in response.trace)
    assert all(item.status in {"ok", "error", "pending"} for item in response.trace)
    assert response.reply

    history = load_history(session_id)
    roles = [message["role"] for message in history]
    assert "user" in roles
    assert "assistant" in roles
    assert "tool" in roles
    tool_messages = [message for message in history if message["role"] == "tool"]
    assert tool_messages
    assert all("tool_call_id" in message and message.get("content") for message in tool_messages)


def test_invalid_tool_arguments_do_not_break_loop(db_path):
    from tools.registry import execute_tool

    result = execute_tool("sess-bad", "get_weather", "{not-json")
    assert result["ok"] is False
    result = execute_tool("sess-bad", "get_weather", '{"city": ""}')
    assert result["ok"] is False
    result = execute_tool("sess-bad", "inconnu", "{}")
    assert result["ok"] is False
