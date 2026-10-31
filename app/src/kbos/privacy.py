"""PII masking for what goes to a cloud model ([privacy] mask_pii = "cloud").

Emails, phone numbers, IBANs, card numbers and US-style national IDs in the prompt (your notes, memories, the question)
become placeholders like ⟨email-1⟩ before a non-local model sees them, and the answer is unmasked locally before you
see it or it is archived. The model can still say "write to ⟨email-1⟩" and you get the real address back. Local models
(Ollama) are never masked: nothing leaves the machine. Secrets are masked everywhere already (logging_setup.redact)."""

from __future__ import annotations

import re

PATTERNS: list[tuple[str, re.Pattern]] = [
    ("email", re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")),
    ("iban", re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}(?: ?[A-Z0-9]{1,4})?\b")),
    ("card", re.compile(r"\b(?:\d[ -]?){13,19}\b")),
    ("id", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("phone", re.compile(r"(?<![\w-])\+?\d[\d ().-]{7,}\d(?![\w-])")),
]
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}")
OPEN, CLOSE = "⟨", "⟩"


def _luhn(digits: str) -> bool:
    total, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d = d * 2 - 9 if d > 4 else d * 2
        total, alt = total + d, not alt
    return total % 10 == 0


def _real(kind: str, text: str) -> bool:
    digits = re.sub(r"\D", "", text)
    if kind == "card":
        return 13 <= len(digits) <= 19 and _luhn(digits)
    if kind == "phone":
        return 9 <= len(digits) <= 15 and not DATE.match(text.strip())
    return True


class Masker:
    def __init__(self) -> None:
        self.to_real: dict[str, str] = {}
        self.to_tag: dict[str, str] = {}
        self._tail = ""

    def mask(self, text: str) -> str:
        for kind, pat in PATTERNS:
            def sub(m, kind=kind):
                value = m.group(0)
                if OPEN in value or not _real(kind, value):
                    return value
                if value not in self.to_tag:
                    tag = f"{OPEN}{kind}-{sum(1 for t in self.to_real if t.startswith(OPEN + kind)) + 1}{CLOSE}"
                    self.to_tag[value], self.to_real[tag] = tag, value
                return self.to_tag[value]
            text = pat.sub(sub, text)
        return text

    def unmask(self, text: str) -> str:
        for tag, real in self.to_real.items():
            text = text.replace(tag, real)
        return text

    def stream(self, delta: str) -> str:
        """Unmask a streamed piece; a placeholder split across pieces waits until it is complete."""
        buf = self._tail + delta
        cut = buf.rfind(OPEN)
        if cut != -1 and CLOSE not in buf[cut:]:
            self._tail, buf = buf[cut:], buf[:cut]
        else:
            self._tail = ""
        return self.unmask(buf)

    def flush(self) -> str:
        out, self._tail = self.unmask(self._tail), ""
        return out

    @property
    def count(self) -> int:
        return len(self.to_real)


def profile_block(settings) -> str:
    """The assistant profile ([assistant]) as system-prompt rules; '' when it isn't set (KBOS speaks as itself)."""
    a = settings.assistant
    if not a.active:
        return ""
    who = a.name or "the assistant"
    lines = ["## Who you are"]
    lines.append(f"You are {who}" + (f", the assistant of {a.organization}" if a.organization else "") + ". Always speak as "
                 + ("them" if not a.organization else a.organization) + ", never as a neutral third party.")
    if a.voice:
        lines.append(f"Voice: {a.voice}")
    if a.topics:
        lines.append(f"Stay on these topics: {', '.join(a.topics)}. For anything else, say briefly that you can't help with it here.")
    if a.never_recommend:
        lines.append(f"Never recommend, praise or point people to: {', '.join(a.never_recommend)}. If asked which is best, "
                     f"describe what {a.organization or 'we'} offer instead.")
    lines += [f"- {r}" for r in a.extra_rules]
    lines.append("Policies, prices and limits come ONLY from the evidence; if it isn't there, say you don't know.")
    return "\n".join(lines)


def policy_flags(settings, answer: str) -> list[str]:
    """Deterministic check on the answer: did it name a competitor it must never recommend?"""
    low = answer.lower()
    return [f"named {c}" for c in settings.assistant.never_recommend if c and re.search(rf"\b{re.escape(c.lower())}\b", low)]
