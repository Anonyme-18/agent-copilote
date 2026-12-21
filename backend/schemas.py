"""Modèles Pydantic de l'API chat."""

from typing import Any, Literal

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=80)
    message: str = Field(min_length=1, max_length=8000)


class TraceItem(BaseModel):
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    duration_ms: int = 0
    status: Literal["ok", "error", "pending"] = "ok"
    result: dict[str, Any] | None = None


class SavedOffer(BaseModel):
    id: int
    title: str
    source: str
    url: str
    notes: str = ""


class PendingApproval(BaseModel):
    token: str
    action: Literal["send_email", "create_calendar_event"]
    status: Literal["pending", "confirmed", "rejected"] = "pending"
    preview: dict[str, Any]


class ChatResponse(BaseModel):
    reply: str
    trace: list[TraceItem] = Field(default_factory=list)
    saved_offers: list[SavedOffer] = Field(default_factory=list)
    pending_approvals: list[PendingApproval] = Field(default_factory=list)


class SearchOffersArgs(BaseModel):
    query: str = Field(min_length=1, max_length=400)
    location: str = Field(default="", max_length=120)
    remote_only: bool = False


class WebSearchArgs(BaseModel):
    query: str = Field(min_length=1, max_length=400)


class WeatherArgs(BaseModel):
    city: str = Field(min_length=1, max_length=120)


class SaveOfferArgs(BaseModel):
    title: str = Field(min_length=1, max_length=240)
    source: str = Field(min_length=1, max_length=160)
    url: str = Field(min_length=1, max_length=800)
    notes: str = Field(default="", max_length=1000)


class SessionState(BaseModel):
    session_id: str
    saved_offers: list[SavedOffer] = Field(default_factory=list)
    pending_approvals: list[PendingApproval] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: str
    mode: Literal["live", "offline"]
