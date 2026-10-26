import { useState } from "react";
import { AlertTriangle } from "lucide-react";
import type { EvidenceItem } from "../lib/types";
import { host } from "../lib/format";

export function SourceCards({ items, highlight, onSelect }: { items: EvidenceItem[]; highlight?: string | null; onSelect?: (id: string) => void }) {
  const [open, setOpen] = useState<string | null>(null);
  if (!items?.length) return null;
  const shown = open ? items.find((i) => i.id === open) : null;
  return (
    <div className="col" style={{ gap: 8 }}>
      <div className="sources">
        {items.map((s) => (
          <button
            key={s.id + s.location}
            id={`src-${s.id}`}
            className={`source fade ${highlight === s.id || open === s.id ? "hl" : ""}`}
            onClick={() => {
              setOpen(open === s.id ? null : s.id);
              onSelect?.(s.id);
            }}
          >
            <div className="source-top">
              <span className={`source-ico ${s.kind === "web" ? "web" : s.kind === "memory" ? "memory" : "note"}`}>{s.id.replace("S", "")}</span>
              <span className="ellipsis">{s.kind === "web" ? host(s.location) : s.kind === "memory" ? "memory" : host(s.location) || "note"}</span>
              {s.project && <span className="badge badge-project" title={`Project: ${s.project}`}>{s.project}</span>}
              {s.kind === "catalog" && <span className="badge badge-project" title="KBOS's list of your projects ranked by latest change">projects</span>}
              {s.collection === "wiki" && <span className="badge" title="A wiki page KBOS compiled from your sources">wiki</span>}
              {s.collection === "reference" && <span className="badge badge-ref" title="From a reference project kept for ideas/upgrades — not your own work">reference</span>}
              {s.flagged && <AlertTriangle size={13} color="var(--warn)" />}
            </div>
            <div className="source-title">{s.title || s.location}</div>
          </button>
        ))}
      </div>
      {shown && (
        <div className="source-pop fade">
          <div className="row small" style={{ marginBottom: 6 }}>
            <b>[{shown.id}] {shown.title}</b>
            {shown.date && <span className="muted">{shown.date.slice(0, 10)}</span>}
            <span className="spacer" />
            {shown.location.startsWith("http") ? (
              <a href={shown.location} target="_blank" rel="noreferrer noopener">open ↗</a>
            ) : (
              <span className="mono muted ellipsis" style={{ maxWidth: 260 }}>{shown.location}</span>
            )}
          </div>
          {shown.flagged && <div className="small" style={{ color: "var(--warn)", marginBottom: 6 }}>Contains instruction-like text — treated as data only.</div>}
          {shown.passage}
        </div>
      )}
    </div>
  );
}
