import { useState } from "react";
import { ClipboardCopy, Download, ExternalLink, FileDown, Share2 } from "lucide-react";
import { api } from "../lib/api";
import { download } from "../lib/format";
import type { EvidenceItem } from "../lib/types";
import { Menu, toast } from "./ui";

/** Ensure the report ends with a properly formatted Sources section (chat answers don't have one yet). */
export function withSources(markdown: string, sources: EvidenceItem[] = []): string {
  if (/\n## Sources/.test(markdown)) return markdown;
  const cited = Array.from(new Set(markdown.match(/\[S\d+\]/g) || [])).map((s) => s.slice(1, -1));
  const items = sources.filter((s) => cited.includes(s.id));
  if (!items.length) return markdown;
  const lines = items.map((s) => {
    const date = s.date ? ` (${s.date.slice(0, 10)})` : "";
    return s.location.startsWith("http") ? `- **[${s.id}]** [${s.title || s.location}](${s.location})${date}` : `- **[${s.id}]** ${s.title} — \`${s.location}\`${date}`;
  });
  return `${markdown}\n\n## Sources\n${lines.join("\n")}`;
}

/** Google Docs export: real Doc when Google is connected on the server; otherwise rich copy-paste or an .html Docs can open. */
export function ExportMenu({ title, markdown, sources }: { title: string; markdown: string; sources?: EvidenceItem[] }) {
  const [busy, setBusy] = useState(false);
  const full = withSources(markdown, sources);

  const toDocs = async () => {
    setBusy(true);
    try {
      const out = await api<{ url: string | null; html: string | null }>("/api/export/gdocs", { body: { title, markdown: full } });
      if (out.url) {
        window.open(out.url, "_blank", "noopener");
        toast(<>Created Google Doc — <a href={out.url} target="_blank" rel="noreferrer">open</a></>, "ok");
      } else if (out.html) {
        await copyRich(out.html, full);
        toast(<>Copied with formatting. Paste into a new Google Doc (<a href="https://docs.new" target="_blank" rel="noreferrer">docs.new</a>). Connect Google in Settings to create Docs directly.</>, "ok");
      }
    } catch (e: any) {
      toast(e.message, "bad");
    } finally {
      setBusy(false);
    }
  };

  const downloadHtml = async () => {
    const out = await api<{ html: string | null; url: string | null }>("/api/export/gdocs", { body: { title, markdown: full } }).catch(() => null);
    if (out?.html) download(`${slug(title)}.html`, out.html, "text/html");
    else if (out?.url) window.open(out.url, "_blank");
  };

  return (
    <Menu trigger={<button className="btn btn-sm" disabled={busy}><Share2 size={14} /> Export</button>}>
      <button className="menu-item" onClick={toDocs}><ExternalLink size={15} /> Export to Google Docs</button>
      <button className="menu-item" onClick={() => copyRich(null, full).then(() => toast("Copied markdown", "ok"))}><ClipboardCopy size={15} /> Copy markdown</button>
      <button className="menu-item" onClick={() => download(`${slug(title)}.md`, full, "text/markdown")}><FileDown size={15} /> Download .md</button>
      <button className="menu-item" onClick={downloadHtml}><Download size={15} /> Download .html (opens in Docs/Word)</button>
    </Menu>
  );
}

async function copyRich(html: string | null, text: string) {
  if (html && "ClipboardItem" in window) {
    await navigator.clipboard.write([new ClipboardItem({ "text/html": new Blob([html], { type: "text/html" }), "text/plain": new Blob([text], { type: "text/plain" }) })]);
  } else {
    await navigator.clipboard.writeText(text);
  }
}

const slug = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 60) || "report";
