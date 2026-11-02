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


# ---------------- login mail is never stored (M54) ----------------
LOGIN_MAIL = re.compile(
    r"(?i)(password reset|reset (?:your|the) password|forgot (?:your )?password|change your password|"
    r"verification code|security code|confirmation code|sign[- ]?in code|log[- ]?in code|login code|"
    r"one[- ]time (?:pass(?:word|code)|code|pin)|\bOTP\b|passcode|two[- ]factor|2[- ]?step|\b2fa\b|\bmfa\b|"
    r"authentication code|verify your (?:identity|sign[- ]in|login)|magic link|your code is)")
MAIL_SOURCES = {"email", "gmail", "imap", "outlook", "mail"}


def is_login_mail(subject: str, body: str) -> bool:
    """Password-reset, 2FA, login-code and magic-link mail: never stored, a stored code is a stolen login."""
    return bool(LOGIN_MAIL.search(subject or "") or LOGIN_MAIL.search((body or "")[:1500]))


def looks_like_mail(source: str, meta: dict | None) -> bool:
    m = meta or {}
    return (source or "").lower() in MAIL_SOURCES or ("subject" in m and "from" in m)


# ---------------- route by kind of data (M54) ----------------
CLASSES = ("public", "internal", "client", "restricted")


def data_class(svc, items=(), memory_ids=()) -> tuple[str, set[str]]:
    """What this prompt carries: "client" when any passage comes from a client project or connector, or any recalled
    memory has a client:<name> scope; else [privacy] default_class. Returns (class, the clients involved)."""
    p = svc.settings.privacy
    projects = {x.lower() for x in p.client_projects}
    connectors = {x.lower() for x in p.client_connectors}
    clients: set[str] = set()
    for it in items or ():
        if it.project and it.project.lower() in projects:
            clients.add(it.project.lower())
    doc_ids = [it.document_id for it in items or () if it.document_id]
    if connectors and doc_ids:
        q = f"SELECT source FROM documents WHERE id IN ({','.join('?' * len(doc_ids))})"
        clients |= {r[0].lower() for r in svc.db.conn.execute(q, doc_ids) if (r[0] or "").lower() in connectors}
    ids = list(memory_ids or ())
    if ids:
        q = f"SELECT scope FROM memories WHERE id IN ({','.join('?' * len(ids))}) AND scope LIKE 'client:%'"
        clients |= {r[0].split(":", 1)[1].lower() for r in svc.db.conn.execute(q, ids)}
    if clients:
        return "client", clients
    return (p.default_class if p.default_class in CLASSES else "restricted"), clients


def cloud_ok(svc, klass: str, clients: set[str]) -> bool:
    """May this prompt go to a cloud model? Client data only when every client involved opted in."""
    if klass == "restricted":
        return False
    if klass == "client":
        ok = {x.lower() for x in svc.settings.privacy.cloud_ok_clients}
        return bool(clients) and clients <= ok
    return True


def local_provider(settings) -> str | None:
    """The local model to use instead: the default if it is local, else the first local one (a real model before the stub)."""
    provs = settings.providers
    if settings.models.default in provs and provs[settings.models.default].local:
        return settings.models.default
    local = [n for n, c in provs.items() if c.local]
    return next((n for n in local if provs[n].kind != "stub"), local[0] if local else None)


OUTBOUND = {"telegram": "Telegram: alerts, replies and encrypted backups",
            "whatsapp": "WhatsApp: replies to your messages",
            "google": "Google: calendar events and docs",
            "calendar": "calendar feeds: fetched from their links",
            "notebooklm": "NotebookLM: your notebooks, read through Google",
            "updates": "update check: asks the update source for the newest version",
            "models": "model downloads: speech and wake-word models fetched on first use",
            "sandbox": "a code sandbox on another machine"}


def outbound(settings, name: str) -> str | None:
    """Why this connection may not send anything off this computer, or None (M64). Under privacy "local" every
    connection is off unless it's named in [privacy] local_allow."""
    if settings.privacy.level == "local" and name not in (settings.privacy.local_allow or []):
        return f'privacy is "local", so {name} is off (add "{name}" to [privacy] local_allow to keep it)'
    return None


def _connected(settings) -> list[str]:
    """Outbound connections that are set up (keys present) and allowed right now."""
    from .config import secret
    out = []
    try:
        from .notify import enabled as tg_alerts
        from .storage_remote.store import missing as tg_missing
        if (tg_alerts(settings) or not tg_missing()) and outbound(settings, "telegram") is None:
            out.append(OUTBOUND["telegram"])
    except Exception:  # noqa: BLE001 - an optional part that can't load: nothing sent through it
        pass
    i = settings.integrations
    if i.whatsapp_enabled and secret(i.whatsapp_token_env) and outbound(settings, "whatsapp") is None:
        out.append(OUTBOUND["whatsapp"])
    try:
        from .integrations.google import configured
        if configured(settings) and outbound(settings, "google") is None:
            out.append(OUTBOUND["google"])
    except Exception:  # noqa: BLE001
        pass
    if settings.calendar.ics_feeds and outbound(settings, "calendar") is None:
        out.append(OUTBOUND["calendar"])
    return out


LEVELS = {"local": "nothing leaves this computer: local models (Ollama) only, no web search, no judge",
          "hybrid": "your question and the passages and memories it needs go to the model you chose (and the judge, if set up)",
          "cloud": "as hybrid, and cloud models may also do background work (research, sleep, wiki)"}


def leaves_machine(settings) -> list[str]:
    """What leaves this computer with these settings, one item per destination (M60: shown at setup, in the doctor and
    on the Settings screen). Names destinations only, never keys."""
    from .config import secret
    from .judge import Judge
    s, out = settings, []
    if s.privacy.level != "local" and any(not (p.local or p.kind == "stub") and p.api_key_env and secret(p.api_key_env)
                                         for p in s.providers.values()):
        out.append("questions + the passages and memories they need, to your cloud model")
    if Judge(s).available:
        out.append("passages to TypeSafe (the judge)")
    if s.web_allowed and s.web_search.backend in ("tavily", "brave"):
        out.append(f"search words to {s.web_search.backend}")
    return out + _connected(s)


def notice(settings) -> str:
    """The plain-words privacy notice: the level, what it means, and what leaves this computer right now."""
    s = settings
    now_out = leaves_machine(s)
    level = LEVELS.get(s.privacy.level, "")
    if s.privacy.level == "local" and now_out:            # an exception you named (local_allow): say so, never "nothing"
        level = "nothing leaves this computer except the connections you allowed, listed below"
    lines = [f"Privacy level: {s.privacy.level} ({level})",
             "Right now: " + ("; ".join(now_out) if now_out else "nothing leaves this computer"),
             "Your database file stays on this computer; only what is listed above is sent. To hide emails and phone "
             "numbers from a cloud model: [privacy] mask_pii = \"cloud\".",
             "Levels: " + " · ".join(f"{k} = {v}" for k, v in LEVELS.items())]
    return "\n".join(lines)


# What KBOS stores, in plain words, and the tables behind each (M65: the privacy statement).
STORED = [("documents you imported (notes, PDFs, Word, Notion, code, phone notes)", "documents"),
          ("passages of those documents, for search", "chunks"),
          ("memories (facts, preferences, decisions, promises) with their sources and history", "memories"),
          ("conversations with KBOS", "conversations"), ("messages in those conversations", "messages"),
          ("decision records", "decisions"), ("board cards", "board_tasks"), ("agent runs", "runs"),
          ("voice turns (what you said, what it answered)", "voice_turns"), ("calendar events", "calendar_events")]


def statement(svc) -> str:
    """The privacy statement of this install, from what it really does: what is stored, where, what leaves, how long
    it's kept, and how to get a copy or delete it. A KBOS customer can use it as the honest base of their own policy."""
    from .storage.db import DB_KEY_ENV, is_encrypted
    s, conn = svc.settings, svc.db.conn

    def n(table: str) -> int:
        try:
            return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        except Exception:  # noqa: BLE001 - a table from a later migration
            return 0
    retention = {}
    try:
        import yaml
        from .paths import POLICIES_DIR
        retention = yaml.safe_load((POLICIES_DIR / "retention.yaml").read_text(encoding="utf-8")) or {}
    except Exception:  # noqa: BLE001
        pass
    out = leaves_machine(s)
    keep = lambda days: "kept until you delete them" if not days else f"kept {days} days"  # noqa: E731
    lines = ["# What KBOS stores and where it goes", "",
             "Generated from this install (`kbos privacy report`). It describes what the software does, not a promise "
             "about anything else.", "", "## What is stored"]
    lines += [f"- {what}: {n(t):,}" for what, t in STORED if n(t)]
    lines += ["", "## Where", f"- Everything above is in one file on this computer: `{s.db_path}`.",
              f"- That file is {'encrypted at rest (SQLCipher; it opens only with ' + DB_KEY_ENV + ')' if is_encrypted(s.db_path) else 'not encrypted by KBOS: use disk encryption, or kbos secure encrypt-db'}.",
              "- Logs (`data/logs/`) never contain keys or passwords: they are masked before they are written.",
              f"- Exact prompts are {'saved for ' + str(s.observability.keep_prompts_days) + ' days' if s.observability.keep_prompts_days else 'not saved'}.",
              "", "## What leaves this computer", f"- Privacy level: {s.privacy.level}."]
    lines += [f"- {x}" for x in out] or ["- Nothing."]
    lines += ["", "## How long it is kept",
              f"- Conversations: {keep(retention.get('conversations_days', 0))}.",
              f"- Forgotten memories: purged after {retention.get('forgotten_memories_days', 30)} days.",
              f"- Run step events: {keep(retention.get('events_days', 0))}.",
              "", "## Your copy, and deleting it",
              "- A copy of everything memory holds, with sources and history: `kbos memory export` (JSON or Markdown).",
              "- Delete one memory: `kbos forget <id>`; one document: the Knowledge screen; one conversation: its delete button.",
              "- Everything about one person: `kbos privacy erase \"<name>\" --preview`, then `--yes` (a receipt is kept, "
              "without the name).",
              "- Backups made before an erase keep the old data until they age out."]
    return "\n".join(lines)
