import { useCallback, useRef } from "react";
import { create } from "zustand";

/** Floating panels you can drag anywhere on the screen (mouse or pen). Where you put each one is remembered in this
 *  browser only. A drag shorter than a few pixels is still a click, so buttons inside a panel keep working. */

type Offset = { x: number; y: number };
const KEY = "kbos.layout";

function load(): Record<string, Offset> {
  try { return JSON.parse(localStorage.getItem(KEY) || "{}") || {}; } catch { return {}; }
}
function save(o: Record<string, Offset>) {
  try { localStorage.setItem(KEY, JSON.stringify(o)); } catch { /* private window: layout lasts this visit */ }
}

export const useLayout = create<{ offsets: Record<string, Offset>; set: (id: string, o: Offset) => void; reset: () => void }>((set) => ({
  offsets: load(),
  set: (id, o) => set((s) => { const offsets = { ...s.offsets, [id]: o }; save(offsets); return { offsets }; }),
  reset: () => { save({}); set({ offsets: {} }); },
}));

const THRESHOLD = 4;
const MARGIN = 8;   // keep at least this much of the panel on screen

export function useMovable(id: string) {
  const offset = useLayout((s) => s.offsets[id]) || { x: 0, y: 0 };
  const setOffset = useLayout((s) => s.set);
  const moved = useRef(false);

  const onPointerDown = useCallback((e: React.PointerEvent<HTMLElement>) => {
    if (e.button !== 0 || e.pointerType === "touch") return;      // on phones panels stay put, so swipes still scroll
    if ((e.target as HTMLElement).closest("input, textarea, select, [data-no-drag]")) return;
    const el = e.currentTarget;
    const start = { x: e.clientX, y: e.clientY };
    const from = { ...offset };
    const rect = el.getBoundingClientRect();
    moved.current = false;
    const move = (ev: PointerEvent) => {
      let dx = ev.clientX - start.x, dy = ev.clientY - start.y;
      if (!moved.current && Math.hypot(dx, dy) < THRESHOLD) return;
      if (!moved.current) { moved.current = true; el.classList.add("dragging"); }
      dx = Math.max(MARGIN - rect.right, Math.min(window.innerWidth - MARGIN - rect.left, dx));
      dy = Math.max(-rect.top, Math.min(window.innerHeight - MARGIN - rect.top - 24, dy));
      setOffset(id, { x: Math.round(from.x + dx), y: Math.round(from.y + dy) });
    };
    const up = () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      el.classList.remove("dragging");
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  }, [id, offset.x, offset.y, setOffset]); // eslint-disable-line

  // a drag ends with a click on whatever was under the pointer: swallow it so the panel doesn't also toggle or navigate
  const onClickCapture = useCallback((e: React.MouseEvent) => {
    if (moved.current) { e.stopPropagation(); e.preventDefault(); moved.current = false; }
  }, []);

  return {
    onPointerDown,
    onClickCapture,
    style: (offset.x || offset.y ? { translate: `${offset.x}px ${offset.y}px` } : undefined) as React.CSSProperties | undefined,
  };
}
