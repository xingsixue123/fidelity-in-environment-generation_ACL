"""Deterministic workplace tool simulator for the WorkBench-style tasks.

The environment holds one JSON state with tables for calendar events, CRM
customers, emails, project tasks, the company directory, analytics rows and
plot metadata.  All 27 tools from ``tools.json`` are implemented as methods on
:class:`Env`.

Only the Python standard library is used.  Nothing here reads the wall clock:
"now" comes from the task/state and defaults to the timestamp given in every
task prompt (2023-11-30 00:00:00).
"""

from __future__ import annotations

import copy
import datetime as _dt
import json
import os
import random
import re
from typing import Any, Dict, Iterable, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

DEFAULT_NOW = _dt.datetime(2023, 11, 30, 0, 0, 0)

TABLE_INFO = {
    "calendar_events": {"id": "event_id", "prefix": "event"},
    "crm_data": {"id": "customer_id", "prefix": "customer"},
    "emails": {"id": "email_id", "prefix": "email"},
    "project_tasks": {"id": "task_id", "prefix": "task"},
}

EVENT_FIELDS = ["event_id", "event_name", "participant_email", "event_start", "duration"]
CUSTOMER_FIELDS = [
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
]
EMAIL_FIELDS = ["email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"]
TASK_FIELDS = [
    "task_id",
    "task_name",
    "assigned_to_email",
    "list_name",
    "due_date",
    "board",
]

STATUSES = {"Qualified", "Won", "Lost", "Lead", "Proposal"}
PRODUCTS = {"Software", "Hardware", "Services", "Consulting", "Training"}
LIST_NAMES = {"Backlog", "In Progress", "In Review", "Completed"}
BOARDS = {"Back end", "Front end", "Design"}
PLOT_VALUES = {
    "total_visits",
    "session_duration_seconds",
    "user_engaged",
    "visits_direct",
    "visits_referral",
    "visits_search_engine",
    "visits_social_media",
}
PLOT_TYPES = {"bar", "line", "scatter", "histogram"}
TRAFFIC_SOURCES = {"direct", "referral", "search engine", "social media"}

# Canonical capitalisation used by the underlying tables.
STATUS_CANON = {s.lower(): s for s in STATUSES}
PRODUCT_CANON = {p.lower(): p for p in PRODUCTS}
LIST_CANON = {s.lower(): s for s in LIST_NAMES}
BOARD_CANON = {s.lower(): s for s in BOARDS}
# Friendly aliases for hyphenated spellings used in some requests.
LIST_CANON.update({"in-progress": "In Progress", "in-review": "In Review"})
BOARD_CANON.update({"front-end": "Front end", "back-end": "Back end"})


class ToolError(Exception):
    """Raised for a bad tool call; converted to ok=False by Env.call."""


# ---------------------------------------------------------------------------
# Small parsing / formatting helpers
# ---------------------------------------------------------------------------

def parse_datetime(value: Any, *, required: bool = False) -> Optional[_dt.datetime]:
    """Parse the date/time formats accepted by the tools."""
    if value is None or value == "":
        if required:
            raise ToolError("missing or invalid datetime")
        return None
    if isinstance(value, _dt.datetime):
        return value
    if not isinstance(value, str):
        if required:
            raise ToolError("datetime must be a string in 'YYYY-MM-DD HH:MM:SS' format")
        return None
    text = value.strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return _dt.datetime.strptime(text, fmt)
        except ValueError:
            continue
    if required:
        raise ToolError(f"invalid datetime {value!r}; expected 'YYYY-MM-DD HH:MM:SS'")
    return None


def format_datetime(value: _dt.datetime) -> str:
    return value.strftime("%Y-%m-%d %H:%M:%S")


def parse_datetime_bound(value: Any, *, upper: bool = False) -> Optional[_dt.datetime]:
    """Parse a datetime; a date-only upper bound means the end of that day."""
    parsed = parse_datetime(value)
    if parsed is not None and isinstance(value, str) and len(value.strip()) == 10:
        if upper:
            parsed = parsed.replace(hour=23, minute=59, second=59)
    return parsed


def parse_date(value: Any, *, required: bool = False) -> Optional[_dt.date]:
    if value is None or value == "":
        if required:
            raise ToolError("missing or invalid date")
        return None
    if isinstance(value, _dt.date) and not isinstance(value, _dt.datetime):
        return value
    if isinstance(value, _dt.datetime):
        return value.date()
    if not isinstance(value, str):
        if required:
            raise ToolError("date must be a string in 'YYYY-MM-DD' format")
        return None
    text = value.strip()
    try:
        return _dt.date.fromisoformat(text[:10])
    except ValueError:
        if required:
            raise ToolError(f"invalid date {value!r}; expected 'YYYY-MM-DD'")
        return None


def _lower(value: Any) -> str:
    return value.lower() if isinstance(value, str) else ""


def _as_text(value: Any) -> str:
    return "" if value is None else str(value)


def _truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    return _lower(value).strip() in {"true", "1", "yes", "y"}


def _words(text: Any) -> List[str]:
    if not isinstance(text, str):
        return []
    return [w for w in re.split(r"\s+", text.strip().lower()) if w]


def _canon(value: Any, mapping: Dict[str, str]) -> str:
    return mapping.get(_lower(value).strip(), _as_text(value))


# ---------------------------------------------------------------------------
# Pre-state loading
# ---------------------------------------------------------------------------

def _pre_states_dir() -> str:
    return os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)


def _read_json(path: str) -> Any:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _load_index(pre_dir: str) -> Dict[str, str]:
    candidates = [
        os.path.join(os.path.dirname(os.path.normpath(pre_dir)), "pre_state_index.json"),
        os.path.join(pre_dir, "pre_state_index.json"),
        os.path.join(os.path.dirname(os.path.dirname(os.path.normpath(pre_dir))), "pre_state_index.json"),
    ]
    for path in candidates:
        if os.path.isfile(path):
            try:
                data = _read_json(path)
                if isinstance(data, dict):
                    return {str(k): str(v) for k, v in data.items()}
            except Exception:
                pass
    return {}


def load_pre_state(task_id: str) -> Dict[str, Any]:
    """Load the pre-state for *task_id* from ``EDRIFT_PRE_STATES``."""
    pre_dir = _pre_states_dir()
    if os.path.isfile(pre_dir):
        try:
            data = _read_json(pre_dir)
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    index = _load_index(pre_dir)
    rel = index.get(task_id)

    candidates: List[str] = []
    if rel:
        candidates.append(os.path.join(os.path.dirname(os.path.normpath(pre_dir)), rel))
        candidates.append(os.path.join(pre_dir, rel))
        candidates.append(os.path.join(pre_dir, os.path.basename(rel)))
    candidates.extend(
        [
            os.path.join(pre_dir, "state_000.json"),
            os.path.join(os.path.dirname(os.path.normpath(pre_dir)), "state_000.json"),
            os.path.join(os.path.dirname(os.path.dirname(os.path.normpath(pre_dir))), "pre_states", "state_000.json"),
        ]
    )
    for path in candidates:
        if os.path.isfile(path):
            data = _read_json(path)
            if isinstance(data, dict):
                return data
    return {}


def _default_state() -> Dict[str, Any]:
    return {
        "analytics_data": {"rows": 0, "sha256": ""},
        "calendar_events": {"columns": list(EVENT_FIELDS), "new": [], "seed": {}},
        "crm_data": {"columns": list(CUSTOMER_FIELDS), "new": [], "seed": {}},
        "directory_emails": {"rows": 0, "sha256": ""},
        "emails": {"columns": list(EMAIL_FIELDS), "new": [], "seed": {}},
        "plots_data": {"columns": ["file_path"], "file_paths": []},
        "project_tasks": {"columns": list(TASK_FIELDS), "new": [], "seed": {}},
    }


def ensure_state_shape(state: Dict[str, Any]) -> Dict[str, Any]:
    """Fill in only missing top-level tables; never rewrites existing data."""
    if not isinstance(state, dict):
        state = {}
    defaults = _default_state()
    for key, value in defaults.items():
        if key not in state or not isinstance(state[key], dict):
            state[key] = value
        else:
            # Repair only structurally-required sub-keys.
            if key in TABLE_INFO:
                state[key].setdefault("seed", {})
                state[key].setdefault("new", [])
                state[key].setdefault("columns", list(defaults[key]["columns"]))
    state["plots_data"].setdefault("file_paths", [])
    return state


def get_task_now(task_id: str, state: Optional[Dict[str, Any]] = None) -> _dt.datetime:
    """Return the task's notion of 'now' (deterministic, never wall clock)."""
    if isinstance(state, dict):
        for key in ("current_time", "now", "current_datetime"):
            if key in state:
                parsed = parse_datetime(state[key])
                if parsed is not None:
                    return parsed
    # Every supplied task prompt uses this timestamp.
    return DEFAULT_NOW


# ---------------------------------------------------------------------------
# Generic table access (seed + new)
# ---------------------------------------------------------------------------

def _row_to_dict(table: str, row: Any, columns: Optional[List[str]] = None) -> Optional[Dict[str, Any]]:
    info = TABLE_INFO.get(table, {})
    id_field = info.get("id")
    if isinstance(row, dict):
        out = dict(row)
        # Some serialisations use the id field but a list-of-lists "new".
        return out
    if isinstance(row, (list, tuple)):
        if not columns:
            return None
        out = {}
        for i, col in enumerate(columns):
            out[str(col)] = row[i] if i < len(row) else None
        return out
    return None


def _iter_seed_rows(table_state: Dict[str, Any]) -> Iterable[Dict[str, Any]]:
    seed = table_state.get("seed")
    columns = table_state.get("columns") if isinstance(table_state, dict) else None
    if isinstance(seed, dict):
        for rid, row in seed.items():
            converted = _row_to_dict("", row, columns)
            if isinstance(converted, dict):
                # Ensure the key id is present.
                yield converted
    elif isinstance(seed, list):
        for row in seed:
            converted = _row_to_dict("", row, columns)
            if isinstance(converted, dict):
                yield converted


def table_records(state: Dict[str, Any], table: str) -> List[Dict[str, Any]]:
    """Return all rows (seed + new) for a mutable table as copies."""
    if not isinstance(state, dict):
        return []
    table_state = state.get(table)
    if not isinstance(table_state, dict):
        return []
    info = TABLE_INFO.get(table, {})
    id_field = info.get("id")
    columns = table_state.get("columns")
    records: List[Dict[str, Any]] = []

    seed = table_state.get("seed")
    if isinstance(seed, dict):
        for rid, row in seed.items():
            converted = _row_to_dict(table, row, columns)
            if isinstance(converted, dict):
                if id_field and not converted.get(id_field):
                    converted[id_field] = str(rid)
                records.append(copy.deepcopy(converted))
    elif isinstance(seed, list):
        for row in seed:
            converted = _row_to_dict(table, row, columns)
            if isinstance(converted, dict):
                records.append(copy.deepcopy(converted))

    new = table_state.get("new")
    if isinstance(new, list):
        for row in new:
            converted = _row_to_dict(table, row, columns)
            if isinstance(converted, dict):
                records.append(copy.deepcopy(converted))

    # Drop rows we cannot identify (defensive).
    if id_field:
        records = [r for r in records if r.get(id_field) is not None and str(r.get(id_field)) != ""]
        for r in records:
            r[id_field] = str(r[id_field])
    return records


def records_by_id(state: Dict[str, Any], table: str) -> Dict[str, Dict[str, Any]]:
    id_field = TABLE_INFO.get(table, {}).get("id", "id")
    out: Dict[str, Dict[str, Any]] = {}
    for row in table_records(state, table):
        rid = str(row.get(id_field))
        if rid not in out:
            out[rid] = row
    return out


def find_record(state: Dict[str, Any], table: str, record_id: Any) -> Optional[Dict[str, Any]]:
    return records_by_id(state, table).get(str(record_id))


def _next_id(state: Dict[str, Any], table: str) -> str:
    id_field = TABLE_INFO[table]["id"]
    highest = -1
    for row in table_records(state, table):
        raw = str(row.get(id_field, ""))
        if raw.isdigit():
            highest = max(highest, int(raw))
    return f"{highest + 1:08d}"


def _append_new(state: Dict[str, Any], table: str, row: Dict[str, Any]) -> None:
    table_state = state.get(table)
    if not isinstance(table_state, dict):
        table_state = {"columns": [], "new": [], "seed": {}}
        state[table] = table_state
    table_state.setdefault("new", [])
    if not isinstance(table_state["new"], list):
        table_state["new"] = []
    table_state["new"].append(row)


def _delete_record(state: Dict[str, Any], table: str, record_id: Any) -> bool:
    rid = str(record_id)
    table_state = state.get(table)
    if not isinstance(table_state, dict):
        return False
    removed = False
    seed = table_state.get("seed")
    if isinstance(seed, dict) and rid in seed:
        del seed[rid]
        removed = True
    elif isinstance(seed, list):
        kept = []
        for row in seed:
            conv = _row_to_dict(table, row, table_state.get("columns"))
            if isinstance(conv, dict) and str(conv.get(TABLE_INFO[table]["id"])) == rid:
                removed = True
            else:
                kept.append(row)
        table_state["seed"] = kept
    new = table_state.get("new")
    if isinstance(new, list):
        kept = []
        for row in new:
            conv = _row_to_dict(table, row, table_state.get("columns"))
            if isinstance(conv, dict) and str(conv.get(TABLE_INFO[table]["id"])) == rid:
                removed = True
            else:
                kept.append(row)
        table_state["new"] = kept
    return removed


def _update_record(state: Dict[str, Any], table: str, record_id: Any, field: str, value: Any) -> bool:
    rid = str(record_id)
    id_field = TABLE_INFO[table]["id"]
    table_state = state.get(table)
    if not isinstance(table_state, dict):
        return False
    seed = table_state.get("seed")
    if isinstance(seed, dict) and rid in seed and isinstance(seed[rid], dict):
        seed[rid][field] = value
        return True
    if isinstance(seed, list):
        for row in seed:
            conv = _row_to_dict(table, row, table_state.get("columns"))
            if isinstance(conv, dict) and str(conv.get(id_field)) == rid:
                if isinstance(row, dict):
                    row[field] = value
                elif isinstance(row, list):
                    cols = table_state.get("columns") or []
                    if field in cols:
                        row[cols.index(field)] = value
                return True
    new = table_state.get("new")
    if isinstance(new, list):
        for row in new:
            conv = _row_to_dict(table, row, table_state.get("columns"))
            if isinstance(conv, dict) and str(conv.get(id_field)) == rid:
                if isinstance(row, dict):
                    row[field] = value
                elif isinstance(row, list):
                    cols = table_state.get("columns") or []
                    if field in cols:
                        row[cols.index(field)] = value
                return True
    return False


# ---------------------------------------------------------------------------
# Company directory
# ---------------------------------------------------------------------------

def _name_from_email(email: str) -> str:
    local = email.split("@", 1)[0]
    parts = [p for p in re.split(r"[._\-]+", local) if p]
    return " ".join(p.capitalize() for p in parts)


def _employee_emails_from_state(state: Dict[str, Any]) -> List[str]:
    found = set()
    for row in table_records(state, "calendar_events"):
        val = row.get("participant_email")
        if isinstance(val, str) and "@" in val:
            found.add(val)
    for row in table_records(state, "crm_data"):
        val = row.get("assigned_to_email")
        if isinstance(val, str) and "@" in val:
            found.add(val)
    for row in table_records(state, "project_tasks"):
        val = row.get("assigned_to_email")
        if isinstance(val, str) and "@" in val:
            found.add(val)
    for row in table_records(state, "emails"):
        val = row.get("sender/recipient")
        if isinstance(val, str) and "@" in val:
            found.add(val)
    return sorted(found)


def directory_records(state: Dict[str, Any]) -> List[Tuple[str, str]]:
    """Return ``[(full_name, email), ...]`` for the company directory.

    When the pre-state carries the full row list it is used directly.  In the
    compact states supplied with this task the rows are hashed; in that case
    the 20 employees are reconstructed from the other tables (the unique
    addresses there match the directory's 20 rows exactly).
    """
    data = state.get("directory_emails") if isinstance(state, dict) else None
    rows = data.get("rows") if isinstance(data, dict) else data
    columns = data.get("columns") if isinstance(data, dict) else None
    if isinstance(rows, dict):
        for key in ("data", "records", "items"):
            if isinstance(rows.get(key), list):
                rows = rows[key]
                break
    out: List[Tuple[str, str]] = []
    if isinstance(rows, list):
        converted = _rows_from_sequence(rows, columns)
        if converted is not None:
            rows = converted
        for row in rows:
            name = email = None
            if isinstance(row, dict):
                lowered = {str(k).strip().lower(): v for k, v in row.items()}
                name = (
                    lowered.get("name")
                    or lowered.get("full_name")
                    or lowered.get("employee_name")
                    or lowered.get("employee")
                    or lowered.get("person")
                )
                email = (
                    lowered.get("email")
                    or lowered.get("email_address")
                    or lowered.get("work_email")
                    or lowered.get("address")
                )
                if name is None:
                    first = lowered.get("first_name") or lowered.get("first")
                    last = lowered.get("last_name") or lowered.get("last")
                    if first or last:
                        name = f"{first or ''} {last or ''}".strip()
            elif isinstance(row, (list, tuple)) and len(row) >= 2:
                # Best-effort: treat the item containing '@' as the email.
                for item in row:
                    if isinstance(item, str) and "@" in item:
                        email = item
                    elif isinstance(item, str) and name is None:
                        name = item
            if isinstance(email, str) and "@" in email:
                out.append((name or _name_from_email(email), email))
        if out:
            return sorted(out, key=lambda pair: pair[1])
    return [(_name_from_email(e), e) for e in _employee_emails_from_state(state)]


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------

_ANALYTICS_START = _dt.date(2023, 1, 1)
_ANALYTICS_END = _dt.date(2023, 11, 30)


def _rows_from_sequence(seq: Any, columns: Optional[List[str]] = None) -> Optional[List[Dict[str, Any]]]:
    """Convert a list of dicts or a list of row-lists into dict rows."""
    if not isinstance(seq, list):
        return None
    if not seq:
        return []
    if all(isinstance(item, dict) for item in seq):
        return [dict(item) for item in seq]
    if not all(isinstance(item, (list, tuple)) for item in seq):
        return None
    header = list(columns) if columns else None
    body = seq
    first = seq[0]
    if header is None and first and all(isinstance(v, str) for v in first):
        joined = " ".join(v.lower() for v in first)
        if any(token in joined for token in ("date", "visitor", "name", "email", "id", "page", "session", "traffic", "engaged")):
            header = list(first)
            body = seq[1:]
    if header is None:
        return None
    out = []
    for item in body:
        out.append({str(header[i]): (item[i] if i < len(item) else None) for i in range(len(header))})
    return out


def _analytics_raw_rows(state: Dict[str, Any]) -> Optional[List[Dict[str, Any]]]:
    data = state.get("analytics_data") if isinstance(state, dict) else None
    columns = data.get("columns") if isinstance(data, dict) else None
    if isinstance(data, list):
        return _rows_from_sequence(data)
    if not isinstance(data, dict):
        return None
    rows = data.get("rows")
    if isinstance(rows, list):
        converted = _rows_from_sequence(rows, columns)
        if converted is not None:
            return converted
    if isinstance(rows, dict):
        for key in ("data", "records", "items", "rows"):
            converted = _rows_from_sequence(rows.get(key), columns)
            if converted is not None:
                return converted
    for key in ("data", "records", "items"):
        converted = _rows_from_sequence(data.get(key), columns)
        if converted is not None:
            return converted
    return None


def _analytics_seed(state: Dict[str, Any], count: int) -> int:
    data = state.get("analytics_data") if isinstance(state, dict) else {}
    sha = ""
    if isinstance(data, dict):
        sha = _as_text(data.get("sha256"))
    if sha:
        try:
            return int(sha[:16], 16)
        except ValueError:
            pass
    return 20231130 + int(count)


def generate_analytics_rows(count: int = 1000, seed: int = 20231130) -> List[Dict[str, Any]]:
    rng = random.Random(seed)
    span = (_ANALYTICS_END - _ANALYTICS_START).days + 1
    sources = ["direct", "referral", "search engine", "social media"]
    rows: List[Dict[str, Any]] = []
    for i in range(max(0, int(count))):
        d = _ANALYTICS_START + _dt.timedelta(days=rng.randrange(span))
        rows.append(
            {
                "date_of_visit": d.isoformat(),
                "visitor_id": f"{i:03d}" if i < 1000 else str(i),
                "page_views": str(rng.randint(1, 8)),
                "session_duration_seconds": f"{rng.uniform(5.0, 60.0):.1f}",
                "traffic_source": rng.choice(sources),
                "user_engaged": "True" if rng.random() < 0.5 else "False",
            }
        )
    if rows:
        # The tool documentation uses visitor "000" as its worked example.
        # Keeping that row stable makes the example reproducible.
        rows[0] = {
            "date_of_visit": "2023-10-01",
            "visitor_id": "000",
            "page_views": "3",
            "session_duration_seconds": "10.0",
            "traffic_source": "search engine",
            "user_engaged": "False",
        }
    return rows


def analytics_rows(state: Dict[str, Any]) -> List[Dict[str, Any]]:
    rows = _analytics_raw_rows(state)
    if rows is not None:
        return rows
    data = state.get("analytics_data") if isinstance(state, dict) else {}
    count = 1000
    if isinstance(data, dict):
        raw_count = data.get("rows")
        if isinstance(raw_count, int) and raw_count >= 0:
            count = raw_count
    return generate_analytics_rows(count, _analytics_seed(state, count))


def _analytic_value(row: Dict[str, Any], keys: Tuple[str, ...]) -> Any:
    for key in keys:
        if key in row:
            return row[key]
    lowered = {
        re.sub(r"[\s\-]+", "_", str(k).strip().lower()): v for k, v in row.items()
    }
    for key in keys:
        normalized = re.sub(r"[\s\-]+", "_", key.lower())
        if normalized in lowered:
            return lowered[normalized]
    return None


def _analytic_date(row: Dict[str, Any]) -> Optional[_dt.date]:
    raw = _analytic_value(row, ("date_of_visit", "date", "visit_date"))
    return parse_date(raw)


def analytics_daily(state: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Per-date aggregates for dates that actually have analytics rows."""
    daily: Dict[str, Dict[str, Any]] = {}
    for row in analytics_rows(state):
        d = _analytic_date(row)
        if d is None:
            continue
        key = d.isoformat()
        bucket = daily.setdefault(
            key,
            {"visits": 0, "engaged": 0, "durations": [], "sources": {}},
        )
        bucket["visits"] += 1
        if _truthy(_analytic_value(row, ("user_engaged", "engaged"))):
            bucket["engaged"] += 1
        duration = _analytic_value(row, ("session_duration_seconds", "session_duration"))
        try:
            bucket["durations"].append(float(duration))
        except (TypeError, ValueError):
            pass
        source = _lower(_analytic_value(row, ("traffic_source", "source"))).strip()
        bucket["sources"][source] = bucket["sources"].get(source, 0) + 1

    out: Dict[str, Dict[str, Any]] = {}
    for key, bucket in daily.items():
        durations = bucket["durations"]
        out[key] = {
            "visits": bucket["visits"],
            "engaged": bucket["engaged"],
            "average_duration": (sum(durations) / len(durations)) if durations else 0.0,
            "sources": bucket["sources"],
        }
    return out


def analytics_condition(
    state: Dict[str, Any],
    metric: str,
    since: _dt.date,
    op: str,
    threshold: float,
    until: Optional[_dt.date] = None,
) -> bool:
    """Evaluate an "at any time since" analytics predicate.

    ``metric`` is one of ``visits``, ``engaged`` or ``average_duration``.
    Only dates with analytics data are considered, and only dates in
    ``[since, until]`` (until defaults to the task's now date).
    """
    limit = until or get_task_now("", state).date()
    for key, stats in analytics_daily(state).items():
        d = parse_date(key)
        if d is None or d < since or d > limit:
            continue
        value = stats.get(metric)
        if value is None:
            continue
        if op == ">" and value > threshold:
            return True
        if op == ">=" and value >= threshold:
            return True
        if op == "<" and value < threshold:
            return True
        if op == "<=" and value <= threshold:
            return True
        if op == "==" and value == threshold:
            return True
    return False


def _analytics_range(
    state: Dict[str, Any], time_min: Any, time_max: Any
) -> Tuple[Optional[_dt.date], Optional[_dt.date]]:
    daily = analytics_daily(state)
    if daily:
        dates = sorted(parse_date(k) for k in daily if parse_date(k) is not None)
        default_min, default_max = dates[0], dates[-1]
    else:
        default_min = default_max = get_task_now("", state).date()
    dmin = parse_date(time_min) if time_min not in (None, "") else default_min
    dmax = parse_date(time_max) if time_max not in (None, "") else default_max
    if dmin is None or dmax is None:
        raise ToolError("invalid time range; expected 'YYYY-MM-DD'")
    if dmax < dmin:
        raise ToolError("time_max must not be before time_min")
    return dmin, dmax


def _date_span(dmin: _dt.date, dmax: _dt.date) -> Iterable[_dt.date]:
    cur = dmin
    while cur <= dmax:
        yield cur
        cur += _dt.timedelta(days=1)


# ---------------------------------------------------------------------------
# Calendar helpers used by the verifier as well
# ---------------------------------------------------------------------------

def _duration_minutes(value: Any) -> int:
    try:
        return int(round(float(value)))
    except (TypeError, ValueError):
        return 0


def event_interval(row: Dict[str, Any]) -> Optional[Tuple[_dt.datetime, _dt.datetime]]:
    start = parse_datetime(row.get("event_start"))
    if start is None:
        return None
    return start, start + _dt.timedelta(minutes=_duration_minutes(row.get("duration")))


def first_free_slot_from(
    state: Dict[str, Any], start_date: _dt.date, minutes: int, max_days: int = 366
) -> Optional[_dt.datetime]:
    """First free slot of at least *minutes* between 09:00 and 18:00."""
    events = []
    for row in table_records(state, "calendar_events"):
        interval = event_interval(row)
        if interval:
            events.append(interval)

    for offset in range(max(0, int(max_days))):
        day = start_date + _dt.timedelta(days=offset)
        window_start = _dt.datetime.combine(day, _dt.time(9, 0))
        window_end = _dt.datetime.combine(day, _dt.time(18, 0))
        cursor = window_start
        for start, end in sorted(events):
            if end <= window_start or start >= window_end:
                continue
            start = max(start, window_start)
            end = min(end, window_end)
            if start >= cursor:
                if (start - cursor) >= _dt.timedelta(minutes=minutes):
                    return cursor
                cursor = max(cursor, end)
            else:
                cursor = max(cursor, end)
            if cursor >= window_end:
                break
        if (window_end - cursor) >= _dt.timedelta(minutes=minutes):
            return cursor
    return None


# ---------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------

class Env:
    """A deterministic, in-memory workplace simulator."""

    TOOL_NAMES = [
        "analytics.create_plot",
        "analytics.engaged_users_count",
        "analytics.get_average_session_duration",
        "analytics.get_visitor_information_by_id",
        "analytics.total_visits_count",
        "analytics.traffic_source_count",
        "calendar.create_event",
        "calendar.delete_event",
        "calendar.get_event_information_by_id",
        "calendar.search_events",
        "calendar.update_event",
        "company_directory.find_email_address",
        "customer_relationship_manager.add_customer",
        "customer_relationship_manager.delete_customer",
        "customer_relationship_manager.search_customers",
        "customer_relationship_manager.update_customer",
        "email.delete_email",
        "email.forward_email",
        "email.get_email_information_by_id",
        "email.reply_email",
        "email.search_emails",
        "email.send_email",
        "project_management.create_task",
        "project_management.delete_task",
        "project_management.get_task_information_by_id",
        "project_management.search_tasks",
        "project_management.update_task",
    ]

    def __init__(self) -> None:
        self.task_id: Optional[str] = None
        self._state: Dict[str, Any] = {}
        self.now: _dt.datetime = DEFAULT_NOW
        self._dispatch = {
            name: getattr(self, "_tool_" + name.replace(".", "_")) for name in self.TOOL_NAMES
        }

    # -- public API --------------------------------------------------------

    def reset(self, task_id: str) -> None:
        self.task_id = str(task_id)
        data = load_pre_state(self.task_id)
        self._state = ensure_state_shape(copy.deepcopy(data))
        self.now = get_task_now(self.task_id, data)
        return None

    def state_snapshot(self) -> Dict[str, Any]:
        return self._state

    def state(self) -> Dict[str, Any]:  # noqa: A003 - required API name
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        original_args = args
        if args is None:
            args = {}
        envelope = {
            "tool": tool,
            "args": original_args if original_args is not None else {},
            "ok": False,
            "result": None,
            "error": None,
        }
        try:
            if not isinstance(tool, str) or not tool:
                raise ToolError("tool name must be a non-empty string")
            handler = self._dispatch.get(tool)
            if handler is None:
                raise ToolError(f"unknown tool '{tool}'")
            if not isinstance(args, dict):
                raise ToolError("args must be a JSON object/dict")
            result = handler(copy.deepcopy(args))
            # Guarantee a JSON-serialisable result.
            json.dumps(result)
            envelope["ok"] = True
            envelope["result"] = result
        except ToolError as exc:
            envelope["error"] = str(exc)
        except (TypeError, ValueError) as exc:
            envelope["error"] = f"invalid argument: {exc}"
        except Exception as exc:  # pragma: no cover - defensive catch-all
            envelope["error"] = f"{type(exc).__name__}: {exc}"
        return envelope

    # -- validation helpers ------------------------------------------------

    def _req_str(self, args: Dict[str, Any], key: str, *, allow_empty: bool = False) -> str:
        if key not in args or args[key] is None:
            raise ToolError(f"missing required argument '{key}'")
        value = args[key]
        if not isinstance(value, str):
            raise ToolError(f"argument '{key}' must be a string")
        if not allow_empty and not value.strip():
            raise ToolError(f"argument '{key}' must not be empty")
        return value

    def _opt_str(self, args: Dict[str, Any], key: str) -> Optional[str]:
        value = args.get(key)
        if value is None:
            return None
        if not isinstance(value, str):
            raise ToolError(f"argument '{key}' must be a string")
        return value

    def _req_duration(self, args: Dict[str, Any], key: str = "duration") -> int:
        if key not in args or args[key] is None:
            raise ToolError(f"missing required argument '{key}'")
        value = args[key]
        if isinstance(value, bool):
            raise ToolError(f"argument '{key}' must be a number of minutes")
        try:
            minutes = int(round(float(value)))
        except (TypeError, ValueError):
            raise ToolError(f"argument '{key}' must be a number of minutes")
        if minutes <= 0:
            raise ToolError(f"argument '{key}' must be positive")
        return minutes

    def _now_string(self) -> str:
        return format_datetime(self.now)

    def _require_event(self, event_id: Any) -> Dict[str, Any]:
        if event_id is None or str(event_id) == "":
            raise ToolError("missing required argument 'event_id'")
        row = find_record(self._state, "calendar_events", event_id)
        if row is None:
            raise ToolError(f"event not found: {event_id}")
        return row

    def _require_customer(self, customer_id: Any) -> Dict[str, Any]:
        if customer_id is None or str(customer_id) == "":
            raise ToolError("missing required argument 'customer_id'")
        row = find_record(self._state, "crm_data", customer_id)
        if row is None:
            raise ToolError(f"customer not found: {customer_id}")
        return row

    def _require_email(self, email_id: Any) -> Dict[str, Any]:
        if email_id is None or str(email_id) == "":
            raise ToolError("missing required argument 'email_id'")
        row = find_record(self._state, "emails", email_id)
        if row is None:
            raise ToolError(f"email not found: {email_id}")
        return row

    def _require_task(self, task_id: Any) -> Dict[str, Any]:
        if task_id is None or str(task_id) == "":
            raise ToolError("missing required argument 'task_id'")
        row = find_record(self._state, "project_tasks", task_id)
        if row is None:
            raise ToolError(f"task not found: {task_id}")
        return row

    # ==================================================================
    # Calendar tools
    # ==================================================================

    def _tool_calendar_create_event(self, args: Dict[str, Any]) -> str:
        name = self._req_str(args, "event_name")
        participant = self._req_str(args, "participant_email")
        start = parse_datetime(args.get("event_start"), required=True)
        minutes = self._req_duration(args)
        event_id = _next_id(self._state, "calendar_events")
        _append_new(
            self._state,
            "calendar_events",
            {
                "event_id": event_id,
                "event_name": name,
                "participant_email": participant,
                "event_start": format_datetime(start),
                "duration": str(minutes),
            },
        )
        return event_id

    def _tool_calendar_delete_event(self, args: Dict[str, Any]) -> str:
        row = self._require_event(args.get("event_id"))
        _delete_record(self._state, "calendar_events", row["event_id"])
        return "Event deleted successfully."

    def _tool_calendar_get_event_information_by_id(self, args: Dict[str, Any]) -> Dict[str, Any]:
        row = self._require_event(args.get("event_id"))
        field = args.get("field")
        if field in (None, ""):
            return copy.deepcopy(row)
        if not isinstance(field, str) or field not in EVENT_FIELDS:
            raise ToolError(f"invalid field {field!r}; available fields: {', '.join(EVENT_FIELDS)}")
        return {field: copy.deepcopy(row.get(field))}

    def _tool_calendar_search_events(self, args: Dict[str, Any]) -> List[Dict[str, Any]]:
        query = args.get("query")
        if query is not None and not isinstance(query, str):
            raise ToolError("argument 'query' must be a string")
        terms = _words(query)
        tmin = parse_datetime_bound(args.get("time_min")) if args.get("time_min") not in (None, "") else None
        tmax = parse_datetime_bound(args.get("time_max"), upper=True) if args.get("time_max") not in (None, "") else None
        if args.get("time_min") not in (None, "") and tmin is None:
            raise ToolError("invalid time_min; expected 'YYYY-MM-DD HH:MM:SS'")
        if args.get("time_max") not in (None, "") and tmax is None:
            raise ToolError("invalid time_max; expected 'YYYY-MM-DD HH:MM:SS'")

        matches = []
        for row in table_records(self._state, "calendar_events"):
            haystack = (_lower(row.get("event_name")) + " " + _lower(row.get("participant_email")))
            if terms and not all(term in haystack for term in terms):
                continue
            interval = event_interval(row)
            if interval is None:
                continue
            start, end = interval
            if tmin is not None and end < tmin:
                continue
            if tmax is not None and start > tmax:
                continue
            matches.append((start, str(row.get("event_id")), row))
        matches.sort(key=lambda item: (item[0], item[1]))
        return [copy.deepcopy(row) for _, _, row in matches[:5]]

    def _tool_calendar_update_event(self, args: Dict[str, Any]) -> str:
        row = self._require_event(args.get("event_id"))
        field = args.get("field")
        if not isinstance(field, str) or field not in EVENT_FIELDS:
            raise ToolError(f"invalid field {field!r}; available fields: {', '.join(EVENT_FIELDS)}")
        if field == "event_id":
            raise ToolError("event_id cannot be updated")
        if "new_value" not in args:
            raise ToolError("missing required argument 'new_value'")
        new_value = args.get("new_value")
        if field == "event_start":
            parsed = parse_datetime(new_value, required=True)
            new_value = format_datetime(parsed)
        elif field == "duration":
            new_value = str(self._req_duration({"new_value": new_value}, "new_value"))
        elif not isinstance(new_value, str):
            new_value = _as_text(new_value)
        _update_record(self._state, "calendar_events", row["event_id"], field, new_value)
        return "Event updated successfully."

    # ==================================================================
    # CRM tools
    # ==================================================================

    def _tool_customer_relationship_manager_add_customer(self, args: Dict[str, Any]) -> str:
        name = self._req_str(args, "customer_name")
        assigned = self._req_str(args, "assigned_to_email")
        if "status" not in args or args.get("status") is None:
            raise ToolError("missing required argument 'status'")
        status = STATUS_CANON.get(_lower(args.get("status")).strip())
        if status is None:
            raise ToolError(f"invalid status {args.get('status')!r}; expected one of {sorted(STATUSES)}")
        product = args.get("product_interest")
        if product not in (None, ""):
            product = PRODUCT_CANON.get(_lower(product).strip())
            if product is None:
                raise ToolError(
                    f"invalid product_interest {args.get('product_interest')!r}; expected one of {sorted(PRODUCTS)}"
                )
        last_contact = args.get("last_contact_date")
        if last_contact not in (None, ""):
            last_contact = parse_date(last_contact, required=True).isoformat()
        follow_up = args.get("follow_up_by")
        if follow_up not in (None, ""):
            follow_up = parse_date(follow_up, required=True).isoformat()

        customer_id = _next_id(self._state, "crm_data")
        row = {
            "customer_id": customer_id,
            "assigned_to_email": assigned,
            "customer_name": name,
            "customer_email": args.get("customer_email"),
            "customer_phone": args.get("customer_phone"),
            "last_contact_date": last_contact if last_contact not in (None, "") else None,
            "product_interest": product if product not in (None, "") else None,
            "status": status,
            "follow_up_by": follow_up if follow_up not in (None, "") else None,
            "notes": args.get("notes"),
        }
        _append_new(self._state, "crm_data", row)
        return customer_id

    def _tool_customer_relationship_manager_delete_customer(self, args: Dict[str, Any]) -> str:
        row = self._require_customer(args.get("customer_id"))
        _delete_record(self._state, "crm_data", row["customer_id"])
        return "Customer deleted successfully."

    def _tool_customer_relationship_manager_search_customers(self, args: Dict[str, Any]) -> List[Dict[str, Any]]:
        filters = {}
        for key in ("product_interest", "status"):
            value = args.get(key)
            if value not in (None, ""):
                if not isinstance(value, str):
                    raise ToolError(f"argument '{key}' must be a string")
                filters[key] = _lower(value).strip()
        for key in ("last_contact_date_min", "last_contact_date_max", "follow_up_by_min", "follow_up_by_max"):
            value = args.get(key)
            if value not in (None, ""):
                filters[key] = parse_date(value, required=True).isoformat()
        for key in ("customer_name", "customer_email", "assigned_to_email"):
            value = args.get(key)
            if value not in (None, ""):
                if not isinstance(value, str):
                    raise ToolError(f"argument '{key}' must be a string")
                filters[key] = _lower(value).strip()

        matches = []
        for row in table_records(self._state, "crm_data"):
            if "customer_name" in filters and filters["customer_name"] not in _lower(row.get("customer_name")):
                continue
            if "customer_email" in filters and filters["customer_email"] not in _lower(row.get("customer_email")):
                continue
            if "assigned_to_email" in filters and filters["assigned_to_email"] not in _lower(row.get("assigned_to_email")):
                continue
            if "product_interest" in filters and filters["product_interest"] != _lower(row.get("product_interest")).strip():
                continue
            if "status" in filters and filters["status"] != _lower(row.get("status")).strip():
                continue
            lc = row.get("last_contact_date")
            if "last_contact_date_min" in filters and (not lc or str(lc) < filters["last_contact_date_min"]):
                continue
            if "last_contact_date_max" in filters and (not lc or str(lc) > filters["last_contact_date_max"]):
                continue
            fu = row.get("follow_up_by")
            if "follow_up_by_min" in filters and (not fu or str(fu) < filters["follow_up_by_min"]):
                continue
            if "follow_up_by_max" in filters and (not fu or str(fu) > filters["follow_up_by_max"]):
                continue
            matches.append(row)
        matches.sort(key=lambda r: int(str(r.get("customer_id", "0"))) if str(r.get("customer_id", "0")).isdigit() else 0)
        return [copy.deepcopy(r) for r in matches[:5]]

    def _tool_customer_relationship_manager_update_customer(self, args: Dict[str, Any]) -> str:
        row = self._require_customer(args.get("customer_id"))
        field = args.get("field")
        if not isinstance(field, str) or field not in CUSTOMER_FIELDS:
            raise ToolError(f"invalid field {field!r}; available fields: {', '.join(CUSTOMER_FIELDS)}")
        if field == "customer_id":
            raise ToolError("customer_id cannot be updated")
        if "new_value" not in args:
            raise ToolError("missing required argument 'new_value'")
        new_value = args.get("new_value")
        if field == "status":
            canon = STATUS_CANON.get(_lower(new_value).strip())
            if canon is None:
                raise ToolError(f"invalid status {new_value!r}; expected one of {sorted(STATUSES)}")
            new_value = canon
        elif field == "product_interest":
            canon = PRODUCT_CANON.get(_lower(new_value).strip())
            if canon is None:
                raise ToolError(
                    f"invalid product_interest {new_value!r}; expected one of {sorted(PRODUCTS)}"
                )
            new_value = canon
        elif field in ("last_contact_date", "follow_up_by"):
            new_value = parse_date(new_value, required=True).isoformat()
        elif new_value is not None and not isinstance(new_value, str):
            new_value = _as_text(new_value)
        _update_record(self._state, "crm_data", row["customer_id"], field, new_value)
        return "Customer updated successfully."

    # ==================================================================
    # Company directory
    # ==================================================================

    def _tool_company_directory_find_email_address(self, args: Dict[str, Any]) -> List[str]:
        name = args.get("name")
        if name is None or not isinstance(name, str):
            raise ToolError("missing required argument 'name'")
        query = name.strip().lower()
        if not query:
            return []
        terms = _words(query)
        matches = []
        for full_name, email in directory_records(self._state):
            haystack = f"{full_name.lower()} {email.lower()}"
            local = email.split("@", 1)[0].lower()
            if all(term in haystack for term in terms) or query in local:
                matches.append(email)
        return sorted(set(matches))

    # ==================================================================
    # Email tools
    # ==================================================================

    def _new_email(self, recipient: str, subject: str, body: str) -> str:
        email_id = _next_id(self._state, "emails")
        _append_new(
            self._state,
            "emails",
            {
                "email_id": email_id,
                "inbox/outbox": "outbox",
                "sender/recipient": recipient,
                "subject": subject,
                "sent_datetime": self._now_string(),
                "body": body,
            },
        )
        return email_id

    def _tool_email_send_email(self, args: Dict[str, Any]) -> str:
        recipient = self._req_str(args, "recipient")
        subject = self._req_str(args, "subject", allow_empty=True)
        body = args.get("body")
        if body is None:
            body = ""
        if not isinstance(body, str):
            raise ToolError("argument 'body' must be a string")
        self._new_email(recipient, subject, body)
        return "Email sent successfully."

    def _tool_email_reply_email(self, args: Dict[str, Any]) -> str:
        row = self._require_email(args.get("email_id"))
        body = args.get("body")
        if body is None:
            body = ""
        if not isinstance(body, str):
            raise ToolError("argument 'body' must be a string")
        recipient = _as_text(row.get("sender/recipient"))
        subject = _as_text(row.get("subject"))
        if not _lower(subject).startswith("re:"):
            subject = f"Re: {subject}" if subject else "Re:"
        self._new_email(recipient, subject, body)
        return "Email replied successfully."

    def _tool_email_forward_email(self, args: Dict[str, Any]) -> str:
        row = self._require_email(args.get("email_id"))
        recipient = self._req_str(args, "recipient")
        subject = _as_text(row.get("subject"))
        if not _lower(subject).startswith(("fwd:", "fw:")):
            subject = f"Fwd: {subject}" if subject else "Fwd:"
        body = _as_text(row.get("body"))
        self._new_email(recipient, subject, body)
        return "Email forwarded successfully."

    def _tool_email_delete_email(self, args: Dict[str, Any]) -> str:
        row = self._require_email(args.get("email_id"))
        _delete_record(self._state, "emails", row["email_id"])
        return "Email deleted successfully."

    def _tool_email_get_email_information_by_id(self, args: Dict[str, Any]) -> Dict[str, Any]:
        row = self._require_email(args.get("email_id"))
        field = args.get("field")
        if field in (None, ""):
            return copy.deepcopy(row)
        mapping = {
            "sender": "sender/recipient",
            "sent_date": "sent_datetime",
            "sender/recipient": "sender/recipient",
            "sent_datetime": "sent_datetime",
        }
        valid = {
            "email_id",
            "sender",
            "subject",
            "sent_date",
            "body",
            "inbox/outbox",
            "sender/recipient",
            "sent_datetime",
        }
        if not isinstance(field, str) or field not in valid:
            raise ToolError(f"invalid field {field!r}; available fields: {', '.join(sorted(valid))}")
        source_key = mapping.get(field, field)
        return {field: copy.deepcopy(row.get(source_key))}

    def _tool_email_search_emails(self, args: Dict[str, Any]) -> List[Dict[str, Any]]:
        query = args.get("query")
        if query is not None and not isinstance(query, str):
            raise ToolError("argument 'query' must be a string")
        terms = _words(query)
        dmin = args.get("date_min")
        dmax = args.get("date_max")
        dmin_date = parse_date(dmin, required=True) if dmin not in (None, "") else None
        dmax_date = parse_date(dmax, required=True) if dmax not in (None, "") else None

        matches = []
        for row in table_records(self._state, "emails"):
            haystack = " ".join(
                _lower(row.get(k)) for k in ("subject", "body", "sender/recipient")
            )
            if terms and not all(term in haystack for term in terms):
                continue
            sent = parse_datetime(row.get("sent_datetime"))
            if sent is None:
                continue
            if dmin_date is not None and sent.date() < dmin_date:
                continue
            if dmax_date is not None and sent.date() > dmax_date:
                continue
            matches.append((sent, str(row.get("email_id")), row))
        # Email searches are newest-first: requests are usually about the
        # "latest" message, and the five most recent matches stay useful.
        matches.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return [copy.deepcopy(row) for _, _, row in matches[:5]]

    # ==================================================================
    # Project management tools
    # ==================================================================

    def _tool_project_management_create_task(self, args: Dict[str, Any]) -> str:
        name = self._req_str(args, "task_name")
        assigned = self._req_str(args, "assigned_to_email")
        if "list_name" not in args or args.get("list_name") is None:
            raise ToolError("missing required argument 'list_name'")
        list_name = LIST_CANON.get(_lower(args.get("list_name")).strip())
        if list_name is None:
            raise ToolError(f"invalid list_name {args.get('list_name')!r}; expected one of {sorted(LIST_NAMES)}")
        if "board" not in args or args.get("board") is None:
            raise ToolError("missing required argument 'board'")
        board = BOARD_CANON.get(_lower(args.get("board")).strip())
        if board is None:
            raise ToolError(f"invalid board {args.get('board')!r}; expected one of {sorted(BOARDS)}")
        due = parse_date(args.get("due_date"), required=True).isoformat()
        task_id = _next_id(self._state, "project_tasks")
        _append_new(
            self._state,
            "project_tasks",
            {
                "task_id": task_id,
                "task_name": name,
                "assigned_to_email": assigned,
                "list_name": list_name,
                "due_date": due,
                "board": board,
            },
        )
        return task_id

    def _tool_project_management_delete_task(self, args: Dict[str, Any]) -> str:
        row = self._require_task(args.get("task_id"))
        _delete_record(self._state, "project_tasks", row["task_id"])
        return "Task deleted successfully."

    def _tool_project_management_get_task_information_by_id(self, args: Dict[str, Any]) -> Dict[str, Any]:
        row = self._require_task(args.get("task_id"))
        field = args.get("field")
        if field in (None, ""):
            return copy.deepcopy(row)
        if not isinstance(field, str) or field not in TASK_FIELDS:
            raise ToolError(f"invalid field {field!r}; available fields: {', '.join(TASK_FIELDS)}")
        return {field: copy.deepcopy(row.get(field))}

    def _tool_project_management_search_tasks(self, args: Dict[str, Any]) -> List[Dict[str, Any]]:
        text_filters = {}
        for key in ("task_name", "assigned_to_email"):
            value = args.get(key)
            if value not in (None, ""):
                if not isinstance(value, str):
                    raise ToolError(f"argument '{key}' must be a string")
                text_filters[key] = _lower(value).strip()
        enum_filters = {}
        for key, mapping in (("list_name", LIST_CANON), ("board", BOARD_CANON)):
            value = args.get(key)
            if value not in (None, ""):
                if not isinstance(value, str):
                    raise ToolError(f"argument '{key}' must be a string")
                enum_filters[key] = mapping.get(_lower(value).strip(), _lower(value).strip())
        due = args.get("due_date")
        due_filter = parse_date(due, required=True).isoformat() if due not in (None, "") else None

        matches = []
        for row in table_records(self._state, "project_tasks"):
            if "task_name" in text_filters and text_filters["task_name"] not in _lower(row.get("task_name")):
                continue
            if "assigned_to_email" in text_filters and text_filters["assigned_to_email"] not in _lower(row.get("assigned_to_email")):
                continue
            if "list_name" in enum_filters and enum_filters["list_name"] != _lower(row.get("list_name")).strip():
                continue
            if "board" in enum_filters and enum_filters["board"] != _lower(row.get("board")).strip():
                continue
            if due_filter is not None and str(row.get("due_date")) != due_filter:
                continue
            matches.append(row)
        matches.sort(key=lambda r: int(str(r.get("task_id", "0"))) if str(r.get("task_id", "0")).isdigit() else 0)
        return [copy.deepcopy(r) for r in matches[:200]]

    def _tool_project_management_update_task(self, args: Dict[str, Any]) -> str:
        row = self._require_task(args.get("task_id"))
        field = args.get("field")
        if not isinstance(field, str) or field not in TASK_FIELDS:
            raise ToolError(f"invalid field {field!r}; available fields: {', '.join(TASK_FIELDS)}")
        if field == "task_id":
            raise ToolError("task_id cannot be updated")
        if "new_value" not in args:
            raise ToolError("missing required argument 'new_value'")
        new_value = args.get("new_value")
        if field == "list_name":
            canon = LIST_CANON.get(_lower(new_value).strip())
            if canon is None:
                raise ToolError(f"invalid list_name {new_value!r}; expected one of {sorted(LIST_NAMES)}")
            new_value = canon
        elif field == "board":
            canon = BOARD_CANON.get(_lower(new_value).strip())
            if canon is None:
                raise ToolError(f"invalid board {new_value!r}; expected one of {sorted(BOARDS)}")
            new_value = canon
        elif field == "due_date":
            new_value = parse_date(new_value, required=True).isoformat()
        elif new_value is not None and not isinstance(new_value, str):
            new_value = _as_text(new_value)
        _update_record(self._state, "project_tasks", row["task_id"], field, new_value)
        return "Task updated successfully."

    # ==================================================================
    # Analytics tools
    # ==================================================================

    def _tool_analytics_total_visits_count(self, args: Dict[str, Any]) -> Dict[str, int]:
        dmin, dmax = _analytics_range(self._state, args.get("time_min"), args.get("time_max"))
        daily = analytics_daily(self._state)
        return {d.isoformat(): int(daily.get(d.isoformat(), {}).get("visits", 0)) for d in _date_span(dmin, dmax)}

    def _tool_analytics_engaged_users_count(self, args: Dict[str, Any]) -> Dict[str, int]:
        dmin, dmax = _analytics_range(self._state, args.get("time_min"), args.get("time_max"))
        daily = analytics_daily(self._state)
        return {d.isoformat(): int(daily.get(d.isoformat(), {}).get("engaged", 0)) for d in _date_span(dmin, dmax)}

    def _tool_analytics_get_average_session_duration(self, args: Dict[str, Any]) -> Dict[str, float]:
        dmin, dmax = _analytics_range(self._state, args.get("time_min"), args.get("time_max"))
        daily = analytics_daily(self._state)
        return {
            d.isoformat(): float(daily.get(d.isoformat(), {}).get("average_duration", 0.0))
            for d in _date_span(dmin, dmax)
        }

    def _tool_analytics_traffic_source_count(self, args: Dict[str, Any]) -> Dict[str, int]:
        source = args.get("traffic_source")
        if not isinstance(source, str) or not source.strip():
            raise ToolError("missing required argument 'traffic_source'")
        source = source.strip().lower()
        if source not in TRAFFIC_SOURCES:
            raise ToolError(
                f"invalid traffic_source {source!r}; expected one of {sorted(TRAFFIC_SOURCES)}"
            )
        dmin, dmax = _analytics_range(self._state, args.get("time_min"), args.get("time_max"))
        daily = analytics_daily(self._state)
        out = {}
        for d in _date_span(dmin, dmax):
            stats = daily.get(d.isoformat(), {})
            out[d.isoformat()] = int(stats.get("sources", {}).get(source, 0))
        return out

    def _tool_analytics_get_visitor_information_by_id(self, args: Dict[str, Any]) -> Dict[str, Any]:
        visitor_id = args.get("visitor_id")
        if visitor_id is None or str(visitor_id) == "":
            raise ToolError("missing required argument 'visitor_id'")
        visitor_id = str(visitor_id)
        if visitor_id.isdigit() and len(visitor_id) < 3:
            visitor_id = visitor_id.zfill(3)
        for row in analytics_rows(self._state):
            if str(_analytic_value(row, ("visitor_id", "id"))) == visitor_id:
                return {
                    "date_of_visit": _as_text(_analytic_value(row, ("date_of_visit", "date", "visit_date"))),
                    "visitor_id": visitor_id,
                    "page_views": _as_text(_analytic_value(row, ("page_views", "pages"))),
                    "session_duration_seconds": _as_text(
                        _analytic_value(row, ("session_duration_seconds", "session_duration"))
                    ),
                    "traffic_source": _as_text(_analytic_value(row, ("traffic_source", "source"))),
                    "user_engaged": _as_text(_analytic_value(row, ("user_engaged", "engaged"))),
                }
        raise ToolError(f"visitor not found: {visitor_id}")

    def _tool_analytics_create_plot(self, args: Dict[str, Any]) -> str:
        value_to_plot = args.get("value_to_plot")
        if value_to_plot not in (None, ""):
            if isinstance(value_to_plot, str):
                value_to_plot = value_to_plot.strip().lower()
            if not isinstance(value_to_plot, str) or value_to_plot not in PLOT_VALUES:
                raise ToolError(
                    f"invalid value_to_plot {value_to_plot!r}; expected one of {sorted(PLOT_VALUES)}"
                )
        plot_type = args.get("plot_type")
        if plot_type not in (None, ""):
            if isinstance(plot_type, str):
                plot_type = plot_type.strip().lower()
            if not isinstance(plot_type, str) or plot_type not in PLOT_TYPES:
                raise ToolError(f"invalid plot_type {plot_type!r}; expected one of {sorted(PLOT_TYPES)}")
        time_min = args.get("time_min")
        time_max = args.get("time_max")
        if time_min not in (None, ""):
            time_min = parse_date(time_min, required=True).isoformat()
        else:
            time_min = ""
        if time_max not in (None, ""):
            time_max = parse_date(time_max, required=True).isoformat()
        else:
            time_max = ""
        parts = [str(p) for p in (time_min, time_max, value_to_plot or "", plot_type or "") if p]
        filename = "_".join(parts) + ".png"
        path = f"plots/{filename}"
        plots = self._state.setdefault("plots_data", {"columns": ["file_path"], "file_paths": []})
        plots.setdefault("file_paths", [])
        if not isinstance(plots["file_paths"], list):
            plots["file_paths"] = []
        plots["file_paths"].append(path)
        return path


__all__ = [
    "Env",
    "ToolError",
    "DEFAULT_NOW",
    "load_pre_state",
    "ensure_state_shape",
    "get_task_now",
    "table_records",
    "records_by_id",
    "find_record",
    "directory_records",
    "analytics_rows",
    "analytics_daily",
    "analytics_condition",
    "generate_analytics_rows",
    "parse_datetime",
    "format_datetime",
    "parse_date",
    "event_interval",
    "first_free_slot_from",
]
