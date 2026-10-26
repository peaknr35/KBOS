import { Bot, CheckCircle2, FileText, HelpCircle, Package, Search, Wrench, XCircle, Activity, ListChecks } from "lucide-react";
import type { RunEvent, Stage } from "../lib/types";

export const STAGES: { key: Stage; label: string }[] = [
  { key: "planning", label: "Planning" },
  { key: "researching", label: "Researching" },
  { key: "writing", label: "Writing" },
  { key: "verifying", label: "Verifying" },
  { key: "final_report", label: "Report" },
];

export function StageBar({ stage, done }: { stage?: Stage | null; done?: boolean }) {
  const idx = STAGES.findIndex((s) => s.key === stage);
  return (
    <div className="stagebar">
      {STAGES.map((s, i) => {
        const state = done || i < idx ? "done" : i === idx ? (s.key === "final_report" ? "done" : "active") : "";
        return (
          <div key={s.key} className={`stage ${state}`}>
            <div className="bar" />
            <span>{s.label}</span>
          </div>
        );
      })}
    </div>
  );
}

const ICON: Record<string, any> = {
  stage: Activity, status: Bot, step: ListChecks, tool: Wrench, source: FileText, question: HelpCircle,
  artifact: Package, error: XCircle, done: CheckCircle2, spec: FileText, final_report: CheckCircle2,
};

function toolIcon(e: RunEvent) {
  if (e.type === "tool" && /search/.test(e.message)) return Search;
  return ICON[e.type] || Bot;
}

/** Observable execution — what the agents are doing — grouped by stage. Not a transcript of private reasoning. */
export function Timeline({ events, compact }: { events: RunEvent[]; compact?: boolean }) {
  const shown = events.filter((e) => e.type !== "usage" && !(compact && e.type === "step" && /deciding next action/.test(e.message)));
  let lastStage: string | null | undefined = undefined;
  return (
    <div className="timeline">
      {shown.map((e, i) => {
        const Icon = toolIcon(e);
        const header = e.stage && e.stage !== lastStage ? e.stage : null;
        lastStage = e.stage ?? lastStage;
        const who = e.data?.persona || e.data?.role;
        return (
          <div key={(e.id ?? i) + e.type}>
            {header && <div className="tl-group">{STAGES.find((s) => s.key === header)?.label || header}</div>}
            <div className="tl-item">
              <span className={`tl-ico ${e.type}`}><Icon size={13} /></span>
              <div className="tl-msg">
                {who && e.type !== "stage" && <span className="tl-who">{who} · </span>}
                {e.message}
              </div>
              <span className="tl-time">{e.created_at ? e.created_at.slice(11, 19) : ""}</span>
            </div>
          </div>
        );
      })}
    </div>
  );
}
