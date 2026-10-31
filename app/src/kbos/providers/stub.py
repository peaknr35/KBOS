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
            # A team seat owes files (runtime/teams.py): write each one once ("STUB_SKIP_OUTPUTS" in the brief = don't).
            owed = re.search(r"Deliver these files with write_output \(whole file each time\): (.+?)\. They are", last)
            if owed and "- write_output(" in req.system and "STUB_SKIP_OUTPUTS" not in last:
                for name in (n.strip() for n in owed.group(1).split(",")):
                    concrete = name.replace("*", "01")
                    if f"saved {concrete}" not in last:
                        return json.dumps({"thought": f"Writing {concrete}", "tool": "write_output",
                                           "args": {"path": concrete, "content": f"# {concrete}\n\nDraft from the stub provider."}})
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
        if req.json_mode and "Respond with a COUNCIL CARD JSON" in rules:
            return self._council_card(last, hits)
        if req.json_mode and "Respond with a JUDGE JSON" in rules:   # the KBOS Loop's judge: scores rise each round
            n = int((re.findall(r"^ROUND:\s*(\d+)", last, re.M) or [1])[-1])   # the last one: drafts may quote earlier rounds
            score = 60 if "STUB_STALL" in last else min(100, 39 + 15 * n)
            return json.dumps({"score": score, "pass": score >= 85, "summary": f"Round {n} draft graded {score}/100.",
                               "issues": [] if score >= 85 else [{"what": f"Opening line is too generic (round {n})",
                                                                   "where": "first line", "fix": "lead with the reader's problem"}]})
        if req.json_mode and "Respond with a LAB ANSWER JSON" in rules:   # Context Lab (lab/): cite the first line it sees
            doc = re.search(r'<document id="([^"]+)">\n(.+?)\n</document>', last, re.S)
            if not doc:
                return json.dumps({"answer": "The documents don't say.", "abstain": True, "verdict": "", "facts": [], "blocking": []})
            line = next((x.strip() for x in doc.group(2).splitlines() if x.strip() and not x.lstrip().startswith("#")), "")
            return json.dumps({"answer": line[:200], "abstain": False, "verdict": "",
                               "facts": [{"key": "first_line", "value": line[:80], "source_id": doc.group(1), "quote": line[:80]}],
                               "blocking": []})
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

    @staticmethod
    def _council_card(prompt: str, hits) -> str:
        """A seat's card for the council (runtime/council.py): the money seat and the devil's advocate lean against."""
        seat = (re.search(r"^SEAT:\s*(\S+)", prompt, re.M) or [None, "seat"])[1]
        options = re.findall(r"^[A-I]\.\s+(.+)$", prompt.split("OPTIONS", 1)[-1].split("\n\n", 1)[0], re.M)
        against = seat in ("money", "devils-advocate")
        scores = {o: (5 if against else 7) if i == 0 else (6 if against else 3) if i == len(options) - 1 else 5
                  for i, o in enumerate(options)}
        cite = hits[0][0] if hits else "reasoning"
        return json.dumps({"stance": "Conditional yes" if against else "Yes", "option_scores": scores,
                           "pillar_score": 5 if against else 7, "confidence": 3, "ruin_risk": "none", "door": "two-way",
                           "call": f"{options[0] if options else 'Do it'}, carefully" if against else f"{options[0] if options else 'Do it'}",
                           "why": [{"point": "The owner's notes support this.", "cite": cite}],
                           "risk": "Cash runs short before it pays back." if against else "It takes longer than planned.",
                           "change_mind": "A real customer paying for it in the first month.", "this_week": "Run the cheapest test.",
                           "question": "What does success look like by when?"})

    async def _stream(self, req: ChatRequest) -> AsyncIterator[Chunk]:
        text = self._answer(req)
        for word in re.findall(r"\S+\s*", text):
            yield Chunk(delta=word)
        tin = (len(req.system) + sum(len(m["content"]) for m in req.messages)) // 4  # whole prompt, like real providers
        yield Chunk(completion=Completion(text, self.name, self.model_for(req), tin, len(text) // 4, 1, 0.0))
