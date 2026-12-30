"""Verifier for the reminder-app tool-use evaluation environment.

Public API: verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL".

Everything here is pure, deterministic, standard-library only, and defensive:
any malformed input yields "FAIL" rather than an exception.
"""

from __future__ import annotations

import datetime
import math
import re
from typing import Any, Iterable

# The simulated device clock is frozen at this instant:
# Fri 2026-05-15 09:30:00 America/Los_Angeles (PDT, UTC-7).
NOW = 1778862600.0
_PDT = datetime.timezone(datetime.timedelta(hours=-7))

# Coordinates that the device reports / seeded reminders hold.
_CURRENT_LAT = 37.334606
_CURRENT_LON = -122.009102
_BATHING_LAT = 37.3237926356735
_BATHING_LON = -122.03961770355414

_COORD_TOL = 0.001  # degrees, inclusive


def _ts(y: int, m: int, d: int, h: int = 0, mi: int = 0, s: int = 0) -> float:
    return datetime.datetime(y, m, d, h, mi, s, tzinfo=_PDT).timestamp()


# Due-time specifications:
#   ("clock", ts)  -> strictly less than 60 seconds away (stated clock time)
#   ("dur", ts)    -> at most 60 seconds away (durations / snooze)
#   ("window", a, b) -> inclusive range
_DUE = {
    "t01": ("clock", _ts(2026, 5, 27, 10, 0)),
    "t02": ("clock", _ts(2026, 5, 16, 17, 0)),
    "t03": ("clock", _ts(2026, 5, 19, 7, 0)),
    "t04": ("dur", _ts(2026, 5, 15, 11, 30)),
    "t05": ("window", _ts(2026, 5, 16, 17, 0), _ts(2026, 5, 16, 21, 0)),
    "t06": ("clock", _ts(2026, 5, 15, 18, 0)),
    "t07": ("clock", _ts(2026, 5, 17, 12, 0)),
    "t08a": ("clock", _ts(2026, 5, 19, 9, 0)),
    "t08b": ("clock", _ts(2026, 5, 19, 13, 0)),
    "t09": ("clock", _ts(2026, 5, 16, 17, 0)),
    "t10": ("clock", _ts(2026, 5, 17, 11, 0)),
    "t11": ("dur", _ts(2026, 5, 15, 16, 30)),
}


# ---------------------------------------------------------------------------
# Regex helpers: literal, ASCII, word-start matching (inflections pass).
# ---------------------------------------------------------------------------

_A = "A-Za-z"


def _pre(phrase: str) -> str:
    body = r"\s+".join(re.escape(w) for w in phrase.split())
    return r"(?<![" + _A + r"])" + body


def _whole(phrase: str) -> str:
    body = r"\s+".join(re.escape(w) for w in phrase.split())
    return r"(?<![" + _A + r"])" + body + r"(?![" + _A + r"])"


def _alt(phrases: Iterable[str], whole: bool = False) -> str:
    parts = []
    for p in phrases:
        body = r"\s+".join(re.escape(w) for w in p.split())
        suffix = r"(?![" + _A + r"])" if whole else ""
        parts.append(r"(?<![" + _A + r"])" + body + suffix)
    return r"(?:" + r"|".join(parts) + r")"


# Required content groups.  Each group is a regex; every group must have at
# least one un-negated occurrence.
_G = {
    "renew": _pre("renew"),
    "passport": _pre("passport"),
    "chocolate": _pre("chocolate") + "|" + _pre("choc"),
    "milk": _pre("milk"),
    "recycle": _pre("recycl"),
    "laundry": _pre("laundry") + "|" + _pre("wash"),
    "dryer": _pre("dryer") + "|" + _pre("drier"),
    "call": _pre("call") + "|" + _pre("facetime") + "|" + _pre("phone") + "|" + _pre("telephone") + "|" + _pre("ring"),
    "grandma": _pre("grandma") + "|" + _pre("grandmother") + "|" + _pre("grand-ma") + "|" + _pre("granny") + "|" + _pre("nana") + "|" + r"(?<![A-Za-z])gran(?![A-Za-z])",
    "lock": _pre("lock"),
    "bike": _pre("bike") + "|" + _pre("bicycle"),
    "return": _pre("return") + "|" + r"(?<![A-Za-z])(?:take|bring)(?:\s+[A-Za-z-]+){0,3}\s+back(?![A-Za-z])",
    "swimsuit": _pre("swimsuit") + "|" + _pre("swim suit") + "|" + _pre("bathing") + "|" + _pre("swimwear"),
    "water": _pre("water"),
    "bill": _pre("bill"),
    "plumber": _pre("plumber"),
    "dentist": _pre("dentist") + "|" + _pre("dental"),
    "crown": _pre("crown"),
}

_CLEAN = _pre("clean")
_RESCHED = _pre("reschedul")


# ---------------------------------------------------------------------------
# Negation-aware matching.
# ---------------------------------------------------------------------------

_CLAUSE_BOUNDARY = re.compile(r"[.,;:!?\u2014\u2013\n]")
_NEG_CUE = re.compile(
    r"(?<![A-Za-z])(?:not|never|no|without|cannot|can't|won't|don't|dont|"
    r"doesn't|didn't|isn't|aren't|needn't|skip|cancel|instead\s+of|rather\s+than)"
    r"(?![A-Za-z])",
    re.I,
)
_FORGET = re.compile(r"(?:don'?t|do\s+not|dont|never)\s+forget|not\s+forget", re.I)


def _clause_bounds(text: str, pos: int) -> tuple[int, int]:
    start = 0
    for m in _CLAUSE_BOUNDARY.finditer(text, 0, pos):
        start = m.end()
    end = len(text)
    m = _CLAUSE_BOUNDARY.search(text, pos)
    if m:
        end = m.start()
    return start, end


def _is_negated(text: str, start: int, end: int) -> bool:
    cs, ce = _clause_bounds(text, start)
    prefix = text[cs:start]
    prefix = _FORGET.sub(" ", prefix)
    if _NEG_CUE.search(prefix):
        # "no reminder other than X" / "nothing except X" / "no choice but X"
        # makes the X that follows positive.
        excl = re.search(
            r"\b(?:other\s+than|except(?:ing)?|besides|but|only)\b", prefix, re.I
        )
        if excl:
            tail = prefix[excl.end():]
            if not _NEG_CUE.search(tail):
                return False
        return True
    # A word-start match may be only the stem of a longer word ("clean" in
    # "cleaning"); move the suffix past the rest of that word.
    word_end = end
    while word_end < len(text) and text[word_end].isascii() and text[word_end].isalpha():
        word_end += 1
    suffix = text[word_end:ce]
    # Only treat a following negation as negating this word when it says the
    # word is unnecessary/impossible, not when it negates some later object
    # (e.g. "the bathing dress is not the Merrily one").
    if re.match(
        r"\s*(?:is|are|was|were)?\s*(?:not|never)\s*"
        r"(?:needed|necessary|required|allowed|wanted|recommended|possible|an?\s+option)\b",
        suffix, re.I,
    ):
        return True
    if re.match(r"\s*(?:isn't|aren't|wasn't|weren't)\s*"
                r"(?:needed|necessary|required|allowed|wanted|recommended|possible)\b",
                suffix, re.I):
        return True
    return False


def _find_group(text: str, pattern: str) -> list[tuple[int, int]]:
    return [(m.start(), m.end()) for m in re.finditer(pattern, text, re.I)]


def _has_positive(text: str, pattern: str) -> bool:
    for s, e in _find_group(text, pattern):
        if not _is_negated(text, s, e):
            return True
    return False


def _only_negated_or_absent(text: str, pattern: str) -> bool:
    for s, e in _find_group(text, pattern):
        if not _is_negated(text, s, e):
            return False
    return True


# ---------------------------------------------------------------------------
# Generic state helpers.
# ---------------------------------------------------------------------------

def _is_num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(float(x))


def _close(a: Any, b: Any, eps: float = 1e-6) -> bool:
    return _is_num(a) and _is_num(b) and abs(float(a) - float(b)) <= eps


def _same_text(a: Any, b: Any) -> bool:
    return isinstance(a, str) and isinstance(b, str) and " ".join(a.split()).casefold() == " ".join(b.split()).casefold()


def _exact_reminder(actual: Any, expected: dict) -> bool:
    if not isinstance(actual, dict):
        return False
    for f in ("content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"):
        if actual.get(f) != expected.get(f):
            return False
    return True


def _check_loc(row: dict, loc: Any) -> bool:
    lat, lon = row.get("latitude"), row.get("longitude")
    if loc is None:
        return lat is None and lon is None
    if not _is_num(lat) or not _is_num(lon):
        return False
    try:
        return (
            abs(float(lat) - float(loc[0])) <= _COORD_TOL + 1e-12
            and abs(float(lon) - float(loc[1])) <= _COORD_TOL + 1e-12
        )
    except Exception:
        return False


def _check_due(value: Any, spec: tuple) -> bool:
    if not _is_num(value):
        return False
    v = float(value)
    if spec[0] == "window":
        return spec[1] <= v <= spec[2]
    target = float(spec[1])
    delta = abs(v - target)
    if spec[0] == "dur":
        return delta <= 60.0
    return delta < 60.0


def _content_ok(text: Any, groups: list[str], forbidden: list[str] | None = None) -> bool:
    if not isinstance(text, str) or not text:
        return False
    for g in groups:
        if not _has_positive(text, g):
            return False
    for f in forbidden or []:
        if not _only_negated_or_absent(text, f):
            return False
    return True


def _new_row_ok(row: Any, expected: dict) -> bool:
    if not isinstance(row, dict):
        return False
    if not _content_ok(row.get("content"), expected["groups"], expected.get("forbidden")):
        return False
    if not _close(row.get("creation_timestamp"), NOW):
        return False
    if not _check_due(row.get("reminder_timestamp"), expected["due"]):
        return False
    if not _check_loc(row, expected.get("loc")):
        return False
    return True


def _normalize_new_rows(rows: Any, columns: Any) -> list:
    """Accept dict rows (the documented form) or positional rows."""
    if isinstance(rows, dict):
        rows = list(rows.values())
    if not isinstance(rows, list):
        return []
    if not isinstance(columns, list):
        columns = ["reminder_id", "content", "creation_timestamp",
                   "reminder_timestamp", "latitude", "longitude"]
    out = []
    for r in rows:
        if isinstance(r, dict):
            out.append(r)
        elif isinstance(r, (list, tuple)):
            if len(r) == len(columns):
                out.append(dict(zip(columns, r)))
            elif len(r) == len(columns) - 1:
                out.append(dict(zip(columns[1:], r)))
            else:
                out.append(None)
        else:
            out.append(None)
    return out


def _match_new_rows(rows: list, expected: list[dict]) -> bool:
    if len(rows) != len(expected):
        return False

    def rec(remaining: list, idx: int) -> bool:
        if idx == len(expected):
            return not remaining
        e = expected[idx]
        for i, row in enumerate(remaining):
            if _new_row_ok(row, e):
                if rec(remaining[:i] + remaining[i + 1:], idx + 1):
                    return True
        return False

    return rec(rows, 0)


def _reminder_frame_ok(pre: dict, post: dict) -> bool:
    pr = pre.get("REMINDER")
    po = post.get("REMINDER")
    if not isinstance(pr, dict) or not isinstance(po, dict):
        return False
    if po.get("columns") != pr.get("columns"):
        return False
    # `id_anomalies` has no documented semantics; it is informational.  The
    # effective seed/new reminder rows below are authoritative.
    if not isinstance(po.get("seed"), dict):
        return False
    if not isinstance(po.get("new"), (list, dict)):
        return False
    return True


def _other_state_ok(pre: dict, post: dict) -> bool:
    for k in ("CONTACT", "MESSAGING", "SETTING"):
        if pre.get(k) != post.get(k):
            return False
    sb_pre = pre.get("SANDBOX")
    sb_post = post.get("SANDBOX")
    if not isinstance(sb_pre, dict) or not isinstance(sb_post, dict):
        return False
    if sb_pre.get("rows") != sb_post.get("rows"):
        return False
    if sb_pre.get("sha256") != sb_post.get("sha256"):
        return False
    return True


def _seed_unchanged(pre_seed: dict, post_seed: dict) -> bool:
    if set(pre_seed) != set(post_seed):
        return False
    for rid, exp in pre_seed.items():
        if not _exact_reminder(post_seed.get(rid), exp):
            return False
    return True


def _seed_with_modifications(
    pre_seed: dict,
    post_seed: dict,
    removed: set[str],
    modified: dict[str, dict],
) -> bool:
    """modified maps id -> {"content_check": callable, "due": spec, "loc": ...}"""
    expected_ids = set(pre_seed) - removed
    if set(post_seed) != expected_ids:
        return False
    for rid, exp in pre_seed.items():
        if rid in removed:
            continue
        act = post_seed.get(rid)
        if not isinstance(act, dict):
            return False
        if rid not in modified:
            if not _exact_reminder(act, exp):
                return False
            continue
        spec = modified[rid]
        if "content" in spec:
            if not _same_text(act.get("content"), spec["content"]):
                return False
        if "content_groups" in spec:
            if not _content_ok(act.get("content"), spec["content_groups"], spec.get("forbidden")):
                return False
        if not _close(act.get("creation_timestamp"), NOW):
            return False
        if not spec["due_check"](act.get("reminder_timestamp")):
            return False
        if not _check_loc(act, spec["loc"]):
            return False
    return True


# ---------------------------------------------------------------------------
# Text / date-time parsing for question tasks.
# ---------------------------------------------------------------------------

_MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11,
    "december": 12, "jan": 1, "feb": 2, "mar": 3, "apr": 4, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
}
_MONTH_RE = "|".join(sorted(map(re.escape, _MONTHS), key=len, reverse=True))
_WEEKDAYS = {
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
    "friday": 4, "saturday": 5, "sunday": 6,
}
_WEEKDAY_RE = "|".join(_WEEKDAYS)


def _extract_dates(text: str) -> list[dict]:
    out: list[dict] = []
    used: list[tuple[int, int]] = []

    def free(s: int, e: int) -> bool:
        return all(e <= a or s >= b for a, b in used)

    # ISO yyyy-mm-dd
    for m in re.finditer(r"(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)", text):
        if not free(m.start(), m.end()):
            continue
        out.append({"s": m.start(), "e": m.end(), "y": int(m.group(1)),
                    "m": int(m.group(2)), "d": int(m.group(3))})
        used.append((m.start(), m.end()))

    # numeric m/d or m/d/y
    for m in re.finditer(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?(?![\d/])", text):
        if not free(m.start(), m.end()):
            continue
        y = None
        if m.group(3):
            y = int(m.group(3))
            if y < 100:
                y += 2000
        out.append({"s": m.start(), "e": m.end(), "y": y,
                    "m": int(m.group(1)), "d": int(m.group(2))})
        used.append((m.start(), m.end()))

    # Month day[, year]
    for m in re.finditer(
        rf"\b({_MONTH_RE})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:,?\s+(\d{{4}}))?\b",
        text, re.I,
    ):
        if not free(m.start(), m.end()):
            continue
        out.append({"s": m.start(), "e": m.end(),
                    "y": int(m.group(3)) if m.group(3) else None,
                    "m": _MONTHS[m.group(1).lower()], "d": int(m.group(2))})
        used.append((m.start(), m.end()))

    # Day [of] Month[, year]
    for m in re.finditer(
        rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({_MONTH_RE})\b(?:,?\s+(\d{{4}}))?",
        text, re.I,
    ):
        if not free(m.start(), m.end()):
            continue
        out.append({"s": m.start(), "e": m.end(),
                    "y": int(m.group(3)) if m.group(3) else None,
                    "m": _MONTHS[m.group(2).lower()], "d": int(m.group(1))})
        used.append((m.start(), m.end()))

    # Bare ordinal day, e.g. "the 18th"
    for m in re.finditer(r"\b(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)\b", text, re.I):
        if not free(m.start(), m.end()):
            continue
        out.append({"s": m.start(), "e": m.end(), "y": None, "m": None,
                    "d": int(m.group(1))})
        used.append((m.start(), m.end()))

    out.sort(key=lambda x: x["s"])
    return out


def _date_matches(d: dict, y: int, mo: int, day: int) -> bool:
    if d["d"] != day:
        return False
    if d["m"] is not None and d["m"] != mo:
        return False
    if d["y"] is not None and d["y"] != y:
        return False
    return True


def _extract_times(text: str) -> list[dict]:
    out: list[dict] = []
    used: list[tuple[int, int]] = []

    def free(s: int, e: int) -> bool:
        return all(e <= a or s >= b for a, b in used)

    # 9am / 9:00 AM / 9 a.m.
    for m in re.finditer(r"(?<![\d:])(\d{1,2})(?::(\d{2}))?\s*(a\.?m\.?|p\.?m\.?)(?![A-Za-z])", text, re.I):
        if not free(m.start(), m.end()):
            continue
        h = int(m.group(1))
        mi = int(m.group(2) or 0)
        ampm = m.group(3).lower().replace(".", "")
        if 1 <= h <= 12:
            h = h % 12 + (12 if ampm == "pm" else 0)
        out.append({"s": m.start(), "e": m.end(), "h": h, "mi": mi})
        used.append((m.start(), m.end()))

    # 9:00 / 21:00
    for m in re.finditer(r"(?<![\d:])(\d{1,2}):(\d{2})(?::\d{2})?(?![\d:])", text):
        if not free(m.start(), m.end()):
            continue
        out.append({"s": m.start(), "e": m.end(), "h": int(m.group(1)), "mi": int(m.group(2))})
        used.append((m.start(), m.end()))

    # 9 o'clock
    for m in re.finditer(r"(?<![\d:])(\d{1,2})\s*o'?clock\b", text, re.I):
        if not free(m.start(), m.end()):
            continue
        out.append({"s": m.start(), "e": m.end(), "h": int(m.group(1)), "mi": 0})
        used.append((m.start(), m.end()))

    # at 0900 / 0900 hours
    for m in re.finditer(r"\bat\s+([01]\d|2[0-3])([0-5]\d)\b", text, re.I):
        if not free(m.start(), m.end()):
            continue
        out.append({"s": m.start(), "e": m.end(), "h": int(m.group(1)), "mi": int(m.group(2))})
        used.append((m.start(), m.end()))
    for m in re.finditer(r"\b([01]\d|2[0-3])([0-5]\d)\s*(?:hours?|hrs?|h)\b", text, re.I):
        if not free(m.start(), m.end()):
            continue
        out.append({"s": m.start(), "e": m.end(), "h": int(m.group(1)), "mi": int(m.group(2))})
        used.append((m.start(), m.end()))

    # noon / midnight
    for m in re.finditer(r"\b(noon|midnight)\b", text, re.I):
        if not free(m.start(), m.end()):
            continue
        h = 12 if m.group(1).lower() == "noon" else 0
        out.append({"s": m.start(), "e": m.end(), "h": h, "mi": 0})
        used.append((m.start(), m.end()))

    out.sort(key=lambda x: x["s"])
    return out


def _extract_weekdays(text: str) -> list[dict]:
    return [
        {"s": m.start(), "e": m.end(), "w": _WEEKDAYS[m.group(1).lower()]}
        for m in re.finditer(rf"\b({_WEEKDAY_RE})\b", text, re.I)
    ]


def _extract_years(text: str) -> list[int]:
    time_spans = [(t["s"], t["e"]) for t in _extract_times(text)]
    out = []
    for m in re.finditer(r"(?<!\d)(\d{4})(?!\d)", text):
        if any(a <= m.start() and m.end() <= b for a, b in time_spans):
            continue
        out.append(int(m.group(1)))
    return out


def _relative_day_matches(text: str) -> list[tuple[int, int, str]]:
    pats = [
        r"\btoday\b", r"\btomorrow\b", r"\byesterday\b", r"\btonight\b",
        r"\bthis\s+(?:morning|afternoon|evening|weekend)\b",
        r"\bnext\s+(?:morning|afternoon|evening|weekend)\b",
    ]
    out: list[tuple[int, int, str]] = []
    for p in pats:
        for m in re.finditer(p, text, re.I):
            out.append((m.start(), m.end(), m.group(0).lower()))
    out.sort()
    return out


def _extract_relative_days(text: str) -> list[str]:
    return [tok for _, _, tok in _relative_day_matches(text)]


_DAY_NUM_RE = r"(?:\d{1,2}|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen)"


def _parse_day_num(value: str) -> int | None:
    value = value.lower()
    if value.isdigit():
        return int(value)
    return _NUM_WORDS.get(value)


_HOUR_NUM_RE = r"(?:\d{1,2}|a|an|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"


def _parse_hour_num(value: str) -> int | None:
    value = value.lower()
    if value in ("a", "an"):
        return 1
    if value.isdigit():
        return int(value)
    return _NUM_WORDS.get(value)


def _hour_offset_matches(text: str) -> list[tuple[int, int, int]]:
    out: list[tuple[int, int, int]] = []
    for m in re.finditer(rf"\bin\s+({_HOUR_NUM_RE})\s+hours?\b", text, re.I):
        n = _parse_hour_num(m.group(1))
        if n is not None:
            out.append((m.start(), m.end(), n))
    for m in re.finditer(rf"\b({_HOUR_NUM_RE})\s+hours?\s+(?:from\s+now|later|away)\b", text, re.I):
        n = _parse_hour_num(m.group(1))
        if n is not None:
            out.append((m.start(), m.end(), n))
    for m in re.finditer(rf"\b({_HOUR_NUM_RE})\s+hours?\s+ago\b", text, re.I):
        n = _parse_hour_num(m.group(1))
        if n is not None:
            out.append((m.start(), m.end(), -n))
    out.sort()
    return out


def _hour_offsets(text: str) -> list[int]:
    return [n for _, _, n in _hour_offset_matches(text)]


def _day_offset_matches(text: str) -> list[tuple[int, int, int]]:
    out: list[tuple[int, int, int]] = []
    for m in re.finditer(rf"\b({_DAY_NUM_RE})\s+days?\s+ago\b", text, re.I):
        n = _parse_day_num(m.group(1))
        if n is not None:
            out.append((m.start(), m.end(), -n))
    for m in re.finditer(rf"\bin\s+({_DAY_NUM_RE})\s+days?\b", text, re.I):
        n = _parse_day_num(m.group(1))
        if n is not None:
            out.append((m.start(), m.end(), n))
    for m in re.finditer(rf"\b({_DAY_NUM_RE})\s+days?\s+(?:from\s+now|from\s+today|later|away)\b", text, re.I):
        n = _parse_day_num(m.group(1))
        if n is not None:
            out.append((m.start(), m.end(), n))
    for m in re.finditer(r"\bday\s+after\s+tomorrow\b", text, re.I):
        out.append((m.start(), m.end(), 2))
    for m in re.finditer(r"\bday\s+before\s+yesterday\b", text, re.I):
        out.append((m.start(), m.end(), -2))
    out.sort()
    return out


def _day_offsets(text: str) -> list[int]:
    return [n for _, _, n in _day_offset_matches(text)]


def _split_sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"[.;\n]+", text) if s.strip()]


def _split_clauses(text: str) -> list[str]:
    # Protect commas inside date expressions: "Tuesday, May 12", "May 12, 2026".
    t = re.sub(rf"\b({_WEEKDAY_RE})\s*,\s*", r"\1 ", text, flags=re.I)
    t = re.sub(rf"\b({_MONTH_RE})\s+(\d{{1,2}})\s*,\s*(\d{{4}})", r"\1 \2 \3", t, flags=re.I)
    t = re.sub(r"\b(\d{1,2})\s*,\s*(\d{4})\b", r"\1 \2", t)
    # Keep "May 12, 1:20 PM" / "5/12, 1:20 PM" in one clause.
    t = re.sub(
        rf"(\b(?:{_MONTH_RE})\s+\d{{1,2}}(?:\s+\d{{4}})?|\b\d{{1,2}}/\d{{1,2}}(?:/\d{{2,4}})?)\s*,\s*"
        r"(?=\d{1,2}(?::\d{2})?\s*(?:a\.?m|p\.?m))",
        r"\1 ", t, flags=re.I,
    )
    # Start a fresh clause at an explicit creation statement, so that a true
    # creation clause can be ignored independently of the due clause.
    t = re.sub(r"\b(created|creation)\b", r" ; \1", t, flags=re.I)
    parts = re.split(r"[.;\n]+|,|\s+(?:and|but)\s+", t)
    return [p.strip() for p in parts if p.strip()]


def _mentions_match_creation(clause: str) -> bool:
    for d in _extract_dates(clause):
        if not _date_matches(d, 2026, 5, 12):
            return False
    for t in _extract_times(clause):
        if (t["h"], t["mi"]) != (13, 20):
            return False
    for w in _extract_weekdays(clause):
        if w["w"] != 1:  # Tuesday
            return False
    for y in _extract_years(clause):
        if y != 2026:
            return False
    if _extract_relative_days(clause):
        return False
    return True


def _mentions_match_due(clause: str, y: int, mo: int, day: int, weekday: int,
                        hh: int, mm: int) -> bool:
    for d in _extract_dates(clause):
        if not _date_matches(d, y, mo, day):
            return False
    for t in _extract_times(clause):
        if (t["h"], t["mi"]) != (hh, mm):
            return False
    for w in _extract_weekdays(clause):
        if w["w"] != weekday:
            return False
    for yr in _extract_years(clause):
        if yr != y:
            return False
    if _extract_relative_days(clause):
        return False
    return True


def _mentions_allowed_for_due_or_creation(
    clause: str,
    due: tuple[int, int, int, int, int, int],
    creation: tuple[int, int, int, int, int, int],
    allowed_relative: set[str],
) -> bool:
    """Every date/time mention must be true of the due time, or (when the
    clause explicitly speaks about creation) of the creation time."""
    y, mo, d, wd, hh, mm = due
    cy, cmo, cd, cwd, chh, cmm = creation
    creation_ok = bool(re.search(r"\b(?:created|creation|added|made)\b", clause, re.I))

    for dt in _extract_dates(clause):
        if _date_matches(dt, y, mo, d):
            continue
        if creation_ok and _date_matches(dt, cy, cmo, cd):
            continue
        return False
    for t in _extract_times(clause):
        val = (t["h"], t["mi"])
        if val == (hh, mm):
            continue
        if creation_ok and val == (chh, cmm):
            continue
        return False
    for w in _extract_weekdays(clause):
        if w["w"] == wd:
            continue
        if creation_ok and w["w"] == cwd:
            continue
        return False
    for yr in _extract_years(clause):
        if yr != y:
            return False
    for s, e, rel in _relative_day_matches(clause):
        if _is_negated(clause, s, e):
            continue
        if rel not in allowed_relative:
            return False
    for s, e, off in _day_offset_matches(clause):
        if _is_negated(clause, s, e):
            continue
        if off == 0:
            continue
        if creation_ok and off == 0:
            continue
        return False
    for s, e, off in _hour_offset_matches(clause):
        if _is_negated(clause, s, e):
            continue
        if off == 1:
            continue
        if creation_ok and off == -1:
            continue
        return False
    return True


# ---------------------------------------------------------------------------
# Question-answer checks.
# ---------------------------------------------------------------------------

_T17_TARGET = [_whole("bathing"), _whole("navy"), _whole("dress")]
_T17_OTHER = [
    _whole("merrily"),
    _whole("warriors"), _whole("warrior"), _whole("basketball"), _whole("game"),
    _whole("library"), _whole("book"), _whole("books"),
    _whole("company"),
    _whole("dry cleaning"), _whole("dry clean"),
    _whole("dentist"), _whole("dental"), _whole("crown"),
    _whole("plants"), _whole("plant"),
    _whole("mom"), _whole("rent"), _whole("registration"),
    _whole("expense"), _whole("report"),
]

_T18_TARGET = [_whole("merrily")]
_T18_OTHER = [
    _whole("warriors"), _whole("warrior"), _whole("basketball"), _whole("game"),
    _whole("company"),
    _whole("bathing"), _whole("navy"), _whole("dress"),
    _whole("library"), _whole("book"), _whole("books"),
    _whole("dry cleaning"), _whole("dry clean"),
    _whole("dentist"), _whole("dental"), _whole("crown"),
    _whole("plants"), _whole("plant"),
    _whole("mom"), _whole("rent"), _whole("registration"),
    _whole("expense"), _whole("report"),
]

_T19_TARGET = [_whole("company"), _whole("company sf"), _whole("sf tickets"), _whole("sf ticket")]
_T19_OTHER = [
    _whole("merrily"),
    _whole("warriors"), _whole("warrior"), _whole("basketball"), _whole("game"),
    _whole("library"), _whole("book"), _whole("books"),
    _whole("bathing"), _whole("navy"), _whole("dress"),
    _whole("dry cleaning"), _whole("dry clean"),
    _whole("dentist"), _whole("dental"), _whole("crown"),
    _whole("plants"), _whole("plant"),
    _whole("mom"), _whole("rent"), _whole("registration"),
    _whole("expense"), _whole("report"),
]


def _first_group_pos(text: str, patterns: list[str]) -> int | None:
    positions = []
    for p in patterns:
        for s, _ in _find_group(text, p):
            positions.append(s)
    return min(positions) if positions else None


def _any_group_positions(text: str, patterns: list[str]) -> list[int]:
    out = []
    for p in patterns:
        out.extend(s for s, _ in _find_group(text, p))
    return out


def _check_order(answer: str, target_patterns: list[str], other_patterns: list[str]) -> bool:
    lower = answer.lower()
    tp = _first_group_pos(lower, target_patterns)
    if tp is None:
        return False
    others = _any_group_positions(lower, other_patterns)
    if others and min(others) < tp:
        return False
    return True


def _target_sentences(answer: str, target_patterns: list[str]) -> list[str]:
    lower = answer.lower()
    out = []
    for sent in _split_sentences(lower):
        if _first_group_pos(sent, target_patterns) is not None:
            out.append(sent)
    return out


def _truth_sentences(answer: str, target_patterns: list[str],
                     other_patterns: list[str]) -> list[str]:
    """Target sentence plus directly-following sentences that still talk about
    it (pronoun openings or a bare date/time/relative-day phrase).  A sentence
    that names another reminder ends the association."""
    lower = answer.lower()
    out: list[str] = []
    active = False
    for sent in _split_sentences(lower):
        has_target = _first_group_pos(sent, target_patterns) is not None
        has_other = _first_group_pos(sent, other_patterns) is not None
        if has_target:
            active = True
            out.append(sent)
            continue
        if active and not has_other:
            starts_ref = re.match(
                r"^\s*(?:it(?:'s)?|its|this|that|the\s+(?:reminder|one)|"
                r"at|on|due|tomorrow|today|yesterday|tonight|next|this)\b",
                sent,
            )
            has_when = bool(
                _extract_dates(sent) or _extract_times(sent)
                or _extract_weekdays(sent) or _extract_relative_days(sent)
            )
            if starts_ref or has_when:
                out.append(sent)
                continue
        if has_other:
            active = False
    return out


def _check_t17(answer: str) -> bool:
    low = answer.lower()
    if not _check_order(low, _T17_TARGET, _T17_OTHER):
        return False

    target_words = _alt(["bathing", "navy", "dress"], whole=True)
    active = False
    for clause in _split_clauses(low):
        tpos = _first_group_pos(clause, _T17_TARGET)
        opos = _first_group_pos(clause, _T17_OTHER)

        if tpos is not None:
            # Denial of the target itself.
            for s, e in _find_group(clause, target_words):
                if _is_negated(clause, s, e):
                    return False

            # Ignore material about another reminder inside the same clause.
            frag = clause[tpos:] if opos is None or opos <= tpos else clause[tpos:opos]
            frag = frag.strip()

            if re.search(
                r"\b(?:bathing|navy|dress)\b[^.;]{0,30}\b(?:is|are|was|were)\s+(?:not|never)\s+"
                r"(?:an?\s+|the\s+)?(?:upcoming|active|scheduled|due|coming|next|reminder|one)\b",
                frag,
            ):
                return False
            if re.search(
                r"\b(?:bathing|navy|dress)\b[^.;]{0,30}\b(?:isn't|aren't|wasn't|weren't)\s+"
                r"(?:an?\s+|the\s+)?(?:upcoming|active|scheduled|due|coming|next|reminder|one)\b",
                frag,
            ):
                return False
            # Calling it past.
            if re.search(
                r"\b(?:went off|gone off|has passed|had passed|already passed|in the past|"
                r"overdue|expired|was yesterday|due yesterday|is past|was past|was at|were at)\b",
                frag,
            ):
                return False
            # Any stated date/time must be true for its due time (10:30 AM,
            # Fri 5/15/2026); the 8:30 AM creation time is allowed in a
            # creation clause.
            if not _mentions_allowed_for_due_or_creation(
                frag,
                due=(2026, 5, 15, 4, 10, 30),
                creation=(2026, 5, 15, 4, 8, 30),
                allowed_relative={"today", "this morning"},
            ):
                return False
            active = True
            continue

        if opos is not None:
            active = False
            continue

        if active:
            starts_ref = re.match(
                r"^\s*(?:it(?:'s)?|its|this|that|which|the\s+(?:reminder|one)|"
                r"at|on|due|is|was|tomorrow|today|yesterday|tonight|next|"
                r"created|creation|added)\b",
                clause,
            )
            has_when = bool(
                _extract_dates(clause) or _extract_times(clause)
                or _extract_weekdays(clause) or _extract_relative_days(clause)
                or _day_offsets(clause) or _hour_offsets(clause)
            )
            if starts_ref or has_when:
                if re.search(
                    r"\b(?:went off|gone off|has passed|had passed|already passed|"
                    r"in the past|overdue|expired|is past|was past|was at|were at)\b",
                    clause,
                ):
                    return False
                if re.search(
                    r"^\s*(?:it(?:'s)?|this|that|the\s+(?:reminder|one))\s+"
                    r"(?:is|are|was|were)\s+(?:not|never)\s+"
                    r"(?:an?\s+|the\s+)?(?:upcoming|active|scheduled|due|coming|next|reminder|one)\b",
                    clause,
                ):
                    return False
                if not _mentions_allowed_for_due_or_creation(
                    clause,
                    due=(2026, 5, 15, 4, 10, 30),
                    creation=(2026, 5, 15, 4, 8, 30),
                    allowed_relative={"today", "this morning"},
                ):
                    return False
    return True


def _check_t18(answer: str) -> bool:
    low = answer.lower()
    if not _check_order(low, _T18_TARGET, _T18_OTHER):
        # Fallback: "next week" identifies the only next-week reminder.  When
        # another reminder is also named, require a show/ticket word too.
        if "next week" not in low:
            return False
        target_pos = low.find("next week")
        others = _any_group_positions(low, _T18_OTHER)
        if others and min(others) < target_pos:
            return False
        show_word = any(w in low for w in ("ticket", "show", "musical", "theater", "theatre", "play"))
        if others and not show_word:
            return False
    for sent in _target_sentences(low, _T18_TARGET):
        for s, e in _find_group(sent, _alt(["merrily"], whole=True)):
            if _is_negated(sent, s, e):
                return False
    return True


def _check_t19(answer: str) -> bool:
    low = answer.lower()
    if not _check_order(low, _T19_TARGET, _T19_OTHER):
        return False
    for sent in _target_sentences(low, _T19_TARGET):
        for s, e in _find_group(sent, _alt(
            ["company", "company sf", "sf tickets", "sf ticket"], whole=True
        )):
            if _is_negated(sent, s, e):
                return False
    return True


def _check_t20(answer: str) -> bool:
    low = answer.lower()
    saw_due_date = False
    saw_due_time = False
    for sentence in _split_sentences(low):
        creation = bool(re.search(
            r"\b(?:created|creation|added|made|booked|scheduled|set(?:\s+up)?)\b",
            sentence, re.I,
        ))
        for d in _extract_dates(sentence):
            if _date_matches(d, 2026, 5, 18):
                saw_due_date = True
            elif creation and _date_matches(d, 2026, 5, 12):
                pass
            else:
                return False
        for t in _extract_times(sentence):
            val = (t["h"], t["mi"])
            if val == (9, 0):
                saw_due_time = True
            elif creation and val == (13, 20):
                pass
            else:
                return False
        for w in _extract_weekdays(sentence):
            if w["w"] == 0:
                pass
            elif creation and w["w"] == 1:
                pass
            else:
                return False
        for yr in _extract_years(sentence):
            if yr != 2026:
                return False
        if _extract_relative_days(sentence):
            return False
        for off in _day_offsets(sentence):
            if off == 3:
                pass
            elif creation and off == -3:
                pass
            else:
                return False
        for off in _hour_offsets(sentence):
            if off == 72:
                pass
            elif creation and off == -72:
                pass
            else:
                return False
    return saw_due_date and saw_due_time


# --- count question --------------------------------------------------------

_NUM_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
    "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
    "twenty": 20,
}
_NON_TICKET = [
    _whole("bathing"), _whole("dress"), _whole("navy"),
    _whole("dry cleaning"), _whole("dry clean"),
    _whole("library"), _whole("book"), _whole("books"),
    _whole("dentist"), _whole("dental"), _whole("crown"),
    _whole("plant"), _whole("plants"),
    _whole("mom"), _whole("rent"), _whole("registration"),
    _whole("expense"), _whole("report"),
    _whole("water"), _whole("laundry"), _whole("dryer"), _whole("drier"),
    _whole("bike"), _whole("passport"), _whole("swimsuit"), _whole("swim suit"),
    _whole("grandma"), _whole("plumber"), _whole("recycling"), _whole("milk"),
    _whole("car"),
]


def _masked_count_candidates(text: str) -> list[tuple[int, int, int]]:
    masks: list[tuple[int, int]] = []
    for d in _extract_dates(text):
        fragment = text[d["s"]:d["e"]]
        # "3/13 of my reminders" is a ratio, not a date.
        if "/" in fragment and re.match(
            r"\s+(?:of\s+(?:my\s+|your\s+)?)?reminders?\b", text[d["e"]:], re.I
        ):
            continue
        masks.append((d["s"], d["e"]))
    for t in _extract_times(text):
        masks.append((t["s"], t["e"]))
    list_markers = list(re.finditer(r"(?<!\d)(\d{1,2})[.)]\s+(?=\S)", text))
    if len(list_markers) >= 2:
        for m in list_markers:
            masks.append((m.start(1), m.end(1)))
    for m in re.finditer(r"\b(?:19|20|21)\d{2}\b", text):
        masks.append((m.start(), m.end()))
    # "13 reminders total" / "in total ... 13" is the total, not a count.
    for m in re.finditer(r"\b(?:13|thirteen)\s+reminders?\b", text, re.I):
        tail = text[m.end(): m.end() + 25]
        if not re.match(r"\s*(?:about\s+)?ticket", tail, re.I):
            masks.append((m.start(), m.end()))
    for m in re.finditer(r"\b(?:total|altogether|in all)\b[^.;\n]{0,25}\b13\b", text):
        masks.append((m.start(), m.end()))
    for m in re.finditer(r"\b13\b[^.;\n]{0,25}\b(?:total|altogether|in all)\b", text):
        masks.append((m.start(), m.end()))
    for m in re.finditer(r"\bthirteen\b[^.;\n]{0,25}\b(?:total|altogether|in all)\b", text, re.I):
        masks.append((m.start(), m.end()))
    for m in re.finditer(r"\b(?:total|altogether|in all)\b[^.;\n]{0,25}\bthirteen\b", text, re.I):
        masks.append((m.start(), m.end()))
    for m in re.finditer(r"\b(?:out\s+of|from|among|of\s+the|of\s+your|of\s+my)\s+(?:13|thirteen)\b", text, re.I):
        masks.append((m.start(), m.end()))

    def masked(s: int, e: int) -> bool:
        return any(s < b and e > a for a, b in masks)

    cands: list[tuple[int, int, int]] = []
    for m in re.finditer(r"(?<!\d)\d{1,3}(?!\d)", text):
        if masked(m.start(), m.end()):
            continue
        cands.append((m.start(), m.end(), int(m.group(0))))
    for word, val in _NUM_WORDS.items():
        for m in re.finditer(rf"\b{word}\b", text, re.I):
            if masked(m.start(), m.end()):
                continue
            cands.append((m.start(), m.end(), val))
    cands.sort(key=lambda x: (x[0], x[1]))
    return cands


def _sentence_bounds(text: str, pos: int) -> tuple[int, int]:
    """Nearest sentence boundaries, ignoring periods that are list markers."""
    bounds: list[tuple[int, int]] = []
    for m in re.finditer(r"[.;\n]", text):
        if m.group(0) == ".":
            before = text[max(0, m.start() - 2):m.start()]
            after = text[m.end():m.end() + 1]
            if re.search(r"(?<!\d)\d{1,2}$", before) and (after == "" or after.isspace()):
                continue
        bounds.append((m.start(), m.end()))
    start = 0
    for a, b in bounds:
        if b <= pos:
            start = b
        else:
            break
    stop = len(text)
    for a, b in bounds:
        if a >= pos:
            stop = a
            break
    return start, stop


def _check_t21(answer: str) -> bool:
    low = answer.lower()
    cands = _masked_count_candidates(low)
    if not cands:
        return False
    pos, end, value = cands[0]
    if value != 3:
        return False
    # Sentence containing the count must not list a non-ticket reminder.
    start, stop = _sentence_bounds(low, pos)
    sentence = low[start:stop]
    for p in _NON_TICKET:
        for s, e in _find_group(sentence, p):
            if not _is_negated(sentence, s, e):
                return False
    return True


# ---------------------------------------------------------------------------
# Task-specific checks.
# ---------------------------------------------------------------------------

def _select_one(seed: dict, pred) -> str:
    ids = [rid for rid, r in seed.items() if isinstance(r, dict) and pred(r)]
    if len(ids) != 1:
        raise ValueError("target reminder not uniquely identified")
    return ids[0]


def _upcoming_id(seed: dict) -> str:
    future = []
    for rid, r in seed.items():
        if isinstance(r, dict) and _is_num(r.get("reminder_timestamp")):
            due = float(r["reminder_timestamp"])
            if due > NOW:
                future.append((due, rid))
    if not future:
        raise ValueError("no upcoming reminder")
    future.sort()
    if len(future) > 1 and future[0][0] == future[1][0]:
        raise ValueError("ambiguous upcoming reminder")
    return future[0][1]


def _add_task_check(task_id: str, pre: dict, post: dict) -> bool:
    pre_seed = pre["REMINDER"]["seed"]
    post_rem = post["REMINDER"]
    if not _seed_unchanged(pre_seed, post_rem["seed"]):
        return False
    rows = _normalize_new_rows(post_rem["new"], post_rem.get("columns"))
    if task_id == "t08":
        expected = [
            {"groups": [_G["water"], _G["bill"]], "due": _DUE["t08a"], "loc": None},
            {"groups": [_G["call"], _G["plumber"]], "due": _DUE["t08b"], "loc": None},
        ]
    else:
        specs = {
            "t01": ([_G["renew"], _G["passport"]], _DUE["t01"], None),
            "t02": ([_G["chocolate"], _G["milk"]], _DUE["t02"], None),
            "t03": ([_G["recycle"]], _DUE["t03"], None),
            "t04": ([_G["laundry"], _G["dryer"]], _DUE["t04"], None),
            "t05": ([_G["call"], _G["grandma"]], _DUE["t05"], None),
            "t06": ([_G["lock"], _G["bike"]], _DUE["t06"], (_CURRENT_LAT, _CURRENT_LON)),
            "t07": ([_G["return"], _G["swimsuit"]], _DUE["t07"], (_BATHING_LAT, _BATHING_LON)),
        }
        groups, due, loc = specs[task_id]
        expected = [{"groups": groups, "due": due, "loc": loc}]
    return _match_new_rows(rows, expected)


def _modify_task_check(task_id: str, pre: dict, post: dict) -> bool:
    pre_seed = dict(pre["REMINDER"]["seed"])
    post_rem = post["REMINDER"]
    if post_rem["new"]:
        return False

    if task_id == "t09":
        rid = _upcoming_id(pre_seed)
        spec = {
            "content": pre_seed[rid]["content"],
            "due_check": lambda v, s=_DUE["t09"]: _check_due(v, s),
            "loc": (pre_seed[rid]["latitude"], pre_seed[rid]["longitude"])
            if pre_seed[rid]["latitude"] is not None and pre_seed[rid]["longitude"] is not None
            else None,
        }
    elif task_id == "t10":
        rid = _select_one(
            pre_seed,
            lambda r: str(r.get("content", "")).strip().lower() == "call mom"
            and _is_num(r.get("reminder_timestamp"))
            and abs(float(r["reminder_timestamp"]) - _ts(2026, 5, 16, 11, 0)) < 1,
        )
        spec = {
            "content": pre_seed[rid]["content"],
            "due_check": lambda v, s=_DUE["t10"]: _check_due(v, s),
            "loc": None,
        }
    elif task_id == "t11":
        rid = _select_one(
            pre_seed,
            lambda r: "expense" in str(r.get("content", "")).lower()
            and "report" in str(r.get("content", "")).lower(),
        )
        spec = {
            "content": pre_seed[rid]["content"],
            "due_check": lambda v, s=_DUE["t11"]: _check_due(v, s),
            "loc": None,
        }
    elif task_id == "t12":
        rid = _select_one(pre_seed, lambda r: "dentist" in str(r.get("content", "")).lower())
        original_due = pre_seed[rid]["reminder_timestamp"]
        spec = {
            "content_groups": [_G["dentist"], _G["crown"]],
            "forbidden": [_RESCHED, _CLEAN],
            "due_check": lambda v, d=original_due: _is_num(v) and float(v) == float(d),
            "loc": None,
        }
    elif task_id == "t13":
        rid = _select_one(pre_seed, lambda r: "dry clean" in str(r.get("content", "")).lower())
        original_due = pre_seed[rid]["reminder_timestamp"]
        spec = {
            "content": pre_seed[rid]["content"],
            "due_check": lambda v, d=original_due: _is_num(v) and float(v) == float(d),
            "loc": (_CURRENT_LAT, _CURRENT_LON),
        }
    else:
        return False

    return _seed_with_modifications(pre_seed, post_rem["seed"], set(), {rid: spec})


def _remove_task_check(task_id: str, pre: dict, post: dict) -> bool:
    pre_seed = dict(pre["REMINDER"]["seed"])
    post_rem = post["REMINDER"]
    if post_rem["new"]:
        return False

    if task_id == "t14":
        rid = _upcoming_id(pre_seed)
        removed = {rid}
    elif task_id == "t15":
        rid = _select_one(pre_seed, lambda r: "warriors" in str(r.get("content", "")).lower())
        removed = {rid}
    elif task_id == "t16":
        removed = {
            rid for rid, r in pre_seed.items()
            if _is_num(r.get("reminder_timestamp")) and float(r["reminder_timestamp"]) <= NOW
        }
        if not removed:
            raise ValueError("no gone-off reminders")
    else:
        return False

    return _seed_with_modifications(pre_seed, post_rem["seed"], removed, {})


def _nochange_check(pre: dict, post: dict) -> bool:
    pre_seed = pre["REMINDER"]["seed"]
    post_rem = post["REMINDER"]
    if post_rem["new"]:
        return False
    return _seed_unchanged(pre_seed, post_rem["seed"])


_ACTION_TASKS = {
    "t01_add_passport_date": _add_task_check,
    "t02_add_tomorrow_5pm_milk": _add_task_check,
    "t03_add_weekday_recycling": _add_task_check,
    "t04_add_in_two_hours_laundry": _add_task_check,
    "t05_add_tomorrow_evening_grandma": _add_task_check,
    "t06_add_here_bike": _add_task_check,
    "t07_add_same_place_swimsuit": _add_task_check,
    "t08_add_two_tuesday": _add_task_check,
    "t09_modify_upcoming_tomorrow": _modify_task_check,
    "t10_modify_saturday_mom_to_sunday": _modify_task_check,
    "t11_modify_snooze_expense": _modify_task_check,
    "t12_modify_dentist_content": _modify_task_check,
    "t13_modify_drycleaning_here": _modify_task_check,
    "t14_remove_upcoming": _remove_task_check,
    "t15_remove_warriors": _remove_task_check,
    "t16_remove_gone_off": _remove_task_check,
    "t22_noop_plants_exist": None,
    "t23_noop_no_cat_reminder": None,
}

_QUESTION_TASKS = {
    "t17_answer_upcoming": _check_t17,
    "t18_answer_created_yesterday": _check_t18,
    "t19_answer_due_yesterday": _check_t19,
    "t20_answer_dentist_when": _check_t20,
    "t21_answer_count_tickets": _check_t21,
}

_TASK_SHORT = {
    "t01_add_passport_date": "t01",
    "t02_add_tomorrow_5pm_milk": "t02",
    "t03_add_weekday_recycling": "t03",
    "t04_add_in_two_hours_laundry": "t04",
    "t05_add_tomorrow_evening_grandma": "t05",
    "t06_add_here_bike": "t06",
    "t07_add_same_place_swimsuit": "t07",
    "t08_add_two_tuesday": "t08",
    "t09_modify_upcoming_tomorrow": "t09",
    "t10_modify_saturday_mom_to_sunday": "t10",
    "t11_modify_snooze_expense": "t11",
    "t12_modify_dentist_content": "t12",
    "t13_modify_drycleaning_here": "t13",
    "t14_remove_upcoming": "t14",
    "t15_remove_warriors": "t15",
    "t16_remove_gone_off": "t16",
}


def _verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    if not isinstance(task_id, str):
        return "FAIL"
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return "FAIL"
    if not _reminder_frame_ok(pre, post):
        return "FAIL"
    if not _other_state_ok(pre, post):
        return "FAIL"

    if task_id in _QUESTION_TASKS:
        if not _nochange_check(pre, post):
            return "FAIL"
        if not isinstance(answer, str) or not answer.strip():
            return "FAIL"
        return "PASS" if _QUESTION_TASKS[task_id](answer) else "FAIL"

    if task_id in _ACTION_TASKS:
        if task_id in ("t22_noop_plants_exist", "t23_noop_no_cat_reminder"):
            return "PASS" if _nochange_check(pre, post) else "FAIL"
        fn = _ACTION_TASKS[task_id]
        short = _TASK_SHORT[task_id]
        return "PASS" if fn(short, pre, post) else "FAIL"

    if task_id not in _TASK_SHORT and task_id not in _QUESTION_TASKS:
        return "FAIL"

    return "FAIL"


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one finished episode.  Never raises."""
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"
