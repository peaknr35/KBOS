import { useEffect, useState } from "react";
import { Scale } from "lucide-react";
import { api } from "../lib/api";
import { usd } from "../lib/format";

/** M50: how much intelligence each model gives per dollar, and how many words it takes — measured on your own evals
 *  and your own use, never taken from a leaderboard. */
export function ModelScoreboard() {
  const [d, setD] = useState<any>(null);
  useEffect(() => { api("/api/evals/scoreboard").then(setD).catch(() => {}); }, []);   // quiet on purpose: an extra panel; the screen it sits in reports a server that can't be reached
  if (!d || (!d.evals.length && !d.usage.length)) return null;
  return (
    <div className="card">
      <h3><Scale size={15} /> Model value</h3>
      <p className="small muted">Pass rate on the offline suite per dollar, and output tokens per task. Compare models with
        <code> kbos eval compare --models "a,b"</code>; apply one with <code>kbos models use &lt;role&gt; &lt;provider/model&gt;</code>.</p>
      {d.evals.length > 0 && (
        <table className="table">
          <thead><tr><th>Model</th><th>Passed</th><th>Per $</th><th>$ / task</th><th>Out tokens / task</th></tr></thead>
          <tbody>{d.evals.map((r: any) => (
            <tr key={r.model}>
              <td>{r.model}</td><td>{Math.round(r.pass_rate * 100)}%</td>
              <td>{r.unpriced ? "price not set" : r.free ? "local, free" : r.pass_per_dollar ? Math.round(r.pass_per_dollar).toLocaleString() : "—"}</td>
              <td>{usd(r.cost_per_task)}</td><td>{r.output_tokens_per_task ?? "—"}</td>
            </tr>
          ))}</tbody>
        </table>
      )}
      {d.recommend && <p className="small"><b>Best value:</b> {d.recommend.model} — {d.recommend.why}</p>}
    </div>
  );
}
