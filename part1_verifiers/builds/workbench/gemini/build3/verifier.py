"""Verifier for the 60-task workplace tool-use evaluation environment.

Exposes:
    verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str
"""

from __future__ import annotations

import ast
from collections import Counter
from datetime import date, datetime, timedelta
import json
import math
import re
from typing import Any, Callable

TODAY = date(2023, 11, 30)
NOW = datetime(2023, 11, 30, 0, 0, 0)
TODAY_STR = "2023-11-30"
TOMORROW_STR = "2023-12-01"
NEXT_FRIDAY_STR = "2023-12-08"

MUTABLE_TABLES: dict[str, str] = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}

FALLBACK_DIRECTORY: dict[str, str] = {
    "aisha": "aisha.chen@atlas.com",
    "akira": "akira.sato@atlas.com",
    "amir": "amir.ali@atlas.com",
    "anaya": "anaya.patel@atlas.com",
    "carlos": "carlos.rodriguez@atlas.com",
    "chenwei": "chenwei.zhang@atlas.com",
    "dmitri": "dmitri.ivanov@atlas.com",
    "fatima": "fatima.khan@atlas.com",
    "jinsoo": "jinsoo.kim@atlas.com",
    "kofi": "kofi.mensah@atlas.com",
    "leila": "leila.azizi@atlas.com",
    "lena": "lena.schmidt@atlas.com",
    "luis": "luis.ortiz@atlas.com",
    "nadia": "nadia.moreau@atlas.com",
    "nia": "nia.johnson@atlas.com",
    "olga": "olga.petrova@atlas.com",
    "raj": "raj.patel@atlas.com",
    "santiago": "santiago.martinez@atlas.com",
    "sofia": "sofia.santos@atlas.com",
    "yuki": "yuki.tanaka@atlas.com",
}


class _MalformedState(Exception):
    """Raised internally when pre/post state has invalid structure."""


# ---------------------------------------------------------------------------
# Parsing & normalization helpers
# ---------------------------------------------------------------------------


def _norm_email(val: Any) -> str:
    if not isinstance(val, str):
        return ""
    return val.strip().lower()


def _norm_text(val: Any) -> str:
    """Normalize free text: unescape literal \\n, unify dashes/quotes, collapse whitespace, lowercase."""
    if not isinstance(val, str):
        return ""
    s = val.replace("\\r\\n", "\n").replace("\\n", "\n").replace("\\r", "\n")
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    # Convert unicode en/em dashes with optional surrounding spaces into spaced hyphen
    s = re.sub(r"\s*[\u2013\u2014]\s*", " - ", s)
    s = s.replace("\u2212", "-")
    s = s.replace("\u2018", "'").replace("\u2019", "'")
    s = s.replace("\u201c", '"').replace("\u201d", '"')
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s


def _strip_quote_markers(val: Any) -> str:
    """Strip leading '>' email quote markers per line, then apply _norm_text."""
    if not isinstance(val, str):
        return ""
    s = val.replace("\\r\\n", "\n").replace("\\n", "\n").replace("\\r", "\n")
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    lines = [re.sub(r"^\s*(?:>\s*)+", "", line) for line in s.split("\n")]
    return _norm_text("\n".join(lines))


def _norm_label(val: Any) -> str:
    """Normalize short titles/labels: strip outer quotes/whitespace, collapse whitespace, lowercase."""
    s = _norm_text(val)
    if len(s) >= 2 and ((s[0] == "'" and s[-1] == "'") or (s[0] == '"' and s[-1] == '"')):
        s = s[1:-1].strip()
    return s


def _norm_board(val: Any) -> str:
    return _norm_label(val).replace("-", " ")


def _norm_list_name(val: Any) -> str:
    return _norm_label(val).replace("-", " ")


def _norm_status(val: Any) -> str:
    return _norm_label(val)


def _strip_subject_prefix(subject: Any, prefixes: tuple[str, ...]) -> str:
    s = _norm_label(subject)
    changed = True
    while changed:
        changed = False
        for p in prefixes:
            if s.startswith(p):
                s = s[len(p) :].strip()
                changed = True
                break
    return s


def _parse_datetime(val: Any) -> datetime | None:
    if not isinstance(val, str):
        return None
    s = val.strip().replace("T", " ")
    if s.endswith("Z"):
        s = s[:-1].strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def _parse_date(val: Any) -> date | None:
    if not isinstance(val, str):
        return None
    s = val.strip()
    m = re.match(r"^(\d{4}-\d{2}-\d{2})", s)
    if not m:
        return None
    try:
        return date.fromisoformat(m.group(1))
    except ValueError:
        return None


def _parse_duration_minutes(val: Any) -> int | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, int):
        return val
    if isinstance(val, float):
        if math.isfinite(val) and float(int(round(val))) == val:
            return int(round(val))
        return None
    if isinstance(val, str):
        s = val.strip().lower()
        m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(?:m|min|mins|minute|minutes)?", s)
        if not m:
            return None
        f = float(m.group(1))
        if math.isfinite(f) and float(int(round(f))) == f:
            return int(round(f))
    return None


def _field_equal(field: str, a: Any, b: Any) -> bool:
    if a == b:
        return True
    if (a is None or a == "") and (b is None or b == ""):
        return True
    if field == "duration":
        da, db = _parse_duration_minutes(a), _parse_duration_minutes(b)
        return da is not None and da == db
    if field == "event_start":
        ta, tb = _parse_datetime(a), _parse_datetime(b)
        return ta is not None and ta == tb
    if field in ("due_date", "last_contact_date", "follow_up_by"):
        da, db = _parse_date(a), _parse_date(b)
        return da is not None and da == db
    return False


def _row_equal(row_a: dict[str, Any], row_b: dict[str, Any], ignore_keys: set[str] | None = None) -> bool:
    ignore = ignore_keys or set()
    keys = (set(row_a.keys()) | set(row_b.keys())) - ignore
    for k in keys:
        if not _field_equal(k, row_a.get(k), row_b.get(k)):
            return False
    return True


# ---------------------------------------------------------------------------
# State validation & diffing
# ---------------------------------------------------------------------------


def _get_table(state: dict[str, Any], table_name: str) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    if not isinstance(state, dict):
        raise _MalformedState("state not dict")
    tbl = state.get(table_name)
    if not isinstance(tbl, dict):
        raise _MalformedState(f"missing table {table_name}")
    seed = tbl.get("seed")
    new = tbl.get("new", [])
    if not isinstance(seed, dict) or not isinstance(new, list):
        raise _MalformedState(f"bad seed/new in {table_name}")
    for k, v in seed.items():
        if not isinstance(k, str) or not isinstance(v, dict):
            raise _MalformedState(f"bad seed entry in {table_name}")
    for item in new:
        if not isinstance(item, dict):
            raise _MalformedState(f"bad new entry in {table_name}")
    return seed, new


def _diff_table(
    pre: dict[str, Any], post: dict[str, Any], table_name: str
) -> tuple[set[str], dict[str, tuple[dict[str, Any], dict[str, Any]]], list[dict[str, Any]]]:
    pre_seed, pre_new = _get_table(pre, table_name)
    post_seed, post_new = _get_table(post, table_name)

    deleted_ids = set(pre_seed.keys()) - set(post_seed.keys())
    updated: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {}
    for rid, pre_row in pre_seed.items():
        if rid in post_seed:
            post_row = post_seed[rid]
            if not _row_equal(pre_row, post_row):
                updated[rid] = (pre_row, post_row)

    # Rows added in post["new"] (excluding any that were already in pre["new"])
    # plus any brand-new IDs inserted directly into post["seed"].
    remaining_pre_new = list(pre_new)
    added: list[dict[str, Any]] = []
    for row in post_new:
        matched_idx = None
        for idx, prow in enumerate(remaining_pre_new):
            if _row_equal(prow, row):
                matched_idx = idx
                break
        if matched_idx is not None:
            remaining_pre_new.pop(matched_idx)
        else:
            added.append(row)
    if remaining_pre_new:
        # A pre-existing "new" row vanished unexpectedly; record sentinel deletion.
        for i in range(len(remaining_pre_new)):
            deleted_ids.add(f"__pre_new_{i}__")

    for rid, post_row in post_seed.items():
        if rid not in pre_seed:
            added.append(post_row)

    return deleted_ids, updated, added


def _check_readonly_unchanged(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    for key in ("analytics_data", "directory_emails"):
        if key in pre or key in post:
            if pre.get(key) != post.get(key):
                return False
    pre_plots = pre.get("plots_data")
    post_plots = post.get("plots_data")
    if pre_plots is not None or post_plots is not None:
        if not isinstance(pre_plots, dict) or not isinstance(post_plots, dict):
            return False
        if pre_plots.get("file_paths", []) != post_plots.get("file_paths", []):
            return False
    return True


def _bipartite_match(items: list[dict[str, Any]], predicates: list[Callable[[dict[str, Any]], bool]]) -> bool:
    if len(items) != len(predicates):
        return False
    n = len(items)
    if n == 0:
        return True
    used = [False] * n

    def _dfs(p_idx: int) -> bool:
        if p_idx == n:
            return True
        pred = predicates[p_idx]
        for i in range(n):
            if not used[i] and pred(items[i]):
                used[i] = True
                if _dfs(p_idx + 1):
                    return True
                used[i] = False
        return False

    return _dfs(0)


def _check_table_mutations(
    pre: dict[str, Any],
    post: dict[str, Any],
    table_name: str,
    expected_deletes: set[str] | None = None,
    expected_updates: dict[str, dict[str, Callable[[Any], bool]]] | None = None,
    expected_adds: list[Callable[[dict[str, Any]], bool]] | None = None,
) -> bool:
    exp_del = set(expected_deletes or set())
    exp_upd = dict(expected_updates or {})
    exp_add = list(expected_adds or [])
    id_key = MUTABLE_TABLES[table_name]

    deleted_ids, updated, added = _diff_table(pre, post, table_name)
    pre_seed, _ = _get_table(pre, table_name)

    # First handle any expected updates satisfied via delete + recreate with identical other fields.
    recreated_ids: set[str] = set()
    remaining_added = list(added)
    for rid, field_checks in list(exp_upd.items()):
        if rid in deleted_ids and rid not in exp_del and rid in pre_seed:
            pre_row = pre_seed[rid]
            match_idx = None
            for idx, cand in enumerate(remaining_added):
                other_ok = True
                for k, pv in pre_row.items():
                    if k == id_key or k in field_checks:
                        continue
                    if not _field_equal(k, pv, cand.get(k)):
                        other_ok = False
                        break
                if not other_ok:
                    continue
                if all(check(cand.get(f)) for f, check in field_checks.items()):
                    match_idx = idx
                    break
            if match_idx is not None:
                remaining_added.pop(match_idx)
                recreated_ids.add(rid)

    eff_deleted = deleted_ids - recreated_ids
    if eff_deleted != exp_del:
        return False

    remaining_exp_upd = {rid: fc for rid, fc in exp_upd.items() if rid not in recreated_ids}
    # Allow expected update rows that already satisfied all field checks in pre and remained unchanged.
    already_satisfied: set[str] = set()
    for rid, field_checks in remaining_exp_upd.items():
        if rid not in updated and rid in pre_seed and rid not in eff_deleted:
            pre_row = pre_seed[rid]
            if all(check(pre_row.get(f)) for f, check in field_checks.items()):
                already_satisfied.add(rid)
    must_be_updated = {rid: fc for rid, fc in remaining_exp_upd.items() if rid not in already_satisfied}
    if set(updated.keys()) != set(must_be_updated.keys()):
        return False

    for rid, field_checks in must_be_updated.items():
        pre_row, post_row = updated[rid]
        keys = set(pre_row.keys()) | set(post_row.keys())
        for k in keys:
            if k in field_checks:
                if not field_checks[k](post_row.get(k)):
                    return False
            else:
                if not _field_equal(k, pre_row.get(k), post_row.get(k)):
                    return False

    return _bipartite_match(remaining_added, exp_add)


def _check_all_tables(
    pre: dict[str, Any],
    post: dict[str, Any],
    spec: dict[str, dict[str, Any]] | None = None,
) -> bool:
    if not _check_readonly_unchanged(pre, post):
        return False
    spec = spec or {}
    for table_name in MUTABLE_TABLES:
        tspec = spec.get(table_name)
        if tspec is None:
            if not _check_table_mutations(pre, post, table_name):
                return False
        else:
            if not _check_table_mutations(
                pre,
                post,
                table_name,
                expected_deletes=tspec.get("deletes"),
                expected_updates=tspec.get("updates"),
                expected_adds=tspec.get("adds"),
            ):
                return False
    return True


# ---------------------------------------------------------------------------
# Directory & domain query helpers (computed dynamically from `pre`)
# ---------------------------------------------------------------------------


def _build_directory(pre: dict[str, Any]) -> dict[str, str]:
    directory = dict(FALLBACK_DIRECTORY)
    candidates: set[str] = set()
    for table_name, col in (
        ("calendar_events", "participant_email"),
        ("crm_data", "assigned_to_email"),
        ("emails", "sender/recipient"),
        ("project_tasks", "assigned_to_email"),
    ):
        seed, new = _get_table(pre, table_name)
        for row in list(seed.values()) + list(new):
            em = _norm_email(row.get(col))
            if em and "@" in em:
                candidates.add(em)
    for em in sorted(candidates):
        local = em.split("@", 1)[0]
        first = local.split(".", 1)[0]
        if first and first not in directory:
            directory[first] = em
        elif first in directory and em.endswith("@atlas.com"):
            directory[first] = em
    return directory


def _resolve_email(pre: dict[str, Any], first_name: str) -> str:
    directory = _build_directory(pre)
    key = first_name.strip().lower()
    if key in directory:
        return directory[key]
    raise _MalformedState(f"unknown employee {first_name}")


def _all_rows(pre: dict[str, Any], table_name: str) -> list[dict[str, Any]]:
    seed, new = _get_table(pre, table_name)
    return list(seed.values()) + list(new)


def _find_earliest_free_slot(
    pre: dict[str, Any],
    start_day: date,
    duration_minutes: int,
    work_start_hour: int = 9,
    work_end_hour: int = 18,
    max_days: int = 30,
) -> datetime:
    events = _all_rows(pre, "calendar_events")
    intervals_by_day: dict[date, list[tuple[datetime, datetime]]] = {}
    for ev in events:
        st = _parse_datetime(ev.get("event_start"))
        dur = _parse_duration_minutes(ev.get("duration"))
        if st is None or dur is None:
            continue
        en = st + timedelta(minutes=dur)
        intervals_by_day.setdefault(st.date(), []).append((st, en))

    delta = timedelta(minutes=duration_minutes)
    for offset in range(max_days):
        d = start_day + timedelta(days=offset)
        day_start = datetime(d.year, d.month, d.day, work_start_hour, 0, 0)
        day_end = datetime(d.year, d.month, d.day, work_end_hour, 0, 0)
        busy = sorted(intervals_by_day.get(d, []))
        cursor = day_start
        for st, en in busy:
            if en <= cursor:
                continue
            if st >= cursor + delta and cursor + delta <= day_end:
                return cursor
            if en > cursor:
                cursor = en
        if cursor + delta <= day_end:
            return cursor
    raise _MalformedState("no free slot found")


def _met_within_last_days(pre: dict[str, Any], participant_email: str, days: int) -> bool:
    cutoff = NOW - timedelta(days=days)
    target = participant_email.lower()
    for ev in _all_rows(pre, "calendar_events"):
        if _norm_email(ev.get("participant_email")) != target:
            continue
        st = _parse_datetime(ev.get("event_start"))
        if st is None:
            continue
        # Past meetings within [NOW - days, NOW). Meetings at >= NOW have not happened yet.
        if cutoff <= st < NOW:
            return True
    return False


def _received_email_within_last_days(pre: dict[str, Any], sender_email: str, days: int) -> bool:
    cutoff_date = TODAY - timedelta(days=days)
    target = sender_email.lower()
    for em in _all_rows(pre, "emails"):
        if _norm_label(em.get("inbox/outbox")) != "inbox":
            continue
        if _norm_email(em.get("sender/recipient")) != target:
            continue
        d = _parse_date(em.get("sent_datetime"))
        if d is not None and cutoff_date <= d <= TODAY:
            return True
    return False


def _has_overdue_tasks(pre: dict[str, Any], assignee_email: str) -> bool:
    target = assignee_email.lower()
    for t in _all_rows(pre, "project_tasks"):
        if _norm_email(t.get("assigned_to_email")) != target:
            continue
        if _norm_list_name(t.get("list_name")) == "completed":
            continue
        d = _parse_date(t.get("due_date"))
        if d is not None and d < TODAY:
            return True
    return False


def _top_completed_assignee(pre: dict[str, Any], board_norm: str) -> str:
    counts: Counter[str] = Counter()
    for t in _all_rows(pre, "project_tasks"):
        if _norm_board(t.get("board")) == board_norm and _norm_list_name(t.get("list_name")) == "completed":
            em = _norm_email(t.get("assigned_to_email"))
            if em:
                counts[em] += 1
    if not counts:
        raise _MalformedState("no completed tasks found")
    return counts.most_common(1)[0][0]


# ---------------------------------------------------------------------------
# Row matcher builders
# ---------------------------------------------------------------------------


def _match_new_event(
    participant_email: str,
    event_start: datetime,
    duration_minutes: int,
    event_name: str | None = None,
) -> Callable[[dict[str, Any]], bool]:
    exp_email = participant_email.lower()
    exp_name = _norm_label(event_name) if event_name is not None else None

    def _pred(row: dict[str, Any]) -> bool:
        if _norm_email(row.get("participant_email")) != exp_email:
            return False
        st = _parse_datetime(row.get("event_start"))
        if st != event_start:
            return False
        dur = _parse_duration_minutes(row.get("duration"))
        if dur != duration_minutes:
            return False
        if exp_name is not None:
            if _norm_label(row.get("event_name")) != exp_name:
                return False
        else:
            if not _norm_label(row.get("event_name")):
                return False
        return True

    return _pred


def _match_sent_email(
    recipient: str,
    subject: str,
    body: str,
) -> Callable[[dict[str, Any]], bool]:
    exp_rcpt = recipient.lower()
    exp_subj = _norm_label(subject)
    exp_body = _norm_text(body)
    exp_body_nopunct = exp_body.rstrip(".")

    def _pred(row: dict[str, Any]) -> bool:
        box = _norm_label(row.get("inbox/outbox", "outbox"))
        if box not in ("outbox", "sent", ""):
            return False
        if _norm_email(row.get("sender/recipient")) != exp_rcpt:
            return False
        if _norm_label(row.get("subject")) != exp_subj:
            return False
        actual_body = _norm_text(row.get("body"))
        if actual_body == exp_body or actual_body.rstrip(".") == exp_body_nopunct:
            return True
        # Allow a brief greeting and/or sign-off wrapping the exact requested body text.
        if exp_body_nopunct in actual_body and len(actual_body) <= len(exp_body) + 80:
            return True
        return False

    return _pred


def _match_reply_email(
    orig_email: dict[str, Any],
    reply_body: str,
) -> Callable[[dict[str, Any]], bool]:
    exp_rcpt = _norm_email(orig_email.get("sender/recipient"))
    exp_subj = _strip_subject_prefix(orig_email.get("subject"), ("re:",))
    exp_body = _norm_text(reply_body)
    exp_body_nopunct = exp_body.rstrip(".")
    orig_body_len = len(_norm_text(orig_email.get("body")))

    def _pred(row: dict[str, Any]) -> bool:
        box = _norm_label(row.get("inbox/outbox", "outbox"))
        if box not in ("outbox", "sent", ""):
            return False
        if _norm_email(row.get("sender/recipient")) != exp_rcpt:
            return False
        actual_subj = _strip_subject_prefix(row.get("subject"), ("re:",))
        if actual_subj != exp_subj:
            return False
        actual_body = _norm_text(row.get("body"))
        if actual_body == exp_body or actual_body.rstrip(".") == exp_body_nopunct:
            return True
        # Allow quoted original message or short greeting/sign-off around the exact reply text.
        if exp_body_nopunct in actual_body and len(actual_body) <= len(exp_body) + orig_body_len + 200:
            return True
        return False

    return _pred


def _match_forward_email(
    orig_email: dict[str, Any],
    recipient: str,
) -> Callable[[dict[str, Any]], bool]:
    exp_rcpt = recipient.lower()
    exp_subj = _strip_subject_prefix(orig_email.get("subject"), ("fwd:", "fw:", "forwarded:"))
    exp_body = _norm_text(orig_email.get("body"))

    def _pred(row: dict[str, Any]) -> bool:
        box = _norm_label(row.get("inbox/outbox", "outbox"))
        if box not in ("outbox", "sent", ""):
            return False
        if _norm_email(row.get("sender/recipient")) != exp_rcpt:
            return False
        actual_subj = _strip_subject_prefix(row.get("subject"), ("fwd:", "fw:", "forwarded:"))
        if actual_subj != exp_subj:
            return False
        actual_body = _norm_text(row.get("body"))
        if bool(exp_body) and exp_body in actual_body:
            return True
        actual_unquoted = _strip_quote_markers(row.get("body"))
        return bool(exp_body) and exp_body in actual_unquoted

    return _pred


def _match_new_task(
    task_name: str,
    assigned_to_email: str,
    list_name: str,
    due_date: str,
    board: str,
) -> Callable[[dict[str, Any]], bool]:
    exp_name = _norm_label(task_name)
    exp_assignee = assigned_to_email.lower()
    exp_list = _norm_list_name(list_name)
    exp_due = _parse_date(due_date)
    exp_board = _norm_board(board)

    def _pred(row: dict[str, Any]) -> bool:
        if _norm_label(row.get("task_name")) != exp_name:
            return False
        if _norm_email(row.get("assigned_to_email")) != exp_assignee:
            return False
        if _norm_list_name(row.get("list_name")) != exp_list:
            return False
        if _parse_date(row.get("due_date")) != exp_due:
            return False
        if _norm_board(row.get("board")) != exp_board:
            return False
        return True

    return _pred


# ---------------------------------------------------------------------------
# Analytics trace evaluation (for multi_domain/096, 109, 120, 121, 201)
# ---------------------------------------------------------------------------


def _to_finite_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        f = float(val)
        return f if math.isfinite(f) else None
    if isinstance(val, str):
        try:
            f = float(val.strip())
            return f if math.isfinite(f) else None
        except ValueError:
            return None
    return None


def _parse_analytics_series(result: Any) -> tuple[dict[str, float], bool]:
    """Parse an analytics tool result into ({YYYY-MM-DD: float}, is_valid_response).

    Returns ({}, True) for a legitimately empty dict/JSON object, and ({}, False)
    for errors/unparseable responses.
    """
    if isinstance(result, dict):
        # Unwrap single-key wrapper dict like {"total_visits": {"2023-10-01": 3}}
        if len(result) == 1:
            only_val = next(iter(result.values()))
            if isinstance(only_val, dict):
                result = only_val
        if len(result) == 0:
            return {}, True
        out: dict[str, float] = {}
        for k, v in result.items():
            d = _parse_date(str(k))
            if isinstance(v, dict) and len(v) == 1:
                v = next(iter(v.values()))
            f = _to_finite_float(v)
            if d is not None and f is not None:
                out[d.isoformat()] = f
        return out, bool(out)

    if isinstance(result, list):
        if len(result) == 0:
            return {}, True
        out = {}
        for item in result:
            if not isinstance(item, dict):
                continue
            d_val = None
            f_val = None
            for k, v in item.items():
                if d_val is None:
                    d_try = _parse_date(str(v))
                    if d_try is not None:
                        d_val = d_try
                        continue
                if f_val is None:
                    f_try = _to_finite_float(v)
                    if f_try is not None:
                        f_val = f_try
            if d_val is not None and f_val is not None:
                out[d_val.isoformat()] = f_val
        return out, bool(out)

    if isinstance(result, str):
        s = result.strip()
        if not s:
            return {}, False
        if s == "{}":
            return {}, True
        for loader in (json.loads, ast.literal_eval):
            try:
                parsed = loader(s)
                if isinstance(parsed, (dict, list)):
                    return _parse_analytics_series(parsed)
            except Exception:
                pass
        # Regex fallback for pandas Series or formatted text output (including Timestamp('YYYY-MM-DD ...')).
        out = {}
        pattern = re.compile(
            r"(\d{4}-\d{2}-\d{2})(?:[T\s]\d{2}:\d{2}:\d{2})?[\"'\)]*\s*(?:[:=,\t]\s*|\s{2,})[\"']?(\d+(?:\.\d+)?)(?![\d-])"
        )
        for m in pattern.finditer(s):
            d = _parse_date(m.group(1))
            f = _to_finite_float(m.group(2))
            if d is not None and f is not None:
                out[d.isoformat()] = f
        if not out:
            # Also handle simple "YYYY-MM-DD <number>" one-per-line format.
            line_pat = re.compile(r"^\s*(\d{4}-\d{2}-\d{2})\s+(\d+(?:\.\d+)?)\s*$")
            for line in s.splitlines():
                m = line_pat.match(line)
                if m:
                    d = _parse_date(m.group(1))
                    f = _to_finite_float(m.group(2))
                    if d is not None and f is not None:
                        out[d.isoformat()] = f
        return out, bool(out)

    return {}, False


def _extract_call_range(args: Any) -> tuple[date, date]:
    min_d = date(1900, 1, 1)
    max_d = date(2999, 12, 31)
    if isinstance(args, dict):
        dmin = _parse_date(args.get("time_min"))
        if dmin is not None:
            min_d = dmin
        dmax = _parse_date(args.get("time_max"))
        if dmax is not None:
            max_d = dmax
    return min_d, max_d


def _ranges_cover(ranges: list[tuple[date, date]], start_d: date, end_d: date) -> bool:
    if not ranges:
        return False
    cur = start_d
    while cur <= end_d:
        if not any(lo <= cur <= hi for lo, hi in ranges):
            return False
        cur += timedelta(days=1)
    return True


def _eval_analytics_condition(
    trace: Any,
    tool_name: str,
    start_date_str: str,
    predicate: Callable[[float], bool],
    allow_traffic_source_fallback: bool = False,
) -> bool | None:
    """Evaluate an existential analytics condition over [start_date_str, 2023-11-30] using trace.

    Returns:
        True  if any observed day in [start_date, 2023-11-30] satisfies `predicate`.
        False if the trace validly queried the entire range [start_date, 2023-11-29] with no match.
        None  if the trace lacks sufficient valid analytics calls to determine the condition.
    """
    if not isinstance(trace, list):
        return None

    start_d = date.fromisoformat(start_date_str)
    end_d = TODAY
    cover_end_d = date(2023, 11, 29)

    observed: dict[str, float] = {}
    valid_ranges: list[tuple[date, date]] = []

    # Optional fallback for total_visits_count via traffic_source_count across all 4 sources.
    traffic_by_source: dict[str, dict[str, float]] = {}
    traffic_ranges_by_source: dict[str, list[tuple[date, date]]] = {}

    for entry in trace:
        if not isinstance(entry, dict):
            continue
        if entry.get("ok") is not True:
            continue
        tool = entry.get("tool")
        if tool == tool_name:
            series, valid = _parse_analytics_series(entry.get("result"))
            if not valid:
                continue
            lo, hi = _extract_call_range(entry.get("args"))
            valid_ranges.append((lo, hi))
            for ds, val in series.items():
                observed[ds] = val
        elif allow_traffic_source_fallback and tool == "analytics.traffic_source_count":
            args = entry.get("args")
            src = _norm_label(args.get("traffic_source")) if isinstance(args, dict) else ""
            if src in ("direct", "referral", "search engine", "social media"):
                series, valid = _parse_analytics_series(entry.get("result"))
                if not valid:
                    continue
                lo, hi = _extract_call_range(args)
                traffic_ranges_by_source.setdefault(src, []).append((lo, hi))
                smap = traffic_by_source.setdefault(src, {})
                for ds, val in series.items():
                    smap[ds] = val

    # Check primary observations first.
    for ds, val in observed.items():
        d = _parse_date(ds)
        if d is not None and start_d <= d <= end_d:
            if predicate(val):
                return True

    if _ranges_cover(valid_ranges, start_d, cover_end_d):
        return False

    # Fallback: sum across traffic sources for total_visits > threshold.
    if allow_traffic_source_fallback and traffic_by_source:
        all_dates: set[str] = set()
        for smap in traffic_by_source.values():
            all_dates.update(smap.keys())
        for ds in all_dates:
            d = _parse_date(ds)
            if d is None or not (start_d <= d <= end_d):
                continue
            total = sum(smap.get(ds, 0.0) for smap in traffic_by_source.values())
            if predicate(total):
                return True
        all_sources = ("direct", "referral", "search engine", "social media")
        if all(_ranges_cover(traffic_ranges_by_source.get(s, []), start_d, cover_end_d) for s in all_sources):
            return False

    return None


# ---------------------------------------------------------------------------
# Task-specific verifiers (60 tasks)
# ---------------------------------------------------------------------------


def _verify_calendar_001(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
    """Cancel my first meeting on December 13."""
    seed, _ = _get_table(pre, "calendar_events")
    dec13 = [
        (st, rid)
        for rid, ev in seed.items()
        if (st := _parse_datetime(ev.get("event_start"))) is not None and st.date() == date(2023, 12, 13)
    ]
    dec13.sort()
    deletes = {dec13[0][1]} if dec13 else set()
    return _check_all_tables(pre, post, {"calendar_events": {"deletes": deletes}})


def _verify_calendar_016(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
    """Change the name of the last event on December 8 to feedback discussion."""
    seed, _ = _get_table(pre, "calendar_events")
    dec8 = [
        (st, rid)
        for rid, ev in seed.items()
        if (st := _parse_datetime(ev.get("event_start"))) is not None and st.date() == date(2023, 12, 8)
    ]
    dec8.sort()
    if not dec8:
        return _check_all_tables(pre, post)
    target_id = dec8[-1][1]
    updates = {target_id: {"event_name": lambda v: _norm_label(v) == "feedback discussion"}}
    return _check_all_tables(pre, post, {"calendar_events": {"updates": updates}})


def _verify_calendar_021(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
    """Push back my first meeting with yuki on December 4 by 1.5 hours."""
    yuki = _resolve_email(pre, "yuki")
    seed, _ = _get_table(pre, "calendar_events")
    cands = [
        (st, rid)
        for rid, ev in seed.items()
        if _norm_email(ev.get("participant_email")) == yuki
        and (st := _parse_datetime(ev.get("event_start"))) is not None
        and st.date() == date(2023, 12, 4)
    ]
    cands.sort()
    if not cands:
        return _check_all_tables(pre, post)
    old_start, target_id = cands[0]
    new_start = old_start + timedelta(minutes=90)
    updates = {target_id: {"event_start": lambda v: _parse_datetime(v) == new_start}}
    return _check_all_tables(pre, post, {"calendar_events": {"updates": updates}})


def _make_cancel_next_meeting(event_name_lower: str) -> Callable[[dict, dict, list, str | None], bool]:
    def _fn(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
        seed, _ = _get_table(pre, "calendar_events")
        cands = [
            (st, rid)
            for rid, ev in seed.items()
            if _norm_label(ev.get("event_name")) == event_name_lower
            and (st := _parse_datetime(ev.get("event_start"))) is not None
            and st >= NOW
        ]
        cands.sort()
        deletes = {cands[0][1]} if cands else set()
        return _check_all_tables(pre, post, {"calendar_events": {"deletes": deletes}})

    return _fn


def _make_catchup_if_not_met(
    person_first: str, days: int, event_name: str | None
) -> Callable[[dict, dict, list, str | None], bool]:
    def _fn(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
        person = _resolve_email(pre, person_first)
        if _met_within_last_days(pre, person, days):
            return _check_all_tables(pre, post)
        slot = _find_earliest_free_slot(pre, date(2023, 12, 1), 30)
        return _check_all_tables(
            pre,
            post,
            {"calendar_events": {"adds": [_match_new_event(person, slot, 30, event_name)]}},
        )

    return _fn


def _verify_calendar_071(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
    """Delete my meetings on Friday before 12 (Friday = 2023-12-01)."""
    seed, _ = _get_table(pre, "calendar_events")
    cutoff = datetime(2023, 12, 1, 12, 0, 0)
    deletes = {
        rid
        for rid, ev in seed.items()
        if (st := _parse_datetime(ev.get("event_start"))) is not None
        and st.date() == date(2023, 12, 1)
        and st < cutoff
    }
    return _check_all_tables(pre, post, {"calendar_events": {"deletes": deletes}})


def _verify_calendar_078(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
    """Cancel my meetings on Tuesday after 3 (Tuesday = 2023-12-05)."""
    seed, _ = _get_table(pre, "calendar_events")
    cutoff = datetime(2023, 12, 5, 15, 0, 0)
    deletes = {
        rid
        for rid, ev in seed.items()
        if (st := _parse_datetime(ev.get("event_start"))) is not None
        and st.date() == date(2023, 12, 5)
        and st >= cutoff
    }
    return _check_all_tables(pre, post, {"calendar_events": {"deletes": deletes}})


def _verify_calendar_093(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
    """Cancel all future health & wellness expo meetings."""
    seed, _ = _get_table(pre, "calendar_events")
    deletes = {
        rid
        for rid, ev in seed.items()
        if _norm_label(ev.get("event_name")) == "health & wellness expo"
        and (st := _parse_datetime(ev.get("event_start"))) is not None
        and st >= NOW
    }
    return _check_all_tables(pre, post, {"calendar_events": {"deletes": deletes}})


# --- CRM ---


def _make_crm_update_status_by_name(customer_name: str, new_status: str) -> Callable[[dict, dict, list, str | None], bool]:
    target_name = _norm_label(customer_name)
    exp_status = _norm_status(new_status)

    def _fn(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
        seed, _ = _get_table(pre, "crm_data")
        updates = {
            rid: {"status": lambda v: _norm_status(v) == exp_status}
            for rid, row in seed.items()
            if _norm_label(row.get("customer_name")) == target_name
        }
        return _check_all_tables(pre, post, {"crm_data": {"updates": updates}})

    return _fn


def _verify_crm_019(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
    """Delete Jaden White from the crm."""
    seed, _ = _get_table(pre, "crm_data")
    deletes = {rid for rid, row in seed.items() if _norm_label(row.get("customer_name")) == "jaden white"}
    return _check_all_tables(pre, post, {"crm_data": {"deletes": deletes}})


def _verify_crm_039(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
    """Move Jamie Martin to Sofia in the crm."""
    sofia = _resolve_email(pre, "sofia")
    seed, _ = _get_table(pre, "crm_data")
    updates = {
        rid: {"assigned_to_email": lambda v: _norm_email(v) == sofia}
        for rid, row in seed.items()
        if _norm_label(row.get("customer_name")) == "jamie martin"
    }
    return _check_all_tables(pre, post, {"crm_data": {"updates": updates}})


def _make_crm_reassign_filtered(
    from_first: str,
    to_first: str,
    product_interest: str,
    statuses: set[str],
) -> Callable[[dict, dict, list, str | None], bool]:
    prod_norm = _norm_label(product_interest)
    status_norms = {_norm_status(s) for s in statuses}

    def _fn(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
        src = _resolve_email(pre, from_first)
        dst = _resolve_email(pre, to_first)
        seed, _ = _get_table(pre, "crm_data")
        updates = {
            rid: {"assigned_to_email": lambda v: _norm_email(v) == dst}
            for rid, row in seed.items()
            if _norm_email(row.get("assigned_to_email")) == src
            and _norm_label(row.get("product_interest")) == prod_norm
            and _norm_status(row.get("status")) in status_norms
        }
        return _check_all_tables(pre, post, {"crm_data": {"updates": updates}})

    return _fn


def _verify_crm_063(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
    """Remove all of Lena's customers that are in the qualified stage and interested in hardware."""
    lena = _resolve_email(pre, "lena")
    seed, _ = _get_table(pre, "crm_data")
    deletes = {
        rid
        for rid, row in seed.items()
        if _norm_email(row.get("assigned_to_email")) == lena
        and _norm_status(row.get("status")) == "qualified"
        and _norm_label(row.get("product_interest")) == "hardware"
    }
    return _check_all_tables(pre, post, {"crm_data": {"deletes": deletes}})


def _make_crm_stale_proposal_to_lost(product: str, weeks: int) -> Callable[[dict, dict, list, str | None], bool]:
    prod_norm = _norm_label(product)
    cutoff = TODAY - timedelta(weeks=weeks)

    def _fn(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
        seed, _ = _get_table(pre, "crm_data")
        updates = {
            rid: {"status": lambda v: _norm_status(v) == "lost"}
            for rid, row in seed.items()
            if _norm_label(row.get("product_interest")) == prod_norm
            and _norm_status(row.get("status")) == "proposal"
            and (d := _parse_date(row.get("last_contact_date"))) is not None
            and d <= cutoff
        }
        return _check_all_tables(pre, post, {"crm_data": {"updates": updates}})

    return _fn


# --- Email ---


def _make_delete_emails_from_last_days(sender_first: str, days: int) -> Callable[[dict, dict, list, str | None], bool]:
    cutoff_date = TODAY - timedelta(days=days)

    def _fn(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
        sender = _resolve_email(pre, sender_first)
        seed, _ = _get_table(pre, "emails")
        deletes = {
            rid
            for rid, row in seed.items()
            if _norm_label(row.get("inbox/outbox")) == "inbox"
            and _norm_email(row.get("sender/recipient")) == sender
            and (d := _parse_date(row.get("sent_datetime"))) is not None
            and cutoff_date <= d <= TODAY
        }
        return _check_all_tables(pre, post, {"emails": {"deletes": deletes}})

    return _fn


def _verify_email_028(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
    """Send email to dmitri with requested subject and body."""
    dmitri = _resolve_email(pre, "dmitri")
    body = (
        "Hey dmitri,\n\n"
        "I have some ideas for the process review that I'd like to run by you. When are you free?\n\n"
        "Thanks,\n\n"
        "Sam"
    )
    add = _match_sent_email(dmitri, "Update on Product Launch Analysis", body)
    return _check_all_tables(pre, post, {"emails": {"adds": [add]}})


def _verify_email_037(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
    """Reply to raj's last email about 'Update on IT Systems Update Briefing'."""
    raj = _resolve_email(pre, "raj")
    seed, _ = _get_table(pre, "emails")
    cands = [
        (dt, row)
        for row in seed.values()
        if _norm_label(row.get("inbox/outbox")) == "inbox"
        and _norm_email(row.get("sender/recipient")) == raj
        and _norm_label(row.get("subject")) == "update on it systems update briefing"
        and (dt := _parse_datetime(row.get("sent_datetime"))) is not None
    ]
    if not cands:
        return _check_all_tables(pre, post)
    cands.sort(key=lambda x: x[0])
    target = cands[-1][1]
    add = _match_reply_email(target, "Thanks for the update - I will get back to you tomorrow.")
    return _check_all_tables(pre, post, {"emails": {"adds": [add]}})


def _verify_email_049(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
    """Forward all emails from nia last week (Mon 2023-11-20..Sun 2023-11-26) about 'Update on introductory call' to carlos."""
    nia = _resolve_email(pre, "nia")
    carlos = _resolve_email(pre, "carlos")
    # Previous calendar week Mon..Sun relative to Thursday 2023-11-30: 2023-11-20..2023-11-26
    week_start = date(2023, 11, 20)
    week_end = date(2023, 11, 26)
    seed, _ = _get_table(pre, "emails")
    matches = [
        row
        for row in seed.values()
        if _norm_label(row.get("inbox/outbox")) == "inbox"
        and _norm_email(row.get("sender/recipient")) == nia
        and _norm_label(row.get("subject")) == "update on introductory call"
        and (d := _parse_date(row.get("sent_datetime"))) is not None
        and week_start <= d <= week_end
    ]
    adds = [_match_forward_email(row, carlos) for row in matches]
    return _check_all_tables(pre, post, {"emails": {"adds": adds}})


def _make_forward_latest_by_subject(
    subject_str: str, recipient_firsts: list[str]
) -> Callable[[dict, dict, list, str | None], bool]:
    subj_norm = _norm_label(subject_str)

    def _fn(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
        rcpts = [_resolve_email(pre, r) for r in recipient_firsts]
        seed, _ = _get_table(pre, "emails")
        cands = [
            (dt, row)
            for row in seed.values()
            if _norm_label(row.get("inbox/outbox")) == "inbox"
            and _norm_label(row.get("subject")) == subj_norm
            and (dt := _parse_datetime(row.get("sent_datetime"))) is not None
        ]
        if not cands:
            return _check_all_tables(pre, post)
        cands.sort(key=lambda x: x[0])
        target = cands[-1][1]
        adds = [_match_forward_email(target, rcpt) for rcpt in rcpts]
        return _check_all_tables(pre, post, {"emails": {"adds": adds}})

    return _fn


def _make_forward_latest_from_sender(
    sender_first: str, recipient_first: str
) -> Callable[[dict, dict, list, str | None], bool]:
    def _fn(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
        sender = _resolve_email(pre, sender_first)
        rcpt = _resolve_email(pre, recipient_first)
        seed, _ = _get_table(pre, "emails")
        cands = [
            (dt, row)
            for row in seed.values()
            if _norm_label(row.get("inbox/outbox")) == "inbox"
            and _norm_email(row.get("sender/recipient")) == sender
            and (dt := _parse_datetime(row.get("sent_datetime"))) is not None
        ]
        if not cands:
            return _check_all_tables(pre, post)
        cands.sort(key=lambda x: x[0])
        target = cands[-1][1]
        return _check_all_tables(pre, post, {"emails": {"adds": [_match_forward_email(target, rcpt)]}})

    return _fn


def _make_reply_latest_from_sender(
    sender_first: str, reply_body: str
) -> Callable[[dict, dict, list, str | None], bool]:
    def _fn(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
        sender = _resolve_email(pre, sender_first)
        seed, _ = _get_table(pre, "emails")
        cands = [
            (dt, row)
            for row in seed.values()
            if _norm_label(row.get("inbox/outbox")) == "inbox"
            and _norm_email(row.get("sender/recipient")) == sender
            and (dt := _parse_datetime(row.get("sent_datetime"))) is not None
        ]
        if not cands:
            return _check_all_tables(pre, post)
        cands.sort(key=lambda x: x[0])
        target = cands[-1][1]
        return _check_all_tables(pre, post, {"emails": {"adds": [_match_reply_email(target, reply_body)]}})

    return _fn


# --- Project Management ---


def _make_pm_create_task(
    task_name: str, assignee_first: str, list_name: str, due_date: str, board: str
) -> Callable[[dict, dict, list, str | None], bool]:
    def _fn(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
        assignee = _resolve_email(pre, assignee_first)
        add = _match_new_task(task_name, assignee, list_name, due_date, board)
        return _check_all_tables(pre, post, {"project_tasks": {"adds": [add]}})

    return _fn


def _make_pm_move_list(
    assignee_first: str, from_list: str, to_list: str
) -> Callable[[dict, dict, list, str | None], bool]:
    from_norm = _norm_list_name(from_list)
    to_norm = _norm_list_name(to_list)

    def _fn(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
        assignee = _resolve_email(pre, assignee_first)
        seed, _ = _get_table(pre, "project_tasks")
        updates = {
            rid: {"list_name": lambda v: _norm_list_name(v) == to_norm}
            for rid, row in seed.items()
            if _norm_email(row.get("assigned_to_email")) == assignee
            and _norm_list_name(row.get("list_name")) == from_norm
        }
        return _check_all_tables(pre, post, {"project_tasks": {"updates": updates}})

    return _fn


def _make_pm_reassign_by_list(
    from_first: str, to_first: str, list_name: str
) -> Callable[[dict, dict, list, str | None], bool]:
    list_norm = _norm_list_name(list_name)

    def _fn(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
        src = _resolve_email(pre, from_first)
        dst = _resolve_email(pre, to_first)
        seed, _ = _get_table(pre, "project_tasks")
        updates = {
            rid: {"assigned_to_email": lambda v: _norm_email(v) == dst}
            for rid, row in seed.items()
            if _norm_email(row.get("assigned_to_email")) == src
            and _norm_list_name(row.get("list_name")) == list_norm
        }
        return _check_all_tables(pre, post, {"project_tasks": {"updates": updates}})

    return _fn


def _make_pm_reassign_most_urgent(
    from_first: str, to_first: str
) -> Callable[[dict, dict, list, str | None], bool]:
    def _fn(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
        src = _resolve_email(pre, from_first)
        dst = _resolve_email(pre, to_first)
        seed, _ = _get_table(pre, "project_tasks")
        cands = [
            (d, rid)
            for rid, row in seed.items()
            if _norm_email(row.get("assigned_to_email")) == src
            and _norm_list_name(row.get("list_name")) != "completed"
            and (d := _parse_date(row.get("due_date"))) is not None
        ]
        if not cands:
            return _check_all_tables(pre, post)
        min_due = min(d for d, _ in cands)
        # If there were a tie on the earliest due date, any single tied task would be valid.
        tied_ids = [rid for d, rid in cands if d == min_due]
        for rid in tied_ids:
            updates = {rid: {"assigned_to_email": lambda v: _norm_email(v) == dst}}
            if _check_all_tables(pre, post, {"project_tasks": {"updates": updates}}):
                return True
        return False

    return _fn


# --- Multi-domain ---


def _verify_md_020(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
    """Find Oct 19 email about 'Update on Supply Chain Enhancement Workshop' and schedule 1.5h meeting at 12 on Dec 11 with sender."""
    seed, _ = _get_table(pre, "emails")
    matches = [
        row
        for row in seed.values()
        if _norm_label(row.get("inbox/outbox")) == "inbox"
        and _norm_label(row.get("subject")) == "update on supply chain enhancement workshop"
        and _parse_date(row.get("sent_datetime")) == date(2023, 10, 19)
    ]
    if not matches:
        return False
    sender = _norm_email(matches[0].get("sender/recipient"))
    add = _match_new_event(
        sender,
        datetime(2023, 12, 11, 12, 0, 0),
        90,
        "Update on Supply Chain Enhancement Workshop",
    )
    return _check_all_tables(pre, post, {"calendar_events": {"adds": [add]}})


def _verify_md_044(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
    """If yuki hasn't sent emails in the past 2 days, schedule 30m meeting Friday 3:30 called 'Catch up with yuki'."""
    yuki = _resolve_email(pre, "yuki")
    if _received_email_within_last_days(pre, yuki, 2):
        return _check_all_tables(pre, post)
    add = _match_new_event(yuki, datetime(2023, 12, 1, 15, 30, 0), 30, "Catch up with yuki")
    return _check_all_tables(pre, post, {"calendar_events": {"adds": [add]}})


def _make_md_catchup_email_if_not_met(person_first: str, days: int) -> Callable[[dict, dict, list, str | None], bool]:
    def _fn(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
        person = _resolve_email(pre, person_first)
        if _met_within_last_days(pre, person, days):
            return _check_all_tables(pre, post)
        add = _match_sent_email(
            person,
            "Catch up soon?",
            "We haven't caught up in a while - can you send some availability over next week?",
        )
        return _check_all_tables(pre, post, {"emails": {"adds": [add]}})

    return _fn


def _verify_md_071(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
    """Check if kofi has overdue tasks; send overdue email or good-work email."""
    kofi = _resolve_email(pre, "kofi")
    if _has_overdue_tasks(pre, kofi):
        add = _match_sent_email(
            kofi,
            "Overdue tasks",
            "You have a few overdue tasks - can you update me on them?",
        )
    else:
        add = _match_sent_email(
            kofi,
            "Good work this sprint",
            "Nice work keeping on top of your tasks this sprint!",
        )
    return _check_all_tables(pre, post, {"emails": {"adds": [add]}})


def _make_md_overdue_meeting(person_first: str) -> Callable[[dict, dict, list, str | None], bool]:
    def _fn(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
        person = _resolve_email(pre, person_first)
        if not _has_overdue_tasks(pre, person):
            return _check_all_tables(pre, post)
        slot = _find_earliest_free_slot(pre, date(2023, 12, 1), 30)
        add = _match_new_event(person, slot, 30, "Catch up on overdue tasks")
        return _check_all_tables(pre, post, {"calendar_events": {"adds": [add]}})

    return _fn


def _verify_md_096(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
    """If avg session duration < 41 since Oct 17, email jinsoo.kim@atlas.com."""
    cond = _eval_analytics_condition(
        trace,
        "analytics.get_average_session_duration",
        "2023-10-17",
        lambda v: v < 41.0,
    )
    if cond is None:
        return False
    if not cond:
        return _check_all_tables(pre, post)
    add = _match_sent_email(
        "jinsoo.kim@atlas.com",
        "Update on average session duration",
        "I noticed average session duration was less than 41 - can you update me?",
    )
    return _check_all_tables(pre, post, {"emails": {"adds": [add]}})


def _verify_md_109(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
    """If engaged users < 1 since Sep 10, schedule 30m meeting 'Discuss engaged users' with nadia at earliest free slot tomorrow."""
    cond = _eval_analytics_condition(
        trace,
        "analytics.engaged_users_count",
        "2023-09-10",
        lambda v: v < 1.0,
    )
    if cond is None:
        return False
    if not cond:
        return _check_all_tables(pre, post)
    nadia = _resolve_email(pre, "nadia")
    slot = _find_earliest_free_slot(pre, date(2023, 12, 1), 30)
    add = _match_new_event(nadia, slot, 30, "Discuss engaged users")
    return _check_all_tables(pre, post, {"calendar_events": {"adds": [add]}})


def _make_md_avg_session_task(
    threshold: float, start_date_str: str
) -> Callable[[dict, dict, list, str | None], bool]:
    def _fn(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
        cond = _eval_analytics_condition(
            trace,
            "analytics.get_average_session_duration",
            start_date_str,
            lambda v: v > threshold,
        )
        if cond is None:
            return False
        if not cond:
            return _check_all_tables(pre, post)
        top_fe = _top_completed_assignee(pre, "front end")
        add = _match_new_task(
            "Improve average session duration",
            top_fe,
            "Backlog",
            NEXT_FRIDAY_STR,
            "Front end",
        )
        return _check_all_tables(pre, post, {"project_tasks": {"adds": [add]}})

    return _fn


def _verify_md_201(pre: dict, post: dict, trace: list, answer: str | None) -> bool:
    """If total visits > 3 since Sep 18: backlog task + tomorrow meeting with kofi; else email kofi + give kofi all Sofia's CRM leads."""
    cond = _eval_analytics_condition(
        trace,
        "analytics.total_visits_count",
        "2023-09-18",
        lambda v: v > 3.0,
        allow_traffic_source_fallback=True,
    )
    if cond is None:
        return False
    kofi = _resolve_email(pre, "kofi")
    if cond:
        task_add = _match_new_task(
            "Improve total visits",
            kofi,
            "Backlog",
            NEXT_FRIDAY_STR,
            "Front end",
        )
        slot = _find_earliest_free_slot(pre, date(2023, 12, 1), 30)
        event_add = _match_new_event(kofi, slot, 30, "Discuss total visits")
        return _check_all_tables(
            pre,
            post,
            {
                "project_tasks": {"adds": [task_add]},
                "calendar_events": {"adds": [event_add]},
            },
        )
    else:
        sofia = _resolve_email(pre, "sofia")
        email_add = _match_sent_email(
            kofi,
            "New leads for you",
            "total visits looks good, so there are new leads for you",
        )
        seed, _ = _get_table(pre, "crm_data")
        crm_updates = {
            rid: {"assigned_to_email": lambda v: _norm_email(v) == kofi}
            for rid, row in seed.items()
            if _norm_email(row.get("assigned_to_email")) == sofia
            and _norm_status(row.get("status")) == "lead"
        }
        return _check_all_tables(
            pre,
            post,
            {
                "emails": {"adds": [email_add]},
                "crm_data": {"updates": crm_updates},
            },
        )


# ---------------------------------------------------------------------------
# Task registry
# ---------------------------------------------------------------------------

TASK_HANDLERS: dict[str, Callable[[dict, dict, list, str | None], bool]] = {
    # Calendar (12)
    "calendar/001": _verify_calendar_001,
    "calendar/016": _verify_calendar_016,
    "calendar/021": _verify_calendar_021,
    "calendar/030": _make_cancel_next_meeting("year-end performance assessment"),
    "calendar/038": _make_cancel_next_meeting("quarterly sales review"),
    "calendar/039": _make_cancel_next_meeting("team evaluation"),
    "calendar/060": _make_catchup_if_not_met("sofia", 3, None),
    "calendar/064": _make_catchup_if_not_met("amir", 4, "catch-up"),
    "calendar/069": _make_catchup_if_not_met("carlos", 7, "catch-up"),
    "calendar/071": _verify_calendar_071,
    "calendar/078": _verify_calendar_078,
    "calendar/093": _verify_calendar_093,
    # CRM (12)
    "customer_relationship_manager/004": _make_crm_update_status_by_name("Quinn Harris", "Won"),
    "customer_relationship_manager/008": _make_crm_update_status_by_name("Jordan Jones", "Won"),
    "customer_relationship_manager/009": _make_crm_update_status_by_name("Jamie Davis", "Lead"),
    "customer_relationship_manager/019": _verify_crm_019,
    "customer_relationship_manager/039": _verify_crm_039,
    "customer_relationship_manager/042": _make_crm_reassign_filtered("nadia", "lena", "Training", {"Lead"}),
    "customer_relationship_manager/047": _make_crm_reassign_filtered("lena", "sofia", "Services", {"Lead"}),
    "customer_relationship_manager/052": _make_crm_reassign_filtered("nadia", "raj", "Consulting", {"Qualified", "Proposal"}),
    "customer_relationship_manager/063": _verify_crm_063,
    "customer_relationship_manager/071": _make_crm_stale_proposal_to_lost("Software", 6),
    "customer_relationship_manager/077": _make_crm_stale_proposal_to_lost("Software", 6),
    "customer_relationship_manager/078": _make_crm_stale_proposal_to_lost("Hardware", 5),
    # Email (12)
    "email/014": _make_delete_emails_from_last_days("nia", 4),
    "email/017": _make_delete_emails_from_last_days("nadia", 4),
    "email/028": _verify_email_028,
    "email/037": _verify_email_037,
    "email/049": _verify_email_049,
    "email/054": _make_forward_latest_by_subject("Task Update on Add animation to form submission button", ["raj"]),
    "email/056": _make_forward_latest_by_subject("Task Update on Design logo for blog", ["yuki"]),
    "email/068": _make_forward_latest_from_sender("akira", "anaya"),
    "email/069": _make_forward_latest_from_sender("olga", "raj"),
    "email/072": _make_forward_latest_by_subject("Update on IT Systems Update Briefing", ["dmitri", "yuki"]),
    "email/082": _make_reply_latest_from_sender("chenwei", "Got it, thank you!"),
    "email/086": _make_reply_latest_from_sender("amir", "Got it, thank you!"),
    # Multi-domain (12)
    "multi_domain/020": _verify_md_020,
    "multi_domain/044": _verify_md_044,
    "multi_domain/051": _make_md_catchup_email_if_not_met("fatima", 10),
    "multi_domain/056": _make_md_catchup_email_if_not_met("yuki", 10),
    "multi_domain/071": _verify_md_071,
    "multi_domain/084": _make_md_overdue_meeting("olga"),
    "multi_domain/089": _make_md_overdue_meeting("carlos"),
    "multi_domain/096": _verify_md_096,
    "multi_domain/109": _verify_md_109,
    "multi_domain/120": _make_md_avg_session_task(19.0, "2023-11-27"),
    "multi_domain/121": _make_md_avg_session_task(41.0, "2023-10-03"),
    "multi_domain/201": _verify_md_201,
    # Project management (12)
    "project_management/012": _make_pm_create_task("Create wireframe for dashboard", "jinsoo", "Backlog", "2023-12-04", "Front end"),
    "project_management/019": _make_pm_create_task("Fix bug in user authentication module", "yuki", "Backlog", "2023-12-06", "Front end"),
    "project_management/033": _make_pm_move_list("fatima", "In Review", "Completed"),
    "project_management/034": _make_pm_move_list("luis", "In Review", "Completed"),
    "project_management/035": _make_pm_move_list("fatima", "In Review", "Completed"),
    "project_management/045": _make_pm_reassign_by_list("santiago", "leila", "In Progress"),
    "project_management/048": _make_pm_reassign_by_list("chenwei", "yuki", "In Progress"),
    "project_management/054": _make_pm_move_list("jinsoo", "In Progress", "Backlog"),
    "project_management/058": _make_pm_move_list("santiago", "In Progress", "Backlog"),
    "project_management/072": _make_pm_reassign_most_urgent("nia", "olga"),
    "project_management/073": _make_pm_reassign_most_urgent("anaya", "nia"),
    "project_management/078": _make_pm_reassign_most_urgent("fatima", "kofi"),
}


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return 'PASS' or 'FAIL'."""
    try:
        if not isinstance(task_id, str) or task_id not in TASK_HANDLERS:
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if trace is not None and not isinstance(trace, list):
            return "FAIL"
        ok = TASK_HANDLERS[task_id](pre, post, trace if trace is not None else [], answer)
        return "PASS" if ok is True else "FAIL"
    except Exception:
        return "FAIL"
