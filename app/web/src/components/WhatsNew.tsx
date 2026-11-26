import { useEffect, useState } from "react";
import { Gift, X } from "lucide-react";
import { api } from "../lib/api";
import { Markdown } from "./Markdown";

type Entry = { version: string; title: string; body: string };

/** Shown once after an update: the CHANGELOG entries you haven't dismissed. Close it and it stays away until the next one. */
export function WhatsNew() {
  const [data, setData] = useState<{ version: string; unseen: Entry[] } | null>(null);
  const [more, setMore] = useState(false);
  useEffect(() => { api("/api/changelog").then(setData).catch(() => {}); }, []);   // quiet on purpose: an extra panel; the screen it sits in reports a server that can't be reached
  if (!data?.unseen?.length) return null;
  const dismiss = () => { api("/api/changelog/seen", { method: "POST" }).catch(() => {}); setData(null); };   // quiet on purpose: best-effort; at worst the note shows once more
  const e = data.unseen[0];
  return (
    <div className="card whats-new fade">
      <div className="row">
        <h3 style={{ margin: 0 }}><Gift size={15} /> What's new in KBOS {data.version}{e.title ? ` — ${e.title}` : ""}</h3>
        <span className="spacer" />
        <button className="btn btn-sm btn-ghost" onClick={dismiss} title="Got it"><X size={14} /></button>
      </div>
      <div className={more ? "" : "whats-new-clip"}><Markdown text={data.unseen.map((x) => (x === e ? "" : `## ${x.version}\n`) + x.body).join("\n\n")} /></div>
      <div className="row small">
        <button className="btn btn-sm btn-ghost" onClick={() => setMore(!more)}>{more ? "Show less" : "Show all"}</button>
        <span className="spacer" /><span className="muted">Full list: CHANGELOG.md · update safely: <code>kbos update --check</code></span>
      </div>
    </div>
  );
}
