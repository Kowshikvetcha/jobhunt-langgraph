"""Dates in answers: "2026-12-08", "8 Dec 2026", or relative to the day the
form is filled: "today", "in 7 days", "next week", "two weeks from now".

A relative answer is kept as written and turned into a date only when the form
is FILLED (apply/channels/portal.py), in the field's own format (its
placeholder, "MM/DD/YYYY"). An answer approved on Monday and sent on Wednesday
still means "a week from the day it goes out".

Ambiguous input is refused, never guessed: "08/12/2026" could be August or
December, so it is asked again ("2026-12-08" or "8 Dec 2026" are not).
"""

from __future__ import annotations

import calendar
import datetime as dt
import re

_WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
          "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}  # fmt: skip
_MONTHS = {name.lower(): i for i, name in enumerate(calendar.month_name) if name}
_MONTHS |= {name.lower(): i for i, name in enumerate(calendar.month_abbr) if name}
_MONTHS["sept"] = 9

_NOW = re.compile(r"^(?:today|now|immediate(?:ly)?|asap|right away|as soon as possible)$")
_COUNT = re.compile(rf"\b(\d{{1,3}}|{'|'.join(_WORDS)})\s+(day|week|month)s?\b")
_NEXT = re.compile(r"\bnext\s+(day|week|month)\b")
_ISO = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})$")
_DAY_MONTH = re.compile(r"^(\d{1,2})(?:st|nd|rd|th)?\s+([a-z]{3,9})\.?,?\s+(\d{4})$")
_MONTH_DAY = re.compile(r"^([a-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})$")
_NUMERIC = re.compile(r"^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})$")

HINT = "a date (2026-12-08, 8 Dec 2026) or 'today', 'in 7 days', 'next week', 'in 2 weeks'"
_WEEKDAY = re.compile(r"\b(?:weekday|working\s+day|business\s+day)\b")


def last_weekday(d: dt.date) -> dt.date:
    """`d`, or the Friday before it when `d` falls on a weekend."""
    return d - dt.timedelta(days=max(0, d.weekday() - 4))


def add_months(d: dt.date, n: int) -> dt.date:
    """Calendar months, the day clamped to the month's end (31 Jan + 1 = 28/29 Feb)."""
    y, m = divmod(d.month - 1 + n, 12)
    year, month = d.year + y, m + 1
    return d.replace(year=year, month=month, day=min(d.day, calendar.monthrange(year, month)[1]))


def _shift(today: dt.date, n: int, unit: str) -> dt.date:
    if unit == "month":
        return add_months(today, n)
    return today + dt.timedelta(days=n * (7 if unit == "week" else 1))


def _make(year: int, month: int, day: int) -> dt.date | None:
    try:
        return dt.date(year, month, day)
    except ValueError:
        return None


def to_date(text: str, today: dt.date) -> dt.date | None:
    """The date an answer means, or None when it is not one (or is ambiguous).
    "..., a weekday" moves a relative date that lands on a weekend back to Friday."""
    t = re.sub(r"\s+", " ", str(text or "").strip().lower())
    if _WEEKDAY.search(t) and (when := _relative(_WEEKDAY.sub("", t).strip(" ,"), today)):
        return last_weekday(when)
    return _absolute(t) or _relative(t, today)


def _absolute(t: str) -> dt.date | None:
    if m := _ISO.match(t):
        return _make(int(m[1]), int(m[2]), int(m[3]))
    if (m := _DAY_MONTH.match(t)) and m[2] in _MONTHS:
        return _make(int(m[3]), _MONTHS[m[2]], int(m[1]))
    if (m := _MONTH_DAY.match(t)) and m[1] in _MONTHS:
        return _make(int(m[3]), _MONTHS[m[1]], int(m[2]))
    if m := _NUMERIC.match(t):
        a, b, year = int(m[1]), int(m[2]), int(m[3])
        if a == b or (a > 12) != (b > 12):  # only one reading is a date
            day, month = (a, b) if a > 12 else (b, a)
            return _make(year, month, day)
        return None  # 08/12/2026: August or December? Asked.
    return None


def _relative(t: str, today: dt.date) -> dt.date | None:
    if not t:
        return None
    if _NOW.match(t):
        return today
    if re.search(r"\btomorrow\b", t):
        return today + dt.timedelta(days=1)
    if m := _NEXT.search(t):
        return _shift(today, 1, m[1])
    if m := _COUNT.search(t):
        n = int(m[1]) if m[1].isdigit() else _WORDS[m[1]]
        return _shift(today, n, m[2])
    return None


def format_date(d: dt.date, fmt: str) -> str:
    """`d` in a placeholder's format ("MM/DD/YYYY", "dd-mm-yyyy"); ISO when unknown."""
    if not fmt:
        return d.isoformat()
    codes = {"YYYY": "%Y", "YY": "%y", "MM": "%m", "DD": "%d"}
    return d.strftime(re.sub(r"YYYY|YY|MM|DD", lambda m: codes[m[0]], fmt.upper()))
