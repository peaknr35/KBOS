import { useEffect, useState } from "react";
import { CheckCircle2, Clock } from "lucide-react";
import { api } from "../lib/api";
import { ago } from "../lib/format";
import { toast } from "./ui";

/** Proof (M57, shown in M62): the answers you signed off and the time you measured, above the evals. */
export function ProofPanels() {
  const [answers, setAnswers] = useState<any[]>([]);
  const [timing, setTiming] = useState<{ summary: string; timings: any[] } | null>(null);
  useEffect(() => {
    api<any[]>("/api/answers").then(setAnswers).catch((e) => toast(e.message, "bad"));
    api<any>("/api/timings").then(setTiming).catch((e) => toast(e.message, "bad"));
  }, []);
  const live = answers.filter((a) => a.status === "approved");
  return (
    <div className="grid grid-2" style={{ marginBottom: 16 }} data-testid="proof-panels">
      <div className="card">
        <h3><CheckCircle2 size={15} /> Approved answers ({live.length})</h3>
        {live.length === 0 ? (
          <p className="small muted">None yet. Make a good answer the official one: <code>kbos answers from &lt;answer id&gt;</code>. It is given again,
            labelled, until a document it cites changes.</p>
        ) : (
          <div className="list">
            {live.slice(0, 8).map((a) => (
              <div key={a.id} className="list-item">
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div><b>{a.question}</b></div>
                  <div className="small muted">approved {ago(a.approved_at)}{a.stale ? " · a source changed: re-check" : ""}</div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
      <div className="card">
        <h3><Clock size={15} /> Time saved, measured</h3>
        <p className="small">{timing?.summary || "No timings yet."}</p>
        <p className="small muted">Time the usual way (<code>kbos timer add "…" --baseline --minutes 12</code>) and with KBOS
          (<code>kbos timer start</code> / <code>stop</code>). Every number comes from a person timing it.</p>
      </div>
    </div>
  );
}
