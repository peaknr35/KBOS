import { useEffect, useState } from "react";
import { BookOpen, Cable, Cpu, Download, HardDrive, Loader2, Plug, Plus, RefreshCw, ScanLine, ShieldCheck, Smartphone, Trash2 } from "lucide-react";
import { api } from "../lib/api";
import { ago } from "../lib/format";
import { Modal, toast } from "../components/ui";
import { ThisPhone } from "../components/ThisPhone";
import { Grants } from "../components/Grants";

type Conn = {
  name: string; transport: string; target: string; enabled: boolean; local: boolean; approval: string; desktop: boolean; description: string;
  blocked: string | null; error: string; tools: number; read_only_tools: number; resources: number; checked_at: number | null;
  sync: boolean; managed: boolean; needs: string[];
};
type ImportRow = { name: string; from: string; transport: string; status: string; note: string; target: string; secrets_in_file: string[] };
type Profile = {
  machine: string; os: string; cpu: string; cores: number; ram_gb: number | null; drives: { root: string; total_gb: number; free_gb: number }[];
  synced: string[]; projects: string[]; git_repos: string[]; apps: string[]; dev_tools: Record<string, string>; computer_access: string;
};

const LEVELS = [
  { key: "read", title: "Read", text: "Learns from this computer: its profile and the files in your synced folders. Changes nothing." },
  { key: "commands", title: "Commands", text: "Also runs safe commands (git status, dir, --version…) on its own. Anything else waits for your OK; a deny-list is never run." },
  { key: "full", title: "Full", text: "Also allows desktop-control connectors (mouse, keyboard, apps). Every such action waits for your OK." },
];

export function Connections() {
  const [data, setData] = useState<{ connectors: Conn[]; computer_access: string } | null>(null);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [suggest, setSuggest] = useState<{ path: string; files: number; more: boolean }[] | null>(null);
  const [importing, setImporting] = useState<ImportRow[] | null>(null);
  const [adding, setAdding] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [nlm, setNlm] = useState<{ ok: boolean; text: string; warning?: string } | null>(null);
  const addNotebookLM = async () => {
    setBusy("notebooklm");
    try {
      const r = await api<{ tools: number; missing: string[]; warning: string; error: string }>("/api/connectors/notebooklm", { method: "POST" });
      setNlm(r.error ? { ok: false, text: r.error, warning: r.warning }
        : { ok: true, text: `NotebookLM is connected: ${r.tools} tools.${r.missing.length ? ` Missing: ${r.missing.join(", ")}.` : ""} Sync it to bring your notebooks' sources into your knowledge.`, warning: r.warning });
    } catch (e: any) { setNlm({ ok: false, text: e.message }); } finally { setBusy(null); load(); }
  };

  const load = () => api<{ connectors: Conn[]; computer_access: string }>("/api/connectors").then(setData).catch((e) => toast(e.message, "bad"));
  useEffect(() => {
    load();
    api<Profile>("/api/computer").then(setProfile).catch(() => {});   // quiet on purpose: the This-computer profile is optional; the connectors load above reports a failure
  }, []);
  const act = async (key: string, fn: () => Promise<any>, ok?: string) => {
    setBusy(key);
    try { const r = await fn(); if (ok) toast(ok); return r; } catch (e: any) { toast(e.message, "bad"); } finally { setBusy(null); load(); }
  };

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Connections</h1>
          <p>Everything KBOS is connected to. Each connector (any MCP server, like Claude's) gives your agents its tools and can sync its data into your knowledge.
            Read-only tools run on their own; anything that changes something waits for your OK.</p>
        </div>
        <div className="row">
          <button className="btn btn-sm" onClick={() => act("import", () => api<{ servers: ImportRow[] }>("/api/connectors/import").then((r) => setImporting(r.servers)))}>
            <Download size={14} /> Import from Claude</button>
          {data && !data.connectors.some((c) => c.name === "notebooklm") && (
            <button className="btn btn-sm" disabled={busy === "notebooklm"} onClick={addNotebookLM}>
              {busy === "notebooklm" ? <Loader2 size={14} className="spin" /> : <BookOpen size={14} />} NotebookLM</button>
          )}
          <button className="btn btn-sm btn-primary" onClick={() => setAdding(true)}><Plus size={14} /> Connector</button>
        </div>
      </div>
      {nlm && (
        <Modal title={nlm.ok ? "NotebookLM connected" : "Connect NotebookLM"} onClose={() => setNlm(null)}>
          <pre className="small" style={{ whiteSpace: "pre-wrap" }}>{nlm.text}</pre>
          {nlm.warning && <p className="small muted">{nlm.warning}</p>}
          <p className="small muted">Guide: docs/connect/notebooklm.md</p>
        </Modal>
      )}

      <div className="cn-grid">
        {data === null ? <div className="muted"><Loader2 size={14} className="spin" /> Loading…</div> : data.connectors.length === 0 ? (
          <div className="cn-empty"><Plug size={26} /><div><b>No connectors yet.</b> Import the ones you set up in Claude, or add any MCP server:
            a local command (<code>npx …</code>) or an HTTP URL.</div></div>
        ) : data.connectors.map((c) => {
          const state = c.blocked ? "off" : c.error ? "bad" : c.checked_at ? "ok" : "new";
          return (
            <div key={c.name} className={`cn-card ${state}`}>
              <div className="cn-head">
                <span className="cn-ico"><Cable size={15} /></span>
                <div style={{ minWidth: 0, flex: 1 }}>
                  <div className="cn-name">{c.name}</div>
                  <div className="cn-target ellipsis" title={c.target}>{c.transport} · {c.target}</div>
                </div>
                <label className="cn-switch" title={c.enabled ? "Turn off" : "Turn on"}>
                  <input type="checkbox" checked={c.enabled} disabled={!c.managed}
                    onChange={(e) => act(c.name, () => api(`/api/connectors/${c.name}/enabled`, { body: { enabled: e.target.checked } }))} />
                  <span />
                </label>
              </div>
              <div className="kb-meta">
                <span className="kb-tag">{c.tools} tools</span>
                <span className="kb-tag ready">{c.read_only_tools} read-only</span>
                {c.tools - c.read_only_tools > 0 && <span className="kb-tag wait">{c.tools - c.read_only_tools} ask you</span>}
                {c.resources > 0 && <span className="kb-tag">{c.resources} resources</span>}
                {c.sync && <span className="kb-tag ready">syncs into knowledge</span>}
                {c.approval === "all" && <span className="kb-tag wait">every call asks</span>}
                {c.desktop && <span className="kb-tag wait">desktop control</span>}
              </div>
              {(c.blocked || c.error) && <div className="cn-msg">{c.blocked || c.error}</div>}
              {c.needs.length > 0 && <div className="small muted">Needs in .env: {c.needs.join(", ")}</div>}
              <div className="row small muted">
                <span>{c.checked_at ? `checked ${ago(new Date(c.checked_at * 1000).toISOString())}` : "not tested yet"}</span>
                <span className="spacer" />
                <button className="btn btn-sm btn-ghost" disabled={busy === c.name}
                  onClick={() => act(c.name, () => api(`/api/connectors/${c.name}/test`, { method: "POST" }), `${c.name} works`)}>
                  {busy === c.name ? <Loader2 size={13} className="spin" /> : <RefreshCw size={13} />} Test</button>
                {c.sync && <button className="btn btn-sm btn-ghost" onClick={() => act(c.name, () => api(`/api/connectors/${c.name}/sync`, { method: "POST" }), "Synced into knowledge")}>
                  <Download size={13} /> Sync</button>}
                {c.managed && <button className="btn btn-sm btn-ghost btn-icon" title="Remove" onClick={() => {
                  if (confirm(`Remove ${c.name}?`)) act(c.name, () => api(`/api/connectors/${c.name}`, { method: "DELETE" }));
                }}><Trash2 size={13} /></button>}
              </div>
            </div>
          );
        })}
      </div>

      <h2 className="cn-section"><Cpu size={16} /> This computer</h2>
      <div className="cn-computer">
        <div className="cn-panel">
          <div className="kb-thread-head" style={{ padding: 0, border: 0 }}>What KBOS may do here</div>
          <div className="cn-levels">
            {LEVELS.map((l) => (
              <button key={l.key} className={`cn-level ${data?.computer_access === l.key ? "on" : ""}`}
                onClick={() => act("access", () => api("/api/computer/access", { body: { access: l.key } }), `Computer access: ${l.title}`)}>
                <b>{l.title}</b><span>{l.text}</span>
              </button>
            ))}
          </div>
          <div className="small muted"><ShieldCheck size={12} /> Commands run as you, never elevated, only inside your synced folders. Private files (.env, keys, browser data) are never read.</div>
          <Grants />
        </div>
        <div className="cn-panel">
          {!profile ? <div className="muted small"><Loader2 size={13} className="spin" /> Reading this computer…</div> : (
            <>
              <div className="cn-name">{profile.machine}</div>
              <div className="small muted">{profile.os}</div>
              <div className="small">{profile.cores} cores · {profile.ram_gb ?? "?"} GB RAM</div>
              <div className="cn-drives">{profile.drives.map((d) => (
                <div key={d.root} className="cn-drive"><span className="row" style={{ gap: 5 }}><HardDrive size={12} /> {d.root}</span>
                  <div className="cn-bar" title={`${d.total_gb - d.free_gb} of ${d.total_gb} GB used`}>
                    <span style={{ width: `${Math.round(100 - (d.free_gb / Math.max(1, d.total_gb)) * 100)}%` }} /></div>
                  <span className="small muted">{d.free_gb} GB free of {d.total_gb}</span></div>))}</div>
              <div className="kb-meta">
                <span className="kb-tag">{profile.synced.length} synced folders</span>
                <span className="kb-tag">{profile.projects.length} projects</span>
                <span className="kb-tag">{profile.git_repos.length} git repos</span>
                <span className="kb-tag">{profile.apps.length} apps</span>
                <span className="kb-tag">{Object.keys(profile.dev_tools).length} dev tools</span>
              </div>
              <div className="row">
                <button className="btn btn-sm" onClick={() => act("scan", () => api("/api/computer/scan", { method: "POST" }), "Saved the computer profile to your knowledge")}>
                  <ScanLine size={13} /> Save profile to knowledge</button>
                <button className="btn btn-sm btn-ghost" onClick={() => act("suggest", () => api<{ folders: any[] }>("/api/computer/suggest").then((r) => setSuggest(r.folders)))}>
                  Suggest folders to sync</button>
              </div>
              {suggest && (suggest.length === 0 ? <div className="small muted">Everything worth syncing already is.</div> : (
                <div className="col" style={{ gap: 4 }}>
                  <div className="small muted">Add the ones you want as <code>[[knowledge.sync]]</code> in settings.toml, then sync:</div>
                  {suggest.map((s) => <div key={s.path} className="kb-ctx-item small">{s.path} <span className="muted">· {s.files.toLocaleString()}{s.more ? "+" : ""} files</span></div>)}
                </div>
              ))}
            </>
          )}
        </div>
      </div>

      <h2 className="cn-section"><Smartphone size={16} /> This phone</h2>
      <ThisPhone />

      {importing && <ImportModal rows={importing} onClose={() => { setImporting(null); load(); }} />}
      {adding && <AddConnector onClose={() => { setAdding(false); load(); }} />}
    </div>
  );
}

function ImportModal({ rows, onClose }: { rows: ImportRow[]; onClose: () => void }) {
  const [move, setMove] = useState(false);
  const can = rows.filter((r) => !["self", "exists", "unsupported"].includes(r.status));
  const secrets = can.some((r) => r.secrets_in_file.length);
  return (
    <Modal title="Import connectors from Claude" onClose={onClose}>
      <div className="modal-body col" style={{ gap: 10 }}>
        {rows.length === 0 ? <div className="muted">No MCP servers found in your Claude Code or Claude Desktop configs.</div> : rows.map((r) => (
          <div key={r.name} className="kb-ctx-item">
            <div className="row"><b>{r.name}</b><span className="small muted">{r.from} · {r.transport}</span><span className="spacer" />
              <span className={`kb-tag ${r.status === "ready" ? "ready" : r.status === "needs token" || r.status === "needs .env" ? "wait" : ""}`}>{r.status}</span></div>
            {r.note && <div className="small muted">{r.note}</div>}
            {r.secrets_in_file.length > 0 && <div className="small">Has {r.secrets_in_file.length} secret(s) in Claude's file: {r.secrets_in_file.join(", ")}</div>}
          </div>
        ))}
        {secrets && (
          <label className="row small"><input type="checkbox" checked={move} onChange={(e) => setMove(e.target.checked)} />
            Move those secrets into KBOS's .env (they are never shown or stored anywhere else)</label>
        )}
        <div className="row">
          <button className="btn btn-sm btn-primary" disabled={!can.length} onClick={() =>
            api<{ added: string[] }>("/api/connectors/import", { body: { move_secrets: move } })
              .then((r) => { toast(r.added.length ? `Added ${r.added.join(", ")}: test them next` : "Nothing new to add"); onClose(); })
              .catch((e) => toast(e.message, "bad"))}>Add {can.length} connector{can.length === 1 ? "" : "s"}</button>
          <button className="btn btn-sm btn-ghost" onClick={onClose}>Cancel</button>
        </div>
      </div>
    </Modal>
  );
}

function AddConnector({ onClose }: { onClose: () => void }) {
  const [f, setF] = useState({ name: "", kind: "http", url: "", command: "", args: "", headerVar: "", envKeys: "", askAll: false, sync: false });
  const save = async () => {
    const body: any = { name: f.name.trim().toLowerCase(), approval: f.askAll ? "all" : "auto", sync_resources: f.sync ? ["*"] : [] };
    if (f.kind === "http") {
      body.url = f.url.trim();
      if (f.headerVar.trim()) body.headers = { Authorization: `Bearer \${${f.headerVar.trim().toUpperCase()}}` };
    } else {
      body.command = f.command.trim();
      body.args = f.args.split(" ").filter(Boolean);
      body.env_keys = f.envKeys.split(/[ ,]+/).filter(Boolean).map((x) => x.toUpperCase());
    }
    try {
      const r = await api<{ added: string; error?: string }>("/api/connectors", { body });
      toast(r.error ? `Added ${r.added}, but the test failed: ${r.error}` : `Connected ${r.added}`, r.error ? "bad" : "info");
      onClose();
    } catch (e: any) { toast(e.message, "bad"); }
  };
  return (
    <Modal title="Add a connector" onClose={onClose}>
      <div className="modal-body col" style={{ gap: 12 }}>
        <label className="kb-field"><span>Name</span><small>Lowercase, e.g. crm, notion, files. Its tools become name_tool.</small>
          <input className="input" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} autoFocus /></label>
        <div className="kb-chips">
          <button className={`kb-choice ${f.kind === "http" ? "on" : ""}`} onClick={() => setF({ ...f, kind: "http" })}>HTTP URL</button>
          <button className={`kb-choice ${f.kind === "stdio" ? "on" : ""}`} onClick={() => setF({ ...f, kind: "stdio" })}>Local command</button>
        </div>
        {f.kind === "http" ? (
          <>
            <label className="kb-field"><span>URL</span><input className="input" placeholder="https://mcp.example.com/mcp" value={f.url} onChange={(e) => setF({ ...f, url: e.target.value })} /></label>
            <label className="kb-field"><span>Token variable</span><small>The name of a key in your .env, sent as a Bearer token. The value never goes here.</small>
              <input className="input" placeholder="CRM_TOKEN" value={f.headerVar} onChange={(e) => setF({ ...f, headerVar: e.target.value })} /></label>
          </>
        ) : (
          <>
            <label className="kb-field"><span>Command</span><input className="input" placeholder="npx" value={f.command} onChange={(e) => setF({ ...f, command: e.target.value })} /></label>
            <label className="kb-field"><span>Arguments</span><input className="input" placeholder="-y @modelcontextprotocol/server-filesystem E:/Projects" value={f.args} onChange={(e) => setF({ ...f, args: e.target.value })} /></label>
            <label className="kb-field"><span>.env keys to pass</span><input className="input" placeholder="GITHUB_TOKEN" value={f.envKeys} onChange={(e) => setF({ ...f, envKeys: e.target.value })} /></label>
          </>
        )}
        <label className="row small"><input type="checkbox" checked={f.askAll} onChange={(e) => setF({ ...f, askAll: e.target.checked })} /> Ask me before every call, even read-only ones</label>
        <label className="row small"><input type="checkbox" checked={f.sync} onChange={(e) => setF({ ...f, sync: e.target.checked })} /> Sync its resources into my knowledge</label>
        <div className="row"><button className="btn btn-sm btn-primary" disabled={!f.name.trim() || !(f.url.trim() || f.command.trim())} onClick={save}>Connect</button>
          <button className="btn btn-sm btn-ghost" onClick={onClose}>Cancel</button></div>
      </div>
    </Modal>
  );
}
