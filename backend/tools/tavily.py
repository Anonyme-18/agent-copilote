"""Recherche Tavily : offres structurées et recherche web générale."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

import httpx

from config import settings
from tools.mocks import mock_search_offers, mock_web_search

TAVILY_URL = "https://api.tavily.com/search"


def search_offers(query: str, location: str = "", remote_only: bool = False) -> dict[str, Any]:
    if settings.demo_offline:
        return mock_search_offers(query, location, remote_only)

    parts = [query, "offre emploi freelance stage"]
    if location:
        parts.append(location)
    if remote_only:
        parts.append("remote télétravail")
    raw = _tavily(" ".join(parts), max_results=6)
    if not raw.get("ok"):
        return raw

    offers = []
    for item in raw.get("results", []):
        offers.append(
            {
                "title": item.get("title") or "Sans titre",
                "source": item.get("source") or "web",
                "url": item.get("url") or "",
                "summary": item.get("summary") or "",
            }
        )
    return {"ok": True, "query": query, "location": location, "remote_only": remote_only, "offers": offers}


def web_search(query: str) -> dict[str, Any]:
    if settings.demo_offline:
        return mock_web_search(query)
    return _tavily(query, max_results=5)


def _tavily(query: str, max_results: int) -> dict[str, Any]:
    if not settings.tavily_api_key:
        return {"ok": False, "error": "TAVILY_API_KEY manquante"}

    try:
        with httpx.Client(timeout=settings.http_timeout_seconds) as client:
            response = client.post(
                TAVILY_URL,
                json={
                    "api_key": settings.tavily_api_key,
                    "query": query,
                    "max_results": max_results,
                    "search_depth": "basic",
                    "include_answer": False,
                },
            )
            response.raise_for_status()
            payload = response.json()
    except httpx.TimeoutException:
        return {"ok": False, "error": f"délai Tavily dépassé ({settings.http_timeout_seconds:g} s)"}
    except (httpx.HTTPError, ValueError) as exc:
        return {"ok": False, "error": f"erreur Tavily: {exc}"}

    results = []
    for item in payload.get("results", [])[:max_results]:
        url = item.get("url") or ""
        host = urlparse(url).netloc.replace("www.", "")
        results.append(
            {
                "title": item.get("title") or "Sans titre",
                "source": host or "web",
                "url": url,
                "summary": (item.get("content") or "")[:420],
            }
        )
    return {"ok": True, "query": query, "results": results}
