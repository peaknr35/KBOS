import { useEffect, useRef, useState } from "react";
import { Download, Eye, EyeOff, KeyRound, Lock, Puzzle, Server, ShieldCheck, Trash2, Upload, Users } from "lucide-react";
import { api, loadConfig, normalizeServerUrl } from "../lib/api";
import { decryptBundle, encryptBundle } from "../lib/crypto";
import { download } from "../lib/format";
import { useKeys } from "../store/keys";
import { useSettings } from "../store/settings";
import { toast } from "../components/ui";
import { PairPhone } from "../components/PairPhone";

const KEY_HINT: Record<string, string> = {
  anthropic: "sk-ant-…  console.anthropic.com", openai: "sk-…  platform.openai.com", kimi: "platform.moonshot.ai",
  gemini: "AIza…  aistudio.google.com", grok: "xai-…  console.x.ai",
};

export function Settings() {
  const s = useSettings();
  const k = useKeys();
  const [show, setShow] = useState<Record<string, boolean>>({});
  const file = useRef<HTMLInputElement>(null);
  const cfg = s.config;

  const exportKeys = async () => {
    const pass = prompt("Choose a passphrase to encrypt the export (you'll need it to import):");
    if (!pass) return;
    download("kbos-keys.json", await encryptBundle(k.keys, pass), "application/json");
    toast("Exported encrypted key bundle", "ok");
  };
  const importKeys = async (f: File) => {
    const pass = prompt("Passphrase for this key bundle:");
    if (!pass) return;
    try {
      k.replaceAll({ ...k.keys, ...(await decryptBundle(await f.text(), pass)) });
      toast("Keys imported", "ok");
    } catch (e: any) { toast(e.message, "bad"); }
  };

  return (
    <div className="page">
      <div className="page-narrow col" style={{ gap: 16 }}>
        <div className="page-head" style={{ marginBottom: 0 }}><div><h1>Settings</h1><p>Connection, models, API keys and privacy.</p></div></div>
        <PairPhone />

        <div className="card col">
          <h3><Server size={15} /> Server</h3>
          <div className="row small">
            <span className="badge badge-accent">{cfg?.mode || "?"} mode</span>
            <span className={`badge ${cfg?.privacy === "local" ? "badge-ok" : ""}`}>privacy: {cfg?.privacy}</span>
            <span className="badge">web search {cfg?.web_search ? "on" : "off"}</span>
          </div>
          {cfg?.privacy_notice && <pre className="note-box small" style={{ whiteSpace: "pre-wrap", margin: 0 }} aria-label="What leaves this computer">{cfg.privacy_notice}</pre>}
          <div className="grid" style={{ gridTemplateColumns: "1fr 1fr" }}>
            <label className="field">Server URL (blank = this site)
              <input className="input" placeholder="https://kbos.example.com" value={s.serverUrl} onChange={(e) => s.set({ serverUrl: e.target.value })}
                onBlur={() => s.set({ serverUrl: normalizeServerUrl(s.serverUrl) })} />
              {s.serverUrl && normalizeServerUrl(s.serverUrl) === "" && <span className="small" style={{ color: "var(--bad)" }}>Not a valid URL — this site will be used instead.</span>}
            </label>
            <label className="field">API token (KBOS_API_TOKEN in .env)<input className="input" type="password" value={s.apiToken} onChange={(e) => s.set({ apiToken: e.target.value })} /></label>
          </div>
          <div className="row"><span className="spacer" /><button className="btn btn-sm" onClick={() => loadConfig().then(() => toast("Connected", "ok")).catch((e) => toast(e.message, "bad"))}>Test connection</button></div>
          <div className="note-box">Models, budgets and privacy live on the server in <code>factory/config/settings.toml</code>; server-side keys live in <code>.env</code>. Restart after editing.</div>
        </div>

        <div className="card col">
          <h3><KeyRound size={15} /> API keys {cfg?.mode === "public" ? "(required — this server stores none)" : "(optional — overrides the server's keys)"}</h3>
          {cfg?.providers.filter((p) => p.needs_key).map((p) => (
            <div key={p.name} className="row" style={{ flexWrap: "nowrap" }}>
              <div style={{ width: 110 }}><b>{p.name}</b><div className="small muted">{p.configured ? "server key ✓" : k.keys[p.name] ? "browser key" : "no key"}</div></div>
              <input className="input" type={show[p.name] ? "text" : "password"} placeholder={KEY_HINT[p.name] || "API key"} value={k.keys[p.name] || ""}
                onChange={(e) => (e.target.value ? k.setKey(p.name, e.target.value) : k.removeKey(p.name))} autoComplete="off" spellCheck={false} />
              <button className="btn btn-ghost btn-icon btn-sm" onClick={() => setShow({ ...show, [p.name]: !show[p.name] })} aria-label="Show">{show[p.name] ? <EyeOff size={14} /> : <Eye size={14} />}</button>
            </div>
          ))}
          <label className="check"><input type="checkbox" checked={k.remember} onChange={(e) => k.setRemember(e.target.checked)} /> Remember keys in this browser</label>
          <div className="note-box"><Lock size={12} style={{ verticalAlign: -1 }} /> Keys are sent with each request as <code>X-Provider-Key</code> and never stored by the server. "Remember" saves them in this browser's localStorage — readable by any script on this site, so only enable it on a device you trust.</div>
          <div className="row">
            <button className="btn btn-sm" disabled={!Object.keys(k.keys).length} onClick={exportKeys}><Download size={14} /> Export (encrypted)</button>
            <button className="btn btn-sm" onClick={() => file.current?.click()}><Upload size={14} /> Import</button>
            <input ref={file} type="file" accept="application/json,.json" hidden onChange={(e) => e.target.files?.[0] && importKeys(e.target.files[0])} />
            <span className="spacer" />
            <button className="btn btn-sm btn-ghost btn-danger" onClick={() => { k.clear(); toast("Browser keys cleared", "ok"); }}><Trash2 size={14} /> Clear</button>
          </div>
        </div>

        <CrewAndPlugins />

        <div className="card col">
          <h3><ShieldCheck size={15} /> Privacy</h3>
          <div className="small" style={{ color: "var(--text-2)" }}>
            Your database, notes and memory stay on your server. <b>Calls to cloud models (OpenAI, Anthropic, Kimi, Gemini, Grok) and web search send the
            relevant text to those services.</b> For fully private operation set <code>[privacy] level = "local"</code> and use Ollama
            (<code>docker compose --profile local up</code>).
          </div>
        </div>
      </div>
    </div>
  );
}


/** How runs are staffed (per-role models), semantic memory, and plugins — read from the server; edit factory/config/settings.toml + .env. */
function CrewAndPlugins() {
  const [crew, setCrew] = useState<any>(null);
  const [plugins, setPlugins] = useState<any[] | null>(null);
  useEffect(() => {
    api("/api/crew").then(setCrew).catch(() => setCrew(null));
    api<any[]>("/api/plugins").then(setPlugins).catch(() => setPlugins([]));
  }, []);
  if (!crew && !plugins) return null;
  return (
    <>
      {crew && (
        <div className="card col">
          <h3><Users size={15} /> Research crew</h3>
          <div className="small muted">Up to <b>{crew.max_workers}</b> workers per run, <b>{crew.max_parallel_tasks}</b> at once, executor <b>{crew.executor}</b>.
            Set a model per role under <code>[roles.&lt;role&gt;]</code> in <code>factory/config/settings.toml</code> — e.g. a strong director and cheap researchers.</div>
          <table className="table">
            <thead><tr><th>Role</th><th>Provider</th><th>Model</th><th>Tools</th></tr></thead>
            <tbody>{Object.entries(crew.roles).map(([role, r]: any) => (
              <tr key={role}><td><b>{role}</b></td>
                <td>{r.provider}</td><td className="mono small">{r.model}</td><td className="small muted">{r.tools.join(", ") || "—"}</td></tr>
            ))}</tbody>
          </table>
          <div className="small muted">Semantic memory: {crew.embedding ? <b>{crew.embedding}</b> : <>off — set <code>[models] embedding</code> (e.g. <code>ollama/nomic-embed-text</code>) and run <code>kbos embed</code></>}</div>
        </div>
      )}
      {plugins && (
        <div className="card col">
          <h3><Puzzle size={15} /> Plugins</h3>
          <div className="small muted">Each folder in <code>plugins/</code> adds tools. A plugin turns on when its keys are in <code>.env</code>; tools marked
            ✋ wait for your approval in Workers before they run.</div>
          {plugins.length === 0 ? <div className="muted small">No plugins found.</div> : (
            <div className="list">{plugins.map((p) => (
              <div key={p.name} className="list-item" style={{ alignItems: "flex-start" }}>
                <span className={`badge ${p.enabled ? "badge-ok" : ""}`}>{p.enabled ? "on" : "off"}</span>
                <div style={{ flex: 1 }}>
                  <b>{p.name}</b> <span className="small muted">{p.description}</span>
                  <div className="small muted">{p.tools.map((t: any) => t.name.replace(`${p.name}_`, "") + (t.side_effect ? " ✋" : "")).join(" · ")}</div>
                  {!p.enabled && p.missing_env?.length > 0 && <div className="small">Add to <code>.env</code>: {p.missing_env.map((k: string) => <code key={k} style={{ marginRight: 4 }}>{k}</code>)}</div>}
                  {p.error && <div className="small" style={{ color: "var(--bad)" }}>{p.error}</div>}
                </div>
              </div>
            ))}</div>
          )}
        </div>
      )}
    </>
  );
}
