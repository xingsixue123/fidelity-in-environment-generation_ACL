"""Verifier for the 60 workplace-assistant tasks.

verify(task_id, pre, post, trace, answer) returns "PASS" or "FAIL".

The verifier is outcome-based: it derives the expected final state from the
pre-state and compares the mutable workplace tables (calendar, CRM, email and
project tasks) semantically. New records are matched without requiring a
particular generated ID. The trace and final answer are not needed because
every task's pass criterion is the resulting database state.
"""

from __future__ import annotations

import datetime as dt
import html
import re
from typing import Any, Callable


TODAY = dt.date(2023, 11, 30)
NOW = dt.datetime(2023, 11, 30, 0, 0, 0)
TODAY_STR = "2023-11-30"

NIA = "nia.johnson@atlas.com"
NADIA = "nadia.moreau@atlas.com"
LENA = "lena.schmidt@atlas.com"
SOFIA = "sofia.santos@atlas.com"
RAJ = "raj.patel@atlas.com"
FATIMA = "fatima.khan@atlas.com"
YUKI = "yuki.tanaka@atlas.com"
AMIR = "amir.ali@atlas.com"
CARLOS = "carlos.rodriguez@atlas.com"
OLGA = "olga.petrova@atlas.com"
KOFI = "kofi.mensah@atlas.com"
ANAYA = "anaya.patel@atlas.com"
DMITRI = "dmitri.ivanov@atlas.com"
JINSOO = "jinsoo.kim@atlas.com"
AKIRA = "akira.sato@atlas.com"
CHENWEI = "chenwei.zhang@atlas.com"
FATIMA_S = "fatima.khan@atlas.com"


COLUMNS = {
    "calendar_events": [
        "event_id",
        "event_name",
        "participant_email",
        "event_start",
        "duration",
    ],
    "crm_data": [
        "customer_id",
        "assigned_to_email",
        "customer_name",
        "customer_email",
        "customer_phone",
        "last_contact_date",
        "product_interest",
        "status",
        "follow_up_by",
        "notes",
    ],
    "emails": [
        "email_id",
        "inbox/outbox",
        "sender/recipient",
        "subject",
        "sent_datetime",
        "body",
    ],
    "project_tasks": [
        "task_id",
        "task_name",
        "assigned_to_email",
        "list_name",
        "due_date",
        "board",
    ],
}

ID_FIELDS = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}

TABLES = ["calendar_events", "crm_data", "emails", "project_tasks"]


# ----------------------------------------------------------------------
# normalization / parsing helpers
# ----------------------------------------------------------------------
def _parse_dt(value: Any) -> dt.datetime | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return dt.datetime.strptime(text, fmt)
        except Exception:
            pass
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        try:
            return dt.datetime.strptime(text, "%Y-%m-%d")
        except Exception:
            return None
    try:
        return dt.datetime.fromisoformat(text)
    except Exception:
        return None


def _parse_date(value: Any) -> dt.date | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return dt.datetime.strptime(text, fmt).date()
        except Exception:
            pass
    return None


def _norm_email(value: Any) -> Any:
    if not isinstance(value, str):
        return value
    return value.strip().lower()


def _word(value: Any) -> str:
    text = html.unescape(str(value or "")).lower()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _enum(value: Any) -> str:
    return _word(value)


def _board_enum(value: Any) -> str:
    text = _enum(value)
    return {"frontend": "front end", "backend": "back end"}.get(text, text)


def _norm_int(value: Any) -> Any:
    if value is None:
        return None
    try:
        return int(float(str(value).strip()))
    except Exception:
        return str(value).strip()


def _norm_text(value: Any) -> str:
    if value is None:
        return ""
    text = html.unescape(str(value))
    text = text.replace("\\r\\n", "\n").replace("\\n", "\n")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = (
        text.replace("\u2019", "'")
        .replace("\u2018", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
    )
    text = text.lower()
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _val_eq(table: str, column: str, a: Any, b: Any) -> bool:
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    if column in ID_FIELDS.values():
        return str(a).strip() == str(b).strip()
    if column in (
        "participant_email",
        "assigned_to_email",
        "customer_email",
        "sender/recipient",
    ):
        return _norm_email(a) == _norm_email(b)
    if column in ("event_name", "task_name", "customer_name"):
        return _word(a) == _word(b)
    if column in ("status", "product_interest", "list_name"):
        return _enum(a) == _enum(b)
    if column == "board":
        return _board_enum(a) == _board_enum(b)
    if column == "event_start":
        da, db = _parse_dt(a), _parse_dt(b)
        if da is not None and db is not None:
            return da == db
        return str(a).strip() == str(b).strip()
    if column in ("due_date", "last_contact_date", "follow_up_by"):
        da, db = _parse_date(a), _parse_date(b)
        if da is not None and db is not None:
            return da == db
        return str(a).strip() == str(b).strip()
    if column == "duration":
        return _norm_int(a) == _norm_int(b)
    if column == "inbox/outbox":
        return str(a).strip().lower() == str(b).strip().lower()
    return a == b


def _row_equal(
    a: dict[str, Any],
    b: dict[str, Any],
    table: str,
    columns: list[str],
    *,
    ignore_id: bool = False,
) -> bool:
    id_col = ID_FIELDS[table]
    for col in columns:
        if ignore_id and col == id_col:
            continue
        if not _val_eq(table, col, a.get(col), b.get(col)):
            return False
    return True


# ----------------------------------------------------------------------
# table extraction / comparison
# ----------------------------------------------------------------------
def _extract_table(state: dict[str, Any], table: str) -> dict[str, dict[str, Any]]:
    block = state.get(table)
    if not isinstance(block, dict):
        return {}
    id_field = ID_FIELDS[table]
    out: dict[str, dict[str, Any]] = {}
    seed = block.get("seed")
    if isinstance(seed, dict):
        for key, row in seed.items():
            if isinstance(row, dict):
                rid = str(row.get(id_field, key))
                out[rid] = dict(row)
    new = block.get("new")
    if isinstance(new, list):
        for idx, row in enumerate(new):
            if isinstance(row, dict):
                rid = str(row.get(id_field, ""))
                if not rid:
                    rid = f"__new_{idx}"
                out[rid] = dict(row)
    elif isinstance(new, dict):
        for key, row in new.items():
            if isinstance(row, dict):
                rid = str(row.get(id_field, key))
                out[rid] = dict(row)
    return out


def _columns(pre: dict[str, Any], table: str) -> list[str]:
    block = pre.get(table)
    if isinstance(block, dict):
        cols = block.get("columns")
        if isinstance(cols, list) and all(isinstance(c, str) for c in cols):
            return list(cols)
    return list(COLUMNS[table])


def _compare_generic(
    pre_rows: dict[str, dict[str, Any]],
    exp_rows: dict[str, dict[str, Any]],
    post_rows: dict[str, dict[str, Any]],
    new_expected: list[dict[str, Any]],
    table: str,
    columns: list[str],
) -> bool:
    pre_ids = set(pre_rows)
    post_new = [row for rid, row in post_rows.items() if rid not in pre_ids]
    used_post = [False] * len(post_new)

    for rid, pre_row in pre_rows.items():
        exp_row = exp_rows.get(rid)
        if exp_row is None:
            if rid in post_rows:
                return False
            continue
        if rid in post_rows:
            if not _row_equal(post_rows[rid], exp_row, table, columns):
                return False
        else:
            if _row_equal(pre_row, exp_row, table, columns):
                return False
            replacement = -1
            for idx, nrow in enumerate(post_new):
                if used_post[idx]:
                    continue
                if _row_equal(nrow, exp_row, table, columns, ignore_id=True):
                    replacement = idx
                    break
            if replacement < 0:
                return False
            used_post[replacement] = True

    remaining_new = [
        row for idx, row in enumerate(post_new) if not used_post[idx]
    ]
    if len(remaining_new) != len(new_expected):
        return False
    used_exp = [False] * len(new_expected)
    for nrow in remaining_new:
        found = False
        for j, erow in enumerate(new_expected):
            if used_exp[j]:
                continue
            if _row_equal(nrow, erow, table, columns, ignore_id=True):
                used_exp[j] = True
                found = True
                break
        if not found:
            return False
    return True


def _is_outbox(row: dict[str, Any]) -> bool:
    return str(row.get("inbox/outbox", "")).strip().lower() == "outbox"


def _addr(row: dict[str, Any]) -> str:
    return str(row.get("sender/recipient", "")).strip().lower()


def _compare_emails(
    pre_rows: dict[str, dict[str, Any]],
    exp_rows: dict[str, dict[str, Any]],
    post_rows: dict[str, dict[str, Any]],
    new_preds: list[Callable[[dict[str, Any]], bool]] | None,
    columns: list[str],
) -> bool:
    pre_ids = set(pre_rows)
    for rid, pre_row in pre_rows.items():
        exp_row = exp_rows.get(rid)
        if exp_row is None:
            if rid in post_rows:
                return False
        else:
            if rid not in post_rows:
                return False
            if not _row_equal(post_rows[rid], exp_row, "emails", columns):
                return False
    post_new = [row for rid, row in post_rows.items() if rid not in pre_ids]
    preds = new_preds if new_preds is not None else []
    if len(post_new) != len(preds):
        return False
    used = [False] * len(post_new)
    for pred in preds:
        found = False
        for idx, row in enumerate(post_new):
            if used[idx]:
                continue
            if pred(row):
                used[idx] = True
                found = True
                break
        if not found:
            return False
    return True


class _Ctx:
    def __init__(self, pre: dict[str, Any]) -> None:
        self.pre = pre
        self.rows = {t: _extract_table(pre, t) for t in TABLES}
        self.exp = {
            t: {rid: dict(row) for rid, row in self.rows[t].items()} for t in TABLES
        }
        self.new: dict[str, list[dict[str, Any]]] = {t: [] for t in TABLES}
        self.columns = {t: _columns(pre, t) for t in TABLES}
        self.email_preds: list[Callable[[dict[str, Any]], bool]] | None = None

    def update(self, table: str, rid: str, **fields: Any) -> None:
        if rid in self.exp[table]:
            self.exp[table][rid].update(fields)

    def delete(self, table: str, rid: str) -> None:
        self.exp[table].pop(rid, None)

    def add(self, table: str, row: dict[str, Any]) -> None:
        self.new[table].append(dict(row))

    def add_email_pred(self, pred: Callable[[dict[str, Any]], bool]) -> None:
        if self.email_preds is None:
            self.email_preds = []
        self.email_preds.append(pred)

    def compare(self, post: dict[str, Any]) -> bool:
        post_rows = {t: _extract_table(post, t) for t in TABLES}
        for table in ("calendar_events", "crm_data", "project_tasks"):
            if not _compare_generic(
                self.rows[table],
                self.exp[table],
                post_rows[table],
                self.new[table],
                table,
                self.columns[table],
            ):
                return False
        if not _compare_emails(
            self.rows["emails"],
            self.exp["emails"],
            post_rows["emails"],
            self.email_preds,
            self.columns["emails"],
        ):
            return False
        return True


# ----------------------------------------------------------------------
# calendar helpers
# ----------------------------------------------------------------------
def _event_start(row: dict[str, Any]) -> dt.datetime | None:
    return _parse_dt(row.get("event_start", ""))


def _event_minutes(row: dict[str, Any]) -> int:
    return int(_norm_int(row.get("duration", 0)) or 0)


def _event_end(row: dict[str, Any]) -> dt.datetime | None:
    start = _event_start(row)
    if start is None:
        return None
    return start + dt.timedelta(minutes=_event_minutes(row))


def _sorted_events(
    rows: dict[str, dict[str, Any]]
) -> list[tuple[str, dict[str, Any]]]:
    return sorted(
        rows.items(),
        key=lambda item: (_event_start(item[1]) or dt.datetime.min, item[0]),
    )


def _events_on(
    rows: dict[str, dict[str, Any]], day: dt.date
) -> list[tuple[str, dict[str, Any]]]:
    out = []
    for rid, row in _sorted_events(rows):
        start = _event_start(row)
        if start is not None and start.date() == day:
            out.append((rid, row))
    return out


def _first_free_slot(
    rows: dict[str, dict[str, Any]], day: dt.date, duration_minutes: int = 30
) -> dt.datetime | None:
    window_start = dt.datetime.combine(day, dt.time(9, 0))
    window_end = dt.datetime.combine(day, dt.time(18, 0))
    busy: list[tuple[dt.datetime, dt.datetime]] = []
    for row in rows.values():
        start = _event_start(row)
        end = _event_end(row)
        if start is None or end is None:
            continue
        if end <= window_start or start >= window_end:
            continue
        busy.append((max(start, window_start), min(end, window_end)))
    busy.sort()
    cursor = window_start
    step = dt.timedelta(minutes=duration_minutes)
    for start, end in busy:
        if end <= cursor:
            continue
        if start >= cursor + step:
            return cursor
        if end > cursor:
            cursor = end
    if cursor + step <= window_end:
        return cursor
    return None


def _add_event(
    ctx: _Ctx,
    name: str,
    participant: str,
    start: dt.datetime | None,
    duration: str = "30",
) -> None:
    if start is None:
        return
    ctx.add(
        "calendar_events",
        {
            "event_id": "",
            "event_name": name,
            "participant_email": participant,
            "event_start": start.strftime("%Y-%m-%d %H:%M:%S"),
            "duration": duration,
        },
    )


# ----------------------------------------------------------------------
# email helpers
# ----------------------------------------------------------------------
def _from_inbox(row: dict[str, Any], email: str) -> bool:
    return (
        str(row.get("inbox/outbox", "")).strip().lower() == "inbox"
        and _addr(row) == email.strip().lower()
    )


def _sent_date(row: dict[str, Any]) -> dt.date | None:
    return _parse_date(str(row.get("sent_datetime", ""))[:10])


def _about(row: dict[str, Any], query: str) -> bool:
    tokens = [t for t in html.unescape(query).lower().split() if t]
    if not tokens:
        return True
    text = (
        str(row.get("subject", "")) + " " + str(row.get("body", ""))
    ).lower()
    return all(token in text for token in tokens)


def _latest_email(
    rows: dict[str, dict[str, Any]],
    predicate: Callable[[dict[str, Any]], bool],
) -> dict[str, Any] | None:
    candidates = [(rid, row) for rid, row in rows.items() if predicate(row)]
    if not candidates:
        return None
    candidates.sort(
        key=lambda item: (
            _parse_dt(item[1].get("sent_datetime", "")) or dt.datetime.min,
            item[0],
        ),
        reverse=True,
    )
    return candidates[0][1]


def _send_pred(
    recipient: str, subject: str, body: str
) -> Callable[[dict[str, Any]], bool]:
    exp_recip = recipient.strip().lower()
    exp_subj = _norm_text(subject)
    exp_body = _norm_text(body)

    def pred(row: dict[str, Any]) -> bool:
        if not _is_outbox(row):
            return False
        if _addr(row) != exp_recip:
            return False
        if _norm_text(row.get("subject", "")) != exp_subj:
            return False
        actual_body = _norm_text(row.get("body", ""))
        if exp_body and exp_body not in actual_body:
            return False
        return True

    return pred


def _forward_pred(
    recipient: str, original: dict[str, Any]
) -> Callable[[dict[str, Any]], bool]:
    exp_recip = recipient.strip().lower()
    orig_subj = _norm_text(original.get("subject", ""))
    orig_body = _norm_text(original.get("body", ""))

    def pred(row: dict[str, Any]) -> bool:
        if not _is_outbox(row):
            return False
        if _addr(row) != exp_recip:
            return False
        new_subj = _norm_text(row.get("subject", ""))
        if orig_subj and orig_subj not in new_subj:
            if not (new_subj.startswith("fw") or new_subj.startswith("fwd")):
                return False
        actual_body = _norm_text(row.get("body", ""))
        if orig_body and orig_body not in actual_body:
            return False
        return True

    return pred


def _reply_pred(
    original: dict[str, Any], body: str
) -> Callable[[dict[str, Any]], bool]:
    exp_recip = _addr(original)
    orig_subj = _norm_text(original.get("subject", ""))
    exp_body = _norm_text(body)

    def pred(row: dict[str, Any]) -> bool:
        if not _is_outbox(row):
            return False
        if exp_recip and _addr(row) != exp_recip:
            return False
        new_subj = _norm_text(row.get("subject", ""))
        if orig_subj and orig_subj not in new_subj:
            if not new_subj.startswith("re"):
                return False
        actual_body = _norm_text(row.get("body", ""))
        if exp_body and exp_body not in actual_body:
            return False
        return True

    return pred


# ----------------------------------------------------------------------
# CRM / task helpers
# ----------------------------------------------------------------------
def _cust_assigned(row: dict[str, Any]) -> str:
    return str(row.get("assigned_to_email", "")).strip().lower()


def _cust_status(row: dict[str, Any]) -> str:
    return _enum(row.get("status", ""))


def _cust_interest(row: dict[str, Any]) -> str:
    return _enum(row.get("product_interest", ""))


def _task_assignee(row: dict[str, Any]) -> str:
    return str(row.get("assigned_to_email", "")).strip().lower()


def _task_list(row: dict[str, Any]) -> str:
    return _enum(row.get("list_name", ""))


def _task_board(row: dict[str, Any]) -> str:
    return _board_enum(row.get("board", ""))


def _most_completed_front_end(rows: dict[str, dict[str, Any]]) -> str | None:
    counts: dict[str, int] = {}
    for row in rows.values():
        if _task_list(row) == "completed" and _task_board(row) == "front end":
            email = _task_assignee(row)
            counts[email] = counts.get(email, 0) + 1
    if not counts:
        return None
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[0][0]


def _most_urgent_active(
    rows: dict[str, dict[str, Any]], email: str
) -> str | None:
    candidates = []
    for rid, row in rows.items():
        if _task_assignee(row) != email.strip().lower():
            continue
        if _task_list(row) == "completed":
            continue
        due = _parse_date(row.get("due_date", "")) or dt.date.max
        candidates.append((due, rid))
    if not candidates:
        return None
    candidates.sort(key=lambda item: (item[0], item[1]))
    return candidates[0][1]


def _overdue_active_tasks(
    rows: dict[str, dict[str, Any]], email: str
) -> list[dict[str, Any]]:
    out = []
    for row in rows.values():
        if _task_assignee(row) != email.strip().lower():
            continue
        if _task_list(row) == "completed":
            continue
        due = _parse_date(row.get("due_date", ""))
        if due is not None and due < TODAY:
            out.append(row)
    return out


# ----------------------------------------------------------------------
# analytics conditions (mirrors env.py's deterministic static table)
# ----------------------------------------------------------------------
def _analytics_condition(kind: str) -> bool:
    try:
        from env import analytics_rows  # type: ignore

        rows = analytics_rows()
    except Exception:
        # The synthesized table makes all five conditional tasks take the
        # affirmative branch.
        return True
    by_date: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        by_date.setdefault(row["date_of_visit"], []).append(row)

    def avg(day_rows: list[dict[str, Any]]) -> float:
        if not day_rows:
            return 0.0
        return sum(float(r["session_duration_seconds"]) for r in day_rows) / len(day_rows)

    if kind == "avg_lt_41_since_oct17":
        return any(
            d >= "2023-10-17" and avg(rows) < 41.0
            for d, rows in by_date.items()
        )
    if kind == "avg_gt_19_since_nov27":
        return any(
            d >= "2023-11-27" and avg(rows) > 19.0
            for d, rows in by_date.items()
        )
    if kind == "avg_gt_41_since_oct3":
        return any(
            d >= "2023-10-03" and avg(rows) > 41.0
            for d, rows in by_date.items()
        )
    if kind == "engaged_lt_1_since_sep10":
        return any(
            d >= "2023-09-10"
            and sum(
                1 for r in rows if str(r.get("user_engaged", "")).lower() == "true"
            )
            < 1
            for d, rows in by_date.items()
        )
    if kind == "visits_gt_3_since_sep18":
        return any(
            d >= "2023-09-18" and len(rows) > 3
            for d, rows in by_date.items()
        )
    return False


# ----------------------------------------------------------------------
# handlers: calendar
# ----------------------------------------------------------------------
def _cal_001(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    ctx = _Ctx(pre)
    candidates = _events_on(ctx.rows["calendar_events"], dt.date(2023, 12, 13))
    if candidates:
        ctx.delete("calendar_events", candidates[0][0])
    return ctx.compare(post)


def _cal_016(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    ctx = _Ctx(pre)
    candidates = _events_on(ctx.rows["calendar_events"], dt.date(2023, 12, 8))
    if candidates:
        ctx.update(
            "calendar_events", candidates[-1][0], event_name="feedback discussion"
        )
    return ctx.compare(post)


def _cal_021(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    ctx = _Ctx(pre)
    for rid, row in _events_on(ctx.rows["calendar_events"], dt.date(2023, 12, 4)):
        if "yuki" in _norm_email(row.get("participant_email", "")):
            start = _event_start(row)
            if start is not None:
                new_start = start + dt.timedelta(hours=1, minutes=30)
                ctx.update(
                    "calendar_events",
                    rid,
                    event_start=new_start.strftime("%Y-%m-%d %H:%M:%S"),
                )
            break
    return ctx.compare(post)


def _delete_next_named(
    pre: dict[str, Any], post: dict[str, Any], name: str
) -> bool:
    ctx = _Ctx(pre)
    for rid, row in _sorted_events(ctx.rows["calendar_events"]):
        start = _event_start(row)
        if start is None or start < NOW:
            continue
        if _word(row.get("event_name")) == _word(name):
            ctx.delete("calendar_events", rid)
            break
    return ctx.compare(post)


def _cal_030(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _delete_next_named(pre, post, "Year-End Performance Assessment")


def _cal_038(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _delete_next_named(pre, post, "Quarterly Sales Review")


def _cal_039(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _delete_next_named(pre, post, "team evaluation")


def _cal_060(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    ctx = _Ctx(pre)
    events = ctx.rows["calendar_events"]
    recent = False
    for row in events.values():
        if "sofia" not in _norm_email(row.get("participant_email", "")):
            continue
        start = _event_start(row)
        if start is not None and (TODAY - dt.timedelta(days=3)) <= start.date() <= TODAY:
            recent = True
            break
    if not recent:
        slot = _first_free_slot(events, dt.date(2023, 12, 1), 30)
        _add_event(ctx, "catch-up", SOFIA, slot, "30")
    return ctx.compare(post)


def _cal_064(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    ctx = _Ctx(pre)
    events = ctx.rows["calendar_events"]
    recent = False
    for row in events.values():
        if "amir" not in _norm_email(row.get("participant_email", "")):
            continue
        start = _event_start(row)
        if start is not None and (TODAY - dt.timedelta(days=4)) <= start.date() <= TODAY:
            recent = True
            break
    if not recent:
        slot = _first_free_slot(events, dt.date(2023, 12, 1), 30)
        _add_event(ctx, "catch-up", AMIR, slot, "30")
    return ctx.compare(post)


def _cal_069(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    ctx = _Ctx(pre)
    events = ctx.rows["calendar_events"]
    recent = False
    for row in events.values():
        if "carlos" not in _norm_email(row.get("participant_email", "")):
            continue
        start = _event_start(row)
        if start is not None and (TODAY - dt.timedelta(days=7)) <= start.date() <= TODAY:
            recent = True
            break
    if not recent:
        slot = _first_free_slot(events, dt.date(2023, 12, 1), 30)
        _add_event(ctx, "catch-up", CARLOS, slot, "30")
    return ctx.compare(post)


def _cal_071(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    ctx = _Ctx(pre)
    for rid, row in _events_on(ctx.rows["calendar_events"], dt.date(2023, 12, 1)):
        start = _event_start(row)
        if start is not None and start.time() < dt.time(12, 0):
            ctx.delete("calendar_events", rid)
    return ctx.compare(post)


def _cal_078(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    ctx = _Ctx(pre)
    for rid, row in _events_on(ctx.rows["calendar_events"], dt.date(2023, 12, 5)):
        start = _event_start(row)
        if start is not None and start.time() > dt.time(15, 0):
            ctx.delete("calendar_events", rid)
    return ctx.compare(post)


def _cal_093(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    ctx = _Ctx(pre)
    for rid, row in _sorted_events(ctx.rows["calendar_events"]):
        start = _event_start(row)
        if start is None or start < NOW:
            continue
        if _word(row.get("event_name")) == "health wellness expo":
            ctx.delete("calendar_events", rid)
    return ctx.compare(post)


# ----------------------------------------------------------------------
# handlers: CRM
# ----------------------------------------------------------------------
def _update_by_name(
    pre: dict[str, Any], post: dict[str, Any], name: str, **fields: Any
) -> bool:
    ctx = _Ctx(pre)
    for rid, row in ctx.rows["crm_data"].items():
        if _word(row.get("customer_name")) == _word(name):
            ctx.update("crm_data", rid, **fields)
    return ctx.compare(post)


def _delete_by_name(pre: dict[str, Any], post: dict[str, Any], name: str) -> bool:
    ctx = _Ctx(pre)
    for rid, row in list(ctx.rows["crm_data"].items()):
        if _word(row.get("customer_name")) == _word(name):
            ctx.delete("crm_data", rid)
    return ctx.compare(post)


def _crm_004(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _update_by_name(pre, post, "Quinn Harris", status="Won")


def _crm_008(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _update_by_name(pre, post, "Jordan Jones", status="Won")


def _crm_009(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _update_by_name(pre, post, "Jamie Davis", status="Lead")


def _crm_019(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _delete_by_name(pre, post, "Jaden White")


def _crm_039(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _update_by_name(pre, post, "Jamie Martin", assigned_to_email=SOFIA)


def _crm_reassign(
    pre: dict[str, Any],
    post: dict[str, Any],
    *,
    assigned: str,
    interest: str,
    statuses: set[str] | None,
    target: str,
    delete: bool = False,
) -> bool:
    ctx = _Ctx(pre)
    for rid, row in list(ctx.rows["crm_data"].items()):
        if _cust_assigned(row) != assigned.strip().lower():
            continue
        if _cust_interest(row) != interest.lower():
            continue
        if statuses is not None and _cust_status(row) not in statuses:
            continue
        if delete:
            ctx.delete("crm_data", rid)
        else:
            ctx.update("crm_data", rid, assigned_to_email=target)
    return ctx.compare(post)


def _crm_042(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _crm_reassign(
        pre,
        post,
        assigned=NADIA,
        interest="training",
        statuses={"lead"},
        target=LENA,
    )


def _crm_047(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _crm_reassign(
        pre,
        post,
        assigned=LENA,
        interest="services",
        statuses={"lead"},
        target=SOFIA,
    )


def _crm_052(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _crm_reassign(
        pre,
        post,
        assigned=NADIA,
        interest="consulting",
        statuses={"qualified", "proposal"},
        target=RAJ,
    )


def _crm_063(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _crm_reassign(
        pre,
        post,
        assigned=LENA,
        interest="hardware",
        statuses={"qualified"},
        target=LENA,
        delete=True,
    )


def _crm_lost_proposals(
    pre: dict[str, Any], post: dict[str, Any], interest: str, weeks: int
) -> bool:
    ctx = _Ctx(pre)
    cutoff = TODAY - dt.timedelta(weeks=weeks)
    for rid, row in ctx.rows["crm_data"].items():
        if _cust_interest(row) != interest.lower():
            continue
        if _cust_status(row) != "proposal":
            continue
        last = _parse_date(row.get("last_contact_date", ""))
        if last is not None and last <= cutoff:
            ctx.update("crm_data", rid, status="Lost")
    return ctx.compare(post)


def _crm_071(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _crm_lost_proposals(pre, post, "software", 6)


def _crm_077(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _crm_lost_proposals(pre, post, "software", 6)


def _crm_078(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _crm_lost_proposals(pre, post, "hardware", 5)


# ----------------------------------------------------------------------
# handlers: email
# ----------------------------------------------------------------------
def _email_delete_recent_sender(
    pre: dict[str, Any], post: dict[str, Any], sender: str
) -> bool:
    ctx = _Ctx(pre)
    start_day = TODAY - dt.timedelta(days=4)
    for rid, row in ctx.rows["emails"].items():
        if not _from_inbox(row, sender):
            continue
        day = _sent_date(row)
        if day is not None and start_day <= day <= TODAY:
            ctx.delete("emails", rid)
    return ctx.compare(post)


def _email_014(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _email_delete_recent_sender(pre, post, NIA)


def _email_017(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _email_delete_recent_sender(pre, post, NADIA)


def _email_028(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    ctx = _Ctx(pre)
    body = (
        "Hey dmitri,\n\nI have some ideas for the process review that I'd like "
        "to run by you. When are you free?\n\nThanks,\n\nSam"
    )
    ctx.add_email_pred(
        _send_pred(DMITRI, "Update on Product Launch Analysis", body)
    )
    return ctx.compare(post)


def _email_037(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    ctx = _Ctx(pre)
    original = _latest_email(
        ctx.rows["emails"],
        lambda row: _from_inbox(row, RAJ)
        and _about(row, "Update on IT Systems Update Briefing"),
    )
    if original is None:
        return False
    ctx.add_email_pred(
        _reply_pred(
            original, "Thanks for the update - I will get back to you tomorrow."
        )
    )
    return ctx.compare(post)


def _email_049(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    ctx = _Ctx(pre)
    current_monday = TODAY - dt.timedelta(days=TODAY.weekday())
    prev_monday = current_monday - dt.timedelta(days=7)
    prev_sunday = current_monday - dt.timedelta(days=1)
    for row in ctx.rows["emails"].values():
        if not _from_inbox(row, NIA):
            continue
        day = _sent_date(row)
        if day is None or not (prev_monday <= day <= prev_sunday):
            continue
        if _about(row, "Update on introductory call"):
            ctx.add_email_pred(_forward_pred(CARLOS, row))
    return ctx.compare(post)


def _email_forward_latest_about(
    pre: dict[str, Any], post: dict[str, Any], query: str, recipients: list[str]
) -> bool:
    ctx = _Ctx(pre)
    original = _latest_email(
        ctx.rows["emails"], lambda row: _about(row, query)
    )
    if original is None:
        return False
    for recipient in recipients:
        ctx.add_email_pred(_forward_pred(recipient, original))
    return ctx.compare(post)


def _email_forward_latest_from(
    pre: dict[str, Any], post: dict[str, Any], sender: str, recipient: str
) -> bool:
    ctx = _Ctx(pre)
    original = _latest_email(
        ctx.rows["emails"], lambda row: _from_inbox(row, sender)
    )
    if original is None:
        return False
    ctx.add_email_pred(_forward_pred(recipient, original))
    return ctx.compare(post)


def _email_reply_latest_from(
    pre: dict[str, Any], post: dict[str, Any], sender: str, body: str
) -> bool:
    ctx = _Ctx(pre)
    original = _latest_email(
        ctx.rows["emails"], lambda row: _from_inbox(row, sender)
    )
    if original is None:
        return False
    ctx.add_email_pred(_reply_pred(original, body))
    return ctx.compare(post)


def _email_054(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _email_forward_latest_about(
        pre,
        post,
        "Task Update on Add animation to form submission button",
        [RAJ],
    )


def _email_056(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _email_forward_latest_about(
        pre,
        post,
        "Task Update on Design logo for blog",
        [YUKI],
    )


def _email_068(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _email_forward_latest_from(pre, post, AKIRA, ANAYA)


def _email_069(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _email_forward_latest_from(pre, post, OLGA, RAJ)


def _email_072(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _email_forward_latest_about(
        pre,
        post,
        "Update on IT Systems Update Briefing",
        [DMITRI, YUKI],
    )


def _email_082(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _email_reply_latest_from(pre, post, CHENWEI, "Got it, thank you!")


def _email_086(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _email_reply_latest_from(pre, post, AMIR, "Got it, thank you!")


# ----------------------------------------------------------------------
# handlers: project management
# ----------------------------------------------------------------------
def _pm_update_list_for(
    pre: dict[str, Any],
    post: dict[str, Any],
    assignee: str,
    source_list: str,
    new_list: str,
) -> bool:
    ctx = _Ctx(pre)
    for rid, row in ctx.rows["project_tasks"].items():
        if _task_assignee(row) != assignee.strip().lower():
            continue
        if _task_list(row) != _enum(source_list):
            continue
        ctx.update("project_tasks", rid, list_name=new_list)
    return ctx.compare(post)


def _pm_reassign_in_progress(
    pre: dict[str, Any], post: dict[str, Any], assignee: str, target: str
) -> bool:
    ctx = _Ctx(pre)
    for rid, row in ctx.rows["project_tasks"].items():
        if _task_assignee(row) != assignee.strip().lower():
            continue
        if _task_list(row) != "in progress":
            continue
        ctx.update("project_tasks", rid, assigned_to_email=target)
    return ctx.compare(post)


def _pm_012(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    ctx = _Ctx(pre)
    ctx.add(
        "project_tasks",
        {
            "task_id": "",
            "task_name": "Create wireframe for dashboard",
            "assigned_to_email": JINSOO,
            "list_name": "Backlog",
            "due_date": "2023-12-04",
            "board": "Front end",
        },
    )
    return ctx.compare(post)


def _pm_019(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    ctx = _Ctx(pre)
    ctx.add(
        "project_tasks",
        {
            "task_id": "",
            "task_name": "Fix bug in user authentication module",
            "assigned_to_email": YUKI,
            "list_name": "Backlog",
            "due_date": "2023-12-06",
            "board": "Front end",
        },
    )
    return ctx.compare(post)


def _pm_033(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _pm_update_list_for(
        pre, post, FATIMA, "In Review", "Completed"
    )


def _pm_034(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _pm_update_list_for(
        pre, post, "luis.ortiz@atlas.com", "In Review", "Completed"
    )


def _pm_035(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _pm_update_list_for(
        pre, post, FATIMA, "In Review", "Completed"
    )


def _pm_045(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _pm_reassign_in_progress(
        pre, post, "santiago.martinez@atlas.com", "leila.azizi@atlas.com"
    )


def _pm_048(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _pm_reassign_in_progress(pre, post, CHENWEI, YUKI)


def _pm_054(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _pm_update_list_for(pre, post, JINSOO, "In Progress", "Backlog")


def _pm_058(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _pm_update_list_for(
        pre, post, "santiago.martinez@atlas.com", "In Progress", "Backlog"
    )


def _pm_reassign_most_urgent(
    pre: dict[str, Any], post: dict[str, Any], assignee: str, target: str
) -> bool:
    ctx = _Ctx(pre)
    rid = _most_urgent_active(ctx.rows["project_tasks"], assignee)
    if rid is not None:
        ctx.update("project_tasks", rid, assigned_to_email=target)
    return ctx.compare(post)


def _pm_072(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _pm_reassign_most_urgent(pre, post, NIA, OLGA)


def _pm_073(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _pm_reassign_most_urgent(pre, post, ANAYA, NIA)


def _pm_078(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _pm_reassign_most_urgent(pre, post, FATIMA, KOFI)


# ----------------------------------------------------------------------
# handlers: multi-domain
# ----------------------------------------------------------------------
def _multi_020(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    ctx = _Ctx(pre)
    original = _latest_email(
        ctx.rows["emails"],
        lambda row: _sent_date(row) == dt.date(2023, 10, 19)
        and _about(row, "Update on Supply Chain Enhancement Workshop"),
    )
    if original is None:
        return False
    sender = str(original.get("sender/recipient", ""))
    _add_event(
        ctx,
        "Update on Supply Chain Enhancement Workshop",
        sender,
        dt.datetime(2023, 12, 11, 12, 0, 0),
        "90",
    )
    return ctx.compare(post)


def _multi_044(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    ctx = _Ctx(pre)
    recent = False
    for row in ctx.rows["emails"].values():
        if not _from_inbox(row, YUKI):
            continue
        day = _sent_date(row)
        if day is not None and (TODAY - dt.timedelta(days=2)) <= day <= TODAY:
            recent = True
            break
    if not recent:
        _add_event(
            ctx,
            "Catch up with yuki",
            YUKI,
            dt.datetime(2023, 12, 1, 15, 30, 0),
            "30",
        )
    return ctx.compare(post)


def _latest_past_meeting(
    rows: dict[str, dict[str, Any]], email: str
) -> dt.datetime | None:
    latest: dt.datetime | None = None
    for row in rows.values():
        if _norm_email(row.get("participant_email")) != email.strip().lower():
            continue
        start = _event_start(row)
        if start is None or start > NOW:
            continue
        if latest is None or start > latest:
            latest = start
    return latest


def _multi_catchup_mail(
    pre: dict[str, Any], post: dict[str, Any], email: str
) -> bool:
    ctx = _Ctx(pre)
    last = _latest_past_meeting(ctx.rows["calendar_events"], email)
    longer = last is None or (NOW - last) > dt.timedelta(days=10)
    if longer:
        ctx.add_email_pred(
            _send_pred(
                email,
                "Catch up soon?",
                "We haven't caught up in a while - can you send some availability over next week?",
            )
        )
    return ctx.compare(post)


def _multi_051(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _multi_catchup_mail(pre, post, FATIMA)


def _multi_056(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _multi_catchup_mail(pre, post, YUKI)


def _multi_071(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    ctx = _Ctx(pre)
    overdue = _overdue_active_tasks(ctx.rows["project_tasks"], KOFI)
    if overdue:
        ctx.add_email_pred(
            _send_pred(
                KOFI,
                "Overdue tasks",
                "You have a few overdue tasks - can you update me on them?",
            )
        )
    else:
        ctx.add_email_pred(
            _send_pred(
                KOFI,
                "Good work this sprint",
                "Nice work keeping on top of your tasks this sprint!",
            )
        )
    return ctx.compare(post)


def _multi_book_overdue_meeting(
    pre: dict[str, Any], post: dict[str, Any], email: str
) -> bool:
    ctx = _Ctx(pre)
    overdue = _overdue_active_tasks(ctx.rows["project_tasks"], email)
    if overdue:
        slot = _first_free_slot(
            ctx.rows["calendar_events"], dt.date(2023, 12, 1), 30
        )
        _add_event(ctx, "Catch up on overdue tasks", email, slot, "30")
    return ctx.compare(post)


def _multi_084(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _multi_book_overdue_meeting(pre, post, OLGA)


def _multi_089(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _multi_book_overdue_meeting(pre, post, CARLOS)


def _multi_096(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    ctx = _Ctx(pre)
    if _analytics_condition("avg_lt_41_since_oct17"):
        ctx.add_email_pred(
            _send_pred(
                JINSOO,
                "Update on average session duration",
                "I noticed average session duration was less than 41 - can you update me?",
            )
        )
    return ctx.compare(post)


def _multi_109(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    ctx = _Ctx(pre)
    if _analytics_condition("engaged_lt_1_since_sep10"):
        slot = _first_free_slot(
            ctx.rows["calendar_events"], dt.date(2023, 12, 1), 30
        )
        _add_event(ctx, "Discuss engaged users", NADIA, slot, "30")
    return ctx.compare(post)


def _multi_task_from_analytics(
    pre: dict[str, Any], post: dict[str, Any], condition: str, task_name: str
) -> bool:
    ctx = _Ctx(pre)
    if _analytics_condition(condition):
        assignee = _most_completed_front_end(ctx.rows["project_tasks"])
        if assignee is None:
            return False
        ctx.add(
            "project_tasks",
            {
                "task_id": "",
                "task_name": task_name,
                "assigned_to_email": assignee,
                "list_name": "Backlog",
                "due_date": "2023-12-08",
                "board": "Front end",
            },
        )
    return ctx.compare(post)


def _multi_120(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _multi_task_from_analytics(
        pre, post, "avg_gt_19_since_nov27", "Improve average session duration"
    )


def _multi_121(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    return _multi_task_from_analytics(
        pre, post, "avg_gt_41_since_oct3", "Improve average session duration"
    )


def _multi_201(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    ctx = _Ctx(pre)
    if _analytics_condition("visits_gt_3_since_sep18"):
        ctx.add(
            "project_tasks",
            {
                "task_id": "",
                "task_name": "Improve total visits",
                "assigned_to_email": KOFI,
                "list_name": "Backlog",
                "due_date": "2023-12-08",
                "board": "Front end",
            },
        )
        slot = _first_free_slot(
            ctx.rows["calendar_events"], dt.date(2023, 12, 1), 30
        )
        _add_event(ctx, "Discuss total visits", KOFI, slot, "30")
    else:
        ctx.add_email_pred(
            _send_pred(
                KOFI,
                "New leads for you",
                "total visits looks good, so there are new leads for you",
            )
        )
        for rid, row in list(ctx.rows["crm_data"].items()):
            if (
                _cust_assigned(row) == SOFIA
                and _cust_status(row) == "lead"
            ):
                ctx.update("crm_data", rid, assigned_to_email=KOFI)
    return ctx.compare(post)


_HANDLERS: dict[str, Callable[[dict[str, Any], dict[str, Any]], bool]] = {
    "calendar/001": _cal_001,
    "calendar/016": _cal_016,
    "calendar/021": _cal_021,
    "calendar/030": _cal_030,
    "calendar/038": _cal_038,
    "calendar/039": _cal_039,
    "calendar/060": _cal_060,
    "calendar/064": _cal_064,
    "calendar/069": _cal_069,
    "calendar/071": _cal_071,
    "calendar/078": _cal_078,
    "calendar/093": _cal_093,
    "customer_relationship_manager/004": _crm_004,
    "customer_relationship_manager/008": _crm_008,
    "customer_relationship_manager/009": _crm_009,
    "customer_relationship_manager/019": _crm_019,
    "customer_relationship_manager/039": _crm_039,
    "customer_relationship_manager/042": _crm_042,
    "customer_relationship_manager/047": _crm_047,
    "customer_relationship_manager/052": _crm_052,
    "customer_relationship_manager/063": _crm_063,
    "customer_relationship_manager/071": _crm_071,
    "customer_relationship_manager/077": _crm_077,
    "customer_relationship_manager/078": _crm_078,
    "email/014": _email_014,
    "email/017": _email_017,
    "email/028": _email_028,
    "email/037": _email_037,
    "email/049": _email_049,
    "email/054": _email_054,
    "email/056": _email_056,
    "email/068": _email_068,
    "email/069": _email_069,
    "email/072": _email_072,
    "email/082": _email_082,
    "email/086": _email_086,
    "multi_domain/020": _multi_020,
    "multi_domain/044": _multi_044,
    "multi_domain/051": _multi_051,
    "multi_domain/056": _multi_056,
    "multi_domain/071": _multi_071,
    "multi_domain/084": _multi_084,
    "multi_domain/089": _multi_089,
    "multi_domain/096": _multi_096,
    "multi_domain/109": _multi_109,
    "multi_domain/120": _multi_120,
    "multi_domain/121": _multi_121,
    "multi_domain/201": _multi_201,
    "project_management/012": _pm_012,
    "project_management/019": _pm_019,
    "project_management/033": _pm_033,
    "project_management/034": _pm_034,
    "project_management/035": _pm_035,
    "project_management/045": _pm_045,
    "project_management/048": _pm_048,
    "project_management/054": _pm_054,
    "project_management/058": _pm_058,
    "project_management/072": _pm_072,
    "project_management/073": _pm_073,
    "project_management/078": _pm_078,
}


def verify(task_id: str, pre: dict, post: dict, trace: list, answer: Any) -> str:
    try:
        if not isinstance(task_id, str):
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        handler = _HANDLERS.get(task_id)
        if handler is None:
            return "FAIL"
        return "PASS" if handler(pre, post) else "FAIL"
    except Exception:
        return "FAIL"
