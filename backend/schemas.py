"""Modèles Pydantic : API HTTP et arguments d'outils."""

from typing import Any, Literal

from pydantic import BaseModel, Field, HttpUrl, field_validator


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


class SessionState(BaseModel):
    session_id: str
    saved_offers: list[SavedOffer] = Field(default_factory=list)
    pending_approvals: list[PendingApproval] = Field(default_factory=list)


class ApprovalResult(BaseModel):
    token: str
    status: Literal["confirmed", "rejected"]
    action: str
    detail: dict[str, Any] = Field(default_factory=dict)
    saved_offers: list[SavedOffer] = Field(default_factory=list)
    pending_approvals: list[PendingApproval] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: str
    mode: Literal["live", "offline"]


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


class SendEmailArgs(BaseModel):
    to: str = Field(min_length=3, max_length=200)
    subject: str = Field(min_length=1, max_length=240)
    body: str = Field(min_length=1, max_length=8000)

    @field_validator("to")
    @classmethod
    def must_look_like_email(cls, value: str) -> str:
        if "@" not in value or "." not in value.split("@")[-1]:
            raise ValueError("adresse email invalide")
        return value.strip()


class CalendarEventArgs(BaseModel):
    title: str = Field(min_length=1, max_length=240)
    start_iso: str = Field(min_length=10, max_length=40)
    duration_minutes: int = Field(ge=5, le=480)
    description: str = Field(default="", max_length=4000)


# Conservé pour d'éventuels validateurs d'URL stricts côté tests.
_HttpUrl = HttpUrl
