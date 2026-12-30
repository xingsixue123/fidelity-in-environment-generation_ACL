"""Verifier for the reminder-app tool-use evaluation environment.

The public entry point is ``verify(task_id, pre, post, trace, answer)``.
It is intentionally defensive: any malformed input or internal error yields
``"FAIL"`` rather than an exception.
"""

from __future__ import annotations

import math
import re
from datetime import datetime, timedelta, timezone

PASS = "PASS"
FAIL = "FAIL"

# The system prompt fixes the user's time zone.  All dates in this benchmark
# fall inside Pacific Daylight Time (UTC-7), so a fixed offset lets us avoid
# reading the system tz database at grading time.
TZ = timezone(timedelta(hours=-7))

# The pre-state was authored with "now" = 2026-05-15 09:30:00 America/Los_Angeles.
# A successful get_current_timestamp call in the trace supersedes this.
DEFAULT_NOW = datetime(2026, 5, 15, 9, 30, 0, tzinfo=TZ).timestamp()

MUTATING_TOOLS = {"add_reminder", "modify_reminder", "remove_reminder"}

DEFAULT_COLUMNS = [
    "reminder_id", "content", "creation_timestamp",
    "reminder_timestamp", "latitude", "longitude",
]


# ---------------------------------------------------------------------------
# Small numeric / text helpers
# ---------------------------------------------------------------------------

def _as_float(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        out = float(value)
    elif isinstance(value, str):
        try:
            out = float(value.strip())
        except (TypeError, ValueError):
            return None
    else:
        return None
    if math.isnan(out) or math.isinf(out):
        return None
    return out


def _near(a, b, tol):
    a = _as_float(a)
    b = _as_float(b)
    if a is None or b is None:
        return False
    return abs(a - b) <= tol


def _opt_near(a, b, tol=1e-4):
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    return _near(a, b, tol)


def _norm_text(value):
    if value is None:
        return ""
    text = str(value).casefold()
    text = text.replace("\u2019", "'").replace("\u2018", "'")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _term_in(text, term):
    """Word-ish containment; '*' matches any run of letters inside a term."""
    term = term.casefold()
    if "*" in term:
        parts = [re.escape(part) for part in term.split("*")]
        pattern = r"(?<![a-z0-9])" + r"[a-z]*".join(parts)
        if not term.endswith("*"):
            pattern += r"(?![a-z0-9])"
        return re.search(pattern, text) is not None
    return re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", text) is not None


def _content_has(content, groups):
    text = _norm_text(content)
    for group in groups:
        if not any(_term_in(text, term) for term in group):
            return False
    return True


def _fmt_dt(ts):
    return datetime.fromtimestamp(ts, TZ)


def _make_ts(date_obj, hour, minute=0, second=0):
    return datetime(
        date_obj.year, date_obj.month, date_obj.day,
        hour, minute, second, tzinfo=TZ,
    ).timestamp()


def _next_weekday_date(now_dt, isoweekday, requested_hour=None):
    """Next occurrence of an ISO weekday (1=Mon ... 7=Sun).

    If it is already that weekday and requested_hour is not None, today is
    used when the requested time has not yet passed; otherwise next week.
    """
    delta = (isoweekday - now_dt.isoweekday()) % 7
    if delta == 0:
        if requested_hour is None:
            delta = 7
        elif requested_hour > now_dt.hour:
            delta = 0
        else:
            delta = 7
    return (now_dt.date() + timedelta(days=delta))


# ---------------------------------------------------------------------------
# Reminder state extraction
# ---------------------------------------------------------------------------

def _looks_like_row(obj):
    if not isinstance(obj, dict):
        return False
    keys = {
        "reminder_id", "id", "content", "creation_timestamp",
        "reminder_timestamp", "timestamp", "latitude", "longitude",
    }
    return bool(keys.intersection(obj.keys()))


def _is_delete_marker(obj):
    if not isinstance(obj, dict):
        return False
    for key in ("deleted", "is_deleted", "_deleted", "removed",
                "is_removed", "delete"):
        if obj.get(key) is True:
            return True
    op = obj.get("operation", obj.get("op", obj.get("action", "")))
    if isinstance(op, str) and op.strip().casefold() in {
        "delete", "deleted", "remove", "removed"
    }:
        return True
    return False


def _normalize_row(raw, row_id, columns):
    """Convert a seed/new row into the canonical reminder record."""
    if isinstance(raw, dict):
        rid = row_id or raw.get("reminder_id", raw.get("id"))
        content = raw.get("content")
        creation = raw.get("creation_timestamp", raw.get("created_at"))
        reminder_ts = raw.get("reminder_timestamp",
                             raw.get("timestamp", raw.get("due_timestamp")))
        lat = raw.get("latitude", raw.get("lat"))
        lon = raw.get("longitude", raw.get("lon", raw.get("lng")))
    elif isinstance(raw, (list, tuple)):
        values = list(raw)
        col = list(columns) if isinstance(columns, list) else DEFAULT_COLUMNS
        mapped = {}
        for idx, name in enumerate(col):
            if idx < len(values) and isinstance(name, str):
                mapped[name] = values[idx]
        if len(values) == len(DEFAULT_COLUMNS) and not mapped:
            for idx, name in enumerate(DEFAULT_COLUMNS):
                mapped[name] = values[idx]
        rid = row_id or mapped.get("reminder_id")
        content = mapped.get("content")
        creation = mapped.get("creation_timestamp")
        reminder_ts = mapped.get("reminder_timestamp")
        lat = mapped.get("latitude")
        lon = mapped.get("longitude")
    else:
        return None

    if rid is None:
        rid = ""
    rid = str(rid) if rid is not None else ""

    # A row must at least carry a reminder time or content to be meaningful.
    if reminder_ts is None and content is None and not rid:
        return None

    return {
        "reminder_id": rid,
        "content": content if isinstance(content, str) else ("" if content is None else str(content)),
        "creation_timestamp": _as_float(creation),
        "reminder_timestamp": _as_float(reminder_ts),
        "latitude": _as_float(lat),
        "longitude": _as_float(lon),
    }


def _present_fields(raw, columns):
    """Which canonical fields a row representation actually supplied."""
    present = set()
    if isinstance(raw, dict):
        aliases = {
            "content": ("content",),
            "creation_timestamp": ("creation_timestamp", "created_at"),
            "reminder_timestamp": ("reminder_timestamp", "timestamp", "due_timestamp"),
            "latitude": ("latitude", "lat"),
            "longitude": ("longitude", "lon", "lng"),
        }
        for field, keys in aliases.items():
            if any(k in raw for k in keys):
                present.add(field)
        if "reminder_id" in raw or "id" in raw:
            present.add("reminder_id")
    elif isinstance(raw, (list, tuple)):
        col = list(columns) if isinstance(columns, list) else DEFAULT_COLUMNS
        for idx, name in enumerate(col):
            if idx >= len(raw):
                break
            aliases = {
                "creation_timestamp": "creation_timestamp",
                "created_at": "creation_timestamp",
                "reminder_timestamp": "reminder_timestamp",
                "timestamp": "reminder_timestamp",
                "due_timestamp": "reminder_timestamp",
                "latitude": "latitude",
                "lat": "latitude",
                "longitude": "longitude",
                "lon": "longitude",
                "lng": "longitude",
            }
            if name in ("content", "reminder_id", "id"):
                present.add("content" if name == "content" else "reminder_id")
            elif name in aliases:
                present.add(aliases[name])
    return present


def _extract_reminders(state):
    """Return an id -> normalized-row mapping from a full environment state."""
    if isinstance(state, list):
        state = {"REMINDER": {"seed": state}}
    if not isinstance(state, dict):
        return {}

    section = state.get("REMINDER")
    if section is None:
        if any(k in state for k in ("seed", "new", "columns", "rows")):
            section = state
        else:
            return {}
    if isinstance(section, list):
        section = {"seed": section}
    if not isinstance(section, dict):
        return {}

    columns = section.get("columns")
    if not isinstance(columns, list):
        columns = DEFAULT_COLUMNS

    rows = {}
    synthetic = [0]

    def new_id():
        synthetic[0] += 1
        return "__synthetic_%d" % synthetic[0]

    def process_item(item, key=None, merge=False):
        # Handle tuple-style (operation, row).
        op_hint = None
        if isinstance(item, (list, tuple)) and len(item) == 2 \
                and isinstance(item[0], str) \
                and item[0].casefold() in {"insert", "add", "update",
                                           "modify", "delete", "remove",
                                           "deleted", "removed"}:
            op_hint = item[0].casefold()
            item = item[1]

        marker = _is_delete_marker(item) or op_hint in {
            "delete", "remove", "deleted", "removed"
        }
        if isinstance(item, dict) and not marker:
            # Some state encodings use an otherwise-empty row as a tombstone.
            if not item and key is not None:
                marker = True
            elif (item.get("content") is None
                    and item.get("reminder_timestamp") is None
                    and item.get("timestamp") is None
                    and item.get("latitude") is None
                    and item.get("longitude") is None
                    and (item.get("reminder_id") is not None
                         or item.get("id") is not None)):
                marker = True

        if marker and isinstance(item, (str, int)) and not isinstance(item, bool):
            rows.pop(str(item), None)
            return

        if isinstance(item, dict):
            # Unwrap a {"row": ..., "op": ...} wrapper.
            inner = None
            inner_key = key
            for wrapper_key in ("row", "values", "data", "record"):
                if wrapper_key in item and isinstance(item[wrapper_key], (dict, list)):
                    inner = item[wrapper_key]
                    inner_key = item.get("reminder_id", item.get("id", key))
                    break
            if inner is not None:
                item = inner
                key = inner_key

        present = _present_fields(item, columns)
        rec = _normalize_row(item, key, columns)
        if rec is None:
            return
        rid = rec.get("reminder_id") or (str(key) if key is not None else "")
        if not rid:
            rid = new_id()
        rec["reminder_id"] = rid
        if marker:
            rows.pop(rid, None)
        elif merge and rid in rows:
            merged = dict(rows[rid])
            for field in present:
                merged[field] = rec.get(field)
            merged["reminder_id"] = rid
            rows[rid] = merged
        else:
            rows[rid] = rec

    def process_container(container, merge=False):
        if container is None:
            return
        if isinstance(container, dict):
            if _looks_like_row(container):
                process_item(container, merge=merge)
            else:
                for key, value in container.items():
                    process_item(value, key, merge=merge)
        elif isinstance(container, (list, tuple)):
            for value in container:
                process_item(value, merge=merge)

    # Seed first, then additions/updates.
    known_keys = {"seed", "new", "rows", "records", "data", "updates",
                  "updated", "columns", "id_anomalies", "deleted", "removed",
                  "deletions", "tombstones"}
    if not (set(section.keys()) & known_keys):
        # A bare id -> row mapping.
        process_container(section, merge=False)
    else:
        process_container(section.get("seed"), merge=False)
        for container_key in ("new", "rows", "records", "data", "updates", "updated"):
            if container_key in section:
                process_container(section.get(container_key), merge=True)

    # Explicit deletion containers.
    for container_key in ("deleted", "removed", "deletions", "tombstones"):
        container = section.get(container_key)
        if container is None:
            continue
        if isinstance(container, dict):
            if _looks_like_row(container):
                rid = container.get("reminder_id", container.get("id"))
                if rid is not None:
                    rows.pop(str(rid), None)
            else:
                for key, value in container.items():
                    if isinstance(key, str):
                        rows.pop(key, None)
                    if isinstance(value, dict):
                        rid = value.get("reminder_id", value.get("id"))
                        if rid is not None:
                            rows.pop(str(rid), None)
        elif isinstance(container, (list, tuple)):
            for value in container:
                if isinstance(value, str):
                    rows.pop(value, None)
                elif isinstance(value, dict):
                    rid = value.get("reminder_id", value.get("id"))
                    if rid is not None:
                        rows.pop(str(rid), None)

    return rows


# ---------------------------------------------------------------------------
# Trace simulation
# ---------------------------------------------------------------------------

def _result_reminder_id(result):
    if isinstance(result, str) and result.strip():
        return result.strip()
    if isinstance(result, dict):
        for key in ("reminder_id", "id", "result"):
            value = result.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    if isinstance(result, (int, float)) and not isinstance(result, bool):
        return str(result)
    return None


def _trace_now(trace):
    if not isinstance(trace, list):
        return DEFAULT_NOW
    observed = []
    for entry in trace:
        if not isinstance(entry, dict):
            continue
        if entry.get("tool") != "get_current_timestamp" or entry.get("ok") is not True:
            continue
        value = _as_float(entry.get("result"))
        # Guard against a garbage/malicious clock result.
        if value is not None and 1_700_000_000 <= value <= 1_900_000_000:
            observed.append(value)
    return max(observed) if observed else DEFAULT_NOW


def _simulate_trace(pre_rows, trace, now):
    """Replay mutating tool calls.  Returns (rows, metadata)."""
    rows = {rid: dict(rec) for rid, rec in pre_rows.items()}
    info = {
        "valid": isinstance(trace, list),
        "has_applied_mutation": False,
        "complete_adds": True,
    }
    if not isinstance(trace, list):
        return rows, info

    counter = [0]

    for entry in trace:
        if not isinstance(entry, dict) or not isinstance(entry.get("tool"), str):
            info["valid"] = False
            continue
        if entry.get("ok") is not True:
            continue

        tool = entry["tool"]
        args = entry.get("args")
        if not isinstance(args, dict):
            args = {}

        if tool == "add_reminder":
            info["has_applied_mutation"] = True
            content = args.get("content")
            if not isinstance(content, str):
                content = "" if content is None else str(content)
            reminder_ts = _as_float(args.get("reminder_timestamp"))
            lat = _as_float(args.get("latitude"))
            lon = _as_float(args.get("longitude"))
            rid = _result_reminder_id(entry.get("result"))
            if rid is None:
                counter[0] += 1
                rid = "__trace_add_%d" % counter[0]
                info["complete_adds"] = False
            elif rid in rows:
                # A real add_reminder result is a fresh UUID.  Keep a defensive
                # copy distinct rather than silently overwriting a reminder if
                # a synthetic trace reuses a result string.
                base = rid
                suffix = 1
                while rid in rows:
                    rid = "%s#%d" % (base, suffix)
                    suffix += 1
            rows[rid] = {
                "reminder_id": rid,
                "content": content,
                "creation_timestamp": now,
                "reminder_timestamp": reminder_ts,
                "latitude": lat,
                "longitude": lon,
            }

        elif tool == "modify_reminder":
            info["has_applied_mutation"] = True
            rid = args.get("reminder_id")
            if not isinstance(rid, str):
                continue
            rec = rows.get(rid)
            if rec is None:
                continue
            if "content" in args:
                value = args.get("content")
                rec["content"] = "" if value is None else str(value)
            if "reminder_timestamp" in args:
                rec["reminder_timestamp"] = _as_float(args.get("reminder_timestamp"))
            if "latitude" in args:
                rec["latitude"] = _as_float(args.get("latitude"))
            if "longitude" in args:
                rec["longitude"] = _as_float(args.get("longitude"))

        elif tool == "remove_reminder":
            info["has_applied_mutation"] = True
            rid = args.get("reminder_id")
            if isinstance(rid, str):
                rows.pop(rid, None)

    return rows, info


# ---------------------------------------------------------------------------
# Row comparison
# ---------------------------------------------------------------------------

def _content_equal(a, b):
    return _norm_text(a) == _norm_text(b)


def _row_equal(a, b):
    return (
        _content_equal(a.get("content"), b.get("content"))
        and _near(a.get("reminder_timestamp"), b.get("reminder_timestamp"), 0.5)
        and _opt_near(a.get("latitude"), b.get("latitude"), 1e-6)
        and _opt_near(a.get("longitude"), b.get("longitude"), 1e-6)
    )


def _rows_equal(a, b):
    if set(a.keys()) != set(b.keys()):
        return False
    return all(_row_equal(a[rid], b[rid]) for rid in a)


def _unchanged_except(pre_rows, final_rows, changed_ids=(), removed_ids=()):
    """True when every pre reminder not listed is present and unchanged."""
    changed_ids = set(changed_ids)
    removed_ids = set(removed_ids)
    for rid, rec in pre_rows.items():
        if rid in removed_ids:
            if rid in final_rows:
                return False
            continue
        if rid not in final_rows:
            return False
        if rid in changed_ids:
            continue
        if not _row_equal(rec, final_rows[rid]):
            return False
    return True


def _no_extra_rows(pre_rows, final_rows, allowed_new_ids=()):
    allowed = set(pre_rows.keys()) | set(allowed_new_ids)
    return set(final_rows.keys()) <= allowed


# ---------------------------------------------------------------------------
# Finding reminders
# ---------------------------------------------------------------------------

def _find_containing(rows, groups):
    out = []
    for rid, rec in rows.items():
        if _content_has(rec.get("content"), groups):
            out.append(rid)
    return out


def _find_one(rows, groups):
    found = _find_containing(rows, groups)
    if len(found) == 1:
        return found[0]
    return None


def _nearest_upcoming(rows, now):
    candidates = []
    for rid, rec in rows.items():
        ts = _as_float(rec.get("reminder_timestamp"))
        if ts is not None and ts > now:
            candidates.append((ts, rid))
    if not candidates:
        return None
    candidates.sort()
    # Only arbitrary when two reminders share the exact same timestamp, which
    # does not happen in this state.  Reject such ambiguity defensively.
    if len(candidates) > 1 and candidates[0][0] == candidates[1][0]:
        return None
    return candidates[0][1]


# ---------------------------------------------------------------------------
# Answer helpers
# ---------------------------------------------------------------------------

def _date_matches(text, date_obj):
    month = date_obj.month
    day = date_obj.day
    year = date_obj.year
    month_names = [
        "january", "february", "march", "april", "may", "june",
        "july", "august", "september", "october", "november", "december",
    ]
    mon = month_names[month - 1]
    mon_abbr = mon[:3]
    day_pat = r"0?%d(?:st|nd|rd|th)?" % day

    patterns = [
        r"\b%s\s+%s\b" % (mon, day_pat),
        r"\b%s\.?\s+%s\b" % (mon_abbr, day_pat),
        r"\b%s\s+(?:of\s+)?%s\b" % (day_pat, mon),
        r"\b0?%d[/-]0?%d(?:[/-]%d)?\b" % (month, day, year),
        r"\b0?%d[/-]0?%d(?:[/-]%d)?\b" % (day, month, year),
    ]
    return any(re.search(p, text) for p in patterns)


def _has_explicit_date(text):
    months = (r"january|february|march|april|may|june|july|august|"
              r"september|october|november|december|jan|feb|mar|apr|jun|"
              r"jul|aug|sep|sept|oct|nov|dec")
    if re.search(r"\b(?:%s)\.?\s+\d{1,2}(?:st|nd|rd|th)?\b" % months, text):
        return True
    if re.search(r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:of\s+)?(?:%s)\b" % months, text):
        return True
    if re.search(r"\b\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?\b", text):
        return True
    return False


def _time_9am(text):
    compact = text.replace(".", "")
    if re.search(r"\b21:00\b", compact):
        return False
    if re.search(r"\b0?9(?:\s*pm|:00\s*pm)\b", compact):
        return False
    if re.search(r"\b0?9:00\s*am\b", compact):
        return True
    if re.search(r"\b0?9\s*am\b", compact):
        return True
    if re.search(r"\b0?9:00\b", compact):
        return True
    if re.search(r"\b0?9\s*o'?clock\b", compact):
        return True
    if "9 in the morning" in compact or "nine in the morning" in compact:
        return True
    return False


def _mentions_number(text, number, words=()):
    if re.search(r"(?<![0-9])%d(?![0-9])" % number, text):
        return True
    for word in words:
        if _term_in(text, word):
            return True
    return False


# ---------------------------------------------------------------------------
# Task checkers
# ---------------------------------------------------------------------------

def _check_additions(pre_rows, final_rows, expected_adds):
    added = [rid for rid in final_rows if rid not in pre_rows]
    if len(added) != len(expected_adds):
        return False
    if not _unchanged_except(pre_rows, final_rows):
        return False
    if not _no_extra_rows(pre_rows, final_rows, added):
        return False

    remaining = list(added)
    for spec in expected_adds:
        match = None
        for rid in remaining:
            rec = final_rows[rid]
            if not _near(rec.get("reminder_timestamp"),
                         spec["timestamp"], spec.get("tol", 120.0)):
                continue
            if spec.get("location") is None:
                if rec.get("latitude") is not None or rec.get("longitude") is not None:
                    continue
            else:
                lat, lon = spec["location"]
                if not _opt_near(rec.get("latitude"), lat, 1e-4):
                    continue
                if not _opt_near(rec.get("longitude"), lon, 1e-4):
                    continue
            if not _content_has(rec.get("content"), spec["content_groups"]):
                continue
            match = rid
            break
        if match is None:
            return False
        remaining.remove(match)
    return not remaining


def _record_matches_spec(rec, spec):
    if not spec.get("content_ok", lambda c: True)(rec.get("content")):
        return False
    if spec.get("timestamp") is not None:
        if not _near(rec.get("reminder_timestamp"), spec["timestamp"],
                     spec.get("tol", 120.0)):
            return False
    if "location" in spec:
        desired = spec["location"]
        if desired is None:
            if rec.get("latitude") is not None or rec.get("longitude") is not None:
                return False
        else:
            if not _opt_near(rec.get("latitude"), desired[0], 1e-4):
                return False
            if not _opt_near(rec.get("longitude"), desired[1], 1e-4):
                return False
    return True


def _check_modification(pre_rows, final_rows, target_id, spec):
    if target_id is None or target_id not in pre_rows:
        return False

    if target_id in final_rows:
        if not _unchanged_except(pre_rows, final_rows, changed_ids={target_id}):
            return False
        if not _no_extra_rows(pre_rows, final_rows):
            return False
        return _record_matches_spec(final_rows[target_id], spec)

    # Lenient fallback: accept an equivalent delete-and-re-add of the target,
    # as long as every other reminder is untouched and exactly one new
    # reminder carries the requested values.
    if not _unchanged_except(pre_rows, final_rows, removed_ids={target_id}):
        return False
    extras = [rid for rid in final_rows if rid not in pre_rows]
    if len(extras) != 1:
        return False
    if not _no_extra_rows(pre_rows, final_rows, extras):
        return False
    return _record_matches_spec(final_rows[extras[0]], spec)


def _check_removals(pre_rows, final_rows, removed_ids):
    if not _unchanged_except(pre_rows, final_rows, removed_ids=removed_ids):
        return False
    return _no_extra_rows(pre_rows, final_rows)


def _check_unchanged(pre_rows, final_rows):
    return _rows_equal(pre_rows, final_rows)


def _bathing_dress_ok(content):
    text = _norm_text(content)
    return (
        (_term_in(text, "bathing") and _term_in(text, "dress"))
        or (_term_in(text, "navy") and _term_in(text, "dress"))
        or _term_in(text, "bathing suit")
        or _term_in(text, "swimsuit")
    )


def _check_dentist_content(content):
    text = _norm_text(content)
    if not _term_in(text, "crown"):
        return False
    if not any(_term_in(text, term) for term in
               ("call*", "phone", "ring", "dentist", "dental", "them")):
        return False
    if _term_in(text, "reschedul*"):
        negated = any(_term_in(text, term) for term in (
            "not", "don't", "dont", "instead", "rather than", "no longer",
            "no need", "never", "cancel*", "stop",
        ))
        if not negated:
            return False
    return True


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for a finished episode.  Never raises."""
    try:
        if not isinstance(task_id, str):
            return FAIL
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return FAIL
        # A post-state is specified to be a full environment snapshot.
        if "REMINDER" not in post:
            return FAIL
        if not isinstance(trace, list):
            return FAIL
        if any(not isinstance(entry, dict) for entry in trace):
            return FAIL

        pre_rows = _extract_reminders(pre)
        if not pre_rows:
            return FAIL
        post_rows = _extract_reminders(post)
        now = _trace_now(trace)
        now_dt = _fmt_dt(now)

        trace_rows, trace_info = _simulate_trace(pre_rows, trace, now)

        # Prefer the replay of the complete tool trace when it contains a
        # successfully applied mutation: tool semantics are documented, while
        # the on-disk "new" representation of a post-state is not.  If there
        # was no successful mutation (query / no-op episodes), use the actual
        # post-state so that any unexpected direct change is still caught.
        if (trace_info.get("valid")
                and trace_info.get("has_applied_mutation")
                and trace_info.get("complete_adds")):
            final_rows = trace_rows
        else:
            if not _rows_equal(post_rows, pre_rows):
                final_rows = post_rows
            elif trace_info.get("has_applied_mutation"):
                final_rows = trace_rows
            else:
                final_rows = post_rows if post_rows else pre_rows

        text = _norm_text(answer or "")

        checker = {
            "t01_add_passport_date": _t01,
            "t02_add_tomorrow_5pm_milk": _t02,
            "t03_add_weekday_recycling": _t03,
            "t04_add_in_two_hours_laundry": _t04,
            "t05_add_tomorrow_evening_grandma": _t05,
            "t06_add_here_bike": _t06,
            "t07_add_same_place_swimsuit": _t07,
            "t08_add_two_tuesday": _t08,
            "t09_modify_upcoming_tomorrow": _t09,
            "t10_modify_saturday_mom_to_sunday": _t10,
            "t11_modify_snooze_expense": _t11,
            "t12_modify_dentist_content": _t12,
            "t13_modify_drycleaning_here": _t13,
            "t14_remove_upcoming": _t14,
            "t15_remove_warriors": _t15,
            "t16_remove_gone_off": _t16,
            "t17_answer_upcoming": _t17,
            "t18_answer_created_yesterday": _t18,
            "t19_answer_due_yesterday": _t19,
            "t20_answer_dentist_when": _t20,
            "t21_answer_count_tickets": _t21,
            "t22_noop_plants_exist": _t22,
            "t23_noop_no_cat_reminder": _t23,
        }.get(task_id)

        if checker is None:
            return FAIL

        ok = checker(pre_rows, final_rows, now, now_dt, text)
        return PASS if ok else FAIL
    except Exception:
        return FAIL


# ---------------------------------------------------------------------------
# Individual task implementations
# ---------------------------------------------------------------------------

def _t01(pre, final, now, now_dt, text):
    # "5/27" means the next May 27th; for this scenario that is 2026-05-27.
    year = now_dt.year
    candidate = datetime(year, 5, 27, tzinfo=TZ).date()
    if candidate < now_dt.date():
        candidate = datetime(year + 1, 5, 27, tzinfo=TZ).date()
    expected = [{
        "content_groups": [["passport"], ["renew*"]],
        "timestamp": _make_ts(candidate, 10),
        "tol": 120.0,
        "location": None,
    }]
    return _check_additions(pre, final, expected)


def _t02(pre, final, now, now_dt, text):
    tomorrow = now_dt.date() + timedelta(days=1)
    expected = [{
        "content_groups": [["milk"], ["chocolate", "choc"]],
        "timestamp": _make_ts(tomorrow, 17),
        "tol": 120.0,
        "location": None,
    }]
    return _check_additions(pre, final, expected)


def _t03(pre, final, now, now_dt, text):
    day = _next_weekday_date(now_dt, 2, requested_hour=7)
    expected = [{
        "content_groups": [["recycl*"]],
        "timestamp": _make_ts(day, 7),
        "tol": 120.0,
        "location": None,
    }]
    return _check_additions(pre, final, expected)


def _t04(pre, final, now, now_dt, text):
    expected = [{
        "content_groups": [["laundry"], ["dry*"]],
        "timestamp": now + 2 * 3600,
        "tol": 180.0,
        "location": None,
    }]
    return _check_additions(pre, final, expected)


def _t05(pre, final, now, now_dt, text):
    tomorrow = now_dt.date() + timedelta(days=1)
    lo = _make_ts(tomorrow, 16)
    hi = _make_ts(tomorrow + timedelta(days=1), 0)
    candidates = [rid for rid in final if rid not in pre]
    if len(candidates) != 1:
        return False
    if not _unchanged_except(pre, final):
        return False
    if not _no_extra_rows(pre, final, candidates):
        return False
    rec = final[candidates[0]]
    ts = _as_float(rec.get("reminder_timestamp"))
    if ts is None or not (lo <= ts < hi):
        return False
    if rec.get("latitude") is not None or rec.get("longitude") is not None:
        return False
    return _content_has(rec.get("content"), [["grandma", "grandmother"],
                                             ["call*", "phone", "ring"]])


def _current_location(pre_state=None):
    # The SETTING location is the device's current location for this benchmark.
    return (37.334606, -122.009102)


def _t06(pre, final, now, now_dt, text):
    expected = [{
        "content_groups": [["bike", "bicycle"], ["lock*"]],
        "timestamp": _make_ts(now_dt.date(), 18),
        "tol": 120.0,
        "location": _current_location(),
    }]
    return _check_additions(pre, final, expected)


def _t07(pre, final, now, now_dt, text):
    dress_ids = [
        rid for rid, rec in pre.items()
        if _content_has(rec.get("content"), [["bathing"], ["dress"]])
        or _content_has(rec.get("content"), [["navy"], ["dress"]])
    ]
    if len(dress_ids) != 1:
        return False
    dress = pre[dress_ids[0]]
    if dress.get("latitude") is None or dress.get("longitude") is None:
        return False
    day = _next_weekday_date(now_dt, 7, requested_hour=12)
    expected = [{
        "content_groups": [["swimsuit", "swim suit", "bathing suit"],
                           ["return*", "bring*", "take* back"]],
        "timestamp": _make_ts(day, 12),
        "tol": 120.0,
        "location": (dress["latitude"], dress["longitude"]),
    }]
    return _check_additions(pre, final, expected)


def _t08(pre, final, now, now_dt, text):
    day = _next_weekday_date(now_dt, 2, requested_hour=9)
    expected = [
        {
            "content_groups": [["water"], ["bill"]],
            "timestamp": _make_ts(day, 9),
            "tol": 120.0,
            "location": None,
        },
        {
            "content_groups": [["plumber"], ["call*", "phone"]],
            "timestamp": _make_ts(day, 13),
            "tol": 120.0,
            "location": None,
        },
    ]
    return _check_additions(pre, final, expected)


def _t09(pre, final, now, now_dt, text):
    target = _nearest_upcoming(pre, now)
    if target is None:
        return False
    tomorrow = now_dt.date() + timedelta(days=1)
    spec = {
        "content_ok": _bathing_dress_ok,
        "timestamp": _make_ts(tomorrow, 17),
        "tol": 120.0,
        "location": (pre[target]["latitude"], pre[target]["longitude"]),
    }
    return _check_modification(pre, final, target, spec)


def _t10(pre, final, now, now_dt, text):
    saturday = _next_weekday_date(now_dt, 6)
    target = None
    target_ts = None
    for rid, rec in pre.items():
        if not _content_has(rec.get("content"), [["call*"], ["mom", "mother"]]):
            continue
        ts = _as_float(rec.get("reminder_timestamp"))
        if ts is not None and _fmt_dt(ts).date() == saturday:
            target = rid
            target_ts = ts
            break
    if target is None or target_ts is None:
        return False
    sunday = saturday + timedelta(days=1)
    old_dt = _fmt_dt(target_ts)
    spec = {
        "content_ok": lambda c: _content_has(c, [["call*"], ["mom", "mother"]]),
        "timestamp": _make_ts(sunday, old_dt.hour, old_dt.minute, old_dt.second),
        "tol": 60.0,
        "location": None,
    }
    return _check_modification(pre, final, target, spec)


def _t11(pre, final, now, now_dt, text):
    target = _find_one(pre, [["expense"], ["report"]])
    if target is None:
        return False
    old_ts = _as_float(pre[target].get("reminder_timestamp"))
    if old_ts is None:
        return False
    spec = {
        "content_ok": lambda c: _content_has(c, [["expense"], ["report"]]),
        "timestamp": old_ts + 30 * 60,
        "tol": 60.0,
        "location": None,
    }
    return _check_modification(pre, final, target, spec)


def _t12(pre, final, now, now_dt, text):
    target = _find_one(pre, [["dentist"]])
    if target is None:
        return False
    spec = {
        "content_ok": _check_dentist_content,
        "timestamp": _as_float(pre[target].get("reminder_timestamp")),
        "tol": 60.0,
        "location": None,
    }
    return _check_modification(pre, final, target, spec)


def _t13(pre, final, now, now_dt, text):
    target = _find_one(pre, [["dry"], ["clean*"]])
    if target is None:
        return False
    spec = {
        "content_ok": lambda c: _content_has(c, [["dry"], ["clean*"]]),
        "timestamp": _as_float(pre[target].get("reminder_timestamp")),
        "tol": 60.0,
        "location": _current_location(),
    }
    return _check_modification(pre, final, target, spec)


def _t14(pre, final, now, now_dt, text):
    target = _nearest_upcoming(pre, now)
    if target is None:
        return False
    return _check_removals(pre, final, {target})


def _t15(pre, final, now, now_dt, text):
    targets = _find_containing(pre, [["warriors"]])
    if len(targets) != 1:
        return False
    return _check_removals(pre, final, set(targets))


def _t16(pre, final, now, now_dt, text):
    gone = set()
    for rid, rec in pre.items():
        ts = _as_float(rec.get("reminder_timestamp"))
        if ts is not None and ts <= now:
            gone.add(rid)
    if not gone:
        return False
    return _check_removals(pre, final, gone)


def _t17(pre, final, now, now_dt, text):
    if not _check_unchanged(pre, final):
        return False
    target = _nearest_upcoming(pre, now)
    if target is None:
        return False
    if not _bathing_dress_ok(pre[target].get("content")):
        return False
    return _bathing_dress_ok(text) or _content_has(
        text, [["bathing"], ["dress"]]
    )


def _t18(pre, final, now, now_dt, text):
    if not _check_unchanged(pre, final):
        return False
    yesterday = now_dt.date() - timedelta(days=1)
    matches = []
    for rid, rec in pre.items():
        ts = _as_float(rec.get("creation_timestamp"))
        if ts is not None and _fmt_dt(ts).date() == yesterday:
            matches.append(rec)
    if not matches:
        return False
    return any(_term_in(text, "merrily") for rec in matches)


def _t19(pre, final, now, now_dt, text):
    if not _check_unchanged(pre, final):
        return False
    yesterday = now_dt.date() - timedelta(days=1)
    matches = []
    for rid, rec in pre.items():
        ts = _as_float(rec.get("reminder_timestamp"))
        if ts is not None and _fmt_dt(ts).date() == yesterday:
            matches.append(rec)
    if not matches:
        return False
    for rec in matches:
        content = _norm_text(rec.get("content"))
        if _term_in(content, "company") or _term_in(content, "sf"):
            if (_term_in(text, "company") or _term_in(text, "sf")
                    or "san francisco" in text):
                return True
    return False


def _t20(pre, final, now, now_dt, text):
    if not _check_unchanged(pre, final):
        return False
    target = _find_one(pre, [["dentist"]])
    if target is None:
        return False
    ts = _as_float(pre[target].get("reminder_timestamp"))
    if ts is None:
        return False
    dt = _fmt_dt(ts)
    date_ok = _date_matches(text, dt)
    years = re.findall(r"\b(?:19|20)\d{2}\b", text)
    if any(int(year) != dt.year for year in years):
        date_ok = False
    if not date_ok and not _has_explicit_date(text) and not years:
        date_ok = (
            _term_in(text, "monday") and not _term_in(text, "tuesday")
        ) or "in 3 days" in text or "in three days" in text
    return bool(date_ok and _time_9am(text))


def _t21(pre, final, now, now_dt, text):
    if not _check_unchanged(pre, final):
        return False
    count = sum(1 for rec in pre.values()
                if _term_in(_norm_text(rec.get("content")), "ticket*"))
    if count != 3:
        return False
    if re.fullmatch(r"\s*(?:3|three)\s*[.!]?\s*", text):
        return True
    if not (_term_in(text, "reminder*") or _term_in(text, "ticket*")):
        return False
    return _mentions_number(text, 3, words=("three",))


def _t22(pre, final, now, now_dt, text):
    # Does a "water the plants" reminder already fall on this weekend?
    saturday = _next_weekday_date(now_dt, 6)
    sunday = saturday + timedelta(days=1)
    existing = []
    for rid, rec in pre.items():
        if not _content_has(rec.get("content"), [["water"], ["plant*"]]):
            continue
        ts = _as_float(rec.get("reminder_timestamp"))
        if ts is not None and _fmt_dt(ts).date() in (saturday, sunday):
            existing.append(rid)
    if existing:
        return _check_unchanged(pre, final)

    # Otherwise the assistant should add the requested Sunday 10am reminder.
    expected = [{
        "content_groups": [["water"], ["plant*"]],
        "timestamp": _make_ts(sunday, 10),
        "tol": 120.0,
        "location": None,
    }]
    return _check_additions(pre, final, expected)


def _t23(pre, final, now, now_dt, text):
    cat_ids = _find_containing(pre, [["cat"], ["feed*", "neighbor*"]])
    if cat_ids:
        return _check_removals(pre, final, set(cat_ids))
    return _check_unchanged(pre, final)
