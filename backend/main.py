"""API FastAPI — étape 0 : chat LLM sans outils."""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from agent import run_plain_llm
from config import settings
from schemas import ChatRequest, ChatResponse, HealthResponse

app = FastAPI(title="Copilote Opportunités & Agenda", version="0.1.0")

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


@app.post("/api/chat", response_model=ChatResponse)
def chat(payload: ChatRequest) -> ChatResponse:
    try:
        return run_plain_llm(payload.session_id, payload.message)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"échec agent: {exc}") from exc
