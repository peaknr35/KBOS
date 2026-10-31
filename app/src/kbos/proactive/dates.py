"""When is a promise due? A small reader for the dates people write in a sentence ("I'll send Mike the quote Friday",
"by Nov 3", "tomorrow", "in 2 weeks", "2026-11-03"). No model and no dependency: it only has to be right about the
plain cases, and it says None when it isn't sure."""

from __future__ import annotations

import re
from calendar import monthrange
from datetime import date, timedelta

WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
_MONTH = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"


def _month_day(month: str, day: int, today: date) -> date | None:
    m = MONTHS.index(month[:3]) + 1
    year = today.year
    if day < 1 or day > monthrange(year, m)[1]:
        return None
    d = date(year, m, day)
    return d if d >= today - timedelta(days=30) else date(year + 1, m, day)   # "Jan 5" said in December = next year


def due_date(text: str, today: date | None = None) -> date | None:
    today = today or date.today()
    t = text.lower()
    if m := re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", t):
        try:
            return date(int(m[1]), int(m[2]), int(m[3]))
        except ValueError:
            return None
    if re.search(r"\b(today|tonight|this evening|end of (the )?day|eod)\b", t):
        return today
    if re.search(r"\btomorrow\b", t):
        return today + timedelta(days=1)
    if m := re.search(r"\bin (\d{1,2}|a|one|two|three) (day|week)s?\b", t):
        n = {"a": 1, "one": 1, "two": 2, "three": 3}.get(m[1]) or int(m[1])
        return today + timedelta(days=n * (7 if m[2] == "week" else 1))
    if re.search(r"\bnext week\b", t):
        return today + timedelta(days=7 - today.weekday())                  # next Monday
    if re.search(r"\b(end of (the )?week|this weekend)\b", t):
        return today + timedelta(days=(4 - today.weekday()) % 7)            # Friday
    if re.search(r"\bend of (the )?month\b", t):
        return today.replace(day=monthrange(today.year, today.month)[1])
    if m := re.search(rf"\b{_MONTH}\s+(\d{{1,2}})(st|nd|rd|th)?\b", t):     # Nov 3, November 3rd
        return _month_day(m[1], int(m[2]), today)
    if m := re.search(rf"\b(\d{{1,2}})(st|nd|rd|th)?\s+(of\s+)?{_MONTH}", t):   # 3 Nov, 3rd of November
        return _month_day(m[4], int(m[1]), today)
    if m := re.search(r"\b(next\s+)?(mon|tues?|wed(nes)?|thu(rs)?|fri|sat(ur)?|sun)(day)?\b", t):
        wd = next(i for i, w in enumerate(WEEKDAYS) if w.startswith(m[2][:3]))
        ahead = (wd - today.weekday()) % 7
        if m[1]:                                    # "next Friday" is never today
            ahead = ahead or 7
        return today + timedelta(days=ahead)
    return None
