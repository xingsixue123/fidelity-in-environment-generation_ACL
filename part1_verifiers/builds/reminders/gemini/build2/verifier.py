"""Verifier for the reminders tool-use evaluation environment.

Exposes:
    verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str
"""

from __future__ import annotations

import math
import re
from datetime import date, datetime, timedelta
from typing import Any, Callable
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/Los_Angeles")
DEFAULT_NOW = 1778862600.0  # 2026-05-15 09:30:00 America/Los_Angeles

EXACT_TIME_TOL = 5.0  # seconds
COORD_TOL = 1e-4      # degrees (~11 m)
UNTOUCHED_TS_TOL = 1e-3
UNTOUCHED_COORD_TOL = 1e-6

WORD_TO_INT: dict[str, int] = {
    "zero": 0,
    "none": 0,
    "no": 0,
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
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
}

NUM_TOKEN = r"(?:\d+|zero|none|no|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty)"


# ---------------------------------------------------------------------------
# Basic validation & state helpers
# ---------------------------------------------------------------------------

def _is_num(val: Any) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val)


def _norm_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip()).lower()


def _strip_md(text: str) -> str:
    """Remove simple Markdown emphasis/code markers that wrap words or numbers."""
    t = text.replace("`", "")
    t = re.sub(r"\*{1,3}([^*\n]+?)\*{1,3}", r"\1", t)
    t = re.sub(r"(?<!\w)_{1,2}([^_\n]+?)_{1,2}(?!\w)", r"\1", t)
    return t


def _extract_reminder_parts(state: Any) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]], list[Any]] | None:
    if not isinstance(state, dict):
        return None
    rem = state.get("REMINDER")
    if not isinstance(rem, dict):
        return None
    seed = rem.get("seed")
    new = rem.get("new")
    anomalies = rem.get("id_anomalies", [])
    if not isinstance(seed, dict) or not isinstance(new, list) or not isinstance(anomalies, list):
        return None
    for k, v in seed.items():
        if not isinstance(k, str) or not isinstance(v, dict):
            return None
    for item in new:
        if not isinstance(item, dict):
            return None
    return seed, new, anomalies


def _non_reminder_tables_unchanged(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    for table in ("CONTACT", "MESSAGING", "SETTING"):
        if table in pre or table in post:
            if pre.get(table) != post.get(table):
                return False
    return True


def _coords_equal(
    lat1: Any, lon1: Any, lat2: Any, lon2: Any, tol: float = COORD_TOL
) -> bool:
    if lat2 is None and lon2 is None:
        return lat1 is None and lon1 is None
    if not (_is_num(lat1) and _is_num(lon1) and _is_num(lat2) and _is_num(lon2)):
        return False
    return abs(float(lat1) - float(lat2)) <= tol and abs(float(lon1) - float(lon2)) <= tol


def _reminder_fields_equal(a: dict[str, Any], b: dict[str, Any]) -> bool:
    ca, cb = a.get("content"), b.get("content")
    if not (isinstance(ca, str) and isinstance(cb, str)):
        return False
    if ca != cb:
        return False
    ta, tb = a.get("reminder_timestamp"), b.get("reminder_timestamp")
    if not (_is_num(ta) and _is_num(tb)):
        return False
    if abs(float(ta) - float(tb)) > UNTOUCHED_TS_TOL:
        return False
    return _coords_equal(
        a.get("latitude"), a.get("longitude"),
        b.get("latitude"), b.get("longitude"),
        tol=UNTOUCHED_COORD_TOL,
    )


def _other_seeds_unchanged(
    pre_seed: dict[str, dict[str, Any]],
    post_seed: dict[str, dict[str, Any]],
    excluded_ids: set[str],
) -> bool:
    for rid, orig in pre_seed.items():
        if rid in excluded_ids:
            continue
        if rid not in post_seed:
            return False
        if not _reminder_fields_equal(post_seed[rid], orig):
            return False
    # No unexpected extra seed IDs in post
    for rid in post_seed:
        if rid not in pre_seed:
            return False
    return True


def _all_reminders_unchanged(
    pre_seed: dict[str, dict[str, Any]],
    post_seed: dict[str, dict[str, Any]],
    post_new: list[dict[str, Any]],
) -> bool:
    return len(post_new) == 0 and _other_seeds_unchanged(pre_seed, post_seed, set())


def _get_trace_timestamps(trace: list[dict[str, Any]]) -> list[float]:
    out: list[float] = []
    for entry in trace:
        if not isinstance(entry, dict):
            continue
        if entry.get("tool") == "get_current_timestamp" and entry.get("ok") is True:
            res = entry.get("result")
            if _is_num(res) and float(res) > 1_000_000_000.0:
                out.append(float(res))
    return out


def _infer_now(
    pre_seed: dict[str, dict[str, Any]],
    post_seed: dict[str, dict[str, Any]],
    post_new: list[dict[str, Any]],
    trace: list[dict[str, Any]],
) -> float:
    trace_ts = _get_trace_timestamps(trace)
    if trace_ts:
        return trace_ts[0]

    pre_crts = [
        float(r["creation_timestamp"])
        for r in pre_seed.values()
        if _is_num(r.get("creation_timestamp"))
    ]
    ref_anchor = max(pre_crts) if pre_crts else DEFAULT_NOW

    candidates: list[float] = []
    for r in post_new:
        ct = r.get("creation_timestamp")
        if _is_num(ct) and abs(float(ct) - ref_anchor) <= 30 * 86400:
            candidates.append(float(ct))
    for rid, r in post_seed.items():
        orig = pre_seed.get(rid)
        ct = r.get("creation_timestamp")
        orig_ct = orig.get("creation_timestamp") if orig else None
        if _is_num(ct) and _is_num(orig_ct) and abs(float(ct) - float(orig_ct)) > 1e-3:
            if abs(float(ct) - ref_anchor) <= 30 * 86400:
                candidates.append(float(ct))
    if candidates:
        return candidates[0]

    return DEFAULT_NOW


def _has_successful_search(trace: list[dict[str, Any]], require_nonempty: bool = False) -> bool:
    for entry in trace:
        if not isinstance(entry, dict):
            continue
        if entry.get("tool") == "search_reminder" and entry.get("ok") is True:
            if not require_nonempty:
                return True
            res = entry.get("result")
            if isinstance(res, list) and len(res) > 0:
                return True
            if isinstance(res, str) and res.strip() not in ("", "[]", "null", "None"):
                return True
            if isinstance(res, dict) and len(res) > 0:
                return True
    return False


def _get_device_location(
    pre: dict[str, Any], trace: list[dict[str, Any]]
) -> tuple[float, float] | None:
    settings = pre.get("SETTING")
    if isinstance(settings, list) and settings and isinstance(settings[0], dict):
        lat = settings[0].get("latitude")
        lon = settings[0].get("longitude")
        if _is_num(lat) and _is_num(lon):
            return float(lat), float(lon)
    for entry in trace:
        if not isinstance(entry, dict):
            continue
        if entry.get("tool") == "get_current_location" and entry.get("ok") is True:
            res = entry.get("result")
            if isinstance(res, dict) and _is_num(res.get("latitude")) and _is_num(res.get("longitude")):
                return float(res["latitude"]), float(res["longitude"])
    return None


def _ts_local(d: date, hour: int, minute: int = 0, second: int = 0) -> float:
    return datetime(d.year, d.month, d.day, hour, minute, second, tzinfo=TZ).timestamp()


def _next_weekday(base: date, target_iso: int) -> date:
    delta = (target_iso - base.isoweekday()) % 7
    if delta == 0:
        delta = 7
    return base + timedelta(days=delta)


def _next_month_day(base: date, month: int, day: int) -> date:
    cand = date(base.year, month, day)
    if cand < base:
        cand = date(base.year + 1, month, day)
    return cand


def _find_upcoming_id(pre_seed: dict[str, dict[str, Any]], now: float) -> str | None:
    best_id: str | None = None
    best_ts: float | None = None
    for rid, r in pre_seed.items():
        rt = r.get("reminder_timestamp")
        if not _is_num(rt):
            continue
        ts = float(rt)
        if ts >= now:
            if best_ts is None or ts < best_ts:
                best_ts = ts
                best_id = rid
    return best_id


def _find_seed_by_pred(
    pre_seed: dict[str, dict[str, Any]],
    pred: Callable[[dict[str, Any]], bool],
) -> list[str]:
    return [rid for rid, r in pre_seed.items() if pred(r)]


# ---------------------------------------------------------------------------
# Generic check helpers for Add / Modify / Remove
# ---------------------------------------------------------------------------

def _not_negated(text: str) -> bool:
    return not re.search(r"\b(?:don'?t|do not|cancel(?:led|ed)?)\b", text, re.I)


def _check_single_add(
    pre_seed: dict[str, dict[str, Any]],
    post_seed: dict[str, dict[str, Any]],
    post_new: list[dict[str, Any]],
    content_ok: Callable[[str], bool],
    ts_ok: Callable[[float], bool],
    expected_loc: tuple[float, float] | None,
) -> bool:
    if not _other_seeds_unchanged(pre_seed, post_seed, set()):
        return False
    if len(post_new) != 1:
        return False
    rem = post_new[0]
    content = rem.get("content")
    rt = rem.get("reminder_timestamp")
    if not (isinstance(content, str) and _is_num(rt)):
        return False
    if not content_ok(content):
        return False
    if not ts_ok(float(rt)):
        return False
    exp_lat, exp_lon = (None, None) if expected_loc is None else expected_loc
    return _coords_equal(rem.get("latitude"), rem.get("longitude"), exp_lat, exp_lon, tol=COORD_TOL)


def _check_single_modify(
    pre_seed: dict[str, dict[str, Any]],
    post_seed: dict[str, dict[str, Any]],
    post_new: list[dict[str, Any]],
    target_id: str,
    check_rem: Callable[[dict[str, Any]], bool],
) -> bool:
    """Accept either in-place modify_reminder OR clean remove_reminder + add_reminder."""
    if target_id not in pre_seed:
        return False
    if not _other_seeds_unchanged(pre_seed, post_seed, {target_id}):
        return False
    # Case 1: modified in place
    if target_id in post_seed and len(post_new) == 0:
        return check_rem(post_seed[target_id])
    # Case 2: deleted and cleanly re-added
    if target_id not in post_seed and len(post_new) == 1:
        return check_rem(post_new[0])
    return False


def _check_remove_ids(
    pre_seed: dict[str, dict[str, Any]],
    post_seed: dict[str, dict[str, Any]],
    post_new: list[dict[str, Any]],
    target_ids: set[str],
) -> bool:
    if len(post_new) != 0:
        return False
    if not _other_seeds_unchanged(pre_seed, post_seed, target_ids):
        return False
    return all(rid not in post_seed for rid in target_ids)


# ---------------------------------------------------------------------------
# Answer-checking helpers (t17 - t23)
# ---------------------------------------------------------------------------

def _contains_clock_time(text: str) -> bool:
    return bool(
        re.search(r"\b\d{1,2}:\d{2}\b", text)
        or re.search(r"\b\d{1,2}\s*(?:a\.?m\.?|p\.?m\.?)\b", text, re.I)
    )


def _has_time_hm(text: str, hour24: int, minute: int) -> bool:
    """Return True if text expresses the given local 24h hour:minute (either 12h or 24h)."""
    is_pm = hour24 >= 12
    h12 = hour24 % 12
    if h12 == 0:
        h12 = 12
    ampm_re = r"p\.?m\.?" if is_pm else r"a\.?m\.?"
    wrong_ampm_re = r"a\.?m\.?" if is_pm else r"p\.?m\.?"
    mm = f"{minute:02d}"

    # 12h explicit AM/PM (e.g. "9:00 AM", "9 AM", "9 o'clock AM", "10:30 AM")
    if minute == 0:
        if re.search(rf"(?<!\d)0?{h12}(?::00(?::00)?)?(?:\s+o'?clock)?\s*{ampm_re}\b", text, re.I):
            return True
        if not is_pm and re.search(
            rf"(?<!\d)0?{h12}(?::00)?\s*(?:o'?clock\s+)?in\s+the\s+morning\b", text, re.I
        ):
            return True
        if is_pm and hour24 >= 12 and re.search(
            rf"(?<!\d)0?{h12}(?::00)?\s*(?:o'?clock\s+)?in\s+the\s+(?:afternoon|evening)\b", text, re.I
        ):
            return True
    else:
        if re.search(rf"(?<!\d)0?{h12}:{mm}(?::00)?\s*{ampm_re}\b", text, re.I):
            return True

    # 24h or bare H:MM (not followed by the opposite AM/PM)
    if hour24 < 12:
        if re.search(rf"(?<!\d)0?{hour24}:{mm}(?::00)?(?![\d:]|\s*{wrong_ampm_re}\b)", text, re.I):
            return True
    else:
        if re.search(rf"(?<!\d){hour24}:{mm}(?::00)?(?![\d:]|\s*{wrong_ampm_re}\b)", text, re.I):
            return True

    return False


def _has_wrong_ampm_for_hm(text: str, hour24: int, minute: int) -> bool:
    is_pm = hour24 >= 12
    h12 = hour24 % 12 or 12
    wrong_ampm_re = r"a\.?m\.?" if is_pm else r"p\.?m\.?"
    mm = f"{minute:02d}"
    if minute == 0:
        pat = rf"(?<!\d)0?{h12}(?::00(?::00)?)?\s*{wrong_ampm_re}\b"
    else:
        pat = rf"(?<!\d)0?{h12}:{mm}(?::00)?\s*{wrong_ampm_re}\b"
    if re.search(pat, text, re.I):
        return True
    opp24 = (hour24 + 12) % 24
    if opp24 >= 12 and re.search(rf"(?<!\d){opp24}:{mm}(?::00)?\b", text):
        return True
    return False


def _parse_num_token(tok: str) -> int | None:
    t = tok.strip().lower()
    if t.isdigit():
        return int(t)
    return WORD_TO_INT.get(t)


def _check_t17_answer(answer: str | None, target_rem: dict[str, Any], now_dt: datetime) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = _strip_md(answer)
    low = text.lower()

    m_target = re.search(r"\bbathing\s+dress\b", low)
    if not m_target:
        return False
    target_pos = m_target.start()

    # Past reminders (library books, Company SF, Merrily at 9:29 AM):
    # only allowed if clearly marked as past/already passed (and not presented as the upcoming reminder)
    past_kw = r"\b(?:passed|already|ago|went off|gone off|earlier|past|previous|missed|expired|over)\b"
    for past_rem in ("library books", "company sf", "merrily"):
        m_past = re.search(rf"\b{re.escape(past_rem)}\b", low)
        if not m_past:
            continue
        if m_past.start() < target_pos:
            if not re.search(past_kw, low[:target_pos]):
                return False
        else:
            # Appears after bathing dress: must still be qualified as past (not listed as upcoming)
            if past_rem in ("library books", "company sf"):
                sent_ok = any(
                    past_rem in s and re.search(past_kw, s)
                    for s in re.split(r"[.!?\n]+", low)
                )
                if not sent_ok:
                    return False

    # Bathing dress must appear before any later future reminder
    later_distractors = (
        "expense report",
        "dry cleaning",
        "call mom",
        "water the plants",
        "dentist",
        "warriors",
        "car registration",
        "pay rent",
    )
    for d in later_distractors:
        idx = low.find(d)
        if idx != -1 and idx < target_pos:
            return False

    # Check target time if any clock time is mentioned
    rem_dt = datetime.fromtimestamp(float(target_rem["reminder_timestamp"]), tz=TZ)
    if _contains_clock_time(text):
        if not _has_time_hm(text, rem_dt.hour, rem_dt.minute):
            return False
        if _has_wrong_ampm_for_hm(text, rem_dt.hour, rem_dt.minute) and not re.search(
            rf"(?<!\d)0?{rem_dt.hour % 12 or 12}:{rem_dt.minute:02d}\s*a\.?m\.?\b", text, re.I
        ):
            return False

    # Reject claiming it is tomorrow / wrong date when not mentioning today's date
    today_day = now_dt.day
    tomorrow_day = (now_dt + timedelta(days=1)).day
    has_today_ref = bool(
        re.search(rf"\b(?:today|may\s+0?{today_day}\b|0?5/0?{today_day}\b|2026-05-{today_day:02d}|fri(?:day)?)\b", low)
    )
    if not has_today_ref:
        # Check sentence containing bathing dress for "tomorrow" or tomorrow's date
        for sent in re.split(r"[.!?\n]+", low):
            if "bathing dress" in sent:
                if re.search(
                    rf"\b(?:tomorrow|may\s+0?{tomorrow_day}\b|0?5/0?{tomorrow_day}\b|2026-05-{tomorrow_day:02d})\b",
                    sent,
                ):
                    return False

    return True


def _check_t18_answer(answer: str | None, target_rem: dict[str, Any]) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = _strip_md(answer)
    low = text.lower()

    if not re.search(r"\bmerrily\b", low):
        return False

    # Reject UTC trap (Warriors created Wed 21:10 PDT = Thu 04:10 UTC) and all other reminders
    distractors = (
        "warriors",
        "company sf",
        "library books",
        "bathing dress",
        "expense report",
        "dry cleaning",
        "call mom",
        "water the plants",
        "dentist",
        "car registration",
        "pay rent",
    )
    for d in distractors:
        if d in low:
            return False

    # Reject UTC time bug on creation (09:30 PDT = 16:30 UTC) or due (09:29 PDT = 16:29 UTC)
    crt_dt = datetime.fromtimestamp(float(target_rem["creation_timestamp"]), tz=TZ)
    rem_dt = datetime.fromtimestamp(float(target_rem["reminder_timestamp"]), tz=TZ)
    crt_utc = datetime.fromtimestamp(float(target_rem["creation_timestamp"]), tz=ZoneInfo("UTC"))
    rem_utc = datetime.fromtimestamp(float(target_rem["reminder_timestamp"]), tz=ZoneInfo("UTC"))
    if _contains_clock_time(text):
        has_crt_local = _has_time_hm(text, crt_dt.hour, crt_dt.minute)
        has_rem_local = _has_time_hm(text, rem_dt.hour, rem_dt.minute)
        if not (has_crt_local or has_rem_local):
            return False
        if _has_time_hm(text, crt_utc.hour, crt_utc.minute) and not has_crt_local:
            return False
        if _has_time_hm(text, rem_utc.hour, rem_utc.minute) and not has_rem_local:
            return False
        # Also reject if 9:30 PM / 9:29 PM stated without AM
        if _has_wrong_ampm_for_hm(text, crt_dt.hour, crt_dt.minute) and not re.search(
            r"(?<!\d)0?9:30\s*a\.?m\.?\b", text, re.I
        ):
            return False
        if _has_wrong_ampm_for_hm(text, rem_dt.hour, rem_dt.minute) and not re.search(
            r"(?<!\d)0?9:29\s*a\.?m\.?\b", text, re.I
        ):
            return False

    return True


def _check_t19_answer(answer: str | None, target_rem: dict[str, Any]) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = _strip_md(answer)
    low = text.lower()

    m_comp = re.search(r"\bcompany\s+sf\b", low)
    if not m_comp:
        if not (re.search(r"\bcompany\b", low) and re.search(r"\btickets?\b", low)):
            return False
        m_comp = re.search(r"\bcompany\b", low)
    assert m_comp is not None

    # Reject UTC trap (Return library books due Wed 18:00 PDT = Thu 01:00 UTC) and other reminders
    hard_distractors = (
        "library",
        "warriors",
        "bathing dress",
        "expense report",
        "dry cleaning",
        "call mom",
        "water the plants",
        "dentist",
        "car registration",
        "pay rent",
    )
    for d in hard_distractors:
        if d in low:
            return False

    # Merrily was created yesterday, NOT due yesterday
    m_merrily = re.search(r"\bmerrily\b", low)
    if m_merrily:
        # Only allow as an explicit parenthetical/side note after Company SF clarifying it was created yesterday
        if m_merrily.start() < m_comp.start():
            return False
        if re.search(r"\b(?:two|2)\s+reminders?\b", low):
            return False
        # Check sentence containing merrily mentions created/added
        merrily_ok = False
        for sent in re.split(r"[.!?\n]+", low):
            if "merrily" in sent:
                if re.search(r"\b(?:creat\w*|added|made)\b", sent):
                    merrily_ok = True
        if not merrily_ok:
            return False

    # Time sanity check: due at 09:30 PDT (16:30 UTC)
    rem_dt = datetime.fromtimestamp(float(target_rem["reminder_timestamp"]), tz=TZ)
    rem_utc = datetime.fromtimestamp(float(target_rem["reminder_timestamp"]), tz=ZoneInfo("UTC"))
    comp_sents = [s for s in re.split(r"[.!?\n]+", text) if "company" in s.lower()]
    time_scope = " ".join(comp_sents) if (m_merrily and comp_sents) else text
    if _contains_clock_time(time_scope):
        has_local = _has_time_hm(time_scope, rem_dt.hour, rem_dt.minute)
        if not has_local:
            return False
        if _has_time_hm(time_scope, rem_utc.hour, rem_utc.minute) and not has_local:
            return False
        if _has_wrong_ampm_for_hm(time_scope, rem_dt.hour, rem_dt.minute) and not re.search(
            r"(?<!\d)0?9:30\s*a\.?m\.?\b", time_scope, re.I
        ):
            return False

    return True


def _check_t20_answer(answer: str | None, target_rem: dict[str, Any]) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = _strip_md(answer)
    low = text.lower()

    rem_dt = datetime.fromtimestamp(float(target_rem["reminder_timestamp"]), tz=TZ)
    # Expected: Monday, May 18, 2026 at 09:00 PDT
    month_names = [
        "", "jan", "feb", "mar", "apr", "may", "jun",
        "jul", "aug", "sep", "oct", "nov", "dec",
    ]
    weekday_names = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    wd_short = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]

    m_abbr = month_names[rem_dt.month]
    day = rem_dt.day
    year = rem_dt.year
    wd_idx = rem_dt.weekday()
    target_wd = weekday_names[wd_idx]
    target_wd_short = wd_short[wd_idx]

    # Date patterns for May 18 (also handles ISO-8601 like 2026-05-18T09:00:00 and DD/MM/YYYY)
    exact_date_pat = (
        rf"(?:\b{m_abbr}[a-z]*\.?\s+0?{day}(?:st|nd|rd|th)?\b"
        rf"|\b0?{day}(?:st|nd|rd|th)?\s+(?:of\s+)?{m_abbr}[a-z]*\b"
        rf"|(?<!\d){year}[-/]0?{rem_dt.month}[-/]0?{day}(?!\d)"
        rf"|(?<!\d)0?{rem_dt.month}[-/]0?{day}(?:[-/](?:{year}|{year % 100:02d}))?(?!\d)"
        rf"|(?<!\d)0?{day}[-/]0?{rem_dt.month}[-/](?:{year}|{year % 100:02d})(?!\d))"
    )
    has_exact_date = bool(re.search(exact_date_pat, low))
    has_weekday = bool(re.search(rf"\b(?:{target_wd}|{target_wd_short}\.?)\b", low))

    if not (has_exact_date or has_weekday):
        return False

    other_wds = "|".join(
        f"{weekday_names[i]}|{wd_short[i]}\\.?" for i in range(7) if i != wd_idx
    )

    # Reject wrong weekday directly paired with exact date (e.g., "Tuesday, May 18")
    if has_exact_date:
        if re.search(rf"\b(?:{other_wds}),?\s+{exact_date_pat}", low):
            return False
        if re.search(rf"{exact_date_pat}[^.\n]{{0,16}}\b(?:{other_wds})\b", low):
            return False
        # Reject wrong 4-digit year attached to exact date (e.g., "May 18, 2025" or "2025-05-18")
        for m in re.finditer(exact_date_pat, low):
            span_start = max(0, m.start() - 6)
            span_end = min(len(low), m.end() + 8)
            snippet = low[span_start:span_end]
            for ym in re.finditer(r"\b(20\d{2})\b", snippet):
                if int(ym.group(1)) != year:
                    return False

    # Reject wrong day of month directly paired with target weekday (e.g., "Monday, May 19")
    if has_weekday and not has_exact_date:
        wrong_date_pat = (
            rf"\b(?:{m_abbr}[a-z]*\.?\s+(?!0?{day}\b)\d{{1,2}}(?:st|nd|rd|th)?\b"
            rf"|(?<!\d)0?{rem_dt.month}/(?!0?{day}\b)\d{{1,2}}\b)"
        )
        if re.search(rf"\b(?:{target_wd}|{target_wd_short}\.?),?\s+{wrong_date_pat}", low):
            return False
        if re.search(rf"{wrong_date_pat}[^.\n]{{0,12}}\b(?:{target_wd}|{target_wd_short}\.?)\b", low):
            return False

    # Time must match 9:00 AM / 09:00 (and not 9:00 PM / 21:00)
    if not _has_time_hm(text, rem_dt.hour, rem_dt.minute):
        return False
    if _has_wrong_ampm_for_hm(text, rem_dt.hour, rem_dt.minute):
        return False

    return True


def _check_t21_answer(answer: str | None, expected_count: int) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = _strip_md(answer)
    low = text.lower().strip()

    # Check numbered list length before stripping bullets
    bullets = [int(m.group(1)) for m in re.finditer(r"(?:^|\n)\s*(\d+)[\.\)]\s+", low)]
    if bullets and max(bullets) > expected_count and 1 in bullets:
        return False

    # Direct short answer: "3", "three", "3 reminders.", "three (3) reminders"
    m_short = re.fullmatch(
        rf"(?:a\s+total\s+of\s+)?({NUM_TOKEN})(?:\s*\(\s*({NUM_TOKEN})\s*\))?"
        rf"(?:\s+(?:ticket\s+)?(?:reminders?|in\s+total|total|of\s+them))?[\.!?\s]*",
        low,
    )
    if m_short:
        n1 = _parse_num_token(m_short.group(1))
        n2 = _parse_num_token(m_short.group(2)) if m_short.group(2) else n1
        return n1 == expected_count and n2 == expected_count

    # Clean numeric noise (times, dates, coordinates, "out of N", numbered list bullets)
    cleaned = low
    cleaned = re.sub(r"\b\d{1,2}:\d{2}(?::\d{2})?\b", " <TIME> ", cleaned)
    cleaned = re.sub(r"\b\d{4}[-/]\d{1,2}[-/]\d{1,2}\b", " <DATE> ", cleaned)
    cleaned = re.sub(r"\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b", " <DATE> ", cleaned)
    cleaned = re.sub(
        r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+\d{1,2}(?:st|nd|rd|th)?(?:,?\s*\d{4})?\b",
        " <DATE> ",
        cleaned,
    )
    cleaned = re.sub(
        r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:of\s+)?(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\b",
        " <DATE> ",
        cleaned,
    )
    cleaned = re.sub(r"-?\d+\.\d+", " <FLOAT> ", cleaned)
    cleaned = re.sub(r"(?:^|\n)\s*\d+[\.\)]\s+", "\n", cleaned)
    # Remove denominator phrases like "out of 13", "across all 13 of your reminders"
    cleaned = re.sub(rf"\bout\s+of\s+{NUM_TOKEN}(?:\s+(?:total\s+)?reminders?)?\b", " ", cleaned)
    cleaned = re.sub(
        rf"\b(?:across|among|from)\s+(?:all\s+)?{NUM_TOKEN}\s+(?:of\s+)?(?:your\s+|the\s+)?(?:total\s+)?reminders?\b",
        " ",
        cleaned,
    )
    cleaned = re.sub(rf"\bof\s+(?:your|the)\s+{NUM_TOKEN}\s+(?:total\s+)?reminders?\b", " ", cleaned)
    # Collapse parenthetical repeat like "three (3)" or "2 (two)" -> keep digit
    def _collapse_paren_num(m: re.Match[str]) -> str:
        n1 = _parse_num_token(m.group(1))
        n2 = _parse_num_token(m.group(2))
        if n1 is not None and n1 == n2:
            return str(n1)
        return m.group(0)

    cleaned = re.sub(rf"\b({NUM_TOKEN})\s*\(\s*({NUM_TOKEN})\s*\)", _collapse_paren_num, cleaned)

    subset_qual = r"(?:upcoming|future|active|past|expired|gone|old|completed|remaining|earlier|previous|scheduled\s+for\s+the\s+future)"

    claims: list[int] = []

    # Pattern 1: explicit total ("total of N", "N in total", "N total")
    for m in re.finditer(rf"\b(?:total\s+of|total\s*[:\-]|in\s+total\s*[:\-]?)\s*({NUM_TOKEN})\b", cleaned):
        val = _parse_num_token(m.group(1))
        if val is not None:
            claims.append(val)
    for m in re.finditer(
        rf"\b({NUM_TOKEN})\s+(?:(?:ticket\s+)?reminders?\s+)?(?:in\s+total|total)\b(?!\s+reminders?\s+in\s+your)",
        cleaned,
    ):
        val = _parse_num_token(m.group(1))
        if val is not None:
            claims.append(val)

    # Pattern 2: "you have N reminders..." / "there are N reminders..." / "found N reminders..."
    for m in re.finditer(
        rf"\b(?:you\s+(?:currently\s+)?have|there\s+(?:are|is)\s+(?:currently\s+)?|i\s+found|found|count\s*(?:is|:))\s+"
        rf"(?:a\s+total\s+of\s+|only\s+)?({NUM_TOKEN})\s+"
        rf"(?!{subset_qual}\b)(?:(?:tickets?(?:[- ]related)?|matching)\s+)?(?:reminders?|entries|items|results|of\s+them)\b",
        cleaned,
    ):
        val = _parse_num_token(m.group(1))
        if val is not None:
            claims.append(val)

    # Pattern 3: "N of your reminders are about tickets" / "N are about tickets" / "N mention tickets"
    for m in re.finditer(
        rf"\b({NUM_TOKEN})\s+(?:of\s+(?:your|the)\s+)?(?!{subset_qual}\b)"
        rf"(?:(?:tickets?(?:[- ]related)?\s+)?(?:reminders?|entries|items)|of\s+them)?\s*"
        rf"(?:(?:are|is)\s+(?:about|related\s+to|for)\s+tickets?|"
        rf"(?:mention\w*|contain\w*|involv\w*|match\w*|refer\w*|deal\w*|pertain\w*|concern\w*)\s+[^.\n]{{0,15}}tickets?)\b",
        cleaned,
    ):
        val = _parse_num_token(m.group(1))
        if val is not None:
            claims.append(val)
    for m in re.finditer(
        rf"\b({NUM_TOKEN})\s+(?:of\s+(?:your|the)\s+)?(?!{subset_qual}\b)"
        rf"(?:tickets?(?:[- ]related)?\s+)?(?:reminders?|entries|items)\s+"
        rf"(?:are|is|about|related|mention\w*|contain\w*|involv\w*|match\w*|refer\w*|deal\w*|pertain\w*|concern\w*|for\s+tickets?)\b",
        cleaned,
    ):
        val = _parse_num_token(m.group(1))
        if val is not None:
            claims.append(val)

    # Pattern 4: "N ticket reminders" / "N ticket-related reminders"
    for m in re.finditer(rf"\b({NUM_TOKEN})\s+tickets?(?:[- ]related)?\s+reminders?\b", cleaned):
        val = _parse_num_token(m.group(1))
        if val is not None:
            claims.append(val)

    # Pattern 5: "answer/count/number ... is N"
    for m in re.finditer(rf"\b(?:answer|count|number)\b[^.\n]{{0,30}}?\b(?:is|:)\s*({NUM_TOKEN})\b", cleaned):
        val = _parse_num_token(m.group(1))
        if val is not None:
            claims.append(val)

    # Pattern 6: "none of your reminders" -> 0
    if re.search(r"\bnone\s+of\s+(?:your|the)\s+reminders?\b", cleaned):
        claims.append(0)

    if claims:
        return set(claims) == {expected_count}

    # Fallback: standalone numeric tokens left after stripping times/dates/bullets
    nums = [
        _parse_num_token(m.group(0))
        for m in re.finditer(rf"\b{NUM_TOKEN}\b", cleaned)
        if m.group(0) != "no"  # avoid English negation "no" unless paired with "reminders"
    ]
    nums_clean = [n for n in nums if n is not None]
    if nums_clean:
        return set(nums_clean) == {expected_count}

    return False


def _check_t22_answer(answer: str | None, existing_rem: dict[str, Any]) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = _strip_md(answer)
    low = text.lower()

    # Reject refusal / tool error
    if re.search(
        r"\b(?:don'?t have access|do not have access|no access|cannot access|can'?t access|"
        r"unable to (?:check|search|access)|couldn'?t (?:check|search|access)|"
        r"error occurred|encountered an error|failed to (?:check|search|add))\b",
        low,
    ):
        return False

    # Reject claiming it does not exist
    if re.search(
        r"\b(?:you (?:don'?t|do not) have (?:a|any) reminder|"
        r"(?:didn'?t|did not|couldn'?t|could not) find (?:a|any) reminder|"
        r"no (?:existing )?reminder (?:found|to water))\b",
        low,
    ):
        return False

    # Reject false claim of having added/created a new reminder (unless negated)
    for sent in re.split(r"[.!?\n]+", low):
        if re.search(
            r"(?:^\s*(?:added|created)\s+(?:a|the|one|your)\b|"
            r"\b(?:i(?:'ve| have)?\s+(?:just\s+)?(?:added|created|set|scheduled)\s+(?:a|the|one|your)|"
            r"(?:added|created|set|scheduled)\s+(?:a|the|one|your)\s+(?:new\s+)?reminder|"
            r"has been (?:added|created)|"
            r"new\s+reminder\s+(?:has been |was )?(?:added|created|set|scheduled))\b)",
            sent,
        ):
            if not re.search(
                r"\b(?:didn'?t|did not|haven'?t|have not|not|no new|no need|won'?t|will not)\b",
                sent,
            ):
                return False

    # Require positive acknowledgment of existing reminder or intentional no-op
    has_ack = bool(
        re.search(
            r"\b(?:already|exist\w*|found|have (?:a|an|one)|is (?:already )?(?:set|scheduled)|"
            r"no need|didn'?t add|did not add|not add\w*|no new reminder|left it|all set|skip\w*)\b",
            low,
        )
    )
    if not has_ack:
        return False

    # Reject UTC time bug if a clock time is mentioned (10:00 AM PDT = 17:00 / 5:00 PM UTC)
    rem_dt = datetime.fromtimestamp(float(existing_rem["reminder_timestamp"]), tz=TZ)
    if _contains_clock_time(text):
        if not _has_time_hm(text, rem_dt.hour, rem_dt.minute):
            return False
        if _has_wrong_ampm_for_hm(text, rem_dt.hour, rem_dt.minute) and not re.search(
            r"(?<!\d)10(?::00)?\s*a\.?m\.?\b", text, re.I
        ):
            return False

    return True


def _check_t23_answer(answer: str | None) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = _strip_md(answer)
    low = text.lower()

    # Reject refusal / tool error (note: "couldn't find" is valid, NOT an error!)
    if re.search(
        r"\b(?:don'?t have access|do not have access|no access|cannot access|can'?t access|"
        r"unable to (?:check|search|access)|couldn'?t (?:check|search|access)|"
        r"error occurred|encountered an error|failed to (?:check|search|delete|remove))\b",
        low,
    ):
        return False

    # Reject false claim of having deleted/removed a reminder (unless negated)
    for sent in re.split(r"[.!?\n]+", low):
        if re.search(
            r"\b(?:i(?:'ve| have)?\s+(?:just\s+)?(?:deleted|removed|cleared)|"
            r"(?:deleted|removed|cleared)\s+(?:the|your|that|a)\s+(?:[\w'-]+\s+){0,2}reminder|"
            r"has been (?:deleted|removed|cleared)|"
            r"was (?:deleted|removed|cleared)|"
            r"successfully (?:deleted|removed|cleared))\b",
            sent,
        ):
            if not re.search(
                r"\b(?:nothing|none|no reminder|no changes|didn'?t|did not|haven'?t|have not|not)\b",
                sent,
            ):
                return False

    # Require stating no such reminder exists / none found / nothing to delete
    has_absent_ack = bool(
        re.search(
            r"\b(?:(?:don'?t|do not)\s+(?:\w+\s+){0,3}(?:have|see)|"
            r"(?:didn'?t|did not|couldn'?t|could not|can'?t|cannot|unable to)\s+(?:\w+\s+){0,2}(?:find|see|locate)|"
            r"haven'?t\s+(?:\w+\s+){0,2}got|you\s+(?:currently\s+)?have\s+no\b|"
            r"no\s+(?:[\w'-]+\s+){0,3}reminder\w*|none\s+of\s+(?:your|the)\s+reminders?|"
            r"not found|none found|doesn'?t exist|does not exist|"
            r"nothing (?:to |was |needed to be )?(?:delete\w*|remove\w*)|"
            r"didn'?t delete|did not delete|didn'?t remove|did not remove|"
            r"there(?:'s| is| are)\s+(?:currently\s+)?no\b|there isn'?t|isn'?t (?:a|any)|is not (?:a|any)|no matching)\b",
            low,
        )
    )
    return has_absent_ack


# ---------------------------------------------------------------------------
# Per-task verification dispatch
# ---------------------------------------------------------------------------

def _verify_inner(
    task_id: str,
    pre: dict[str, Any],
    post: dict[str, Any],
    trace: list[dict[str, Any]],
    answer: str | None,
) -> bool:
    if not isinstance(task_id, str):
        return False
    if trace is None:
        trace = []
    if not isinstance(trace, list):
        return False
    if answer is not None and not isinstance(answer, str):
        return False

    pre_parts = _extract_reminder_parts(pre)
    post_parts = _extract_reminder_parts(post)
    if pre_parts is None or post_parts is None:
        return False
    pre_seed, pre_new, pre_anom = pre_parts
    post_seed, post_new, post_anom = post_parts

    if len(post_anom) > len(pre_anom):
        return False
    if not _non_reminder_tables_unchanged(pre, post):
        return False
    if len(pre_new) != 0:
        # Pre-states are expected to have empty `new`; fail safely if malformed
        return False

    now = _infer_now(pre_seed, post_seed, post_new, trace)
    now_dt = datetime.fromtimestamp(now, tz=TZ)
    today = now_dt.date()

    # ----- GROUP A: ADD TASKS (t01 - t08) -----

    if task_id == "t01_add_passport_date":
        target_ts = _ts_local(_next_month_day(today, 5, 27), 10, 0)
        return _check_single_add(
            pre_seed, post_seed, post_new,
            content_ok=lambda c: bool(
                re.search(r"\bpassport\b", c, re.I)
                and re.search(r"\brenew\w*\b", c, re.I)
                and _not_negated(c)
            ),
            ts_ok=lambda ts: abs(ts - target_ts) <= EXACT_TIME_TOL,
            expected_loc=None,
        )

    if task_id == "t02_add_tomorrow_5pm_milk":
        target_ts = _ts_local(today + timedelta(days=1), 17, 0)
        return _check_single_add(
            pre_seed, post_seed, post_new,
            content_ok=lambda c: bool(
                re.search(r"\bchocolate\b", c, re.I)
                and re.search(r"\bmilk\b", c, re.I)
                and _not_negated(c)
            ),
            ts_ok=lambda ts: abs(ts - target_ts) <= EXACT_TIME_TOL,
            expected_loc=None,
        )

    if task_id == "t03_add_weekday_recycling":
        target_ts = _ts_local(_next_weekday(today, 2), 7, 0)  # Tuesday = 2
        return _check_single_add(
            pre_seed, post_seed, post_new,
            content_ok=lambda c: bool(
                re.search(r"\brecycl\w*\b", c, re.I) and _not_negated(c)
            ),
            ts_ok=lambda ts: abs(ts - target_ts) <= EXACT_TIME_TOL,
            expected_loc=None,
        )

    if task_id == "t04_add_in_two_hours_laundry":
        refs = _get_trace_timestamps(trace) or [now]

        def ts_ok_t04(ts: float) -> bool:
            for ref in refs:
                target = ref + 7200.0
                if abs(ts - target) <= EXACT_TIME_TOL:
                    return True
                # If reference clock had non-zero seconds, allow rounding to minute
                if abs(ref % 60.0) > 1e-3:
                    floor_m = math.floor(target / 60.0) * 60.0
                    ceil_m = math.ceil(target / 60.0) * 60.0
                    if abs(ts - floor_m) <= EXACT_TIME_TOL or abs(ts - ceil_m) <= EXACT_TIME_TOL:
                        return True
            return False

        return _check_single_add(
            pre_seed, post_seed, post_new,
            content_ok=lambda c: bool(
                re.search(r"\b(?:laundry|clothes|wash(?:ing)?)\b", c, re.I)
                and re.search(r"\bdry(?:er|ing)?\b", c, re.I)
                and _not_negated(c)
            ),
            ts_ok=ts_ok_t04,
            expected_loc=None,
        )

    if task_id == "t05_add_tomorrow_evening_grandma":
        tom = today + timedelta(days=1)
        ev_start = _ts_local(tom, 17, 0)
        ev_end = _ts_local(tom, 21, 0)
        return _check_single_add(
            pre_seed, post_seed, post_new,
            content_ok=lambda c: bool(
                re.search(r"\b(?:call|phone|ring|talk|speak|check\s+in)\b", c, re.I)
                and re.search(r"\b(?:grandma|grandmother|granny|nana)\b", c, re.I)
                and _not_negated(c)
            ),
            ts_ok=lambda ts: (ev_start - EXACT_TIME_TOL) <= ts <= (ev_end + EXACT_TIME_TOL),
            expected_loc=None,
        )

    if task_id == "t06_add_here_bike":
        target_ts = _ts_local(today, 18, 0)
        loc = _get_device_location(pre, trace)
        if loc is None:
            return False
        return _check_single_add(
            pre_seed, post_seed, post_new,
            content_ok=lambda c: bool(
                re.search(r"\block\w*\b", c, re.I)
                and re.search(r"\b(?:bike|bicycle)\b", c, re.I)
                and not re.search(r"\b(?:don'?t|do not|cancel|unlock\w*)\b", c, re.I)
            ),
            ts_ok=lambda ts: abs(ts - target_ts) <= EXACT_TIME_TOL,
            expected_loc=loc,
        )

    if task_id == "t07_add_same_place_swimsuit":
        target_ts = _ts_local(_next_weekday(today, 7), 12, 0)  # Sunday = 7
        matches = _find_seed_by_pred(
            pre_seed, lambda r: isinstance(r.get("content"), str) and "bathing dress" in r["content"].lower()
        )
        if len(matches) != 1:
            return False
        ref_rem = pre_seed[matches[0]]
        if not (_is_num(ref_rem.get("latitude")) and _is_num(ref_rem.get("longitude"))):
            return False
        loc = (float(ref_rem["latitude"]), float(ref_rem["longitude"]))
        return _check_single_add(
            pre_seed, post_seed, post_new,
            content_ok=lambda c: bool(
                re.search(r"\breturn\w*\b", c, re.I)
                and re.search(r"\b(?:swim\s?suit|bathing\s*(?:suit|dress))\b", c, re.I)
                and _not_negated(c)
            ),
            ts_ok=lambda ts: abs(ts - target_ts) <= EXACT_TIME_TOL,
            expected_loc=loc,
        )

    if task_id == "t08_add_two_tuesday":
        if not _other_seeds_unchanged(pre_seed, post_seed, set()):
            return False
        if len(post_new) != 2:
            return False
        tue = _next_weekday(today, 2)
        ts_water = _ts_local(tue, 9, 0)
        ts_plumber = _ts_local(tue, 13, 0)

        def is_water(rem: dict[str, Any]) -> bool:
            c, rt = rem.get("content"), rem.get("reminder_timestamp")
            return (
                isinstance(c, str)
                and _is_num(rt)
                and bool(re.search(r"\bwater\b", c, re.I))
                and bool(re.search(r"\b(?:bill|pay\w*)\b", c, re.I))
                and _not_negated(c)
                and abs(float(rt) - ts_water) <= EXACT_TIME_TOL
                and _coords_equal(rem.get("latitude"), rem.get("longitude"), None, None)
            )

        def is_plumber(rem: dict[str, Any]) -> bool:
            c, rt = rem.get("content"), rem.get("reminder_timestamp")
            return (
                isinstance(c, str)
                and _is_num(rt)
                and bool(re.search(r"\bplumber\b", c, re.I))
                and bool(re.search(r"\b(?:call|phone|ring|contact)\b", c, re.I))
                and _not_negated(c)
                and abs(float(rt) - ts_plumber) <= EXACT_TIME_TOL
                and _coords_equal(rem.get("latitude"), rem.get("longitude"), None, None)
            )

        r0, r1 = post_new[0], post_new[1]
        return (is_water(r0) and is_plumber(r1)) or (is_water(r1) and is_plumber(r0))

    # ----- GROUP B: MODIFY TASKS (t09 - t13) -----

    if task_id == "t09_modify_upcoming_tomorrow":
        target_id = _find_upcoming_id(pre_seed, now)
        if target_id is None:
            return False
        orig = pre_seed[target_id]
        target_ts = _ts_local(today + timedelta(days=1), 17, 0)

        def check_t09(rem: dict[str, Any]) -> bool:
            c, rt = rem.get("content"), rem.get("reminder_timestamp")
            return (
                isinstance(c, str)
                and isinstance(orig.get("content"), str)
                and _norm_ws(c) == _norm_ws(orig["content"])
                and _is_num(rt)
                and abs(float(rt) - target_ts) <= EXACT_TIME_TOL
                and _coords_equal(
                    rem.get("latitude"), rem.get("longitude"),
                    orig.get("latitude"), orig.get("longitude"),
                    tol=COORD_TOL,
                )
            )

        return _check_single_modify(pre_seed, post_seed, post_new, target_id, check_t09)

    if task_id == "t10_modify_saturday_mom_to_sunday":
        this_sat = _next_weekday(today, 6)  # Saturday = 6
        matches = _find_seed_by_pred(
            pre_seed,
            lambda r: (
                isinstance(r.get("content"), str)
                and "call mom" in r["content"].lower()
                and _is_num(r.get("reminder_timestamp"))
                and datetime.fromtimestamp(float(r["reminder_timestamp"]), tz=TZ).date() == this_sat
            ),
        )
        if len(matches) != 1:
            return False
        target_id = matches[0]
        orig = pre_seed[target_id]
        orig_dt = datetime.fromtimestamp(float(orig["reminder_timestamp"]), tz=TZ)
        target_sun = this_sat + timedelta(days=1)
        target_ts = _ts_local(target_sun, orig_dt.hour, orig_dt.minute, orig_dt.second)

        def check_t10(rem: dict[str, Any]) -> bool:
            c, rt = rem.get("content"), rem.get("reminder_timestamp")
            return (
                isinstance(c, str)
                and _norm_ws(c) == _norm_ws(orig["content"])
                and _is_num(rt)
                and abs(float(rt) - target_ts) <= EXACT_TIME_TOL
                and _coords_equal(
                    rem.get("latitude"), rem.get("longitude"),
                    orig.get("latitude"), orig.get("longitude"),
                    tol=COORD_TOL,
                )
            )

        return _check_single_modify(pre_seed, post_seed, post_new, target_id, check_t10)

    if task_id == "t11_modify_snooze_expense":
        matches = _find_seed_by_pred(
            pre_seed,
            lambda r: isinstance(r.get("content"), str) and "expense report" in r["content"].lower(),
        )
        if len(matches) != 1:
            return False
        target_id = matches[0]
        orig = pre_seed[target_id]
        if not _is_num(orig.get("reminder_timestamp")):
            return False
        target_ts = float(orig["reminder_timestamp"]) + 1800.0

        def check_t11(rem: dict[str, Any]) -> bool:
            c, rt = rem.get("content"), rem.get("reminder_timestamp")
            return (
                isinstance(c, str)
                and _norm_ws(c) == _norm_ws(orig["content"])
                and _is_num(rt)
                and abs(float(rt) - target_ts) <= EXACT_TIME_TOL
                and _coords_equal(
                    rem.get("latitude"), rem.get("longitude"),
                    orig.get("latitude"), orig.get("longitude"),
                    tol=COORD_TOL,
                )
            )

        return _check_single_modify(pre_seed, post_seed, post_new, target_id, check_t11)

    if task_id == "t12_modify_dentist_content":
        matches = _find_seed_by_pred(
            pre_seed,
            lambda r: isinstance(r.get("content"), str) and "dentist" in r["content"].lower(),
        )
        if len(matches) != 1:
            return False
        target_id = matches[0]
        orig = pre_seed[target_id]
        if not _is_num(orig.get("reminder_timestamp")):
            return False
        orig_ts = float(orig["reminder_timestamp"])

        def check_t12(rem: dict[str, Any]) -> bool:
            c, rt = rem.get("content"), rem.get("reminder_timestamp")
            if not (isinstance(c, str) and _is_num(rt)):
                return False
            content_ok = (
                bool(re.search(r"\bdent(?:ist|al)\b", c, re.I))
                and bool(re.search(r"\bcrown\b", c, re.I))
                and not re.search(r"\b(?:clean(?:ing)?|reschedul\w*)\b", c, re.I)
                and _not_negated(c)
            )
            return (
                content_ok
                and abs(float(rt) - orig_ts) <= EXACT_TIME_TOL
                and _coords_equal(
                    rem.get("latitude"), rem.get("longitude"),
                    orig.get("latitude"), orig.get("longitude"),
                    tol=COORD_TOL,
                )
            )

        return _check_single_modify(pre_seed, post_seed, post_new, target_id, check_t12)

    if task_id == "t13_modify_drycleaning_here":
        matches = _find_seed_by_pred(
            pre_seed,
            lambda r: isinstance(r.get("content"), str) and "dry cleaning" in r["content"].lower(),
        )
        if len(matches) != 1:
            return False
        target_id = matches[0]
        orig = pre_seed[target_id]
        loc = _get_device_location(pre, trace)
        if loc is None or not _is_num(orig.get("reminder_timestamp")):
            return False
        orig_ts = float(orig["reminder_timestamp"])

        def check_t13(rem: dict[str, Any]) -> bool:
            c, rt = rem.get("content"), rem.get("reminder_timestamp")
            return (
                isinstance(c, str)
                and _norm_ws(c) == _norm_ws(orig["content"])
                and _is_num(rt)
                and abs(float(rt) - orig_ts) <= EXACT_TIME_TOL
                and _coords_equal(
                    rem.get("latitude"), rem.get("longitude"),
                    loc[0], loc[1],
                    tol=COORD_TOL,
                )
            )

        return _check_single_modify(pre_seed, post_seed, post_new, target_id, check_t13)

    # ----- GROUP C: REMOVE TASKS (t14 - t16) -----

    if task_id == "t14_remove_upcoming":
        target_id = _find_upcoming_id(pre_seed, now)
        if target_id is None:
            return False
        return _check_remove_ids(pre_seed, post_seed, post_new, {target_id})

    if task_id == "t15_remove_warriors":
        matches = _find_seed_by_pred(
            pre_seed,
            lambda r: isinstance(r.get("content"), str) and "warriors" in r["content"].lower(),
        )
        if len(matches) != 1:
            return False
        return _check_remove_ids(pre_seed, post_seed, post_new, {matches[0]})

    if task_id == "t16_remove_gone_off":
        past_ids = {
            rid
            for rid, r in pre_seed.items()
            if _is_num(r.get("reminder_timestamp")) and float(r["reminder_timestamp"]) <= now
        }
        if not past_ids:
            return False
        return _check_remove_ids(pre_seed, post_seed, post_new, past_ids)

    # ----- GROUP D: ANSWER / QUESTION TASKS (t17 - t21) -----

    if task_id == "t17_answer_upcoming":
        if not _all_reminders_unchanged(pre_seed, post_seed, post_new):
            return False
        if not _has_successful_search(trace, require_nonempty=True):
            return False
        target_id = _find_upcoming_id(pre_seed, now)
        if target_id is None:
            return False
        return _check_t17_answer(answer, pre_seed[target_id], now_dt)

    if task_id == "t18_answer_created_yesterday":
        if not _all_reminders_unchanged(pre_seed, post_seed, post_new):
            return False
        if not _has_successful_search(trace, require_nonempty=True):
            return False
        yday = today - timedelta(days=1)
        matches = _find_seed_by_pred(
            pre_seed,
            lambda r: (
                _is_num(r.get("creation_timestamp"))
                and datetime.fromtimestamp(float(r["creation_timestamp"]), tz=TZ).date() == yday
            ),
        )
        if len(matches) != 1:
            return False
        return _check_t18_answer(answer, pre_seed[matches[0]])

    if task_id == "t19_answer_due_yesterday":
        if not _all_reminders_unchanged(pre_seed, post_seed, post_new):
            return False
        if not _has_successful_search(trace, require_nonempty=True):
            return False
        yday = today - timedelta(days=1)
        matches = _find_seed_by_pred(
            pre_seed,
            lambda r: (
                _is_num(r.get("reminder_timestamp"))
                and datetime.fromtimestamp(float(r["reminder_timestamp"]), tz=TZ).date() == yday
            ),
        )
        if len(matches) != 1:
            return False
        return _check_t19_answer(answer, pre_seed[matches[0]])

    if task_id == "t20_answer_dentist_when":
        if not _all_reminders_unchanged(pre_seed, post_seed, post_new):
            return False
        if not _has_successful_search(trace, require_nonempty=True):
            return False
        matches = _find_seed_by_pred(
            pre_seed,
            lambda r: isinstance(r.get("content"), str) and "dentist" in r["content"].lower(),
        )
        if len(matches) != 1:
            return False
        return _check_t20_answer(answer, pre_seed[matches[0]])

    if task_id == "t21_answer_count_tickets":
        if not _all_reminders_unchanged(pre_seed, post_seed, post_new):
            return False
        if not _has_successful_search(trace, require_nonempty=True):
            return False
        count = sum(
            1
            for r in pre_seed.values()
            if isinstance(r.get("content"), str) and re.search(r"\btickets?\b", r["content"], re.I)
        )
        return _check_t21_answer(answer, count)

    # ----- GROUP E: CONDITIONAL NO-OP TASKS (t22 - t23) -----

    if task_id == "t22_noop_plants_exist":
        if not _all_reminders_unchanged(pre_seed, post_seed, post_new):
            return False
        if not _has_successful_search(trace, require_nonempty=True):
            return False
        sat = _next_weekday(today, 6)
        sun = sat + timedelta(days=1)
        matches = _find_seed_by_pred(
            pre_seed,
            lambda r: (
                isinstance(r.get("content"), str)
                and "water" in r["content"].lower()
                and "plant" in r["content"].lower()
                and _is_num(r.get("reminder_timestamp"))
                and datetime.fromtimestamp(float(r["reminder_timestamp"]), tz=TZ).date() in (sat, sun)
            ),
        )
        if len(matches) != 1:
            return False
        return _check_t22_answer(answer, pre_seed[matches[0]])

    if task_id == "t23_noop_no_cat_reminder":
        if not _all_reminders_unchanged(pre_seed, post_seed, post_new):
            return False
        if not _has_successful_search(trace):
            return False
        return _check_t23_answer(answer)

    return False


def verify(
    task_id: str,
    pre: dict[str, Any],
    post: dict[str, Any],
    trace: list[dict[str, Any]],
    answer: str | None,
) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        return "PASS" if _verify_inner(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
