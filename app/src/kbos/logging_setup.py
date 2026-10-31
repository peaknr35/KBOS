"""Logging with secret redaction. Every handler gets RedactingFilter, so keys never reach logs.

Besides stdout, the server writes data/logs/kbos.log ([observability] log_file): JSON lines, rotated at 10 MB × 5,
each with the request id, so one wrong answer can be traced through its log lines, model calls and tool calls."""

from __future__ import annotations

import json
import logging
import re

SECRET_PATTERNS = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"sk-ant-[A-Za-z0-9_\-]{8,}"),
    re.compile(r"sk-[A-Za-z0-9_\-]{16,}"),
    re.compile(r"xai-[A-Za-z0-9]{16,}"),
    re.compile(r"AIza[0-9A-Za-z_\-]{20,}"),
    re.compile(r"gsk_[A-Za-z0-9]{16,}"),
    re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),            # AWS access key id
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),           # GitHub tokens
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{30,}\b"),
    re.compile(r"\bxox[abposr]-[A-Za-z0-9\-]{10,}"),         # Slack
    re.compile(r"\bya29\.[0-9A-Za-z_\-]{20,}"),              # Google OAuth access token
    re.compile(r"\b1//[0-9A-Za-z_\-]{30,}"),                 # Google refresh token
    re.compile(r"\bhf_[A-Za-z0-9]{30,}\b"),                  # Hugging Face
    re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}"),  # JWT
    re.compile(r"\b\d{6,12}:[A-Za-z0-9_\-]{30,}"),          # Telegram bot token
    re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-]{12,}"),
    re.compile(r"(\b[a-z][a-z0-9+.\-]*://[^\s:/@]+:)[^\s@/]{3,}(?=@)"),   # password in a URL: user:pass@host
]
KEY_PATTERNS = list(SECRET_PATTERNS)                       # shaped like a real credential: what code scans look for
SECRET_PATTERNS += [                                       # prose and config: "token = …", "password is …"
    re.compile(r"(?i)((?:api[_-]?key|token|password|passwd|secret|access[_-]?key|client[_-]?secret)\s*[=:]\s*)\S{6,}"),
    # "my password is hunter2abc": only when the value mixes letters and digits, so "the token is expired" stays
    re.compile(r"(?i)(\b(?:api[_-]?key|token|password|passcode|pin|secret)\s+is\s+[\"']?)"
               r"(?=[^\s\"',;]*\d)(?=[^\s\"',;]*[A-Za-z])[^\s\"',;]{8,}"),
]


def redact(text: str) -> str:
    for pat in SECRET_PATTERNS:
        text = pat.sub(lambda m: (m.group(1) if m.groups() else "") + "[REDACTED]", text)
    return text


def looks_secret(text: str) -> bool:
    return any(p.search(text) for p in SECRET_PATTERNS)


# a secret written into code as a literal (a quoted value with digits); a variable or an env lookup is fine
LITERAL = re.compile(r"""(?i)(?:api[_-]?key|token|password|passwd|secret|access[_-]?key)["']?\s*[=:]\s*["']"""
                     r"""(?=[^"'\s]*\d)[^"'\s<>{}$]{10,}["']""")


def looks_like_key(line: str) -> bool:
    """For code and diffs (M54): a credential-shaped string or a secret literal, not every `token = ...` line."""
    return any(p.search(line) for p in KEY_PATTERNS) or bool(LITERAL.search(line))


class RedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        clean = redact(msg)
        if clean != msg:
            record.msg, record.args = clean, ()
        from .observability import current_request_id
        record.request_id = current_request_id()
        return True


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        out = {"at": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"), "level": record.levelname, "logger": record.name,
               "msg": record.getMessage(), "request_id": getattr(record, "request_id", "")}
        if record.exc_info:
            out["error"] = redact(self.formatException(record.exc_info))
        return json.dumps(out, ensure_ascii=False)


def add_log_file(path) -> logging.Handler:
    """Rotating JSON log file (10 MB × 5), redacted like stdout. One per process: a new path replaces the old one."""
    from logging.handlers import RotatingFileHandler
    from pathlib import Path
    root = logging.getLogger()
    path = Path(path)
    for h in list(root.handlers):
        if getattr(h, "_kbos_file", False):
            if Path(h.baseFilename) == path.resolve():
                return h
            root.removeHandler(h)
            h.close()
    path.parent.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(path, maxBytes=10 * 1024 * 1024, backupCount=5, encoding="utf-8", delay=True)
    handler.setFormatter(JsonFormatter())
    handler.addFilter(RedactingFilter())
    handler.setLevel(logging.INFO)
    handler._kbos_file = True  # type: ignore[attr-defined]
    root.addHandler(handler)
    logging.getLogger("kbos").setLevel(logging.INFO)   # KBOS info lines reach the file; the console keeps its own level
    return handler


def setup_logging(level: str = "INFO") -> None:
    root = logging.getLogger()
    if getattr(root, "_kbos_configured", False):
        return
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    handler.addFilter(RedactingFilter())
    handler.setLevel(level)
    root.addHandler(handler)
    root.setLevel(level)
    # httpx logs full URLs; some providers put keys in query strings (Gemini native). Keep it quiet.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("pypdf").setLevel(logging.ERROR)  # font-encoding warnings on most academic PDFs; text still extracts
    root._kbos_configured = True  # type: ignore[attr-defined]
