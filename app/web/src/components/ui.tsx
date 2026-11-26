import { useEffect, useRef, useState, type KeyboardEvent as ReactKeyboardEvent, type ReactNode } from "react";
import { create } from "zustand";
import { AlertTriangle, Loader2, X } from "lucide-react";
import { Link, useLocation } from "react-router-dom";
import { exit } from "../lib/motion";

// ---------- toasts ----------
interface Toast { id: number; text: ReactNode; kind?: "ok" | "bad" | "info" }
const useToasts = create<{ items: Toast[]; push: (t: Omit<Toast, "id">) => void; drop: (id: number) => void }>((set) => ({
  items: [],
  push: (t) => {
    const id = Date.now() + Math.random();
    set((s) => ({ items: [...s.items, { ...t, id }] }));
    setTimeout(() => set((s) => ({ items: s.items.filter((x) => x.id !== id) })), 4500);
  },
  drop: (id) => set((s) => ({ items: s.items.filter((x) => x.id !== id) })),
}));
export const toast = (text: ReactNode, kind: Toast["kind"] = "info") => useToasts.getState().push({ text, kind });

export function Toasts() {
  const { items, drop } = useToasts();
  return (
    <div className="toasts">
      {items.map((t) => (
        <div key={t.id} className="toast">
          <span className={`dot ${t.kind === "ok" ? "dot-ok" : t.kind === "bad" ? "dot-bad" : ""}`} style={{ marginTop: 7 }} />
          <div style={{ flex: 1 }}>{t.text}</div>
          <button className="btn btn-ghost btn-icon btn-sm" onClick={() => drop(t.id)} aria-label="Dismiss"><X size={14} /></button>
        </div>
      ))}
    </div>
  );
}

// ---------- modal ----------
export function Modal({ title, onClose: done, children, wide }: { title: ReactNode; onClose: () => void; children: ReactNode; wide?: boolean }) {
  const bg = useRef<HTMLDivElement>(null);
  const closing = useRef(false);
  const onClose = () => {                       // fade out first (lib/motion.ts), then really close
    if (closing.current) return;
    closing.current = true;
    (bg.current ? exit(bg.current) : Promise.resolve()).then(done);
  };
  useEffect(() => {
    const k = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [done]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div className="modal-bg" role="presentation" onClick={onClose} ref={bg}>
      <div className="modal" role="dialog" aria-modal="true" style={wide ? { width: "min(1200px, 100%)" } : undefined} onClick={(e) => e.stopPropagation()}>
        <div className="modal-head">
          <div style={{ flex: 1, minWidth: 0 }} className="ellipsis">{title}</div>
          <button className="btn btn-ghost btn-icon btn-sm" onClick={onClose} aria-label="Close"><X size={16} /></button>
        </div>
        {children}
      </div>
    </div>
  );
}

// ---------- pressable: a clickable row that works like a button (keyboard focus, Enter, Space) ----------
export function pressable(fn: () => void) {
  return {
    role: "button" as const, tabIndex: 0, onClick: fn,     // cursor + focus ring: styles.css [role="button"]
    onKeyDown: (e: ReactKeyboardEvent) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); fn(); } },
  };
}

// ---------- dropdown menu ----------
export function Menu({ trigger, children }: { trigger: ReactNode; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const close = (e: MouseEvent) => ref.current && !ref.current.contains(e.target as Node) && setOpen(false);
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);
  return (
    <div className="menu" ref={ref}>
      <span {...pressable(() => setOpen(!open))} aria-haspopup="menu" aria-expanded={open}>{trigger}</span>
      {open && <div className="menu-pop" role="menu" onClick={() => setOpen(false)}>{children}</div>}
    </div>
  );
}

export function StatusDot({ status }: { status: string }) {
  const cls = status === "running" || status === "streaming" ? "dot-run"
    : status === "done" ? "dot-ok"
    : status === "awaiting_input" || status === "blocked" ? "dot-warn"
    : status === "failed" || status === "error" ? "dot-bad" : "";
  return <span className={`dot ${cls}`} />;
}

export function StatusBadge({ status }: { status: string }) {
  const cls = status === "done" ? "badge-ok" : status === "failed" || status === "error" ? "badge-bad"
    : status === "awaiting_input" || status === "blocked" ? "badge-warn" : status === "running" ? "badge-accent" : "";
  const label = status === "awaiting_input" ? "needs you" : status.replace("_", " ");
  return <span className={`badge ${cls}`}><StatusDot status={status} />{label}</span>;
}

export function Empty({ icon, title, children }: { icon?: ReactNode; title: string; children?: ReactNode }) {
  return (
    <div className="empty">
      {icon}
      <h3>{title}</h3>
      <div>{children}</div>
    </div>
  );
}

// ---------- a load that failed: says so, with a Retry (use with lib/useLoad.ts). Never show an empty state instead. ----------
export function LoadError({ what, error, retry, busy }: { what: string; error: string; retry: () => void; busy?: boolean }) {
  return (
    <div className="error-box row" role="alert" style={{ flexWrap: "nowrap", gap: 10, marginBottom: 10, textAlign: "left" }}>
      <AlertTriangle size={15} style={{ flex: "none" }} />
      <div style={{ flex: 1, minWidth: 0, wordBreak: "break-word" }}><b>Couldn't load {what}.</b> {error}</div>
      <button className="btn btn-sm" style={{ flex: "none" }} disabled={busy} onClick={retry}>
        {busy && <Loader2 size={13} className="spin" />} Retry
      </button>
    </div>
  );
}

// ---------- the catch-all route: an address no screen answers to ----------
export function NotFound() {
  const { pathname } = useLocation();
  return (
    <div className="page">
      <Empty title="Nothing at this address">
        <div>There is no screen at <code>{pathname}</code>. Pick one from the rail, or go back.</div>
        <Link className="btn btn-primary" style={{ marginTop: 12, display: "inline-flex" }} to="/">Back to the brain</Link>
      </Empty>
    </div>
  );
}
