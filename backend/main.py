"""API FastAPI du Copilote Opportunités & Agenda."""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from agent import run_agent
from approvals import confirm, reject
from config import settings
from memory import list_offers, list_pending
from schemas import ApprovalResult, ChatRequest, ChatResponse, HealthResponse, SessionState

app = FastAPI(title="Copilote Opportunités & Agenda", version="1.0.0")

origins = settings.cors_origin_list or ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials="*" not in origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", mode=settings.mode)  # type: ignore[arg-type]


@app.post("/api/chat", response_model=ChatResponse)
def chat(payload: ChatRequest) -> ChatResponse:
    try:
        return run_agent(payload.session_id, payload.message)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"échec agent: {exc}") from exc


@app.get("/api/sessions/{session_id}", response_model=SessionState)
def session_state(session_id: str) -> SessionState:
    return SessionState(
        session_id=session_id,
        saved_offers=list_offers(session_id),
        pending_approvals=list_pending(session_id),
    )


@app.post("/api/approvals/{token}/confirm", response_model=ApprovalResult)
def confirm_approval(token: str) -> ApprovalResult:
    try:
        return confirm(token)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc.args[0]) if exc.args else "jeton inconnu") from exc
    except PermissionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/approvals/{token}/reject", response_model=ApprovalResult)
def reject_approval(token: str) -> ApprovalResult:
    try:
        return reject(token)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc.args[0]) if exc.args else "jeton inconnu") from exc
    except PermissionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
