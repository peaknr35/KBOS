"""Offline deterministic provider. Lets tests, evals, and first-run demos work with no keys.

It understands the KBOS prompt conventions just enough to behave sensibly:
- turn-loop prompts ("Respond with a JSON action") → finishes with a summary of the evidence it was shown
- grounded answers → quotes the first evidence passage with its citation id, or abstains
- JSON-mode requests → a minimal JSON object
"""

from __future__ import annotations

import json
import re
from typing import AsyncIterator

from .base import ChatRequest, Chunk, Completion, Provider

EVIDENCE_RE = re.compile(r"\[(S\d+)\][^\n]*\n(.+?)(?=\n\[S\d+\]|\n</evidence>|\Z)", re.S)


class StubProvider(Provider):
    def _answer(self, req: ChatRequest) -> str:
        prompt = req.system + "\n" + "\n".join(m["content"] for m in req.messages)
        last = req.messages[-1]["content"] if req.messages else ""
        hits = EVIDENCE_RE.findall(prompt)
        # Decide the mode from KBOS's own instructions only — ingested notes (evidence/memory) may contain any phrase.
        rules = re.sub(r"<(evidence|memory)>.*?</\1>", "", prompt, flags=re.S)
        if req.json_mode and "Respond with a JSON action." in rules:
            hits = EVIDENCE_RE.findall("\n".join(m["content"] for m in req.messages))  # evidence lives in the task, not the rules
            # Turn loop: search once if a search tool is available and nothing has been observed yet, then finish.
            if "Observations so far" not in last:
                for tool in ("kb_search", "web_search"):
                    if f"- {tool}(" in req.system:
                        q = re.search(r"^Question:\s*(.+)$", last, re.M)
                        query = (q.group(1) if q else last.splitlines()[-1] if last else "")[:200]
                        return json.dumps({"thought": f"Searching with {tool}", "tool": tool, "args": {"query": query}})
            summary = " ".join(f"{h[1].strip()[:200]} [{h[0]}]" for h in hits[:3]) or "No evidence was available."
            goal = re.search(r"^Goal from the user:\s*\n(.+)$", last, re.M)
            return json.dumps({"thought": "Writing my final output", "final": {
                "title": (goal.group(1)[:80] if goal else "Research"), "objective": goal.group(1) if goal else "",
                "questions": [goal.group(1)[:300]] if goal else [], "summary": summary, "markdown": summary,
                "findings": [{"claim": h[1].strip()[:200], "sources": [h[0]]} for h in hits[:3]], "passed": True, "issues": []}})
        if req.json_mode:
            return json.dumps({"ok": True, "echo": last[:200]})
        if "<evidence>" in prompt:
            block = prompt[prompt.rfind("<evidence>"):]
            hits = EVIDENCE_RE.findall(block[: block.find("</evidence>") + len("</evidence>")])
            if not hits:
                return "I don't have enough information in your knowledge base to answer that."
            sid, text = hits[0]
            return f"Based on your notes: {text.strip()[:400]} [{sid}]"
        return f"(stub) You said: {last[:400]}"

    async def _stream(self, req: ChatRequest) -> AsyncIterator[Chunk]:
        text = self._answer(req)
        for word in re.findall(r"\S+\s*", text):
            yield Chunk(delta=word)
        tin = (len(req.system) + sum(len(m["content"]) for m in req.messages)) // 4  # whole prompt, like real providers
        yield Chunk(completion=Completion(text, self.name, self.model_for(req), tin, len(text) // 4, 1, 0.0))
