"use client";

import { FormEvent, KeyboardEvent, ReactNode, useEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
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

const SESSION_KEY = "copilote_session_id";
const sessionListeners = new Set<() => void>();

const DEMO_PROMPT =
  "Trouve-moi 3 offres développeur Full Stack ou IA en remote ou en Afrique de l'Ouest, enregistre les meilleures dans ma short-list, donne-moi la météo à Cotonou pour demain, prépare un email récapitulatif à m'envoyer et programme un créneau de 45 minutes demain à 9h dans mon Google Calendar pour postuler.";

const QUICK_PROMPTS = [
  { label: "Démo complète", hint: "Offres · météo · email · agenda", text: DEMO_PROMPT },
  {
    label: "Offres remote",
    hint: "Full Stack, cette semaine",
    text: "Quelles offres développeur Full Stack en remote ou en Afrique de l'Ouest sont pertinentes cette semaine ?",
  },
  { label: "Météo Cotonou", hint: "Aujourd'hui et demain", text: "Donne-moi la météo actuelle et la prévision de demain à Cotonou." },
];

const FIELD_LABELS: Record<string, string> = {
  to: "Destinataire",
  subject: "Objet",
  body: "Message",
  title: "Titre",
  start_iso: "Début",
  duration_minutes: "Durée",
  description: "Description",
  location: "Lieu",
  notes: "Note",
};

function newSessionId() {
  if (typeof crypto !== "undefined" && crypto.randomUUID) {
    return crypto.randomUUID();
  }
  return `sess-${Date.now()}`;
}

function getOrCreateSessionId() {
  const stored = window.localStorage.getItem(SESSION_KEY);
  if (stored) return stored;
  const id = newSessionId();
  window.localStorage.setItem(SESSION_KEY, id);
  return id;
}

function rotateSessionId() {
  const id = newSessionId();
  window.localStorage.setItem(SESSION_KEY, id);
  sessionListeners.forEach((listener) => listener());
  return id;
}

function subscribeSession(listener: () => void) {
  sessionListeners.add(listener);
  window.addEventListener("storage", listener);
  return () => {
    sessionListeners.delete(listener);
    window.removeEventListener("storage", listener);
  };
}

function safeHref(url: string) {
  try {
    const parsed = new URL(url);
    return parsed.protocol === "http:" || parsed.protocol === "https:" ? parsed.toString() : undefined;
  } catch {
    return undefined;
  }
}

function formatValue(key: string, value: unknown) {
  if (value == null || value === "") return "—";
  if (key === "duration_minutes") return `${value} min`;
  if (key === "start_iso" && typeof value === "string") {
    const date = new Date(value);
    if (!Number.isNaN(date.getTime())) {
      return date.toLocaleString("fr-FR", { dateStyle: "medium", timeStyle: "short" });
    }
  }
  if (typeof value === "string") return value;
  if (typeof value === "number" || typeof value === "boolean") return String(value);
  return JSON.stringify(value);
}

function formatArgs(args: Record<string, unknown>) {
  const parts = Object.entries(args)
    .filter(([, value]) => value !== "" && value != null)
    .map(([key, value]) => {
      const text = formatValue(key, value).replace(/\s+/g, " ");
      const clipped = text.length > 64 ? `${text.slice(0, 61)}…` : text;
      return `${FIELD_LABELS[key] ?? key} ${clipped}`;
    });
  return parts.length ? parts.join(" · ") : "aucun argument";
}

function hostOf(url: string) {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}

export default function CopilotApp() {
  const sessionId = useSyncExternalStore(subscribeSession, getOrCreateSessionId, () => "");
  const [mode, setMode] = useState<Mode | "inconnu">("inconnu");
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [trace, setTrace] = useState<TraceItem[]>([]);
  const [offers, setOffers] = useState<SavedOffer[]>([]);
  const [approvals, setApprovals] = useState<PendingApproval[]>([]);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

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
    setNotice(null);
    setMessages((prev) => [...prev, { role: "user", content: message }]);
    setInput("");
    setTrace((prev) => [...prev, { name: "agent", arguments: {}, duration_ms: 0, status: "pending" }]);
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

  function onComposerKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void submit(input);
    }
  }

  function resetSession() {
    rotateSessionId();
    setMessages([]);
    setTrace([]);
    setOffers([]);
    setApprovals([]);
    setNotice(null);
    setError(null);
  }

  async function onConfirm(token: string) {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const result = await confirmApproval(token);
      setOffers(result.saved_offers);
      setApprovals(result.pending_approvals);
      const label = result.action === "send_email" ? "Email envoyé." : "Événement agenda créé.";
      setNotice(label);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Confirmation impossible");
    } finally {
      setBusy(false);
    }
  }

  async function onReject(token: string) {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const result = await rejectApproval(token);
      setOffers(result.saved_offers);
      setApprovals(result.pending_approvals);
      setNotice("Action refusée et annulée.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Refus impossible");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="shell">
      <header className="topbar">
        <div className="brand">
          <div className="mark">CO</div>
          <div>
            <p className="kicker">Building AI Agents · Cotonou</p>
            <h1>Copilote Opportunités & Agenda</h1>
          </div>
        </div>
        <div className="topbar-actions">
          <span className="session-id">{shortSession || "········"}</span>
          <ModeBadge mode={mode} />
          <button type="button" className="btn" onClick={resetSession}>
            <IconPlus />
            Nouvelle session
          </button>
        </div>
      </header>

      <main className="workspace">
        <section className="pane thread">
          <div className="pane-head">
            <div>
              <h2>Conversation</h2>
              <p>Recherche, mémoire, puis validation avant d&apos;écrire.</p>
            </div>
            {busy && (
              <span className="busy">
                <IconSpinner />
                En cours
              </span>
            )}
          </div>

          <div className="thread-body">
            {messages.length === 0 ? (
              <div className="start">
                <p className="kicker">Suggestions</p>
                <p>
                  Lancez la démo. La trace, la short-list et les validations se remplissent à droite.
                </p>
                <div className="suggestions">
                  {QUICK_PROMPTS.map((prompt, index) => (
                    <button
                      key={prompt.label}
                      type="button"
                      disabled={busy}
                      className={index === 0 ? "chip chip--primary" : "chip"}
                      onClick={() => void submit(prompt.text)}
                    >
                      <b>{prompt.label}</b>
                      <span>{prompt.hint}</span>
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              <div className="thread-inner">
                {messages.map((message, index) => (
                  <article
                    key={`${message.role}-${index}`}
                    className={message.role === "user" ? "msg msg--user" : "msg"}
                  >
                    <p className="msg-role">{message.role === "user" ? "Vous" : "Copilote"}</p>
                    <div className={message.role === "user" ? "bubble bubble--user" : "bubble bubble--assistant"}>
                      {message.content}
                    </div>
                  </article>
                ))}
                <div ref={bottomRef} />
              </div>
            )}
          </div>

          {error && <p className="alert">{error}</p>}
          {notice && !error && <p className="alert alert--ok">{notice}</p>}

          <form className="composer-wrap" onSubmit={onSubmit}>
            <div className="composer">
              <textarea
                value={input}
                rows={1}
                placeholder="Écrire un message…"
                onChange={(event) => setInput(event.target.value)}
                onKeyDown={onComposerKeyDown}
              />
              <button type="submit" className="send" disabled={busy || !input.trim()} aria-label="Envoyer">
                <IconSend />
              </button>
            </div>
            <p className="composer-hint">Entrée pour envoyer · Maj+Entrée pour une ligne</p>
          </form>
        </section>

        <aside className="pane inspector">
          <InspectorSection icon={<IconWrench />} title="Trace des outils" count={trace.length}>
            {trace.length === 0 ? (
              <p className="empty">Les appels d&apos;outils apparaissent ici, avec durée et statut.</p>
            ) : (
              <ol className="timeline">
                {trace.map((item, index) => (
                  <li key={`${item.name}-${index}`}>
                    <span className={`dot dot--${item.status}`} />
                    <div className="row">
                      <span className="tool-name">{item.name}</span>
                      <span className="row">
                        <span className="ms">{item.duration_ms} ms</span>
                        <StatusBadge status={item.status} />
                      </span>
                    </div>
                    <p className="args">{formatArgs(item.arguments)}</p>
                  </li>
                ))}
              </ol>
            )}
          </InspectorSection>

          <InspectorSection icon={<IconBookmark />} title="Short-list" count={offers.length}>
            {offers.length === 0 ? (
              <p className="empty">Les offres enregistrées par l&apos;agent s&apos;affichent ici.</p>
            ) : (
              <ul className="cards">
                {offers.map((offer) => {
                  const href = safeHref(offer.url);
                  return (
                    <li key={offer.id} className="card">
                      <div className="row">
                        <p className="card-title">{offer.title}</p>
                        <span className="source">{offer.source}</span>
                      </div>
                      {href ? (
                        <a className="link" href={href} target="_blank" rel="noreferrer">
                          {hostOf(offer.url)}
                          <IconLink />
                        </a>
                      ) : (
                        <span className="link">{hostOf(offer.url)}</span>
                      )}
                      {offer.notes ? <p className="notes">{offer.notes}</p> : null}
                    </li>
                  );
                })}
              </ul>
            )}
          </InspectorSection>

          <InspectorSection icon={<IconMail />} title="Validations" count={approvals.length}>
            {approvals.length === 0 ? (
              <p className="empty">Email et agenda restent ici tant que vous n&apos;avez pas décidé.</p>
            ) : (
              <ul className="cards">
                {approvals.map((item) => (
                  <li key={item.token} className="approval">
                    <div className="approval-head">
                      {item.action === "send_email" ? <IconMail /> : <IconCalendar />}
                      <p>{item.action === "send_email" ? "Email prêt à partir" : "Créneau prêt à créer"}</p>
                    </div>
                    <dl className="fields">
                      {Object.entries(item.preview).map(([key, value]) => (
                        <div key={key}>
                          <dt>{FIELD_LABELS[key] ?? key}</dt>
                          <dd>{formatValue(key, value)}</dd>
                        </div>
                      ))}
                    </dl>
                    <div className="actions">
                      <button
                        type="button"
                        className="btn btn--primary"
                        disabled={busy}
                        onClick={() => void onConfirm(item.token)}
                      >
                        <IconCheck />
                        Approuver
                      </button>
                      <button type="button" className="btn" disabled={busy} onClick={() => void onReject(item.token)}>
                        <IconClose />
                        Refuser
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </InspectorSection>
        </aside>
      </main>
    </div>
  );
}

function InspectorSection({
  icon,
  title,
  count,
  children,
}: {
  icon: ReactNode;
  title: string;
  count: number;
  children: ReactNode;
}) {
  return (
    <section className="section">
      <div className="section-head">
        <div className="section-title">
          {icon}
          <h2>{title}</h2>
        </div>
        <span className="count">{count}</span>
      </div>
      <div className="section-body">{children}</div>
    </section>
  );
}

function ModeBadge({ mode }: { mode: Mode | "inconnu" }) {
  const kind = mode === "live" ? "live" : mode === "offline" ? "offline" : "unknown";
  return (
    <span className={`badge badge--${kind}`}>
      <span className="pip" />
      {mode === "inconnu" ? "CONNEXION" : mode.toUpperCase()}
    </span>
  );
}

function StatusBadge({ status }: { status: TraceItem["status"] }) {
  const label = status === "ok" ? "OK" : status === "error" ? "Erreur" : "Attente";
  return <span className={`status status--${status}`}>{label}</span>;
}

function Icon({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className ?? "icon"}
      aria-hidden
    >
      {children}
    </svg>
  );
}

function IconPlus() {
  return (
    <Icon>
      <path d="M12 5v14M5 12h14" />
    </Icon>
  );
}

function IconSend() {
  return (
    <Icon>
      <path d="M22 2 11 13" />
      <path d="M22 2 15 22 11 13 2 9z" />
    </Icon>
  );
}

function IconSpinner() {
  return (
    <Icon className="icon spin">
      <path d="M21 12a9 9 0 1 1-6.2-8.6" />
    </Icon>
  );
}

function IconWrench() {
  return (
    <Icon>
      <path d="M14.7 6.3a4 4 0 0 0-5.7 5.4L3 18l3 3 6.3-6a4 4 0 0 0 5.4-5.7l-3 3z" />
    </Icon>
  );
}

function IconBookmark() {
  return (
    <Icon>
      <path d="M6 4h12v17l-6-3-6 3z" />
    </Icon>
  );
}

function IconMail() {
  return (
    <Icon>
      <rect x="3" y="5" width="18" height="14" rx="2" />
      <path d="m3 7 9 6 9-6" />
    </Icon>
  );
}

function IconCalendar() {
  return (
    <Icon>
      <rect x="3" y="5" width="18" height="16" rx="2" />
      <path d="M8 3v4M16 3v4M3 10h18" />
    </Icon>
  );
}

function IconLink() {
  return (
    <Icon>
      <path d="M14 5h5v5" />
      <path d="M10 14 19 5" />
      <path d="M19 13v5a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h5" />
    </Icon>
  );
}

function IconCheck() {
  return (
    <Icon>
      <path d="m5 12 5 5 9-9" />
    </Icon>
  );
}

function IconClose() {
  return (
    <Icon>
      <path d="M6 6l12 12M18 6 6 18" />
    </Icon>
  );
}
