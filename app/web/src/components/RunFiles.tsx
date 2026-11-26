import { useEffect, useState } from "react";
import { Download, FileText, FolderDown } from "lucide-react";
import { api, headers, url } from "../lib/api";
import { download } from "../lib/format";
import { Markdown } from "./Markdown";
import { toast } from "./ui";

type OutFile = { path: string; bytes: number; modified: number };

/** The files a run delivered (data/runs/<run>/files/): a gallery, a viewer, and download one or all. */
export function RunFiles({ runId, status }: { runId: string; status: string }) {
  const [files, setFiles] = useState<OutFile[]>([]);
  const [open, setOpen] = useState<string>("");
  const [text, setText] = useState("");

  useEffect(() => {
    let live = true;
    const load = () => api<OutFile[]>(`/api/runs/${runId}/files`).then((f) => live && setFiles(f)).catch(() => {});   // quiet on purpose: the files gallery is an extra under a run whose own view reports failures
    load();
    const t = ["done", "failed", "canceled"].includes(status) ? undefined : setInterval(load, 4000);
    return () => { live = false; if (t) clearInterval(t); };
  }, [runId, status]);

  useEffect(() => {
    setText("");
    if (!open) return;
    api<string>(`/api/runs/${runId}/files/${open.split("/").map(encodeURIComponent).join("/")}`)
      .then((t) => setText(typeof t === "string" ? t : JSON.stringify(t, null, 2)))
      .catch((e) => toast(e.message, "bad"));
  }, [runId, open]);

  const zip = async () => {
    const res = await fetch(url(`/api/runs/${runId}/files.zip`), { headers: headers() });
    if (!res.ok) return toast("Couldn't build the zip", "bad");
    const href = URL.createObjectURL(await res.blob());
    Object.assign(document.createElement("a"), { href, download: `${runId}-files.zip` }).click();
    setTimeout(() => URL.revokeObjectURL(href), 1000);
  };

  if (!files.length) return null;
  return (
    <div className="card card-tight">
      <div className="row">
        <h3 style={{ margin: 0 }}><FileText size={14} /> Files <span className="badge">{files.length}</span></h3>
        <span className="spacer" />
        <button className="btn btn-sm btn-ghost" onClick={zip}><FolderDown size={14} /> Download all (.zip)</button>
      </div>
      <div className="file-gallery">
        {files.map((f) => (
          <button key={f.path} className={`file-chip ${open === f.path ? "active" : ""}`} onClick={() => setOpen(open === f.path ? "" : f.path)}>
            <FileText size={13} /> <span className="ellipsis">{f.path}</span>
            <span className="small muted">{f.bytes < 1024 ? `${f.bytes} B` : `${(f.bytes / 1024).toFixed(1)} KB`}</span>
          </button>
        ))}
      </div>
      {open && (
        <div className="file-view">
          <div className="row small" style={{ marginBottom: 6 }}>
            <b className="mono">{open}</b><span className="spacer" />
            <button className="btn btn-sm btn-ghost" disabled={!text} onClick={() => download(open.split("/").pop() || "file.txt", text)}><Download size={13} /> Download</button>
          </div>
          {!text ? <div className="muted small">Loading…</div> : open.toLowerCase().endsWith(".md")
            ? <Markdown text={text} /> : <pre className="small" style={{ whiteSpace: "pre-wrap", margin: 0 }}>{text}</pre>}
        </div>
      )}
    </div>
  );
}
