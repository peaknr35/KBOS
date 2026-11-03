import { useEffect, useLayoutEffect, useRef, useState, type CSSProperties } from "react";
import { createLayout, type AutoLayout } from "animejs";
import { MOTION, reducedMotion, useListIn } from "../lib/motion";
import { BookOpenText, Bot, Brain, ChevronDown, Copy, ExternalLink, FileText, FlaskConical, FolderKanban, Loader2, Mail, MessageSquare, Play, Plus, Scale, Send, Share2, Sparkles, UserPlus } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import { ago } from "../lib/format";
import type { BoardCard, BoardContext, BoardData, BoardPerson } from "../lib/types";
import { useResearch } from "../store/research";
import { Modal, toast, pressable } from "../components/ui";
import { useSettings } from "../store/settings";

type Status = BoardCard["status"];
const LANES: { key: Status; title: string; color: string; hint: string }[] = [
  { key: "inbox", title: "Inbox", color: "#6f7c92", hint: "everything lands here first" },
  { key: "next", title: "Next", color: "#00e5ff", hint: "committed: agent-ready cards start here" },
  { key: "doing", title: "Doing", color: "#a78bfa", hint: "a person or an agent is on it" },
  { key: "waiting", title: "Waiting", color: "#fbbf24", hint: "blocked on someone" },
  { key: "done", title: "Done", color: "#34d399", hint: "kept for context" },
];
const lane = (s: string) => LANES.find((l) => l.key === s) || LANES[0];
const st = (s: string) => ({ "--st": lane(s).color }) as CSSProperties;
const AGENT_READY = "agent-ready";

function Avatar({ name, kind }: { name?: string | null; kind?: string | null }) {
  if (!name) return <span className="kb-avatar kbos"><Sparkles size={11} /></span>;
  return kind === "agent" ? <span className="kb-avatar agent"><Bot size={12} /></span>
    : <span className="kb-avatar">{name.slice(0, 1).toUpperCase()}</span>;
}

function Tags({ labels }: { labels: string[] }) {
  return <>{labels.map((l) => <span key={l} className={`kb-tag ${l === AGENT_READY ? "ready" : l.startsWith("waiting") ? "wait" : ""}`}>{l}</span>)}</>;
}

export function Board() {
  const [data, setData] = useState<BoardData | null>(null);
  const [title, setTitle] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const [drag, setDrag] = useState<string | null>(null);
  const [over, setOver] = useState<string | null>(null);
  const [addingPerson, setAddingPerson] = useState(false);

  // Cards glide to where they now belong (same card id = same element, even across columns): anime.js layout (FLIP)
  const boardRef = useRef<HTMLDivElement>(null);
  const layout = useRef<AutoLayout | null>(null);
  const load = () => api<BoardData>("/api/board").then((d) => {
    if (layout.current && !reducedMotion()) layout.current.record();
    setData(d);
  }).catch((e) => toast(e.message, "bad"));
  useEffect(() => {
    if (!boardRef.current || layout.current) return;
    layout.current = createLayout(boardRef.current, { children: ".kb-card", duration: MOTION.slow, ease: MOTION.settle });
    return () => { layout.current?.revert(); layout.current = null; };
  }, [data === null]); // eslint-disable-line react-hooks/exhaustive-deps
  useLayoutEffect(() => { if (layout.current && !reducedMotion()) layout.current.animate(); }, [data]);
  useListIn(boardRef, ".kb-card", [data]);
  useEffect(() => {
    load();
    const t = setInterval(load, 3000);
    return () => clearInterval(t);
  }, []);

  const add = async () => {
    if (!title.trim()) return;
    await api("/api/board/cards", { body: { title } }).catch((e) => toast(e.message, "bad"));
    setTitle("");
    load();
  };
  const move = async (id: string, status: string) => {
    await api(`/api/board/cards/${id}/move`, { body: { status } }).catch((e) => toast(e.message, "bad"));
    load();
  };

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Board</h1>
          <p>One list for you, your people and your agents. Tag a card <b>agent-ready</b> and move it to <b>Next</b>: a title is enough. KBOS drafts
            the questions, limits and Done when from your notes, an agent works it, checks its own work and hands it back. Comment on a finished card to have it revised.</p>
        </div>
        <div className="row">
          {data && data.waiting_on_you > 0 && <span className="badge badge-warn">{data.waiting_on_you} waiting on you</span>}
          <button className="btn btn-sm" onClick={() => setAddingPerson(true)}><UserPlus size={14} /> Person</button>
        </div>
      </div>
      {data === null ? (
        <div className="muted"><Loader2 size={14} className="spin" /> Loading…</div>
      ) : (
        <div className="kb-board" ref={boardRef}>
          {LANES.map((l) => {
            const cards = data.cards.filter((c) => c.status === l.key);
            return (
              <div key={l.key} className={`kb-lane ${over === l.key ? "drop" : ""}`} style={st(l.key)}
                onDragOver={(e) => { e.preventDefault(); setOver(l.key); }} onDragLeave={() => setOver(null)}
                onDrop={() => { if (drag) move(drag, l.key); setDrag(null); setOver(null); }}>
                <div className="kb-lane-head" title={l.hint}><span className="dot" /> {l.title} <span className="count">{cards.length}</span></div>
                {l.key === "inbox" && (
                  <div className="kb-quick">
                    <input className="input" placeholder="Capture a task…" value={title}
                      onChange={(e) => setTitle(e.target.value)} onKeyDown={(e) => e.key === "Enter" && add()} />
                    <button className="btn btn-sm btn-primary" style={{ height: 34 }} onClick={add} disabled={!title.trim()} aria-label="Add"><Plus size={15} /></button>
                  </div>
                )}
                {cards.map((c) => (
                  <div key={c.id} data-layout-id={c.id} className={`kb-card ${c.labels.some((x) => x.startsWith("waiting-on")) ? "needs-you" : ""}`} style={st(c.status)}
                    draggable onDragStart={() => setDrag(c.id)} {...pressable(() => setOpen(c.id))}>
                    <div className="kb-card-title">{c.title}</div>
                    {(c.assignee || c.labels.length > 0) && (
                      <div className="kb-meta">
                        {c.assignee && <span className="kb-chip"><Avatar name={c.assignee} kind={c.assignee_kind} /> {c.assignee}</span>}
                        <Tags labels={c.labels} />
                      </div>
                    )}
                    <div className="kb-meta">
                      <span>{ago(c.updated_at)}</span>
                      {c.deliverable && c.deliverable !== "report" && <span className="kb-tag">{c.deliverable}</span>}
                      {c.run_status && <span className="kb-tag">run · {c.run_status.replace("_", " ")}</span>}
                      {c.complexity != null && <span className={`kb-tag ${c.complexity > 7 ? "wait" : ""}`} title="Complexity 1-10 from the spec's task list; above 7 should be split">{c.complexity}/10</span>}
                      {c.status !== "done" && (() => {
                        const open = (c.depends_on || []).map((id) => data.cards.find((x) => x.id === id)).filter((x) => x && x.status !== "done");
                        return open.length > 0 && <span className="kb-tag wait" title={"Waits on: " + open.map((x) => x!.title).join(" · ")}>waits on {open.length}</span>;
                      })()}
                      <span className="grow" />
                      {c.comment_count > 0 && <span className="row" style={{ gap: 3 }}><MessageSquare size={11} /> {c.comment_count}</span>}
                    </div>
                  </div>
                ))}
              </div>
            );
          })}
        </div>
      )}
      {open && data && <CardDrawer id={open} data={data} onOpen={setOpen} onClose={() => { setOpen(null); load(); }} />}
      {addingPerson && <AddPerson onClose={() => { setAddingPerson(false); load(); }} />}
    </div>
  );
}

const DELIVER: Record<string, string> = {
  report: "Report", brief: "Short brief", table: "Table", presentation: "Presentation", decision: "Decision (drafts a record)", recap: "Meeting recap",
};

function CardDrawer({ id, data, onOpen, onClose }: { id: string; data: BoardData; onOpen: (id: string) => void; onClose: () => void }) {
  const people: BoardPerson[] = data.people;
  const addons = useSettings((st) => st.config?.addons);
  const waOn = !!addons && (addons.includes("whatsapp") || addons.includes("all"));   // Slim Core (M68)
  const [c, setC] = useState<BoardCard | null>(null);
  const [comment, setComment] = useState("");
  const [edit, setEdit] = useState({ brief: "", done_when: "" });
  const [tab, setTab] = useState<"activity" | "context">("activity");
  const [ctx, setCtx] = useState<BoardContext | null>(null);
  useEffect(() => {
    if (tab === "context" && !ctx) api<BoardContext>(`/api/board/cards/${id}/context`).then(setCtx).catch((e) => toast(e.message, "bad"));
  }, [tab, id]); // eslint-disable-line
  const nav = useNavigate();
  const { select, watch } = useResearch();

  const load = () => api<BoardCard>(`/api/board/cards/${id}`).then((x) => { setC(x); setEdit({ brief: x.brief, done_when: x.done_when }); })
    .catch((e) => toast(e.message, "bad"));
  useEffect(() => {
    load();
    const t = setInterval(() => api<BoardCard>(`/api/board/cards/${id}`).then(setC).catch(() => {}), 3000);
    return () => clearInterval(t);
  }, [id]); // eslint-disable-line
  const call = async (path: string, body: any, method = "POST") => {
    await api<BoardCard>(`/api/board/cards/${id}${path}`, { method, body }).then(setC).catch((e) => toast(e.message, "bad"));
  };
  const send = () => { if (comment.trim()) { call("/comments", { body: comment }); setComment(""); } };
  const [drafting, setDrafting] = useState(false);
  const draft = async () => {
    setDrafting(true);
    try {
      const x = await api<BoardCard & { drafted: string[] }>(`/api/board/cards/${id}/draft`, { method: "POST" });
      setC(x); setEdit({ brief: x.brief, done_when: x.done_when });
      toast(x.drafted.length ? `Drafted ${x.drafted.join(", ")}` : "Nothing missing: it's ready");
    } catch (e: any) { toast(e.message, "bad"); }
    setDrafting(false);
  };
  const go = () => call("/move", { status: "next" });
  const share = async (how: "copy" | "mail" | "wa") => {
    const s = await api<{ text: string; to: string | null; contact: string }>(`/api/board/cards/${id}/share`);
    if (how === "copy") { await navigator.clipboard.writeText(s.text); toast("Copied: send it yourself"); return; }
    const enc = encodeURIComponent(s.text);
    window.open(how === "mail" ? `mailto:${s.contact.includes("@") ? s.contact : ""}?subject=${encodeURIComponent(c?.title || "")}&body=${enc}`
      : `https://wa.me/${s.contact.replace(/\D/g, "")}?text=${enc}`, "_blank", "noopener");
  };
  if (!c) return <Modal title="Card" onClose={onClose}><div className="modal-body muted"><Loader2 size={14} className="spin" /> Loading…</div></Modal>;
  const ready = c.labels.includes(AGENT_READY);
  const assignee = people.find((p) => p.id === c.assignee_id);
  const dirty = edit.brief !== c.brief || edit.done_when !== c.done_when;
  const runLink = c.run_id && !c.run_id.startsWith("pending");

  return (
    <Modal title={c.title} onClose={onClose} wide>
      <div className="kb-toolbar">
        <label className="kb-pill" style={st(c.status)} title="Move">
          <span className="dot" /> {lane(c.status).title} <ChevronDown size={13} className="kb-caret" />
          <select value={c.status} onChange={(e) => call("/move", { status: e.target.value })} aria-label="Status">
            {LANES.map((l) => <option key={l.key} value={l.key}>{l.title}</option>)}
          </select>
        </label>
        <label className="kb-pill" title="Assign">
          <Avatar name={assignee?.name || "?"} kind={assignee?.kind} /> {assignee?.name || "Unassigned"} <ChevronDown size={13} className="kb-caret" />
          <select value={c.assignee_id || ""} onChange={(e) => call("/assign", { assignee: e.target.value || null })} aria-label="Assignee">
            <option value="">Unassigned</option>
            <optgroup label="People">{people.filter((p) => p.kind === "human").map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</optgroup>
            <optgroup label="Agents">{people.filter((p) => p.kind === "agent").map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</optgroup>
          </select>
        </label>
        <button className={`kb-pill ${ready ? "on" : ""}`} onClick={() => call("/labels", ready ? { remove: [AGENT_READY] } : { add: [AGENT_READY] })}
          title="Permission for an agent to work this card">
          <Bot size={14} /> {ready ? "Agent-ready" : "Not for agents"}
        </button>
        <Tags labels={c.labels.filter((l) => l !== AGENT_READY)} />
        <span className="spacer" />
        {runLink && <button className="btn btn-sm btn-ghost" onClick={() => { select({ kind: "run", id: c.run_id! }); watch(c.run_id!); nav("/research"); }}>
          <ExternalLink size={13} /> Open run</button>}
        <button className="btn btn-sm btn-ghost btn-icon" onClick={() => share("copy")} title="Copy the brief to send"><Copy size={14} /></button>
        <button className="btn btn-sm btn-ghost btn-icon" onClick={() => share("mail")} title="Email it"><Mail size={14} /></button>
        {assignee?.kind === "human" && waOn && <button className="btn btn-sm btn-ghost btn-icon" onClick={() => share("wa")} title="WhatsApp it"><Share2 size={14} /></button>}
      </div>
      <div className="kb-drawer">
        <div className="kb-pane">
          {ready && !assignee && <div className="kb-hint">No agent assigned: the default agent works it when it moves to Next.</div>}
          <div className="row kb-draft">
            <button className="btn btn-sm" onClick={draft} disabled={drafting || dirty}
              title="Write the questions, limits and Done when from the title and your notes; what you wrote stays">
              {drafting ? <Loader2 size={13} className="spin" /> : <Sparkles size={13} />} Fill in for me
            </button>
            {ready && ["inbox", "waiting"].includes(c.status) && !c.run_id && (
              <button className="btn btn-sm btn-primary" onClick={go} disabled={dirty} title="Anything missing is drafted first">
                <Play size={13} /> Start agent</button>
            )}
            <span className="small muted">Just a title is enough: missing parts are drafted when it starts.</span>
          </div>
          <label className="kb-field">
            <span>Brief</span>
            <small>What and why. Bullets become the questions; a line <code>Constraints:</code> then bullets for the limits.</small>
            <textarea className="input" value={edit.brief} placeholder={"Why this matters…\n- What should the agent find out?\nConstraints:\n- notes only"}
              onChange={(e) => setEdit({ ...edit, brief: e.target.value })} />
          </label>
          <label className="kb-field">
            <span>Done when</span>
            <small>Testable: someone who has never met you could say yes or no.</small>
            <input className="input" value={edit.done_when} placeholder="e.g. the three options are compared in one table, each with a cited source"
              onChange={(e) => setEdit({ ...edit, done_when: e.target.value })} />
          </label>
          {dirty && (
            <div className="row">
              <button className="btn btn-sm btn-primary" onClick={() => call("", edit, "PATCH")}>Save</button>
              <button className="btn btn-sm btn-ghost" onClick={() => setEdit({ brief: c.brief, done_when: c.done_when })}>Discard</button>
              {ready && c.status === "waiting" && <span className="small muted">Then move it to Next again.</span>}
            </div>
          )}
          <div className="kb-field">
            <span>Deliver as</span>
            <small>What the agent hands back. A decision also drafts a decision record you confirm; a recap turns meeting notes into decisions, actions and open questions.</small>
            <div className="kb-chips">
              {data.deliverables.map((d) => (
                <button key={d} className={`kb-choice ${c.deliverable === d ? "on" : ""}`} onClick={() => call("", { deliverable: d }, "PATCH")}>{DELIVER[d] || d}</button>
              ))}
            </div>
          </div>
          <div className="kb-field">
            <span>Check it against</span>
            <small>Rubrics the verifier grades the result with before it comes back (publish-safety holds it for you).</small>
            <div className="kb-chips">
              {data.rubrics.map((r) => {
                const on = c.rubrics.includes(r);
                return <button key={r} className={`kb-choice ${on ? "on" : ""}`}
                  onClick={() => call("", { rubrics: on ? c.rubrics.filter((x) => x !== r) : [...c.rubrics, r] }, "PATCH")}>{r}</button>;
              })}
            </div>
          </div>
          {(c.project || c.origin || c.decision_id || c.memory_id) && (
            <div className="kb-meta">
              {c.project && <span className="kb-tag">project · {c.project}</span>}
              {c.origin && <span className="kb-tag">from {c.origin.split(":")[0]}</span>}
              {c.decision_id && <span className="kb-tag ready">decision {c.decision_id}</span>}
              {c.memory_id && <span className="kb-tag ready">in memory</span>}
            </div>
          )}
        </div>
        <div className="kb-pane">
          <div className="kb-tabs">
            <button className={tab === "activity" ? "on" : ""} onClick={() => setTab("activity")}>Activity</button>
            <button className={tab === "context" ? "on" : ""} onClick={() => setTab("context")}>Context from your brain</button>
          </div>
          {tab === "context" ? (
            <div className="kb-thread">
              {!ctx ? <div className="muted small"><Loader2 size={13} className="spin" /> Looking through your notes, memory, wiki, decisions and runs…</div> : (
                <ContextView ctx={ctx} onCard={onOpen} onRun={(rid) => { select({ kind: "run", id: rid }); watch(rid); nav("/research"); }} />
              )}
            </div>
          ) : (
          <div className="kb-thread">
            {c.comments?.map((m) => m.kind === "status" && !m.body.includes("\n") && m.body.length < 120 ? (
              <div key={m.id} className="kb-event">{m.body} · {ago(m.created_at)}</div>
            ) : (
              <div key={m.id} className={`kb-msg ${m.kind}`}>
                <Avatar name={m.author} kind={m.author_kind} />
                <div className="kb-bubble">
                  <div className="who">{m.author || "kbos"} <small>{m.kind === "result" ? "result · " : m.kind === "system" ? "needs you · " : ""}{ago(m.created_at)}</small></div>
                  {m.body}
                </div>
              </div>
            ))}
          </div>
          )}
          <div className="kb-composer">
            <input className="input" placeholder={c.run_status === "done" ? "What should change? (revises the report)" : c.run_status ? "Reply to the agent…" : "Comment…"}
              value={comment} onChange={(e) => setComment(e.target.value)} onKeyDown={(e) => e.key === "Enter" && send()} />
            <button className="btn btn-primary" style={{ height: 38 }} disabled={!comment.trim()} onClick={send} aria-label="Send"><Send size={14} /></button>
          </div>
        </div>
      </div>
    </Modal>
  );
}

function ContextView({ ctx, onCard, onRun }: { ctx: BoardContext; onCard: (id: string) => void; onRun: (id: string) => void }) {
  const empty = !ctx.notes.length && !ctx.wiki.length && !ctx.memories.length && !ctx.decisions.length && !ctx.cards.length && !ctx.runs.length;
  if (empty) return <div className="muted small">Nothing in your brain matches this card yet. Agents will still search your notes and the web.</div>;
  const Section = ({ icon: Icon, title, children }: { icon: any; title: string; children: any }) => (
    <div className="kb-ctx"><div className="kb-ctx-head"><Icon size={13} /> {title}</div>{children}</div>
  );
  return (
    <>
      {ctx.project && <div className="kb-hint">Project: <b>{ctx.project}</b></div>}
      {ctx.memories.length > 0 && <Section icon={Brain} title="Memories">{ctx.memories.map((m) => (
        <div key={m.id} className="kb-ctx-item"><span className="kb-tag">{m.kind}</span> {m.content}</div>))}</Section>}
      {ctx.decisions.length > 0 && <Section icon={Scale} title="Decisions">{ctx.decisions.map((d) => (
        <div key={d.id} className="kb-ctx-item"><span className={`kb-tag ${d.status === "open" ? "wait" : "ready"}`}>{d.status}</span> <b>{d.title}</b>
          {d.conclusion && <div className="small muted">{d.conclusion}</div>}</div>))}</Section>}
      {ctx.notes.length > 0 && <Section icon={FileText} title="Notes">{ctx.notes.map((n) => (
        <div key={n.document_id} className="kb-ctx-item"><b>{n.title}</b>{n.project && <span className="kb-tag" style={{ marginLeft: 6 }}>{n.project}</span>}
          <div className="small muted">{n.snippet}</div></div>))}</Section>}
      {ctx.wiki.length > 0 && <Section icon={BookOpenText} title="Wiki">{ctx.wiki.map((w) => (
        <div key={w.document_id} className="kb-ctx-item">{w.title}</div>))}</Section>}
      {ctx.cards.length > 0 && <Section icon={FolderKanban} title="Related cards">{ctx.cards.map((x) => (
        <button key={x.id} className="kb-ctx-item kb-link" onClick={() => onCard(x.id)}><span className="kb-tag">{x.status}</span> {x.title}</button>))}</Section>}
      {ctx.runs.length > 0 && <Section icon={FlaskConical} title="Earlier research">{ctx.runs.map((r) => (
        <button key={r.id} className="kb-ctx-item kb-link" onClick={() => onRun(r.id)}>{r.goal.split("\n")[0].replace(/^#\s*/, "")}</button>))}</Section>}
    </>
  );
}

function AddPerson({ onClose }: { onClose: () => void }) {
  const [p, setP] = useState({ name: "", kind: "human", persona: "", contact: "", role: "member" });
  const [token, setToken] = useState<string | null>(null);
  const save = async (withToken: boolean) => {
    try {
      await api("/api/board/people", { body: p });
      if (withToken) setToken((await api<{ token: string }>(`/api/board/people/${encodeURIComponent(p.name)}/token`, { method: "POST" })).token);
      else onClose();
    } catch (e: any) { toast(e.message, "bad"); }
  };
  return (
    <Modal title="Add a person or agent" onClose={onClose}>
      <div className="modal-body">
        {token ? (
          <div className="col" style={{ gap: 10 }}>
            <div className="small">Board token for <b>{p.name}</b>. It is shown once and opens the board only, nothing else in KBOS.</div>
            <code style={{ wordBreak: "break-all" }}>{token}</code>
            <div className="row"><button className="btn btn-sm" onClick={() => navigator.clipboard.writeText(token)}><Copy size={13} /> Copy</button>
              <button className="btn btn-sm btn-primary" onClick={onClose}>Done</button></div>
          </div>
        ) : (
          <div className="col" style={{ gap: 12 }}>
            <label className="kb-field"><span>Name</span>
              <input className="input" value={p.name} onChange={(e) => setP({ ...p, name: e.target.value })} autoFocus /></label>
            <label className="kb-field"><span>Kind</span>
              <select className="input select" value={p.kind} onChange={(e) => setP({ ...p, kind: e.target.value })}>
                <option value="human">Person</option><option value="agent">Agent</option>
              </select></label>
            {p.kind === "agent" ? (
              <label className="kb-field"><span>KBOS persona</span><small>Empty = an external AI over MCP, like Claude Code.</small>
                <input className="input" value={p.persona} onChange={(e) => setP({ ...p, persona: e.target.value })} /></label>
            ) : (
              <>
                <label className="kb-field"><span>Contact</span><small>Email or phone for share links. Optional; stays on this machine.</small>
                  <input className="input" value={p.contact} onChange={(e) => setP({ ...p, contact: e.target.value })} /></label>
                <label className="kb-field"><span>Role</span>
                  <select className="input select" value={p.role} onChange={(e) => setP({ ...p, role: e.target.value })}>
                    <option value="member">Member: adds and works their own cards</option><option value="viewer">Viewer: read only</option>
                  </select></label>
              </>
            )}
            <div className="row">
              <button className="btn btn-sm btn-primary" disabled={!p.name.trim()} onClick={() => save(false)}>Add</button>
              {p.kind === "human" && <button className="btn btn-sm" disabled={!p.name.trim()} onClick={() => save(true)}>Add + board token</button>}
            </div>
          </div>
        )}
      </div>
    </Modal>
  );
}
