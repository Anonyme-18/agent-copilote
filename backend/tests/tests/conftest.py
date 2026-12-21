import os
from pathlib import Path

import pytest

# Les tests tournent toujours hors-ligne, sans clés externes.
os.environ["DEMO_OFFLINE"] = "1"
os.environ["OPENAI_API_KEY"] = ""
os.environ["AGENT_MAX_STEPS"] = "6"


@pytest.fixture()
def db_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "test.db"
    monkeypatch.setenv("SQLITE_PATH", str(path))
    from config import settings

    settings.sqlite_path = str(path)
    settings.demo_offline = True
    settings.openai_api_key = ""
    from memory import reset_db

    reset_db()
    return path
