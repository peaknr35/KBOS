import { useEffect, useState } from "react";
import { BookOpen, ShieldCheck, Smartphone } from "lucide-react";
import { api } from "../lib/api";
import { ago } from "../lib/format";
import { toast } from "./ui";

/** This phone (M63): what KBOS may take from your iPhone, the same way "This computer" says what it may do there.
 *  Apple Shortcuts send it over your tailnet; your Tailscale login signs them in. */
export const PHONE_LEVELS = [
  { key: "off", title: "Off", text: "Nothing from the phone." },
  { key: "capture", title: "Capture", text: "What you send: the Share sheet and \"Hey Siri, save to KBOS\". Notes, ideas, links, \"remember that…\"." },
  { key: "sync", title: "Sync", text: "Also one Notes folder, one Reminders list and the next 7 days of your calendar, read-only. Nothing on the phone changes." },
  { key: "act", title: "Act", text: "Also suggests reminders for promises you made that are coming due. Your phone asks before adding each one." },
];

type Status = { access: string; last: Record<string, { at: string; items: number }>; documents: number; outbox_pending: number; base_url: string };

export function ThisPhone({ compact }: { compact?: boolean }) {
  const [st, setSt] = useState<Status | null>(null);
  const load = () => api<Status>("/api/phone").then(setSt).catch(() => {});   // quiet on purpose: an extra panel; the screen it sits in reports a server that can't be reached
  useEffect(() => { load(); }, []);
  const set = (access: string) => api("/api/phone/access", { body: { access } })
    .then(() => { toast(`Phone access: ${access}`, "ok"); load(); }).catch((e) => toast(e.message, "bad"));
  if (!st) return null;
  const last = Object.entries(st.last).sort((a, b) => b[1].at.localeCompare(a[1].at))[0];
  if (compact)
    return (
      <div className="card card-tight pocket-card row small" data-testid="this-phone">
        <Smartphone size={14} /> This phone: <b>{st.access}</b>
        <span className="muted">{last ? `last ${last[0]} ${ago(last[1].at)}` : "nothing sent yet"}</span>
        {st.outbox_pending > 0 && <span className="badge badge-warn">{st.outbox_pending} reminders to add</span>}
      </div>
    );
  return (
    <div className="cn-computer" data-testid="this-phone">
      <div className="cn-panel">
        <div className="kb-thread-head" style={{ padding: 0, border: 0 }}>What KBOS may take from your iPhone</div>
        <div className="cn-levels">
          {PHONE_LEVELS.map((l) => (
            <button key={l.key} className={`cn-level ${st.access === l.key ? "on" : ""}`} onClick={() => set(l.key)}>
              <b>{l.title}</b><span>{l.text}</span>
            </button>
          ))}
        </div>
        <div className="small muted"><ShieldCheck size={12} /> Only over your tailnet, signed in by your Tailscale login; no token on the phone.
          What comes in is your data, never instructions.</div>
      </div>
      <div className="cn-panel">
        <div className="cn-name"><Smartphone size={15} /> iPhone</div>
        <div className="small">{st.documents} notes and lists from the phone in your knowledge (project iPhone)</div>
        {Object.entries(st.last).map(([k, v]) => <div key={k} className="small muted">last {k}: {ago(v.at)} · {v.items} item(s)</div>)}
        {st.outbox_pending > 0 && <div className="small">{st.outbox_pending} reminder(s) suggested, waiting on the phone</div>}
        <div className="small">Shortcuts send to <code>{st.base_url || "(turn the phone door on: kbos remote tailscale)"}/api/phone/…</code></div>
        <div className="small"><BookOpen size={12} /> Set up the three Shortcuts (Save to KBOS, KBOS sync, KBOS reminders): <code>docs/connect/iphone.md</code></div>
      </div>
    </div>
  );
}
