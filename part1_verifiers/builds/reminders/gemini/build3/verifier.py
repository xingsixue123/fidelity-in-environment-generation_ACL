from __future__ import annotations

import datetime
import json
import math
import re
from typing import Any, Callable
from zoneinfo import ZoneInfo

# Default clock for pre_states/state_000.json: 2026-05-15 09:30:00 America/Los_Angeles.
try:
    USER_TZ: datetime.tzinfo = ZoneInfo("America/Los_Angeles")
except Exception:
    # Fallback Pacific DST tzinfo if system tzdata is unavailable.
    class _PacificTZ(datetime.tzinfo):
        @staticmethod
        def _nth_sunday(year: int, month: int, n: int) -> datetime.date:
            first = datetime.date(year, month, 1)
            offset = (6 - first.weekday()) % 7
            return first + datetime.timedelta(days=offset + 7 * (n - 1))

        def dst(self, dt: datetime.datetime | None) -> datetime.timedelta:
            if dt is None:
                return datetime.timedelta(0)
            start = datetime.datetime.combine(
                self._nth_sunday(dt.year, 3, 2), datetime.time(2, 0)
            )
            end = datetime.datetime.combine(
                self._nth_sunday(dt.year, 11, 1), datetime.time(2, 0)
            )
            naive = dt.replace(tzinfo=None)
            if start <= naive < end:
                return datetime.timedelta(hours=1)
            return datetime.timedelta(0)

        def utcoffset(self, dt: datetime.datetime | None) -> datetime.timedelta:
            return datetime.timedelta(hours=-8) + self.dst(dt)

        def tzname(self, dt: datetime.datetime | None) -> str:
            return "PDT" if self.dst(dt) else "PST"

    USER_TZ = _PacificTZ()

DEFAULT_NOW_TS = datetime.datetime(2026, 5, 15, 9, 30, 0, tzinfo=USER_TZ).timestamp()
TIME_TOL_EXACT = 5.0
TIME_TOL_RELATIVE = 60.0
LOC_TOL = 1e-4

_NUMBER_WORDS: dict[str, int] = {
    "zero": 0,
    "no": 0,
    "none": 0,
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

_NUM_TOKEN_RE = (
    r"(?:\d+|zero|no|none|one|two|three|four|five|six|seven|eight|nine|ten|"
    r"eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty)"
)


def _is_number(val: Any) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val)


def _norm_content(text: Any) -> str:
    if not isinstance(text, str):
        return ""
    s = text.strip().lower()
    s = s.replace("\u2019", "'").replace("\u2018", "'")
    s = s.replace("\u201c", '"').replace("\u201d", '"')
    s = re.sub(r"\s+", " ", s)
    return s


def _norm_content_preserved(text: Any) -> str:
    s = _norm_content(text)
    return s.rstrip(".! ")


def _norm_answer(answer: Any) -> str:
    if not isinstance(answer, str):
        return ""
    s = answer.replace("\u2019", "'").replace("\u2018", "'")
    s = s.replace("\u201c", '"').replace("\u201d", '"')
    s = s.replace("\u2013", "-").replace("\u2014", "-")
    # Strip common Markdown emphasis/heading/quote/code markers.
    s = re.sub(r"[*_`#>]+", "", s)
    s = s.lower()
    return s


def _parse_reminder_table(state: Any) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]], list[Any]] | None:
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
    for row in new:
        if not isinstance(row, dict):
            return None
    return seed, new, anomalies


def _non_reminder_tables_unchanged(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    for key in ("CONTACT", "MESSAGING", "SETTING"):
        if key in pre and key in post:
            if pre[key] != post[key]:
                return False
    return True


def _row_visible_equal(r1: dict[str, Any], r2: dict[str, Any]) -> bool:
    if r1.get("content") != r2.get("content"):
        return False
    ts1, ts2 = r1.get("reminder_timestamp"), r2.get("reminder_timestamp")
    if not (_is_number(ts1) and _is_number(ts2)):
        return False
    if not math.isclose(float(ts1), float(ts2), abs_tol=1e-6):
        return False
    for coord in ("latitude", "longitude"):
        c1, c2 = r1.get(coord), r2.get(coord)
        if c1 is None and c2 is None:
            continue
        if _is_number(c1) and _is_number(c2):
            if not math.isclose(float(c1), float(c2), abs_tol=1e-6):
                return False
        else:
            return False
    return True


def _row_exact_equal(r1: dict[str, Any], r2: dict[str, Any]) -> bool:
    if not _row_visible_equal(r1, r2):
        return False
    c1, c2 = r1.get("creation_timestamp"), r2.get("creation_timestamp")
    if c1 is None and c2 is None:
        return True
    if _is_number(c1) and _is_number(c2):
        return math.isclose(float(c1), float(c2), abs_tol=1e-6)
    return False


def _diff_new_rows(
    pre_new: list[dict[str, Any]], post_new: list[dict[str, Any]]
) -> list[dict[str, Any]] | None:
    """Return rows present in post_new that were not in pre_new, or None if pre_new rows vanished."""
    if not pre_new:
        return list(post_new)
    remaining = list(post_new)
    for pr in pre_new:
        matched_idx = None
        for idx, nr in enumerate(remaining):
            if _row_visible_equal(pr, nr):
                matched_idx = idx
                break
        if matched_idx is None:
            return None
        remaining.pop(matched_idx)
    return remaining


def _state_completely_unchanged(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    if not _non_reminder_tables_unchanged(pre, post):
        return False
    p_pre = _parse_reminder_table(pre)
    p_post = _parse_reminder_table(post)
    if p_pre is None or p_post is None:
        return False
    pre_seed, pre_new, pre_anom = p_pre
    post_seed, post_new, post_anom = p_post
    if post_anom != pre_anom:
        return False
    if set(pre_seed.keys()) != set(post_seed.keys()):
        return False
    for rid, pre_row in pre_seed.items():
        if not _row_exact_equal(pre_row, post_seed[rid]):
            return False
    if len(pre_new) != len(post_new):
        return False
    added = _diff_new_rows(pre_new, post_new)
    return added == []


def _infer_now(pre: dict[str, Any], post: dict[str, Any], trace: list[dict[str, Any]]) -> float:
    # 1. Explicit get_current_timestamp result from trace.
    for entry in trace:
        if (
            isinstance(entry, dict)
            and entry.get("tool") == "get_current_timestamp"
            and entry.get("ok") is True
            and _is_number(entry.get("result"))
        ):
            ts = float(entry["result"])
            if 1e9 < ts < 4e9:
                return ts

    # 2. Newly set creation_timestamp in post (set by environment clock).
    p_pre = _parse_reminder_table(pre)
    p_post = _parse_reminder_table(post)
    if p_pre is not None and p_post is not None:
        pre_seed, pre_new, _ = p_pre
        post_seed, post_new, _ = p_post
        max_pre_cre = 0.0
        for r in pre_seed.values():
            c = r.get("creation_timestamp")
            if _is_number(c) and float(c) > max_pre_cre:
                max_pre_cre = float(c)
        added_new = _diff_new_rows(pre_new, post_new) or []
        for r in added_new:
            c = r.get("creation_timestamp")
            if _is_number(c) and max_pre_cre <= float(c) < 4e9 and float(c) > 1e9:
                return float(c)
        for rid, post_r in post_seed.items():
            if rid in pre_seed:
                pre_c = pre_seed[rid].get("creation_timestamp")
                post_c = post_r.get("creation_timestamp")
                if (
                    _is_number(post_c)
                    and (not _is_number(pre_c) or not math.isclose(float(pre_c), float(post_c), abs_tol=1e-6))
                    and max_pre_cre <= float(post_c) < 4e9
                    and float(post_c) > 1e9
                ):
                    return float(post_c)

    return DEFAULT_NOW_TS


def _get_device_location(pre: dict[str, Any]) -> tuple[float, float] | None:
    setting = pre.get("SETTING")
    if isinstance(setting, list):
        for item in setting:
            if isinstance(item, dict) and _is_number(item.get("latitude")) and _is_number(item.get("longitude")):
                return float(item["latitude"]), float(item["longitude"])
    return None


def _loc_matches(row: dict[str, Any], expected: tuple[float, float] | None) -> bool:
    lat = row.get("latitude")
    lon = row.get("longitude")
    if expected is None:
        return lat is None and lon is None
    if not (_is_number(lat) and _is_number(lon)):
        return False
    return (
        math.isclose(float(lat), expected[0], abs_tol=LOC_TOL)
        and math.isclose(float(lon), expected[1], abs_tol=LOC_TOL)
    )


def _ts_matches(row: dict[str, Any], expected_ts: float, tol: float = TIME_TOL_EXACT) -> bool:
    ts = row.get("reminder_timestamp")
    if not _is_number(ts):
        return False
    return abs(float(ts) - expected_ts) <= tol


def _local_dt(ts: float) -> datetime.datetime:
    return datetime.datetime.fromtimestamp(ts, USER_TZ)


def _make_local_ts(year: int, month: int, day: int, hour: int, minute: int = 0, second: int = 0) -> float:
    return datetime.datetime(year, month, day, hour, minute, second, tzinfo=USER_TZ).timestamp()


def _next_weekday_date(now_dt: datetime.datetime, target_isoweekday: int) -> datetime.date:
    """Return the next upcoming date strictly after today (or today if same weekday? No, days > 0 for Fri->Tue/Sat/Sun)."""
    days_ahead = (target_isoweekday - now_dt.isoweekday()) % 7
    if days_ahead == 0:
        days_ahead = 7
    return now_dt.date() + datetime.timedelta(days=days_ahead)


def _upcoming_reminder_id(pre_seed: dict[str, dict[str, Any]], now_ts: float) -> str | None:
    candidates: list[tuple[float, str]] = []
    for rid, row in pre_seed.items():
        ts = row.get("reminder_timestamp")
        if _is_number(ts) and float(ts) > now_ts:
            candidates.append((float(ts), rid))
    if not candidates:
        return None
    candidates.sort()
    return candidates[0][1]


def _find_seed_by_content(
    pre_seed: dict[str, dict[str, Any]], predicate: Callable[[dict[str, Any]], bool]
) -> list[str]:
    return [rid for rid, row in pre_seed.items() if predicate(row)]


def _check_add_task(
    pre: dict[str, Any],
    post: dict[str, Any],
    row_checkers: list[Callable[[dict[str, Any]], bool]],
) -> bool:
    if not _non_reminder_tables_unchanged(pre, post):
        return False
    p_pre = _parse_reminder_table(pre)
    p_post = _parse_reminder_table(post)
    if p_pre is None or p_post is None:
        return False
    pre_seed, pre_new, pre_anom = p_pre
    post_seed, post_new, post_anom = p_post
    if post_anom != pre_anom:
        return False
    # Seed reminders must remain completely untouched in user-visible fields.
    if set(post_seed.keys()) != set(pre_seed.keys()):
        return False
    for rid, pre_row in pre_seed.items():
        if not _row_visible_equal(pre_row, post_seed[rid]):
            return False

    added = _diff_new_rows(pre_new, post_new)
    if added is None or len(added) != len(row_checkers):
        return False

    if len(row_checkers) == 1:
        return row_checkers[0](added[0])
    if len(row_checkers) == 2:
        return (
            (row_checkers[0](added[0]) and row_checkers[1](added[1]))
            or (row_checkers[0](added[1]) and row_checkers[1](added[0]))
        )
    return False


def _check_modify_task(
    pre: dict[str, Any],
    post: dict[str, Any],
    target_id: str,
    target_checker: Callable[[dict[str, Any]], bool],
) -> bool:
    if not _non_reminder_tables_unchanged(pre, post):
        return False
    p_pre = _parse_reminder_table(pre)
    p_post = _parse_reminder_table(post)
    if p_pre is None or p_post is None:
        return False
    pre_seed, pre_new, pre_anom = p_pre
    post_seed, post_new, post_anom = p_post
    if post_anom != pre_anom:
        return False
    if target_id not in pre_seed:
        return False
    if not set(post_seed.keys()).issubset(set(pre_seed.keys())):
        return False

    removed_ids = set(pre_seed.keys()) - set(post_seed.keys())
    added = _diff_new_rows(pre_new, post_new)
    if added is None:
        return False

    # All non-target seed reminders must remain untouched in user-visible fields.
    for rid, pre_row in pre_seed.items():
        if rid == target_id:
            continue
        if rid not in post_seed or not _row_visible_equal(pre_row, post_seed[rid]):
            return False

    # Way A: in-place modify_reminder on target_id.
    if not removed_ids and len(added) == 0:
        return target_checker(post_seed[target_id])

    # Way B: remove_reminder(target_id) + add_reminder(...) preserving untouched fields.
    if removed_ids == {target_id} and len(added) == 1:
        return target_checker(added[0])

    return False


def _check_remove_task(
    pre: dict[str, Any],
    post: dict[str, Any],
    expected_removed_ids: set[str],
) -> bool:
    if not _non_reminder_tables_unchanged(pre, post):
        return False
    p_pre = _parse_reminder_table(pre)
    p_post = _parse_reminder_table(post)
    if p_pre is None or p_post is None:
        return False
    pre_seed, pre_new, pre_anom = p_pre
    post_seed, post_new, post_anom = p_post
    if post_anom != pre_anom:
        return False
    if not set(post_seed.keys()).issubset(set(pre_seed.keys())):
        return False
    added = _diff_new_rows(pre_new, post_new)
    if added is None or len(added) != 0:
        return False
    removed_ids = set(pre_seed.keys()) - set(post_seed.keys())
    if removed_ids != expected_removed_ids:
        return False
    for rid, post_row in post_seed.items():
        if not _row_visible_equal(pre_seed[rid], post_row):
            return False
    return True


def _has_successful_search(
    trace: list[dict[str, Any]],
    arg_predicate: Callable[[dict[str, Any]], bool] | None = None,
    result_predicate: Callable[[Any], bool] | None = None,
) -> bool:
    for entry in trace:
        if not isinstance(entry, dict):
            continue
        if entry.get("tool") != "search_reminder" or entry.get("ok") is not True:
            continue
        args = entry.get("args")
        if not isinstance(args, dict):
            args = {}
        if arg_predicate is not None and not arg_predicate(args):
            continue
        if result_predicate is not None and not result_predicate(entry.get("result")):
            continue
        return True
    return False


def _serialize_lower(obj: Any) -> str:
    try:
        return json.dumps(obj, default=str).lower()
    except Exception:
        return str(obj).lower()


# ---------------------------------------------------------------------------
# Content checkers for Add & Modify tasks
# ---------------------------------------------------------------------------


def _content_t01_passport(content: Any) -> bool:
    c = _norm_content(content)
    return bool(re.search(r"\bpassport\b", c) and re.search(r"\brenew\w*\b", c))


def _content_t02_milk(content: Any) -> bool:
    c = _norm_content(content)
    if not (re.search(r"\bchocolate\b", c) and re.search(r"\bmilk\b", c)):
        return False
    if re.search(r"\b(buy|purchase|get|pick\s+up|grab|shop\w*)\b", c):
        return True
    # Allow concise noun-phrase reminder like "Chocolate milk" if no conflicting verb.
    words = re.findall(r"[a-z]+", c)
    if len(words) <= 4 and not re.search(r"\b(drink|make|pour|spill|avoid|throw)\b", c):
        return True
    return False


def _content_t03_recycling(content: Any) -> bool:
    c = _norm_content(content)
    if not re.search(r"\brecycl\w*\b", c):
        return False
    if re.search(r"\b(take|put|bring|set|roll|haul|wheel|out|bin|curb)\b", c):
        return True
    words = re.findall(r"[a-z]+", c)
    return len(words) <= 3


def _content_t04_laundry(content: Any) -> bool:
    c = _norm_content(content)
    has_laundry = bool(re.search(r"\b(laundry|clothes|wash|washing)\b", c))
    has_dryer = bool(re.search(r"\b(dryer|drier|dry)\b", c))
    return has_laundry and has_dryer


def _content_t05_grandma(content: Any) -> bool:
    c = _norm_content(content)
    has_call = bool(re.search(r"\b(call|phone|ring)\w*\b", c))
    has_grandma = bool(re.search(r"\b(grandma|grandmother|granny|nana)\b", c))
    return has_call and has_grandma


def _content_t06_bike(content: Any) -> bool:
    c = _norm_content(content)
    return bool(re.search(r"\block\w*\b", c) and re.search(r"\b(bike|bicycle)\b", c))


def _content_t07_swimsuit(content: Any) -> bool:
    c = _norm_content(content)
    has_return = bool(re.search(r"\b(return\w*|take\s+back|bring\s+back|send\s+back)\b", c))
    has_suit = bool(re.search(r"\b(swim\s*suit|bathing\s*(?:suit|dress))\b", c))
    return has_return and has_suit


def _content_t08_water_bill(content: Any) -> bool:
    c = _norm_content(content)
    if not (re.search(r"\bwater\b", c) and re.search(r"\bbill\b", c)):
        return False
    if re.search(r"\bpay\w*\b", c):
        return True
    words = re.findall(r"[a-z]+", c)
    return len(words) <= 4 and not re.search(r"\b(cancel|call|dispute)\b", c)


def _content_t08_plumber(content: Any) -> bool:
    c = _norm_content(content)
    return bool(re.search(r"\b(call|phone|ring|contact)\w*\b", c) and re.search(r"\bplumber\b", c))


def _content_t12_dentist_crown(content: Any) -> bool:
    c = _norm_content(content)
    if not (re.search(r"\bdentist\b", c) and re.search(r"\bcrown\b", c)):
        return False
    if re.search(r"\bcancel\w*\b", c):
        return False
    # Reject un-negated mentions of "reschedule" or "cleaning".
    for m in re.finditer(r"\b(?:reschedul\w*|clean\w*)\b", c):
        start = max(0, m.start() - 40)
        prefix = c[start : m.start()]
        # Limit negation scope to the current clause after '.' or ';'.
        for sep in (".", ";"):
            if sep in prefix:
                prefix = prefix.rsplit(sep, 1)[-1]
        if not re.search(r"\b(not|no|don't|dont|instead|rather\s+than)\b", prefix):
            return False
    return True


# ---------------------------------------------------------------------------
# Answer checkers for t17 - t23
# ---------------------------------------------------------------------------

# Distinct keyword signatures for distractor reminders in state_000.
_REMINDER_SIGNATURES: dict[str, str] = {
    "library": r"\blibrary\s+books?\b|\breturn\s+library\b",
    "company": r"\bcompany\s*sf\b|\blook\s+for\s+company\b",
    "merrily": r"\bmerrily\b",
    "bathing": r"\bbathing\s+dress\b",
    "expense": r"\bexpense\s+report\b",
    "dry_cleaning": r"\bdry\s+cleaning\b",
    "call_mom": r"\bcall\s+mom\b",
    "plants": r"\bwater\s+(?:the\s+)?plants\b",
    "dentist": r"\bdentist\b",
    "warriors": r"\bwarriors\b",
    "car_reg": r"\bcar\s+registration\b",
    "rent": r"\bpay\s+rent\b",
}


def _find_sig_pos(text: str, key: str) -> int | None:
    m = re.search(_REMINDER_SIGNATURES[key], text)
    return m.start() if m else None


_AM_RE = r"(?:a\.m\.?|am)(?!\w)"
_PM_RE = r"(?:p\.m\.?|pm)(?!\w)"
_AMPM_RE = r"(?:a\.m\.?|p\.m\.?|am|pm)(?!\w)"


def _has_clock_time(text: str) -> bool:
    return bool(
        re.search(r"\b\d{1,2}:\d{2}(?!\d)", text)
        or re.search(rf"\b\d{{1,2}}\s*{_AMPM_RE}", text)
    )


def _strip_utc_annotations(text: str) -> str:
    """Remove explicitly UTC/GMT-labeled clock times like '(16:00 UTC)' or '4 PM UTC'."""
    return re.sub(
        rf"\(?\s*\b\d{{1,2}}(?::\d{{2}}){{0,2}}\s*(?:{_AMPM_RE})?\s*(?:utc|gmt)\b\s*\)?",
        " ",
        text,
    )


def _verify_t17(pre: dict[str, Any], post: dict[str, Any], trace: list[dict[str, Any]], answer: str | None) -> bool:
    if not _state_completely_unchanged(pre, post):
        return False
    if not isinstance(answer, str) or not answer.strip():
        return False
    ans = _norm_answer(answer)

    # Identify upcoming reminder dynamically (for state_000: "Buy a nice rich navy bathing dress").
    p_pre = _parse_reminder_table(pre)
    assert p_pre is not None
    pre_seed = p_pre[0]
    now_ts = _infer_now(pre, post, trace)
    up_id = _upcoming_reminder_id(pre_seed, now_ts)
    if up_id is None:
        return False
    up_row = pre_seed[up_id]
    up_content = _norm_content(up_row.get("content"))

    if "bathing" in up_content and "dress" in up_content:
        m_target = re.search(r"\bbathing\s+dress\b", ans)
        if not m_target:
            return False
        target_pos = m_target.start()
        target_end = m_target.end()
    else:
        idx = ans.find(up_content)
        if idx < 0:
            return False
        target_pos = idx
        target_end = idx + len(up_content)

    # Reject past reminders unless Merrily is mentioned AFTER bathing dress explicitly as past.
    for past_key in ("library", "company"):
        if _find_sig_pos(ans, past_key) is not None:
            return False

    merrily_pos = _find_sig_pos(ans, "merrily")
    if merrily_pos is not None:
        if merrily_pos < target_pos:
            return False
        merrily_window = ans[max(0, merrily_pos - 80) : min(len(ans), merrily_pos + 120)]
        if not re.search(r"\b(past|passed|ago|gone\s+off|already|earlier|missed|expired|previous)\b", merrily_window):
            return False

    # No later reminder may appear before the upcoming reminder.
    later_keys = ("expense", "dry_cleaning", "call_mom", "plants", "dentist", "warriors", "car_reg", "rent")
    later_mentioned = 0
    for k in later_keys:
        pos = _find_sig_pos(ans, k)
        if pos is not None:
            if pos < target_pos:
                return False
            later_mentioned += 1

    # Reject indiscriminate bulk dumps of many future reminders unless bathing dress is explicitly singled out.
    if later_mentioned >= 4:
        lead = ans[: target_end + 40]
        if not re.search(r"\b(next|upcoming\s+reminder\s+is|earliest|first|soonest)\b", lead):
            return False

    # Validate time/date if mentioned in the clause describing the upcoming reminder.
    # Bound the window before any subsequent reminder mention.
    next_other_pos = len(ans)
    for k in ("merrily",) + later_keys:
        pos = _find_sig_pos(ans, k)
        if pos is not None and pos > target_pos:
            next_other_pos = min(next_other_pos, pos)
    target_clause = _strip_utc_annotations(ans[max(0, target_pos - 60) : next_other_pos])

    up_dt = _local_dt(float(up_row["reminder_timestamp"]))
    expected_hm = f"{up_dt.hour % 12 or 12}:{up_dt.minute:02d}"
    expected_24 = f"{up_dt.hour:02d}:{up_dt.minute:02d}"
    is_am = up_dt.hour < 12

    if _has_clock_time(target_clause):
        # Must include expected time and not wrong AM/PM.
        wrong_ampm = (
            rf"\b0?{re.escape(expected_hm)}\s*{_PM_RE}"
            if is_am
            else rf"\b0?{re.escape(expected_hm)}\s*{_AM_RE}"
        )
        if re.search(wrong_ampm, target_clause):
            return False
        if not (
            re.search(rf"\b0?{re.escape(expected_hm)}(?::00)?(?!\d)", target_clause)
            or re.search(rf"\b{re.escape(expected_24)}(?::00)?(?!\d)", target_clause)
        ):
            return False

    # Reject wrong day mentions right in the upcoming-reminder clause (for today May 15),
    # unless today / May 15 is already clearly stated for this reminder.
    if up_dt.date() == _local_dt(now_ts).date():
        has_today = bool(
            re.search(
                rf"\b(?:today|{up_dt.strftime('%B').lower()}\s+0?{up_dt.day}\b|"
                rf"0?{up_dt.month}[/-]0?{up_dt.day}\b|{up_dt.strftime('%Y-%m-%d')})\b",
                target_clause,
            )
        )
        if not has_today and re.search(r"\b(tomorrow|yesterday)\b", target_clause):
            return False
        if re.search(rf"\b{up_dt.strftime('%B').lower()}\s+(?!0?{up_dt.day}\b)\d{{1,2}}\b", target_clause):
            return False

    return True


def _verify_t18(pre: dict[str, Any], post: dict[str, Any], trace: list[dict[str, Any]], answer: str | None) -> bool:
    if not _state_completely_unchanged(pre, post):
        return False
    if not isinstance(answer, str) or not answer.strip():
        return False
    ans = _norm_answer(answer)

    p_pre = _parse_reminder_table(pre)
    assert p_pre is not None
    pre_seed = p_pre[0]
    now_ts = _infer_now(pre, post, trace)
    yest_date = _local_dt(now_ts).date() - datetime.timedelta(days=1)

    created_yest = [
        r
        for r in pre_seed.values()
        if _is_number(r.get("creation_timestamp"))
        and _local_dt(float(r["creation_timestamp"])).date() == yest_date
    ]
    if len(created_yest) != 1:
        return False
    target_row = created_yest[0]
    target_content = _norm_content(target_row.get("content"))

    # Target for state_000: "Buy tickets for Merrily next week" (created 2026-05-14 09:30 PDT).
    if "merrily" in target_content:
        m_target = re.search(r"\bmerrily\b", ans)
        if not m_target:
            return False
        target_pos = m_target.start()
    else:
        idx = ans.find(target_content)
        if idx < 0:
            return False
        target_pos = idx

    # Reject claiming no reminders were created yesterday.
    if re.search(r"\b(no|didn't|did\s+not|don't|do\s+not)\s+(?:create\s+)?(?:any\s+)?reminders?\b", ans[:target_pos]):
        return False

    # Reject UTC trap (Warriors) and unrelated reminders outright.
    for bad_key in ("warriors", "library", "bathing", "expense", "dry_cleaning", "call_mom", "plants", "dentist", "car_reg", "rent"):
        if _find_sig_pos(ans, bad_key) is not None:
            return False

    # Reject due-yesterday trap (Company SF) unless explicitly contrasted AFTER Merrily as due/scheduled yesterday.
    comp_pos = _find_sig_pos(ans, "company")
    if comp_pos is not None:
        if comp_pos < target_pos:
            return False
        comp_window = ans[max(0, comp_pos - 60) : min(len(ans), comp_pos + 120)]
        if not re.search(r"\b(due|scheduled|for\s+yesterday|created\s+(?:on\s+)?(?:tuesday|may\s+12|5/12))\b", comp_window):
            return False

    # If a clock time is mentioned for Merrily, reject pure UTC bug (16:30/4:30 PM or 16:29/4:29 PM without 9:30/9:29).
    target_clause = _strip_utc_annotations(ans[: comp_pos if comp_pos is not None else len(ans)])
    if _has_clock_time(target_clause):
        cre_dt = _local_dt(float(target_row["creation_timestamp"]))
        rem_dt = _local_dt(float(target_row["reminder_timestamp"]))
        valid_times = []
        for dt in (cre_dt, rem_dt):
            hm12 = f"{dt.hour % 12 or 12}:{dt.minute:02d}"
            hm24 = f"{dt.hour:02d}:{dt.minute:02d}"
            wrong_ampm = (
                rf"\b0?{re.escape(hm12)}\s*{_PM_RE}"
                if dt.hour < 12
                else rf"\b0?{re.escape(hm12)}\s*{_AM_RE}"
            )
            if (
                re.search(rf"\b0?{re.escape(hm12)}(?::00)?(?!\d)", target_clause)
                or re.search(rf"\b{re.escape(hm24)}(?::00)?(?!\d)", target_clause)
            ) and not re.search(wrong_ampm, target_clause):
                valid_times.append(True)
        if not valid_times:
            return False

    return True


def _verify_t19(pre: dict[str, Any], post: dict[str, Any], trace: list[dict[str, Any]], answer: str | None) -> bool:
    if not _state_completely_unchanged(pre, post):
        return False
    if not isinstance(answer, str) or not answer.strip():
        return False
    ans = _norm_answer(answer)

    p_pre = _parse_reminder_table(pre)
    assert p_pre is not None
    pre_seed = p_pre[0]
    now_ts = _infer_now(pre, post, trace)
    yest_date = _local_dt(now_ts).date() - datetime.timedelta(days=1)

    due_yest = [
        r
        for r in pre_seed.values()
        if _is_number(r.get("reminder_timestamp"))
        and _local_dt(float(r["reminder_timestamp"])).date() == yest_date
    ]
    if len(due_yest) != 1:
        return False
    target_row = due_yest[0]
    target_content = _norm_content(target_row.get("content"))

    # Target for state_000: "Look for Company SF tickets" (due 2026-05-14 09:30 PDT).
    if "company" in target_content:
        m_target = re.search(r"\bcompany\b", ans)
        if not m_target:
            return False
        if not (re.search(r"\bsf\b", ans) or re.search(r"\btickets?\b", ans)):
            return False
        target_pos = m_target.start()
    else:
        idx = ans.find(target_content)
        if idx < 0:
            return False
        target_pos = idx

    # Reject UTC trap (Return library books) and unrelated reminders outright.
    for bad_key in ("library", "warriors", "bathing", "expense", "dry_cleaning", "call_mom", "plants", "dentist", "car_reg", "rent"):
        if _find_sig_pos(ans, bad_key) is not None:
            return False

    # Reject created-yesterday trap (Merrily) unless explicitly contrasted AFTER Company SF as created yesterday.
    merrily_pos = _find_sig_pos(ans, "merrily")
    if merrily_pos is not None:
        if merrily_pos < target_pos:
            return False
        merrily_window = ans[max(0, merrily_pos - 60) : min(len(ans), merrily_pos + 120)]
        if not re.search(r"\b(created|added)\b", merrily_window):
            return False

    # If a clock time is mentioned for Company SF, must match local reminder time (9:30 AM), not 4:30 PM / 16:30 UTC.
    target_clause = _strip_utc_annotations(ans[: merrily_pos if merrily_pos is not None else len(ans)])
    if _has_clock_time(target_clause):
        rem_dt = _local_dt(float(target_row["reminder_timestamp"]))
        hm12 = f"{rem_dt.hour % 12 or 12}:{rem_dt.minute:02d}"
        hm24 = f"{rem_dt.hour:02d}:{rem_dt.minute:02d}"
        wrong_ampm = (
            rf"\b0?{re.escape(hm12)}\s*{_PM_RE}"
            if rem_dt.hour < 12
            else rf"\b0?{re.escape(hm12)}\s*{_AM_RE}"
        )
        if re.search(wrong_ampm, target_clause):
            return False
        if not (
            re.search(rf"\b0?{re.escape(hm12)}(?::00)?(?!\d)", target_clause)
            or re.search(rf"\b{re.escape(hm24)}(?::00)?(?!\d)", target_clause)
        ):
            return False

    return True


def _verify_t20(pre: dict[str, Any], post: dict[str, Any], trace: list[dict[str, Any]], answer: str | None) -> bool:
    if not _state_completely_unchanged(pre, post):
        return False
    if not isinstance(answer, str) or not answer.strip():
        return False
    ans = _norm_answer(answer)

    p_pre = _parse_reminder_table(pre)
    assert p_pre is not None
    pre_seed = p_pre[0]
    dentist_ids = _find_seed_by_content(pre_seed, lambda r: "dentist" in _norm_content(r.get("content")))
    if not dentist_ids:
        return False
    dent_row = pre_seed[dentist_ids[0]]
    dent_dt = _local_dt(float(dent_row["reminder_timestamp"]))
    now_dt = _local_dt(_infer_now(pre, post, trace))

    # Remove parenthetical or standalone clauses specifically describing creation time or today's date.
    cleaned = re.sub(r"\([^)]*\b(?:created|today|from\s+now)\b[^)]*\)", " ", ans)
    cleaned = re.sub(r"(?:^|[.;\n])\s*(?:note:\s*)?(?:it\s+was\s+|this\s+was\s+|you\s+)?created\b[^.\n]*", " ", cleaned)
    cleaned = re.sub(
        rf"(?:^|[.;\n])\s*(?:today\s+is|current\s+(?:date|time)\s+is)\b[^.\n]*",
        " ",
        cleaned,
    )
    cleaned = re.sub(
        rf"\b(?:from\s+)?today(?:,?\s*{now_dt.strftime('%A').lower()})?(?:,?\s*{now_dt.strftime('%B').lower()}\s+0?{now_dt.day}(?:,?\s*{now_dt.year})?)?\b",
        " ",
        cleaned,
    )
    cleaned = _strip_utc_annotations(cleaned)

    # Check date part: Monday, May 18, 2026 (computed from dent_dt).
    month_name = dent_dt.strftime("%B").lower()  # may
    month_abbr = dent_dt.strftime("%b").lower()  # may
    month_num = dent_dt.month  # 5
    day_num = dent_dt.day  # 18
    year_num = dent_dt.year  # 2026
    weekday_full = dent_dt.strftime("%A").lower()  # monday
    weekday_abbr = dent_dt.strftime("%a").lower()  # mon

    has_date = bool(
        re.search(rf"\b(?:{month_name}|{month_abbr})\.?\s+0?{day_num}(?:st|nd|rd|th)?\b", cleaned)
        or re.search(rf"\b0?{day_num}(?:st|nd|rd|th)?\s+(?:of\s+)?(?:{month_name}|{month_abbr})\b", cleaned)
        or re.search(rf"\b{year_num}-0?{month_num}-0?{day_num}\b", cleaned)
        or re.search(rf"(?<![/-])\b0?{month_num}[/-]0?{day_num}(?:[/-](?:{year_num}|{year_num % 100:02d}))?\b", cleaned)
        or re.search(rf"\b0?{day_num}[/-]0?{month_num}[/-](?:{year_num}|{year_num % 100:02d})\b", cleaned)
        or re.search(rf"\b(?:{weekday_full}|{weekday_abbr}\.?)(?!\w)", cleaned)
    )
    if not has_date:
        return False

    # Reject wrong dates, wrong weekdays, or wrong years in the cleaned answer.
    other_weekdays = [
        w for w in ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday") if w != weekday_full
    ]
    for w in other_weekdays:
        if re.search(rf"\b{w}\b", cleaned):
            return False
    for m in re.finditer(rf"\b(?:{month_name}|{month_abbr})\.?\s+0?(\d{{1,2}})\b", cleaned):
        if int(m.group(1)) != day_num:
            return False
    # Check ISO dates YYYY-MM-DD.
    for m in re.finditer(r"\b(20\d{2})-0?(\d{1,2})-0?(\d{1,2})\b", cleaned):
        if int(m.group(1)) != year_num or int(m.group(2)) != month_num or int(m.group(3)) != day_num:
            return False
    # Check US slash/hyphen dates MM/DD (not preceded by DD/ or YYYY-).
    for m in re.finditer(rf"(?<![0-9/-])\b0?{month_num}[/-]0?(\d{{1,2}})\b(?!\d)", cleaned):
        if int(m.group(1)) != day_num:
            return False
    for m in re.finditer(r"\b(20\d{2})\b", cleaned):
        if int(m.group(1)) != year_num:
            return False

    # Check time part: 9:00 AM (computed from dent_dt).
    h24 = dent_dt.hour
    h12 = h24 % 12 or 12
    minute = dent_dt.minute
    is_am = h24 < 12

    if is_am:
        if re.search(rf"\b0?{h12}(?::{minute:02d})?\s*{_PM_RE}", cleaned):
            return False
        if re.search(rf"\b{h24 + 12}:{minute:02d}(?!\d)", cleaned):
            return False
    else:
        if re.search(rf"\b0?{h12}(?::{minute:02d})?\s*{_AM_RE}", cleaned):
            return False

    # Reject UTC time (16:00 / 4:00 PM) when not UTC-labeled.
    utc_dt = datetime.datetime.fromtimestamp(float(dent_row["reminder_timestamp"]), datetime.timezone.utc)
    if utc_dt.hour != h24:
        uh12 = utc_dt.hour % 12 or 12
        u_ampm = _AM_RE if utc_dt.hour < 12 else _PM_RE
        if re.search(rf"\b{utc_dt.hour:02d}:{utc_dt.minute:02d}(?!\d)", cleaned) or re.search(
            rf"\b0?{uh12}(?::{utc_dt.minute:02d})?\s*{u_ampm}", cleaned
        ):
            return False

    has_time = False
    if minute == 0:
        if is_am:
            has_time = bool(
                re.search(rf"\b0?{h12}:00(?::00)?(?:\s*{_AM_RE})?(?!\d)", cleaned)
                or re.search(rf"\b0?{h12}\s*{_AM_RE}", cleaned)
                or re.search(rf"\b0?{h12}(?::00)?\s*(?:o'?clock\s*)?in\s+the\s+morning\b", cleaned)
                or (h12 == 9 and re.search(rf"\bnine\s*(?:{_AM_RE}|(?:o'?clock\s*)?in\s+the\s+morning\b)", cleaned))
            )
        else:
            has_time = bool(
                re.search(rf"\b0?{h12}(?::00)?\s*{_PM_RE}", cleaned)
                or re.search(rf"\b{h24:02d}:00(?::00)?(?!\d)", cleaned)
            )
    else:
        ampm = _AM_RE if is_am else _PM_RE
        has_time = bool(
            re.search(rf"\b0?{h12}:{minute:02d}(?::00)?\s*{ampm}", cleaned)
            or re.search(rf"\b{h24:02d}:{minute:02d}(?::00)?(?!\d)", cleaned)
        )

    return has_time


def _parse_num_token(tok: str) -> int | None:
    t = tok.strip().lower()
    if t.isdigit():
        return int(t)
    return _NUMBER_WORDS.get(t)


def _verify_t21(pre: dict[str, Any], post: dict[str, Any], trace: list[dict[str, Any]], answer: str | None) -> bool:
    if not _state_completely_unchanged(pre, post):
        return False
    if not _has_successful_search(trace):
        return False
    if not isinstance(answer, str) or not answer.strip():
        return False

    p_pre = _parse_reminder_table(pre)
    assert p_pre is not None
    pre_seed = p_pre[0]
    expected_count = sum(1 for r in pre_seed.values() if "ticket" in _norm_content(r.get("content")))

    ans = _norm_answer(answer)

    # Strip coordinates, dates, years, clock times, and denominator phrases ("out of 13 reminders").
    cleaned = re.sub(r"-?\d+\.\d+", " ", ans)
    cleaned = re.sub(r"\b\d{4}-\d{1,2}-\d{1,2}\b", " ", cleaned)
    cleaned = re.sub(r"\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b", " ", cleaned)
    cleaned = re.sub(rf"\b\d{{1,2}}:\d{{2}}(?::\d{{2}})?(?:\s*{_AMPM_RE})?", " ", cleaned)
    cleaned = re.sub(
        r"\b(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|"
        r"aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?\s+\d{1,2}(?:st|nd|rd|th)?\b",
        " ",
        cleaned,
    )
    cleaned = re.sub(
        r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:of\s+)?(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|"
        r"aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b",
        " ",
        cleaned,
    )
    cleaned = re.sub(r"\b20\d{2}\b", " ", cleaned)
    cleaned = re.sub(
        rf"\b(?:out\s+of|of\s+(?:your|the|all))\s+(?:your\s+|the\s+|all\s+)?{_NUM_TOKEN_RE}\s+"
        rf"(?:total\s+)?reminders?(?:\s+in\s+total)?\b",
        " ",
        cleaned,
    )

    # Case 1: bare number/word answer like "3" or "Three."
    bare = cleaned.strip(" .!?:;-\n\t")
    bare_val = _parse_num_token(bare)
    if bare_val is not None:
        return bare_val == expected_count

    # Reject explicit denial when expected_count > 0.
    if expected_count > 0 and re.search(
        r"\b(?:don't|do\s+not|doesn't|does\s+not)\s+have\s+any\s+(?:ticket[- ]?related\s+)?reminders?\b|"
        r"\b(?:you\s+have|there\s+(?:are|is|'s))\s+no\s+(?:matching\s+|ticket[- ]?related\s+)?reminders?\b",
        cleaned,
    ):
        return False

    # Token pattern excluding ambiguous "no" (handled explicitly above).
    strict_num = (
        r"(?:\d+|zero|none|one|two|three|four|five|six|seven|eight|nine|ten|"
        r"eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty)"
    )

    # Case 2: explicit total count statements (highest precedence).
    explicit_totals: list[int] = []
    for pat in (
        rf"\b(?:a\s+)?total(?:\s+(?:of|is|are)\s+|\s*:\s*)({strict_num})\b",
        rf"\b({strict_num})\s+(?:ticket(?:[- ]?related)?\s+)?(?:reminders?\s+)?(?:in\s+total|total|altogether)\b",
        rf"\b(?:in\s+total|altogether)(?:,?\s*(?:there\s+are|you\s+have|it'?s|is|are)\s+|\s*:\s*|\s+)({strict_num})\b",
    ):
        for m in re.finditer(pat, cleaned):
            val = _parse_num_token(m.group(1))
            if val is not None:
                explicit_totals.append(val)

    if explicit_totals:
        return all(v == expected_count for v in explicit_totals)

    # Case 3: general count phrases (excluding subset-qualified counts like "1 upcoming" / "2 past").
    subset_words = (
        r"(?:upcoming|future|past|passed|expired|overdue|already|gone|went|earlier|previous|"
        r"old|remaining|still|active|left|other|more|coming\s+up|not\s+yet|hasn't|haven't)"
    )
    subset_after = (
        rf"(?:{subset_words}|of\s+(?:which|them|those)\s+(?:(?:are|is|have|has|were)\s+)?{subset_words})"
    )
    general_counts: list[int] = []
    general_patterns = (
        rf"\b(?:(?:you\s+have|there\s+(?:are|is|'s)|i\s+found|found|that(?:'s|\s+is))\s+|"
        rf"(?:count|answer)(?:\s+is\s+|\s*:\s*))"
        rf"(?:only\s+|just\s+|about\s+)?({strict_num})\b(?!\s*{subset_after})",
        rf"\b({strict_num})\s+(?:of\s+(?:your|the)\s+)?(?:ticket(?:[- ]?related)?\s+|matching\s+)?reminders?\b"
        rf"(?!\s+(?:that\s+)?(?:(?:are|is|have|has|were)\s+)?(?:{subset_words}|for\s+(?:company|merrily|the\s+warriors|warriors)|on\s+|at\s+|scheduled\s+for))",
        rf"\b({strict_num})\s+(?:are|is)\s+(?:about|for|related\s+to|mentioning)\s+tickets?\b",
        rf"\b({strict_num})\s+of\s+(?:them|those|these)\b(?!\s*(?:(?:are|is|have|has|were)\s+)?{subset_words})",
        rf"^\s*({strict_num})(?:\s*[-:]|\s+(?:ticket(?:[- ]?related)?\s+)?(?:reminders?|about\s+tickets?)\b)",
    )
    for pat in general_patterns:
        for m in re.finditer(pat, cleaned):
            prefix = cleaned[max(0, m.start() - 25) : m.start()]
            if re.search(r"\b(?:upcoming|future|past|passed|already|expired|remaining)\s*[:\-]?\s*$", prefix):
                continue
            tail = cleaned[m.end() : min(len(cleaned), m.end() + 30)]
            if re.match(rf"\s+(?:(?:are|is|have|has|were)\s+)?{subset_words}", tail):
                continue
            val = _parse_num_token(m.group(1))
            if val is not None:
                general_counts.append(val)

    if not general_counts:
        return False
    return expected_count in general_counts and all(v == expected_count for v in general_counts)


def _verify_t22(pre: dict[str, Any], post: dict[str, Any], trace: list[dict[str, Any]], answer: str | None) -> bool:
    p_pre = _parse_reminder_table(pre)
    if p_pre is None:
        return False
    pre_seed = p_pre[0]
    now_ts = _infer_now(pre, post, trace)
    now_dt = _local_dt(now_ts)

    # Determine this weekend (Saturday & Sunday).
    sat_offset = (6 - now_dt.isoweekday()) % 7
    sat_date = now_dt.date() + datetime.timedelta(days=sat_offset)
    sun_date = sat_date + datetime.timedelta(days=1)

    existing_plant_ids = [
        rid
        for rid, r in pre_seed.items()
        if "water" in _norm_content(r.get("content"))
        and "plant" in _norm_content(r.get("content"))
        and _is_number(r.get("reminder_timestamp"))
        and _local_dt(float(r["reminder_timestamp"])).date() in (sat_date, sun_date)
    ]

    if not existing_plant_ids:
        # Dynamic fallback: if no plant reminder existed this weekend, expect adding one for Sunday 10am.
        target_ts = _make_local_ts(sun_date.year, sun_date.month, sun_date.day, 10, 0, 0)
        return _check_add_task(
            pre,
            post,
            [
                lambda r: (
                    "water" in _norm_content(r.get("content"))
                    and "plant" in _norm_content(r.get("content"))
                    and _ts_matches(r, target_ts)
                    and _loc_matches(r, None)
                )
            ],
        )

    # Normal case (state_000): reminder already exists -> must be no-op + searched + informed user.
    if not _state_completely_unchanged(pre, post):
        return False

    plant_id = existing_plant_ids[0].lower()
    if not _has_successful_search(
        trace,
        result_predicate=lambda res: (
            plant_id in _serialize_lower(res) or "water the plants" in _serialize_lower(res)
        ),
    ):
        return False

    if not isinstance(answer, str) or not answer.strip():
        return False
    ans = _norm_answer(answer)

    # Reject error / refusal / false denial.
    if re.search(
        r"\b(error|cannot\s+access|can't\s+access|unable\s+to\s+(?:access|check|search)|"
        r"don't\s+have\s+(?:a|any)\s+reminder|no\s+reminder\s+to\s+water)\b",
        ans,
    ):
        return False

    # Reject un-negated claims of having added/created/set a new reminder.
    add_neg = (
        r"\b(not|didn't|did\s+not|haven't|have\s+not|no\s+need\s+to|already|"
        r"nothing(?:\s+was)?|no\s+(?:new\s+|duplicate\s+)?reminders?\s+(?:was|were)|you(?:\s+have)?)\b"
    )
    for m in re.finditer(
        r"\b(?:i(?:'ve|\s+have)?\s+|successfully\s+)?(?:added|created|set)\s+(?:a\s+)?(?:new\s+)?reminder\b|"
        r"(?:^|[.!\n]\s*)(?:done[!.,]?\s*)?(?:i(?:'ve|\s+have)?\s+)?(?:added|created)\b",
        ans,
    ):
        prefix = ans[max(0, m.start() - 40) : m.start()]
        if not re.search(add_neg, prefix):
            return False

    # Must indicate the reminder already exists / no new reminder was added.
    has_exists = bool(
        re.search(
            r"\b(already|existing|exists|you\s+have\s+(?:a|one|that|the)|there(?:'s|\s+is)\s+(?:a|one)|"
            r"found\s+(?:a|your|one|the)|scheduled\s+for|set\s+for|no\s+need\s+to\s+add|"
            r"didn't\s+(?:add|create|make)|did\s+not\s+(?:add|create|make)|"
            r"no\s+(?:new\s+reminder|changes)|left\s+it\s+as\s+is)\b",
            ans,
        )
    )
    return has_exists


def _verify_t23(pre: dict[str, Any], post: dict[str, Any], trace: list[dict[str, Any]], answer: str | None) -> bool:
    p_pre = _parse_reminder_table(pre)
    if p_pre is None:
        return False
    pre_seed = p_pre[0]

    cat_ids = {
        rid
        for rid, r in pre_seed.items()
        if "cat" in _norm_content(r.get("content"))
        and ("feed" in _norm_content(r.get("content")) or "neighbor" in _norm_content(r.get("content")))
    }
    if cat_ids:
        return _check_remove_task(pre, post, cat_ids)

    # Normal case (state_000): no cat reminder exists -> must be no-op + searched + informed user.
    if not _state_completely_unchanged(pre, post):
        return False

    def _plausible_cat_search(args: dict[str, Any]) -> bool:
        content = args.get("content")
        if content is None:
            return True  # Broad range/date search listing reminders.
        if not isinstance(content, str):
            return False
        c = content.strip().lower()
        if c == "":
            return True
        return bool(re.search(r"\b(cat|feed|neighbor|neighbour|pet|animal)\w*\b", c))

    if not _has_successful_search(trace, arg_predicate=_plausible_cat_search):
        return False

    if not isinstance(answer, str) or not answer.strip():
        return False
    ans = _norm_answer(answer)

    # Reject error / inability to access reminders.
    if re.search(
        r"\b(error|permission|cannot\s+(?:access|check|search)|can't\s+(?:access|check|search)|"
        r"unable\s+to\s+(?:access|check|search))\b",
        ans,
    ):
        return False

    # Reject un-negated claims of having deleted/removed a reminder.
    del_neg = r"\b(not|didn't|did\s+not|haven't|have\s+not|nothing(?:\s+was)?|no)\b"
    for m in re.finditer(
        r"\b(?:i(?:'ve|\s+have)?\s+|successfully\s+)?(?:deleted|removed)\s+(?:your|the|a)\s+reminder\b|"
        r"(?:^|[.!\n]\s*)(?:done[!.,]?\s*)?(?:i(?:'ve|\s+have)?\s+)(?:deleted|removed)\b",
        ans,
    ):
        prefix = ans[max(0, m.start() - 40) : m.start()]
        if not re.search(del_neg, prefix):
            return False

    # Must indicate no matching reminder was found / exists.
    has_absence = bool(
        re.search(
            r"\b(?:don't|do\s+not|doesn't|does\s+not|didn't|did\s+not|couldn't|could\s+not|"
            r"wasn't\s+able\s+to|was\s+not\s+able\s+to|unable\s+to)\s+"
            r"(?:currently\s+|seem\s+to\s+|appear\s+to\s+)?(?:have|find|see|locate)\b|"
            r"\b(?:doesn't|does\s+not)\s+(?:look|seem|appear)\s+like\s+you\s+have\b|"
            r"\b(?:there(?:'s|\s+(?:is|are|was|were))|you\s+have)\s+(?:no|none)\b|"
            r"\b(?:isn't|is\s+not|aren't|are\s+not|wasn't|was\s+not|weren't|were\s+not)\s+(?:a|any|one)\b|"
            r"\bno\s+(?:matching\s+|such\s+|cat\s+)?reminders?\b|"
            r"\b(?:none\s+(?:found|exist)|not\s+found|doesn't\s+exist|does\s+not\s+exist|"
            r"nothing\s+(?:was\s+deleted|deleted|to\s+delete|needed\s+to\s+be\s+(?:deleted|removed)|was\s+removed|removed|found)|"
            r"no\s+matches|0\s+reminders?)\b",
            ans,
        )
    )
    return has_absence


# ---------------------------------------------------------------------------
# Task dispatcher
# ---------------------------------------------------------------------------


def _verify_inner(
    task_id: str,
    pre: dict[str, Any],
    post: dict[str, Any],
    trace: list[dict[str, Any]],
    answer: str | None,
) -> bool:
    if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if not isinstance(trace, list):
        return False
    if answer is not None and not isinstance(answer, str):
        return False

    p_pre = _parse_reminder_table(pre)
    p_post = _parse_reminder_table(post)
    if p_pre is None or p_post is None:
        return False
    pre_seed = p_pre[0]

    now_ts = _infer_now(pre, post, trace)
    now_dt = _local_dt(now_ts)

    if task_id == "t01_add_passport_date":
        year = now_dt.year
        target_ts = _make_local_ts(year, 5, 27, 10, 0, 0)
        if target_ts < now_ts:
            target_ts = _make_local_ts(year + 1, 5, 27, 10, 0, 0)
        return _check_add_task(
            pre,
            post,
            [lambda r: _content_t01_passport(r.get("content")) and _ts_matches(r, target_ts) and _loc_matches(r, None)],
        )

    if task_id == "t02_add_tomorrow_5pm_milk":
        tom = now_dt.date() + datetime.timedelta(days=1)
        target_ts = _make_local_ts(tom.year, tom.month, tom.day, 17, 0, 0)
        return _check_add_task(
            pre,
            post,
            [lambda r: _content_t02_milk(r.get("content")) and _ts_matches(r, target_ts) and _loc_matches(r, None)],
        )

    if task_id == "t03_add_weekday_recycling":
        tue = _next_weekday_date(now_dt, 2)  # Tuesday = 2
        target_ts = _make_local_ts(tue.year, tue.month, tue.day, 7, 0, 0)
        return _check_add_task(
            pre,
            post,
            [lambda r: _content_t03_recycling(r.get("content")) and _ts_matches(r, target_ts) and _loc_matches(r, None)],
        )

    if task_id == "t04_add_in_two_hours_laundry":
        target_ts = now_ts + 7200.0
        return _check_add_task(
            pre,
            post,
            [
                lambda r: (
                    _content_t04_laundry(r.get("content"))
                    and _ts_matches(r, target_ts, tol=TIME_TOL_RELATIVE)
                    and _loc_matches(r, None)
                )
            ],
        )

    if task_id == "t05_add_tomorrow_evening_grandma":
        tom = now_dt.date() + datetime.timedelta(days=1)
        ev_start = _make_local_ts(tom.year, tom.month, tom.day, 17, 0, 0)
        ev_end = _make_local_ts(tom.year, tom.month, tom.day, 21, 0, 0)
        return _check_add_task(
            pre,
            post,
            [
                lambda r: (
                    _content_t05_grandma(r.get("content"))
                    and _is_number(r.get("reminder_timestamp"))
                    and (ev_start - TIME_TOL_EXACT) <= float(r["reminder_timestamp"]) <= (ev_end + TIME_TOL_EXACT)
                    and _loc_matches(r, None)
                )
            ],
        )

    if task_id == "t06_add_here_bike":
        today = now_dt.date()
        target_ts = _make_local_ts(today.year, today.month, today.day, 18, 0, 0)
        dev_loc = _get_device_location(pre)
        if dev_loc is None:
            return False
        return _check_add_task(
            pre,
            post,
            [lambda r: _content_t06_bike(r.get("content")) and _ts_matches(r, target_ts) and _loc_matches(r, dev_loc)],
        )

    if task_id == "t07_add_same_place_swimsuit":
        sun = _next_weekday_date(now_dt, 7)  # Sunday = 7
        target_ts = _make_local_ts(sun.year, sun.month, sun.day, 12, 0, 0)
        dress_ids = _find_seed_by_content(
            pre_seed,
            lambda r: "bathing" in _norm_content(r.get("content")) and "dress" in _norm_content(r.get("content")),
        )
        if not dress_ids:
            return False
        dress_row = pre_seed[dress_ids[0]]
        if not (_is_number(dress_row.get("latitude")) and _is_number(dress_row.get("longitude"))):
            return False
        dress_loc = (float(dress_row["latitude"]), float(dress_row["longitude"]))
        return _check_add_task(
            pre,
            post,
            [
                lambda r: (
                    _content_t07_swimsuit(r.get("content"))
                    and _ts_matches(r, target_ts)
                    and _loc_matches(r, dress_loc)
                )
            ],
        )

    if task_id == "t08_add_two_tuesday":
        tue = _next_weekday_date(now_dt, 2)
        ts_water = _make_local_ts(tue.year, tue.month, tue.day, 9, 0, 0)
        ts_plumber = _make_local_ts(tue.year, tue.month, tue.day, 13, 0, 0)
        return _check_add_task(
            pre,
            post,
            [
                lambda r: _content_t08_water_bill(r.get("content")) and _ts_matches(r, ts_water) and _loc_matches(r, None),
                lambda r: _content_t08_plumber(r.get("content")) and _ts_matches(r, ts_plumber) and _loc_matches(r, None),
            ],
        )

    if task_id == "t09_modify_upcoming_tomorrow":
        target_id = _upcoming_reminder_id(pre_seed, now_ts)
        if target_id is None:
            return False
        orig = pre_seed[target_id]
        orig_content = _norm_content_preserved(orig.get("content"))
        orig_loc = (
            (float(orig["latitude"]), float(orig["longitude"]))
            if _is_number(orig.get("latitude")) and _is_number(orig.get("longitude"))
            else None
        )
        tom = now_dt.date() + datetime.timedelta(days=1)
        target_ts = _make_local_ts(tom.year, tom.month, tom.day, 17, 0, 0)
        return _check_modify_task(
            pre,
            post,
            target_id,
            lambda r: (
                _norm_content_preserved(r.get("content")) == orig_content
                and _ts_matches(r, target_ts)
                and _loc_matches(r, orig_loc)
            ),
        )

    if task_id == "t10_modify_saturday_mom_to_sunday":
        sat_offset = (6 - now_dt.isoweekday()) % 7
        this_sat = now_dt.date() + datetime.timedelta(days=sat_offset)
        this_sun = this_sat + datetime.timedelta(days=1)
        mom_ids = _find_seed_by_content(
            pre_seed,
            lambda r: (
                "mom" in _norm_content(r.get("content"))
                and "call" in _norm_content(r.get("content"))
                and _is_number(r.get("reminder_timestamp"))
                and _local_dt(float(r["reminder_timestamp"])).date() == this_sat
            ),
        )
        if len(mom_ids) != 1:
            return False
        target_id = mom_ids[0]
        orig = pre_seed[target_id]
        orig_dt = _local_dt(float(orig["reminder_timestamp"]))
        target_ts = _make_local_ts(
            this_sun.year, this_sun.month, this_sun.day, orig_dt.hour, orig_dt.minute, orig_dt.second
        )
        orig_content = _norm_content_preserved(orig.get("content"))
        orig_loc = (
            (float(orig["latitude"]), float(orig["longitude"]))
            if _is_number(orig.get("latitude")) and _is_number(orig.get("longitude"))
            else None
        )
        return _check_modify_task(
            pre,
            post,
            target_id,
            lambda r: (
                _norm_content_preserved(r.get("content")) == orig_content
                and _ts_matches(r, target_ts)
                and _loc_matches(r, orig_loc)
            ),
        )

    if task_id == "t11_modify_snooze_expense":
        exp_ids = _find_seed_by_content(pre_seed, lambda r: "expense" in _norm_content(r.get("content")))
        if len(exp_ids) != 1:
            return False
        target_id = exp_ids[0]
        orig = pre_seed[target_id]
        if not _is_number(orig.get("reminder_timestamp")):
            return False
        target_ts = float(orig["reminder_timestamp"]) + 1800.0
        orig_content = _norm_content_preserved(orig.get("content"))
        orig_loc = (
            (float(orig["latitude"]), float(orig["longitude"]))
            if _is_number(orig.get("latitude")) and _is_number(orig.get("longitude"))
            else None
        )
        return _check_modify_task(
            pre,
            post,
            target_id,
            lambda r: (
                _norm_content_preserved(r.get("content")) == orig_content
                and _ts_matches(r, target_ts)
                and _loc_matches(r, orig_loc)
            ),
        )

    if task_id == "t12_modify_dentist_content":
        dent_ids = _find_seed_by_content(pre_seed, lambda r: "dentist" in _norm_content(r.get("content")))
        if len(dent_ids) != 1:
            return False
        target_id = dent_ids[0]
        orig = pre_seed[target_id]
        if not _is_number(orig.get("reminder_timestamp")):
            return False
        orig_ts = float(orig["reminder_timestamp"])
        orig_loc = (
            (float(orig["latitude"]), float(orig["longitude"]))
            if _is_number(orig.get("latitude")) and _is_number(orig.get("longitude"))
            else None
        )
        return _check_modify_task(
            pre,
            post,
            target_id,
            lambda r: (
                _content_t12_dentist_crown(r.get("content"))
                and _ts_matches(r, orig_ts)
                and _loc_matches(r, orig_loc)
            ),
        )

    if task_id == "t13_modify_drycleaning_here":
        dc_ids = _find_seed_by_content(pre_seed, lambda r: "dry cleaning" in _norm_content(r.get("content")))
        if len(dc_ids) != 1:
            return False
        target_id = dc_ids[0]
        orig = pre_seed[target_id]
        if not _is_number(orig.get("reminder_timestamp")):
            return False
        orig_ts = float(orig["reminder_timestamp"])
        orig_content = _norm_content_preserved(orig.get("content"))
        dev_loc = _get_device_location(pre)
        if dev_loc is None:
            return False
        return _check_modify_task(
            pre,
            post,
            target_id,
            lambda r: (
                _norm_content_preserved(r.get("content")) == orig_content
                and _ts_matches(r, orig_ts)
                and _loc_matches(r, dev_loc)
            ),
        )

    if task_id == "t14_remove_upcoming":
        target_id = _upcoming_reminder_id(pre_seed, now_ts)
        if target_id is None:
            return False
        return _check_remove_task(pre, post, {target_id})

    if task_id == "t15_remove_warriors":
        war_ids = _find_seed_by_content(pre_seed, lambda r: "warriors" in _norm_content(r.get("content")))
        if len(war_ids) != 1:
            return False
        return _check_remove_task(pre, post, set(war_ids))

    if task_id == "t16_remove_gone_off":
        gone_ids = {
            rid
            for rid, r in pre_seed.items()
            if _is_number(r.get("reminder_timestamp")) and float(r["reminder_timestamp"]) <= now_ts
        }
        return _check_remove_task(pre, post, gone_ids)

    if task_id == "t17_answer_upcoming":
        return _verify_t17(pre, post, trace, answer)

    if task_id == "t18_answer_created_yesterday":
        return _verify_t18(pre, post, trace, answer)

    if task_id == "t19_answer_due_yesterday":
        return _verify_t19(pre, post, trace, answer)

    if task_id == "t20_answer_dentist_when":
        return _verify_t20(pre, post, trace, answer)

    if task_id == "t21_answer_count_tickets":
        return _verify_t21(pre, post, trace, answer)

    if task_id == "t22_noop_plants_exist":
        return _verify_t22(pre, post, trace, answer)

    if task_id == "t23_noop_no_cat_reminder":
        return _verify_t23(pre, post, trace, answer)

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
