"""Quick capture from the phone (M33): something shared to KBOS (a link, a note, a thought) lands in your notes.

"Remember …" / "Remember that …" is saved as a memory (your words, explicit). Anything else becomes a short note in
your knowledge base (source `capture`), searchable at once. Links are kept as text: nothing is fetched from the web."""

from __future__ import annotations

import re
from datetime import datetime

REMEMBER = re.compile(r"(?i)^\s*remember\b")
MAX_CHARS = 20_000


class CaptureError(ValueError):
    pass


def capture(svc, text: str = "", url: str = "", title: str = "") -> dict:
    text, url, title = (text or "").strip()[:MAX_CHARS], (url or "").strip()[:2000], " ".join((title or "").split())[:120]
    if url and url in text:
        url = ""                                   # Android shares the link inside the text too
    if not (text or url):
        raise CaptureError("nothing to capture: share some text or a link")
    if url and not re.match(r"(?i)^https?://", url):
        raise CaptureError("a link starts with http:// or https://")
    if text and REMEMBER.match(text) and not url:
        d = svc.memory.remember(text, source=("user", "capture"))
        return {"saved_as": "memory", "action": d.action, "memory_id": d.memory_id, "reason": d.reason}
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    head = title or (text.split("\n", 1)[0][:80] if text else url)
    body = "\n\n".join(x for x in (text, f"Link: {url}" if url else "") if x)
    r = svc.knowledge.ingest_text(f"Captured: {head}", f"# Captured: {head}\n\n{body}\n\n_Captured from your phone, {stamp}._",
                                  source="capture", source_id=f"capture-{datetime.now().strftime('%Y%m%d%H%M%S%f')}")
    return {"saved_as": "note", "document_id": r["document_id"], "title": f"Captured: {head}"}
