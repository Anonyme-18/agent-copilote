import type { ChatResponse, Mode, SessionState } from "./types";

const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/+$/, "");

async function parse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Erreur HTTP ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export async function fetchHealth(): Promise<{ status: string; mode: Mode }> {
  const response = await fetch(`${API_URL}/api/health`, { cache: "no-store" });
  return parse(response);
}

export async function sendChat(sessionId: string, message: string): Promise<ChatResponse> {
  const response = await fetch(`${API_URL}/api/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId, message }),
  });
  return parse(response);
}

export async function fetchSession(sessionId: string): Promise<SessionState> {
  const response = await fetch(`${API_URL}/api/sessions/${encodeURIComponent(sessionId)}`, {
    cache: "no-store",
  });
  return parse(response);
}

export async function confirmApproval(token: string) {
  const response = await fetch(`${API_URL}/api/approvals/${encodeURIComponent(token)}/confirm`, {
    method: "POST",
  });
  return parse<{
    token: string;
    status: string;
    action: string;
    saved_offers: SessionState["saved_offers"];
    pending_approvals: SessionState["pending_approvals"];
  }>(response);
}

export async function rejectApproval(token: string) {
  const response = await fetch(`${API_URL}/api/approvals/${encodeURIComponent(token)}/reject`, {
    method: "POST",
  });
  return parse<{
    token: string;
    status: string;
    action: string;
    saved_offers: SessionState["saved_offers"];
    pending_approvals: SessionState["pending_approvals"];
  }>(response);
}
