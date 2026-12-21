"""Client OpenAI, ou réponse hors-ligne si aucune clé n'est fournie."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from openai import OpenAI

from config import settings


def get_client() -> Any:
    if settings.demo_offline and not settings.openai_api_key:
        return OfflineClient()
    kwargs: dict[str, Any] = {"api_key": settings.openai_api_key or "missing-key"}
    if settings.openai_base_url:
        kwargs["base_url"] = settings.openai_base_url
    return OpenAI(**kwargs)


class OfflineClient:
    def __init__(self) -> None:
        self.chat = SimpleNamespace(completions=self)

    def create(self, **kwargs: Any) -> Any:
        user = ""
        for message in reversed(kwargs.get("messages") or []):
            if message.get("role") == "user":
                user = str(message.get("content") or "")
                break
        text = (
            "Je n'ai pas d'outil branché, donc je ne peux pas vérifier les offres. "
            f"Réponse non sourcée à : « {user[:180]} ». "
            "Exemple d'hallucination : « 3 postes Senior Full Stack chez Google Cotonou, "
            "2 500 000 FCFA, candidature avant vendredi. »"
        )
        message = SimpleNamespace(content=text, tool_calls=None)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])
