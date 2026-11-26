"""Call and meeting transcripts (M73 part 6): a transcript file becomes a proposed meeting with proposed actions.

Any recorder's export works (plain `Name: text`, `**Name:** text`, WebVTT or SRT with speaker names). Reading is done
by rules in code, so the transcript is only ever data: no model sees it, and nothing in it can give an instruction.
Every result is a proposal (source `transcript`): the meeting, its people and each action wait for the owner's yes
in `kbos memory review`. Nothing about a person is created until then.

Actions are found from a speaker committing to something ("I'll send…", "I will…", "let me…", "I'm going to…"). The
owner's own lines (`--me "<your name>"`) become what you owe; another speaker's become what they owe you.
"""

from __future__ import annotations

import re
from pathlib import Path

from . import vocab as V
from .store import ME, NEW_ACTION, NEW_MEETING, THEM, World

TIMESTAMP = re.compile(r"^\s*(\d+\s*$|\d{1,2}:\d{2}(:\d{2})?([.,]\d+)?\s*-->.*$|WEBVTT.*$|NOTE\b.*$)")
VTT_VOICE = re.compile(r"^<v\s+([^>]+)>(.*?)(</v>)?$")
SPEAKER = re.compile(r"^\s*(?:\[[\d:.]+\]\s*)?(?:\*\*)?([A-Z][\w'.-]*(?: [A-Z][\w'.-]*){0,3})(?:\*\*)?\s*:\s*(?:\*\*)?\s*(.+)$")
COMMIT = re.compile(r"\b(I'll|I will|I can|let me|I'm going to|I am going to|I'?ll make sure)\b\s+(?!(?:not|know)\b)(.{6,160}?)(?:[.!?]|$)", re.I)
# headings a transcript or notes export writes as "Label: text"; they are not people
LABELS = {"agenda", "notes", "note", "summary", "action items", "date", "time", "subject", "re"}
DUE = re.compile(r"\bby (Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday|tomorrow|end of (?:the )?(?:day|week|month)|"
                 r"\d{4}-\d{2}-\d{2})\b", re.I)


def lines(text: str) -> list[tuple[str, str]]:
    """(speaker, words) for every spoken line; lines without a speaker are left out."""
    out = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or TIMESTAMP.match(line):
            continue
        v = VTT_VOICE.match(line)
        m = (v.group(1).strip(), v.group(2).strip()) if v else (SPEAKER.match(line).groups() if SPEAKER.match(line) else None)
        if m and m[1] and m[0].strip().lower() not in LABELS:
            out.append((m[0].strip(), m[1].strip()))
    return out


def actions(spoken: list[tuple[str, str]], me: str = "") -> list[dict]:
    """Commitments spoken in the call, as action payloads (who owes it, to whom, and a due phrase if one was said)."""
    found, me = [], me.strip().lower()
    for speaker, words in spoken:
        for m in COMMIT.finditer(words):
            title = re.sub(r"\s+", " ", m.group(2)).strip(" ,;")
            due = DUE.search(words)
            mine = bool(me) and speaker.lower() == me
            found.append({"title": title, "direction": ME if mine else THEM, "person": None if mine else speaker,
                          "said_by": speaker, "due_phrase": due.group(1) if due else ""})
    return found


def propose(world: World, path: Path, title: str = "", held_on: str = "", me: str = "") -> dict:
    """Read one transcript file and create proposals: the meeting and every action. Returns their ids."""
    text = path.read_text(encoding="utf-8", errors="replace")
    spoken = lines(text)
    if not spoken:
        raise ValueError(f"{path.name}: no speaker lines found (expected 'Name: words' or a WebVTT/SRT export with names)")
    people = list(dict.fromkeys(s for s, _ in spoken if s.lower() != me.strip().lower()))
    ref = str(path)
    meeting = world.write(NEW_MEETING, {"title": title or path.stem, "held_on": held_on, "kind": V.MEETING_KINDS[0],
                                        "people": people, "source_ref": ref},
                          source=V.TRANSCRIPT_SRC, why=f"from the transcript {path.name}", source_ref=ref)
    acts = []
    for a in actions(spoken, me):
        payload = {k: a[k] for k in ("title", "direction", "person") if a[k]}
        why = f"{a['said_by']} said it in {path.name}" + (f" (by {a['due_phrase']})" if a["due_phrase"] else "")
        acts.append(world.write(NEW_ACTION, payload, source=V.TRANSCRIPT_SRC, why=why, source_ref=ref).proposal)
    return {"meeting": meeting.proposal, "actions": acts, "people": people, "lines": len(spoken)}
