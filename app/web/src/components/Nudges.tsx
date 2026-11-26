import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Bell, CalendarClock, Check, Clock, Hourglass, Repeat2, Sun, ThumbsDown } from "lucide-react";
import { api } from "../lib/api";
import { onActivity } from "../brain/feed";
import { useListIn } from "../lib/motion";
import { toast } from "./ui";

type Action = { type: string; label?: string; tier?: string; done?: boolean };
type Nudge = { id: number; kind: string; title: string; body: string; urgent: boolean; status: string; actions: Action[] };
type NudgeList = { nudges: Nudge[]; held: number; on: boolean; digests: string[] };

const ICON: Record<string, typeof Bell> = { promise: Check, waiting: Hourglass, meeting: CalendarClock, pattern: Repeat2, digest: Sun };

/** What KBOS says on its own (M47): the top nudge under the greeting, the rest one tap away. Urgent ones also pop up
 *  as a browser notification while a KBOS tab is open (after you allow it once). */
export function Nudges() {
  const [d, setD] = useState<NudgeList | null>(null);
  const [all, setAll] = useState(false);
  const [open, setOpen] = useState<number | null>(null);
  const root = useRef<HTMLDivElement>(null);
  const nav = useNavigate();
  useListIn(root, ".nudge", [d, all]);
  const load = () => api<NudgeList>("/api/nudges").then(setD).catch(() => {});   // quiet on purpose: home extras; a server that can't be reached already shows in the App banner
  useEffect(() => {
    load();
    return onActivity((e) => {
      if (e.type !== "nudge") return;
      load();
      if (e.data?.browser && "Notification" in window && Notification.permission === "granted" && document.visibilityState !== "visible") {
        try { new Notification(`KBOS: ${e.message}`, { body: e.data?.body || "", tag: `nudge-${e.data?.id}` }); } catch { /* not allowed here */ }
      }
    });
  }, []);
  if (!d || !d.on || (!d.nudges.length && !d.held)) return null;

  const answer = async (n: Nudge, answer: string, index = 0) => {
    try {
      const r = await api<Nudge & { open?: string; body?: string }>(`/api/nudges/${n.id}`, { body: { answer, index } });
      if (answer === "less") toast("Fewer like this from now on");
      if (answer === "later") toast("I'll bring it back later");
      if (r.open) nav(r.open);
      if (answer === "do" && r.body && !r.open) setOpen(n.id);
      load();
    } catch (e: any) { toast(e.message, "bad"); }
  };
  const canAsk = "Notification" in window && Notification.permission === "default";
  const shown = all ? d.nudges : d.nudges.slice(0, 1);

  return (
    <div className="nudges" ref={root} aria-label="KBOS has something to tell you">
      {shown.map((n) => {
        const Icon = ICON[n.kind] || Bell;
        const acts = n.actions.map((a, i) => ({ a, i })).filter(({ a }) => !a.done);
        return (
          <div key={n.id} className={`nudge ${n.urgent ? "urgent" : ""}`}>
            <button className="nudge-line" onClick={() => setOpen(open === n.id ? null : n.id)} aria-expanded={open === n.id}>
              <Icon size={14} aria-hidden /> <span>{n.title}</span>
            </button>
            {open === n.id && n.body && <p className="nudge-body">{n.body}</p>}
            <div className="nudge-acts">
              {acts.map(({ a, i }) => (
                <button key={i} className={`btn btn-sm ${i === 0 ? "btn-primary" : ""}`} onClick={() => answer(n, "do", i)}
                  title={a.tier === "high" ? "Starts an agent: this can spend from your daily budget" : undefined}>{a.label || "Do it"}</button>
              ))}
              {n.kind === "promise" && !acts.some(({ a }) => a.type === "done") && <button className="btn btn-sm" onClick={() => answer(n, "done")}>Done</button>}
              <button className="btn btn-sm btn-ghost" onClick={() => answer(n, "later")} title="Bring it back in a few hours"><Clock size={13} /> Later</button>
              <button className="btn btn-sm btn-ghost" onClick={() => answer(n, "less")} title="Say fewer things like this"><ThumbsDown size={13} /> Less of this</button>
            </div>
          </div>
        );
      })}
      <div className="nudge-foot">
        {d.nudges.length > 1 && <button className="link" onClick={() => setAll(!all)}>{all ? "Show less" : `${d.nudges.length - 1} more`}</button>}
        {d.held > 0 && <span className="muted">{d.held} saved for {d.digests.length ? `the ${d.digests.length > 1 ? "next" : ""} digest` : "later"}</span>}
        {canAsk && <button className="link" onClick={() => Notification.requestPermission().then(() => load())}><Bell size={12} /> Alert me in the browser</button>}
      </div>
    </div>
  );
}
