"""Dates in your documents (M56, after Khoj's date filter): what a passage is dated, and what time a question asks
about, so "what did the price sheet say in March" finds the passage that says March, not just the newest file.

At import, each passage's dates go into `chunk_dates` as spans: "2026-03-14" is one day, "March 2026" the month,
"Q3 2026" the quarter. A question's time ("in March", "last year", "2025", "Q2") is a span too; search boosts the
passages whose dates overlap it and the evidence says which date matched. File times are not used: a document
written in May can be about March. Only dates written out are read, never guessed.
"""

from __future__ import annotations

import calendar
import re
from datetime import date, timedelta

MONTH = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
MONTHS = {m: i + 1 for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"))}
ISO = re.compile(r"\b(20\d{2}|19\d{2})-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])\b")
DAY_MONTH_YEAR = re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+{MONTH}\.?,?\s+((?:19|20)\d{{2}})\b", re.I)
MONTH_DAY_YEAR = re.compile(rf"\b{MONTH}\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+((?:19|20)\d{{2}})\b", re.I)
MONTH_YEAR = re.compile(rf"\b{MONTH}\.?\s+((?:19|20)\d{{2}})\b", re.I)
QUARTER = re.compile(r"\bQ([1-4])\s*[-/ ]?\s*((?:19|20)\d{2})\b", re.I)
YEAR_WORD = re.compile(r"\b(?:in|since|during|for|from|until|year|fy)\s+((?:19|20)\d{2})\b", re.I)


def _month(word: str) -> int:
    return MONTHS[word[:3].lower()]


def _month_span(y: int, m: int) -> tuple[str, str]:
    return date(y, m, 1).isoformat(), date(y, m, calendar.monthrange(y, m)[1]).isoformat()


def _quarter_span(y: int, q: int) -> tuple[str, str]:
    return date(y, 3 * q - 2, 1).isoformat(), _month_span(y, 3 * q)[1]


def _day(y: int, m: int, d: int) -> tuple[str, str] | None:
    try:
        iso = date(y, m, d).isoformat()
    except ValueError:
        return None
    return iso, iso


def dates_in(text: str) -> list[tuple[str, str]]:
    """The date spans written in a passage, most specific first, without repeats (at most 20)."""
    spans: list[tuple[str, str]] = []
    taken: list[tuple[int, int]] = []

    def add(span, m):
        if span and not any(a <= m.start() < b for a, b in taken):
            taken.append((m.start(), m.end()))
            if span not in spans:
                spans.append(span)

    for m in ISO.finditer(text):
        add(_day(int(m.group(1)), int(m.group(2)), int(m.group(3))), m)
    for m in DAY_MONTH_YEAR.finditer(text):
        add(_day(int(m.group(3)), _month(m.group(2)), int(m.group(1))), m)
    for m in MONTH_DAY_YEAR.finditer(text):
        add(_day(int(m.group(3)), _month(m.group(1)), int(m.group(2))), m)
    for m in QUARTER.finditer(text):
        add(_quarter_span(int(m.group(2)), int(m.group(1))), m)
    for m in MONTH_YEAR.finditer(text):
        add(_month_span(int(m.group(2)), _month(m.group(1))), m)
    for m in YEAR_WORD.finditer(text):
        y = int(m.group(1))
        add((f"{y}-01-01", f"{y}-12-31"), m)
    return spans[:20]


Q_MONTH = re.compile(rf"\b(?:in|during|for|of|from|since|on)\s+{MONTH}\b(?:\s+((?:19|20)\d{{2}}))?", re.I)


def time_span(question: str, today: date | None = None) -> tuple[str, str] | None:
    """The time a question asks about, or None. "in March" = the latest March not in the future; "last month",
    "this year", "last year", "in 2025", "Q3" (this year's), "Q3 2025", or a date written out."""
    q, today = question or "", today or date.today()
    if spans := [s for s in dates_in(q)]:
        return spans[0]
    if m := QUARTER_ALONE.search(q):
        return _quarter_span(today.year, int(m.group(1)))
    low = q.lower()
    if "last month" in low:
        prev = today.replace(day=1) - timedelta(days=1)
        return _month_span(prev.year, prev.month)
    if "this month" in low:
        return _month_span(today.year, today.month)
    if "last year" in low:
        return f"{today.year - 1}-01-01", f"{today.year - 1}-12-31"
    if "this year" in low:
        return f"{today.year}-01-01", f"{today.year}-12-31"
    if m := Q_MONTH.search(q):
        mo = _month(m.group(1))
        y = int(m.group(2)) if m.group(2) else (today.year if mo <= today.month else today.year - 1)
        return _month_span(y, mo)
    return None


QUARTER_ALONE = re.compile(r"\bQ([1-4])\b(?!\s*[-/ ]?\s*(?:19|20)\d{2})", re.I)


def overlaps(span: tuple[str, str], day_from: str, day_to: str) -> bool:
    return day_from <= span[1] and day_to >= span[0]
