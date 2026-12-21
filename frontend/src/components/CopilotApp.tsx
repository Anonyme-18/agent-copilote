"use client";

import { FormEvent, ReactNode, useEffect, useMemo, useRef, useState } from "react";
import {
  confirmApproval,
  fetchHealth,
  fetchSession,
  rejectApproval,
  sendChat,
} from "@/lib/api";
import type {
  ChatMessage,
  Mode,
  PendingApproval,
  SavedOffer,
  TraceItem,
} from "@/lib/types";

const DEMO_PROMPT =
  "Trouve-moi 3 offres développeur Full Stack ou IA en remote ou en Afrique de l'Ouest, enregistre les meilleures dans ma short-list, donne-moi la météo à Cotonou pour demain, prépare un email récapitulatif à m'envoyer et programme un créneau de 45 minutes demain à 9h dans mon Google Calendar pour postuler.";

const QUICK_PROMPTS = [
  { label: "Prompt démo unifié", text: DEMO_PROMPT },
  {
    label: "Offres Full Stack remote",
    text: "Quelles offres développeur Full Stack en remote ou en Afrique de l'Ouest sont pertinentes cette semaine ?",
  },
  { label: "Météo Cotonou", text: "Donne-moi la météo actuelle et la prévision de demain à Cotonou." },
];

function newSessionId() {
  if (typeof crypto !== "undefined" && crypto.randomUUID) {
    return crypto.randomUUID();
  }
  return `sess-${Date.now()}`;
}

export default function CopilotApp() {
  const [sessionId, setSessionId] = useState("");
  const [mode, setMode] = useState<Mode | "inconnu">("inconnu");
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [trace, setTrace] = useState<TraceItem[]>([]);
  const [offers, setOffers] = useState<SavedOffer[]>([]);
  const [approvals, setApprovals] = useState<PendingApproval[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const stored = window.localStorage.getItem("copilote_session_id");
    const id = stored || newSessionId();
    window.localStorage.setItem("copilote_session_id", id);
    setSessionId(id);
  }, []);

  useEffect(() => {
    fetchHealth()
      .then((health) => setMode(health.mode))
      .catch(() => setMode("inconnu"));
  }, []);

  useEffect(() => {
    if (!sessionId) return;
    fetchSession(sessionId)
      .then((state) => {
        setOffers(state.saved_offers);
        setApprovals(state.pending_approvals);
      })
      .catch(() => undefined);
  }, [sessionId]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, busy]);

  const shortSession = useMemo(() => sessionId.slice(0, 8), [sessionId]);

  async function submit(text: string) {
    const message = text.trim();
    if (!message || !sessionId || busy) return;
    setBusy(true);
    setError(null);
    setMessages((prev) => [...prev, { role: "user", content: message }]);
    setInput("");
    setTrace((prev) => [
      ...prev,
      { name: "agent", arguments: {}, duration_ms: 0, status: "pending" },
    ]);
    try {
      const response = await sendChat(sessionId, message);
      setMessages((prev) => [...prev, { role: "assistant", content: response.reply }]);
      setTrace(response.trace);
      setOffers(response.saved_offers);
      setApprovals(response.pending_approvals);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Échec de l'appel agent");
      setTrace((prev) => prev.filter((item) => item.status !== "pending"));
    } finally {
      setBusy(false);
    }
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    void submit(input);
  }

  function resetSession() {
    const id = newSessionId();
    window.localStorage.setItem("copilote_session_id", id);
    setSessionId(id);
    setMessages([]);
    setTrace([]);
    setOffers([]);
    setApprovals([]);
    setError(null);
  }

  async function onConfirm(token: string) {
    setBusy(true);
    setError(null);
    try {
      const result = await confirmApproval(token);
      setOffers(result.saved_offers);
      setApprovals(result.pending_approvals);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Confirmation impossible");
    } finally {
      setBusy(false);
    }
  }

  async function onReject(token: string) {
    setBusy(true);
    setError(null);
    try {
      const result = await rejectApproval(token);
      setOffers(result.saved_offers);
      setApprovals(result.pending_approvals);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Refus impossible");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#f3efe6] text-[#1f1a17]">
      <header className="border-b border-[#ddd4c6] bg-[#faf7f1]">
        <div className="mx-auto flex max-w-[1440px] items-center justify-between gap-4 px-5 py-3">
          <div>
            <p className="text-[11px] uppercase tracking-[0.16em] text-[#6d645a]">
              Atelier Building AI Agents · Cotonou
            </p>
            <h1 className="text-lg font-semibold tracking-tight">Copilote Opportunités & Agenda</h1>
          </div>
          <div className="flex items-center gap-3 text-sm">
            <span className="rounded border border-[#ddd4c6] bg-white px-2 py-1 font-mono text-xs text-[#5c554c]">
              session {shortSession || "…"}
            </span>
            <span
              className={`rounded px-2 py-1 text-xs font-semibold tracking-wide ${
                mode === "offline"
                  ? "bg-[#efe4c8] text-[#6a4b12]"
                  : mode === "live"
                    ? "bg-[#dce8e4] text-[#1a5c54]"
                    : "bg-[#ece7de] text-[#6d645a]"
              }`}
            >
              {mode === "inconnu" ? "MODE …" : mode.toUpperCase()}
            </span>
            <button
              type="button"
              onClick={resetSession}
              className="rounded border border-[#1f1a17] px-3 py-1.5 text-xs font-medium hover:bg-[#1f1a17] hover:text-[#faf7f1]"
            >
              Nouvelle session
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto grid max-w-[1440px] grid-cols-1 gap-4 px-5 py-4 lg:grid-cols-[minmax(0,1.05fr)_minmax(0,0.95fr)]">
        <section className="flex min-h-[calc(100vh-7.5rem)] flex-col rounded-md border border-[#ddd4c6] bg-[#faf7f1]">
          <div className="border-b border-[#ddd4c6] px-4 py-3">
            <h2 className="text-sm font-semibold">Conversation</h2>
            <p className="text-xs text-[#6d645a]">
              L&apos;agent cherche, mémorise, puis demande une validation avant d&apos;écrire.
            </p>
          </div>

          <div className="flex flex-wrap gap-2 border-b border-[#ddd4c6] px-4 py-3">
            {QUICK_PROMPTS.map((prompt) => (
              <button
                key={prompt.label}
                type="button"
                disabled={busy}
                onClick={() => void submit(prompt.text)}
                className="rounded border border-[#cfc4b4] bg-white px-2.5 py-1 text-left text-xs hover:border-[#1a5c54] disabled:opacity-50"
              >
                {prompt.label}
              </button>
            ))}
          </div>

          <div className="flex-1 space-y-3 overflow-y-auto px-4 py-4">
            {messages.length === 0 && (
              <p className="text-sm text-[#6d645a]">
                Posez une question ou lancez le prompt de démo. Les outils, la short-list et les
                validations apparaissent à droite.
              </p>
            )}
            {messages.map((message, index) => (
              <article
                key={`${message.role}-${index}`}
                className={`max-w-[92%] rounded-md px-3 py-2 text-sm leading-6 ${
                  message.role === "user"
                    ? "ml-auto bg-[#1a5c54] text-[#f4faf8]"
                    : "bg-white text-[#1f1a17] ring-1 ring-[#e6ddd0]"
                }`}
              >
                <p className="whitespace-pre-wrap">{message.content}</p>
              </article>
            ))}
            {busy && <p className="text-xs text-[#6d645a]">L&apos;agent travaille…</p>}
            <div ref={bottomRef} />
          </div>

          {error && (
            <p className="mx-4 mb-2 rounded border border-[#c9b0a6] bg-[#f8ece7] px-3 py-2 text-xs text-[#7a2e1f]">
              {error}
            </p>
          )}

          <form onSubmit={onSubmit} className="border-t border-[#ddd4c6] p-3">
            <div className="flex gap-2">
              <textarea
                value={input}
                onChange={(event) => setInput(event.target.value)}
                rows={3}
                placeholder="Écrire un message…"
                className="flex-1 resize-none rounded border border-[#cfc4b4] bg-white px-3 py-2 text-sm outline-none focus:border-[#1a5c54]"
              />
              <button
                type="submit"
                disabled={busy || !input.trim()}
                className="self-end rounded bg-[#1a5c54] px-4 py-2 text-sm font-medium text-white disabled:opacity-40"
              >
                Envoyer
              </button>
            </div>
          </form>
        </section>

        <aside className="grid gap-4 lg:grid-rows-3">
          <Panel title="Trace des outils" hint="Nom, arguments, durée, statut">
            {trace.length === 0 ? (
              <Empty text="Aucun appel d'outil pour cette session." />
            ) : (
              <ul className="space-y-2">
                {trace.map((item, index) => (
                  <li key={`${item.name}-${index}`} className="rounded border border-[#e6ddd0] bg-white p-2">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-semibold">{item.name}</span>
                      <StatusBadge status={item.status} />
                    </div>
                    <p className="mt-1 font-mono text-[11px] text-[#6d645a]">
                      {item.duration_ms} ms · {JSON.stringify(item.arguments)}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </Panel>

          <Panel title="Short-list sauvegardée" hint="Mémoire de session SQLite">
            {offers.length === 0 ? (
              <Empty text="Aucune offre enregistrée." />
            ) : (
              <ul className="space-y-2">
                {offers.map((offer) => (
                  <li key={offer.id} className="rounded border border-[#e6ddd0] bg-white p-2">
                    <p className="text-sm font-medium">{offer.title}</p>
                    <p className="text-xs text-[#6d645a]">{offer.source}</p>
                    <a
                      href={offer.url}
                      target="_blank"
                      rel="noreferrer"
                      className="break-all text-xs text-[#1a5c54] underline"
                    >
                      {offer.url}
                    </a>
                    {offer.notes && <p className="mt-1 text-xs text-[#5c554c]">{offer.notes}</p>}
                  </li>
                ))}
              </ul>
            )}
          </Panel>

          <Panel title="Validations humaines" hint="Email et agenda : rien ne part sans accord">
            {approvals.length === 0 ? (
              <Empty text="Aucune action en attente." />
            ) : (
              <ul className="space-y-3">
                {approvals.map((item) => (
                  <li key={item.token} className="rounded border border-[#e6ddd0] bg-white p-3">
                    <p className="text-xs font-semibold uppercase tracking-wide text-[#1a5c54]">
                      {item.action === "send_email" ? "Email prêt à partir" : "Événement agenda prêt"}
                    </p>
                    <dl className="mt-2 space-y-1 text-xs">
                      {Object.entries(item.preview).map(([key, value]) => (
                        <div key={key}>
                          <dt className="font-medium text-[#6d645a]">{key}</dt>
                          <dd className="whitespace-pre-wrap text-[#1f1a17]">{String(value)}</dd>
                        </div>
                      ))}
                    </dl>
                    <div className="mt-3 flex gap-2">
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => void onConfirm(item.token)}
                        className="rounded bg-[#1a5c54] px-3 py-1.5 text-xs font-medium text-white disabled:opacity-40"
                      >
                        Approuver
                      </button>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => void onReject(item.token)}
                        className="rounded border border-[#1f1a17] px-3 py-1.5 text-xs font-medium disabled:opacity-40"
                      >
                        Refuser
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Panel>
        </aside>
      </main>
    </div>
  );
}

function Panel({
  title,
  hint,
  children,
}: {
  title: string;
  hint: string;
  children: ReactNode;
}) {
  return (
    <section className="flex min-h-[220px] flex-col overflow-hidden rounded-md border border-[#ddd4c6] bg-[#faf7f1]">
      <div className="border-b border-[#ddd4c6] px-4 py-3">
        <h2 className="text-sm font-semibold">{title}</h2>
        <p className="text-xs text-[#6d645a]">{hint}</p>
      </div>
      <div className="flex-1 overflow-y-auto p-3">{children}</div>
    </section>
  );
}

function Empty({ text }: { text: string }) {
  return <p className="text-sm text-[#6d645a]">{text}</p>;
}

function StatusBadge({ status }: { status: TraceItem["status"] }) {
  const label = status === "ok" ? "OK" : status === "error" ? "erreur" : "en attente";
  const tone =
    status === "ok"
      ? "bg-[#dce8e4] text-[#1a5c54]"
      : status === "error"
        ? "bg-[#f8ece7] text-[#7a2e1f]"
        : "bg-[#efe4c8] text-[#6a4b12]";
  return <span className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase ${tone}`}>{label}</span>;
}
