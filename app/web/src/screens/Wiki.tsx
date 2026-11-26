import { useEffect, useMemo, useState } from "react";
import { BookOpenText, History, Loader2, Search, ShieldCheck, Sparkles } from "lucide-react";
import { api } from "../lib/api";
import { useLoad } from "../lib/useLoad";
import { Empty, LoadError, toast, pressable } from "../components/ui";
import { useBrainUI } from "../brain/bus";
import { WikiGraph } from "../components/WikiGraph";

interface Page { slug: string; title: string; type: string; summary: string; sources: string[]; updated: string; links: string[] }
interface LogEntry { date: string; op: string; title: string; detail: string }
const ORDER = ["overview", "project", "entity", "concept", "source", "answer"];
const LABEL: Record<string, string> = { overview: "Overviews", project: "Projects", entity: "Entities", concept: "Concepts", source: "Sources", answer: "Saved answers" };

/** The LLM-maintained wiki: KBOS compiles each source once into interlinked pages and keeps them current. */
export function Wiki() {
  const [lint, setLint] = useState<any | null>(null);
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [n, setN] = useState(3);
  const [under, setUnder] = useState(() => { try { return localStorage.getItem("kbos.wiki.under") || ""; } catch { return ""; } });
  const [underDraft, setUnderDraft] = useState(under);
  const [centre, setCentre] = useState<string | null>(null);   // the page the Connections map is centred on
  const openItem = useBrainUI((s) => s.openItem);
  const openNow = useBrainUI((s) => s.item);

  const wiki = useLoad<{ dir: string; pages: Page[]; by_type: Record<string, number> }>(() => api("/api/wiki"));
  const wlog = useLoad(() => api<LogEntry[]>("/api/wiki/log?n=25"));
  // tagged with the filter it was loaded for: useLoad keeps the last good data, and a list for another folder must not show
  const candKey = `${n}|${under}`;
  const cand = useLoad<{ key: string; documents: { id: string; title: string }[]; remaining: number }>(
    () => api<{ documents: { id: string; title: string }[]; remaining: number }>(`/api/wiki/candidates?limit=${n}&under=${encodeURIComponent(under)}`)
      .then((r) => ({ ...r, key: candKey })), [n, under]);
  const data = wiki.data;
  const log = wlog.data || [];
  const next = cand.data?.key === candKey ? cand.data : null;
  const load = () => { wiki.reload(); wlog.reload(); cand.reload(); };
  const applyUnder = () => {
    setUnder(underDraft.trim());
    try { localStorage.setItem("kbos.wiki.under", underDraft.trim()); } catch { /* private window */ }
  };

  const compile = async () => {
    if (!next?.documents.length) return;
    setBusy("compile");
    let pages = 0, conflicts = 0;
    try {
      for (const d of next.documents) {   // one at a time so progress shows and a failure keeps earlier pages
        toast(`Compiling ${d.title}…`, "info");
        const r = (await api<any>("/api/wiki/compile", { body: { document_ids: [d.id] } })).results[0];
        pages += (r.pages?.length || 0) + (r.status === "compiled" ? 1 : 0);
        conflicts += r.contradictions?.length || 0;
      }
      toast(`Wiki updated: ${pages} pages written${conflicts ? ` · ⚠ ${conflicts} contradictions flagged` : ""}`, "ok");
    } catch (e: any) { toast(e.message, "bad"); } finally { setBusy(null); load(); }
  };

  // following a link in the reader moves the map with it
  useEffect(() => { if (openNow && "wiki" in openNow) setCentre(openNow.wiki); }, [openNow]);

  const choose = (slug: string | null) => {
    setCentre(slug);
    if (slug) openItem({ wiki: slug });
  };

  const groups = useMemo(() => {
    const ql = q.trim().toLowerCase();
    const pages = (data?.pages || []).filter((p) => !ql || p.title.toLowerCase().includes(ql) || p.summary.toLowerCase().includes(ql));
    return ORDER.map((t) => [t, pages.filter((p) => p.type === t).sort((a, b) => a.title.localeCompare(b.title))] as const).filter(([, ps]) => ps.length);
  }, [data, q]);

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Wiki</h1>
          <p>KBOS reads each source once and compiles it into linked pages (projects, entities, concepts), flagging contradictions.
            Answers use these pages first. Click any page, or any lit dot in the brain.</p>
        </div>
      </div>

      <div className="grid grid-3" style={{ marginBottom: 16 }}>
        <div className="card kpi"><b>{data?.pages.length ?? "—"}</b><span>wiki pages</span></div>
        <div className="card kpi"><b>{next ? next.remaining.toLocaleString() : "—"}</b><span>sources not yet compiled</span></div>
        <div className="card kpi"><b style={{ fontSize: 13, wordBreak: "break-all" }}>{data?.dir ?? "—"}</b><span>folder (open it in Obsidian too)</span></div>
      </div>

      <div className="grid grid-2" style={{ marginBottom: 16 }}>
        <div className="card">
          <h3><Sparkles size={15} /> Compile sources</h3>
          <p className="small muted" style={{ marginTop: 0 }}>Each source costs one model call (the model in Settings → <code>[wiki]</code>). Your own files go first; code files and reference repos stay raw unless you compile them from the CLI.</p>
          <div className="row" style={{ flexWrap: "nowrap", marginBottom: 8 }}>
            <input className="input" placeholder="Only from folder, e.g. D:\Projects\Acme (blank = all)" value={underDraft}
              onChange={(e) => setUnderDraft(e.target.value)} onKeyDown={(e) => e.key === "Enter" && applyUnder()} />
            <button className="btn btn-sm" onClick={applyUnder} disabled={underDraft.trim() === under}>Apply</button>
          </div>
          {cand.error && <LoadError what="the sources waiting to be compiled" error={cand.error} retry={cand.retry} busy={cand.loading} />}
          {next?.documents.length ? (
            <div className="list" style={{ marginBottom: 8 }}>
              {next.documents.map((d) => <div key={d.id} className="list-item small" {...pressable(() => openItem({ doc: d.id }))}>{d.title}</div>)}
            </div>
          ) : !next ? cand.error ? null : <div className="muted small" style={{ marginBottom: 8 }}><Loader2 size={14} className="spin" /></div>
            : <div className="muted small" style={{ marginBottom: 8 }}>Everything is compiled and up to date.</div>}
          <div className="row">
            <select className="select" style={{ width: 90 }} value={n} onChange={(e) => setN(+e.target.value)}>
              {[1, 3, 5, 10].map((v) => <option key={v} value={v}>{v}</option>)}
            </select>
            <button className="btn btn-primary btn-sm" disabled={!!busy || !next?.documents.length} onClick={compile}>
              {busy === "compile" ? <Loader2 size={14} className="spin" /> : <Sparkles size={14} />} Compile next {next?.documents.length || n}
            </button>
          </div>
        </div>
        <div className="card">
          <h3><ShieldCheck size={15} /> Health check</h3>
          <p className="small muted" style={{ marginTop: 0 }}>Finds missing pages (links to nothing), orphans, unsourced pages, and pages whose source changed. No model call.</p>
          <button className="btn btn-sm" disabled={!!busy} onClick={() => api("/api/wiki/lint").then((r) => { setLint(r); load(); })}><ShieldCheck size={14} /> Run lint</button>
          {lint && (
            <div className="small" style={{ marginTop: 10 }}>
              {lint.total === 0 ? <span className="muted">All healthy.</span> : (
                <ul style={{ margin: 0, paddingLeft: 18 }}>
                  {lint.missing_pages.length > 0 && <li><b>{lint.missing_pages.length}</b> missing pages: {lint.missing_pages.slice(0, 6).map((m: any) => m.title).join(", ")}</li>}
                  {lint.stale.length > 0 && <li><b>{lint.stale.length}</b> stale (source changed): {lint.stale.slice(0, 6).join(", ")} — recompile them</li>}
                  {lint.orphans.length > 0 && <li><b>{lint.orphans.length}</b> orphans: {lint.orphans.slice(0, 6).join(", ")}</li>}
                  {lint.unsourced.length > 0 && <li><b>{lint.unsourced.length}</b> without sources</li>}
                  {lint.source_removed.length > 0 && <li><b>{lint.source_removed.length}</b> whose source was removed</li>}
                </ul>
              )}
            </div>
          )}
        </div>
      </div>

      <WikiGraph selected={centre} onSelect={choose} refresh={data?.pages.length || 0} />

      <div className="grid grid-2">
        <div className="card">
          <h3><BookOpenText size={15} /> Pages</h3>
          <div className="row" style={{ flexWrap: "nowrap", marginBottom: 8 }}>
            <Search size={14} className="muted" />
            <input className="input" placeholder="Filter pages…" value={q} onChange={(e) => setQ(e.target.value)} />
          </div>
          {wiki.error && <LoadError what="the wiki pages" error={wiki.error} retry={wiki.retry} busy={wiki.loading} />}
          {!data ? (wiki.error ? null : <div className="muted small"><Loader2 size={14} className="spin" /></div>)
            : data.pages.length === 0 ? <Empty title="No pages yet">Compile a few sources to start your wiki.</Empty>
            : groups.map(([type, pages]) => (
              <div key={type} style={{ marginBottom: 12 }}>
                <div className="small muted" style={{ fontFamily: "var(--hud)", letterSpacing: "0.12em", textTransform: "uppercase", margin: "6px 0" }}>{LABEL[type]} · {pages.length}</div>
                {pages.map((p) => (
                  <button key={p.slug} className="reader-link" onClick={() => choose(p.slug)} title={p.summary}>
                    <b>{p.title}</b> <span className="muted small" style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{p.summary}</span>
                  </button>
                ))}
              </div>
            ))}
        </div>
        <div className="card">
          <h3><History size={15} /> Log</h3>
          {wlog.error && <LoadError what="the wiki log" error={wlog.error} retry={wlog.retry} busy={wlog.loading} />}
          {log.length === 0 ? (wlog.error ? null : <div className="muted small">Nothing yet.</div>) : (
            <div className="list">
              {log.map((e, i) => (
                <div key={i} className="list-item small" style={{ display: "block" }}>
                  <span className="badge">{e.op}</span> <b>{e.title}</b> <span className="muted">{e.date}</span>
                  {e.detail && <div className="muted" style={{ whiteSpace: "pre-wrap", marginTop: 4 }}>{e.detail.replace(/\[\[|\]\]/g, "")}</div>}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
