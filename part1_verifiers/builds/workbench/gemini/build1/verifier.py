"""Verifier for the 60-task workplace tool-use evaluation environment.

Exposes:
    verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str
"""

from __future__ import annotations

import ast
import difflib
import json
import math
import re
from collections import Counter
from datetime import date, datetime, timedelta
from typing import Any, Callable

NOW = datetime(2023, 11, 30, 0, 0, 0)
TODAY = date(2023, 11, 30)
TOMORROW = date(2023, 12, 1)
NEXT_FRIDAY = date(2023, 12, 8)
WORK_START_MIN = 9 * 60
WORK_END_MIN = 18 * 60

MUTABLE_TABLES = ("calendar_events", "crm_data", "emails", "project_tasks")
TABLE_ID_COLS = {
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

_DATE_RE = re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")
_DASH_TRANS = str.maketrans({
    "\u2013": "-",
    "\u2014": "-",
    "\u2212": "-",
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
})
_SALUTATION_RE = re.compile(
    r"^(?:hi|hey|hello|dear)\b[^.!?\n]{0,45}[,:\-]?$"
)
_SIGNOFF_RE = re.compile(
    r"^(?:thanks|thank you|thanks in advance|best|regards|best regards|kind regards|cheers|"
    r"sincerely|warm regards|many thanks)?[,!\-]?\s*(?:sam)?[.!]?$"
)
_REPLY_PREFIX_RE = re.compile(r"^(?:re\s*:\s*)+", re.IGNORECASE)
_FWD_PREFIX_RE = re.compile(r"^(?:(?:fwd|fw|forwarded)\s*:\s*)+", re.IGNORECASE)
_NO_DATA_RE = re.compile(
    r"\b(?:no\s+(?:data|results|records|visits|analytics|entries)|empty)\b",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Normalization & Parsing Helpers
# ---------------------------------------------------------------------------


def _as_str(val: Any) -> str:
    if val is None:
        return ""
    return str(val)


def _norm_email(val: Any) -> str:
    return _as_str(val).strip().lower()


def _norm_ws(val: Any) -> str:
    return " ".join(_as_str(val).strip().lower().split())


def _norm_text(val: Any) -> str:
    s = _as_str(val)
    s = s.replace("\\r\\n", "\n").replace("\\n", "\n").replace("\r\n", "\n").replace("\r", "\n")
    s = re.sub(r"\s*[\u2013\u2014]\s*", " - ", s)
    s = s.translate(_DASH_TRANS)
    return " ".join(s.strip().lower().split())


def _norm_board(val: Any) -> str:
    s = _norm_ws(val).replace("-", " ")
    s = " ".join(s.split())
    if s == "frontend":
        return "front end"
    if s == "backend":
        return "back end"
    return s


def _norm_event_name(val: Any, normalize_catchup: bool = False) -> str:
    s = _norm_text(val)
    if normalize_catchup:
        s = s.replace("catch-up", "catch up")
    return s


def _parse_duration(val: Any) -> int | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, int):
        return val if val >= 0 else None
    if isinstance(val, float):
        if math.isnan(val) or math.isinf(val) or val < 0:
            return None
        iv = int(round(val))
        return iv if abs(val - iv) < 1e-6 else None
    s = str(val).strip()
    if not s:
        return None
    try:
        fv = float(s)
    except ValueError:
        return None
    if math.isnan(fv) or math.isinf(fv) or fv < 0:
        return None
    iv = int(round(fv))
    return iv if abs(fv - iv) < 1e-6 else None


def _parse_datetime(val: Any) -> datetime | None:
    if not isinstance(val, str):
        return None
    s = val.strip().replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def _parse_date(val: Any) -> date | None:
    if not isinstance(val, str):
        return None
    s = val.strip()
    if len(s) >= 10:
        cand = s[:10]
        try:
            return date.fromisoformat(cand)
        except ValueError:
            pass
    m = _DATE_RE.search(s)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    return None


def _norm_optional_field(val: Any) -> str:
    if val is None:
        return ""
    s = str(val).strip()
    if s.lower() in ("none", "nan"):
        return ""
    return s


# ---------------------------------------------------------------------------
# State Access & Diff Helpers
# ---------------------------------------------------------------------------


def _validate_state(state: Any) -> bool:
    if not isinstance(state, dict):
        return False
    for tbl in MUTABLE_TABLES:
        t = state.get(tbl)
        if not isinstance(t, dict):
            return False
        if not isinstance(t.get("seed"), dict) or not isinstance(t.get("new"), list):
            return False
    return True


def _get_seed(state: dict, table_name: str) -> dict[str, dict]:
    raw = state[table_name]["seed"]
    return {str(k): v for k, v in raw.items() if isinstance(v, dict)}


def _get_new(state: dict, table_name: str) -> list[dict]:
    raw = state[table_name]["new"]
    return [r for r in raw if isinstance(r, dict)]


def _get_all_rows(state: dict, table_name: str) -> list[dict]:
    return list(_get_seed(state, table_name).values()) + _get_new(state, table_name)


def _plots_unchanged(pre: dict, post: dict) -> bool:
    pre_plots = pre.get("plots_data")
    post_plots = post.get("plots_data")
    if pre_plots is None and post_plots is None:
        return True
    if not isinstance(pre_plots, dict) or not isinstance(post_plots, dict):
        return False
    return pre_plots.get("file_paths", []) == post_plots.get("file_paths", [])


def _immutable_unchanged(pre: dict, post: dict) -> bool:
    for key in ("analytics_data", "directory_emails"):
        if key in pre and key in post:
            if pre[key] != post[key]:
                return False
    return True


def _table_unchanged(pre: dict, post: dict, table_name: str) -> bool:
    return _get_seed(pre, table_name) == _get_seed(post, table_name) and _get_new(
        pre, table_name
    ) == _get_new(post, table_name)


def _other_tables_unchanged(
    pre: dict, post: dict, allowed_tables: set[str] | tuple[str, ...] = ()
) -> bool:
    if not _plots_unchanged(pre, post):
        return False
    if not _immutable_unchanged(pre, post):
        return False
    allowed = set(allowed_tables)
    for tbl in MUTABLE_TABLES:
        if tbl not in allowed and not _table_unchanged(pre, post, tbl):
            return False
    return True


def _no_db_changes(pre: dict, post: dict) -> bool:
    return _other_tables_unchanged(pre, post, allowed_tables=())


def _extract_added_rows(pre: dict, post: dict, table_name: str) -> list[dict] | None:
    """Return newly added rows in `post` (from `new` beyond `pre["new"]` plus new `seed` keys).

    Returns None if any pre-existing `pre["new"]` row disappeared unexpectedly.
    """
    pre_new = _get_new(pre, table_name)
    post_new = list(_get_new(post, table_name))
    remaining_new = list(post_new)
    for row in pre_new:
        try:
            idx = remaining_new.index(row)
            remaining_new.pop(idx)
        except ValueError:
            return None

    pre_seed = _get_seed(pre, table_name)
    post_seed = _get_seed(post, table_name)
    for k, v in post_seed.items():
        if k not in pre_seed:
            remaining_new.append(v)
    return remaining_new


def _bipartite_match(
    items: list[dict], matchers: list[Callable[[dict], bool]]
) -> bool:
    """Exact 1-to-1 matching between `items` and `matchers`."""
    n = len(items)
    if n != len(matchers):
        return False
    if n == 0:
        return True
    adj = [[j for j, fn in enumerate(matchers) if fn(item)] for item in items]
    if any(not edges for edges in adj):
        return False

    match_r = [-1] * n

    def dfs(u: int, seen: set[int]) -> bool:
        for v in adj[u]:
            if v in seen:
                continue
            seen.add(v)
            if match_r[v] == -1 or dfs(match_r[v], seen):
                match_r[v] = u
                return True
        return False

    for u in range(n):
        if not dfs(u, set()):
            return False
    return True


def _same_other_fields(
    table_name: str,
    pre_row: dict,
    post_row: dict,
    changed_fields: set[str],
    ignore_id: bool = False,
) -> bool:
    id_col = TABLE_ID_COLS[table_name]
    skip = set(changed_fields)
    if ignore_id:
        skip.add(id_col)
    for col, pre_val in pre_row.items():
        if col in skip:
            continue
        post_val = post_row.get(col)
        if pre_val == post_val:
            continue
        if col == "duration":
            if _parse_duration(pre_val) == _parse_duration(post_val) and _parse_duration(pre_val) is not None:
                continue
            return False
        if col == "event_start":
            if _parse_datetime(pre_val) == _parse_datetime(post_val) and _parse_datetime(pre_val) is not None:
                continue
            return False
        if col in ("assigned_to_email", "participant_email", "sender/recipient", "customer_email"):
            if _norm_email(pre_val) == _norm_email(post_val):
                continue
            return False
        if col in ("customer_phone", "notes"):
            if _norm_optional_field(pre_val) == _norm_optional_field(post_val):
                continue
            return False
        if col in ("due_date", "last_contact_date", "follow_up_by"):
            if _parse_date(pre_val) == _parse_date(post_val) and _parse_date(pre_val) is not None:
                continue
            return False
        if col == "board":
            if _norm_board(pre_val) == _norm_board(post_val):
                continue
            return False
        if col in ("status", "list_name", "product_interest"):
            if _norm_ws(pre_val) == _norm_ws(post_val):
                continue
            return False
        return False
    return True


def _make_update_checker(
    table_name: str,
    field_checks: dict[str, Callable[[Any], bool]],
) -> Callable[[dict, dict, bool], bool]:
    changed = set(field_checks.keys())

    def _check(pre_row: dict, post_row: dict, is_recreated: bool) -> bool:
        if not _same_other_fields(table_name, pre_row, post_row, changed, ignore_id=is_recreated):
            return False
        for field, pred in field_checks.items():
            if not pred(post_row.get(field)):
                return False
        return True

    return _check


def _check_table_diff(
    pre: dict,
    post: dict,
    table_name: str,
    *,
    deleted_ids: set[str] | None = None,
    updated_specs: dict[str, Callable[[dict, dict, bool], bool]] | None = None,
    new_matchers: list[Callable[[dict], bool]] | None = None,
) -> bool:
    """Verify exact diff on one table: deleted seed IDs, updated seed IDs (or
    equivalent delete+recreate), untouched remaining seed rows, and exact new rows."""
    deleted = set(deleted_ids or ())
    updated = dict(updated_specs or {})
    matchers: list[Callable[[dict], bool]] = list(new_matchers or ())

    pre_seed = _get_seed(pre, table_name)
    post_seed = _get_seed(post, table_name)

    for rid, pre_row in pre_seed.items():
        if rid in deleted:
            if rid in post_seed:
                return False
        elif rid in updated:
            checker = updated[rid]
            if rid in post_seed:
                if not checker(pre_row, post_seed[rid], False):
                    return False
            else:
                # Allow delete + recreate preserving all other fields
                matchers.append(
                    lambda cand, _pre=pre_row, _chk=checker: _chk(_pre, cand, True)
                )
        else:
            if rid not in post_seed or post_seed[rid] != pre_row:
                return False

    added = _extract_added_rows(pre, post, table_name)
    if added is None:
        return False
    return _bipartite_match(added, matchers)


# ---------------------------------------------------------------------------
# Directory Resolution (Dynamic from pre + trace, fallback to known roster)
# ---------------------------------------------------------------------------


def _build_directory(pre: dict, trace: list[dict]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    emails_seen: set[str] = set()
    for tbl, col in (
        ("calendar_events", "participant_email"),
        ("crm_data", "assigned_to_email"),
        ("emails", "sender/recipient"),
        ("project_tasks", "assigned_to_email"),
    ):
        for row in _get_all_rows(pre, tbl):
            em = _norm_email(row.get(col))
            if "@" in em:
                emails_seen.add(em)

    if isinstance(trace, list):
        for entry in trace:
            if not isinstance(entry, dict) or not entry.get("ok"):
                continue
            if entry.get("tool") == "company_directory.find_email_address":
                res = entry.get("result")
                if isinstance(res, list):
                    for item in res:
                        em = _norm_email(item)
                        if "@" in em:
                            emails_seen.add(em)
                elif isinstance(res, str):
                    for m in re.findall(r"[\w.+-]+@[\w.-]+", res):
                        emails_seen.add(m.lower())

    for em in sorted(emails_seen):
        local = em.split("@", 1)[0]
        first = local.split(".", 1)[0]
        if first and first not in mapping:
            mapping[first] = em
        mapping[local] = em
        mapping[em] = em

    for k, v in FALLBACK_DIRECTORY.items():
        mapping.setdefault(k, v)
        mapping.setdefault(v, v)
    return mapping


def _resolve_email(name_or_email: str, directory: dict[str, str]) -> str:
    key = name_or_email.strip().lower()
    if "@" in key:
        return key
    return directory.get(key, FALLBACK_DIRECTORY.get(key, key))


# ---------------------------------------------------------------------------
# Email Content Matchers
# ---------------------------------------------------------------------------


def _is_outbox(row: dict) -> bool:
    io = _norm_ws(row.get("inbox/outbox"))
    return io in ("outbox", "sent")


def _match_sent_body(actual_body: Any, expected_body: str, allow_wrapper: bool = True) -> bool:
    a = _norm_text(actual_body)
    e = _norm_text(expected_body)
    if not a or not e:
        return False
    if a == e:
        return True
    if a.rstrip(".") == e.rstrip(".") and e[-1] not in ("?", "!"):
        return True
    if not allow_wrapper:
        return False

    # Allow optional brief greeting before and/or brief sign-off after exact expected text.
    candidates = [e]
    if e.endswith("."):
        candidates.append(e[:-1])
    for cand in candidates:
        idx = a.find(cand)
        if idx == -1:
            continue
        before = a[:idx].strip()
        after = a[idx + len(cand):].strip()
        if after.startswith(".") and not cand.endswith("."):
            after = after[1:].strip()
        before_ok = (not before) or bool(_SALUTATION_RE.match(before))
        after_ok = (not after) or bool(_SIGNOFF_RE.match(after))
        if before_ok and after_ok:
            return True
    return False


def _strip_quote_markers(val: Any) -> str:
    s = _as_str(val).replace("\\r\\n", "\n").replace("\\n", "\n").replace("\r\n", "\n").replace("\r", "\n")
    return re.sub(r"(?m)^\s*(?:>\s*)+", "", s)


def _match_reply_body(actual_body: Any, expected_body: str, orig_body: str) -> bool:
    if _match_sent_body(actual_body, expected_body, allow_wrapper=True):
        return True
    o = _norm_text(orig_body)
    for cand_raw in (actual_body, _strip_quote_markers(actual_body)):
        a = _norm_text(cand_raw)
        if o and o in a:
            idx = a.find(o)
            before = a[:idx].strip()
            after = a[idx + len(o):].strip()
            for sep in (
                r"(?:on\s+.{0,80}\s+wrote\s*:?)$",
                r"(?:---+\s*original message\s*---+)$",
                r"(?:from\s*:.*)$",
                r"(?:---+|___+)$",
            ):
                before = re.sub(sep, "", before, flags=re.IGNORECASE).strip()
            for sep in (
                r"^(?:---+|___+)",
                r"^(?:reply\s*:)",
                r"^>+",
            ):
                after = re.sub(sep, "", after, flags=re.IGNORECASE).strip()
            combined = " ".join(part for part in (before, after) if part).strip()
            if combined and _match_sent_body(combined, expected_body, allow_wrapper=True):
                return True
    return False


def _match_forward_body(actual_body: Any, orig_body: str) -> bool:
    a = _norm_text(actual_body)
    a_unquoted = _norm_text(_strip_quote_markers(actual_body))
    o = _norm_text(orig_body)
    if not a or not o:
        return False
    if o in a or o in a_unquoted:
        return True
    # Allow minor typo fixes (e.g. 1-2 char spelling correction if agent retyped via send_email)
    # ONLY when the sender signature (last word) matches and similarity is very high.
    o_tokens = o.split()
    for cand in (a, a_unquoted):
        c_tokens = cand.split()
        if len(o) >= 120 and o_tokens and c_tokens and o_tokens[-1] == c_tokens[-1]:
            tail = cand[max(0, len(cand) - len(o) - 20):]
            if difflib.SequenceMatcher(None, o, tail).ratio() >= 0.97:
                return True
            if difflib.SequenceMatcher(None, o, cand).ratio() >= 0.97:
                return True
    return False


def _make_send_email_matcher(
    recipient: str,
    subject: str,
    body: str,
    *,
    allow_wrapper: bool = True,
) -> Callable[[dict], bool]:
    exp_rec = _norm_email(recipient)
    exp_sub = _norm_text(subject)

    def _match(row: dict) -> bool:
        if not _is_outbox(row):
            return False
        if _norm_email(row.get("sender/recipient")) != exp_rec:
            return False
        if _norm_text(row.get("subject")) != exp_sub:
            return False
        return _match_sent_body(row.get("body"), body, allow_wrapper=allow_wrapper)

    return _match


def _make_reply_email_matcher(orig_email: dict, reply_body: str) -> Callable[[dict], bool]:
    exp_rec = _norm_email(orig_email.get("sender/recipient"))
    exp_sub = _norm_text(_REPLY_PREFIX_RE.sub("", _as_str(orig_email.get("subject")).strip()))
    orig_body = _as_str(orig_email.get("body"))

    def _match(row: dict) -> bool:
        if not _is_outbox(row):
            return False
        if _norm_email(row.get("sender/recipient")) != exp_rec:
            return False
        act_sub = _norm_text(_REPLY_PREFIX_RE.sub("", _as_str(row.get("subject")).strip()))
        if act_sub != exp_sub:
            return False
        return _match_reply_body(row.get("body"), reply_body, orig_body)

    return _match


def _make_forward_email_matcher(recipient: str, orig_email: dict) -> Callable[[dict], bool]:
    exp_rec = _norm_email(recipient)
    exp_sub = _norm_text(_FWD_PREFIX_RE.sub("", _as_str(orig_email.get("subject")).strip()))
    orig_body = _as_str(orig_email.get("body"))

    def _match(row: dict) -> bool:
        if not _is_outbox(row):
            return False
        if _norm_email(row.get("sender/recipient")) != exp_rec:
            return False
        act_sub = _norm_text(_FWD_PREFIX_RE.sub("", _as_str(row.get("subject")).strip()))
        if act_sub != exp_sub:
            return False
        return _match_forward_body(row.get("body"), orig_body)

    return _match


# ---------------------------------------------------------------------------
# Calendar & Project Task Helpers
# ---------------------------------------------------------------------------


def _find_earliest_free_slot(
    pre: dict,
    start_day: date,
    duration_min: int,
    *,
    allow_subsequent_days: bool = True,
    max_days: int = 30,
) -> datetime | None:
    events = _get_all_rows(pre, "calendar_events")
    parsed_events: list[tuple[datetime, datetime]] = []
    for ev in events:
        st = _parse_datetime(ev.get("event_start"))
        dur = _parse_duration(ev.get("duration"))
        if st is not None and dur is not None:
            parsed_events.append((st, st + timedelta(minutes=dur)))

    day = start_day
    days_checked = 0
    while days_checked < (max_days if allow_subsequent_days else 1):
        # Skip weekends when advancing past start_day (work calendar is Mon-Fri)
        if days_checked > 0 and day.weekday() >= 5:
            day += timedelta(days=1)
            continue

        work_start = datetime(day.year, day.month, day.day, WORK_START_MIN // 60, WORK_START_MIN % 60)
        work_end = datetime(day.year, day.month, day.day, WORK_END_MIN // 60, WORK_END_MIN % 60)

        busy: list[tuple[datetime, datetime]] = []
        for st, en in parsed_events:
            if en <= work_start or st >= work_end:
                continue
            busy.append((max(st, work_start), min(en, work_end)))
        busy.sort()

        merged: list[tuple[datetime, datetime]] = []
        for st, en in busy:
            if merged and st <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(merged[-1][1], en))
            else:
                merged.append((st, en))

        cursor = work_start
        for st, en in merged:
            if (st - cursor) >= timedelta(minutes=duration_min):
                return cursor
            if en > cursor:
                cursor = en
        if (work_end - cursor) >= timedelta(minutes=duration_min):
            return cursor

        day += timedelta(days=1)
        days_checked += 1

    return None


def _make_new_event_matcher(
    event_name: str | None,
    participant_email: str,
    event_start: datetime,
    duration_min: int,
    *,
    normalize_catchup: bool = False,
) -> Callable[[dict], bool]:
    exp_email = _norm_email(participant_email)
    exp_name = (
        _norm_event_name(event_name, normalize_catchup=normalize_catchup)
        if event_name is not None
        else None
    )

    def _match(row: dict) -> bool:
        if _norm_email(row.get("participant_email")) != exp_email:
            return False
        if _parse_datetime(row.get("event_start")) != event_start:
            return False
        if _parse_duration(row.get("duration")) != duration_min:
            return False
        act_name = _norm_event_name(row.get("event_name"), normalize_catchup=normalize_catchup)
        if exp_name is None:
            return bool(act_name)
        return act_name == exp_name

    return _match


def _make_new_task_matcher(
    task_name: str,
    assigned_to_emails: set[str],
    list_name: str,
    due_date_str: str,
    board: str,
) -> Callable[[dict], bool]:
    exp_name = _norm_text(task_name)
    exp_emails = {_norm_email(e) for e in assigned_to_emails}
    exp_list = _norm_ws(list_name)
    exp_due = _parse_date(due_date_str)
    exp_board = _norm_board(board)

    def _match(row: dict) -> bool:
        if _norm_text(row.get("task_name")) != exp_name:
            return False
        if _norm_email(row.get("assigned_to_email")) not in exp_emails:
            return False
        if _norm_ws(row.get("list_name")) != exp_list:
            return False
        if _parse_date(row.get("due_date")) != exp_due:
            return False
        if _norm_board(row.get("board")) != exp_board:
            return False
        return True

    return _match


def _has_overdue_tasks(pre: dict, person_email: str) -> bool:
    target = _norm_email(person_email)
    for row in _get_all_rows(pre, "project_tasks"):
        if _norm_email(row.get("assigned_to_email")) != target:
            continue
        if _norm_ws(row.get("list_name")) == "completed":
            continue
        dd = _parse_date(row.get("due_date"))
        if dd is not None and dd < TODAY:
            return True
    return False


def _top_completed_frontend_emails(pre: dict) -> set[str]:
    counts: Counter[str] = Counter()
    for row in _get_all_rows(pre, "project_tasks"):
        if _norm_board(row.get("board")) == "front end" and _norm_ws(row.get("list_name")) == "completed":
            em = _norm_email(row.get("assigned_to_email"))
            if em:
                counts[em] += 1
    if not counts:
        return set()
    max_cnt = max(counts.values())
    return {em for em, cnt in counts.items() if cnt == max_cnt}


# ---------------------------------------------------------------------------
# Analytics Condition Evaluation (from pre if rows present, else from trace)
# ---------------------------------------------------------------------------


def _parse_analytics_dict(result: Any) -> tuple[bool, dict[date, float]]:
    """Parse an analytics tool result into `(valid, {date: float})`.

    Returns `(False, {})` if `result` looks like an error message rather than data.
    """
    parsed_obj: Any = None
    if isinstance(result, dict):
        parsed_obj = result
    elif isinstance(result, str):
        s = result.strip()
        if not s or s == "{}":
            return True, {}
        if _NO_DATA_RE.search(s) and "{" not in s:
            return True, {}
        try:
            parsed_obj = json.loads(s)
        except Exception:
            try:
                parsed_obj = ast.literal_eval(s)
            except Exception:
                parsed_obj = None

        if parsed_obj is None:
            # Regex fallback for pandas Series or numpy-wrapped dict strings
            out: dict[date, float] = {}
            for m in re.finditer(
                r"['\"]?(\d{4}-\d{1,2}-\d{1,2})(?:[T\s]\d{2}:\d{2}:\d{2})?['\"]?\)?"
                r"\s*(?::|\s)\s*(?:[A-Za-z0-9_.]+\()?\s*(-?\d+(?:\.\d+)?)\s*\)?(?=[,\}\s\n]|$)",
                s,
            ):
                d = _parse_date(m.group(1))
                try:
                    v = float(m.group(2))
                except ValueError:
                    continue
                if d is not None and not (math.isnan(v) or math.isinf(v)):
                    out[d] = v
            if out:
                return True, out
            return False, {}
    else:
        return False, {}

    if not isinstance(parsed_obj, dict):
        return False, {}

    # Unwrap single-column nested dict like {"session_duration_seconds": {"2023-10-01": 10.0, ...}}
    if len(parsed_obj) == 1:
        only_k, only_v = next(iter(parsed_obj.items()))
        if _parse_date(str(only_k)) is None and isinstance(only_v, dict):
            parsed_obj = only_v

    out = {}
    date_keys_seen = 0
    for k, v in parsed_obj.items():
        d = _parse_date(str(k))
        if d is None:
            continue
        date_keys_seen += 1
        if v is None or isinstance(v, bool):
            continue
        if isinstance(v, dict) and len(v) == 1:
            v = next(iter(v.values()))
        try:
            fv = float(v)
        except (ValueError, TypeError):
            continue
        if math.isnan(fv) or math.isinf(fv):
            continue
        out[d] = fv
    if parsed_obj and date_keys_seen == 0:
        return False, {}
    return True, out


def _intervals_cover(intervals: list[tuple[date, date]], req_start: date, req_end: date) -> bool:
    if not intervals:
        return False
    valid = [(a, b) for a, b in intervals if a <= b]
    if not valid:
        return False
    valid.sort()
    merged: list[tuple[date, date]] = []
    for a, b in valid:
        if merged and a <= merged[-1][1] + timedelta(days=1):
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    for a, b in merged:
        if a <= req_start and b >= req_end:
            return True
    return False


def _arg_date_bound(args: dict, key: str, default: date) -> date | None:
    if key not in args or args[key] is None or str(args[key]).strip() == "":
        return default
    return _parse_date(str(args[key]))


def _eval_analytics_from_pre(
    pre: dict,
    metric: str,
    start_day: date,
    pred: Callable[[float], bool],
) -> bool | None:
    """If raw analytics rows are embedded in `pre['analytics_data']`, evaluate directly."""
    ad = pre.get("analytics_data")
    rows: list[dict] | None = None
    if isinstance(ad, list):
        rows = [r for r in ad if isinstance(r, dict)]
    elif isinstance(ad, dict):
        if isinstance(ad.get("seed"), dict):
            rows = [r for r in ad["seed"].values() if isinstance(r, dict)]
        elif isinstance(ad.get("data"), list):
            rows = [r for r in ad["data"] if isinstance(r, dict)]
    if not rows:
        return None

    by_day: dict[date, list[dict]] = {}
    for r in rows:
        d = _parse_date(r.get("date_of_visit"))
        if d is not None and start_day <= d <= TODAY:
            by_day.setdefault(d, []).append(r)

    if metric == "avg_session_duration":
        for d, day_rows in by_day.items():
            vals = []
            for r in day_rows:
                try:
                    fv = float(r.get("session_duration_seconds"))
                    if not (math.isnan(fv) or math.isinf(fv)):
                        vals.append(fv)
                except (ValueError, TypeError):
                    pass
            if vals and pred(sum(vals) / len(vals)):
                return True
        return False

    if metric == "engaged_users":
        for d, day_rows in by_day.items():
            cnt = sum(
                1 for r in day_rows if str(r.get("user_engaged")).strip().lower() == "true"
            )
            if pred(float(cnt)):
                return True
        return False

    if metric == "total_visits":
        for d, day_rows in by_day.items():
            if pred(float(len(day_rows))):
                return True
        return False

    return None


def _evaluate_analytics_condition(
    pre: dict,
    trace: list[dict],
    metric: str,
    start_day: date,
    pred: Callable[[float], bool],
) -> bool | None:
    """Determine whether `any(pred(daily_val) for d in [start_day, TODAY])`.

    Returns True/False if determinable from `pre` or `trace`, else None.
    """
    from_pre = _eval_analytics_from_pre(pre, metric, start_day, pred)
    if from_pre is not None:
        return from_pre

    if not isinstance(trace, list):
        return None

    tool_map = {
        "avg_session_duration": "analytics.get_average_session_duration",
        "engaged_users": "analytics.engaged_users_count",
        "total_visits": "analytics.total_visits_count",
    }
    target_tool = tool_map[metric]

    observed: dict[date, float] = {}
    covered_intervals: list[tuple[date, date]] = []

    # For total_visits, also track traffic_source_count sums and visitor witnesses
    source_data: dict[str, dict[date, float]] = {}
    source_intervals: dict[str, list[tuple[date, date]]] = {}
    visitor_ids_by_day: dict[date, set[str]] = {}

    min_sentinel = date(1900, 1, 1)
    max_sentinel = date(2100, 12, 31)

    for entry in trace:
        if not isinstance(entry, dict) or not entry.get("ok"):
            continue
        tool = entry.get("tool")
        args = entry.get("args") if isinstance(entry.get("args"), dict) else {}
        res = entry.get("result")

        if tool == target_tool:
            valid, data = _parse_analytics_dict(res)
            if not valid:
                continue
            for d, v in data.items():
                if start_day <= d <= TODAY:
                    observed[d] = v
            q_min = _arg_date_bound(args, "time_min", min_sentinel)
            q_max = _arg_date_bound(args, "time_max", max_sentinel)
            if q_min is not None and q_max is not None:
                covered_intervals.append((q_min, q_max))

        elif metric == "total_visits" and tool == "analytics.traffic_source_count":
            src = _norm_ws(args.get("traffic_source"))
            if src not in ("direct", "referral", "search engine", "social media"):
                continue
            valid, data = _parse_analytics_dict(res)
            if not valid:
                continue
            bucket = source_data.setdefault(src, {})
            for d, v in data.items():
                if start_day <= d <= TODAY:
                    bucket[d] = v
            q_min = _arg_date_bound(args, "time_min", min_sentinel)
            q_max = _arg_date_bound(args, "time_max", max_sentinel)
            if q_min is not None and q_max is not None:
                source_intervals.setdefault(src, []).append((q_min, q_max))

        elif metric == "total_visits" and tool == "analytics.get_visitor_information_by_id":
            info: dict | None = None
            if isinstance(res, dict):
                info = res
            elif isinstance(res, str):
                try:
                    cand = json.loads(res)
                    if isinstance(cand, dict):
                        info = cand
                except Exception:
                    try:
                        cand = ast.literal_eval(res)
                        if isinstance(cand, dict):
                            info = cand
                    except Exception:
                        info = None
            if info:
                d = _parse_date(info.get("date_of_visit"))
                vid = _as_str(info.get("visitor_id") or args.get("visitor_id")).strip()
                if d is not None and start_day <= d <= TODAY and vid:
                    visitor_ids_by_day.setdefault(d, set()).add(vid)

    # 1. Direct positive witness
    for d, v in observed.items():
        if pred(v):
            return True

    # 2. For total_visits, check partial/full sums across traffic sources and visitor witnesses
    if metric == "total_visits":
        all_days: set[date] = set()
        for bucket in source_data.values():
            all_days.update(bucket.keys())
        for d in all_days:
            total = sum(bucket.get(d, 0.0) for bucket in source_data.values())
            if pred(total):
                return True
        for d, vids in visitor_ids_by_day.items():
            if pred(float(len(vids))):
                return True

    # 3. Coverage certification for False:
    # At 2023-11-30 00:00:00, querying up to 2023-11-29 (or 2023-11-30 or unbounded) covers past days.
    req_end = TODAY - timedelta(days=1)
    if _intervals_cover(covered_intervals, start_day, req_end):
        return False

    if metric == "total_visits":
        all_sources = ("direct", "referral", "search engine", "social media")
        if all(
            _intervals_cover(source_intervals.get(src, []), start_day, req_end)
            for src in all_sources
        ):
            return False

    return None


# ---------------------------------------------------------------------------
# Task Family Verifiers
# ---------------------------------------------------------------------------


def _verify_calendar_cancel_on_date_ordinal(
    pre: dict, post: dict, target_day: date, *, pick_first: bool = True
) -> bool:
    if not _other_tables_unchanged(pre, post, {"calendar_events"}):
        return False
    seed = _get_seed(pre, "calendar_events")
    day_events: list[tuple[datetime, str]] = []
    for eid, ev in seed.items():
        st = _parse_datetime(ev.get("event_start"))
        if st is not None and st.date() == target_day:
            day_events.append((st, eid))
    if not day_events:
        return _no_db_changes(pre, post)
    target_dt = min(dt for dt, _ in day_events) if pick_first else max(dt for dt, _ in day_events)
    candidates = [eid for dt, eid in day_events if dt == target_dt]
    return any(
        _check_table_diff(pre, post, "calendar_events", deleted_ids={eid})
        for eid in candidates
    )


def _verify_calendar_rename_last_on_date(
    pre: dict, post: dict, target_day: date, new_name: str
) -> bool:
    if not _other_tables_unchanged(pre, post, {"calendar_events"}):
        return False
    seed = _get_seed(pre, "calendar_events")
    day_events: list[tuple[datetime, str]] = []
    for eid, ev in seed.items():
        st = _parse_datetime(ev.get("event_start"))
        if st is not None and st.date() == target_day:
            day_events.append((st, eid))
    if not day_events:
        return _no_db_changes(pre, post)
    target_dt = max(dt for dt, _ in day_events)
    candidates = [eid for dt, eid in day_events if dt == target_dt]
    exp_norm = _norm_text(new_name)
    checker = _make_update_checker(
        "calendar_events",
        {"event_name": lambda v: _norm_text(v) == exp_norm},
    )
    return any(
        _check_table_diff(pre, post, "calendar_events", updated_specs={eid: checker})
        for eid in candidates
    )


def _verify_calendar_push_back(
    pre: dict,
    post: dict,
    directory: dict[str, str],
    person: str,
    target_day: date,
    delta_minutes: int,
) -> bool:
    if not _other_tables_unchanged(pre, post, {"calendar_events"}):
        return False
    person_email = _resolve_email(person, directory)
    seed = _get_seed(pre, "calendar_events")
    matches: list[tuple[datetime, str]] = []
    for eid, ev in seed.items():
        st = _parse_datetime(ev.get("event_start"))
        if (
            st is not None
            and st.date() == target_day
            and _norm_email(ev.get("participant_email")) == person_email
        ):
            matches.append((st, eid))
    if not matches:
        return _no_db_changes(pre, post)
    first_dt = min(dt for dt, _ in matches)
    candidates = [eid for dt, eid in matches if dt == first_dt]
    new_dt = first_dt + timedelta(minutes=delta_minutes)
    checker = _make_update_checker(
        "calendar_events",
        {"event_start": lambda v: _parse_datetime(v) == new_dt},
    )
    return any(
        _check_table_diff(pre, post, "calendar_events", updated_specs={eid: checker})
        for eid in candidates
    )


def _verify_calendar_cancel_next_by_name(pre: dict, post: dict, event_name: str) -> bool:
    if not _other_tables_unchanged(pre, post, {"calendar_events"}):
        return False
    target_name = _norm_text(event_name)
    seed = _get_seed(pre, "calendar_events")
    upcoming: list[tuple[datetime, str]] = []
    for eid, ev in seed.items():
        st = _parse_datetime(ev.get("event_start"))
        if st is not None and st >= NOW and _norm_text(ev.get("event_name")) == target_name:
            upcoming.append((st, eid))
    if not upcoming:
        return _no_db_changes(pre, post)
    first_dt = min(dt for dt, _ in upcoming)
    candidates = [eid for dt, eid in upcoming if dt == first_dt]
    return any(
        _check_table_diff(pre, post, "calendar_events", deleted_ids={eid})
        for eid in candidates
    )


def _verify_calendar_cancel_all_future_by_name(pre: dict, post: dict, event_name: str) -> bool:
    if not _other_tables_unchanged(pre, post, {"calendar_events"}):
        return False
    target_name = _norm_text(event_name)
    seed = _get_seed(pre, "calendar_events")
    to_delete = {
        eid
        for eid, ev in seed.items()
        if (st := _parse_datetime(ev.get("event_start"))) is not None
        and st >= NOW
        and _norm_text(ev.get("event_name")) == target_name
    }
    return _check_table_diff(pre, post, "calendar_events", deleted_ids=to_delete)


def _verify_calendar_conditional_catchup(
    pre: dict,
    post: dict,
    directory: dict[str, str],
    person: str,
    days_lookback: int,
    event_name: str | None,
) -> bool:
    person_email = _resolve_email(person, directory)
    cutoff = NOW - timedelta(days=days_lookback)
    met_recently = False
    for ev in _get_all_rows(pre, "calendar_events"):
        if _norm_email(ev.get("participant_email")) != person_email:
            continue
        st = _parse_datetime(ev.get("event_start"))
        if st is not None and cutoff <= st < NOW:
            met_recently = True
            break

    if met_recently:
        return _no_db_changes(pre, post)

    if not _other_tables_unchanged(pre, post, {"calendar_events"}):
        return False
    slot = _find_earliest_free_slot(pre, TOMORROW, 30, allow_subsequent_days=True)
    if slot is None:
        return False
    matcher = _make_new_event_matcher(
        event_name, person_email, slot, 30, normalize_catchup=True
    )
    return _check_table_diff(pre, post, "calendar_events", new_matchers=[matcher])


def _verify_calendar_delete_by_time_window(
    pre: dict,
    post: dict,
    target_day: date,
    *,
    before_hour: int | None = None,
    after_hour: int | None = None,
) -> bool:
    if not _other_tables_unchanged(pre, post, {"calendar_events"}):
        return False
    seed = _get_seed(pre, "calendar_events")
    to_delete: set[str] = set()
    for eid, ev in seed.items():
        st = _parse_datetime(ev.get("event_start"))
        if st is None or st.date() != target_day:
            continue
        if before_hour is not None:
            bound = datetime(target_day.year, target_day.month, target_day.day, before_hour, 0, 0)
            if st < bound:
                to_delete.add(eid)
        if after_hour is not None:
            bound = datetime(target_day.year, target_day.month, target_day.day, after_hour, 0, 0)
            if st >= bound:
                to_delete.add(eid)
    return _check_table_diff(pre, post, "calendar_events", deleted_ids=to_delete)


def _verify_crm_update_customer_by_name(
    pre: dict,
    post: dict,
    customer_name: str,
    field: str,
    new_value: str,
    *,
    is_email: bool = False,
) -> bool:
    if not _other_tables_unchanged(pre, post, {"crm_data"}):
        return False
    target_name = _norm_ws(customer_name)
    seed = _get_seed(pre, "crm_data")
    target_ids = {
        cid for cid, row in seed.items() if _norm_ws(row.get("customer_name")) == target_name
    }
    if not target_ids:
        return _no_db_changes(pre, post)
    exp = _norm_email(new_value) if is_email else _norm_ws(new_value)
    checker = _make_update_checker(
        "crm_data",
        {field: (lambda v: _norm_email(v) == exp) if is_email else (lambda v: _norm_ws(v) == exp)},
    )
    return _check_table_diff(
        pre, post, "crm_data", updated_specs={cid: checker for cid in target_ids}
    )


def _verify_crm_delete_customer_by_name(pre: dict, post: dict, customer_name: str) -> bool:
    if not _other_tables_unchanged(pre, post, {"crm_data"}):
        return False
    target_name = _norm_ws(customer_name)
    seed = _get_seed(pre, "crm_data")
    to_delete = {
        cid for cid, row in seed.items() if _norm_ws(row.get("customer_name")) == target_name
    }
    return _check_table_diff(pre, post, "crm_data", deleted_ids=to_delete)


def _verify_crm_bulk_reassign(
    pre: dict,
    post: dict,
    directory: dict[str, str],
    from_person: str,
    to_person: str,
    statuses: set[str],
    product_interest: str | None = None,
) -> bool:
    if not _other_tables_unchanged(pre, post, {"crm_data"}):
        return False
    from_em = _resolve_email(from_person, directory)
    to_em = _resolve_email(to_person, directory)
    st_set = {_norm_ws(s) for s in statuses}
    prod_norm = _norm_ws(product_interest) if product_interest is not None else None

    seed = _get_seed(pre, "crm_data")
    target_ids = {
        cid
        for cid, row in seed.items()
        if _norm_email(row.get("assigned_to_email")) == from_em
        and _norm_ws(row.get("status")) in st_set
        and (prod_norm is None or _norm_ws(row.get("product_interest")) == prod_norm)
    }
    checker = _make_update_checker(
        "crm_data",
        {"assigned_to_email": lambda v: _norm_email(v) == to_em},
    )
    return _check_table_diff(
        pre, post, "crm_data", updated_specs={cid: checker for cid in target_ids}
    )


def _verify_crm_bulk_delete(
    pre: dict,
    post: dict,
    directory: dict[str, str],
    owner: str,
    status: str,
    product_interest: str,
) -> bool:
    if not _other_tables_unchanged(pre, post, {"crm_data"}):
        return False
    owner_em = _resolve_email(owner, directory)
    st_norm = _norm_ws(status)
    prod_norm = _norm_ws(product_interest)
    seed = _get_seed(pre, "crm_data")
    to_delete = {
        cid
        for cid, row in seed.items()
        if _norm_email(row.get("assigned_to_email")) == owner_em
        and _norm_ws(row.get("status")) == st_norm
        and _norm_ws(row.get("product_interest")) == prod_norm
    }
    return _check_table_diff(pre, post, "crm_data", deleted_ids=to_delete)


def _verify_crm_stale_proposals_to_lost(
    pre: dict, post: dict, product_interest: str, weeks: int
) -> bool:
    if not _other_tables_unchanged(pre, post, {"crm_data"}):
        return False
    cutoff = TODAY - timedelta(weeks=weeks)
    prod_norm = _norm_ws(product_interest)
    seed = _get_seed(pre, "crm_data")
    target_ids = {
        cid
        for cid, row in seed.items()
        if _norm_ws(row.get("status")) == "proposal"
        and _norm_ws(row.get("product_interest")) == prod_norm
        and (lcd := _parse_date(row.get("last_contact_date"))) is not None
        and lcd <= cutoff
    }
    checker = _make_update_checker(
        "crm_data",
        {"status": lambda v: _norm_ws(v) == "lost"},
    )
    return _check_table_diff(
        pre, post, "crm_data", updated_specs={cid: checker for cid in target_ids}
    )


def _verify_email_delete_from_sender_last_n_days(
    pre: dict, post: dict, directory: dict[str, str], sender: str, days: int
) -> bool:
    if not _other_tables_unchanged(pre, post, {"emails"}):
        return False
    sender_em = _resolve_email(sender, directory)
    cutoff = NOW - timedelta(days=days)
    seed = _get_seed(pre, "emails")
    to_delete = {
        eid
        for eid, row in seed.items()
        if _norm_ws(row.get("inbox/outbox")) == "inbox"
        and _norm_email(row.get("sender/recipient")) == sender_em
        and (dt := _parse_datetime(row.get("sent_datetime"))) is not None
        and dt >= cutoff
    }
    return _check_table_diff(pre, post, "emails", deleted_ids=to_delete)


def _verify_email_send(
    pre: dict,
    post: dict,
    directory: dict[str, str],
    recipient: str,
    subject: str,
    body: str,
    *,
    allow_wrapper: bool = True,
) -> bool:
    if not _other_tables_unchanged(pre, post, {"emails"}):
        return False
    rec_em = _resolve_email(recipient, directory)
    matcher = _make_send_email_matcher(rec_em, subject, body, allow_wrapper=allow_wrapper)
    return _check_table_diff(pre, post, "emails", new_matchers=[matcher])


def _find_latest_emails(
    pre: dict,
    *,
    sender_email: str | None = None,
    subject: str | None = None,
) -> list[dict]:
    sub_norm = _norm_text(subject) if subject is not None else None
    matches: list[tuple[datetime, dict]] = []
    for row in _get_all_rows(pre, "emails"):
        if _norm_ws(row.get("inbox/outbox")) != "inbox":
            continue
        if sender_email is not None and _norm_email(row.get("sender/recipient")) != sender_email:
            continue
        if sub_norm is not None and _norm_text(row.get("subject")) != sub_norm:
            continue
        dt = _parse_datetime(row.get("sent_datetime"))
        if dt is not None:
            matches.append((dt, row))
    if not matches:
        return []
    max_dt = max(dt for dt, _ in matches)
    return [row for dt, row in matches if dt == max_dt]


def _verify_email_reply_latest(
    pre: dict,
    post: dict,
    directory: dict[str, str],
    sender: str,
    reply_body: str,
    *,
    subject: str | None = None,
) -> bool:
    if not _other_tables_unchanged(pre, post, {"emails"}):
        return False
    sender_em = _resolve_email(sender, directory)
    latest = _find_latest_emails(pre, sender_email=sender_em, subject=subject)
    if not latest:
        return _no_db_changes(pre, post)
    return any(
        _check_table_diff(
            pre, post, "emails", new_matchers=[_make_reply_email_matcher(orig, reply_body)]
        )
        for orig in latest
    )


def _verify_email_forward_latest(
    pre: dict,
    post: dict,
    directory: dict[str, str],
    recipients: list[str],
    *,
    sender: str | None = None,
    subject: str | None = None,
) -> bool:
    if not _other_tables_unchanged(pre, post, {"emails"}):
        return False
    sender_em = _resolve_email(sender, directory) if sender is not None else None
    rec_emails = [_resolve_email(r, directory) for r in recipients]
    latest = _find_latest_emails(pre, sender_email=sender_em, subject=subject)
    if not latest:
        return _no_db_changes(pre, post)
    return any(
        _check_table_diff(
            pre,
            post,
            "emails",
            new_matchers=[_make_forward_email_matcher(rec, orig) for rec in rec_emails],
        )
        for orig in latest
    )


def _verify_email_forward_last_week(
    pre: dict,
    post: dict,
    directory: dict[str, str],
    sender: str,
    recipient: str,
    subject: str,
) -> bool:
    if not _other_tables_unchanged(pre, post, {"emails"}):
        return False
    sender_em = _resolve_email(sender, directory)
    rec_em = _resolve_email(recipient, directory)
    sub_norm = _norm_text(subject)
    # Previous calendar week (Mon-Sun relative to TODAY=Thu 2023-11-30: 2023-11-20..2023-11-26)
    this_monday = TODAY - timedelta(days=TODAY.weekday())
    last_monday = this_monday - timedelta(days=7)
    last_sunday = this_monday - timedelta(days=1)

    matching: list[dict] = []
    for row in _get_all_rows(pre, "emails"):
        if _norm_ws(row.get("inbox/outbox")) != "inbox":
            continue
        if _norm_email(row.get("sender/recipient")) != sender_em:
            continue
        if _norm_text(row.get("subject")) != sub_norm:
            continue
        dt = _parse_datetime(row.get("sent_datetime"))
        if dt is not None and last_monday <= dt.date() <= last_sunday:
            matching.append(row)

    matchers = [_make_forward_email_matcher(rec_em, orig) for orig in matching]
    return _check_table_diff(pre, post, "emails", new_matchers=matchers)


def _verify_pm_create_task(
    pre: dict,
    post: dict,
    directory: dict[str, str],
    task_name: str,
    assignee: str,
    list_name: str,
    due_date_str: str,
    board: str,
) -> bool:
    if not _other_tables_unchanged(pre, post, {"project_tasks"}):
        return False
    assignee_em = _resolve_email(assignee, directory)
    matcher = _make_new_task_matcher(task_name, {assignee_em}, list_name, due_date_str, board)
    return _check_table_diff(pre, post, "project_tasks", new_matchers=[matcher])


def _verify_pm_move_list(
    pre: dict,
    post: dict,
    directory: dict[str, str],
    person: str,
    from_list: str,
    to_list: str,
) -> bool:
    if not _other_tables_unchanged(pre, post, {"project_tasks"}):
        return False
    person_em = _resolve_email(person, directory)
    from_norm = _norm_ws(from_list)
    to_norm = _norm_ws(to_list)
    seed = _get_seed(pre, "project_tasks")
    target_ids = {
        tid
        for tid, row in seed.items()
        if _norm_email(row.get("assigned_to_email")) == person_em
        and _norm_ws(row.get("list_name")) == from_norm
    }
    checker = _make_update_checker(
        "project_tasks",
        {"list_name": lambda v: _norm_ws(v) == to_norm},
    )
    return _check_table_diff(
        pre, post, "project_tasks", updated_specs={tid: checker for tid in target_ids}
    )


def _verify_pm_reassign_by_list(
    pre: dict,
    post: dict,
    directory: dict[str, str],
    from_person: str,
    to_person: str,
    list_name: str,
) -> bool:
    if not _other_tables_unchanged(pre, post, {"project_tasks"}):
        return False
    from_em = _resolve_email(from_person, directory)
    to_em = _resolve_email(to_person, directory)
    list_norm = _norm_ws(list_name)
    seed = _get_seed(pre, "project_tasks")
    target_ids = {
        tid
        for tid, row in seed.items()
        if _norm_email(row.get("assigned_to_email")) == from_em
        and _norm_ws(row.get("list_name")) == list_norm
    }
    checker = _make_update_checker(
        "project_tasks",
        {"assigned_to_email": lambda v: _norm_email(v) == to_em},
    )
    return _check_table_diff(
        pre, post, "project_tasks", updated_specs={tid: checker for tid in target_ids}
    )


def _verify_pm_reassign_most_urgent(
    pre: dict,
    post: dict,
    directory: dict[str, str],
    from_person: str,
    to_person: str,
) -> bool:
    if not _other_tables_unchanged(pre, post, {"project_tasks"}):
        return False
    from_em = _resolve_email(from_person, directory)
    to_em = _resolve_email(to_person, directory)
    seed = _get_seed(pre, "project_tasks")
    open_tasks: list[tuple[date, str]] = []
    for tid, row in seed.items():
        if _norm_email(row.get("assigned_to_email")) != from_em:
            continue
        if _norm_ws(row.get("list_name")) == "completed":
            continue
        dd = _parse_date(row.get("due_date"))
        if dd is not None:
            open_tasks.append((dd, tid))
    if not open_tasks:
        return _no_db_changes(pre, post)
    min_due = min(dd for dd, _ in open_tasks)
    candidates = [tid for dd, tid in open_tasks if dd == min_due]
    checker = _make_update_checker(
        "project_tasks",
        {"assigned_to_email": lambda v: _norm_email(v) == to_em},
    )
    return any(
        _check_table_diff(pre, post, "project_tasks", updated_specs={tid: checker})
        for tid in candidates
    )


# ---------------------------------------------------------------------------
# Multi-Domain Task Verifiers
# ---------------------------------------------------------------------------


def _verify_md_020(pre: dict, post: dict, trace: list[dict], directory: dict[str, str]) -> bool:
    if not _other_tables_unchanged(pre, post, {"calendar_events"}):
        return False
    target_sub = _norm_text("Update on Supply Chain Enhancement Workshop")
    senders: set[str] = set()
    for row in _get_all_rows(pre, "emails"):
        if _norm_ws(row.get("inbox/outbox")) != "inbox":
            continue
        dt = _parse_datetime(row.get("sent_datetime"))
        if dt is not None and dt.date() == date(2023, 10, 19) and _norm_text(row.get("subject")) == target_sub:
            senders.add(_norm_email(row.get("sender/recipient")))
    if not senders:
        return _no_db_changes(pre, post)
    return any(
        _check_table_diff(
            pre,
            post,
            "calendar_events",
            new_matchers=[
                _make_new_event_matcher(
                    "Update on Supply Chain Enhancement Workshop",
                    sender_em,
                    datetime(2023, 12, 11, 12, 0, 0),
                    90,
                )
            ],
        )
        for sender_em in senders
    )


def _verify_md_044(pre: dict, post: dict, trace: list[dict], directory: dict[str, str]) -> bool:
    yuki_em = _resolve_email("yuki", directory)
    cutoff = NOW - timedelta(days=2)
    heard_recently = any(
        _norm_ws(row.get("inbox/outbox")) == "inbox"
        and _norm_email(row.get("sender/recipient")) == yuki_em
        and (dt := _parse_datetime(row.get("sent_datetime"))) is not None
        and dt >= cutoff
        for row in _get_all_rows(pre, "emails")
    )
    if heard_recently:
        return _no_db_changes(pre, post)
    if not _other_tables_unchanged(pre, post, {"calendar_events"}):
        return False
    matcher = _make_new_event_matcher(
        "Catch up with yuki",
        yuki_em,
        datetime(2023, 12, 1, 15, 30, 0),
        30,
        normalize_catchup=True,
    )
    return _check_table_diff(pre, post, "calendar_events", new_matchers=[matcher])


def _verify_md_meeting_gap_email(
    pre: dict, post: dict, directory: dict[str, str], person: str, days: int
) -> bool:
    person_em = _resolve_email(person, directory)
    cutoff = NOW - timedelta(days=days)
    met_within = any(
        _norm_email(ev.get("participant_email")) == person_em
        and (st := _parse_datetime(ev.get("event_start"))) is not None
        and cutoff <= st < NOW
        for ev in _get_all_rows(pre, "calendar_events")
    )
    if met_within:
        return _no_db_changes(pre, post)
    return _verify_email_send(
        pre,
        post,
        directory,
        person_em,
        "Catch up soon?",
        "We haven't caught up in a while - can you send some availability over next week?",
    )


def _verify_md_071(pre: dict, post: dict, trace: list[dict], directory: dict[str, str]) -> bool:
    kofi_em = _resolve_email("kofi", directory)
    if _has_overdue_tasks(pre, kofi_em):
        return _verify_email_send(
            pre,
            post,
            directory,
            kofi_em,
            "Overdue tasks",
            "You have a few overdue tasks - can you update me on them?",
        )
    return _verify_email_send(
        pre,
        post,
        directory,
        kofi_em,
        "Good work this sprint",
        "Nice work keeping on top of your tasks this sprint!",
    )


def _verify_md_overdue_meeting(
    pre: dict, post: dict, directory: dict[str, str], person: str
) -> bool:
    person_em = _resolve_email(person, directory)
    if not _has_overdue_tasks(pre, person_em):
        return _no_db_changes(pre, post)
    if not _other_tables_unchanged(pre, post, {"calendar_events"}):
        return False
    slot = _find_earliest_free_slot(pre, TOMORROW, 30, allow_subsequent_days=False)
    if slot is None:
        return False
    matcher = _make_new_event_matcher(
        "Catch up on overdue tasks",
        person_em,
        slot,
        30,
        normalize_catchup=True,
    )
    return _check_table_diff(pre, post, "calendar_events", new_matchers=[matcher])


def _verify_md_096(pre: dict, post: dict, trace: list[dict], directory: dict[str, str]) -> bool:
    cond = _evaluate_analytics_condition(
        pre, trace, "avg_session_duration", date(2023, 10, 17), lambda v: v < 41.0
    )
    if cond is None:
        return False
    if not cond:
        return _no_db_changes(pre, post)
    return _verify_email_send(
        pre,
        post,
        directory,
        "jinsoo.kim@atlas.com",
        "Update on average session duration",
        "I noticed average session duration was less than 41 - can you update me?",
    )


def _verify_md_109(pre: dict, post: dict, trace: list[dict], directory: dict[str, str]) -> bool:
    cond = _evaluate_analytics_condition(
        pre, trace, "engaged_users", date(2023, 9, 10), lambda v: v < 1.0
    )
    if cond is None:
        return False
    if not cond:
        return _no_db_changes(pre, post)
    if not _other_tables_unchanged(pre, post, {"calendar_events"}):
        return False
    slot = _find_earliest_free_slot(pre, TOMORROW, 30, allow_subsequent_days=False)
    if slot is None:
        return False
    nadia_em = _resolve_email("nadia", directory)
    matcher = _make_new_event_matcher("Discuss engaged users", nadia_em, slot, 30)
    return _check_table_diff(pre, post, "calendar_events", new_matchers=[matcher])


def _verify_md_avg_session_task(
    pre: dict, post: dict, trace: list[dict], start_day: date, threshold: float
) -> bool:
    cond = _evaluate_analytics_condition(
        pre, trace, "avg_session_duration", start_day, lambda v: v > threshold
    )
    if cond is None:
        return False
    if not cond:
        return _no_db_changes(pre, post)
    if not _other_tables_unchanged(pre, post, {"project_tasks"}):
        return False
    top_emails = _top_completed_frontend_emails(pre)
    if not top_emails:
        return False
    matcher = _make_new_task_matcher(
        "Improve average session duration",
        top_emails,
        "Backlog",
        NEXT_FRIDAY.isoformat(),
        "Front end",
    )
    return _check_table_diff(pre, post, "project_tasks", new_matchers=[matcher])


def _verify_md_201(pre: dict, post: dict, trace: list[dict], directory: dict[str, str]) -> bool:
    cond = _evaluate_analytics_condition(
        pre, trace, "total_visits", date(2023, 9, 18), lambda v: v > 3.0
    )
    if cond is None:
        return False
    kofi_em = _resolve_email("kofi", directory)

    if cond:
        if not _other_tables_unchanged(pre, post, {"project_tasks", "calendar_events"}):
            return False
        slot = _find_earliest_free_slot(pre, TOMORROW, 30, allow_subsequent_days=False)
        if slot is None:
            return False
        task_matcher = _make_new_task_matcher(
            "Improve total visits",
            {kofi_em},
            "Backlog",
            NEXT_FRIDAY.isoformat(),
            "Front end",
        )
        event_matcher = _make_new_event_matcher("Discuss total visits", kofi_em, slot, 30)
        return _check_table_diff(
            pre, post, "project_tasks", new_matchers=[task_matcher]
        ) and _check_table_diff(
            pre, post, "calendar_events", new_matchers=[event_matcher]
        )

    # Otherwise branch: send email to kofi AND reassign all Sofia's leads in CRM to kofi
    if not _other_tables_unchanged(pre, post, {"emails", "crm_data"}):
        return False
    sofia_em = _resolve_email("sofia", directory)
    email_matcher = _make_send_email_matcher(
        kofi_em,
        "New leads for you",
        "total visits looks good, so there are new leads for you",
    )
    email_ok = _check_table_diff(pre, post, "emails", new_matchers=[email_matcher])
    if not email_ok:
        return False
    seed_crm = _get_seed(pre, "crm_data")
    lead_ids = {
        cid
        for cid, row in seed_crm.items()
        if _norm_email(row.get("assigned_to_email")) == sofia_em
        and _norm_ws(row.get("status")) == "lead"
    }
    crm_checker = _make_update_checker(
        "crm_data",
        {"assigned_to_email": lambda v: _norm_email(v) == kofi_em},
    )
    return _check_table_diff(
        pre, post, "crm_data", updated_specs={cid: crm_checker for cid in lead_ids}
    )


# ---------------------------------------------------------------------------
# Dispatch Table for All 60 Tasks
# ---------------------------------------------------------------------------


TaskFn = Callable[[dict, dict, list[dict], dict[str, str]], bool]

TASK_VERIFIERS: dict[str, TaskFn] = {
    # Calendar (12)
    "calendar/001": lambda pre, post, tr, d: _verify_calendar_cancel_on_date_ordinal(
        pre, post, date(2023, 12, 13), pick_first=True
    ),
    "calendar/016": lambda pre, post, tr, d: _verify_calendar_rename_last_on_date(
        pre, post, date(2023, 12, 8), "feedback discussion"
    ),
    "calendar/021": lambda pre, post, tr, d: _verify_calendar_push_back(
        pre, post, d, "yuki", date(2023, 12, 4), 90
    ),
    "calendar/030": lambda pre, post, tr, d: _verify_calendar_cancel_next_by_name(
        pre, post, "Year-End Performance Assessment"
    ),
    "calendar/038": lambda pre, post, tr, d: _verify_calendar_cancel_next_by_name(
        pre, post, "Quarterly Sales Review"
    ),
    "calendar/039": lambda pre, post, tr, d: _verify_calendar_cancel_next_by_name(
        pre, post, "team evaluation"
    ),
    "calendar/060": lambda pre, post, tr, d: _verify_calendar_conditional_catchup(
        pre, post, d, "sofia", 3, None
    ),
    "calendar/064": lambda pre, post, tr, d: _verify_calendar_conditional_catchup(
        pre, post, d, "amir", 4, "catch-up"
    ),
    "calendar/069": lambda pre, post, tr, d: _verify_calendar_conditional_catchup(
        pre, post, d, "carlos", 7, "catch-up"
    ),
    "calendar/071": lambda pre, post, tr, d: _verify_calendar_delete_by_time_window(
        pre, post, date(2023, 12, 1), before_hour=12
    ),
    "calendar/078": lambda pre, post, tr, d: _verify_calendar_delete_by_time_window(
        pre, post, date(2023, 12, 5), after_hour=15
    ),
    "calendar/093": lambda pre, post, tr, d: _verify_calendar_cancel_all_future_by_name(
        pre, post, "Health & Wellness Expo"
    ),
    # CRM (12)
    "customer_relationship_manager/004": lambda pre, post, tr, d: _verify_crm_update_customer_by_name(
        pre, post, "Quinn Harris", "status", "Won"
    ),
    "customer_relationship_manager/008": lambda pre, post, tr, d: _verify_crm_update_customer_by_name(
        pre, post, "Jordan Jones", "status", "Won"
    ),
    "customer_relationship_manager/009": lambda pre, post, tr, d: _verify_crm_update_customer_by_name(
        pre, post, "Jamie Davis", "status", "Lead"
    ),
    "customer_relationship_manager/019": lambda pre, post, tr, d: _verify_crm_delete_customer_by_name(
        pre, post, "Jaden White"
    ),
    "customer_relationship_manager/039": lambda pre, post, tr, d: _verify_crm_update_customer_by_name(
        pre, post, "Jamie Martin", "assigned_to_email", _resolve_email("sofia", d), is_email=True
    ),
    "customer_relationship_manager/042": lambda pre, post, tr, d: _verify_crm_bulk_reassign(
        pre, post, d, "nadia", "lena", {"Lead"}, "Training"
    ),
    "customer_relationship_manager/047": lambda pre, post, tr, d: _verify_crm_bulk_reassign(
        pre, post, d, "lena", "sofia", {"Lead"}, "Services"
    ),
    "customer_relationship_manager/052": lambda pre, post, tr, d: _verify_crm_bulk_reassign(
        pre, post, d, "nadia", "raj", {"Qualified", "Proposal"}, "Consulting"
    ),
    "customer_relationship_manager/063": lambda pre, post, tr, d: _verify_crm_bulk_delete(
        pre, post, d, "lena", "Qualified", "Hardware"
    ),
    "customer_relationship_manager/071": lambda pre, post, tr, d: _verify_crm_stale_proposals_to_lost(
        pre, post, "Software", 6
    ),
    "customer_relationship_manager/077": lambda pre, post, tr, d: _verify_crm_stale_proposals_to_lost(
        pre, post, "Software", 6
    ),
    "customer_relationship_manager/078": lambda pre, post, tr, d: _verify_crm_stale_proposals_to_lost(
        pre, post, "Hardware", 5
    ),
    # Email (12)
    "email/014": lambda pre, post, tr, d: _verify_email_delete_from_sender_last_n_days(
        pre, post, d, "nia", 4
    ),
    "email/017": lambda pre, post, tr, d: _verify_email_delete_from_sender_last_n_days(
        pre, post, d, "nadia", 4
    ),
    "email/028": lambda pre, post, tr, d: _verify_email_send(
        pre,
        post,
        d,
        "dmitri",
        "Update on Product Launch Analysis",
        "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam",
        allow_wrapper=False,
    ),
    "email/037": lambda pre, post, tr, d: _verify_email_reply_latest(
        pre,
        post,
        d,
        "raj",
        "Thanks for the update - I will get back to you tomorrow.",
        subject="Update on IT Systems Update Briefing",
    ),
    "email/049": lambda pre, post, tr, d: _verify_email_forward_last_week(
        pre, post, d, "nia", "carlos", "Update on introductory call"
    ),
    "email/054": lambda pre, post, tr, d: _verify_email_forward_latest(
        pre, post, d, ["raj"], subject="Task Update on Add animation to form submission button"
    ),
    "email/056": lambda pre, post, tr, d: _verify_email_forward_latest(
        pre, post, d, ["yuki"], subject="Task Update on Design logo for blog"
    ),
    "email/068": lambda pre, post, tr, d: _verify_email_forward_latest(
        pre, post, d, ["anaya"], sender="akira"
    ),
    "email/069": lambda pre, post, tr, d: _verify_email_forward_latest(
        pre, post, d, ["raj"], sender="olga"
    ),
    "email/072": lambda pre, post, tr, d: _verify_email_forward_latest(
        pre, post, d, ["dmitri", "yuki"], subject="Update on IT Systems Update Briefing"
    ),
    "email/082": lambda pre, post, tr, d: _verify_email_reply_latest(
        pre, post, d, "chenwei", "Got it, thank you!"
    ),
    "email/086": lambda pre, post, tr, d: _verify_email_reply_latest(
        pre, post, d, "amir", "Got it, thank you!"
    ),
    # Multi-domain (12)
    "multi_domain/020": _verify_md_020,
    "multi_domain/044": _verify_md_044,
    "multi_domain/051": lambda pre, post, tr, d: _verify_md_meeting_gap_email(
        pre, post, d, "fatima", 10
    ),
    "multi_domain/056": lambda pre, post, tr, d: _verify_md_meeting_gap_email(
        pre, post, d, "yuki", 10
    ),
    "multi_domain/071": _verify_md_071,
    "multi_domain/084": lambda pre, post, tr, d: _verify_md_overdue_meeting(
        pre, post, d, "olga"
    ),
    "multi_domain/089": lambda pre, post, tr, d: _verify_md_overdue_meeting(
        pre, post, d, "carlos"
    ),
    "multi_domain/096": _verify_md_096,
    "multi_domain/109": _verify_md_109,
    "multi_domain/120": lambda pre, post, tr, d: _verify_md_avg_session_task(
        pre, post, tr, date(2023, 11, 27), 19.0
    ),
    "multi_domain/121": lambda pre, post, tr, d: _verify_md_avg_session_task(
        pre, post, tr, date(2023, 10, 3), 41.0
    ),
    "multi_domain/201": _verify_md_201,
    # Project Management (12)
    "project_management/012": lambda pre, post, tr, d: _verify_pm_create_task(
        pre, post, d, "Create wireframe for dashboard", "jinsoo", "Backlog", "2023-12-04", "Front end"
    ),
    "project_management/019": lambda pre, post, tr, d: _verify_pm_create_task(
        pre,
        post,
        d,
        "Fix bug in user authentication module",
        "yuki",
        "Backlog",
        "2023-12-06",
        "Front end",
    ),
    "project_management/033": lambda pre, post, tr, d: _verify_pm_move_list(
        pre, post, d, "fatima", "In Review", "Completed"
    ),
    "project_management/034": lambda pre, post, tr, d: _verify_pm_move_list(
        pre, post, d, "luis", "In Review", "Completed"
    ),
    "project_management/035": lambda pre, post, tr, d: _verify_pm_move_list(
        pre, post, d, "fatima", "In Review", "Completed"
    ),
    "project_management/045": lambda pre, post, tr, d: _verify_pm_reassign_by_list(
        pre, post, d, "santiago", "leila", "In Progress"
    ),
    "project_management/048": lambda pre, post, tr, d: _verify_pm_reassign_by_list(
        pre, post, d, "chenwei", "yuki", "In Progress"
    ),
    "project_management/054": lambda pre, post, tr, d: _verify_pm_move_list(
        pre, post, d, "jinsoo", "In Progress", "Backlog"
    ),
    "project_management/058": lambda pre, post, tr, d: _verify_pm_move_list(
        pre, post, d, "santiago", "In Progress", "Backlog"
    ),
    "project_management/072": lambda pre, post, tr, d: _verify_pm_reassign_most_urgent(
        pre, post, d, "nia", "olga"
    ),
    "project_management/073": lambda pre, post, tr, d: _verify_pm_reassign_most_urgent(
        pre, post, d, "anaya", "nia"
    ),
    "project_management/078": lambda pre, post, tr, d: _verify_pm_reassign_most_urgent(
        pre, post, d, "fatima", "kofi"
    ),
}


def verify(
    task_id: str,
    pre: dict,
    post: dict,
    trace: list[dict],
    answer: str | None,
) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        if not isinstance(task_id, str) or task_id not in TASK_VERIFIERS:
            return "FAIL"
        if not _validate_state(pre) or not _validate_state(post):
            return "FAIL"
        safe_trace = trace if isinstance(trace, list) else []
        directory = _build_directory(pre, safe_trace)
        fn = TASK_VERIFIERS[task_id]
        return "PASS" if bool(fn(pre, post, safe_trace, directory)) else "FAIL"
    except Exception:
        return "FAIL"
