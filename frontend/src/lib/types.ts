export type Mode = "live" | "offline";

export type TraceStatus = "ok" | "error" | "pending";

export interface TraceItem {
  name: string;
  arguments: Record<string, unknown>;
  duration_ms: number;
  status: TraceStatus;
  result?: Record<string, unknown> | null;
}

export interface SavedOffer {
  id: number;
  title: string;
  source: string;
  url: string;
  notes: string;
}

export interface PendingApproval {
  token: string;
  action: "send_email" | "create_calendar_event";
  status: "pending" | "confirmed" | "rejected";
  preview: Record<string, unknown>;
}

export interface ChatResponse {
  reply: string;
  trace: TraceItem[];
  saved_offers: SavedOffer[];
  pending_approvals: PendingApproval[];
}

export interface SessionState {
  session_id: string;
  saved_offers: SavedOffer[];
  pending_approvals: PendingApproval[];
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}
