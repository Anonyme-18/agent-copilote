"""Modèles Pydantic : API HTTP et arguments d'outils."""

from datetime import datetime
from typing import Any, Literal
from urllib.parse import urlparse

from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=80)
    message: str = Field(min_length=1, max_length=8000)

    @field_validator("session_id")
    @classmethod
    def valid_session_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned or "/" in cleaned or "\\" in cleaned or ".." in cleaned:
            raise ValueError("session_id invalide")
        return cleaned

    @field_validator("message")
    @classmethod
    def non_blank_message(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("message vide")
        return cleaned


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

    @field_validator("url")
    @classmethod
    def must_be_http_url(cls, value: str) -> str:
        cleaned = value.strip()
        parsed = urlparse(cleaned)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("URL invalide (http:// ou https:// attendu)")
        return cleaned


class SendEmailArgs(BaseModel):
    to: str = Field(min_length=3, max_length=200)
    subject: str = Field(min_length=1, max_length=240)
    body: str = Field(min_length=1, max_length=8000)

    @field_validator("to")
    @classmethod
    def must_look_like_email(cls, value: str) -> str:
        cleaned = value.strip()
        if any(ch in cleaned for ch in ("\r", "\n", " ", "\t")):
            raise ValueError("adresse email invalide")
        if cleaned.count("@") != 1:
            raise ValueError("adresse email invalide")
        local, domain = cleaned.split("@", 1)
        if not local or not domain or "." not in domain or domain.startswith(".") or domain.endswith("."):
            raise ValueError("adresse email invalide")
        return cleaned

    @field_validator("subject")
    @classmethod
    def no_header_injection(cls, value: str) -> str:
        if "\r" in value or "\n" in value:
            raise ValueError("retour à la ligne interdit dans l'objet")
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("objet vide")
        return cleaned


class CalendarEventArgs(BaseModel):
    title: str = Field(min_length=1, max_length=240)
    start_iso: str = Field(min_length=10, max_length=40)
    duration_minutes: int = Field(ge=5, le=480)
    description: str = Field(default="", max_length=4000)

    @field_validator("start_iso")
    @classmethod
    def must_be_iso_datetime(cls, value: str) -> str:
        cleaned = value.strip()
        try:
            datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("start_iso invalide, attendu ISO-8601") from exc
        return cleaned
