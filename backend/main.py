"""API FastAPI — étape 1 : boucle d'outils et trace."""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from agent import run_agent
from config import settings
from memory import list_offers
from schemas import ChatRequest, ChatResponse, HealthResponse, SessionState

app = FastAPI(title="Copilote Opportunités & Agenda", version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", mode=settings.mode)  # type: ignore[arg-type]


@app.get("/api/sessions/{session_id}", response_model=SessionState)
def session_state(session_id: str) -> SessionState:
    return SessionState(session_id=session_id, saved_offers=list_offers(session_id))


@app.post("/api/chat", response_model=ChatResponse)
def chat(payload: ChatRequest) -> ChatResponse:
    try:
        return run_agent(payload.session_id, payload.message)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"échec agent: {exc}") from exc
