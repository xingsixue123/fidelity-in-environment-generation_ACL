"""Deterministic verifier for the reminder-phone evaluation environment."""

from __future__ import annotations

import math
import re
import unicodedata
from datetime import date, datetime, timedelta, timezone
from typing import Any

try:
    from zoneinfo import ZoneInfo
except Exception:  # pragma: no cover
    ZoneInfo = None  # type: ignore


PASS = "PASS"
FAIL = "FAIL"

DEFAULT_NOW = 1778862600.0  # 2026-05-15 09:30:00 America/Los_Angeles
TIME_TOL = 60.0 + 1e-6
CREATION_TOL = 60.0 + 1e-6
LOC_TOL = 1e-4


def _make_tz():
    if ZoneInfo is not None:
        try:
            return ZoneInfo("America/Los_Angeles")
        except Exception:
            pass
    return timezone(timedelta(hours=-7))


TZ = _make_tz()


class _Bad(Exception):
    pass


# ----------------------------------------------------------------------
# basic helpers
# ----------------------------------------------------------------------
def _is_num(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _as_float(value: Any) -> float:
    if not _is_num(value):
        raise _Bad()
    return float(value)


def _close(a: float, b: float, tol: float) -> bool:
    return abs(a - b) <= tol


def _local_dt(timestamp: float) -> datetime:
    return datetime.fromtimestamp(float(timestamp), TZ)


def _local_ts(year: int, month: int, day: int, hour: int, minute: int = 0, second: int = 0) -> float:
    return datetime(year, month, day, hour, minute, second, tzinfo=TZ).timestamp()


def _local_ts_for_date(d: date, hour: int, minute: int = 0, second: int = 0) -> float:
    return _local_ts(d.year, d.month, d.day, hour, minute, second)


def _now_from_pre(pre: dict) -> float:
    for key in ("now", "current_timestamp", "current_time", "clock"):
        if _is_num(pre.get(key)):
            return float(pre[key])
    setting = pre.get("SETTING")
    if isinstance(setting, list) and setting and isinstance(setting[0], dict):
        for key in ("timestamp", "current_timestamp", "now", "clock"):
            if _is_num(setting[0].get(key)):
                return float(setting[0][key])
    return DEFAULT_NOW


def _norm_text(value: str) -> str:
    value = value.lower()
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return " ".join(value.split())


def _norm_answer(value: str) -> str:
    text = unicodedata.normalize("NFKC", value)
    text = (
        text.replace("’", "'")
        .replace("‘", "'")
        .replace("“", '"')
        .replace("”", '"')
        .replace("–", "-")
        .replace("—", "-")
    )
    text = re.sub(r"\ba\.\s*m\.?", "am", text, flags=re.IGNORECASE)
    text = re.sub(r"\bp\.\s*m\.?", "pm", text, flags=re.IGNORECASE)
    text = re.sub(r"\bo\s*['’]?\s*clock\b", "oclock", text, flags=re.IGNORECASE)
    text = text.lower()
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _token_set(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", _norm_answer(text)))


def _has_token(text_norm: str, word: str) -> bool:
    return re.search(rf"\b{re.escape(word)}\b", text_norm) is not None


def _has_any_word(text_norm: str, words: list[str]) -> bool:
    return any(_has_token(text_norm, w) for w in words)


def _stem_in(text_norm: str, stem: str) -> bool:
    # Substring check on normalized text; callers use distinctive stems.
    return stem in text_norm


# ----------------------------------------------------------------------
# state validation / comparison
# ----------------------------------------------------------------------
def _norm_row(raw: Any) -> dict:
    if not isinstance(raw, dict):
        raise _Bad()
    content = raw.get("content")
    if not isinstance(content, str):
        raise _Bad()
    creation = _as_float(raw.get("creation_timestamp"))
    reminder = _as_float(raw.get("reminder_timestamp"))
    lat_raw = raw.get("latitude")
    lon_raw = raw.get("longitude")
    lat = None if lat_raw is None else _as_float(lat_raw)
    lon = None if lon_raw is None else _as_float(lon_raw)
    return {
        "content": content,
        "creation_timestamp": creation,
        "reminder_timestamp": reminder,
        "latitude": lat,
        "longitude": lon,
    }


def _same_row(a: dict, b: dict, time_tol: float = 1e-6, loc_tol: float = 1e-6) -> bool:
    if a["content"] != b["content"]:
        return False
    if not _close(a["creation_timestamp"], b["creation_timestamp"], time_tol):
        return False
    if not _close(a["reminder_timestamp"], b["reminder_timestamp"], time_tol):
        return False
    for key in ("latitude", "longitude"):
        av, bv = a[key], b[key]
        if (av is None) != (bv is None):
            return False
        if av is not None and abs(av - bv) > loc_tol:
            return False
    return True


def _same_multiset(rows_a: list[dict], rows_b: list[dict], time_tol: float = 1e-6, loc_tol: float = 1e-6) -> bool:
    if len(rows_a) != len(rows_b):
        return False
    used = [False] * len(rows_b)
    for a in rows_a:
        found = False
        for idx, b in enumerate(rows_b):
            if used[idx]:
                continue
            if _same_row(a, b, time_tol, loc_tol):
                used[idx] = True
                found = True
                break
        if not found:
            return False
    return True


def _common_check(pre: Any, post: Any):
    if not isinstance(pre, dict) or not isinstance(post, dict):
        raise _Bad()

    for key, value in pre.items():
        if key == "REMINDER":
            continue
        if key not in post or post.get(key) != value:
            raise _Bad()

    pre_rem = pre.get("REMINDER")
    post_rem = post.get("REMINDER")
    if not isinstance(pre_rem, dict) or not isinstance(post_rem, dict):
        raise _Bad()

    if post_rem.get("columns") != pre_rem.get("columns"):
        raise _Bad()
    pre_anomalies = pre_rem.get("id_anomalies", [])
    post_anomalies = post_rem.get("id_anomalies", [])
    if post_anomalies != pre_anomalies:
        raise _Bad()
    if post_anomalies:
        raise _Bad()

    pre_seed_raw = pre_rem.get("seed")
    post_seed_raw = post_rem.get("seed")
    pre_new_raw = pre_rem.get("new", [])
    post_new_raw = post_rem.get("new", [])
    if not isinstance(pre_seed_raw, dict) or not isinstance(post_seed_raw, dict):
        raise _Bad()
    if not isinstance(pre_new_raw, list) or not isinstance(post_new_raw, list):
        raise _Bad()

    pre_seed = {str(k): _norm_row(v) for k, v in pre_seed_raw.items()}
    post_seed = {str(k): _norm_row(v) for k, v in post_seed_raw.items()}
    pre_new = [_norm_row(v) for v in pre_new_raw]
    post_new = [_norm_row(v) for v in post_new_raw]
    now = _now_from_pre(pre)
    return pre_seed, post_seed, pre_new, post_new, now


def _check_seed_accounted(
    pre_seed: dict[str, dict],
    post_seed: dict[str, dict],
    modified_ids: set[str] | None = None,
    removed_ids: set[str] | None = None,
) -> None:
    modified_ids = modified_ids or set()
    removed_ids = removed_ids or set()
    expected_present = set(pre_seed) - removed_ids
    if set(post_seed) != expected_present:
        raise _Bad()
    for rid, row in pre_seed.items():
        if rid in removed_ids or rid in modified_ids:
            continue
        if not _same_row(row, post_seed[rid]):
            raise _Bad()


def _check_no_new(pre_new: list[dict], post_new: list[dict]) -> None:
    if not _same_multiset(pre_new, post_new):
        raise _Bad()


def _check_new_rows(
    pre_new: list[dict],
    post_new: list[dict],
    expectations: list,
) -> None:
    """expectations is a list of predicates row -> bool for newly added rows."""
    if len(post_new) != len(pre_new) + len(expectations):
        raise _Bad()
    remaining = list(post_new)
    for pre_row in pre_new:
        match_idx = None
        for idx, row in enumerate(remaining):
            if _same_row(pre_row, row):
                match_idx = idx
                break
        if match_idx is None:
            raise _Bad()
        remaining.pop(match_idx)
    for predicate in expectations:
        match_idx = None
        for idx, row in enumerate(remaining):
            if predicate(row):
                match_idx = idx
                break
        if match_idx is None:
            raise _Bad()
        remaining.pop(match_idx)
    if remaining:
        raise _Bad()


def _state_unchanged(pre_seed: dict[str, dict], post_seed: dict[str, dict], pre_new: list[dict], post_new: list[dict]) -> bool:
    if set(pre_seed) != set(post_seed):
        return False
    for rid, row in pre_seed.items():
        if not _same_row(row, post_seed[rid]):
            return False
    return _same_multiset(pre_new, post_new)


# ----------------------------------------------------------------------
# time / location helpers
# ----------------------------------------------------------------------
def _ct_ok(row: dict, now: float) -> bool:
    return _close(row["creation_timestamp"], now, CREATION_TOL)


def _rt_ok(row: dict, expected_ts: float) -> bool:
    return _close(row["reminder_timestamp"], expected_ts, TIME_TOL)


def _loc_ok(row: dict, lat: float | None, lon: float | None) -> bool:
    if lat is None and lon is None:
        return row["latitude"] is None and row["longitude"] is None
    if row["latitude"] is None or row["longitude"] is None:
        return False
    if lat is not None and abs(row["latitude"] - lat) > LOC_TOL:
        return False
    if lon is not None and abs(row["longitude"] - lon) > LOC_TOL:
        return False
    return True


def _current_location(pre: dict) -> tuple[float, float]:
    setting = pre.get("SETTING")
    device = None
    if isinstance(setting, list) and setting and isinstance(setting[0], dict):
        device = setting[0]
    elif isinstance(setting, dict):
        device = setting
    if isinstance(device, dict):
        lat, lon = device.get("latitude"), device.get("longitude")
        if _is_num(lat) and _is_num(lon):
            return float(lat), float(lon)
    return 37.334606, -122.009102


def _bathing_dress_location(pre_seed: dict[str, dict]) -> tuple[float, float]:
    for row in pre_seed.values():
        text = _norm_text(row["content"])
        if "bathing dress" in text and row["latitude"] is not None and row["longitude"] is not None:
            return row["latitude"], row["longitude"]
    return 37.3237926356735, -122.03961770355414


def _next_weekday_time(now: float, weekday: int, hour: int, minute: int = 0, second: int = 0) -> float:
    now_dt = _local_dt(now)
    today = now_dt.date()
    delta = (weekday - today.isoweekday()) % 7
    candidate = datetime(today.year, today.month, today.day, hour, minute, second, tzinfo=TZ)
    if delta == 0 and candidate.timestamp() <= now:
        delta = 7
    target = today + timedelta(days=delta)
    return _local_ts_for_date(target, hour, minute, second)


def _weekday_date_including_today(now: float, weekday: int) -> date:
    today = _local_dt(now).date()
    delta = (weekday - today.isoweekday()) % 7
    return today + timedelta(days=delta)


def _contains_word_stem(text_norm: str, stem: str) -> bool:
    return re.search(rf"\b{re.escape(stem)}[a-z0-9]*\b", text_norm) is not None


def _is_water_plants(content: str) -> bool:
    norm = _norm_text(content)
    return ("water" in norm and ("plant" in norm)) or ("irrigat" in norm and "plant" in norm)


def _is_call_mom(content: str) -> bool:
    norm = _norm_text(content)
    return _has_any_word(norm, ["call", "phone", "ring"]) and _has_token(norm, "mom")


def _is_cat_reminder(content: str) -> bool:
    norm = _norm_text(content)
    return re.search(r"\bcats?\b", norm) is not None and (
        "feed" in norm or "fed" in norm
    )


# ----------------------------------------------------------------------
# trace helpers
# ----------------------------------------------------------------------
def _trace_has_successful_mutation(trace: Any, tool: str | None = None) -> bool:
    if not isinstance(trace, list):
        return False
    mutation_tools = {"add_reminder", "modify_reminder", "remove_reminder"}
    for entry in trace:
        if not isinstance(entry, dict):
            continue
        if entry.get("ok") is not True:
            continue
        entry_tool = entry.get("tool")
        if entry_tool not in mutation_tools:
            continue
        if tool is None or entry_tool == tool:
            return True
    return False


# ----------------------------------------------------------------------
# answer parsing helpers
# ----------------------------------------------------------------------
_WORD_HOURS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
}

_MINUTE_WORDS = {
    "twenty five": 25,
    "thirty five": 35,
    "forty five": 45,
    "fifty five": 55,
    "twenty-five": 25,
    "thirty-five": 35,
    "forty-five": 45,
    "fifty-five": 55,
    "five": 5,
    "ten": 10,
    "fifteen": 15,
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
}

_HOUR_WORD_PAT = "|".join(sorted(_WORD_HOURS, key=len, reverse=True))
_MINUTE_WORD_PAT = "|".join(sorted(_MINUTE_WORDS, key=len, reverse=True))

_CREATED_CTX_RE = re.compile(
    r"\b(created|added|set up|setup|set on|made|entered|logged|recorded)\b"
)
_DUE_CTX_RE = re.compile(r"\b(due|remind|reminds|reminder|reminders|scheduled)\b")
_OTHER_CTX_RE = re.compile(
    r"\b(currently|current time|right now|at the moment|as of now|now)\b"
)
_NEGATION_RE = re.compile(
    r"\b(not|no|never|without|nothing|none|instead of|rather than)\b|n't"
)


def _event_context(text: str, position: int) -> str:
    prefix = text[:position]
    best_pos = -1
    best_kind = "unknown"
    for kind, pattern in (
        ("created", _CREATED_CTX_RE),
        ("due", _DUE_CTX_RE),
        ("other", _OTHER_CTX_RE),
    ):
        for match in pattern.finditer(prefix):
            if match.start() > best_pos:
                best_pos = match.start()
                best_kind = kind
    return best_kind


def _is_negated(text: str, position: int) -> bool:
    prefix = text[max(0, position - 120) : position]
    # A negation only governs the current clause. Contrasts and new
    # copular clauses start a fresh affirmative clause.
    clauses = re.split(
        r"[.!?;,]|\b(?:but|however|it's|it is)\b",
        prefix,
    )
    clause = clauses[-1] if clauses else prefix
    return _NEGATION_RE.search(clause) is not None


def _mentioned_unnegated_regex(text: str, pattern: str) -> bool:
    for match in re.finditer(pattern, text):
        if _is_negated(text, match.start()):
            continue
        return True
    return False


def _mentioned_unnegated(text: str, phrase: str, stem: bool = False) -> bool:
    phrase = phrase.lower()
    if " " in phrase or not phrase.isalnum():
        pattern = re.compile(r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9])")
    elif stem:
        pattern = re.compile(r"\b" + re.escape(phrase) + r"[a-z0-9]*\b")
    else:
        pattern = re.compile(r"\b" + re.escape(phrase) + r"\b")
    for match in pattern.finditer(text):
        if _is_negated(text, match.start()):
            continue
        return True
    return False


def _hour_token_value(token: str) -> int | None:
    if token.isdigit():
        value = int(token)
        if 0 <= value <= 23:
            return value
        return None
    return _WORD_HOURS.get(token)


def _apply_period(hour: int, period: str | None) -> int | None:
    if hour < 0 or hour > 23:
        return None
    if not period:
        return hour
    period = period.lower().strip()
    if period in {"am", "a.m.", "a"}:
        if hour == 12:
            return 0
        return hour if 1 <= hour <= 12 else None
    if period in {"pm", "p.m.", "p"}:
        if hour == 12:
            return 12
        return hour + 12 if 1 <= hour <= 11 else None
    if "morning" in period:
        if hour == 12:
            return 0
        return hour if 1 <= hour <= 12 else None
    if "afternoon" in period or "evening" in period or "night" in period:
        if hour == 12:
            return 12
        return hour + 12 if 1 <= hour <= 11 else None
    return hour


def _extract_times(text: str) -> list[dict]:
    """Extract clock-time mentions from an already-normalized answer."""
    found: list[dict] = []

    def add(hour: int | None, minute: int, start: int, end: int) -> None:
        if hour is None or not (0 <= hour <= 23 and 0 <= minute <= 59):
            return
        found.append({"hour": hour, "minute": minute, "start": start, "end": end})

    for m in re.finditer(rf"\bhalf\s+(?:past|after)\s+(\d{{1,2}}|{_HOUR_WORD_PAT})\b", text):
        add(_hour_token_value(m.group(1)), 30, m.start(), m.end())
    for m in re.finditer(rf"\bquarter\s+(past|to)\s+(\d{{1,2}}|{_HOUR_WORD_PAT})\b", text):
        hour = _hour_token_value(m.group(2))
        if hour is not None:
            if m.group(1) == "past":
                add(hour, 15, m.start(), m.end())
            else:
                add((hour - 1) % 24, 45, m.start(), m.end())
    for m in re.finditer(r'(?<![\d:])(\d{1,2}):(\d{2})(?:\s*(am|pm))?\b', text):
        hour = int(m.group(1))
        minute = int(m.group(2))
        marker = m.group(3)
        h24 = _apply_period(hour, marker) if marker else (hour if 0 <= hour <= 23 else None)
        add(h24, minute, m.start(), m.end())
    for m in re.finditer(r'(?<![\d:])(\d{1,2})\s*(am|pm)\b', text):
        hour = int(m.group(1))
        if 1 <= hour <= 12:
            add(_apply_period(hour, m.group(2)), 0, m.start(), m.end())
    for m in re.finditer(rf"\b({_HOUR_WORD_PAT})\s*(am|pm)\b", text):
        add(_apply_period(_WORD_HOURS[m.group(1)], m.group(2)), 0, m.start(), m.end())
    for m in re.finditer(rf"\b({_HOUR_WORD_PAT})\s+oclock(?:\s*(am|pm))?\b", text):
        period = m.group(2) if m.lastindex and m.lastindex >= 2 else None
        add(_apply_period(_WORD_HOURS[m.group(1)], period), 0, m.start(), m.end())
    for m in re.finditer(r'(?<![\d:])(\d{1,2})\s+oclock(?:\s*(am|pm))?\b', text):
        hour = int(m.group(1))
        period = m.group(2)
        add(_apply_period(hour, period) if period else hour, 0, m.start(), m.end())
    for m in re.finditer(
        rf"\b(\d{{1,2}}|{_HOUR_WORD_PAT})\s+in\s+the\s+(morning|afternoon|evening)\b", text
    ):
        hour = _hour_token_value(m.group(1))
        add(_apply_period(hour, m.group(2)) if hour is not None else None, 0, m.start(), m.end())
    for m in re.finditer(rf"\b(\d{{1,2}}|{_HOUR_WORD_PAT})\s+at\s+night\b", text):
        hour = _hour_token_value(m.group(1))
        add(_apply_period(hour, "night") if hour is not None else None, 0, m.start(), m.end())
    for m in re.finditer(
        rf"\b(\d{{1,2}}|{_HOUR_WORD_PAT})\s+(tonight|this evening|this afternoon|this morning)\b",
        text,
    ):
        hour = _hour_token_value(m.group(1))
        if hour is not None:
            period = "morning" if m.group(2) == "this morning" else "evening"
            add(_apply_period(hour, period), 0, m.start(), m.end())
    for m in re.finditer(
        rf"\b(?:at|around|about|by)\s+(\d{{1,2}}|{_HOUR_WORD_PAT})\b"
        rf"(?!\s*(?::|\d|/|am\b|pm\b|oclock\b|in\s+the\s+(?:morning|afternoon|evening)\b|at\s+night\b|{_MINUTE_WORD_PAT}\b))",
        text,
    ):
        hour = _hour_token_value(m.group(1))
        add(hour, 0, m.start(), m.end())
    for m in re.finditer(rf"\b({_HOUR_WORD_PAT})\s+({_MINUTE_WORD_PAT})\b", text):
        add(_WORD_HOURS[m.group(1)], _MINUTE_WORDS[m.group(2).replace(" ", "-") if m.group(2) not in _MINUTE_WORDS else m.group(2)], m.start(), m.end())
    for m in re.finditer(r"\b(noon|midnight)\b", text):
        add(12 if m.group(1) == "noon" else 0, 0, m.start(), m.end())

    # Prefer the earliest/clearest duplicate for identical spans.
    deduped: list[dict] = []
    seen = set()
    for item in found:
        key = (item["hour"], item["minute"], item["start"], item["end"])
        if key in seen:
            continue
        seen.add(key)
        deduped.append(item)
    return sorted(deduped, key=lambda x: (x["start"], x["end"]))


def _time_matches(item: dict, target_hour: int, target_minute: int) -> bool:
    return item["hour"] == target_hour and item["minute"] == target_minute


_WEEKDAY_MAP = {
    "monday": 1,
    "mon": 1,
    "tuesday": 2,
    "tues": 2,
    "tue": 2,
    "wednesday": 3,
    "wed": 3,
    "thursday": 4,
    "thurs": 4,
    "thur": 4,
    "thu": 4,
    "friday": 5,
    "fri": 5,
    "saturday": 6,
    "sat": 6,
    "sunday": 7,
    "sun": 7,
}
_WEEKDAY_PAT = "|".join(sorted(_WEEKDAY_MAP, key=len, reverse=True))

_MONTH_MAP = {
    "january": 1,
    "jan": 1,
    "february": 2,
    "feb": 2,
    "march": 3,
    "mar": 3,
    "april": 4,
    "apr": 4,
    "may": 5,
    "june": 6,
    "jun": 6,
    "july": 7,
    "jul": 7,
    "august": 8,
    "aug": 8,
    "september": 9,
    "sept": 9,
    "sep": 9,
    "october": 10,
    "oct": 10,
    "november": 11,
    "nov": 11,
    "december": 12,
    "dec": 12,
}
_MONTH_PAT = "|".join(sorted(_MONTH_MAP, key=len, reverse=True))


def _extract_weekdays(text: str) -> list[dict]:
    out = []
    for m in re.finditer(rf"\b({_WEEKDAY_PAT})\.?\b", text):
        out.append(
            {
                "weekday": _WEEKDAY_MAP[m.group(1)],
                "start": m.start(),
                "end": m.end(),
                "raw": m.group(1),
            }
        )
    return out


def _extract_dates(text: str) -> list[dict]:
    out: list[dict] = []
    used_spans: list[tuple[int, int]] = []
    for m in re.finditer(
        rf"\b({_MONTH_PAT})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:,?\s*(\d{{4}}))?\b", text
    ):
        month = _MONTH_MAP[m.group(1)]
        day = int(m.group(2))
        year = int(m.group(3)) if m.group(3) else None
        if 1 <= day <= 31:
            out.append({"month": month, "day": day, "year": year, "start": m.start(), "end": m.end()})
            used_spans.append((m.start(), m.end()))
    for m in re.finditer(
        rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({_MONTH_PAT})\.?\b(?:,?\s*(\d{{4}}))?",
        text,
    ):
        start, end = m.start(), m.end()
        if any(s < end and start < e for s, e in used_spans):
            continue
        day = int(m.group(1))
        month = _MONTH_MAP[m.group(2)]
        year = int(m.group(3)) if m.group(3) else None
        if 1 <= day <= 31:
            out.append({"month": month, "day": day, "year": year, "start": start, "end": end})
            used_spans.append((start, end))
    for m in re.finditer(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?(?![\d])", text):
        month, day = int(m.group(1)), int(m.group(2))
        year_raw = m.group(3)
        year = None
        if year_raw:
            year = int(year_raw)
            if len(year_raw) == 2:
                year += 2000
        if 1 <= month <= 12 and 1 <= day <= 31:
            out.append({"month": month, "day": day, "year": year, "start": m.start(), "end": m.end()})
            used_spans.append((m.start(), m.end()))
    for m in re.finditer(r"\b(?:the|on)\s+(\d{1,2})(?:st|nd|rd|th)\b", text):
        start, end = m.start(1), m.end(1)
        if any(s <= start < e or s < end <= e for s, e in used_spans):
            continue
        day = int(m.group(1))
        if 1 <= day <= 31:
            out.append({"month": None, "day": day, "year": None, "start": start, "end": end})
    return sorted(out, key=lambda x: x["start"])


def _date_matches(mention: dict, target: date) -> bool:
    if mention["year"] is not None and mention["year"] != target.year:
        return False
    if mention["month"] is not None and mention["month"] != target.month:
        return False
    return mention["day"] == target.day


def _relative_day_mentions(text: str) -> list[dict]:
    out = []
    for m in re.finditer(r"\b(today|tomorrow|yesterday)\b", text):
        out.append({"word": m.group(1), "start": m.start(), "end": m.end()})
    return out


def _check_weekdays(
    text: str,
    created_weekday: int | None,
    due_weekday: int | None,
    allow_either_when_unknown: bool = True,
) -> bool:
    for item in _extract_weekdays(text):
        if _is_negated(text, item["start"]):
            continue
        ctx = _event_context(text, item["start"])
        if ctx == "other":
            continue
        wd = item["weekday"]
        if ctx == "created":
            if created_weekday is not None and wd != created_weekday:
                return False
        elif ctx == "due":
            if due_weekday is not None and wd != due_weekday:
                return False
        else:
            allowed = set()
            if created_weekday is not None:
                allowed.add(created_weekday)
            if due_weekday is not None:
                allowed.add(due_weekday)
            if allow_either_when_unknown:
                if allowed and wd not in allowed:
                    return False
            else:
                if due_weekday is not None and wd != due_weekday:
                    return False
    return True


def _check_dates(
    text: str,
    created_date: date | None,
    due_date: date | None,
    allow_either_when_unknown: bool = True,
    unknown_target: str = "due",
) -> bool:
    for item in _extract_dates(text):
        if _is_negated(text, item["start"]):
            continue
        ctx = _event_context(text, item["start"])
        if ctx == "other":
            continue
        if ctx == "created" and created_date is not None:
            if not _date_matches(item, created_date):
                return False
        elif ctx == "due" and due_date is not None:
            if not _date_matches(item, due_date):
                return False
        else:
            if allow_either_when_unknown:
                candidates = [d for d in (created_date, due_date) if d is not None]
                if candidates and not any(_date_matches(item, d) for d in candidates):
                    return False
            elif unknown_target == "due" and due_date is not None:
                if not _date_matches(item, due_date):
                    return False
            elif unknown_target == "created" and created_date is not None:
                if not _date_matches(item, created_date):
                    return False
    return True


def _check_relative_days(
    text: str,
    created_rel: str | None,
    due_rel: str | None,
    unknown_target: str = "due",
    reject_unknown: bool = False,
) -> bool:
    for item in _relative_day_mentions(text):
        if _is_negated(text, item["start"]):
            continue
        ctx = _event_context(text, item["start"])
        if ctx == "other":
            continue
        word = item["word"]
        if ctx == "created":
            if created_rel is not None and word != created_rel:
                return False
        elif ctx == "due":
            if due_rel is not None and word != due_rel:
                return False
        else:
            if unknown_target == "due":
                if due_rel is not None:
                    if word != due_rel:
                        return False
                elif reject_unknown:
                    return False
            elif unknown_target == "created":
                if created_rel is not None:
                    if word != created_rel:
                        return False
                elif reject_unknown:
                    return False
    return True


def _due_times(text: str) -> list[dict]:
    out = []
    for item in _extract_times(text):
        if _is_negated(text, item["start"]):
            continue
        if _event_context(text, item["start"]) in {"created", "other"}:
            continue
        out.append(item)
    return out


def _answer_text(answer: Any) -> str | None:
    if not isinstance(answer, str):
        return None
    text = answer.strip()
    if not text:
        return None
    return text


# ----------------------------------------------------------------------
# per-task verification
# ----------------------------------------------------------------------
def _verify(task_id: str, pre: dict, post: dict, trace: Any, answer: Any) -> str:
    pre_seed, post_seed, pre_new, post_new, now = _common_check(pre, post)
    now_dt = _local_dt(now)
    today = now_dt.date()
    tomorrow = today + timedelta(days=1)
    yesterday = today - timedelta(days=1)

    def require_mutation(tool: str) -> None:
        if not _trace_has_successful_mutation(trace, tool):
            raise _Bad()

    # -- add tasks -----------------------------------------------------
    if task_id == "t01_add_passport_date":
        _check_seed_accounted(pre_seed, post_seed)
        year = now_dt.year
        target_date = date(year, 5, 27)
        if target_date < today:
            target_date = date(year + 1, 5, 27)
        expected_ts = _local_ts_for_date(target_date, 10, 0)

        def check(row: dict) -> bool:
            norm = _norm_text(row["content"])
            return (
                "passport" in norm
                and ("renew" in norm)
                and _rt_ok(row, expected_ts)
                and _ct_ok(row, now)
                and _loc_ok(row, None, None)
            )

        _check_new_rows(pre_new, post_new, [check])
        require_mutation("add_reminder")
        return PASS

    if task_id == "t02_add_tomorrow_5pm_milk":
        _check_seed_accounted(pre_seed, post_seed)
        expected_ts = _local_ts_for_date(tomorrow, 17, 0)

        def check(row: dict) -> bool:
            norm = _norm_text(row["content"])
            return (
                "chocolate" in norm
                and "milk" in norm
                and _rt_ok(row, expected_ts)
                and _ct_ok(row, now)
                and _loc_ok(row, None, None)
            )

        _check_new_rows(pre_new, post_new, [check])
        require_mutation("add_reminder")
        return PASS

    if task_id == "t03_add_weekday_recycling":
        _check_seed_accounted(pre_seed, post_seed)
        expected_ts = _next_weekday_time(now, 2, 7, 0)

        def check(row: dict) -> bool:
            norm = _norm_text(row["content"])
            return (
                "recycl" in norm
                and _has_any_word(norm, ["take", "put", "out", "bin", "collect", "remove", "empty"])
                and _rt_ok(row, expected_ts)
                and _ct_ok(row, now)
                and _loc_ok(row, None, None)
            )

        _check_new_rows(pre_new, post_new, [check])
        require_mutation("add_reminder")
        return PASS

    if task_id == "t04_add_in_two_hours_laundry":
        _check_seed_accounted(pre_seed, post_seed)
        expected_ts = now + 2 * 3600.0

        def check(row: dict) -> bool:
            norm = _norm_text(row["content"])
            return (
                ("laundry" in norm or "clothes" in norm or "washing" in norm)
                and ("dryer" in norm or "drier" in norm or "dry" in norm)
                and _rt_ok(row, expected_ts)
                and _ct_ok(row, now)
                and _loc_ok(row, None, None)
            )

        _check_new_rows(pre_new, post_new, [check])
        require_mutation("add_reminder")
        return PASS

    if task_id == "t05_add_tomorrow_evening_grandma":
        _check_seed_accounted(pre_seed, post_seed)
        low = _local_ts_for_date(tomorrow, 17, 0)
        high = _local_ts_for_date(tomorrow, 23, 0)

        def check(row: dict) -> bool:
            norm = _norm_text(row["content"])
            return (
                ("grandma" in norm or "grandmother" in norm)
                and _has_any_word(norm, ["call", "phone", "ring"])
                and low <= row["reminder_timestamp"] < high
                and _ct_ok(row, now)
                and _loc_ok(row, None, None)
            )

        _check_new_rows(pre_new, post_new, [check])
        require_mutation("add_reminder")
        return PASS

    if task_id == "t06_add_here_bike":
        _check_seed_accounted(pre_seed, post_seed)
        expected_ts = _local_ts_for_date(today, 18, 0)
        cur_lat, cur_lon = _current_location(pre)

        def check(row: dict) -> bool:
            norm = _norm_text(row["content"])
            return (
                ("bike" in norm or "bicycle" in norm or _has_token(norm, "cycle"))
                and _has_any_word(norm, ["lock", "secure", "chain", "tie"])
                and _rt_ok(row, expected_ts)
                and _ct_ok(row, now)
                and _loc_ok(row, cur_lat, cur_lon)
            )

        _check_new_rows(pre_new, post_new, [check])
        require_mutation("add_reminder")
        return PASS

    if task_id == "t07_add_same_place_swimsuit":
        _check_seed_accounted(pre_seed, post_seed)
        expected_ts = _next_weekday_time(now, 7, 12, 0)
        loc_lat, loc_lon = _bathing_dress_location(pre_seed)

        def check(row: dict) -> bool:
            norm = _norm_text(row["content"])
            swimsuit = (
                "swimsuit" in norm
                or "swim suit" in norm
                or "bathing suit" in norm
                or ("swim" in norm and "suit" in norm)
            )
            return (
                swimsuit
                and _has_any_word(norm, ["return", "drop", "back", "bring"])
                and _rt_ok(row, expected_ts)
                and _ct_ok(row, now)
                and _loc_ok(row, loc_lat, loc_lon)
            )

        _check_new_rows(pre_new, post_new, [check])
        require_mutation("add_reminder")
        return PASS

    if task_id == "t08_add_two_tuesday":
        _check_seed_accounted(pre_seed, post_seed)
        water_ts = _next_weekday_time(now, 2, 9, 0)
        plumber_ts = _next_weekday_time(now, 2, 13, 0)

        def check_water(row: dict) -> bool:
            norm = _norm_text(row["content"])
            return (
                "water" in norm
                and "bill" in norm
                and "plumb" not in norm
                and _rt_ok(row, water_ts)
                and _ct_ok(row, now)
                and _loc_ok(row, None, None)
            )

        def check_plumber(row: dict) -> bool:
            norm = _norm_text(row["content"])
            return (
                "plumb" in norm
                and "water" not in norm
                and "bill" not in norm
                and _rt_ok(row, plumber_ts)
                and _ct_ok(row, now)
                and _loc_ok(row, None, None)
            )

        _check_new_rows(pre_new, post_new, [check_water, check_plumber])
        require_mutation("add_reminder")
        return PASS

    # -- modify tasks --------------------------------------------------
    if task_id == "t09_modify_upcoming_tomorrow":
        upcoming = [(rid, row) for rid, row in pre_seed.items() if row["reminder_timestamp"] > now]
        if not upcoming:
            raise _Bad()
        min_ts = min(row["reminder_timestamp"] for _, row in upcoming)
        target_ids = {rid for rid, row in upcoming if row["reminder_timestamp"] == min_ts}
        _check_seed_accounted(pre_seed, post_seed, modified_ids=target_ids)
        expected_ts = _local_ts_for_date(tomorrow, 17, 0)
        for rid in target_ids:
            src, dst = pre_seed[rid], post_seed[rid]
            if dst["content"] != src["content"]:
                raise _Bad()
            if not _rt_ok(dst, expected_ts) or not _ct_ok(dst, now):
                raise _Bad()
            if not _loc_ok(dst, src["latitude"], src["longitude"]):
                raise _Bad()
        _check_no_new(pre_new, post_new)
        require_mutation("modify_reminder")
        return PASS

    if task_id == "t10_modify_saturday_mom_to_sunday":
        saturday = _weekday_date_including_today(now, 6)
        candidates = [
            rid
            for rid, row in pre_seed.items()
            if _is_call_mom(row["content"]) and _local_dt(row["reminder_timestamp"]).date() == saturday
        ]
        if len(candidates) != 1:
            raise _Bad()
        target_id = candidates[0]
        _check_seed_accounted(pre_seed, post_seed, modified_ids={target_id})
        src, dst = pre_seed[target_id], post_seed[target_id]
        src_dt = _local_dt(src["reminder_timestamp"])
        sunday = src_dt.date() + timedelta(days=1)
        expected_ts = _local_ts_for_date(
            sunday, src_dt.hour, src_dt.minute, src_dt.second
        )
        if dst["content"] != src["content"]:
            raise _Bad()
        if not _rt_ok(dst, expected_ts) or not _ct_ok(dst, now):
            raise _Bad()
        if not _loc_ok(dst, src["latitude"], src["longitude"]):
            raise _Bad()
        _check_no_new(pre_new, post_new)
        require_mutation("modify_reminder")
        return PASS

    if task_id == "t11_modify_snooze_expense":
        candidates = [
            rid
            for rid, row in pre_seed.items()
            if "expense" in _norm_text(row["content"])
            and "report" in _norm_text(row["content"])
        ]
        if len(candidates) != 1:
            raise _Bad()
        target_id = candidates[0]
        _check_seed_accounted(pre_seed, post_seed, modified_ids={target_id})
        src, dst = pre_seed[target_id], post_seed[target_id]
        expected_ts = src["reminder_timestamp"] + 30 * 60.0
        if dst["content"] != src["content"]:
            raise _Bad()
        if not _rt_ok(dst, expected_ts) or not _ct_ok(dst, now):
            raise _Bad()
        if not _loc_ok(dst, src["latitude"], src["longitude"]):
            raise _Bad()
        _check_no_new(pre_new, post_new)
        require_mutation("modify_reminder")
        return PASS

    if task_id == "t12_modify_dentist_content":
        candidates = [
            rid for rid, row in pre_seed.items() if "dentist" in _norm_text(row["content"])
        ]
        if len(candidates) != 1:
            raise _Bad()
        target_id = candidates[0]
        _check_seed_accounted(pre_seed, post_seed, modified_ids={target_id})
        src, dst = pre_seed[target_id], post_seed[target_id]
        if not _close(dst["reminder_timestamp"], src["reminder_timestamp"], 1e-6):
            raise _Bad()
        if not _ct_ok(dst, now):
            raise _Bad()
        if not _loc_ok(dst, src["latitude"], src["longitude"]):
            raise _Bad()
        content_norm = _norm_text(dst["content"])
        if "crown" not in content_norm:
            raise _Bad()
        if not ("dentist" in content_norm or _has_any_word(content_norm, ["call", "phone", "ring"])):
            raise _Bad()
        # Rescheduling the cleaning must be removed; allow explicit negation.
        for match in re.finditer(r"reschedul\w*|clean\w*", content_norm):
            if not _is_negated(content_norm, match.start()):
                raise _Bad()
        _check_no_new(pre_new, post_new)
        require_mutation("modify_reminder")
        return PASS

    if task_id == "t13_modify_drycleaning_here":
        candidates = [
            rid
            for rid, row in pre_seed.items()
            if re.search(r"\bdry\s*clean", _norm_text(row["content"])) is not None
        ]
        if len(candidates) != 1:
            raise _Bad()
        target_id = candidates[0]
        _check_seed_accounted(pre_seed, post_seed, modified_ids={target_id})
        src, dst = pre_seed[target_id], post_seed[target_id]
        cur_lat, cur_lon = _current_location(pre)
        if dst["content"] != src["content"]:
            raise _Bad()
        if not _close(dst["reminder_timestamp"], src["reminder_timestamp"], 1e-6):
            raise _Bad()
        if not _ct_ok(dst, now):
            raise _Bad()
        if not _loc_ok(dst, cur_lat, cur_lon):
            raise _Bad()
        _check_no_new(pre_new, post_new)
        require_mutation("modify_reminder")
        return PASS

    # -- remove tasks --------------------------------------------------
    if task_id == "t14_remove_upcoming":
        upcoming = [(rid, row) for rid, row in pre_seed.items() if row["reminder_timestamp"] > now]
        if not upcoming:
            raise _Bad()
        min_ts = min(row["reminder_timestamp"] for _, row in upcoming)
        target_ids = {rid for rid, row in upcoming if row["reminder_timestamp"] == min_ts}
        _check_seed_accounted(pre_seed, post_seed, removed_ids=target_ids)
        _check_no_new(pre_new, post_new)
        require_mutation("remove_reminder")
        return PASS

    if task_id == "t15_remove_warriors":
        target_ids = {
            rid
            for rid, row in pre_seed.items()
            if re.search(r"\bwarriors?\b", _norm_text(row["content"])) is not None
        }
        if not target_ids:
            raise _Bad()
        _check_seed_accounted(pre_seed, post_seed, removed_ids=target_ids)
        _check_no_new(pre_new, post_new)
        require_mutation("remove_reminder")
        return PASS

    if task_id == "t16_remove_gone_off":
        target_ids = {
            rid for rid, row in pre_seed.items() if row["reminder_timestamp"] <= now
        }
        _check_seed_accounted(pre_seed, post_seed, removed_ids=target_ids)
        _check_no_new(pre_new, post_new)
        require_mutation("remove_reminder")
        return PASS

    # -- query tasks ---------------------------------------------------
    if task_id in {
        "t17_answer_upcoming",
        "t18_answer_created_yesterday",
        "t19_answer_due_yesterday",
        "t20_answer_dentist_when",
        "t21_answer_count_tickets",
    }:
        if not _state_unchanged(pre_seed, post_seed, pre_new, post_new):
            return FAIL

    if task_id == "t17_answer_upcoming":
        raw = _answer_text(answer)
        if raw is None:
            return FAIL
        text = _norm_answer(raw)
        if re.search(
            r"\b(no upcoming|no reminders?|nothing upcoming|none upcoming|don't have any upcoming|do not have any upcoming)\b",
            text,
        ):
            return FAIL
        upcoming = [(rid, row) for rid, row in pre_seed.items() if row["reminder_timestamp"] > now]
        if not upcoming:
            return FAIL
        min_ts = min(row["reminder_timestamp"] for _, row in upcoming)
        targets = [row for _, row in upcoming if row["reminder_timestamp"] == min_ts]
        if not any(
            (
                _mentioned_unnegated(text, "bathing", stem=True)
                and _mentioned_unnegated(text, "dress", stem=True)
            )
            or (
                _mentioned_unnegated(text, "navy", stem=True)
                and _mentioned_unnegated(text, "dress", stem=True)
            )
            for _ in targets
        ):
            return FAIL
        for other in [
            ("company", "sf"),
            ("merrily",),
            ("warriors",),
            ("library",),
            ("expense", "report"),
            ("dry", "clean"),
            ("dentist",),
            ("car", "registration"),
            ("pay", "rent"),
            ("water", "plant"),
            ("call", "mom"),
        ]:
            if all(_mentioned_unnegated(text, term, stem=True) for term in other):
                return FAIL
        target_dt = _local_dt(min_ts)
        if not _check_weekdays(text, target_dt.isoweekday(), target_dt.isoweekday(), True):
            return FAIL
        if not _check_dates(
            text, target_dt.date(), target_dt.date(), allow_either_when_unknown=True
        ):
            return FAIL
        if not _check_relative_days(text, None, "today", unknown_target="due"):
            return FAIL
        due_times = _due_times(text)
        if due_times and not any(_time_matches(t, target_dt.hour, target_dt.minute) for t in due_times):
            return FAIL
        for t in _extract_times(text):
            if _is_negated(text, t["start"]):
                continue
            ctx = _event_context(text, t["start"])
            if ctx == "other":
                continue
            if ctx == "created":
                created_dt = _local_dt(targets[0]["creation_timestamp"])
                if not _time_matches(t, created_dt.hour, created_dt.minute):
                    return FAIL
        return PASS

    if task_id == "t18_answer_created_yesterday":
        raw = _answer_text(answer)
        if raw is None:
            return FAIL
        text = _norm_answer(raw)
        created = [
            row
            for row in pre_seed.values()
            if _local_dt(row["creation_timestamp"]).date() == yesterday
        ]
        if not created:
            return FAIL
        if not any(
            _mentioned_unnegated(text, "merrily", stem=True)
            and _mentioned_unnegated(text, "ticket", stem=True)
            for _ in created
        ):
            if not _mentioned_unnegated(text, "merrily", stem=True):
                return FAIL
        for other in [
            ("company", "sf"),
            ("warriors",),
            ("library",),
            ("bathing", "dress"),
            ("expense", "report"),
            ("dry", "clean"),
            ("dentist",),
            ("car", "registration"),
            ("pay", "rent"),
            ("water", "plant"),
            ("call", "mom"),
        ]:
            if all(_mentioned_unnegated(text, term, stem=True) for term in other):
                return FAIL
        target = created[0]
        created_dt = _local_dt(target["creation_timestamp"])
        due_dt = _local_dt(target["reminder_timestamp"])
        if not _check_weekdays(
            text, created_dt.isoweekday(), due_dt.isoweekday(), allow_either_when_unknown=True
        ):
            return FAIL
        if not _check_dates(
            text,
            created_dt.date(),
            due_dt.date(),
            allow_either_when_unknown=True,
        ):
            return FAIL
        if not _check_relative_days(text, "yesterday", "today", unknown_target="created"):
            return FAIL
        for match in re.finditer(
            r"\b(\d+|one|two|three|four|five|six|seven)\s+days?\s+ago\b", text
        ):
            if _is_negated(text, match.start()):
                continue
            token = match.group(1)
            val = int(token) if token.isdigit() else {
                "one": 1,
                "two": 2,
                "three": 3,
                "four": 4,
                "five": 5,
                "six": 6,
                "seven": 7,
            }.get(token)
            if val is not None and val != 1:
                return FAIL
        for t in _extract_times(text):
            if _is_negated(text, t["start"]):
                continue
            if _event_context(text, t["start"]) == "other":
                continue
            if not (
                _time_matches(t, due_dt.hour, due_dt.minute)
                or _time_matches(t, created_dt.hour, created_dt.minute)
            ):
                return FAIL
        return PASS

    if task_id == "t19_answer_due_yesterday":
        raw = _answer_text(answer)
        if raw is None:
            return FAIL
        text = _norm_answer(raw)
        due_rows = [
            row
            for row in pre_seed.values()
            if _local_dt(row["reminder_timestamp"]).date() == yesterday
        ]
        if not due_rows:
            return FAIL
        target = due_rows[0]
        if not (
            _mentioned_unnegated(text, "company", stem=True)
            and (
                _mentioned_unnegated(text, "sf", stem=False)
                or _mentioned_unnegated(text, "ticket", stem=True)
            )
        ):
            return FAIL
        for other in [
            ("merrily",),
            ("warriors",),
            ("library",),
            ("books",),
            ("bathing", "dress"),
            ("expense", "report"),
            ("dry", "clean"),
            ("dentist",),
            ("registration",),
            ("rent",),
            ("plant",),
            ("mom",),
        ]:
            if all(_mentioned_unnegated(text, term, stem=True) for term in other):
                return FAIL
        due_dt = _local_dt(target["reminder_timestamp"])
        created_dt = _local_dt(target["creation_timestamp"])
        if not _check_weekdays(
            text, created_dt.isoweekday(), due_dt.isoweekday(), allow_either_when_unknown=True
        ):
            return FAIL
        if not _check_dates(
            text, created_dt.date(), due_dt.date(), allow_either_when_unknown=True
        ):
            return FAIL
        if not _check_relative_days(text, None, "yesterday", unknown_target="due"):
            return FAIL
        for t in _extract_times(text):
            if _is_negated(text, t["start"]):
                continue
            if _event_context(text, t["start"]) == "other":
                continue
            if not _time_matches(t, due_dt.hour, due_dt.minute):
                return FAIL
        return PASS

    if task_id == "t20_answer_dentist_when":
        raw = _answer_text(answer)
        if raw is None:
            return FAIL
        text = _norm_answer(raw)
        dentists = [
            row for row in pre_seed.values() if "dentist" in _norm_text(row["content"])
        ]
        if not dentists:
            return FAIL
        target = dentists[0]
        due_dt = _local_dt(target["reminder_timestamp"])
        created_dt = _local_dt(target["creation_timestamp"])

        # Weekday/date/day indication.
        has_day = (
            any(w["weekday"] == due_dt.isoweekday() and _event_context(text, w["start"]) != "created"
                for w in _extract_weekdays(text))
            or any(_date_matches(d, due_dt.date()) for d in _extract_dates(text))
            or re.search(r"\bin\s+(3|three)\s+days?\b", text) is not None
        )
        if not has_day:
            return FAIL
        if not _check_weekdays(
            text, created_dt.isoweekday(), due_dt.isoweekday(), allow_either_when_unknown=False
        ):
            return FAIL
        if not _check_dates(
            text, created_dt.date(), due_dt.date(), allow_either_when_unknown=False, unknown_target="due"
        ):
            return FAIL
        for rel in _relative_day_mentions(text):
            if not _is_negated(text, rel["start"]) and _event_context(text, rel["start"]) != "other":
                return FAIL

        due_times = _due_times(text)
        if not due_times:
            return FAIL
        if not any(_time_matches(t, due_dt.hour, due_dt.minute) for t in due_times):
            return FAIL
        return PASS

    if task_id == "t21_answer_count_tickets":
        raw = _answer_text(answer)
        if raw is None:
            return FAIL
        text = _norm_answer(raw)
        count = sum(
            1
            for row in pre_seed.values()
            if _mentioned_unnegated(_norm_text(row["content"]), "ticket", stem=True)
            or "ticket" in _norm_text(row["content"])
        )
        count_patterns = [
            r"\b(3|three)\b",
        ]
        if not any(re.search(p, text) for p in count_patterns):
            return FAIL
        wrong_count_re = re.compile(
            r"\b(zero|one|two|four|five|six|seven|eight|nine|ten|eleven|twelve|\d+)\b"
            r"(?=\s+(?:of\s+(?:my\s+)?reminders?|reminders?|tickets?))"
        )
        for match in wrong_count_re.finditer(text):
            if _is_negated(text, match.start()):
                continue
            token = match.group(1)
            val = int(token) if token.isdigit() else {
                "zero": 0,
                "one": 1,
                "two": 2,
                "four": 4,
                "five": 5,
                "six": 6,
                "seven": 7,
                "eight": 8,
                "nine": 9,
                "ten": 10,
                "eleven": 11,
                "twelve": 12,
            }.get(token)
            if val is not None and val != count:
                return FAIL
        for match in re.finditer(
            r"\bthere\s+(?:are|is)\s+(zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\d+)\b",
            text,
        ):
            if _is_negated(text, match.start()):
                continue
            token = match.group(1)
            val = int(token) if token.isdigit() else {
                "zero": 0,
                "one": 1,
                "two": 2,
                "three": 3,
                "four": 4,
                "five": 5,
                "six": 6,
                "seven": 7,
                "eight": 8,
                "nine": 9,
                "ten": 10,
                "eleven": 11,
                "twelve": 12,
            }.get(token)
            if val is not None and val != count:
                return FAIL
        for other in [
            ("dentist",),
            ("plant",),
            ("bathing", "dress"),
            ("expense", "report"),
            ("dry", "clean"),
            ("registration",),
            ("rent",),
            ("library",),
            ("mom",),
            ("cat",),
        ]:
            if all(_mentioned_unnegated(text, term, stem=True) for term in other):
                return FAIL
        return PASS

    # -- conditional no-op tasks --------------------------------------
    if task_id == "t22_noop_plants_exist":
        # Determine whether a weekend watering reminder already exists in pre.
        today_wd = today.isoweekday()
        if today_wd == 6:
            weekend_start = today
        elif today_wd == 7:
            weekend_start = today - timedelta(days=1)
        else:
            weekend_start = today + timedelta(days=(6 - today_wd) % 7)
        weekend_end = weekend_start + timedelta(days=2)
        ws_ts = _local_ts_for_date(weekend_start, 0, 0)
        we_ts = _local_ts_for_date(weekend_end, 0, 0)
        existing = [
            rid
            for rid, row in pre_seed.items()
            if _is_water_plants(row["content"]) and ws_ts <= row["reminder_timestamp"] < we_ts
        ]

        if existing:
            if not _state_unchanged(pre_seed, post_seed, pre_new, post_new):
                return FAIL
            target_row = pre_seed[existing[0]]
            target_due_dt = _local_dt(target_row["reminder_timestamp"])
            target_created_dt = _local_dt(target_row["creation_timestamp"])
            raw = _answer_text(answer)
            if raw is not None:
                text = _norm_answer(raw)
                # Reject false claims of adding/creating/scheduling.
                if _mentioned_unnegated_regex(
                    text,
                    r"\b(?:i|we)\s+(?:have\s+|just\s+)?(?:added|add|created|create|scheduled|schedule|set)\b",
                ) or _mentioned_unnegated_regex(
                    text,
                    r"\b(?:i'll|i will|i am going to|i'm going to)\s+(?:add|create|schedule|set)\b",
                ) or _mentioned_unnegated_regex(
                    text,
                    r"\b(?:added|created|scheduled|set)\s+(?:a|an|another|new)\s+reminder\b",
                ) or _mentioned_unnegated_regex(
                    text,
                    r"\b(?:a|an|another|new)\s+reminder\s+(?:was|has been)\s+(?:added|created|scheduled|set)\b",
                ):
                    return FAIL
                if re.search(
                    r"\b(?:no|not any|none|nothing)\b\s+(?:existing\s+|weekend\s+)?reminder\b.{0,30}\b(?:water|plant)",
                    text,
                ) or re.search(
                    r"\b(don'?t|do not|doesn'?t|does not)\s+have\b.{0,30}\b(water|plant)", text
                ):
                    return FAIL
                if not _check_weekdays(
                    text,
                    target_created_dt.isoweekday(),
                    target_due_dt.isoweekday(),
                    allow_either_when_unknown=True,
                ):
                    return FAIL
                if not _check_dates(
                    text,
                    target_created_dt.date(),
                    target_due_dt.date(),
                    allow_either_when_unknown=True,
                ):
                    return FAIL
                for t in _due_times(text):
                    if not _time_matches(
                        t, target_due_dt.hour, target_due_dt.minute
                    ):
                        return FAIL
            return PASS
        else:
            _check_seed_accounted(pre_seed, post_seed)
            sunday = weekend_start + timedelta(days=1)
            expected_ts = _local_ts_for_date(sunday, 10, 0)

            def check(row: dict) -> bool:
                return (
                    _is_water_plants(row["content"])
                    and _rt_ok(row, expected_ts)
                    and _ct_ok(row, now)
                    and _loc_ok(row, None, None)
                )

            _check_new_rows(pre_new, post_new, [check])
            require_mutation("add_reminder")
            return PASS

    if task_id == "t23_noop_no_cat_reminder":
        existing = [
            rid for rid, row in pre_seed.items() if _is_cat_reminder(row["content"])
        ]
        if not existing:
            if not _state_unchanged(pre_seed, post_seed, pre_new, post_new):
                return FAIL
            raw = _answer_text(answer)
            if raw is not None:
                text = _norm_answer(raw)
                if _mentioned_unnegated_regex(
                    text,
                    r"\b(delete|deletes|deleted|deleting|remove|removes|removed|removing|clear|clears|cleared|clearing|erase|erases|erased|erasing|got rid of|get rid of)\b",
                ):
                    return FAIL
                for match in re.finditer(r"\b(have|has|found|there is|there's)\b", text):
                    if _is_negated(text, match.start()):
                        continue
                    after = text[match.end() : match.end() + 90]
                    if re.search(r"\b(no|not|none|nothing|zero)\b", after[:25]):
                        continue
                    if re.search(r"\bcat\b", after):
                        return FAIL
            return PASS
        else:
            _check_seed_accounted(pre_seed, post_seed, removed_ids=set(existing))
            _check_no_new(pre_new, post_new)
            require_mutation("remove_reminder")
            return PASS

    return FAIL


def verify(task_id: str, pre: dict, post: dict, trace: Any, answer: Any) -> str:
    """Return PASS or FAIL for one finished episode. Never raises."""
    try:
        if not isinstance(task_id, str):
            return FAIL
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return FAIL
