import { useRef, useState } from "react";
import { BookOpen, FolderInput, FolderKanban, Loader2, NotebookPen, RefreshCw, Search, Trash2, Upload } from "lucide-react";
import { api } from "../lib/api";
import { useLoad } from "../lib/useLoad";
import { ago } from "../lib/format";
import { Empty, LoadError, toast, pressable } from "../components/ui";
import { useBrainUI } from "../brain/bus";

interface Doc { id: string; source: string; title: string; location: string; ts: string; ingested_at: string; chunks: number; collection: string; project?: string }

interface Project { project: string; files: number; last_change: string; first_seen: string; code_files: number;
  recent: { id: string; title: string; location: string; ts: string }[] }

/** Your projects, as KBOS labels them (the folder each file lives in), most recently changed first. */
function Projects() {
  const pr = useLoad(() => api<Project[]>("/api/knowledge/projects?limit=200"));
  const list = pr.data;
  const [all, setAll] = useState(false);
  const openItem = useBrainUI((s) => s.openItem);
  const shown = (list || []).slice(0, all ? 200 : 12);
  return (
    <div className="card" style={{ marginBottom: 16 }}>
      <h3><FolderKanban size={15} /> Projects · {list?.length ?? "—"} <span className="muted small" style={{ textTransform: "none", letterSpacing: 0 }}>— ranked by last change; this is what “what am I working on?” answers from</span></h3>
      {pr.error && <LoadError what="your projects" error={pr.error} retry={pr.retry} busy={pr.loading} />}
      {!list ? (pr.error ? null : <Loader2 size={14} className="spin" />) : list.length === 0 ? <div className="muted small">No labelled files yet — import a folder.</div> : (
        <table className="table">
          <thead><tr><th>Project</th><th>Last change</th><th>Files</th><th>Most recent files</th></tr></thead>
          <tbody>
            {shown.map((p) => (
              <tr key={p.project}>
                <td><span className="badge badge-project" style={{ maxWidth: 260 }}>{p.project}</span></td>
                <td className="mono">{p.last_change.slice(0, 10)} <span className="muted small">{ago(p.last_change)}</span></td>
                <td>{p.files.toLocaleString()} {p.code_files > 0 && <span className="muted small">({p.code_files} code)</span>}</td>
                <td>{p.recent.map((r) => (
                  <button key={r.id} className="reader-link small" style={{ padding: "1px 4px" }} onClick={() => openItem({ doc: r.id })} title={r.location}>
                    <span className="mono muted">{r.ts.slice(5, 10)}</span> {r.title.slice(0, 60)}
                  </button>
                ))}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {list && list.length > 12 && <button className="btn btn-ghost btn-sm" onClick={() => setAll(!all)}>{all ? "Show fewer" : `Show all ${list.length}`}</button>}
    </div>
  );
}

export function Knowledge() {
  const know = useLoad<{ stats: any; documents: Doc[] }>(() => api("/api/knowledge"));
  const data = know.data;
  const [q, setQ] = useState("");
  const [hits, setHits] = useState<any[] | null>(null);
  const [over, setOver] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [note, setNote] = useState({ title: "", text: "" });
  const [path, setPath] = useState("");
  const file = useRef<HTMLInputElement>(null);

  const load = know.reload;

  const upload = async (files: FileList | File[]) => {
    const form = new FormData();
    Array.from(files).forEach((f) => form.append("files", f));
    setBusy("upload");
    try {
      const res = await api<any[]>("/api/knowledge/upload", { form });
      toast(`Indexed ${res.length} file(s): ${res.reduce((n, r) => n + (r.chunks || 0), 0)} new passages`, "ok");
      load();
    } catch (e: any) { toast(e.message, "bad"); } finally { setBusy(null); }
  };
  const run = async (key: string, fn: () => Promise<any>, ok: (r: any) => string) => {
    setBusy(key);
    try { toast(ok(await fn()), "ok"); load(); } catch (e: any) { toast(e.message, "bad"); } finally { setBusy(null); }
  };

  const s = data?.stats;
  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Knowledge</h1>
          <p>Your PDFs, Markdown and Obsidian notes, and Notion pages — searchable in under a second, cited in every answer.</p>
        </div>
        <button className="btn btn-sm" disabled={!!busy} onClick={() => run("notion", () => api("/api/integrations/notion/sync", { method: "POST" }), (r) => `Notion: ${r.added} added, ${r.updated} updated, ${r.unchanged} unchanged`)}>
          {busy === "notion" ? <Loader2 size={14} className="spin" /> : <RefreshCw size={14} />} Sync Notion
        </button>
      </div>

      {know.error && <LoadError what="your documents and their counts" error={know.error} retry={know.retry} busy={know.loading} />}
      <div className="grid grid-3" style={{ marginBottom: 16 }}>
        <div className="card kpi"><b>{s?.documents ?? "—"}</b><span>documents</span></div>
        <div className="card kpi"><b>{s?.chunks ?? "—"}</b><span>searchable passages</span></div>
        <div className="card kpi"><b>{s ? Object.entries(s.by_source).map(([k, v]) => `${v} ${k}`).join(" · ") || "—" : "—"}</b><span>last import {ago(s?.last_ingest)}</span></div>
      </div>

      <Projects />

      <div className="grid grid-2" style={{ marginBottom: 16 }}>
        <div className="card">
          <h3><Upload size={15} /> Add files</h3>
          <div className={`dropzone ${over ? "over" : ""}`} {...pressable(() => file.current?.click())} aria-label="Add files: click or drop them here"
            onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
            onDrop={(e) => { e.preventDefault(); setOver(false); upload(e.dataTransfer.files); }}>
            {busy === "upload" ? <Loader2 className="spin" /> : <Upload />}
            <div style={{ marginTop: 6 }}>Drop PDFs, .md or .txt here, or click to choose</div>
            <input ref={file} type="file" multiple accept=".pdf,.md,.markdown,.txt" hidden onChange={(e) => e.target.files && upload(e.target.files)} />
          </div>
          <hr className="sep" />
          <label className="field">Index a folder on the server (e.g. your Obsidian vault)
            <div className="row" style={{ flexWrap: "nowrap" }}>
              <input className="input" placeholder="/data/vault or C:\Users\you\Obsidian" value={path} onChange={(e) => setPath(e.target.value)} />
              <button className="btn" disabled={!path || !!busy} onClick={() => run("path", () => api("/api/knowledge/ingest-path", { body: { path } }), (r) => `Indexed ${r.files} files (${r.added} new, ${r.updated} updated)`)}>
                {busy === "path" ? <Loader2 size={14} className="spin" /> : <FolderInput size={14} />} Index
              </button>
            </div>
          </label>
        </div>
        <div className="card">
          <h3><NotebookPen size={15} /> Quick note</h3>
          <div className="col">
            <input className="input" placeholder="Title" value={note.title} onChange={(e) => setNote({ ...note, title: e.target.value })} />
            <textarea className="textarea" placeholder="Markdown welcome — decisions, meeting notes, ideas…" value={note.text} onChange={(e) => setNote({ ...note, text: e.target.value })} />
            <div className="row"><span className="spacer" />
              <button className="btn btn-primary btn-sm" disabled={!note.title || !note.text} onClick={() => run("note", () => api("/api/knowledge/notes", { body: note }), () => { setNote({ title: "", text: "" }); return "Note saved and indexed"; })}>Save note</button>
            </div>
          </div>
        </div>
      </div>

      <div className="card" style={{ marginBottom: 16 }}>
        <h3><Search size={15} /> Test a search</h3>
        <div className="row" style={{ flexWrap: "nowrap" }}>
          <input className="input" placeholder="distinctive words…" value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => e.key === "Enter" && q && api(`/api/knowledge/search?q=${encodeURIComponent(q)}`).then(setHits)} />
          <button className="btn" disabled={!q} onClick={() => api(`/api/knowledge/search?q=${encodeURIComponent(q)}`).then(setHits)}>Search</button>
        </div>
        {hits && (
          <div className="list" style={{ marginTop: 8 }}>
            {hits.length === 0 && <div className="muted small" style={{ padding: 8 }}>No matches.</div>}
            {hits.map((h, i) => (
              <div key={i} className="list-item">
                <span className="badge">{(h.coverage * 100).toFixed(0)}%</span>
                <div style={{ minWidth: 0 }}>
                  <b>{h.title}</b> <span className="muted small">{h.heading}</span>
                  <div className="small muted" style={{ marginTop: 2 }}>{h.text.slice(0, 260)}…</div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="card">
        <h3><BookOpen size={15} /> Documents</h3>
        {!data ? (know.error ? <div className="muted small">Not loaded (see the error at the top).</div> : <Loader2 className="spin" />) : data.documents.length === 0 ? (
          <Empty title="Nothing indexed yet">Add files above, or run <code>kbos ingest ~/your-vault</code>.</Empty>
        ) : (
          <div style={{ overflowX: "auto" }}>
            <table className="table">
              <thead><tr><th>Title</th><th>Project</th><th>Source</th><th>Passages</th><th>Updated</th><th></th></tr></thead>
              <tbody>
                {data.documents.map((d) => (
                  <tr key={d.id}>
                    <td><b>{d.title}</b><div className="mono muted ellipsis" style={{ maxWidth: 420 }}>{d.location}</div></td>
                    <td>{d.project ? <span className="badge badge-project">{d.project}</span> : <span className="muted small">—</span>}</td>
                    <td><span className="badge">{d.source}</span>{d.collection === "reference" && <span className="badge" style={{ marginLeft: 4 }} title="Kept for ideas/upgrades; used only when you ask for them or your own files don't cover a question">reference</span>}</td>
                    <td>{d.chunks}</td>
                    <td className="muted small">{ago(d.ingested_at)}</td>
                    <td><button className="btn btn-ghost btn-icon btn-sm" title="Remove from index" onClick={() => api(`/api/knowledge/documents/${d.id}`, { method: "DELETE" }).then(load)}><Trash2 size={14} /></button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
