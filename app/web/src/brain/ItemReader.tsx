import { useEffect, useState } from "react";
import { ArrowLeft, BookOpenText, FileText, Loader2, Sparkles, X } from "lucide-react";
import { api } from "../lib/api";
import { Markdown } from "../components/Markdown";
import { toast } from "../components/ui";
import { useBrainNav, useBrainUI, type OpenItem } from "./bus";
import { REGION, type RegionId } from "./regions";

interface Item {
  kind: string; id: string; title: string; body?: string; ref?: string; meta?: Record<string, any>;
  region?: RegionId; index?: number; total?: number; wiki_page?: string | null; question?: string; citations?: any[];
  // wiki pages
  type?: string; summary?: string; links?: string[]; backlinks?: { slug: string; title: string; type: string }[];
  source_docs?: { id: string; title: string; location: string; collection: string }[]; updated?: string; path?: string;
}

const KIND_LABEL: Record<string, string> = {
  wiki: "Wiki page", doc: "Document", memory: "Memory", conversation: "Conversation", run: "Research run", answer: "Answer",
  artifact: "Artifact", task: "Task", eval: "Eval result", event: "Event",
};

async function load(i: OpenItem): Promise<Item> {
  if ("wiki" in i) return { ...(await api(`/api/wiki/page?ref=${encodeURIComponent(i.wiki)}`)), kind: "wiki" };
  if ("doc" in i) return api(`/api/brain/doc/${encodeURIComponent(i.doc)}`);
  const brain = useBrainNav.getState().id;        // a neuron of the brain on screen (M40)
  const it = await api<Item>(`/api/brain/item?region=${i.region}&n=${i.n}&of=${i.of}&brain=${encodeURIComponent(brain)}`);
  if (it.kind === "wiki" && it.ref) return { ...(await api(`/api/wiki/page?ref=${encodeURIComponent(it.ref)}`)), kind: "wiki", region: it.region, index: it.index, total: it.total };
  return it;
}

/** The reader: what a clicked neuron (or a wiki link) actually is — its full content, where it came from, what links to it. */
export function ItemReader() {
  const { item, history, openItem, back } = useBrainUI();
  const [data, setData] = useState<Item | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  useEffect(() => {
    if (!item) return;
    let live = true;
    setData(null);
    setErr(null);
    load(item).then((d) => live && setData(d)).catch((e) => live && setErr(e.status === 404 ? "Nothing stored here yet." : e.message));
    return () => { live = false; };
  }, [item]);

  if (!item) return null;
  const go = (next: OpenItem) => openItem(next, true);
  const color = data?.region ? REGION[data.region].color : "region" in item ? REGION[item.region].color : REGION.temporal.color;

  const compile = async () => {
    if (!data) return;
    setBusy("compile");
    try {
      const r = (await api<any>("/api/wiki/compile", { method: "POST", body: { document_ids: [data.id] } })).results[0];
      if (r.status === "compiled") {
        toast(`Compiled into the wiki: ${[r.source_page, ...r.pages.map((p: any) => p.title)].join(", ")}`, "ok");
        if (r.contradictions?.length) toast(`⚠ ${r.contradictions.length} contradiction(s) flagged — see the wiki log`, "info");
        if (r.warning) toast(r.warning, "bad");
        go({ wiki: r.source_page });
      } else toast(r.status === "unchanged" ? "Already in the wiki and unchanged." : r.reason || r.status, "info");
    } catch (e: any) { toast(e.message, "bad"); } finally { setBusy(null); }
  };

  const fileAnswer = async () => {
    if (!data?.body) return;
    setBusy("file");
    try {
      const p = await api<any>("/api/wiki/answer", { method: "POST", body: { question: data.question || data.title, answer: data.body, citations: data.citations || [] } });
      toast(`Saved to the wiki: ${p.title}`, "ok");
      go({ wiki: p.slug });
    } catch (e: any) { toast(e.message, "bad"); } finally { setBusy(null); }
  };

  return (
    <aside className="glass reader fade" style={{ ["--c" as any]: color }} aria-label="Item reader">
      <div className="reader-head">
        {history.length > 0 && <button className="btn btn-ghost btn-icon" onClick={back} title="Back"><ArrowLeft size={16} /></button>}
        <span className="dot" style={{ background: color }} />
        <span className="reader-kind">{data ? KIND_LABEL[data.kind] || data.kind : "Loading"}{data?.type && data.kind === "wiki" ? ` · ${data.type}` : ""}</span>
        {data?.total ? <span className="muted small">{(data.index ?? 0) + 1} of {data.total.toLocaleString()}</span> : null}
        <button className="btn btn-ghost btn-icon" style={{ marginLeft: "auto" }} onClick={() => openItem(null)} title="Close"><X size={16} /></button>
      </div>

      {err && <div className="muted" style={{ padding: 16 }}>{err}</div>}
      {!data && !err && <div className="muted" style={{ padding: 16 }}><Loader2 size={14} className="spin" /> Opening…</div>}

      {data && (
        <div className="reader-body">
          <h2 className="reader-title">{data.title}</h2>
          {data.summary && <p className="reader-summary">{data.summary}</p>}
          {data.meta && (
            <div className="reader-meta">
              {Object.entries(data.meta).filter(([, v]) => v !== "" && v != null).map(([k, v]) => (
                <span key={k} className={k === "collection" ? `badge ${v === "reference" ? "badge-ref" : ""}` : ""}>
                  <b>{k}</b> {typeof v === "boolean" ? (v ? "yes" : "no") : String(v)}
                </span>
              ))}
            </div>
          )}

          <div className="row reader-actions">
            {data.kind === "doc" && (data.wiki_page
              ? <button className="btn btn-sm" onClick={() => go({ wiki: data.wiki_page! })}><BookOpenText size={14} /> Open its wiki page</button>
              : <button className="btn btn-sm btn-primary" disabled={!!busy} onClick={compile}>
                  {busy === "compile" ? <Loader2 size={14} className="spin" /> : <Sparkles size={14} />} Compile into wiki
                </button>)}
            {data.kind === "doc" && data.wiki_page && <button className="btn btn-sm btn-ghost" disabled={!!busy} onClick={compile}>Recompile</button>}
            {data.kind === "answer" && (
              <button className="btn btn-sm btn-primary" disabled={!!busy} onClick={fileAnswer}>
                {busy === "file" ? <Loader2 size={14} className="spin" /> : <BookOpenText size={14} />} Save to wiki
              </button>
            )}
          </div>

          {data.body
            ? <Markdown text={data.body.replace(/^\s*#{1,2} (.+)\n/, (m, t) => (t.trim() === data.title.trim() ? "" : m))} onWikiLink={(t) => go({ wiki: t })} />
            : <p className="muted">(empty)</p>}

          {data.kind === "wiki" && (
            <>
              {!!data.source_docs?.length && (
                <section className="reader-section">
                  <h4>Compiled from</h4>
                  {data.source_docs.map((d) => (
                    <button key={d.id} className="reader-link" onClick={() => go({ doc: d.id })}>
                      <FileText size={13} /> {d.title} {d.collection === "reference" && <span className="badge badge-ref">reference</span>}
                    </button>
                  ))}
                </section>
              )}
              {!!data.backlinks?.length && (
                <section className="reader-section">
                  <h4>Linked from</h4>
                  {data.backlinks.map((b) => (
                    <button key={b.slug} className="reader-link" onClick={() => go({ wiki: b.slug })}><BookOpenText size={13} /> {b.title} <span className="muted small">{b.type}</span></button>
                  ))}
                </section>
              )}
              {data.path && <p className="muted small" style={{ wordBreak: "break-all" }}>{data.path}</p>}
            </>
          )}
        </div>
      )}
    </aside>
  );
}
