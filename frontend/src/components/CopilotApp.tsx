"use client";

import {
  FormEvent,
  KeyboardEvent,
  ReactNode,
  useEffect,
  useMemo,
  useRef,
  useState,
  useSyncExternalStore,
} from "react";
import {
  ArrowUp,
  Bookmark,
  CalendarPlus,
  Check,
  ChevronDown,
  CloudSun,
  ExternalLink,
  Loader2,
  Mail,
  Plus,
  Search,
  ShieldCheck,
  Sparkles,
  Terminal,
  Wrench,
  X,
} from "lucide-react";
import { confirmApproval, fetchHealth, fetchSession, rejectApproval, sendChat } from "@/lib/api";
import { cn } from "@/lib/cn";
import type { ChatMessage, Mode, PendingApproval, SavedOffer, TraceItem } from "@/lib/types";

const SESSION_KEY = "copilote_session_id";
const sessionListeners = new Set<() => void>();

const DEMO_PROMPT =
  "Trouve-moi 3 offres développeur Full Stack ou IA en remote ou en Afrique de l'Ouest, enregistre les meilleures dans ma short-list, donne-moi la météo à Cotonou pour demain, prépare un email récapitulatif à m'envoyer et programme un créneau de 45 minutes demain à 9h dans mon Google Calendar pour postuler.";

const QUICK_PROMPTS = [
  { label: "Démo complète", hint: "Offres · short-list · météo · email · agenda", text: DEMO_PROMPT, icon: Sparkles, featured: true },
  {
    label: "Offres remote",
    hint: "Full Stack, cette semaine",
    text: "Quelles offres développeur Full Stack en remote ou en Afrique de l'Ouest sont pertinentes cette semaine ?",
    icon: Search,
    featured: false,
  },
  {
    label: "Météo Cotonou",
    hint: "Aujourd'hui et demain",
    text: "Donne-moi la météo actuelle et la prévision de demain à Cotonou.",
    icon: CloudSun,
    featured: false,
  },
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

type InspectorTab = "validations" | "trace" | "shortlist";
type MobileView = "chat" | InspectorTab;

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

/* ---------- Rendu texte léger (markdown-friendly, sans dépendance) ---------- */

const INLINE_PATTERN = /(\*\*[^*\n]+\*\*|\`[^\`\n]+\`|https?:\/\/[^\s)]+)/g;

function renderInline(text: string, keyPrefix: string): ReactNode[] {
  const nodes: ReactNode[] = [];
  text.split(INLINE_PATTERN).forEach((part, index) => {
    if (!part) return;
    const key = `${keyPrefix}-${index}`;
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      nodes.push(
        <strong key={key} className="font-semibold text-ink">
          {part.slice(2, -2)}
        </strong>,
      );
    } else if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
      nodes.push(
        <code key={key} className="rounded-md border border-line bg-bg px-1.5 py-0.5 font-mono text-[0.85em] text-tdev-bright">
          {part.slice(1, -1)}
        </code>,
      );
    } else if (/^https?:\/\//.test(part)) {
      const href = safeHref(part);
      nodes.push(
        href ? (
          <a
            key={key}
            href={href}
            target="_blank"
            rel="noreferrer"
            className="break-all text-tdev-bright underline decoration-tdev-bright/40 underline-offset-2 hover:decoration-tdev-bright"
          >
            {part}
          </a>
        ) : (
          <span key={key}>{part}</span>
        ),
      );
    } else {
      nodes.push(<span key={key}>{part}</span>);
    }
  });
  return nodes;
}

function RichText({ text }: { text: string }) {
  const lines = text.replace(/\r\n/g, "\n").split("\n");
  const blocks: ReactNode[] = [];
  let list: { ordered: boolean; items: string[] } | null = null;

  const flush = () => {
    if (!list) return;
    const items = list.items;
    const ListTag = list.ordered ? "ol" : "ul";
    blocks.push(
      <ListTag
        key={`list-${blocks.length}`}
        className={cn("my-1.5 space-y-1 pl-5", list.ordered ? "list-decimal" : "list-disc", "marker:text-tdev-bright")}
      >
        {items.map((item, i) => (
          <li key={i}>{renderInline(item, `li-${blocks.length}-${i}`)}</li>
        ))}
      </ListTag>,
    );
    list = null;
  };

  lines.forEach((line, index) => {
    const bullet = line.match(/^\s*[-*•]\s+(.*)$/);
    const numbered = line.match(/^\s*\d+[.)]\s+(.*)$/);
    const heading = line.match(/^\s*#{1,4}\s+(.*)$/);
    if (bullet) {
      if (!list || list.ordered) {
        flush();
        list = { ordered: false, items: [] };
      }
      list.items.push(bullet[1]);
      return;
    }
    if (numbered) {
      if (!list || !list.ordered) {
        flush();
        list = { ordered: true, items: [] };
      }
      list.items.push(numbered[1]);
      return;
    }
    flush();
    if (heading) {
      blocks.push(
        <p key={`h-${index}`} className="mt-2 font-semibold text-ink">
          {renderInline(heading[1], `h-${index}`)}
        </p>,
      );
      return;
    }
    if (!line.trim()) {
      blocks.push(<div key={`sp-${index}`} className="h-2" />);
      return;
    }
    blocks.push(<p key={`p-${index}`}>{renderInline(line, `p-${index}`)}</p>);
  });
  flush();
  return <div className="space-y-0.5 break-words">{blocks}</div>;
}

/* ---------- App ---------- */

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
  const [tab, setTab] = useState<InspectorTab>("trace");
  const [mobileView, setMobileView] = useState<MobileView>("chat");
  const [approvalPulse, setApprovalPulse] = useState(0);
  const bottomRef = useRef<HTMLDivElement>(null);
  const composerRef = useRef<HTMLTextAreaElement>(null);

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

  function highlightApprovals() {
    setTab("validations");
    setMobileView((current) => (current === "chat" ? current : "validations"));
    setApprovalPulse((n) => n + 1);
  }

  async function submit(text: string) {
    const message = text.trim();
    if (!message || !sessionId || busy) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    setMessages((prev) => [...prev, { role: "user", content: message }]);
    setInput("");
    setTrace((prev) => [...prev, { name: "agent", arguments: {}, duration_ms: 0, status: "pending" }]);
    setTab((current) => (current === "validations" ? "trace" : current));
    try {
      const response = await sendChat(sessionId, message);
      setMessages((prev) => [...prev, { role: "assistant", content: response.reply }]);
      setTrace(response.trace);
      setOffers(response.saved_offers);
      setApprovals(response.pending_approvals);
      if (response.pending_approvals.length > 0) highlightApprovals();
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
    setTab("trace");
    setMobileView("chat");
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

  const inspectorProps = {
    tab,
    setTab,
    trace,
    offers,
    approvals,
    busy,
    approvalPulse,
    onConfirm,
    onReject,
  };

  const mobileTabs: { id: MobileView; label: string; count?: number; alert?: boolean }[] = [
    { id: "chat", label: "Chat" },
    { id: "trace", label: "Trace", count: trace.length },
    { id: "shortlist", label: "Short-list", count: offers.length },
    { id: "validations", label: "Validations", count: approvals.length, alert: approvals.length > 0 },
  ];

  return (
    <div className="relative flex h-dvh min-h-0 flex-col overflow-hidden bg-bg text-ink">
      <div className="tdev-ambient" aria-hidden />
      <div className="absolute inset-y-0 left-0 z-10 w-1 bg-tdev" aria-hidden />

      {/* Top bar */}
      <header className="relative z-20 flex h-14 shrink-0 items-center justify-between gap-3 border-b border-line/80 bg-bg/70 pl-4 pr-3 backdrop-blur-md sm:pl-6 sm:pr-5">
        <div className="flex min-w-0 items-center gap-3">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-tdev/50 bg-tdev/15 font-mono text-[13px] font-semibold text-tdev-bright">
            &gt;_
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <p className="truncate font-mono text-[13px] font-medium text-ink sm:text-sm">agent-copilote</p>
              <span className="hidden rounded-full border border-tdev/40 bg-tdev/10 px-2 py-0.5 font-mono text-[10px] uppercase tracking-wider text-tdev-bright md:inline">
                TDEV Extended Cotonou
              </span>
            </div>
            <p className="truncate text-[11px] text-ink-3 sm:text-xs">
              <span className="sm:hidden">Copilote Opportunités &amp; Agenda</span>
              <span className="hidden sm:inline">Copilote Opportunités &amp; Agenda · Building AI Agents</span>
            </p>
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          <span className="hidden font-mono text-[11px] text-ink-3 lg:inline" title={sessionId}>
            session/{shortSession || "········"}
          </span>
          <ModeBadge mode={mode} />
          <button
            type="button"
            onClick={resetSession}
            className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-line bg-surface px-2.5 text-xs font-medium text-ink transition hover:border-line-hover hover:bg-surface-2 sm:px-3 sm:text-sm"
          >
            <Plus className="h-4 w-4 text-tdev-bright" aria-hidden />
            <span className="hidden sm:inline">Nouvelle session</span>
            <span className="sm:hidden">Session</span>
          </button>
        </div>
      </header>

      {/* Mobile segmented switcher */}
      <nav className="relative z-20 shrink-0 border-b border-line/80 bg-bg/70 px-3 py-2 backdrop-blur-md lg:hidden" aria-label="Vues">
        <SegmentedTabs
          value={mobileView}
          onChange={(value) => setMobileView(value as MobileView)}
          items={mobileTabs}
          fullWidth
          pulseKey={approvalPulse}
        />
      </nav>

      <main className="relative z-10 grid min-h-0 flex-1 grid-cols-1 lg:grid-cols-[minmax(0,58fr)_minmax(0,42fr)]">
        {/* Chat */}
        <section
          className={cn(
            "min-h-0 flex-col lg:flex lg:border-r lg:border-line/80",
            mobileView === "chat" ? "flex" : "hidden",
          )}
          aria-label="Conversation"
        >
          <div className="tdev-scroll min-h-0 flex-1 overflow-y-auto px-4 py-5 sm:px-6 lg:px-8">
            {messages.length === 0 ? (
              <div className="mx-auto flex h-full max-w-2xl flex-col justify-center py-4">
                <p className="font-mono text-xs uppercase tracking-[0.18em] text-tdev-bright">&gt;_ atelier · building ai agents</p>
                <h1 className="mt-3 text-2xl font-bold leading-tight tracking-tight text-ink sm:text-3xl lg:text-4xl">
                  Du prompt à l&apos;agent, <span className="text-tdev-bright">en direct.</span>
                </h1>
                <p className="mt-3 max-w-xl text-sm leading-relaxed text-ink-2 sm:text-base">
                  Demandez une recherche d&apos;offres, une météo, un email ou un créneau. La trace des outils, la short-list et
                  les validations humaines s&apos;affichent dans l&apos;inspecteur.
                </p>
                <div className="mt-6 grid gap-2.5 sm:grid-cols-2">
                  {QUICK_PROMPTS.map((prompt) => {
                    const PromptIcon = prompt.icon;
                    return (
                      <button
                        key={prompt.label}
                        type="button"
                        disabled={busy}
                        onClick={() => void submit(prompt.text)}
                        className={cn(
                          "group flex items-start gap-3 rounded-xl border p-3.5 text-left transition disabled:opacity-60",
                          prompt.featured
                            ? "border-tdev/50 bg-gradient-to-br from-tdev/15 to-surface hover:border-tdev-bright/70 sm:col-span-2"
                            : "border-line bg-surface hover:border-line-hover hover:bg-surface-2",
                        )}
                      >
                        <span
                          className={cn(
                            "mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border",
                            prompt.featured ? "border-tdev/50 bg-tdev/20 text-tdev-bright" : "border-line bg-bg text-ink-2",
                          )}
                        >
                          <PromptIcon className="h-4 w-4" aria-hidden />
                        </span>
                        <span className="min-w-0">
                          <span className="flex items-center gap-2 text-sm font-semibold text-ink">
                            {prompt.label}
                            {prompt.featured && (
                              <span className="rounded-full bg-tdev px-1.5 py-px font-mono text-[10px] uppercase tracking-wide text-white">
                                prompt unifié
                              </span>
                            )}
                          </span>
                          <span className="mt-0.5 block text-xs text-ink-2">{prompt.hint}</span>
                          {prompt.featured && (
                            <span className="mt-2 block font-mono text-[11px] leading-relaxed text-ink-3 sm:text-xs">
                              « {prompt.text} »
                            </span>
                          )}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </div>
            ) : (
              <div className="mx-auto flex max-w-3xl flex-col gap-5">
                {messages.map((message, index) =>
                  message.role === "user" ? (
                    <article key={`${message.role}-${index}`} className="tdev-rise flex justify-end">
                      <div className="max-w-[88%] rounded-2xl rounded-br-md border border-tdev/40 bg-tdev/15 px-4 py-2.5 text-sm leading-relaxed text-ink sm:max-w-[78%] sm:text-[15px]">
                        <p className="whitespace-pre-wrap break-words">{message.content}</p>
                      </div>
                    </article>
                  ) : (
                    <article key={`${message.role}-${index}`} className="tdev-rise flex gap-3">
                      <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-md border border-tdev/40 bg-tdev/10 font-mono text-[11px] font-semibold text-tdev-bright">
                        &gt;_
                      </div>
                      <div className="min-w-0 flex-1">
                        <p className="mb-1 font-mono text-[11px] uppercase tracking-wider text-ink-3">copilote</p>
                        <div className="rounded-2xl rounded-tl-md border border-line bg-surface px-4 py-3 text-sm leading-relaxed text-ink-2 sm:text-[15px]">
                          <RichText text={message.content} />
                        </div>
                      </div>
                    </article>
                  ),
                )}
                {busy && (
                  <div className="flex items-center gap-3">
                    <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md border border-tdev/40 bg-tdev/10 font-mono text-[11px] font-semibold text-tdev-bright">
                      &gt;_
                    </div>
                    <div className="flex items-center gap-1.5 rounded-full border border-line bg-surface px-3 py-2">
                      <span className="tdev-dot h-1.5 w-1.5 rounded-full bg-tdev-bright" />
                      <span className="tdev-dot h-1.5 w-1.5 rounded-full bg-tdev-bright [animation-delay:0.2s]" />
                      <span className="tdev-dot h-1.5 w-1.5 rounded-full bg-tdev-bright [animation-delay:0.4s]" />
                      <span className="ml-1.5 font-mono text-[11px] text-ink-3">l&apos;agent réfléchit…</span>
                    </div>
                  </div>
                )}
                <div ref={bottomRef} />
              </div>
            )}
          </div>

          {approvals.length > 0 && (
            <button
              type="button"
              onClick={() => setMobileView("validations")}
              className="mx-3 mb-2 flex items-center justify-between gap-2 rounded-xl border border-sensitive/50 bg-sensitive/10 px-3.5 py-2.5 text-left text-sm text-sensitive-soft lg:hidden"
            >
              <span className="flex items-center gap-2">
                <ShieldCheck className="h-4 w-4 shrink-0" aria-hidden />
                {approvals.length} action{approvals.length > 1 ? "s" : ""} attend{approvals.length > 1 ? "ent" : ""} votre validation
              </span>
              <span className="shrink-0 whitespace-nowrap font-mono text-xs">voir →</span>
            </button>
          )}

          {(error || notice) && (
            <div className="px-3 pb-2 sm:px-6 lg:px-8">
              <p
                role="status"
                className={cn(
                  "mx-auto max-w-3xl rounded-lg border px-3 py-2 text-sm",
                  error ? "border-danger/40 bg-danger/10 text-danger" : "border-tdev/40 bg-tdev/10 text-tdev-bright",
                )}
              >
                {error ?? notice}
              </p>
            </div>
          )}

          {/* Composer — inspiré du « Prompt Composer » 21st.dev */}
          <form className="shrink-0 px-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] sm:px-6 lg:px-8 lg:pb-5" onSubmit={onSubmit}>
            <div className="mx-auto max-w-3xl rounded-2xl border border-line bg-surface/90 shadow-[0_12px_40px_-20px_rgb(0_0_0/0.8)] backdrop-blur transition focus-within:border-tdev-bright/70 focus-within:ring-2 focus-within:ring-tdev-bright/20">
              <textarea
                ref={composerRef}
                value={input}
                rows={2}
                placeholder="Écrire un message à l'agent…"
                onChange={(event) => setInput(event.target.value)}
                onKeyDown={onComposerKeyDown}
                className="tdev-scroll block max-h-40 min-h-[3.25rem] w-full resize-none bg-transparent px-4 pt-3.5 text-base text-ink placeholder:text-ink-3 focus:outline-none sm:text-[15px]"
              />
              <div className="flex items-center justify-between gap-2 px-3 pb-2.5">
                <div className="flex min-w-0 items-center gap-2 overflow-hidden">
                  <span className="inline-flex shrink-0 items-center gap-1 rounded-md border border-line bg-bg px-1.5 py-0.5 font-mono text-[10px] text-ink-2">
                    <Terminal className="h-3 w-3 text-tdev-bright" aria-hidden />
                    agent
                  </span>
                  <span className="hidden truncate font-mono text-[11px] text-ink-3 sm:inline">
                    Entrée pour envoyer · Maj+Entrée pour une ligne
                  </span>
                </div>
                <button
                  type="submit"
                  disabled={busy || !input.trim()}
                  aria-label="Envoyer"
                  className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-tdev text-white transition hover:bg-tdev-bright hover:text-bg disabled:cursor-not-allowed disabled:bg-surface-3 disabled:text-ink-3"
                >
                  {busy ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> : <ArrowUp className="h-4 w-4" aria-hidden />}
                </button>
              </div>
            </div>
          </form>
        </section>

        {/* Inspector (desktop) */}
        <aside className="hidden min-h-0 flex-col bg-bg-deep/40 lg:flex" aria-label="Inspecteur">
          <Inspector {...inspectorProps} />
        </aside>

        {/* Inspector (mobile, full width) */}
        {mobileView !== "chat" && (
          <aside className="flex min-h-0 flex-col lg:hidden" aria-label="Inspecteur">
            <Inspector {...inspectorProps} tab={mobileView} setTab={(next) => setMobileView(next)} hideTabs />
          </aside>
        )}
      </main>
    </div>
  );
}

/* ---------- Segmented tabs — inspiré de « Segmented Tabs » (21st.dev, micka_design) ---------- */

function SegmentedTabs({
  value,
  onChange,
  items,
  fullWidth,
  pulseKey,
}: {
  value: string;
  onChange: (value: string) => void;
  items: { id: string; label: string; count?: number; alert?: boolean; icon?: ReactNode }[];
  fullWidth?: boolean;
  pulseKey?: number;
}) {
  return (
    <div
      role="tablist"
      className={cn(
        "flex items-center gap-1 rounded-xl border border-line bg-bg/80 p-1",
        fullWidth ? "w-full" : "w-fit",
      )}
    >
      {items.map((item) => {
        const active = item.id === value;
        return (
          <button
            key={item.id}
            type="button"
            role="tab"
            aria-selected={active}
            onClick={() => onChange(item.id)}
            className={cn(
              "relative inline-flex h-9 min-w-0 items-center justify-center gap-1 rounded-lg px-2 text-[12px] font-medium transition sm:gap-1.5 sm:px-3 sm:text-sm",
              fullWidth && "flex-1 px-1 sm:px-3",
              active
                ? "bg-surface-3 text-ink shadow-[inset_0_0_0_1px_var(--color-line-hover)]"
                : "text-ink-2 hover:bg-surface hover:text-ink",
              item.alert && !active && "text-sensitive-soft",
            )}
          >
            {item.icon}
            <span className="whitespace-nowrap">{item.label}</span>
            {typeof item.count === "number" && (
              <span
                key={item.alert ? `pulse-${pulseKey ?? 0}` : undefined}
                className={cn(
                  "inline-flex h-[18px] min-w-[18px] items-center justify-center rounded-full px-1 font-mono text-[10px] tabular-nums sm:h-5 sm:min-w-5 sm:px-1.5",
                  item.alert
                    ? "bg-sensitive text-white"
                    : active
                      ? "bg-tdev/25 text-tdev-bright"
                      : "bg-surface-2 text-ink-3",
                  item.alert && "tdev-attention",
                )}
              >
                {item.count}
              </span>
            )}
            {active && <span className="absolute inset-x-3 -bottom-1 h-0.5 rounded-full bg-tdev-bright" aria-hidden />}
          </button>
        );
      })}
    </div>
  );
}

/* ---------- Inspector ---------- */

function Inspector({
  tab,
  setTab,
  trace,
  offers,
  approvals,
  busy,
  approvalPulse,
  onConfirm,
  onReject,
  hideTabs,
}: {
  tab: InspectorTab;
  setTab: (tab: InspectorTab) => void;
  trace: TraceItem[];
  offers: SavedOffer[];
  approvals: PendingApproval[];
  busy: boolean;
  approvalPulse: number;
  onConfirm: (token: string) => Promise<void>;
  onReject: (token: string) => Promise<void>;
  hideTabs?: boolean;
}) {
  return (
    <>
      {!hideTabs && (
        <div className="flex shrink-0 items-center justify-between gap-3 border-b border-line/80 px-4 py-3">
          <SegmentedTabs
            value={tab}
            onChange={(value) => setTab(value as InspectorTab)}
            pulseKey={approvalPulse}
            items={[
              {
                id: "validations",
                label: "Validations",
                count: approvals.length,
                alert: approvals.length > 0,
                icon: <ShieldCheck className="h-3.5 w-3.5" aria-hidden />,
              },
              { id: "trace", label: "Trace", count: trace.length, icon: <Wrench className="h-3.5 w-3.5" aria-hidden /> },
              {
                id: "shortlist",
                label: "Short-list",
                count: offers.length,
                icon: <Bookmark className="h-3.5 w-3.5" aria-hidden />,
              },
            ]}
          />
        </div>
      )}

      <div className="tdev-scroll min-h-0 flex-1 overflow-y-auto px-3 py-4 sm:px-4">
        {tab === "validations" && (
          <Panel
            icon={<ShieldCheck className="h-4 w-4" aria-hidden />}
            title="Validations humaines"
            subtitle="Rien n'est envoyé ni créé sans votre accord côté serveur."
          >
            {approvals.length === 0 ? (
              <EmptyState
                icon={<ShieldCheck className="h-5 w-5" aria-hidden />}
                text="Email et agenda restent ici tant que vous n'avez pas décidé."
              />
            ) : (
              <ul className="space-y-3">
                {approvals.map((item) => (
                  <ApprovalCard
                    key={`${item.token}-${approvalPulse}`}
                    item={item}
                    busy={busy}
                    onConfirm={onConfirm}
                    onReject={onReject}
                  />
                ))}
              </ul>
            )}
          </Panel>
        )}

        {tab === "trace" && (
          <Panel
            icon={<Wrench className="h-4 w-4" aria-hidden />}
            title="Trace des outils"
            subtitle="Chaque appel, ses arguments, sa durée et son statut."
          >
            {trace.length === 0 ? (
              <EmptyState
                icon={<Wrench className="h-5 w-5" aria-hidden />}
                text="Les appels d'outils apparaissent ici, avec durée et statut."
              />
            ) : (
              <ToolTimeline trace={trace} />
            )}
          </Panel>
        )}

        {tab === "shortlist" && (
          <Panel
            icon={<Bookmark className="h-4 w-4" aria-hidden />}
            title="Short-list"
            subtitle="Offres mémorisées pour cette session (SQLite)."
          >
            {offers.length === 0 ? (
              <EmptyState
                icon={<Bookmark className="h-5 w-5" aria-hidden />}
                text="Les offres enregistrées par l'agent s'affichent ici."
              />
            ) : (
              <ul className="space-y-2.5">
                {offers.map((offer) => {
                  const href = safeHref(offer.url);
                  return (
                    <li
                      key={offer.id}
                      className="tdev-rise rounded-xl border border-line bg-surface p-3.5 transition hover:border-line-hover"
                    >
                      <div className="flex items-start justify-between gap-3">
                        <p className="text-sm font-semibold leading-snug text-ink">{offer.title}</p>
                        <span className="shrink-0 rounded-md border border-tdev/35 bg-tdev/10 px-1.5 py-0.5 font-mono text-[10px] uppercase tracking-wide text-tdev-bright">
                          {offer.source}
                        </span>
                      </div>
                      <div className="mt-1.5">
                        {href ? (
                          <a
                            className="inline-flex items-center gap-1 font-mono text-xs text-tool-soft hover:underline"
                            href={href}
                            target="_blank"
                            rel="noreferrer"
                          >
                            {hostOf(offer.url)}
                            <ExternalLink className="h-3 w-3" aria-hidden />
                          </a>
                        ) : (
                          <span className="font-mono text-xs text-ink-3">{hostOf(offer.url)}</span>
                        )}
                      </div>
                      {offer.notes ? <p className="mt-2 text-xs leading-relaxed text-ink-2">{offer.notes}</p> : null}
                    </li>
                  );
                })}
              </ul>
            )}
          </Panel>
        )}
      </div>
    </>
  );
}

function Panel({
  icon,
  title,
  subtitle,
  children,
}: {
  icon: ReactNode;
  title: string;
  subtitle: string;
  children: ReactNode;
}) {
  return (
    <section>
      <div className="mb-3 flex items-start gap-2.5 px-1">
        <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-md border border-line bg-surface text-tdev-bright">
          {icon}
        </span>
        <div>
          <h2 className="text-sm font-semibold text-ink">{title}</h2>
          <p className="text-xs text-ink-3">{subtitle}</p>
        </div>
      </div>
      {children}
    </section>
  );
}

function EmptyState({ icon, text }: { icon: ReactNode; text: string }) {
  return (
    <div className="flex flex-col items-center gap-2 rounded-xl border border-dashed border-line bg-surface/40 px-4 py-8 text-center">
      <span className="text-ink-3">{icon}</span>
      <p className="max-w-xs text-sm text-ink-3">{text}</p>
    </div>
  );
}

/* ---------- Trace — inspiré de « Tool Call » (21st.dev, chatcn) ---------- */

const TOOL_META: Record<string, { label: string; provider: string; tone: "tool" | "memory" | "sensitive" | "neutral" }> = {
  search_offers: { label: "Recherche d'offres", provider: "Tavily", tone: "tool" },
  web_search: { label: "Recherche web", provider: "Tavily", tone: "tool" },
  get_weather: { label: "Météo", provider: "WeatherAPI", tone: "tool" },
  save_offer: { label: "Short-list", provider: "Mémoire", tone: "memory" },
  send_email: { label: "Email", provider: "Gmail / SMTP", tone: "sensitive" },
  create_calendar_event: { label: "Agenda", provider: "Google Calendar", tone: "sensitive" },
  agent: { label: "Agent", provider: "LLM", tone: "neutral" },
};

function ToolIcon({ name, className }: { name: string; className?: string }) {
  if (name === "search_offers" || name === "web_search") return <Search className={className} aria-hidden />;
  if (name === "get_weather") return <CloudSun className={className} aria-hidden />;
  if (name === "save_offer") return <Bookmark className={className} aria-hidden />;
  if (name === "send_email") return <Mail className={className} aria-hidden />;
  if (name === "create_calendar_event") return <CalendarPlus className={className} aria-hidden />;
  return <Terminal className={className} aria-hidden />;
}

function ToolTimeline({ trace }: { trace: TraceItem[] }) {
  const total = trace.reduce((sum, item) => sum + (item.duration_ms || 0), 0);
  return (
    <div>
      <ol className="relative space-y-2 before:absolute before:bottom-4 before:left-[17px] before:top-4 before:w-px before:bg-line">
        {trace.map((item, index) => (
          <ToolRow key={`${item.name}-${index}`} item={item} index={index} />
        ))}
      </ol>
      <p className="mt-3 px-1 text-right font-mono text-[11px] text-ink-3">
        {trace.length} appel{trace.length > 1 ? "s" : ""} · {total} ms au total
      </p>
    </div>
  );
}

function ToolRow({ item, index }: { item: TraceItem; index: number }) {
  const [open, setOpen] = useState(false);
  const meta = TOOL_META[item.name] ?? { label: item.name, provider: "outil", tone: "neutral" as const };
  const hasDetails = Object.keys(item.arguments ?? {}).length > 0 || (item.result != null && Object.keys(item.result).length > 0);
  const toneClass =
    meta.tone === "tool"
      ? "border-tool/40 bg-tool/10 text-tool-soft"
      : meta.tone === "memory"
        ? "border-tdev/40 bg-tdev/10 text-tdev-bright"
        : meta.tone === "sensitive"
          ? "border-sensitive/40 bg-sensitive/10 text-sensitive-soft"
          : "border-line bg-surface-2 text-ink-2";

  return (
    <li className="tdev-rise relative pl-10">
      <span
        className={cn(
          "absolute left-0 top-2.5 z-10 flex h-[34px] w-[34px] items-center justify-center rounded-lg border bg-bg",
          toneClass,
        )}
      >
        {item.status === "pending" ? (
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
        ) : (
          <ToolIcon name={item.name} className="h-4 w-4" />
        )}
      </span>
      <div className="overflow-hidden rounded-xl border border-line bg-surface transition hover:border-line-hover">
        <button
          type="button"
          onClick={() => hasDetails && setOpen((v) => !v)}
          aria-expanded={hasDetails ? open : undefined}
          className={cn("flex w-full items-center gap-2 px-3 py-2.5 text-left", !hasDetails && "cursor-default")}
        >
          <span className="font-mono text-[10px] tabular-nums text-ink-3">{String(index + 1).padStart(2, "0")}</span>
          <span className="min-w-0 flex-1">
            <span className="flex flex-wrap items-center gap-x-2 gap-y-0.5">
              <span className="break-all font-mono text-[13px] font-medium text-ink">{item.name}</span>
              <span className={cn("rounded-full border px-1.5 py-px font-mono text-[10px]", toneClass)}>{meta.provider}</span>
            </span>
            <span className="mt-0.5 block truncate text-xs text-ink-3">{formatArgs(item.arguments)}</span>
          </span>
          <span className="shrink-0 font-mono text-[11px] tabular-nums text-ink-3">
            {item.status === "pending" ? "…" : `${item.duration_ms} ms`}
          </span>
          <StatusBadge status={item.status} />
          {hasDetails && (
            <ChevronDown className={cn("h-4 w-4 shrink-0 text-ink-3 transition", open && "rotate-180")} aria-hidden />
          )}
        </button>
        {open && hasDetails && (
          <div className="space-y-2 border-t border-line bg-bg/60 px-3 py-2.5">
            <JsonBlock label="arguments" value={item.arguments} />
            {item.result != null && <JsonBlock label="résultat" value={item.result} />}
          </div>
        )}
      </div>
    </li>
  );
}

function JsonBlock({ label, value }: { label: string; value: unknown }) {
  return (
    <div>
      <p className="mb-1 font-mono text-[10px] uppercase tracking-wider text-ink-3">{label}</p>
      <pre className="tdev-scroll max-h-56 overflow-auto whitespace-pre-wrap break-words rounded-lg border border-line bg-bg p-2.5 font-mono text-[11px] leading-relaxed text-ink-2">
        {JSON.stringify(value, null, 2)}
      </pre>
    </div>
  );
}

/* ---------- Approval — inspiré de « Tool Approval » (21st.dev, Caliper UI) ---------- */

function ApprovalCard({
  item,
  busy,
  onConfirm,
  onReject,
}: {
  item: PendingApproval;
  busy: boolean;
  onConfirm: (token: string) => Promise<void>;
  onReject: (token: string) => Promise<void>;
}) {
  const isEmail = item.action === "send_email";
  return (
    <li className="tdev-rise tdev-attention overflow-hidden rounded-xl border border-sensitive/45 bg-surface">
      <div className="flex items-center justify-between gap-2 border-b border-line bg-sensitive/10 px-3.5 py-2.5">
        <div className="flex min-w-0 items-center gap-2">
          <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md border border-sensitive/40 bg-sensitive/15 text-sensitive-soft">
            {isEmail ? <Mail className="h-4 w-4" aria-hidden /> : <CalendarPlus className="h-4 w-4" aria-hidden />}
          </span>
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold text-ink">{isEmail ? "Email prêt à partir" : "Créneau prêt à créer"}</p>
            <p className="truncate font-mono text-[11px] text-sensitive-soft">{item.action}</p>
          </div>
        </div>
        <span className="shrink-0 rounded-full border border-sensitive/50 px-2 py-0.5 font-mono text-[10px] uppercase tracking-wide text-sensitive-soft">
          en attente
        </span>
      </div>
      <dl className="divide-y divide-line/70 px-3.5">
        {Object.entries(item.preview).map(([key, value]) => (
          <div key={key} className="grid grid-cols-[6.5rem_minmax(0,1fr)] gap-3 py-2 text-sm">
            <dt className="font-mono text-[11px] uppercase tracking-wide text-ink-3">{FIELD_LABELS[key] ?? key}</dt>
            <dd className="whitespace-pre-wrap break-words text-ink-2">{formatValue(key, value)}</dd>
          </div>
        ))}
      </dl>
      <div className="flex items-center justify-between gap-2 border-t border-line px-3.5 py-2">
        <span className="truncate font-mono text-[10px] text-ink-3" title="Jeton à usage unique vérifié côté serveur">
          token · {item.token.slice(0, 8)}…
        </span>
        <span className="hidden items-center gap-1 font-mono text-[10px] text-ink-3 sm:inline-flex">
          <ShieldCheck className="h-3 w-3" aria-hidden />
          validation serveur
        </span>
      </div>
      <div className="grid grid-cols-2 gap-2 border-t border-line bg-bg/40 p-3">
        <button
          type="button"
          disabled={busy}
          onClick={() => void onConfirm(item.token)}
          className="inline-flex h-11 items-center justify-center gap-2 rounded-lg bg-tdev text-sm font-semibold text-white transition hover:bg-tdev-bright hover:text-bg disabled:opacity-50"
        >
          <Check className="h-4 w-4" aria-hidden />
          Approuver
        </button>
        <button
          type="button"
          disabled={busy}
          onClick={() => void onReject(item.token)}
          className="inline-flex h-11 items-center justify-center gap-2 rounded-lg border border-line bg-surface text-sm font-semibold text-ink transition hover:border-danger/60 hover:text-danger disabled:opacity-50"
        >
          <X className="h-4 w-4" aria-hidden />
          Refuser
        </button>
      </div>
    </li>
  );
}

/* ---------- Badges ---------- */

function ModeBadge({ mode }: { mode: Mode | "inconnu" }) {
  const live = mode === "live";
  const offline = mode === "offline";
  return (
    <span
      className={cn(
        "inline-flex h-7 items-center gap-1.5 rounded-full border px-2.5 font-mono text-[10px] font-medium uppercase tracking-wider sm:text-[11px]",
        live && "border-tdev/50 bg-tdev/10 text-tdev-bright",
        offline && "border-sensitive/50 bg-sensitive/10 text-sensitive-soft",
        !live && !offline && "border-line bg-surface text-ink-3",
      )}
    >
      <span
        className={cn(
          "h-1.5 w-1.5 rounded-full",
          live && "tdev-pulse bg-tdev-bright",
          offline && "bg-sensitive-soft",
          !live && !offline && "bg-ink-3",
        )}
      />
      {mode === "inconnu" ? "connexion" : mode}
    </span>
  );
}

function StatusBadge({ status }: { status: TraceItem["status"] }) {
  const label = status === "ok" ? "ok" : status === "error" ? "erreur" : "attente";
  return (
    <span
      className={cn(
        "hidden shrink-0 rounded-md px-1.5 py-0.5 font-mono text-[10px] font-medium uppercase tracking-wide sm:inline",
        status === "ok" && "bg-tdev/15 text-tdev-bright",
        status === "error" && "bg-danger/15 text-danger",
        status === "pending" && "bg-sensitive/15 text-sensitive-soft",
      )}
    >
      {label}
    </span>
  );
}
