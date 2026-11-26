import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { fold, unfold } from "../lib/motion";
import { ArrowUp, Brain, ChevronDown, Globe, History, Loader2, Plus, Square, Sparkles, CheckCircle2, AlertCircle } from "lucide-react";
import { useChat, type ChatMessage } from "../store/chat";
import { useSettings } from "../store/settings";
import { Markdown } from "../components/Markdown";
import { SourceCards } from "../components/Sources";
import { ModelPicker } from "../components/ModelPicker";
import { ExportMenu } from "../components/ExportMenu";
import { ms, usd } from "../lib/format";
import { api } from "../lib/api";
import { toast } from "../components/ui";
import { useBrainUI } from "../brain/bus";
import { HowMade } from "../components/TrustReview";
import { ContinueBanner, SaveSnapshot } from "../components/Snapshot";
import { ChatHistory } from "../components/ChatHistory";

const SUGGESTIONS = [
  "What did I decide about the project database?",
  "Summarize my notes on memory systems for AI agents",
  "What's on my plate this week?",
  "Draft a short update for my team from my recent notes",
];

export function Ask() {
  const { messages, busy, ask, stop, newChat } = useChat();
  const { useWeb, set, config } = useSettings();
  const [text, setText] = useState("");
  const [history, setHistory] = useState(false);   // past chats, from the server (nothing is stored in public mode)
  const scroller = useRef<HTMLDivElement>(null);
  const ta = useRef<HTMLTextAreaElement>(null);
  // The conversation folds up so the brain shows; asking something opens it again. Remembered per browser.
  const [open, setOpen] = useState(() => { try { return localStorage.getItem("kbos.chatOpen") !== "0"; } catch { return true; } });
  const remember = (v: boolean) => { try { localStorage.setItem("kbos.chatOpen", v ? "1" : "0"); } catch { /* private mode */ } };
  // the chat history unfolds and folds away on a soft spring (lib/motion.ts) instead of popping in and out
  const toggle = (v: boolean) => {
    remember(v);
    if (v || !scroller.current) { setOpen(v); return; }
    fold(scroller.current).then(() => setOpen(false));
  };
  const wasOpen = useRef(open);
  useLayoutEffect(() => {
    if (open && !wasOpen.current && scroller.current) unfold(scroller.current);
    wasOpen.current = open;
  }, [open]);

  useEffect(() => { if (busy) toggle(true); }, [busy]);
  useEffect(() => {
    scroller.current?.scrollTo({ top: scroller.current.scrollHeight, behavior: "smooth" });
  }, [messages, open]);
  const asked = messages.filter((m) => m.role === "user").length;

  const send = (q?: string) => {
    const v = (q ?? text).trim();
    if (!v || busy) return;
    setText("");
    ask(v);
  };

  return (
    <div className="ask-layer">
      {messages.length > 0 && (
        <button className={`glass chat-fold ${open ? "open" : ""}`} onClick={() => toggle(!open)} aria-expanded={open}
          title={open ? "Fold the chat away to see the brain" : "Show the chat"}>
          <ChevronDown size={14} className="chat-fold-icon" />
          {open ? "Hide chat" : `Show chat · ${asked} question${asked === 1 ? "" : "s"}`}
          {busy && !open && <Loader2 size={13} className="spin" />}
        </button>
      )}
      {messages.length > 0 && open && (
        <div className="glass conversation" ref={scroller}>
          <div className="chat-inner">
            {messages.map((m, i) =>
              m.role === "user" ? <div key={m.id} className="msg-user fade">{m.content}</div> : <Answer key={m.id} m={m} question={messages[i - 1]?.content || ""} />,
            )}
          </div>
        </div>
      )}
      <div className="composer-wrap">
        {messages.length === 0 && (
          <div className="feed-hint fade">
            <div className="feed-hint-title">Ask me anything</div>
            <div className="feed-hint-sub">I recall what I know about you, search your notes{config?.web_search ? ", fall back to the web" : ""}, and answer with sources.</div>
            <div className="suggestions">
              {(config?.brand?.examples?.length ? config.brand.examples : SUGGESTIONS).map((s) => (
                <button key={s} className="suggestion" onClick={() => send(s)}>{s}</button>
              ))}
            </div>
          </div>
        )}
        <ContinueBanner />
        {history && <ChatHistory onClose={() => setHistory(false)} onOpened={() => toggle(true)} />}
        <div className="glass composer">
          <textarea
            ref={ta}
            rows={1}
            value={text}
            placeholder="Ask me anything, or tell me something to remember"
            onChange={(e) => {
              setText(e.target.value);
              e.target.style.height = "auto";
              e.target.style.height = Math.min(e.target.scrollHeight, 220) + "px";
            }}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                send();
              }
            }}
          />
          <div className="composer-tools">
            <ModelPicker />
            {config?.web_search && (
              <button className={`pill ${useWeb ? "on" : ""}`} onClick={() => set({ useWeb: !useWeb })} title="Fall back to web search when notes don't cover it">
                <Globe size={13} /> Web
              </button>
            )}
            {config?.mode !== "public" && (
              <button className={`pill ${history ? "on" : ""}`} onClick={() => setHistory(!history)} aria-expanded={history}
                title="Past chats: reopen or delete one"><History size={13} /> History</button>
            )}
            {messages.length > 0 && (
              <button className="pill" onClick={newChat} title="New chat"><Plus size={13} /> New</button>
            )}
            <span className="spacer" />
            {busy ? (
              <button className="btn btn-icon" onClick={stop} aria-label="Stop"><Square size={15} /></button>
            ) : (
              <button className="btn btn-primary btn-icon" onClick={() => send()} disabled={!text.trim()} aria-label="Send"><ArrowUp size={18} /></button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

function Answer({ m, question }: { m: ChatMessage; question: string }) {
  const [hl, setHl] = useState<string | null>(null);
  const streaming = m.status === "streaming";
  const cite = (id: string) => {
    setHl(id);
    document.getElementById(`src-${id}`)?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  };
  const elapsed = m.finishedAt && m.startedAt ? m.finishedAt - m.startedAt : null;
  const saved = (m.memory || []).filter((d) => d.action === "accept" || d.action === "propose" || d.action === "conflict");
  const chat = m.mode === "chat";            // small talk: a plain reply, no steps or sources panel
  const ask = useChat((s) => s.ask);
  const busy = useChat((s) => s.busy);
  return (
    <div className="msg-ai fade">
      <div className="msg-ai-head">
        <span className="ai-avatar">K</span>
        <b style={{ color: "var(--text)" }}>KBOS</b>
        {m.usage && <span>· {m.usage.provider} / {m.usage.model}</span>}
        {m.usedWeb && <span className="badge"><Globe size={11} /> web</span>}
      </div>

      {!chat && (m.steps?.length || 0) > 0 && (
        <details className="thinking" open={streaming}>
          <summary>
            {streaming ? <Loader2 size={14} className="spin" /> : <Sparkles size={14} />}
            {streaming ? m.steps![m.steps!.length - 1].message : `Worked through ${m.steps!.length} steps${elapsed ? ` in ${ms(elapsed)}` : ""}`}
          </summary>
          <ol>{m.steps!.map((s, i) => <li key={i}>{s.message}</li>)}</ol>
        </details>
      )}

      {(m.sources?.length || 0) > 0 && <SourceCards items={m.sources!} highlight={hl} onSelect={setHl} />}

      {m.content ? <Markdown text={m.content} onCite={cite} streaming={streaming} /> : streaming ? <div className="muted small">…</div> : null}

      {m.status === "error" && <div className="error-box"><AlertCircle size={14} /> {m.error}</div>}
      {m.status === "interrupted" && <div className="note-box">This answer was interrupted.</div>}

      {m.status === "done" && m.mode === "learn" && (
        <div className="row small muted answer-mode">
          <span>General knowledge, not from your notes.</span>
          <button className="btn btn-sm btn-ghost" disabled={busy} onClick={() => ask(question, "always")}>Search my notes</button>
        </div>
      )}
      {m.status === "done" && !chat && (
        <div className="row small muted">
          {saved.map((d, i) => (
            <span key={i} className={`badge ${d.action === "accept" ? "badge-ok" : "badge-warn"}`} title={d.reason}>
              <Brain size={11} /> {d.action === "accept" ? "Remembered" : d.action === "propose" ? "Suggest remembering" : "Conflicts with a memory"}: {d.content.slice(0, 48)}
            </span>
          ))}
          {m.usage && <span>{ms(m.usage.latency_ms)} · {m.usage.tokens_in + m.usage.tokens_out} tokens · {usd(m.usage.cost_usd)}</span>}
          {m.citations && m.citations.length > 0 && <span><CheckCircle2 size={12} style={{ verticalAlign: -2 }} /> {m.citations.length} cited</span>}
          <span className="spacer" />
          <ExportMenu title={question.slice(0, 80) || "KBOS answer"} markdown={m.content} sources={m.sources} />
          {m.status === "done" && m.content && <SaveToWiki question={question} answer={m.content} citations={m.citations || []} />}
          {m.status === "done" && m.content && <SaveSnapshot question={question} m={m} />}
        </div>
      )}
      {m.status === "done" && m.memoryAbstained && (
        <div className="small muted"><Brain size={11} style={{ verticalAlign: -1 }} /> Memory: nothing reliable for this, so none was used.</div>
      )}
      {m.status === "done" && (m.missing?.length || 0) > 0 && (
        <div className="small muted">Not in the passages found: {m.missing!.join(", ")}</div>
      )}
      {m.status === "done" && (m.excluded?.length || 0) > 0 && (
        <div className="small muted"><Brain size={11} style={{ verticalAlign: -1 }} /> Left out: {leftOut(m.excluded!)}</div>
      )}
      {m.status === "done" && !chat && m.provenance && <HowMade p={m.provenance} />}
      {m.status === "done" && m.answerId && <AnswerFeedback message={m} />}
    </div>
  );
}

const LEFT_OUT: Record<string, string> = {
  superseded: "replaced (ask about the past to see it)", expired: "past its end date", not_yet: "not in force yet",
  scope: "another project or client", exception: "a lesson's exception", not_applicable: "a lesson that doesn't apply",
};

/** Why matching memories and lessons weren't used (M32): "2 replaced (ask about the past to see it)". */
function leftOut(items: { reason: string }[]) {
  const n: Record<string, number> = {};
  items.forEach((x) => { n[x.reason] = (n[x.reason] || 0) + 1; });
  return Object.entries(n).map(([r, c]) => `${c} ${LEFT_OUT[r] || r}`).join(" · ");
}

/** 👍 / 👎 / "Correct it": KBOS learns from how the answer turned out (memory/episodic/feedback.py). A correction is
 *  saved as your words, and KBOS says which part went wrong. */
function AnswerFeedback({ message }: { message: ChatMessage }) {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<any>(null);
  const send = async (verdict: "good" | "bad", correction?: string) => {
    setBusy(true);
    try {
      const r = await api<any>(`/api/answers/${message.answerId}/feedback`, { body: { verdict, correction: correction || null } });
      useChat.setState((s) => ({ messages: s.messages.map((x) => (x.id === message.id ? { ...x, feedback: verdict } : x)) }));
      setResult(r); setOpen(false);
      toast(verdict === "good" ? "Thanks: the memories it used were marked as helpful." : "Recorded. KBOS won't repeat this without learning from it.", "ok");
    } catch (e: any) { toast(e.message, "bad"); } finally { setBusy(false); }
  };
  if (message.feedback || result) {
    return (
      <div className="small muted answer-feedback">
        {message.feedback === "good" || result?.episode?.outcome === "good" ? "👍 You said this was right." : "👎 You said this was wrong."}
        {result?.attribution && <> What went wrong: <b>{result.attribution.replace(/_/g, " ")}</b>. {result.fix}</>}
        {result?.lessons_proposed?.length > 0 && <> A lesson is waiting for your review on Today.</>}
      </div>
    );
  }
  return (
    <div className="answer-feedback">
      <div className="row small">
        <span className="muted">Was this right?</span>
        <button className="btn btn-ghost btn-sm" disabled={busy} onClick={() => send("good")} aria-label="Yes, this answer was right">👍</button>
        <button className="btn btn-ghost btn-sm" disabled={busy} onClick={() => send("bad")} aria-label="No, this answer was wrong">👎</button>
        <button className="btn btn-ghost btn-sm" disabled={busy} onClick={() => setOpen(!open)}>Correct it</button>
      </div>
      {open && (
        <div className="row">
          <textarea className="input" rows={2} value={text} onChange={(e) => setText(e.target.value)}
            placeholder="What's actually true? KBOS saves this as your words." aria-label="Your correction" />
          <button className="btn btn-sm btn-primary" disabled={busy || text.trim().length < 3} onClick={() => send("bad", text.trim())}>Send</button>
        </div>
      )}
    </div>
  );
}

/** File a good answer back into the wiki so explorations compound instead of disappearing into chat history. */
function SaveToWiki({ question, answer, citations }: { question: string; answer: string; citations: any[] }) {
  const [state, setState] = useState<"idle" | "busy" | "done">("idle");
  const openItem = useBrainUI((s) => s.openItem);
  return (
    <button className="btn btn-ghost btn-sm" disabled={state !== "idle"} title="Keep this answer as a wiki page"
      onClick={async () => {
        setState("busy");
        try {
          const p = await api<any>("/api/wiki/answer", { body: { question, answer, citations } });
          setState("done");
          toast(`Saved to the wiki: ${p.title}`, "ok");
          openItem({ wiki: p.slug });
        } catch (e: any) { setState("idle"); toast(e.message, "bad"); }
      }}>
      {state === "done" ? "Saved to wiki" : state === "busy" ? "Saving…" : "Save to wiki"}
    </button>
  );
}
