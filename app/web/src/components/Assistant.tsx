import { useEffect, useRef, useState } from "react";
import { useGlideNumber, useListIn } from "../lib/motion";
import { useNavigate } from "react-router-dom";
import { ArrowRight, CheckCircle2, CircleDot } from "lucide-react";
import { api } from "../lib/api";
import { onActivity } from "../brain/feed";
import { Nudges } from "./Nudges";
import { VoiceBar } from "./VoiceBar";
import { useSettings } from "../store/settings";

/** The home screen's voice (M46): what matters now, what needs you, and how today's loop is going — calm, readable,
 *  one focus. Everything comes from the briefing (/api/memory/today); nothing here is decorative. */
export function Assistant() {
  const addons = useSettings((s) => s.config?.addons);
  const voiceOn = !!addons && (addons.includes("voice") || addons.includes("all"));   // Slim Core (M68): voice is an add-on
  const [b, setB] = useState<any>(null);
  const nav = useNavigate();
  const root = useRef<HTMLElement>(null);
  const doneRef = useRef<HTMLSpanElement>(null);
  useListIn(root, ".assistant-need", [b]);
  useGlideNumber(doneRef, (b?.daily_loop || []).filter((x: any) => x.done).length);
  useEffect(() => {
    const load = () => api("/api/memory/today").then(setB).catch(() => {});
    load();
    let timer: ReturnType<typeof setTimeout> | null = null;
    const off = onActivity((e) => {
      if (timer || !["memory", "insight", "done", "question", "board", "decision", "feedback", "sleep"].includes(e.type)) return;
      timer = setTimeout(() => { timer = null; load(); }, 800);
    });
    return () => { off(); if (timer) clearTimeout(timer); };
  }, []);
  if (!b) return null;

  const hour = new Date().getHours();
  const greet = hour < 5 ? "Working late." : hour < 12 ? "Good morning." : hour < 18 ? "Good afternoon." : "Good evening.";
  const needs = [
    ...(b.pending_questions || []).slice(0, 2).map((q: any) => ({ key: q.task_id, text: `A ${q.role} asks: ${q.question}`, to: "/workers" })),
    ...(b.board_waiting || []).slice(0, 2).map((c: any) => ({ key: c.id, text: `Waiting on you: ${c.title}`, to: "/board" })),
    ...(b.decisions_due || []).slice(0, 1).map((d: any) => ({ key: d.id, text: `Decision to review: ${d.title}`, to: "/today" })),
  ];
  const loop = b.daily_loop || [];
  const nextStep = loop.find((x: any) => !x.done);

  return (
    <section className="assistant fade" aria-label="What matters now" ref={root}>
      <p className="assistant-greet">{greet}</p>
      <h1 className="assistant-focus">{b.suggested_focus}</h1>
      <Nudges />
      {voiceOn && <VoiceBar />}
      {needs.length > 0 && (
        <div className="assistant-needs">
          {needs.map((n) => (
            <button key={n.key} className="assistant-need" onClick={() => nav(n.to)}>
              <CircleDot size={14} aria-hidden /> <span>{n.text}</span> <ArrowRight size={14} aria-hidden />
            </button>
          ))}
        </div>
      )}
      {loop.length > 0 && (
        <button className="assistant-loop" onClick={() => nav("/today")} title="Today's loop: what turns this into your brain">
          <CheckCircle2 size={14} aria-hidden /> Today <span ref={doneRef} /> of {loop.length}
          {nextStep && <span className="muted"> · next: {nextStep.label.toLowerCase()}</span>}
        </button>
      )}
    </section>
  );
}
