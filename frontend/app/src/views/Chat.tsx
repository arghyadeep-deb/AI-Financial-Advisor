import { useCallback, useEffect, useRef, useState, type FormEvent, type KeyboardEvent, type ReactNode } from "react";
import { api, loadLast, section, state } from "../lib";
import { streamChat, type ChatFigure } from "./chat/stream";
import { formatDate, formatINR, formatNumber, indianizeText } from "../format";
import { Banner, Button, EmptyState, Icon, PageHeader, SkeletonRows, StatusDot } from "../ui";
import { whenDate } from "./settings/when";
import { newKey } from "./household/common";
import { SNAPSHOT_CHANGED_TEXT, currentSnapshotId, loadSnapshot, snapshotEpoch } from "../snapshot";
import "./chat/chat.css";

type Thread = { id: number; title: string; created_at?: string };
type Msg = { key: string; role: "user" | "assistant"; content: string; streaming?: boolean; status?: string; replayed?: boolean; pending?: boolean; replySource?: string; figuresUsed?: ChatFigure[] };

/** The inputs behind a reply, with where each came from and when. Collapsed so the answer stays the focus. */
function FiguresUsed({ figures }: { figures: ChatFigure[] }) {
  const shown = figures.filter((f) => f.label && f.value !== undefined);
  if (!shown.length) return null;
  const sources: Record<string, string> = { declared_profile: "Saved profile", observed_ledger: "Observed account entries" };
  return (
    <details className="msg-figures">
      <summary>Figures used ({shown.length})</summary>
      <ul>
        {shown.map((f, i) => {
          const known = f.value !== "unknown" && f.value !== "" && Number.isFinite(Number(f.value));
          const value = !known ? "Unknown" : f.unit === "INR" ? formatINR(f.value, { paise: true }) : formatNumber(f.value) + (f.unit ? " " + f.unit : "");
          return <li key={i}><div><span>{f.label}</span><strong>{value}</strong></div><small>{sources[f.source ?? ""] ?? "Source not recorded"}{f.as_of ? " · as of " + formatDate(f.as_of) : ""}{f.status ? " · " + (f.status === "unverified" ? "not independently verified" : f.status === "checked" ? "entries checked" : f.status) : ""}</small></li>;
        })}
      </ul>
      <p className="msg-note">Calculated figures inherit the limitations of their source inputs.</p>
    </details>
  );
}

/** Why the rules-only reply was used. Consent and provider failure are different states and say so. */
const RULES_NOTE: Record<string, string> = {
  rules_consent_off: "AI explanations are off in your privacy settings, so this answer comes from fixed rules.",
  rules_only: "The AI is unavailable right now, so this answer comes from fixed rules.",
  rules_checks: "The AI's answer did not pass the number checks, so this answer comes from fixed rules.",
};

/** The backend titles a thread with the first 50 characters of the question, often cut mid-word. Cut back to a whole word. */
export function tidyTitle(raw: string | undefined, id: number): string {
  const t = (raw ?? "").replace(/\s+/g, " ").trim();
  if (!t) return "Conversation " + id;
  if (t.length < 50 || /[.?!]$/.test(t)) return t;
  const at = t.lastIndexOf(" ");
  return (at > 20 ? t.slice(0, at) : t).replace(/[,;:\s]+$/, "") + "…";
}

const paragraphs = (text: string) => indianizeText(text).split(/\n{2,}/).filter((p) => p.trim());

function Bubble({ m }: { m: Msg }) {
  if (m.role === "user") return <div className={"msg user" + (m.pending ? " pending" : "")}><p>{m.content}</p></div>;
  const body = paragraphs(m.content);
  return (
    <article className="msg assistant" aria-label="Advisor reply">
      <p className="msg-who">Advisor</p>
      {m.streaming && !m.content ? <p className="msg-typing">Working on your answer…</p> : <div className="msg-text">{body.map((p, i) => <p key={i}>{p}</p>)}</div>}
      {!m.streaming && m.status === "degraded" ? (
        <p className="msg-note"><StatusDot status="warn">Rules-only reply</StatusDot><span>{RULES_NOTE[m.replySource ?? ""] ?? RULES_NOTE.rules_only}</span></p>
      ) : null}
      {!m.streaming && m.status === "ok" ? <p className="msg-note">Explained by AI · numbers from your checked profile</p> : null}
      {!m.streaming && m.figuresUsed?.length ? <FiguresUsed figures={m.figuresUsed} /> : null}
      {m.replayed ? <p className="msg-note">Repeat of an earlier answer.</p> : null}
    </article>
  );
}

export function Chat() {
  const [threads, setThreads] = useState<Thread[] | null>(null);
  const [threadId, setThreadId] = useState<number | null>(null);
  const [messages, setMessages] = useState<Msg[]>([]);
  const [busy, setBusy] = useState(false);
  const [opening, setOpening] = useState(false);
  const [error, setError] = useState<ReactNode>(null);
  const [retryable, setRetryable] = useState(false);
  const [draft, setDraft] = useState("");
  const [showThreads, setShowThreads] = useState(false);
  const [analysed, setAnalysed] = useState<boolean | null>(null);
  const [listFailed, setListFailed] = useState(false);

  const pending = useRef<{ text: string; cid: string } | null>(null);
  const seq = useRef(0);               // the newest history request wins; late replies for another thread are dropped
  const mounted = useRef(true);
  const touched = useRef(false);       // the person already started or switched: never auto-open over it
  const counter = useRef(0);
  const logRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const nextKey = () => "m" + ++counter.current;

  const loadThreads = useCallback(async (): Promise<Thread[]> => {
    const r = await api("/threads");
    const items: Thread[] = r.ok && Array.isArray(r.data) ? r.data : (r.ok && r.data && r.data.threads) || [];
    setListFailed(!r.ok);
    setThreads(items);
    return items;
  }, []);

  const openThread = useCallback(async (id: number) => {
    const mine = ++seq.current;
    pending.current = null; setRetryable(false); setError(null); setOpening(true);
    const r = await api(`/threads/${id}/history`);
    if (mine !== seq.current) return;
    setOpening(false);
    if (!r.ok) { setError(<Banner kind="bad">{r.error}</Banner>); return; }
    setThreadId(id);
    setMessages((r.data.messages || []).map((m: any) => ({
      key: nextKey(), role: m.role === "user" ? "user" : "assistant", content: m.content,
      // Stored replies keep their source, so a reopened thread shows the same note as the live reply.
      ...(m.reply_source === "rules_consent_off" || m.reply_source === "rules_only" || m.reply_source === "rules_checks" ? { status: "degraded", replySource: m.reply_source } : {}),
      ...(m.role !== "user" && Array.isArray(m.figures_used) && m.figures_used.length ? { figuresUsed: m.figures_used } : {}),
    })));
    setShowThreads(false);
  }, []);

  // Open the newest conversation by default when one exists.
  useEffect(() => {
    let alive = true;
    (async () => {
      const [items] = await Promise.all([loadThreads(), loadLast(), loadSnapshot()]);
      if (!alive) return;
      setAnalysed(!!(state.last && state.last.found));
      if (items.length && !touched.current) void openThread(items[0].id);
    })();
    return () => { alive = false; seq.current++; };
  }, [loadThreads, openThread]);

  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);
  useEffect(() => { const el = logRef.current; if (el) el.scrollTop = el.scrollHeight; }, [messages, opening]);

  function newChat() {
    if (busy) return;
    touched.current = true; seq.current++;
    setThreadId(null); setMessages([]); setError(null); setRetryable(false); setOpening(false); pending.current = null; setShowThreads(false);
    inputRef.current?.focus();
  }

  async function submit(text: string, cid: string) {
    if (busy) return;
    touched.current = true;
    setBusy(true); setRetryable(false); setError(null);
    const userKey = nextKey(), replyKey = nextKey();
    setMessages((ms) => [...ms, { key: userKey, role: "user", content: text }, { key: replyKey, role: "assistant", content: "", streaming: true }]);
    const epoch = snapshotEpoch();
    const res = await streamChat({
      message: text, threadId, clientMessageId: cid, expectedSnapshotId: currentSnapshotId(),
      onChunk: (t: string) => setMessages((ms) => ms.map((m) => (m.key === replyKey ? { ...m, content: m.content + t } : m))),
    });
    if (!mounted.current) return;
    setBusy(false);
    // The numbers moved on: either the server said so (409) or the snapshot changed while the reply was coming.
    // Take the exchange out of the log, keep what was typed, reload, and offer the same question again.
    if (res.stale || (res.ok && epoch !== snapshotEpoch())) {
      pending.current = null;
      await loadSnapshot();
      if (!mounted.current) return;
      setMessages((ms) => ms.filter((m) => m.key !== replyKey && m.key !== userKey));
      setDraft(text);
      setRetryable(false);
      setError(<Banner kind="info" lead="Your numbers changed." action={<Button size="sm" onClick={() => { setDraft(""); void submitRef.current(text, newKey()); }}>Ask again</Button>}>{SNAPSHOT_CHANGED_TEXT} That answer was not used. Your question is still in the box.</Banner>);
      return;
    }
    if (res.threadId) setThreadId(res.threadId);
    if (res.ok) {
      pending.current = null;
      setMessages((ms) => ms.map((m) => {
        if (m.key !== replyKey) return m;
        // A rules-only reply replaces whatever streamed before it (the server says so with replace: true).
        const content = res.status === "degraded" && res.reply ? res.reply : m.content || res.reply || "";
        return { ...m, content, streaming: false, status: res.status, replayed: res.replayed, replySource: res.reply_source, figuresUsed: res.figures_used };
      }));
      void loadThreads();
    } else if (!res.retryable) {
      // Not sent and not worth retrying as it stands: take the message out of the log and put the text back in the box.
      pending.current = null;
      setMessages((ms) => ms.filter((m) => m.key !== replyKey && m.key !== userKey));
      setDraft(text);
      setError(<Banner kind="bad">{(res.error || "The message was not sent.") + " Your text is back in the box."}</Banner>);
      setRetryable(false);
    } else {
      pending.current = { text, cid };
      setMessages((ms) => ms.filter((m) => m.key !== replyKey).map((m) => (m.key === userKey ? { ...m, pending: true } : m)));
      // The timeout message already says the message was kept and to press Retry.
      setError(<Banner kind="warn">{(res.error || "The reply failed.") + (res.retryable && !res.timeout ? " Your message was kept; press Retry." : "")}</Banner>);
      setRetryable(!!res.retryable);
    }
  }

  const submitRef = useRef(submit);
  submitRef.current = submit;

  function send(e?: FormEvent) {
    e?.preventDefault();
    const text = draft.trim();
    if (!text || busy) return;
    setDraft("");
    void submit(text, newKey());
  }
  function retry() {
    const p = pending.current;
    if (!p || busy) return;
    setMessages((ms) => (ms.length && ms[ms.length - 1].role === "user" ? ms.slice(0, -1) : ms));
    void submit(p.text, p.cid);
  }
  function onKey(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send(); }
  }

  // Example questions use the person's real score. With no score yet they stay generic.
  const hl = section("health");
  const score = hl && typeof hl.overall_score === "number" ? hl.overall_score : null;
  const suggestions = [
    score !== null ? `Why is my score ${formatNumber(score)} and not higher?` : "How is my health score worked out?",
    "What if I cut expenses by ₹5,000?",
    ...(section("investment") ? ["Why this split between equity, debt and gold?"] : []),
  ];

  const current = threads?.find((t) => t.id === threadId);
  const title = current ? tidyTitle(current.title, current.id) : null;
  const empty = messages.length === 0 && !opening;

  return (
    <>
      <PageHeader title="Ask the advisor" subtitle="Questions about your own numbers, answered from your checked profile." />
      <div className="chat">
        <div className="chat-toggle">
          <Button size="sm" aria-expanded={showThreads} aria-controls="chat-threads" onClick={() => setShowThreads((v) => !v)} icon={<Icon name="menu" />}>Conversations</Button>
          <span>{threads === null ? "" : threads.length === 1 ? "1 conversation" : threads.length + " conversations"}</span>
        </div>
        <nav id="chat-threads" className="chat-side" aria-label="Conversations" hidden={!showThreads}>
          <div className="chat-side-top"><Button block icon={<Icon name="plus" />} disabled={busy} onClick={newChat}>New conversation</Button></div>
          {threads === null ? <div aria-busy="true" className="chat-side-empty"><SkeletonRows rows={3} /></div>
            : threads.length === 0 ? <p className="chat-side-empty">{listFailed ? "Past conversations could not be loaded. You can still ask a new question." : "Your conversations will be listed here."}</p>
            : (
              <ul className="chat-threads">
                {threads.map((t) => (
                  <li key={t.id}>
                    <button type="button" className="chat-thread" aria-current={t.id === threadId ? "true" : "false"} disabled={busy} onClick={() => { touched.current = true; void openThread(t.id); }}>
                      <span>{tidyTitle(t.title, t.id)}</span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
        </nav>

        <section className="chat-main" aria-label="Conversation">
          {title ? <div className="chat-bar"><h2>{title}</h2>{current?.created_at ? <span className="chat-bar-date">{whenDate(current.created_at)}</span> : null}</div> : null}
          <div className="messages" role="log" aria-label="Messages" aria-busy={busy || opening} ref={logRef}>
            <div className="messages-inner">
              {opening ? <div aria-hidden="true"><SkeletonRows rows={3} /></div> : null}
              {empty ? (
                <div className="chat-empty">
                  <EmptyState framed={false} title="Ask about your numbers">
                    <p>Answers use your checked figures. If the AI is unavailable you get a plain rules-based reply, clearly labelled.</p>
                    {analysed === false ? <p>You have no analysis yet, so answers cannot use your own numbers. <a href="#/dashboard">Run one from the dashboard</a>.</p> : null}
                  </EmptyState>
                </div>
              ) : null}
              {messages.map((m) => <Bubble key={m.key} m={m} />)}
            </div>
          </div>

          <form className="chat-compose" onSubmit={send}>
            <div className="chat-compose-in">
              {empty && !busy ? (
                <>
                  <p className="chat-try-label">Try asking</p>
                  <ul className="chat-try">
                    {suggestions.map((q) => (
                      <li key={q}><button type="button" onClick={() => { setDraft(q); inputRef.current?.focus(); }}><Icon name="arrow" size={16} /><span>{q}</span></button></li>
                    ))}
                  </ul>
                </>
              ) : null}
              <div className="chat-error" aria-live="polite">{error}</div>
              <label htmlFor="chat_in" className="sr-only">Your question</label>
              <textarea id="chat_in" ref={inputRef} className="ui-input ui-textarea chat-input" rows={2} maxLength={4000} placeholder="Ask about your score, plan or split"
                aria-describedby="chat_hint" value={draft} onChange={(e) => setDraft(e.target.value)} onKeyDown={onKey} />
              <div className="chat-foot">
                <p id="chat_hint" className="chat-hint">The AI explains your numbers. It can&apos;t change them.</p>
                <div className="chat-buttons">
                  {retryable ? <Button onClick={retry}>Retry</Button> : null}
                  <Button variant="primary" type="submit" disabled={busy || !draft.trim()} icon={<Icon name="arrow" />}>Send</Button>
                </div>
              </div>
            </div>
          </form>
        </section>
      </div>
    </>
  );
}
