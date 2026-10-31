import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { DoorOpen, Loader2, Play, Save, Undo2, Warehouse, X } from "lucide-react";
import { api } from "../lib/api";
import { useResearch } from "../store/research";
import { Empty, StatusBadge, toast } from "../components/ui";

type Room = {
  label: string; role: string; specialist: string; model: string; brief: string; outputs: string[];
  after: string[]; tools: string[]; x: number | null; y: number | null; status?: string;
};
type StationData = { key: string; name: string; source: string; rooms: Room[]; shelf: Record<string, string[]>; run: { id: string; status: string } | null };

const W = 210, H = 118, GAP_X = 270, GAP_Y = 150;
const toolLabel = (t: string) => (t.endsWith("_*") ? `${t.slice(0, -2)} (all)` : t);

/** Lay out rooms that have no saved position: one column per handoff depth. */
function place(rooms: Room[]): Room[] {
  const depth: Record<string, number> = {};
  const d = (r: Room, seen: string[] = []): number => {
    if (depth[r.label] !== undefined) return depth[r.label];
    const ups = r.after.map((a) => rooms.find((x) => x.label === a)).filter((x): x is Room => !!x && !seen.includes(x.label));
    return (depth[r.label] = ups.length ? 1 + Math.max(...ups.map((u) => d(u, [...seen, r.label]))) : 0);
  };
  const row: Record<number, number> = {};
  return rooms.map((r) => {
    const col = d(r);
    const i = (row[col] = (row[col] ?? -1) + 1);
    return r.x != null && r.y != null ? r : { ...r, x: 24 + col * GAP_X, y: 24 + i * GAP_Y };
  });
}

/** The Station: StarNet's idea in KBOS terms. Rooms are a team's seats, hallways are handoffs (`after`), and the tools
 *  you place in a room are that seat's grants (only ever from what its role may use). Saving writes your copy. */
export function Station() {
  const [params, setParams] = useSearchParams();
  const key = params.get("team") || "";
  const [list, setList] = useState<{ key: string; name: string; source: string }[]>([]);
  const [data, setData] = useState<StationData | null>(null);
  const [rooms, setRooms] = useState<Room[]>([]);
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState(false);
  const [picked, setPicked] = useState<string | null>(null);      // a tool chosen on the shelf (tap, then tap a room)
  const [linking, setLinking] = useState<string | null>(null);    // a room whose door was clicked (then click the next room)
  const canvas = useRef<HTMLDivElement>(null);
  const drag = useRef<{ label: string; dx: number; dy: number } | null>(null);
  const nav = useNavigate();
  const { select } = useResearch();

  useEffect(() => {
    api<any[]>("/api/teams").then((t) => {
      setList(t.map((x) => ({ key: x.key, name: x.name, source: x.source })));
      if (!key && t.length) setParams({ team: t[0].key }, { replace: true });
    }).catch((e) => toast(e.message, "bad"));
  }, []);

  const load = (fresh = true) => key && api<StationData>(`/api/teams/${key}/station`).then((s) => {
    setData(s);
    if (fresh) { setRooms(place(s.rooms)); setDirty(false); }
    else setRooms((cur) => cur.map((r) => ({ ...r, status: s.rooms.find((x) => x.label === r.label)?.status })));
  }).catch((e) => toast(e.message, "bad"));
  useEffect(() => { setData(null); setPicked(null); setLinking(null); load(); }, [key]);
  useEffect(() => {                                   // live: rooms light up while the team runs
    if (!data?.run) return;
    const t = setInterval(() => load(false), 4000);
    return () => clearInterval(t);
  }, [data?.run?.id]);

  const edit = (label: string, f: (r: Room) => Room) => { setRooms((rs) => rs.map((r) => (r.label === label ? f(r) : r))); setDirty(true); };
  const grant = (room: Room, tool: string) => {
    if (!(data?.shelf[room.role] || []).includes(tool)) return toast(`A ${room.role} can't use ${toolLabel(tool)}: a room only gets tools its role already has.`, "bad");
    if (!room.tools.includes(tool)) edit(room.label, (r) => ({ ...r, tools: [...r.tools, tool] }));
  };
  const leadsTo = (from: string, to: string, rs = rooms): boolean => {   // would a hallway to→from close a circle?
    const r = rs.find((x) => x.label === from);
    return !!r && (r.after.includes(to) || r.after.some((a) => leadsTo(a, to, rs)));
  };
  const clickRoom = (room: Room) => {
    if (picked) { grant(room, picked); setPicked(null); return; }
    if (linking && linking !== room.label) {
      if (room.after.includes(linking)) toast("That hallway is already there.");
      else if (leadsTo(linking, room.label)) toast("Hallways can't go in a circle.", "bad");
      else edit(room.label, (r) => ({ ...r, after: [...r.after, linking] }));
      setLinking(null);
    }
  };

  const onPointerDown = (e: React.PointerEvent, room: Room) => {
    if ((e.target as HTMLElement).closest("button")) return;
    const box = canvas.current!.getBoundingClientRect();
    drag.current = { label: room.label, dx: e.clientX - box.left - (room.x ?? 0), dy: e.clientY - box.top - (room.y ?? 0) };
    (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
  };
  const onPointerMove = (e: React.PointerEvent) => {
    const g = drag.current;
    if (!g) return;
    const box = canvas.current!.getBoundingClientRect();
    const x = Math.max(0, Math.round(e.clientX - box.left - g.dx)), y = Math.max(0, Math.round(e.clientY - box.top - g.dy));
    edit(g.label, (r) => ({ ...r, x, y }));
  };

  const save = async () => {
    setBusy(true);
    try {
      const s = await api<StationData>(`/api/teams/${key}/station`, { method: "PUT", body: { rooms: rooms.map(({ label, after, tools, x, y }) => ({ label, after, tools, x, y })) } });
      setData(s); setRooms(place(s.rooms)); setDirty(false);
      setList((l) => l.map((t) => (t.key === key ? { ...t, source: "yours" } : t)));
      toast("Saved to your copy of the team (data/teams/).", "ok");
    } catch (e: any) { toast(e.message, "bad"); } finally { setBusy(false); }
  };

  const size = useMemo(() => ({
    w: Math.max(720, ...rooms.map((r) => (r.x ?? 0) + W + 40)), h: Math.max(340, ...rooms.map((r) => (r.y ?? 0) + H + 40)),
  }), [rooms]);
  const halls = rooms.flatMap((r) => r.after.map((a) => ({ from: rooms.find((x) => x.label === a), to: r }))).filter((h) => h.from);
  const roleTools = useMemo(() => [...new Set(Object.values(data?.shelf || {}).flat())].sort(), [data]);

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1><Warehouse size={20} /> Station</h1>
          <p className="muted small">Rooms are a team's seats, hallways are handoffs, and the tools in a room are what that seat may use. Drag rooms to move them; drag a tool into a room (or tap it, then tap the room); click a door, then the next room, to add a hallway.</p>
        </div>
        <div className="spacer" />
        <select className="select" value={key} onChange={(e) => (!dirty || confirm("Leave without saving?")) && setParams({ team: e.target.value })}>
          {list.map((t) => <option key={t.key} value={t.key}>{t.name}{t.source === "yours" ? " (yours)" : ""}</option>)}
        </select>
      </div>

      {!data ? <Empty icon={<Loader2 className="spin" />} title="Loading the station…" /> : (
        <>
          <div className="row station-bar">
            {data.run ? <span className="small">Live: <StatusBadge status={data.run.status} /> <button className="btn btn-sm btn-ghost" onClick={() => { select({ kind: "run", id: data.run!.id }); nav("/research"); }}>open the run</button></span>
              : <span className="small muted">{data.source === "yours" ? "Your copy (data/teams/)." : "Shipped team: saving makes your own copy."}</span>}
            <div className="spacer" />
            {(picked || linking) && <button className="btn btn-sm btn-ghost" onClick={() => { setPicked(null); setLinking(null); }}><X size={14} /> Cancel {picked ? "placing" : "hallway"}</button>}
            <button className="btn btn-sm btn-ghost" disabled={!dirty || busy} onClick={() => load()}><Undo2 size={14} /> Undo changes</button>
            <button className="btn btn-sm btn-primary" disabled={!dirty || busy} onClick={save}>{busy ? <Loader2 size={14} className="spin" /> : <Save size={14} />} Save</button>
            <Link className="btn btn-sm" to={`/agents?team=${key}`}><Play size={14} /> Run this team</Link>
          </div>

          <div className="station">
            <aside className="station-shelf card">
              <div className="small muted">Tools</div>
              {roleTools.map((t) => (
                <button key={t} className={`station-tool${picked === t ? " picked" : ""}`} draggable aria-label={toolLabel(t)} aria-pressed={picked === t}
                  onDragStart={(e) => e.dataTransfer.setData("text/kbos-tool", t)} onClick={() => setPicked(picked === t ? null : t)}
                  title={`Can go in: ${Object.entries(data.shelf).filter(([, v]) => v.includes(t)).map(([k]) => k).join(", ")} rooms`}>
                  {toolLabel(t)}
                </button>
              ))}
            </aside>

            <div className="station-wrap">
            <div className="station-canvas" ref={canvas} style={{ width: size.w, height: size.h }}
              onPointerMove={onPointerMove} onPointerUp={() => (drag.current = null)}>
              <svg width={size.w} height={size.h} className="station-halls">
                <defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" /></marker></defs>
                {halls.map(({ from, to }) => {
                  const x1 = (from!.x ?? 0) + W, y1 = (from!.y ?? 0) + H / 2, x2 = to.x ?? 0, y2 = (to.y ?? 0) + H / 2, mx = (x1 + x2) / 2;
                  // a hallway that skips a column arcs over the rooms between instead of running behind them
                  const over = Math.min(y1, y2) - H / 2 - 40;
                  const d = x2 - x1 > GAP_X ? `M${x1},${y1} C${x1 + 60},${over} ${x2 - 60},${over} ${x2},${y2}`
                    : `M${x1},${y1} C${mx},${y1} ${mx},${y2} ${x2},${y2}`;
                  return (
                    <g key={`${from!.label}>${to.label}`} className="station-hall" onClick={() => edit(to.label, (r) => ({ ...r, after: r.after.filter((a) => a !== from!.label) }))}>
                      <title>{from!.label} hands off to {to.label}. Click to remove this hallway.</title>
                      <path d={d} className="hit" /><path d={d} markerEnd="url(#arrow)" />
                    </g>
                  );
                })}
              </svg>
              {rooms.map((r) => (
                <div key={r.label} className={`station-room${linking === r.label ? " linking" : ""}${r.status ? ` st-${r.status}` : ""}${picked || (linking && linking !== r.label) ? " target" : ""}`}
                  style={{ left: r.x ?? 0, top: r.y ?? 0, width: W, minHeight: H }}
                  role="button" tabIndex={0} aria-label={`Room ${r.label} (${r.role})${picked ? `: place ${toolLabel(picked)} here` : linking && linking !== r.label ? `: hallway from ${linking} to here` : ""}`}
                  onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); clickRoom(r); } }}
                  onPointerDown={(e) => onPointerDown(e, r)} onClick={() => clickRoom(r)}
                  onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); const t = e.dataTransfer.getData("text/kbos-tool"); if (t) grant(r, t); }}>
                  <div className="row station-room-head">
                    <b className="ellipsis">{r.label}</b>
                    {r.status && <StatusBadge status={r.status} />}
                    <div className="spacer" />
                    <button className={`station-door${linking === r.label ? " on" : ""}`} title="Add a hallway from this room: click, then click the room it hands off to"
                      onClick={(e) => { e.stopPropagation(); setPicked(null); setLinking(linking === r.label ? null : r.label); }}><DoorOpen size={14} /></button>
                  </div>
                  <div className="small muted ellipsis">{r.role}{r.specialist ? ` · @${r.specialist}` : ""}{r.model ? ` · ${r.model}` : ""}</div>
                  <div className="station-items">
                    {r.tools.length === 0 ? <span className="small muted">every {r.role} tool</span> : r.tools.map((t) => (
                      <span key={t} className="station-item">{toolLabel(t)}
                        <button aria-label={`Remove ${t}`} onClick={(e) => { e.stopPropagation(); edit(r.label, (x) => ({ ...x, tools: x.tools.filter((y) => y !== t) })); }}><X size={11} /></button>
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
            </div>

            <div className="station-list">
              {rooms.map((r) => (
                <div key={r.label} className={`card col station-row${r.status ? ` st-${r.status}` : ""}`}>
                  <div className="row"><b>{r.label}</b> <span className="small muted">{r.role}</span><div className="spacer" />{r.status && <StatusBadge status={r.status} />}</div>
                  <div className="small muted">{r.after.length ? `after ${r.after.join(", ")}` : "starts first"}</div>
                  <div className="station-items">
                    {r.tools.length === 0 && <span className="small muted">every {r.role} tool</span>}
                    {r.tools.map((t) => <span key={t} className="station-item">{toolLabel(t)}<button aria-label={`Remove ${t}`} onClick={() => edit(r.label, (x) => ({ ...x, tools: x.tools.filter((y) => y !== t) }))}><X size={11} /></button></span>)}
                  </div>
                  <select className="select" value="" onChange={(e) => e.target.value && grant(r, e.target.value)}>
                    <option value="">Give this room a tool…</option>
                    {(data.shelf[r.role] || []).filter((t) => !r.tools.includes(t)).map((t) => <option key={t} value={t}>{toolLabel(t)}</option>)}
                  </select>
                </div>
              ))}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
