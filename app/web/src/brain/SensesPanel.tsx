import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { ago } from "../lib/format";
import { toast } from "../components/ui";
import { useBrainNav } from "./bus";
import { onActivity } from "./feed";

type Sense = { latest: { text: string; at: string | null }[]; hour: number; nothing: boolean; source: string };
type Senses = Record<"sight" | "hearing" | "touch" | "taste" | "smell", Sense> & { brain: string };
type Learning = { days: { day: string; documents: number; memories: number; work: number }[]; recent: { text: string; at: string }[] };

const ROWS: [keyof Omit<Senses, "brain">, string, string][] = [
  ["sight", "👁", "Sees"], ["hearing", "👂", "Hears"], ["touch", "✋", "Touches"], ["taste", "👅", "Tastes"], ["smell", "👃", "Smells"],
];

/** The SENSES tab (M41): what the brain on screen sees, hears, touches, tastes and smells — its latest real items,
 *  never made up — what it learned over 30 days, and (for a folder's brain) a button to let it think once. */
export function SensesPanel() {
  const id = useBrainNav((s) => s.id);
  const [s, setS] = useState<Senses | null>(null);
  const [l, setL] = useState<Learning | null>(null);
  const [busy, setBusy] = useState(false);
  const load = () => {
    api<Senses>(`/api/brains/senses?id=${encodeURIComponent(id)}`).then(setS).catch(() => setS(null));
    api<Learning>(`/api/brains/learning?id=${encodeURIComponent(id)}`).then(setL).catch(() => setL(null));
  };
  useEffect(() => {
    load();
    let t: ReturnType<typeof setTimeout> | null = null;
    return onActivity((e) => {                     // refreshed by real events only, a few seconds apart at most
      if (["step", "usage", "context", "stage"].includes(e.type) || t) return;
      t = setTimeout(() => { t = null; load(); }, 2500);
    });
  }, [id]); // eslint-disable-line

  const think = async () => {
    setBusy(true);
    try {
      const r = await api<{ text: string }>(`/api/brains/think?id=${encodeURIComponent(id)}`, { method: "POST" });
      toast(`Thought: ${r.text.slice(0, 120)}`, "ok");
      load();
    } catch (e: any) { toast(e.message, "bad"); } finally { setBusy(false); }
  };
  const days = l?.days || [];
  const peak = Math.max(1, ...days.map((d) => d.documents + d.memories + d.work));

  return (
    <div className="thought-stream senses">
      {!s ? <div className="muted small">Reading the senses…</div> : ROWS.map(([k, icon, verb]) => (
        <div key={k} className="sense-row" title={`From ${s[k].source}`}>
          <span className="sense-icon">{icon}</span>
          <div style={{ flex: 1, minWidth: 0 }}>
            <small>{verb}{s[k].hour ? ` · ${s[k].hour} in the last hour` : ""}</small>
            {s[k].nothing ? <div className="muted">nothing yet</div> : s[k].latest.map((x, i) => (
              <div key={i} className="ellipsis">{x.text}{x.at ? <span className="muted"> · {ago(x.at)}</span> : null}</div>
            ))}
          </div>
        </div>
      ))}
      {days.length > 0 && (
        <div className="sense-row" title="Documents imported, memories saved and work finished, per day (30 days)">
          <span className="sense-icon">🌱</span>
          <div style={{ flex: 1 }}>
            <small>Learned over 30 days</small>
            <div className="spark">{days.map((d) => <i key={d.day} title={`${d.day}: ${d.documents} docs, ${d.memories} memories, ${d.work} work`}
              style={{ height: `${Math.max(6, ((d.documents + d.memories + d.work) / peak) * 100)}%` }} />)}</div>
          </div>
        </div>
      )}
      {id !== "all" && (
        <button className="btn btn-sm" disabled={busy} onClick={think} title="One call to your local model over this brain's newest material">
          {busy ? "Thinking…" : "Let this brain think once"}
        </button>
      )}
      <div className="panel-note">Every sense is a real item with its source; "nothing yet" when there's none.</div>
    </div>
  );
}
