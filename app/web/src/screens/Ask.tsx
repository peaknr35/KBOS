import { useEffect, useRef, useState } from "react";
import { ArrowUp, Brain, Globe, Loader2, Plus, Square, Sparkles, CheckCircle2, AlertCircle } from "lucide-react";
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
  const scroller = useRef<HTMLDivElement>(null);
  const ta = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    scroller.current?.scrollTo({ top: scroller.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  const send = (q?: string) => {
    const v = (q ?? text).trim();
    if (!v || busy) return;
    setText("");
    ask(v);
  };

  return (
    <div className="ask-layer">
      {messages.length > 0 && (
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
            <div className="feed-hint-title">FEED THE BRAIN</div>
            <div className="feed-hint-sub">Ask anything — it recalls what it knows about you, searches your notes{config?.web_search ? ", falls back to the web" : ""}, and answers with sources. Watch it think.</div>
            <div className="suggestions">
              {SUGGESTIONS.map((s) => (
                <button key={s} className="suggestion" onClick={() => send(s)}>{s}</button>
              ))}
            </div>
          </div>
        )}
        <div className="glass composer">
          <textarea
            ref={ta}
            rows={1}
            value={text}
            placeholder="Feed the brain… ask anything about your knowledge"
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
  return (
    <div className="msg-ai fade">
      <div className="msg-ai-head">
        <span className="ai-avatar">K</span>
        <b style={{ color: "var(--text)" }}>KBOS</b>
        {m.usage && <span>· {m.usage.provider} / {m.usage.model}</span>}
        {m.usedWeb && <span className="badge"><Globe size={11} /> web</span>}
      </div>

      {(m.steps?.length || 0) > 0 && (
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

      {m.status === "done" && (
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
