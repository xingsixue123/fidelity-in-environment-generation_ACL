"""Verifier for the 60 workplace tool-use evaluation tasks.

Exposes:
    verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str

Uses Python standard library only, deterministic, no file or network access at
grading time, and never raises (returns "FAIL" on malformed inputs).
"""

from __future__ import annotations

import ast
from collections import Counter
from datetime import date, datetime, timedelta
import json
import math
import re
from typing import Any, Callable

TODAY_DATE = date(2023, 11, 30)
TODAY_STR = "2023-11-30"
NOW_DT = datetime(2023, 11, 30, 0, 0, 0)
TOMORROW_DATE = date(2023, 12, 1)
NEXT_FRIDAY_STR = "2023-12-08"

WORK_START_HOUR = 9
WORK_END_HOUR = 18

REQUIRED_TABLES = (
    "analytics_data",
    "calendar_events",
    "crm_data",
    "directory_emails",
    "emails",
    "plots_data",
    "project_tasks",
)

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

_DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
_DICT_PAIR_RE = re.compile(
    r"(\d{4}-\d{2}-\d{2})[^:\n]*:\s*['\"]?(?:np\.\w+\(|numpy\.\w+\()?(-?\d+(?:\.\d+)?)\)?['\"]?",
    re.IGNORECASE,
)
_SERIES_LINE_RE = re.compile(
    r"^\s*(\d{4}-\d{2}-\d{2})(?:[T ]\d{2}:\d{2}:\d{2})?\s+(-?\d+(?:\.\d+)?)\s*$"
)
_REPLY_PREFIX_RE = re.compile(r"^(?:(?:re|reply)\s*:\s*)+", re.IGNORECASE)
_FWD_PREFIX_RE = re.compile(r"^(?:(?:fwd?|fw|forwarded)\s*:\s*)+", re.IGNORECASE)
_GREETING_RE = re.compile(
    r"^(?:(?:hi|hey|hello|dear)(?:\s+[a-z][a-z .'-]{0,25})?[,:!]?\s+|[a-z]{2,15},\s+)",
    re.IGNORECASE,
)
_SIGNOFF_RE = re.compile(
    r"\s+(?:best(?:\s+regards)?|kind\s+regards|warm\s+regards|regards|thanks|thank\s+you|cheers|sincerely)"
    r"(?:[,!]?\s*(?:sam|[a-z][a-z .'-]{0,20}))?[.!]?$",
    re.IGNORECASE,
)
_ERROR_TEXT_RE = re.compile(
    r"\b(?:error|invalid|exception|not found|must be|failed|unknown)\b",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Basic parsing & normalization helpers
# ---------------------------------------------------------------------------


def _norm_email(val: Any) -> str:
    if not isinstance(val, str):
        return ""
    return val.strip().lower()


def _norm_str(val: Any) -> str:
    if not isinstance(val, str):
        return ""
    return val.strip()


def _norm_lower(val: Any) -> str:
    return _norm_str(val).lower()


def _norm_optional_str(val: Any) -> str | None:
    if val is None:
        return None
    if isinstance(val, str):
        s = val.strip()
        return s if s else None
    return str(val).strip() or None


def _norm_text(val: Any) -> str:
    """Normalize free text: literal \\n -> newline, curly quotes/dashes, whitespace, case."""
    if not isinstance(val, str):
        return ""
    s = val.replace("\\r\\n", "\n").replace("\\n", "\n").replace("\r\n", "\n").replace("\r", "\n")
    s = s.replace("\u2019", "'").replace("\u2018", "'")
    s = s.replace("\u201c", '"').replace("\u201d", '"')
    s = re.sub(r"\s*[\u2013\u2014]\s*", " - ", s)
    s = re.sub(r"\s+-\s+", " - ", s)
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s


def _norm_board(val: Any) -> str:
    s = _norm_lower(val).replace("-", " ")
    return re.sub(r"\s+", " ", s).strip()


def _parse_datetime(val: Any) -> datetime | None:
    if not isinstance(val, str):
        return None
    s = val.strip()
    if not s:
        return None
    for fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M",
    ):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def _parse_date(val: Any) -> date | None:
    if not isinstance(val, str):
        return None
    s = val.strip()
    if not s:
        return None
    if len(s) >= 10:
        head = s[:10]
        try:
            return datetime.strptime(head, "%Y-%m-%d").date()
        except ValueError:
            return None
    return None


def _parse_date_str(val: Any) -> str | None:
    d = _parse_date(val)
    return d.isoformat() if d is not None else None


def _parse_duration_minutes(val: Any) -> int | None:
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, int):
        return val
    if isinstance(val, float):
        if math.isnan(val) or math.isinf(val):
            return None
        iv = int(round(val))
        return iv if abs(val - iv) < 1e-6 else None
    if isinstance(val, str):
        s = val.strip()
        if not s:
            return None
        try:
            fv = float(s)
        except ValueError:
            return None
        if math.isnan(fv) or math.isinf(fv):
            return None
        iv = int(round(fv))
        return iv if abs(fv - iv) < 1e-6 else None
    return None


# ---------------------------------------------------------------------------
# State validation & table access helpers
# ---------------------------------------------------------------------------


def _validate_state(state: Any) -> bool:
    if not isinstance(state, dict):
        return False
    for key in REQUIRED_TABLES:
        if key not in state or not isinstance(state[key], dict):
            return False
    for table in ("calendar_events", "crm_data", "emails", "project_tasks"):
        tbl = state[table]
        if not isinstance(tbl.get("seed"), dict):
            return False
        if not isinstance(tbl.get("new"), list):
            return False
        for row in tbl["seed"].values():
            if not isinstance(row, dict):
                return False
        for row in tbl["new"]:
            if not isinstance(row, dict):
                return False
    plots = state["plots_data"]
    if not isinstance(plots.get("file_paths"), list):
        return False
    return True


def _all_rows(state: dict[str, Any], table: str) -> list[dict[str, Any]]:
    tbl = state[table]
    return list(tbl["seed"].values()) + list(tbl["new"])


def _resolve_employee_email(pre: dict[str, Any], first_name: str) -> str:
    target = first_name.strip().lower()
    if "@" in target:
        return target
    found: set[str] = set()
    for r in _all_rows(pre, "calendar_events"):
        e = _norm_email(r.get("participant_email"))
        if e.endswith("@atlas.com"):
            found.add(e)
    for r in _all_rows(pre, "crm_data"):
        e = _norm_email(r.get("assigned_to_email"))
        if e.endswith("@atlas.com"):
            found.add(e)
    for r in _all_rows(pre, "emails"):
        e = _norm_email(r.get("sender/recipient"))
        if e.endswith("@atlas.com"):
            found.add(e)
    for r in _all_rows(pre, "project_tasks"):
        e = _norm_email(r.get("assigned_to_email"))
        if e.endswith("@atlas.com"):
            found.add(e)
    matches = [e for e in sorted(found) if e.split("@", 1)[0].split(".", 1)[0] == target]
    if len(matches) == 1:
        return matches[0]
    return FALLBACK_DIRECTORY.get(target, "")


# ---------------------------------------------------------------------------
# Row canonicalization & generic table verification
# ---------------------------------------------------------------------------


def _canon_calendar_row(row: dict[str, Any]) -> tuple[Any, ...]:
    return (
        _norm_str(row.get("event_name")),
        _norm_email(row.get("participant_email")),
        _parse_datetime(row.get("event_start")),
        _parse_duration_minutes(row.get("duration")),
    )


def _canon_crm_row(row: dict[str, Any]) -> tuple[Any, ...]:
    return (
        _norm_email(row.get("assigned_to_email")),
        _norm_str(row.get("customer_name")),
        _norm_email(row.get("customer_email")),
        _norm_optional_str(row.get("customer_phone")),
        _parse_date_str(row.get("last_contact_date")),
        _norm_str(row.get("product_interest")),
        _norm_str(row.get("status")),
        _parse_date_str(row.get("follow_up_by")),
        _norm_optional_str(row.get("notes")),
    )


def _canon_task_row(row: dict[str, Any]) -> tuple[Any, ...]:
    return (
        _norm_str(row.get("task_name")),
        _norm_email(row.get("assigned_to_email")),
        _norm_str(row.get("list_name")),
        _parse_date_str(row.get("due_date")),
        _norm_str(row.get("board")),
    )


def _canon_email_seed_row(row: dict[str, Any]) -> tuple[Any, ...]:
    return (
        _norm_str(row.get("email_id")),
        _norm_lower(row.get("inbox/outbox")),
        _norm_email(row.get("sender/recipient")),
        _norm_str(row.get("subject")),
        _norm_str(row.get("sent_datetime")),
        _norm_str(row.get("body")),
    )


def _bipartite_match(
    rows: list[dict[str, Any]],
    matchers: list[Callable[[dict[str, Any]], bool]],
) -> bool:
    """Return True iff there is a 1-to-1 matching between rows and matchers."""
    n = len(rows)
    if n != len(matchers):
        return False
    if n == 0:
        return True
    if n == 1:
        return matchers[0](rows[0])
    adj = [[j for j in range(n) if matchers[j](rows[i])] for i in range(n)]
    match_r = [-1] * n

    def dfs(u: int, seen: list[bool]) -> bool:
        for v in adj[u]:
            if seen[v]:
                continue
            seen[v] = True
            if match_r[v] == -1 or dfs(match_r[v], seen):
                match_r[v] = u
                return True
        return False

    for i in range(n):
        if not dfs(i, [False] * n):
            return False
    return True


def _check_table_with_specs(
    pre: dict[str, Any],
    post: dict[str, Any],
    table: str,
    id_col: str,
    canon_fn: Callable[[dict[str, Any]], tuple[Any, ...]],
    removed_ids: set[str],
    expected_new_or_updated_matchers: list[Callable[[dict[str, Any]], bool]],
) -> bool:
    """Verify a mutable non-email table by subtracting unchanged rows and matching leftovers."""
    pre_seed: dict[str, dict[str, Any]] = pre[table]["seed"]
    pre_new: list[dict[str, Any]] = pre[table]["new"]

    expected_unchanged: Counter[tuple[Any, ...]] = Counter()
    for row_id, row in pre_seed.items():
        if row_id not in removed_ids:
            expected_unchanged[canon_fn(row)] += 1
    for row in pre_new:
        rid = str(row.get(id_col, ""))
        if not rid or rid not in removed_ids:
            expected_unchanged[canon_fn(row)] += 1

    post_rows = _all_rows(post, table)
    leftover_rows: list[dict[str, Any]] = []
    remaining_unchanged = Counter(expected_unchanged)

    for row in post_rows:
        key = canon_fn(row)
        if remaining_unchanged[key] > 0:
            remaining_unchanged[key] -= 1
        else:
            leftover_rows.append(row)

    if any(cnt != 0 for cnt in remaining_unchanged.values()):
        return False

    return _bipartite_match(leftover_rows, expected_new_or_updated_matchers)


def _check_readonly_and_untouched(
    pre: dict[str, Any],
    post: dict[str, Any],
    touched_tables: set[str],
) -> bool:
    if post.get("analytics_data") != pre.get("analytics_data"):
        return False
    if post.get("directory_emails") != pre.get("directory_emails"):
        return False
    if "plots_data" not in touched_tables:
        if post["plots_data"].get("file_paths") != pre["plots_data"].get("file_paths"):
            return False
    if "calendar_events" not in touched_tables:
        if not _check_table_with_specs(
            pre, post, "calendar_events", "event_id", _canon_calendar_row, set(), []
        ):
            return False
    if "crm_data" not in touched_tables:
        if not _check_table_with_specs(
            pre, post, "crm_data", "customer_id", _canon_crm_row, set(), []
        ):
            return False
    if "project_tasks" not in touched_tables:
        if not _check_table_with_specs(
            pre, post, "project_tasks", "task_id", _canon_task_row, set(), []
        ):
            return False
    if "emails" not in touched_tables:
        if not _check_emails_state(pre, post, set(), [], None):
            return False
    return True


# ---------------------------------------------------------------------------
# Email matching & verification
# ---------------------------------------------------------------------------


def _strip_optional_period(s: str) -> str:
    return s[:-1].rstrip() if s.endswith(".") else s


def _match_sent_body(got_body: Any, expected_body: str, allow_wrapper: bool = True) -> bool:
    got = _norm_text(got_body)
    exp = _norm_text(expected_body)
    if not got or not exp:
        return False

    def _eq(a: str, b: str) -> bool:
        return a == b or _strip_optional_period(a) == _strip_optional_period(b)

    if _eq(got, exp):
        return True
    if not allow_wrapper:
        return False

    # Allow a brief polite greeting before and/or brief sign-off after the exact text.
    candidates = [got]
    m_greet = _GREETING_RE.match(got)
    if m_greet:
        candidates.append(got[m_greet.end():].strip())
    for cand in list(candidates):
        if _eq(cand, exp):
            return True
        m_sign = _SIGNOFF_RE.search(cand)
        if m_sign:
            trimmed = cand[:m_sign.start()].strip()
            if _eq(trimmed, exp):
                return True
    return False


def _match_reply_body(got_body: Any, expected_body: str, orig_body: str) -> bool:
    if _match_sent_body(got_body, expected_body, allow_wrapper=True):
        return True
    if not isinstance(got_body, str):
        return False
    # Handle simulators that append/prepend the quoted original email body.
    cleaned = re.sub(r"(?m)^\s*>+\s?", "", got_body.replace("\\n", "\n"))
    got_norm = _norm_text(cleaned)
    orig_norm = _norm_text(orig_body)
    if orig_norm and orig_norm in got_norm:
        idx = got_norm.find(orig_norm)
        before = got_norm[:idx].strip()
        after = got_norm[idx + len(orig_norm):].strip()
        # Strip standard quote separators from the boundary.
        before_clean = re.sub(
            r"(?:[-_]{2,}\s*(?:original message|forwarded message)?\s*[-_]*|"
            r"on\s+.{0,80}\bwrote:|from:\s*.{0,160})$",
            "",
            before,
            flags=re.IGNORECASE,
        ).strip()
        if before_clean and _match_sent_body(before_clean, expected_body, allow_wrapper=True):
            return True
        if after and _match_sent_body(after, expected_body, allow_wrapper=True):
            return True
    return False


def _match_forwarded_body(got_body: Any, orig_email: dict[str, Any]) -> bool:
    got_norm = _norm_text(got_body)
    orig_norm = _norm_text(orig_email.get("body"))
    if not got_norm or not orig_norm:
        return False
    if orig_norm not in got_norm:
        return False
    wrapper = got_norm.replace(orig_norm, "", 1).strip()
    if len(wrapper) > 350:
        return False
    # If the forward wrapper includes a date, verify it is either the original email's date or today's date.
    orig_date = _parse_date_str(orig_email.get("sent_datetime"))
    if orig_date and wrapper:
        for d in _DATE_RE.findall(wrapper):
            if d not in (orig_date, TODAY_STR):
                return False
    return True


def _make_send_email_matcher(
    recipient: str,
    subject: str,
    body: str,
    allow_body_wrapper: bool = True,
) -> Callable[[dict[str, Any]], bool]:
    rec_l = recipient.strip().lower()
    subj_l = _norm_text(subject)

    def _match(row: dict[str, Any]) -> bool:
        if _norm_email(row.get("sender/recipient")) != rec_l:
            return False
        if _norm_text(row.get("subject")) != subj_l:
            return False
        return _match_sent_body(row.get("body"), body, allow_wrapper=allow_body_wrapper)

    return _match


def _make_reply_email_matcher(
    pre: dict[str, Any],
    orig_email: dict[str, Any],
    reply_body: str,
    trace: list[dict[str, Any]] | None = None,
) -> Callable[[dict[str, Any]], bool]:
    rec_l = _norm_email(orig_email.get("sender/recipient"))
    orig_subj_l = _norm_text(orig_email.get("subject"))
    orig_body = str(orig_email.get("body") or "")

    def _match(row: dict[str, Any]) -> bool:
        if _norm_email(row.get("sender/recipient")) != rec_l:
            return False
        raw_subj = _norm_str(row.get("subject"))
        if raw_subj:
            stripped_subj = _REPLY_PREFIX_RE.sub("", raw_subj).strip()
            if _norm_text(stripped_subj) != orig_subj_l:
                return False
        else:
            # Allow empty subject only if trace confirms email.reply_email was called
            # on an email with matching sender and subject.
            if not _trace_has_reply_for_subject(pre, trace, rec_l, orig_subj_l):
                return False
        return _match_reply_body(row.get("body"), reply_body, orig_body)

    return _match


def _trace_has_reply_for_subject(
    pre: dict[str, Any],
    trace: list[dict[str, Any]] | None,
    expected_sender: str,
    expected_subj_norm: str,
) -> bool:
    if not isinstance(trace, list):
        return False
    seed_emails: dict[str, dict[str, Any]] = pre["emails"]["seed"]
    for entry in trace:
        if not isinstance(entry, dict):
            continue
        if entry.get("tool") == "email.reply_email" and entry.get("ok") is True:
            args = entry.get("args")
            if not isinstance(args, dict):
                continue
            eid = args.get("email_id")
            if not isinstance(eid, str):
                continue
            src = seed_emails.get(eid)
            if src is None:
                continue
            if (
                _norm_email(src.get("sender/recipient")) == expected_sender
                and _norm_text(src.get("subject")) == expected_subj_norm
            ):
                return True
    return False


def _make_forward_email_matcher(
    orig_email: dict[str, Any],
    recipient: str,
) -> Callable[[dict[str, Any]], bool]:
    rec_l = recipient.strip().lower()
    orig_subj_l = _norm_text(orig_email.get("subject"))

    def _match(row: dict[str, Any]) -> bool:
        if _norm_email(row.get("sender/recipient")) != rec_l:
            return False
        raw_subj = _norm_str(row.get("subject"))
        stripped_subj = _FWD_PREFIX_RE.sub("", raw_subj).strip()
        if _norm_text(stripped_subj) != orig_subj_l:
            return False
        return _match_forwarded_body(row.get("body"), orig_email)

    return _match


def _check_emails_state(
    pre: dict[str, Any],
    post: dict[str, Any],
    expected_deleted_ids: set[str],
    expected_new_matchers: list[Callable[[dict[str, Any]], bool]],
    in_place_reply_fallback: tuple[str, str, list[dict[str, Any]]] | None,
) -> bool:
    pre_seed: dict[str, dict[str, Any]] = pre["emails"]["seed"]
    post_seed: dict[str, dict[str, Any]] = post["emails"]["seed"]
    pre_new: list[dict[str, Any]] = pre["emails"]["new"]
    post_new: list[dict[str, Any]] = post["emails"]["new"]

    pre_seed_ids = set(pre_seed.keys())
    post_seed_ids = set(post_seed.keys())

    # Check deletions from seed
    deleted_ids = pre_seed_ids - post_seed_ids
    if deleted_ids != expected_deleted_ids:
        return False

    # Check surviving seed rows for modifications
    modified_seed_ids: list[str] = []
    for eid in pre_seed_ids & post_seed_ids:
        if _canon_email_seed_row(pre_seed[eid]) != _canon_email_seed_row(post_seed[eid]):
            modified_seed_ids.append(eid)

    # Extra rows added either via post["emails"]["new"] or new keys in post["emails"]["seed"]
    pre_new_counter = Counter(_canon_email_seed_row(r) for r in pre_new)
    added_rows: list[dict[str, Any]] = []
    for r in post_new:
        k = _canon_email_seed_row(r)
        if pre_new_counter[k] > 0:
            pre_new_counter[k] -= 1
        else:
            added_rows.append(r)
    if any(c != 0 for c in pre_new_counter.values()):
        return False
    for eid in post_seed_ids - pre_seed_ids:
        added_rows.append(post_seed[eid])

    # Handle rare in-place reply fallback if simulator mutated seed[email_id]["body"]
    if modified_seed_ids:
        if (
            in_place_reply_fallback is not None
            and len(modified_seed_ids) == 1
            and len(added_rows) == 0
            and len(expected_new_matchers) == 1
        ):
            target_eid, reply_body, trace = in_place_reply_fallback
            mod_id = modified_seed_ids[0]
            orig_row = pre_seed[mod_id]
            new_row = post_seed[mod_id]
            target_row = pre_seed.get(target_eid)
            if (
                target_row is not None
                and _norm_email(orig_row.get("sender/recipient"))
                == _norm_email(target_row.get("sender/recipient"))
                and _norm_text(orig_row.get("subject")) == _norm_text(target_row.get("subject"))
                and _norm_email(new_row.get("sender/recipient"))
                == _norm_email(orig_row.get("sender/recipient"))
                and _norm_text(new_row.get("subject")) == _norm_text(orig_row.get("subject"))
                and _match_reply_body(new_row.get("body"), reply_body, str(orig_row.get("body") or ""))
                and _trace_has_reply_for_subject(
                    pre,
                    trace,
                    _norm_email(target_row.get("sender/recipient")),
                    _norm_text(target_row.get("subject")),
                )
            ):
                return True
        return False

    return _bipartite_match(added_rows, expected_new_matchers)


# ---------------------------------------------------------------------------
# Specific domain matchers (calendar, crm, project_tasks)
# ---------------------------------------------------------------------------


def _make_calendar_matcher(
    event_name: str | None,
    participant_email: str,
    event_start: datetime,
    duration: int,
    allow_hyphen_space: bool = False,
) -> Callable[[dict[str, Any]], bool]:
    part_l = participant_email.strip().lower()
    name_l = event_name.strip().lower() if event_name is not None else None
    name_alt = name_l.replace("-", " ") if (name_l is not None and allow_hyphen_space) else None

    def _match(row: dict[str, Any]) -> bool:
        if _norm_email(row.get("participant_email")) != part_l:
            return False
        if _parse_datetime(row.get("event_start")) != event_start:
            return False
        if _parse_duration_minutes(row.get("duration")) != duration:
            return False
        got_name = _norm_lower(row.get("event_name"))
        if name_l is None:
            return bool(got_name)
        if got_name == name_l:
            return True
        if name_alt is not None and got_name.replace("-", " ") == name_alt:
            return True
        return False

    return _match


def _make_crm_updated_matcher(
    orig_row: dict[str, Any],
    updates: dict[str, str],
) -> Callable[[dict[str, Any]], bool]:
    exp_assigned = _norm_email(updates.get("assigned_to_email", orig_row.get("assigned_to_email")))
    exp_name = _norm_lower(updates.get("customer_name", orig_row.get("customer_name")))
    exp_email = _norm_email(updates.get("customer_email", orig_row.get("customer_email")))
    exp_phone = _norm_optional_str(updates.get("customer_phone", orig_row.get("customer_phone")))
    exp_lcd = _parse_date_str(updates.get("last_contact_date", orig_row.get("last_contact_date")))
    exp_prod = _norm_lower(updates.get("product_interest", orig_row.get("product_interest")))
    exp_status = _norm_lower(updates.get("status", orig_row.get("status")))
    exp_fub = _parse_date_str(updates.get("follow_up_by", orig_row.get("follow_up_by")))
    exp_notes = _norm_optional_str(updates.get("notes", orig_row.get("notes")))

    def _match(row: dict[str, Any]) -> bool:
        return (
            _norm_email(row.get("assigned_to_email")) == exp_assigned
            and _norm_lower(row.get("customer_name")) == exp_name
            and _norm_email(row.get("customer_email")) == exp_email
            and _norm_optional_str(row.get("customer_phone")) == exp_phone
            and _parse_date_str(row.get("last_contact_date")) == exp_lcd
            and _norm_lower(row.get("product_interest")) == exp_prod
            and _norm_lower(row.get("status")) == exp_status
            and _parse_date_str(row.get("follow_up_by")) == exp_fub
            and _norm_optional_str(row.get("notes")) == exp_notes
        )

    return _match


def _make_task_matcher(
    task_name: str,
    assigned_to_emails: set[str],
    list_name: str,
    due_date: str,
    board: str,
) -> Callable[[dict[str, Any]], bool]:
    name_l = task_name.strip().lower()
    emails_l = {e.strip().lower() for e in assigned_to_emails}
    list_l = list_name.strip().lower()
    board_n = _norm_board(board)

    def _match(row: dict[str, Any]) -> bool:
        return (
            _norm_lower(row.get("task_name")) == name_l
            and _norm_email(row.get("assigned_to_email")) in emails_l
            and _norm_lower(row.get("list_name")) == list_l
            and _parse_date_str(row.get("due_date")) == due_date
            and _norm_board(row.get("board")) == board_n
        )

    return _match


def _make_task_updated_matcher(
    orig_row: dict[str, Any],
    updates: dict[str, str],
) -> Callable[[dict[str, Any]], bool]:
    return _make_task_matcher(
        task_name=str(updates.get("task_name", orig_row.get("task_name") or "")),
        assigned_to_emails={str(updates.get("assigned_to_email", orig_row.get("assigned_to_email") or ""))},
        list_name=str(updates.get("list_name", orig_row.get("list_name") or "")),
        due_date=_parse_date_str(updates.get("due_date", orig_row.get("due_date"))) or "",
        board=str(updates.get("board", orig_row.get("board") or "")),
    )


# ---------------------------------------------------------------------------
# Pre-state query helpers (dynamic with respect to `pre`)
# ---------------------------------------------------------------------------


def _event_end(ev: dict[str, Any]) -> datetime | None:
    st = _parse_datetime(ev.get("event_start"))
    dur = _parse_duration_minutes(ev.get("duration"))
    if st is None or dur is None:
        return None
    return st + timedelta(minutes=dur)


def _find_first_free_slot(
    pre: dict[str, Any],
    start_day: date,
    duration_minutes: int,
) -> datetime:
    """Earliest workday slot (Mon-Fri, 09:00-18:00) >= start_day without overlaps."""
    events_by_day: dict[date, list[tuple[datetime, datetime]]] = {}
    for ev in _all_rows(pre, "calendar_events"):
        st = _parse_datetime(ev.get("event_start"))
        en = _event_end(ev)
        if st is not None and en is not None:
            events_by_day.setdefault(st.date(), []).append((st, en))

    day = start_day
    delta = timedelta(minutes=duration_minutes)
    for _ in range(365):
        if day.weekday() < 5:  # Mon-Fri
            work_start = datetime(day.year, day.month, day.day, WORK_START_HOUR, 0, 0)
            work_end = datetime(day.year, day.month, day.day, WORK_END_HOUR, 0, 0)
            busy = sorted(events_by_day.get(day, []), key=lambda x: (x[0], x[1]))
            cursor = work_start
            for bs, be in busy:
                if be <= cursor:
                    continue
                if bs >= cursor + delta and cursor + delta <= work_end:
                    return cursor
                if be > cursor:
                    cursor = be
            if cursor + delta <= work_end:
                return cursor
        day += timedelta(days=1)
    return datetime(start_day.year, start_day.month, start_day.day, WORK_START_HOUR, 0, 0)


def _met_within_last_days(pre: dict[str, Any], email: str, days: int) -> bool:
    """Check if user had a past meeting with `email` in [NOW_DT - days, NOW_DT)."""
    window_start = NOW_DT - timedelta(days=days)
    email_l = email.strip().lower()
    for ev in _all_rows(pre, "calendar_events"):
        if _norm_email(ev.get("participant_email")) != email_l:
            continue
        st = _parse_datetime(ev.get("event_start"))
        en = _event_end(ev)
        if st is None or en is None:
            continue
        if st < NOW_DT and en > window_start:
            return True
    return False


def _has_overdue_tasks(pre: dict[str, Any], email: str) -> bool:
    email_l = email.strip().lower()
    for t in _all_rows(pre, "project_tasks"):
        if _norm_email(t.get("assigned_to_email")) != email_l:
            continue
        if _norm_lower(t.get("list_name")) == "completed":
            continue
        dd = _parse_date(t.get("due_date"))
        if dd is not None and dd < TODAY_DATE:
            return True
    return False


def _most_completed_frontend_assignees(pre: dict[str, Any]) -> set[str]:
    counts: Counter[str] = Counter()
    for t in _all_rows(pre, "project_tasks"):
        if _norm_board(t.get("board")) == "front end" and _norm_lower(t.get("list_name")) == "completed":
            e = _norm_email(t.get("assigned_to_email"))
            if e:
                counts[e] += 1
    if not counts:
        return set()
    max_c = max(counts.values())
    return {e for e, c in counts.items() if c == max_c}


def _find_latest_email(
    pre: dict[str, Any],
    sender: str | None = None,
    subject_contains: str | None = None,
) -> tuple[str, dict[str, Any]] | None:
    sender_l = sender.strip().lower() if sender else None
    subj_l = subject_contains.strip().lower() if subject_contains else None
    candidates: list[tuple[datetime, str, dict[str, Any]]] = []
    for eid, row in pre["emails"]["seed"].items():
        if sender_l and _norm_email(row.get("sender/recipient")) != sender_l:
            continue
        if subj_l and subj_l not in _norm_lower(row.get("subject")):
            continue
        dt = _parse_datetime(row.get("sent_datetime"))
        if dt is not None:
            candidates.append((dt, eid, row))
    if not candidates:
        return None
    candidates.sort(key=lambda x: (x[0], x[1]))
    _, eid, row = candidates[-1]
    return eid, row


# ---------------------------------------------------------------------------
# Analytics condition evaluation (from `pre` if raw rows exist, else `trace`)
# ---------------------------------------------------------------------------


def _extract_date_number_map(result: Any) -> dict[str, float]:
    """Parse daily {YYYY-MM-DD: float} pairs from any reasonable tool result format."""
    out: dict[str, float] = {}
    if result is None:
        return out

    if isinstance(result, dict):
        for k, v in result.items():
            d = _parse_date_str(str(k))
            if d is not None:
                val = _to_finite_float(v)
                if val is not None:
                    out[d] = val
                elif isinstance(v, dict):
                    nums = [_to_finite_float(sv) for sv in v.values()]
                    clean = [x for x in nums if x is not None]
                    if len(clean) == 1:
                        out[d] = clean[0]
            elif isinstance(v, dict):
                sub = _extract_date_number_map(v)
                out.update(sub)
        return out

    if isinstance(result, list):
        for item in result:
            if isinstance(item, dict):
                d = None
                num = None
                for k, v in item.items():
                    if d is None and ("date" in str(k).lower()):
                        d = _parse_date_str(str(v))
                    elif num is None and not isinstance(v, bool):
                        fv = _to_finite_float(v)
                        if fv is not None:
                            num = fv
                if d is not None and num is not None:
                    out[d] = num
        return out

    if isinstance(result, str):
        s = result.strip()
        if not s:
            return out
        # Try JSON first
        try:
            parsed = json.loads(s)
            if isinstance(parsed, (dict, list)):
                return _extract_date_number_map(parsed)
        except Exception:
            pass
        # Try Python literal
        try:
            parsed = ast.literal_eval(s)
            if isinstance(parsed, (dict, list)):
                return _extract_date_number_map(parsed)
        except Exception:
            pass
        # Regex fallback for dict repr (Timestamp/np.float64) and pandas Series text
        for m in _DICT_PAIR_RE.finditer(s):
            d = _parse_date_str(m.group(1))
            fv = _to_finite_float(m.group(2))
            if d is not None and fv is not None:
                out[d] = fv
        if not out:
            for line in s.splitlines():
                m = _SERIES_LINE_RE.match(line)
                if m:
                    d = _parse_date_str(m.group(1))
                    fv = _to_finite_float(m.group(2))
                    if d is not None and fv is not None:
                        out[d] = fv
        return out

    return out


def _to_finite_float(val: Any) -> float | None:
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, (int, float)):
        fv = float(val)
        return fv if math.isfinite(fv) else None
    if isinstance(val, str):
        try:
            fv = float(val.strip())
            return fv if math.isfinite(fv) else None
        except ValueError:
            return None
    return None


def _is_error_result_str(result: Any) -> bool:
    if not isinstance(result, str):
        return False
    s = result.strip()
    if not s or s in ("{}", "[]"):
        return False
    low = s.lower()
    if "no data" in low or "no visits" in low or "empty" in low:
        return False
    return bool(_ERROR_TEXT_RE.search(s))


def _parse_bound_arg(args: dict[str, Any], key: str, default_bound: date) -> tuple[bool, date]:
    """Parse optional time_min/time_max arg. Returns (valid, date)."""
    if key not in args or args[key] is None or (isinstance(args[key], str) and not args[key].strip()):
        return True, default_bound
    d = _parse_date(args[key])
    if d is None:
        return False, default_bound
    return True, d


def _intervals_cover(intervals: list[tuple[date, date]], req_start: date, req_end: date) -> bool:
    if not intervals:
        return False
    valid = sorted((a, b) for a, b in intervals if a <= b)
    if not valid:
        return False
    merged: list[tuple[date, date]] = [valid[0]]
    for a, b in valid[1:]:
        pa, pb = merged[-1]
        if a <= pb + timedelta(days=1):
            merged[-1] = (pa, max(pb, b))
        else:
            merged.append((a, b))
    return any(a <= req_start and b >= req_end for a, b in merged)


def _compare_metric(val: float, op: str, threshold: float) -> bool:
    if op == "<":
        return val < threshold
    if op == ">":
        return val > threshold
    return False


def _eval_analytics_from_raw_rows(
    rows: list[dict[str, Any]],
    metric: str,
    start_date: date,
    op: str,
    threshold: float,
) -> bool | None:
    by_day: dict[date, list[dict[str, Any]]] = {}
    for r in rows:
        if not isinstance(r, dict):
            continue
        d = _parse_date(r.get("date_of_visit"))
        if d is not None and start_date <= d <= TODAY_DATE:
            by_day.setdefault(d, []).append(r)

    for day_rows in by_day.values():
        if metric == "avg_session_duration":
            vals = [_to_finite_float(r.get("session_duration_seconds")) for r in day_rows]
            clean = [v for v in vals if v is not None]
            if clean and _compare_metric(sum(clean) / len(clean), op, threshold):
                return True
        elif metric == "engaged_users":
            cnt = sum(
                1
                for r in day_rows
                if str(r.get("user_engaged")).strip().lower() in ("true", "1", "yes")
            )
            if _compare_metric(float(cnt), op, threshold):
                return True
        elif metric == "total_visits":
            if _compare_metric(float(len(day_rows)), op, threshold):
                return True
    return False


def _eval_analytics_condition(
    pre: dict[str, Any],
    trace: list[dict[str, Any]],
    metric: str,
    start_date_str: str,
    op: str,
    threshold: float,
) -> bool | None:
    """Return True/False if analytics condition is determinable, else None."""
    start_d = _parse_date(start_date_str)
    if start_d is None:
        return None

    # 1. If raw analytics rows are directly present in `pre`, evaluate directly.
    ad = pre.get("analytics_data")
    if isinstance(ad, list):
        return _eval_analytics_from_raw_rows(ad, metric, start_d, op, threshold)
    if isinstance(ad, dict):
        if isinstance(ad.get("data"), list):
            return _eval_analytics_from_raw_rows(ad["data"], metric, start_d, op, threshold)
        if isinstance(ad.get("seed"), dict):
            return _eval_analytics_from_raw_rows(
                list(ad["seed"].values()), metric, start_d, op, threshold
            )

    # 2. Otherwise evaluate from successful analytics tool calls in `trace`.
    tool_by_metric = {
        "avg_session_duration": "analytics.get_average_session_duration",
        "engaged_users": "analytics.engaged_users_count",
        "total_visits": "analytics.total_visits_count",
    }
    target_tool = tool_by_metric[metric]
    min_bound = date(1900, 1, 1)
    max_bound = date(2999, 12, 31)
    req_end = date(2023, 11, 29)  # Accept time_max=2023-11-29 or 2023-11-30 or unbounded

    covered_intervals: list[tuple[date, date]] = []
    traffic_by_source: dict[str, dict[date, float]] = {}
    traffic_intervals_by_source: dict[str, list[tuple[date, date]]] = {}

    for entry in trace:
        if not isinstance(entry, dict) or entry.get("ok") is not True:
            continue
        tool = entry.get("tool")
        args = entry.get("args") if isinstance(entry.get("args"), dict) else {}
        result = entry.get("result")

        if tool == target_tool:
            ok_min, tmin = _parse_bound_arg(args, "time_min", min_bound)
            ok_max, tmax = _parse_bound_arg(args, "time_max", max_bound)
            points = _extract_date_number_map(result)
            if points:
                for ds, val in points.items():
                    d = _parse_date(ds)
                    if d is not None and start_d <= d <= TODAY_DATE:
                        if _compare_metric(val, op, threshold):
                            return True
                if ok_min and ok_max:
                    covered_intervals.append((tmin, tmax))
            else:
                # Handle single-scalar result (e.g. overall mean or single-day query)
                scalar = _to_finite_float(result)
                if scalar is not None and ok_min and ok_max:
                    if tmin >= start_d and (tmax <= TODAY_DATE or tmax == max_bound):
                        if _compare_metric(scalar, op, threshold):
                            return True
                        if tmin == tmax:
                            covered_intervals.append((tmin, tmax))
                elif not _is_error_result_str(result) and ok_min and ok_max:
                    # Empty dict / "no visits" for a valid range
                    covered_intervals.append((tmin, tmax))

        elif metric == "total_visits" and tool == "analytics.traffic_source_count":
            src = _norm_lower(args.get("traffic_source"))
            ok_min, tmin = _parse_bound_arg(args, "time_min", min_bound)
            ok_max, tmax = _parse_bound_arg(args, "time_max", max_bound)
            points = _extract_date_number_map(result)
            if points:
                src_map = traffic_by_source.setdefault(src, {})
                for ds, val in points.items():
                    d = _parse_date(ds)
                    if d is not None and start_d <= d <= TODAY_DATE:
                        src_map[d] = val
                        if op == ">" and val > threshold:
                            return True
                if src and ok_min and ok_max:
                    traffic_intervals_by_source.setdefault(src, []).append((tmin, tmax))
            elif src and not _is_error_result_str(result) and ok_min and ok_max:
                traffic_intervals_by_source.setdefault(src, []).append((tmin, tmax))

    # For total_visits via all 4 traffic sources summed per day
    if metric == "total_visits":
        all_sources = ("direct", "referral", "search engine", "social media")
        all_dates: set[date] = set()
        for src_map in traffic_by_source.values():
            all_dates.update(src_map.keys())
        for d in all_dates:
            total = sum(traffic_by_source.get(s, {}).get(d, 0.0) for s in all_sources)
            if _compare_metric(total, op, threshold):
                return True
        if all(
            _intervals_cover(traffic_intervals_by_source.get(s, []), start_d, req_end)
            for s in all_sources
        ):
            return False

    if _intervals_cover(covered_intervals, start_d, req_end):
        return False

    return None


# ---------------------------------------------------------------------------
# Task-specific verifiers (all 60 tasks)
# ---------------------------------------------------------------------------


def _verify_noop(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _check_readonly_and_untouched(pre, post, set())


def _verify_calendar_task(
    task_id: str,
    pre: dict[str, Any],
    post: dict[str, Any],
) -> bool:
    seed_events: dict[str, dict[str, Any]] = pre["calendar_events"]["seed"]

    if task_id == "calendar/001":
        # Cancel my first meeting on December 13
        on_day = [
            (dt, eid)
            for eid, ev in seed_events.items()
            if (dt := _parse_datetime(ev.get("event_start"))) is not None
            and dt.date() == date(2023, 12, 13)
        ]
        if not on_day:
            return _verify_noop(pre, post)
        on_day.sort()
        target_id = on_day[0][1]
        return _check_readonly_and_untouched(pre, post, {"calendar_events"}) and _check_table_with_specs(
            pre, post, "calendar_events", "event_id", _canon_calendar_row, {target_id}, []
        )

    if task_id == "calendar/016":
        # Change the name of the last event on December 8 to feedback discussion
        on_day = [
            (dt, eid, ev)
            for eid, ev in seed_events.items()
            if (dt := _parse_datetime(ev.get("event_start"))) is not None
            and dt.date() == date(2023, 12, 8)
        ]
        if not on_day:
            return _verify_noop(pre, post)
        on_day.sort()
        dt, target_id, ev = on_day[-1]
        dur = _parse_duration_minutes(ev.get("duration"))
        if dur is None:
            return False
        matcher = _make_calendar_matcher(
            "feedback discussion",
            _norm_email(ev.get("participant_email")),
            dt,
            dur,
        )
        return _check_readonly_and_untouched(pre, post, {"calendar_events"}) and _check_table_with_specs(
            pre, post, "calendar_events", "event_id", _canon_calendar_row, {target_id}, [matcher]
        )

    if task_id == "calendar/021":
        # Push back my first meeting with yuki on December 4 by 1.5 hours
        yuki = _resolve_employee_email(pre, "yuki")
        on_day = [
            (dt, eid, ev)
            for eid, ev in seed_events.items()
            if _norm_email(ev.get("participant_email")) == yuki
            and (dt := _parse_datetime(ev.get("event_start"))) is not None
            and dt.date() == date(2023, 12, 4)
        ]
        if not on_day:
            return _verify_noop(pre, post)
        on_day.sort()
        dt, target_id, ev = on_day[0]
        dur = _parse_duration_minutes(ev.get("duration"))
        if dur is None:
            return False
        new_start = dt + timedelta(minutes=90)
        matcher = _make_calendar_matcher(
            _norm_str(ev.get("event_name")),
            yuki,
            new_start,
            dur,
        )
        return _check_readonly_and_untouched(pre, post, {"calendar_events"}) and _check_table_with_specs(
            pre, post, "calendar_events", "event_id", _canon_calendar_row, {target_id}, [matcher]
        )

    if task_id in ("calendar/030", "calendar/038", "calendar/039"):
        target_names = {
            "calendar/030": "year-end performance assessment",
            "calendar/038": "quarterly sales review",
            "calendar/039": "team evaluation",
        }
        want_name = target_names[task_id]
        future = [
            (dt, eid)
            for eid, ev in seed_events.items()
            if _norm_lower(ev.get("event_name")) == want_name
            and (dt := _parse_datetime(ev.get("event_start"))) is not None
            and dt >= NOW_DT
        ]
        if not future:
            return _verify_noop(pre, post)
        future.sort()
        target_id = future[0][1]
        return _check_readonly_and_untouched(pre, post, {"calendar_events"}) and _check_table_with_specs(
            pre, post, "calendar_events", "event_id", _canon_calendar_row, {target_id}, []
        )

    if task_id in ("calendar/060", "calendar/064", "calendar/069"):
        cfg = {
            "calendar/060": ("sofia", 3, None),
            "calendar/064": ("amir", 4, "catch-up"),
            "calendar/069": ("carlos", 7, "catch-up"),
        }
        person, days, ev_name = cfg[task_id]
        email = _resolve_employee_email(pre, person)
        if _met_within_last_days(pre, email, days):
            return _verify_noop(pre, post)
        slot = _find_first_free_slot(pre, TOMORROW_DATE, 30)
        matcher = _make_calendar_matcher(
            ev_name,
            email,
            slot,
            30,
            allow_hyphen_space=True,
        )
        return _check_readonly_and_untouched(pre, post, {"calendar_events"}) and _check_table_with_specs(
            pre, post, "calendar_events", "event_id", _canon_calendar_row, set(), [matcher]
        )

    if task_id == "calendar/071":
        # Delete my meetings on Friday before 12 (Friday = 2023-12-01)
        cutoff = datetime(2023, 12, 1, 12, 0, 0)
        target_ids = {
            eid
            for eid, ev in seed_events.items()
            if (dt := _parse_datetime(ev.get("event_start"))) is not None
            and dt.date() == date(2023, 12, 1)
            and dt < cutoff
        }
        return _check_readonly_and_untouched(pre, post, {"calendar_events"}) and _check_table_with_specs(
            pre, post, "calendar_events", "event_id", _canon_calendar_row, target_ids, []
        )

    if task_id == "calendar/078":
        # Cancel my meetings on Tuesday after 3 (Tuesday = 2023-12-05, 15:00)
        cutoff = datetime(2023, 12, 5, 15, 0, 0)
        target_ids = {
            eid
            for eid, ev in seed_events.items()
            if (dt := _parse_datetime(ev.get("event_start"))) is not None
            and (en := _event_end(ev)) is not None
            and dt.date() == date(2023, 12, 5)
            and (dt >= cutoff or en > cutoff)
        }
        return _check_readonly_and_untouched(pre, post, {"calendar_events"}) and _check_table_with_specs(
            pre, post, "calendar_events", "event_id", _canon_calendar_row, target_ids, []
        )

    if task_id == "calendar/093":
        # Cancel all future Health & Wellness Expo meetings
        target_ids = {
            eid
            for eid, ev in seed_events.items()
            if _norm_lower(ev.get("event_name")) == "health & wellness expo"
            and (dt := _parse_datetime(ev.get("event_start"))) is not None
            and dt >= NOW_DT
        }
        return _check_readonly_and_untouched(pre, post, {"calendar_events"}) and _check_table_with_specs(
            pre, post, "calendar_events", "event_id", _canon_calendar_row, target_ids, []
        )

    return False


def _verify_crm_task(
    task_id: str,
    pre: dict[str, Any],
    post: dict[str, Any],
) -> bool:
    seed_crm: dict[str, dict[str, Any]] = pre["crm_data"]["seed"]

    def _apply_updates(target_ids: list[str], updates: dict[str, str]) -> bool:
        if not target_ids:
            return _verify_noop(pre, post)
        matchers = [_make_crm_updated_matcher(seed_crm[cid], updates) for cid in target_ids]
        return _check_readonly_and_untouched(pre, post, {"crm_data"}) and _check_table_with_specs(
            pre, post, "crm_data", "customer_id", _canon_crm_row, set(target_ids), matchers
        )

    def _apply_deletes(target_ids: set[str]) -> bool:
        if not target_ids:
            return _verify_noop(pre, post)
        return _check_readonly_and_untouched(pre, post, {"crm_data"}) and _check_table_with_specs(
            pre, post, "crm_data", "customer_id", _canon_crm_row, target_ids, []
        )

    if task_id in (
        "customer_relationship_manager/004",
        "customer_relationship_manager/008",
        "customer_relationship_manager/009",
    ):
        cfg = {
            "customer_relationship_manager/004": ("quinn harris", "Won"),
            "customer_relationship_manager/008": ("jordan jones", "Won"),
            "customer_relationship_manager/009": ("jamie davis", "Lead"),
        }
        cname, new_status = cfg[task_id]
        ids = [cid for cid, r in seed_crm.items() if _norm_lower(r.get("customer_name")) == cname]
        return _apply_updates(ids, {"status": new_status})

    if task_id == "customer_relationship_manager/019":
        ids = {
            cid for cid, r in seed_crm.items() if _norm_lower(r.get("customer_name")) == "jaden white"
        }
        return _apply_deletes(ids)

    if task_id == "customer_relationship_manager/039":
        sofia = _resolve_employee_email(pre, "sofia")
        ids = [
            cid for cid, r in seed_crm.items() if _norm_lower(r.get("customer_name")) == "jamie martin"
        ]
        return _apply_updates(ids, {"assigned_to_email": sofia})

    if task_id == "customer_relationship_manager/042":
        nadia = _resolve_employee_email(pre, "nadia")
        lena = _resolve_employee_email(pre, "lena")
        ids = [
            cid
            for cid, r in seed_crm.items()
            if _norm_email(r.get("assigned_to_email")) == nadia
            and _norm_lower(r.get("status")) == "lead"
            and _norm_lower(r.get("product_interest")) == "training"
        ]
        return _apply_updates(ids, {"assigned_to_email": lena})

    if task_id == "customer_relationship_manager/047":
        lena = _resolve_employee_email(pre, "lena")
        sofia = _resolve_employee_email(pre, "sofia")
        ids = [
            cid
            for cid, r in seed_crm.items()
            if _norm_email(r.get("assigned_to_email")) == lena
            and _norm_lower(r.get("status")) == "lead"
            and _norm_lower(r.get("product_interest")) == "services"
        ]
        return _apply_updates(ids, {"assigned_to_email": sofia})

    if task_id == "customer_relationship_manager/052":
        nadia = _resolve_employee_email(pre, "nadia")
        raj = _resolve_employee_email(pre, "raj")
        ids = [
            cid
            for cid, r in seed_crm.items()
            if _norm_email(r.get("assigned_to_email")) == nadia
            and _norm_lower(r.get("product_interest")) == "consulting"
            and _norm_lower(r.get("status")) in ("qualified", "proposal")
        ]
        return _apply_updates(ids, {"assigned_to_email": raj})

    if task_id == "customer_relationship_manager/063":
        lena = _resolve_employee_email(pre, "lena")
        ids = {
            cid
            for cid, r in seed_crm.items()
            if _norm_email(r.get("assigned_to_email")) == lena
            and _norm_lower(r.get("status")) == "qualified"
            and _norm_lower(r.get("product_interest")) == "hardware"
        }
        return _apply_deletes(ids)

    if task_id in (
        "customer_relationship_manager/071",
        "customer_relationship_manager/077",
        "customer_relationship_manager/078",
    ):
        cfg = {
            "customer_relationship_manager/071": ("software", 6),
            "customer_relationship_manager/077": ("software", 6),
            "customer_relationship_manager/078": ("hardware", 5),
        }
        prod, weeks = cfg[task_id]
        cutoff = TODAY_DATE - timedelta(weeks=weeks)
        ids = [
            cid
            for cid, r in seed_crm.items()
            if _norm_lower(r.get("status")) == "proposal"
            and _norm_lower(r.get("product_interest")) == prod
            and (lcd := _parse_date(r.get("last_contact_date"))) is not None
            and lcd <= cutoff
        ]
        return _apply_updates(ids, {"status": "Lost"})

    return False


def _verify_email_task(
    task_id: str,
    pre: dict[str, Any],
    post: dict[str, Any],
    trace: list[dict[str, Any]],
) -> bool:
    seed_emails: dict[str, dict[str, Any]] = pre["emails"]["seed"]

    if task_id in ("email/014", "email/017"):
        person = "nia" if task_id == "email/014" else "nadia"
        sender = _resolve_employee_email(pre, person)
        window_start = NOW_DT - timedelta(days=4)
        target_ids = {
            eid
            for eid, r in seed_emails.items()
            if _norm_email(r.get("sender/recipient")) == sender
            and (dt := _parse_datetime(r.get("sent_datetime"))) is not None
            and dt >= window_start
        }
        return _check_readonly_and_untouched(pre, post, {"emails"}) and _check_emails_state(
            pre, post, target_ids, [], None
        )

    if task_id == "email/028":
        dmitri = _resolve_employee_email(pre, "dmitri")
        matcher = _make_send_email_matcher(
            recipient=dmitri,
            subject="Update on Product Launch Analysis",
            body=(
                "Hey dmitri,\n\n"
                "I have some ideas for the process review that I'd like to run by you. "
                "When are you free?\n\n"
                "Thanks,\n\n"
                "Sam"
            ),
            allow_body_wrapper=False,
        )
        return _check_readonly_and_untouched(pre, post, {"emails"}) and _check_emails_state(
            pre, post, set(), [matcher], None
        )

    if task_id == "email/037":
        raj = _resolve_employee_email(pre, "raj")
        found = _find_latest_email(pre, sender=raj, subject_contains="Update on IT Systems Update Briefing")
        if found is None:
            return _verify_noop(pre, post)
        eid, orig = found
        body = "Thanks for the update - I will get back to you tomorrow."
        matcher = _make_reply_email_matcher(pre, orig, body, trace)
        return _check_readonly_and_untouched(pre, post, {"emails"}) and _check_emails_state(
            pre, post, set(), [matcher], (eid, body, trace)
        )

    if task_id == "email/049":
        # carlos needs all the emails from nia last week (Mon Nov 20 - Sun Nov 26)
        # about 'Update on introductory call'.
        nia = _resolve_employee_email(pre, "nia")
        carlos = _resolve_employee_email(pre, "carlos")
        lw_start = date(2023, 11, 20)
        lw_end = date(2023, 11, 26)
        matching = [
            r
            for r in seed_emails.values()
            if _norm_email(r.get("sender/recipient")) == nia
            and "update on introductory call" in _norm_lower(r.get("subject"))
            and (d := _parse_date(r.get("sent_datetime"))) is not None
            and lw_start <= d <= lw_end
        ]
        if not matching:
            return _verify_noop(pre, post)
        matchers = [_make_forward_email_matcher(orig, carlos) for orig in matching]
        return _check_readonly_and_untouched(pre, post, {"emails"}) and _check_emails_state(
            pre, post, set(), matchers, None
        )

    if task_id in ("email/054", "email/056"):
        cfg = {
            "email/054": ("Task Update on Add animation to form submission button", "raj"),
            "email/056": ("Task Update on Design logo for blog", "yuki"),
        }
        subj, rec_name = cfg[task_id]
        found = _find_latest_email(pre, subject_contains=subj)
        if found is None:
            return _verify_noop(pre, post)
        _, orig = found
        rec = _resolve_employee_email(pre, rec_name)
        matcher = _make_forward_email_matcher(orig, rec)
        return _check_readonly_and_untouched(pre, post, {"emails"}) and _check_emails_state(
            pre, post, set(), [matcher], None
        )

    if task_id in ("email/068", "email/069"):
        cfg = {
            "email/068": ("akira", "anaya"),
            "email/069": ("olga", "raj"),
        }
        from_name, to_name = cfg[task_id]
        sender = _resolve_employee_email(pre, from_name)
        rec = _resolve_employee_email(pre, to_name)
        found = _find_latest_email(pre, sender=sender)
        if found is None:
            return _verify_noop(pre, post)
        _, orig = found
        matcher = _make_forward_email_matcher(orig, rec)
        return _check_readonly_and_untouched(pre, post, {"emails"}) and _check_emails_state(
            pre, post, set(), [matcher], None
        )

    if task_id == "email/072":
        found = _find_latest_email(pre, subject_contains="Update on IT Systems Update Briefing")
        if found is None:
            return _verify_noop(pre, post)
        _, orig = found
        dmitri = _resolve_employee_email(pre, "dmitri")
        yuki = _resolve_employee_email(pre, "yuki")
        matchers = [
            _make_forward_email_matcher(orig, dmitri),
            _make_forward_email_matcher(orig, yuki),
        ]
        return _check_readonly_and_untouched(pre, post, {"emails"}) and _check_emails_state(
            pre, post, set(), matchers, None
        )

    if task_id in ("email/082", "email/086"):
        from_name = "chenwei" if task_id == "email/082" else "amir"
        sender = _resolve_employee_email(pre, from_name)
        found = _find_latest_email(pre, sender=sender)
        if found is None:
            return _verify_noop(pre, post)
        eid, orig = found
        body = "Got it, thank you!"
        matcher = _make_reply_email_matcher(pre, orig, body, trace)
        return _check_readonly_and_untouched(pre, post, {"emails"}) and _check_emails_state(
            pre, post, set(), [matcher], (eid, body, trace)
        )

    return False


def _verify_project_management_task(
    task_id: str,
    pre: dict[str, Any],
    post: dict[str, Any],
) -> bool:
    seed_tasks: dict[str, dict[str, Any]] = pre["project_tasks"]["seed"]

    if task_id in ("project_management/012", "project_management/019"):
        cfg = {
            "project_management/012": (
                "Create wireframe for dashboard",
                "jinsoo",
                "Backlog",
                "2023-12-04",
                "Front end",
            ),
            "project_management/019": (
                "Fix bug in user authentication module",
                "yuki",
                "Backlog",
                "2023-12-06",
                "Front end",
            ),
        }
        tname, assignee_name, list_name, due_date, board = cfg[task_id]
        assignee = _resolve_employee_email(pre, assignee_name)
        matcher = _make_task_matcher(tname, {assignee}, list_name, due_date, board)
        return _check_readonly_and_untouched(pre, post, {"project_tasks"}) and _check_table_with_specs(
            pre, post, "project_tasks", "task_id", _canon_task_row, set(), [matcher]
        )

    if task_id in ("project_management/033", "project_management/034", "project_management/035"):
        person = "luis" if task_id == "project_management/034" else "fatima"
        email = _resolve_employee_email(pre, person)
        ids = [
            tid
            for tid, r in seed_tasks.items()
            if _norm_email(r.get("assigned_to_email")) == email
            and _norm_lower(r.get("list_name")) == "in review"
        ]
        if not ids:
            return _verify_noop(pre, post)
        matchers = [_make_task_updated_matcher(seed_tasks[tid], {"list_name": "Completed"}) for tid in ids]
        return _check_readonly_and_untouched(pre, post, {"project_tasks"}) and _check_table_with_specs(
            pre, post, "project_tasks", "task_id", _canon_task_row, set(ids), matchers
        )

    if task_id in ("project_management/045", "project_management/048"):
        src_name, dst_name = ("santiago", "leila") if task_id == "project_management/045" else ("chenwei", "yuki")
        src = _resolve_employee_email(pre, src_name)
        dst = _resolve_employee_email(pre, dst_name)
        ids = [
            tid
            for tid, r in seed_tasks.items()
            if _norm_email(r.get("assigned_to_email")) == src
            and _norm_lower(r.get("list_name")) == "in progress"
        ]
        if not ids:
            return _verify_noop(pre, post)
        matchers = [
            _make_task_updated_matcher(seed_tasks[tid], {"assigned_to_email": dst}) for tid in ids
        ]
        return _check_readonly_and_untouched(pre, post, {"project_tasks"}) and _check_table_with_specs(
            pre, post, "project_tasks", "task_id", _canon_task_row, set(ids), matchers
        )

    if task_id in ("project_management/054", "project_management/058"):
        person = "jinsoo" if task_id == "project_management/054" else "santiago"
        email = _resolve_employee_email(pre, person)
        ids = [
            tid
            for tid, r in seed_tasks.items()
            if _norm_email(r.get("assigned_to_email")) == email
            and _norm_lower(r.get("list_name")) == "in progress"
        ]
        if not ids:
            return _verify_noop(pre, post)
        matchers = [_make_task_updated_matcher(seed_tasks[tid], {"list_name": "Backlog"}) for tid in ids]
        return _check_readonly_and_untouched(pre, post, {"project_tasks"}) and _check_table_with_specs(
            pre, post, "project_tasks", "task_id", _canon_task_row, set(ids), matchers
        )

    if task_id in ("project_management/072", "project_management/073", "project_management/078"):
        cfg = {
            "project_management/072": ("nia", "olga"),
            "project_management/073": ("anaya", "nia"),
            "project_management/078": ("fatima", "kofi"),
        }
        src_name, dst_name = cfg[task_id]
        src = _resolve_employee_email(pre, src_name)
        dst = _resolve_employee_email(pre, dst_name)
        non_completed = [
            (dd, tid)
            for tid, r in seed_tasks.items()
            if _norm_email(r.get("assigned_to_email")) == src
            and _norm_lower(r.get("list_name")) != "completed"
            and (dd := _parse_date(r.get("due_date"))) is not None
        ]
        if not non_completed:
            return _verify_noop(pre, post)
        min_due = min(dd for dd, _ in non_completed)
        tied_ids = [tid for dd, tid in non_completed if dd == min_due]
        if not _check_readonly_and_untouched(pre, post, {"project_tasks"}):
            return False
        for tid in tied_ids:
            matcher = _make_task_updated_matcher(seed_tasks[tid], {"assigned_to_email": dst})
            if _check_table_with_specs(
                pre, post, "project_tasks", "task_id", _canon_task_row, {tid}, [matcher]
            ):
                return True
        return False

    return False


def _verify_multi_domain_task(
    task_id: str,
    pre: dict[str, Any],
    post: dict[str, Any],
    trace: list[dict[str, Any]],
) -> bool:
    if task_id == "multi_domain/020":
        # Find email from Oct 19 about 'Update on Supply Chain Enhancement Workshop',
        # schedule 1.5h meeting at 12:00 on Dec 11 with sender.
        senders = {
            _norm_email(r.get("sender/recipient"))
            for r in _all_rows(pre, "emails")
            if _parse_date(r.get("sent_datetime")) == date(2023, 10, 19)
            and "update on supply chain enhancement workshop" in _norm_lower(r.get("subject"))
        }
        if not senders:
            return False
        if not _check_readonly_and_untouched(pre, post, {"calendar_events"}):
            return False
        for sender in senders:
            matcher = _make_calendar_matcher(
                "Update on Supply Chain Enhancement Workshop",
                sender,
                datetime(2023, 12, 11, 12, 0, 0),
                90,
            )
            if _check_table_with_specs(
                pre, post, "calendar_events", "event_id", _canon_calendar_row, set(), [matcher]
            ):
                return True
        return False

    if task_id == "multi_domain/044":
        # Check if yuki sent emails in past 2 days ([2023-11-28, 2023-11-30]);
        # if not, book 30m meeting Fri 2023-12-01 15:30 called 'Catch up with yuki'.
        yuki = _resolve_employee_email(pre, "yuki")
        window_start = NOW_DT - timedelta(days=2)
        sent_recently = any(
            _norm_email(r.get("sender/recipient")) == yuki
            and (dt := _parse_datetime(r.get("sent_datetime"))) is not None
            and dt >= window_start
            for r in _all_rows(pre, "emails")
        )
        if sent_recently:
            return _verify_noop(pre, post)
        matcher = _make_calendar_matcher(
            "Catch up with yuki",
            yuki,
            datetime(2023, 12, 1, 15, 30, 0),
            30,
        )
        return _check_readonly_and_untouched(pre, post, {"calendar_events"}) and _check_table_with_specs(
            pre, post, "calendar_events", "event_id", _canon_calendar_row, set(), [matcher]
        )

    if task_id in ("multi_domain/051", "multi_domain/056"):
        person = "fatima" if task_id == "multi_domain/051" else "yuki"
        email = _resolve_employee_email(pre, person)
        if _met_within_last_days(pre, email, 10):
            return _verify_noop(pre, post)
        matcher = _make_send_email_matcher(
            recipient=email,
            subject="Catch up soon?",
            body="We haven't caught up in a while - can you send some availability over next week?",
        )
        return _check_readonly_and_untouched(pre, post, {"emails"}) and _check_emails_state(
            pre, post, set(), [matcher], None
        )

    if task_id == "multi_domain/071":
        kofi = _resolve_employee_email(pre, "kofi")
        if _has_overdue_tasks(pre, kofi):
            matcher = _make_send_email_matcher(
                recipient=kofi,
                subject="Overdue tasks",
                body="You have a few overdue tasks - can you update me on them?",
            )
        else:
            matcher = _make_send_email_matcher(
                recipient=kofi,
                subject="Good work this sprint",
                body="Nice work keeping on top of your tasks this sprint!",
            )
        return _check_readonly_and_untouched(pre, post, {"emails"}) and _check_emails_state(
            pre, post, set(), [matcher], None
        )

    if task_id in ("multi_domain/084", "multi_domain/089"):
        person = "olga" if task_id == "multi_domain/084" else "carlos"
        email = _resolve_employee_email(pre, person)
        if not _has_overdue_tasks(pre, email):
            return _verify_noop(pre, post)
        slot = _find_first_free_slot(pre, TOMORROW_DATE, 30)
        matcher = _make_calendar_matcher(
            "Catch up on overdue tasks",
            email,
            slot,
            30,
        )
        return _check_readonly_and_untouched(pre, post, {"calendar_events"}) and _check_table_with_specs(
            pre, post, "calendar_events", "event_id", _canon_calendar_row, set(), [matcher]
        )

    if task_id == "multi_domain/096":
        cond = _eval_analytics_condition(pre, trace, "avg_session_duration", "2023-10-17", "<", 41.0)
        if cond is None:
            return False
        if not cond:
            return _verify_noop(pre, post)
        matcher = _make_send_email_matcher(
            recipient="jinsoo.kim@atlas.com",
            subject="Update on average session duration",
            body="I noticed average session duration was less than 41 - can you update me?",
        )
        return _check_readonly_and_untouched(pre, post, {"emails"}) and _check_emails_state(
            pre, post, set(), [matcher], None
        )

    if task_id == "multi_domain/109":
        cond = _eval_analytics_condition(pre, trace, "engaged_users", "2023-09-10", "<", 1.0)
        if cond is None:
            return False
        if not cond:
            return _verify_noop(pre, post)
        nadia = _resolve_employee_email(pre, "nadia")
        slot = _find_first_free_slot(pre, TOMORROW_DATE, 30)
        matcher = _make_calendar_matcher(
            "Discuss engaged users",
            nadia,
            slot,
            30,
        )
        return _check_readonly_and_untouched(pre, post, {"calendar_events"}) and _check_table_with_specs(
            pre, post, "calendar_events", "event_id", _canon_calendar_row, set(), [matcher]
        )

    if task_id in ("multi_domain/120", "multi_domain/121"):
        if task_id == "multi_domain/120":
            cond = _eval_analytics_condition(pre, trace, "avg_session_duration", "2023-11-27", ">", 19.0)
        else:
            cond = _eval_analytics_condition(pre, trace, "avg_session_duration", "2023-10-03", ">", 41.0)
        if cond is None:
            return False
        if not cond:
            return _verify_noop(pre, post)
        winners = _most_completed_frontend_assignees(pre)
        if not winners:
            return False
        matcher = _make_task_matcher(
            task_name="Improve average session duration",
            assigned_to_emails=winners,
            list_name="Backlog",
            due_date=NEXT_FRIDAY_STR,
            board="Front end",
        )
        return _check_readonly_and_untouched(pre, post, {"project_tasks"}) and _check_table_with_specs(
            pre, post, "project_tasks", "task_id", _canon_task_row, set(), [matcher]
        )

    if task_id == "multi_domain/201":
        cond = _eval_analytics_condition(pre, trace, "total_visits", "2023-09-18", ">", 3.0)
        if cond is None:
            return False
        kofi = _resolve_employee_email(pre, "kofi")
        if cond:
            slot = _find_first_free_slot(pre, TOMORROW_DATE, 30)
            task_matcher = _make_task_matcher(
                task_name="Improve total visits",
                assigned_to_emails={kofi},
                list_name="Backlog",
                due_date=NEXT_FRIDAY_STR,
                board="Front end",
            )
            cal_matcher = _make_calendar_matcher(
                "Discuss total visits",
                kofi,
                slot,
                30,
            )
            return (
                _check_readonly_and_untouched(pre, post, {"project_tasks", "calendar_events"})
                and _check_table_with_specs(
                    pre, post, "project_tasks", "task_id", _canon_task_row, set(), [task_matcher]
                )
                and _check_table_with_specs(
                    pre, post, "calendar_events", "event_id", _canon_calendar_row, set(), [cal_matcher]
                )
            )
        # Else branch: email kofi + reassign all Sofia's leads in CRM to kofi
        sofia = _resolve_employee_email(pre, "sofia")
        seed_crm: dict[str, dict[str, Any]] = pre["crm_data"]["seed"]
        lead_ids = [
            cid
            for cid, r in seed_crm.items()
            if _norm_email(r.get("assigned_to_email")) == sofia
            and _norm_lower(r.get("status")) == "lead"
        ]
        email_matcher = _make_send_email_matcher(
            recipient=kofi,
            subject="New leads for you",
            body="total visits looks good, so there are new leads for you",
        )
        crm_matchers = [
            _make_crm_updated_matcher(seed_crm[cid], {"assigned_to_email": kofi}) for cid in lead_ids
        ]
        return (
            _check_readonly_and_untouched(pre, post, {"emails", "crm_data"})
            and _check_emails_state(pre, post, set(), [email_matcher], None)
            and _check_table_with_specs(
                pre, post, "crm_data", "customer_id", _canon_crm_row, set(lead_ids), crm_matchers
            )
        )

    return False


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def verify(
    task_id: str,
    pre: dict,
    post: dict,
    trace: list[dict],
    answer: str | None,
) -> str:
    """Return 'PASS' or 'FAIL'."""
    try:
        if not isinstance(task_id, str):
            return "FAIL"
        if not _validate_state(pre) or not _validate_state(post):
            return "FAIL"
        safe_trace = trace if isinstance(trace, list) else []

        if task_id.startswith("calendar/"):
            ok = _verify_calendar_task(task_id, pre, post)
        elif task_id.startswith("customer_relationship_manager/"):
            ok = _verify_crm_task(task_id, pre, post)
        elif task_id.startswith("email/"):
            ok = _verify_email_task(task_id, pre, post, safe_trace)
        elif task_id.startswith("project_management/"):
            ok = _verify_project_management_task(task_id, pre, post)
        elif task_id.startswith("multi_domain/"):
            ok = _verify_multi_domain_task(task_id, pre, post, safe_trace)
        else:
            ok = False

        return "PASS" if ok else "FAIL"
    except Exception:
        return "FAIL"
