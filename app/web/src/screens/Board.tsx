import { useEffect, useState } from "react";
import { Bot, CheckCircle2, CircleUserRound, Copy, Inbox, Loader2, Mail, MessageSquare, PauseCircle, Play, Plus, Send, Share2, UserPlus } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import { ago } from "../lib/format";
import type { BoardCard, BoardData, BoardPerson } from "../lib/types";
import { useResearch } from "../store/research";
import { Modal, toast } from "../components/ui";

const LANES: { key: BoardCard["status"]; title: string; icon: any; hint: string }[] = [
  { key: "inbox", title: "Inbox", icon: Inbox, hint: "everything lands here first" },
  { key: "next", title: "Next", icon: Play, hint: "committed: agent-ready cards start here" },
  { key: "doing", title: "Doing", icon: Loader2, hint: "a person or an agent is on it" },
  { key: "waiting", title: "Waiting", icon: PauseCircle, hint: "blocked on someone" },
  { key: "done", title: "Done", icon: CheckCircle2, hint: "kept for context" },
];
const AGENT_READY = "agent-ready";

function Who({ name, kind }: { name?: string | null; kind?: string | null }) {
  if (!name) return null;
  const Icon = kind === "agent" ? Bot : CircleUserRound;
  return <span className={`badge ${kind === "agent" ? "badge-accent" : ""}`}><Icon size={11} /> {name}</span>;
}

function Labels({ labels }: { labels: string[] }) {
  return <>{labels.map((l) => <span key={l} className={`badge ${l === AGENT_READY ? "badge-ok" : l.startsWith("waiting") ? "badge-warn" : ""}`}>{l}</span>)}</>;
}

export function Board() {
  const [data, setData] = useState<BoardData | null>(null);
  const [title, setTitle] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const [drag, setDrag] = useState<string | null>(null);
  const [addingPerson, setAddingPerson] = useState(false);

  const load = () => api<BoardData>("/api/board").then(setData).catch((e) => toast(e.message, "bad"));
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
          <p>One list for you, your people and your agents. Tag a card <b>agent-ready</b> and move it to <b>Next</b>: an agent picks it up,
            checks its own work and hands it back. Comment on a finished card to have it revised.</p>
        </div>
        <div className="row">
          {data && data.waiting_on_you > 0 && <span className="badge badge-warn">{data.waiting_on_you} waiting on you</span>}
          <button className="btn btn-sm" onClick={() => setAddingPerson(true)}><UserPlus size={14} /> Person</button>
        </div>
      </div>
      {data === null ? (
        <div className="muted"><Loader2 size={14} className="spin" /> Loading…</div>
      ) : (
        <div className="board" style={{ gridTemplateColumns: "repeat(5, minmax(220px, 1fr))", overflowX: "auto" }}>
          {LANES.map((lane) => {
            const cards = data.cards.filter((c) => c.status === lane.key);
            return (
              <div key={lane.key} className="lane" onDragOver={(e) => e.preventDefault()}
                onDrop={() => { if (drag) move(drag, lane.key); setDrag(null); }}>
                <div className="lane-head" title={lane.hint}><lane.icon size={15} /> {lane.title} <span className="badge">{cards.length}</span></div>
                {lane.key === "inbox" && (
                  <div className="row" style={{ flexWrap: "nowrap" }}>
                    <input className="input" style={{ height: 32 }} placeholder="Capture a task…" value={title}
                      onChange={(e) => setTitle(e.target.value)} onKeyDown={(e) => e.key === "Enter" && add()} />
                    <button className="btn btn-sm btn-primary" onClick={add} disabled={!title.trim()} aria-label="Add"><Plus size={14} /></button>
                  </div>
                )}
                {cards.map((c) => (
                  <div key={c.id} className={`worker ${c.labels.some((l) => l.startsWith("waiting-on")) ? "waiting" : ""}`} draggable
                    onDragStart={() => setDrag(c.id)} onClick={() => setOpen(c.id)} style={{ cursor: "pointer" }}>
                    <div style={{ fontWeight: 600, fontSize: 13.5 }}>{c.title}</div>
                    <div className="row" style={{ gap: 4 }}>
                      <Who name={c.assignee} kind={c.assignee_kind} />
                      <Labels labels={c.labels} />
                    </div>
                    <div className="row small muted">
                      <span>{ago(c.updated_at)}</span>
                      {c.run_status && <span className="badge">run {c.run_status}</span>}
                      <span className="spacer" />
                      {c.comment_count > 0 && <span><MessageSquare size={11} /> {c.comment_count}</span>}
                    </div>
                  </div>
                ))}
              </div>
            );
          })}
        </div>
      )}
      {open && data && <CardDrawer id={open} people={data.people} onClose={() => { setOpen(null); load(); }} />}
      {addingPerson && <AddPerson onClose={() => { setAddingPerson(false); load(); }} />}
    </div>
  );
}

function CardDrawer({ id, people, onClose }: { id: string; people: BoardPerson[]; onClose: () => void }) {
  const [c, setC] = useState<BoardCard | null>(null);
  const [comment, setComment] = useState("");
  const [edit, setEdit] = useState({ brief: "", done_when: "" });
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
    await api(`/api/board/cards/${id}${path}`, { method, body }).then(setC).catch((e) => toast(e.message, "bad"));
  };
  const share = async (how: "copy" | "mail" | "wa") => {
    const s = await api<{ text: string; to: string | null; contact: string }>(`/api/board/cards/${id}/share`);
    if (how === "copy") { await navigator.clipboard.writeText(s.text); toast("Copied: send it yourself"); return; }
    const enc = encodeURIComponent(s.text);
    window.open(how === "mail" ? `mailto:${s.contact.includes("@") ? s.contact : ""}?subject=${encodeURIComponent(c?.title || "")}&body=${enc}`
      : `https://wa.me/${s.contact.replace(/\D/g, "")}?text=${enc}`, "_blank", "noopener");
  };
  if (!c) return <Modal title="Card" onClose={onClose}><div className="muted"><Loader2 size={14} className="spin" /> Loading…</div></Modal>;
  const ready = c.labels.includes(AGENT_READY);
  const assignee = people.find((p) => p.id === c.assignee_id);

  return (
    <Modal title={c.title} onClose={onClose} wide>
      <div className="col" style={{ gap: 12 }}>
        <div className="row" style={{ gap: 8 }}>
          <select className="input" style={{ height: 32, width: "auto" }} value={c.status} onChange={(e) => call("/move", { status: e.target.value })}>
            {LANES.map((l) => <option key={l.key} value={l.key}>{l.title}</option>)}
          </select>
          <select className="input" style={{ height: 32, width: "auto" }} value={c.assignee_id || ""} onChange={(e) => call("/assign", { assignee: e.target.value || null })}>
            <option value="">Unassigned</option>
            {people.map((p) => <option key={p.id} value={p.id}>{p.kind === "agent" ? "🤖 " : ""}{p.name}</option>)}
          </select>
          <label className="row small" style={{ gap: 6 }}>
            <input type="checkbox" checked={ready} onChange={() => call("/labels", ready ? { remove: [AGENT_READY] } : { add: [AGENT_READY] })} />
            agent-ready
          </label>
          <Labels labels={c.labels.filter((l) => l !== AGENT_READY)} />
          <span className="spacer" />
          {c.run_id && !c.run_id.startsWith("pending") && (
            <button className="btn btn-sm btn-ghost" onClick={() => { select({ kind: "run", id: c.run_id! }); watch(c.run_id!); nav("/research"); }}>Open run</button>
          )}
          <button className="btn btn-sm btn-ghost" onClick={() => share("copy")} title="Copy the brief to send"><Copy size={13} /></button>
          <button className="btn btn-sm btn-ghost" onClick={() => share("mail")} title="Email it"><Mail size={13} /></button>
          {assignee?.kind === "human" && <button className="btn btn-sm btn-ghost" onClick={() => share("wa")} title="WhatsApp it"><Share2 size={13} /></button>}
        </div>
        {ready && !assignee && <div className="small muted">No agent assigned: the default agent works it when it moves to Next.</div>}
        <div className="col" style={{ gap: 6 }}>
          <span className="small muted">Brief (what and why; bullets = questions; a "Constraints:" line, then bullets)</span>
          <textarea className="input" rows={5} value={edit.brief} onChange={(e) => setEdit({ ...edit, brief: e.target.value })} />
          <span className="small muted">Done when (testable: an agent needs it)</span>
          <input className="input" value={edit.done_when} onChange={(e) => setEdit({ ...edit, done_when: e.target.value })} />
          {(edit.brief !== c.brief || edit.done_when !== c.done_when) && (
            <div><button className="btn btn-sm btn-primary" onClick={() => call("", edit, "PATCH")}>Save</button></div>
          )}
        </div>
        <div className="col" style={{ gap: 8 }}>
          {c.comments?.map((m) => (
            <div key={m.id} className={`small ${m.kind === "comment" || m.kind === "result" ? "" : "muted"}`} style={{ whiteSpace: "pre-wrap" }}>
              <b>{m.author || "kbos"}</b> <span className="muted">· {ago(m.created_at)}{m.kind === "result" ? " · result" : ""}</span>
              <div>{m.body}</div>
            </div>
          ))}
        </div>
        <div className="row" style={{ flexWrap: "nowrap" }}>
          <input className="input" placeholder={c.run_status === "done" ? "Comment: what to change (revises the report)" : "Comment…"} value={comment}
            onChange={(e) => setComment(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && comment.trim()) { call("/comments", { body: comment }); setComment(""); } }} />
          <button className="btn btn-sm btn-primary" disabled={!comment.trim()} onClick={() => { call("/comments", { body: comment }); setComment(""); }}><Send size={13} /></button>
        </div>
      </div>
    </Modal>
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
      {token ? (
        <div className="col" style={{ gap: 8 }}>
          <div className="small">Board token for <b>{p.name}</b>. It is shown once and opens the board only, nothing else in KBOS.</div>
          <code style={{ wordBreak: "break-all" }}>{token}</code>
          <div className="row"><button className="btn btn-sm" onClick={() => navigator.clipboard.writeText(token)}><Copy size={13} /> Copy</button>
            <button className="btn btn-sm btn-primary" onClick={onClose}>Done</button></div>
        </div>
      ) : (
        <div className="col" style={{ gap: 8 }}>
          <input className="input" placeholder="Name" value={p.name} onChange={(e) => setP({ ...p, name: e.target.value })} autoFocus />
          <select className="input" value={p.kind} onChange={(e) => setP({ ...p, kind: e.target.value })}>
            <option value="human">Person</option><option value="agent">Agent</option>
          </select>
          {p.kind === "agent" ? (
            <input className="input" placeholder="KBOS persona (empty = an external AI over MCP, e.g. Claude Code)" value={p.persona} onChange={(e) => setP({ ...p, persona: e.target.value })} />
          ) : (
            <>
              <input className="input" placeholder="Email or phone for share links (optional, stays local)" value={p.contact} onChange={(e) => setP({ ...p, contact: e.target.value })} />
              <select className="input" value={p.role} onChange={(e) => setP({ ...p, role: e.target.value })}>
                <option value="member">Member: can add and work their own cards</option><option value="viewer">Viewer: read only</option>
              </select>
            </>
          )}
          <div className="row">
            <button className="btn btn-sm btn-primary" disabled={!p.name.trim()} onClick={() => save(false)}>Add</button>
            {p.kind === "human" && <button className="btn btn-sm" disabled={!p.name.trim()} onClick={() => save(true)}>Add + board token</button>}
          </div>
        </div>
      )}
    </Modal>
  );
}
