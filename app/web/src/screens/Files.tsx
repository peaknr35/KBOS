import { useEffect, useRef, useState } from "react";
import { CloudUpload, DatabaseBackup, Download, HardDrive, Loader2, Lock } from "lucide-react";
import { api, headers, url } from "../lib/api";
import { Empty, toast } from "../components/ui";

interface Stored { id: string; kind: "file" | "run" | "db_backup"; name: string; path: string; ref: string | null; size: number; local_state: string; chunk_count: number; created_at: string }
interface Status { enabled: boolean; missing: string[]; files: number; bytes: number; by_kind: Record<string, { files: number; bytes: number }> }

const KIND: Record<string, string> = { file: "upload", run: "run archive", db_backup: "DB snapshot" };

function fmtBytes(n: number) {
  const u = ["B", "KB", "MB", "GB", "TB"];
  let i = 0;
  while (n >= 1024 && i < u.length - 1) { n /= 1024; i++; }
  return `${n.toFixed(i ? 1 : 0)} ${u[i]}`;
}

/** Telegram storage: encrypted copies in your private channel — uploads, archived runs, nightly DB snapshots. */
export function Files() {
  const [data, setData] = useState<{ status: Status; files: Stored[] } | null>(null);
  const [busy, setBusy] = useState("");
  const input = useRef<HTMLInputElement>(null);
  const load = () => api<{ status: Status; files: Stored[] }>("/api/files").then(setData).catch((e) => toast(e.message, "bad"));
  useEffect(() => { load(); }, []);

  async function upload(f: File) {
    const form = new FormData();
    form.append("file", f);
    setBusy("upload");
    try {
      await api("/api/files", { form });
      toast(`Stored ${f.name} (encrypted)`, "ok");
      load();
    } catch (e: any) { toast(e.message, "bad"); } finally { setBusy(""); }
  }

  async function download(f: Stored) {
    setBusy(f.id);
    try {
      const res = await fetch(url(`/api/files/${f.id}`), { headers: headers() });
      if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || res.statusText);
      const a = document.createElement("a");
      a.href = URL.createObjectURL(await res.blob());
      a.download = f.name;
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    } catch (e: any) { toast(e.message, "bad"); } finally { setBusy(""); }
  }

  async function backup() {
    setBusy("backup");
    try {
      await api("/api/files/backup", { method: "POST" });
      toast("Database snapshot stored", "ok");
      load();
    } catch (e: any) { toast(e.message, "bad"); } finally { setBusy(""); }
  }

  const st = data?.status;
  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Files</h1>
          <p>Encrypted copies in your private Telegram channel (AES-256-GCM, 19 MiB chunks). Finished runs are archived
            automatically, the database is snapshotted nightly (newest 30 kept), and runs older than 7 days are freed from disk —
            they come back when you open them.</p>
        </div>
        {st?.enabled && (
          <div className="row">
            <input ref={input} type="file" hidden onChange={(e) => { const f = e.target.files?.[0]; if (f) upload(f); e.target.value = ""; }} />
            <button className="btn" onClick={backup} disabled={!!busy}>
              {busy === "backup" ? <Loader2 size={15} className="spin" /> : <DatabaseBackup size={15} />} Back up DB now
            </button>
            <button className="btn btn-primary" onClick={() => input.current?.click()} disabled={!!busy}>
              {busy === "upload" ? <Loader2 size={15} className="spin" /> : <CloudUpload size={15} />} Upload
            </button>
          </div>
        )}
      </div>

      {!data ? <div className="muted small"><Loader2 size={14} className="spin" /></div>
        : !st?.enabled ? (
          <div className="card">
            <h3 className="row" style={{ gap: 8 }}><Lock size={16} /> Telegram storage is off</h3>
            <p className="small muted">Add these to <code>.env</code>, then restart KBOS: {st?.missing.map((m) => <code key={m} style={{ marginRight: 6 }}>{m}</code>)}</p>
            <p className="small muted">Run <code>kbos store init</code> to generate the encryption key — and back it up: without it the stored files can't be decrypted.
              Setup steps (BotFather, private channel, bot as admin) and the Telegram ToS caveat: <code>docs/operations/telegram-storage.md</code>.</p>
          </div>
        ) : (
          <>
            <div className="row small muted" style={{ marginBottom: 12, gap: 16 }}>
              <span><HardDrive size={13} /> {st.files} stored · {fmtBytes(st.bytes)}</span>
              {Object.entries(st.by_kind).map(([k, v]) => <span key={k}>{KIND[k] || k}: {v.files} · {fmtBytes(v.bytes)}</span>)}
            </div>
            {data.files.length === 0 ? <Empty title="Nothing stored yet">Upload a file, or wait for the first finished run / nightly snapshot.</Empty> : (
              <table className="table">
                <thead><tr><th>Name</th><th>Kind</th><th>Size</th><th>Stored</th><th /></tr></thead>
                <tbody>
                  {data.files.map((f) => (
                    <tr key={f.id}>
                      <td><b>{f.name}</b><div className="small muted mono">{f.id}{f.local_state === "evicted" && " · local copy freed"}</div></td>
                      <td><span className="badge">{KIND[f.kind] || f.kind}</span></td>
                      <td>{fmtBytes(f.size)}<div className="small muted">{f.chunk_count} chunk{f.chunk_count === 1 ? "" : "s"}</div></td>
                      <td className="small">{new Date(f.created_at).toLocaleString()}</td>
                      <td>
                        <button className="btn btn-ghost btn-sm" onClick={() => download(f)} disabled={!!busy} title="Download (decrypted)">
                          {busy === f.id ? <Loader2 size={14} className="spin" /> : <Download size={14} />}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </>
        )}
    </div>
  );
}
