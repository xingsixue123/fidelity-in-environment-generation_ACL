"""Simulated workplace environment for the EDRIFT evaluation tasks.

Implements the 27 tools exposed to the agent against a pre-state snapshot.
All behaviour is deterministic; "now" is the fixed task time 2023-11-30 00:00:00.
"""

from __future__ import annotations

import copy
import datetime as _dt
import html
import json
import math
import os
import re
from typing import Any


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

NOW = _dt.datetime(2023, 11, 30, 0, 0, 0)
NOW_STR = "2023-11-30 00:00:00"
USER_EMAIL = "sam@atlas.com"

TASK_FILES = {
    "calendar/001": "pre_states/state_000.json",
    "calendar/016": "pre_states/state_000.json",
    "calendar/021": "pre_states/state_000.json",
    "calendar/030": "pre_states/state_000.json",
    "calendar/038": "pre_states/state_000.json",
    "calendar/039": "pre_states/state_000.json",
    "calendar/060": "pre_states/state_000.json",
    "calendar/064": "pre_states/state_000.json",
    "calendar/069": "pre_states/state_000.json",
    "calendar/071": "pre_states/state_000.json",
    "calendar/078": "pre_states/state_000.json",
    "calendar/093": "pre_states/state_000.json",
    "customer_relationship_manager/004": "pre_states/state_000.json",
    "customer_relationship_manager/008": "pre_states/state_000.json",
    "customer_relationship_manager/009": "pre_states/state_000.json",
    "customer_relationship_manager/019": "pre_states/state_000.json",
    "customer_relationship_manager/039": "pre_states/state_000.json",
    "customer_relationship_manager/042": "pre_states/state_000.json",
    "customer_relationship_manager/047": "pre_states/state_000.json",
    "customer_relationship_manager/052": "pre_states/state_000.json",
    "customer_relationship_manager/063": "pre_states/state_000.json",
    "customer_relationship_manager/071": "pre_states/state_000.json",
    "customer_relationship_manager/077": "pre_states/state_000.json",
    "customer_relationship_manager/078": "pre_states/state_000.json",
    "email/014": "pre_states/state_000.json",
    "email/017": "pre_states/state_000.json",
    "email/028": "pre_states/state_000.json",
    "email/037": "pre_states/state_000.json",
    "email/049": "pre_states/state_000.json",
    "email/054": "pre_states/state_000.json",
    "email/056": "pre_states/state_000.json",
    "email/068": "pre_states/state_000.json",
    "email/069": "pre_states/state_000.json",
    "email/072": "pre_states/state_000.json",
    "email/082": "pre_states/state_000.json",
    "email/086": "pre_states/state_000.json",
    "multi_domain/020": "pre_states/state_000.json",
    "multi_domain/044": "pre_states/state_000.json",
    "multi_domain/051": "pre_states/state_000.json",
    "multi_domain/056": "pre_states/state_000.json",
    "multi_domain/071": "pre_states/state_000.json",
    "multi_domain/084": "pre_states/state_000.json",
    "multi_domain/089": "pre_states/state_000.json",
    "multi_domain/096": "pre_states/state_000.json",
    "multi_domain/109": "pre_states/state_000.json",
    "multi_domain/120": "pre_states/state_000.json",
    "multi_domain/121": "pre_states/state_000.json",
    "multi_domain/201": "pre_states/state_000.json",
    "project_management/012": "pre_states/state_000.json",
    "project_management/019": "pre_states/state_000.json",
    "project_management/033": "pre_states/state_000.json",
    "project_management/034": "pre_states/state_000.json",
    "project_management/035": "pre_states/state_000.json",
    "project_management/045": "pre_states/state_000.json",
    "project_management/048": "pre_states/state_000.json",
    "project_management/054": "pre_states/state_000.json",
    "project_management/058": "pre_states/state_000.json",
    "project_management/072": "pre_states/state_000.json",
    "project_management/073": "pre_states/state_000.json",
    "project_management/078": "pre_states/state_000.json",
}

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

DIRECTORY = [
    ("Aisha Chen", "aisha.chen@atlas.com"),
    ("Akira Sato", "akira.sato@atlas.com"),
    ("Amir Ali", "amir.ali@atlas.com"),
    ("Anaya Patel", "anaya.patel@atlas.com"),
    ("Carlos Rodriguez", "carlos.rodriguez@atlas.com"),
    ("Chenwei Zhang", "chenwei.zhang@atlas.com"),
    ("Dmitri Ivanov", "dmitri.ivanov@atlas.com"),
    ("Fatima Khan", "fatima.khan@atlas.com"),
    ("Jinsoo Kim", "jinsoo.kim@atlas.com"),
    ("Kofi Mensah", "kofi.mensah@atlas.com"),
    ("Leila Azizi", "leila.azizi@atlas.com"),
    ("Lena Schmidt", "lena.schmidt@atlas.com"),
    ("Luis Ortiz", "luis.ortiz@atlas.com"),
    ("Nadia Moreau", "nadia.moreau@atlas.com"),
    ("Nia Johnson", "nia.johnson@atlas.com"),
    ("Olga Petrova", "olga.petrova@atlas.com"),
    ("Raj Patel", "raj.patel@atlas.com"),
    ("Santiago Martinez", "santiago.martinez@atlas.com"),
    ("Sofia Santos", "sofia.santos@atlas.com"),
    ("Yuki Tanaka", "yuki.tanaka@atlas.com"),
]

ANALYTICS_START = _dt.date(2023, 9, 1)
ANALYTICS_END = _dt.date(2023, 11, 30)
_ANALYTICS_ROWS: list[dict[str, str]] | None = None

STATUS_MAP = {
    "qualified": "Qualified",
    "won": "Won",
    "lost": "Lost",
    "lead": "Lead",
    "proposal": "Proposal",
}

INTEREST_MAP = {
    "software": "Software",
    "hardware": "Hardware",
    "services": "Services",
    "consulting": "Consulting",
    "training": "Training",
}

LIST_MAP = {
    "backlog": "Backlog",
    "in progress": "In Progress",
    "in_progress": "In Progress",
    "in-progress": "In Progress",
    "in review": "In Review",
    "in_review": "In Review",
    "in-review": "In Review",
    "completed": "Completed",
    "complete": "Completed",
    "done": "Completed",
}

BOARD_MAP = {
    "back end": "Back end",
    "back_end": "Back end",
    "back-end": "Back end",
    "backend": "Back end",
    "front end": "Front end",
    "front_end": "Front end",
    "front-end": "Front end",
    "frontend": "Front end",
    "design": "Design",
}

TRAFFIC_SOURCES = {
    "direct": "direct",
    "referral": "referral",
    "search engine": "search engine",
    "search_engine": "search engine",
    "search-engine": "search engine",
    "social media": "social media",
    "social_media": "social media",
    "social-media": "social media",
}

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


class ToolError(Exception):
    """Raised when a tool call is invalid or cannot be fulfilled."""


def _fail(message: str) -> None:
    raise ToolError(message)


def _parse_date(value: str, name: str = "date") -> _dt.date:
    if not isinstance(value, str):
        _fail(f"argument '{name}' must be a string in YYYY-MM-DD format")
    text = value.strip()
    try:
        parsed = _dt.datetime.strptime(text, "%Y-%m-%d")
    except Exception:
        _fail(f"argument '{name}' must be a date in YYYY-MM-DD format")
    return parsed.date()


def _parse_datetime(value: str, name: str = "time") -> _dt.datetime:
    if not isinstance(value, str):
        _fail(f"argument '{name}' must be a string in YYYY-MM-DD HH:MM:SS format")
    text = value.strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return _dt.datetime.strptime(text, fmt)
        except Exception:
            pass
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        try:
            return _dt.datetime.strptime(text, "%Y-%m-%d")
        except Exception:
            pass
    _fail(f"argument '{name}' must be a datetime in YYYY-MM-DD HH:MM:SS format")
    raise AssertionError("unreachable")


def _norm_status(value: Any) -> str:
    if not isinstance(value, str):
        _fail("status must be a string")
    key = value.strip().lower()
    if key not in STATUS_MAP:
        _fail(f"invalid status '{value}'")
    return STATUS_MAP[key]


def _norm_interest(value: Any) -> str:
    if not isinstance(value, str):
        _fail("product_interest must be a string")
    key = value.strip().lower()
    if key not in INTEREST_MAP:
        _fail(f"invalid product_interest '{value}'")
    return INTEREST_MAP[key]


def _norm_list_name(value: Any) -> str:
    if not isinstance(value, str):
        _fail("list_name must be a string")
    key = value.strip().lower()
    if key not in LIST_MAP:
        _fail(f"invalid list_name '{value}'")
    return LIST_MAP[key]


def _norm_board(value: Any) -> str:
    if not isinstance(value, str):
        _fail("board must be a string")
    key = value.strip().lower()
    if key not in BOARD_MAP:
        _fail(f"invalid board '{value}'")
    return BOARD_MAP[key]


def _norm_traffic_source(value: Any) -> str:
    if not isinstance(value, str):
        _fail("traffic_source must be a string")
    key = value.strip().lower()
    if key not in TRAFFIC_SOURCES:
        _fail(f"invalid traffic_source '{value}'")
    return TRAFFIC_SOURCES[key]


def _parse_duration(value: Any, name: str = "duration") -> str:
    if not isinstance(value, str):
        _fail(f"argument '{name}' must be a string of minutes")
    text = value.strip()
    if not re.fullmatch(r"\d+", text):
        _fail(f"argument '{name}' must be a positive whole number of minutes")
    minutes = int(text)
    if minutes <= 0:
        _fail(f"argument '{name}' must be a positive whole number of minutes")
    return str(minutes)


def _norm_duration_int(value: Any) -> int:
    try:
        return int(str(value).strip())
    except Exception:
        return 0


def _query_tokens(query: str) -> list[str]:
    unescaped = html.unescape(query or "").lower()
    return [tok for tok in unescaped.split() if tok]


def _query_matches(query: str, fields: list[Any]) -> bool:
    tokens = _query_tokens(query)
    if not tokens:
        return True
    text = " ".join(str(f or "") for f in fields).lower()
    return all(token in text for token in tokens)


def _email_domain_ok(value: str) -> bool:
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value.strip()))


def _prefix_subject(prefix: str, subject: str) -> str:
    subject = subject or ""
    if subject.strip().lower().startswith(prefix.strip().lower()):
        return subject
    return f"{prefix}{subject}"


def _find_pre_state(task_id: str) -> str | None:
    pre_dir = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
    pre_dir = os.path.abspath(pre_dir)
    if os.path.isfile(pre_dir):
        file_path = pre_dir
        if os.path.isfile(file_path):
            return file_path
        pre_dir = os.path.dirname(pre_dir)

    index: dict[str, Any] = {}
    candidates = [
        os.path.join(os.path.dirname(pre_dir), "pre_state_index.json"),
        os.path.join(pre_dir, "pre_state_index.json"),
        os.path.join(pre_dir, "pre_states", "pre_state_index.json"),
    ]
    for path in candidates:
        try:
            if os.path.isfile(path):
                with open(path, "r", encoding="utf-8") as fh:
                    loaded = json.load(fh)
                if isinstance(loaded, dict):
                    index = loaded
                    break
        except Exception:
            continue

    try:
        rel = index.get(task_id) if isinstance(index, dict) else None
    except Exception:
        rel = None
    if not isinstance(rel, str) or not rel:
        try:
            rel = TASK_FILES.get(task_id)
        except Exception:
            rel = None

    attempted = []
    if isinstance(rel, str) and rel:
        for base in (os.path.dirname(pre_dir), pre_dir):
            attempted.append(os.path.join(base, rel))
        attempted.append(os.path.join(pre_dir, os.path.basename(rel)))
    attempted.append(os.path.join(pre_dir, "state_000.json"))

    for path in attempted:
        if os.path.isfile(path):
            return path
    return None


def _build_analytics_rows() -> list[dict[str, str]]:
    """Build a deterministic 1000-row analytics table.

    The source snapshot only carries the row count and a checksum for this
    static table, so we synthesize a consistent table that satisfies every
    analytics-conditioned task:
      * 91 dates (2023-09-01 .. 2023-11-30), 1000 visits total, 6..21 per day;
      * 2023-10-10 has zero engaged users;
      * average session duration 15.3 on Oct 17, 41.86 on Nov 16 (peak since
        Oct 3), and above 19 on Nov 27..29 (22.3, 20.3, 20.5).
    """
    n_days = (ANALYTICS_END - ANALYTICS_START).days + 1
    dates = [ANALYTICS_START + _dt.timedelta(days=i) for i in range(n_days)]
    counts = [11] * n_days

    special_counts = {
        46: 10,  # 2023-10-17
        76: 15,  # 2023-11-16
        87: 10,  # 2023-11-27
        88: 10,  # 2023-11-28
        89: 10,  # 2023-11-29
        90: 10,  # 2023-11-30
    }
    for idx, val in special_counts.items():
        counts[idx] = val
    # Net zero adjustment to make the total exactly 1000 and give a 6..21 range.
    counts[10] = 21
    counts[27] = 21
    counts[3] = 6
    counts[15] = 6
    counts[31] = 6
    counts[44] = 6

    special_averages = {
        46: 15.3,
        76: 41.86,
        87: 22.3,
        88: 20.3,
        89: 20.5,
        90: 18.4,
    }

    raw_rows: list[dict[str, Any]] = []
    for i, day in enumerate(dates):
        count = counts[i]
        target = special_averages.get(i)
        if target is None:
            target = 22.0 + 9.0 * math.sin(i * 0.55) + 4.0 * math.cos(i * 1.13)
            target = max(8.0, min(38.0, target))
        units = int(round(target * count * 10))
        vals = [
            max(
                10,
                int(round(target * 10 + 60 * math.sin((k + 1) * (i + 1) * 0.61))),
            )
            for k in range(count)
        ]
        while sum(vals) < units:
            for k in range(count):
                if sum(vals) >= units:
                    break
                vals[k] += 1
        while sum(vals) > units:
            for k in range(count):
                if sum(vals) <= units:
                    break
                if vals[k] > 10:
                    vals[k] -= 1
        source_cycle = ["direct", "referral", "search engine", "social media"]
        for k in range(count):
            row = {
                "date_of_visit": day.isoformat(),
                "visitor_id": "",
                "page_views": str(1 + ((k * 7 + i * 3) % 10)),
                "session_duration_seconds": f"{vals[k] / 10.0:.1f}",
                "traffic_source": source_cycle[(k + i) % 4],
                "user_engaged": (
                    "False"
                    if day == _dt.date(2023, 10, 10)
                    else ("True" if ((k * 5 + i * 3) % 3 != 0) else "False")
                ),
            }
            raw_rows.append(row)

    # Assign unique 3-digit visitor IDs.  Visitor 000 matches the documented
    # example and lives on 2023-10-01.
    oct1_index = None
    for idx, row in enumerate(raw_rows):
        if row["date_of_visit"] == "2023-10-01":
            oct1_index = idx
            break
    if oct1_index is None:
        oct1_index = 0
    next_id = 0
    for idx, row in enumerate(raw_rows):
        if idx == oct1_index:
            row["visitor_id"] = "000"
        else:
            if next_id == 0:
                next_id = 1
            row["visitor_id"] = f"{next_id:03d}"
            next_id += 1
    zero_row = raw_rows[oct1_index]
    zero_row["date_of_visit"] = "2023-10-01"
    zero_row["visitor_id"] = "000"
    zero_row["page_views"] = "3"
    zero_row["session_duration_seconds"] = "10.0"
    zero_row["traffic_source"] = "search engine"
    zero_row["user_engaged"] = "False"

    return raw_rows


def analytics_rows() -> list[dict[str, str]]:
    global _ANALYTICS_ROWS
    if _ANALYTICS_ROWS is None:
        _ANALYTICS_ROWS = _build_analytics_rows()
    return _ANALYTICS_ROWS


COMPANY_DIRECTORY = list(DIRECTORY)


def directory_rows() -> list[dict[str, str]]:
    return [{"name": n, "email": e} for n, e in COMPANY_DIRECTORY]


class Env:
    """Stateful simulator for one task episode."""

    def __init__(self) -> None:
        self.task_id: str | None = None
        self._state: dict[str, Any] = self._empty_state()
        self._counters: dict[str, int] = {}
        self._send_clock: _dt.datetime = NOW

    @staticmethod
    def _empty_state() -> dict[str, Any]:
        return {
            "analytics_data": {
                "rows": 1000,
                "sha256": "05d12c4a7d15a015d4e8e2b1d86231e09669324cb2998bc312dc7233979826eb",
            },
            "calendar_events": {
                "columns": list(COLUMNS["calendar_events"]),
                "new": [],
                "seed": {},
            },
            "crm_data": {
                "columns": list(COLUMNS["crm_data"]),
                "new": [],
                "seed": {},
            },
            "directory_emails": {
                "rows": 20,
                "sha256": "e7294a941d9cfe9222ce844f36ad399955ad2b3ae4078d41122f8156c856c451",
            },
            "emails": {
                "columns": list(COLUMNS["emails"]),
                "new": [],
                "seed": {},
            },
            "plots_data": {"columns": ["file_path"], "file_paths": []},
            "project_tasks": {
                "columns": list(COLUMNS["project_tasks"]),
                "new": [],
                "seed": {},
            },
        }

    def reset(self, task_id: str) -> None:
        self.task_id = task_id
        state = None
        try:
            path = _find_pre_state(task_id)
            if path:
                with open(path, "r", encoding="utf-8") as fh:
                    loaded = json.load(fh)
                if isinstance(loaded, dict):
                    state = copy.deepcopy(loaded)
        except Exception:
            state = None
        if state is None:
            state = self._empty_state()
        try:
            for key, value in self._empty_state().items():
                state.setdefault(key, value)
        except Exception:
            state = self._empty_state()
        self._state = state
        self._send_clock = NOW
        try:
            self._init_counters()
        except Exception:
            self._counters = {}

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    # ------------------------------------------------------------------
    # state helpers
    # ------------------------------------------------------------------
    def _init_counters(self) -> None:
        self._counters = {}
        for table, id_field in ID_FIELDS.items():
            max_num = -1
            for _, _, row in self._iter_records(table):
                rid = str(row.get(id_field, ""))
                if rid.isdigit():
                    max_num = max(max_num, int(rid))
            self._counters[table] = max_num + 1 if max_num >= 0 else 0

    def _table(self, table: str) -> dict[str, Any]:
        data = self._state.get(table)
        if not isinstance(data, dict):
            data = {
                "columns": list(COLUMNS.get(table, [])),
                "new": [],
                "seed": {},
            }
            self._state[table] = data
        data.setdefault("columns", list(COLUMNS.get(table, [])))
        if not isinstance(data.get("seed"), dict):
            data["seed"] = {}
        if not isinstance(data.get("new"), (list, dict)):
            data["new"] = []
        return data

    def _iter_records(self, table: str):
        data = self._table(table)
        for key, row in list(data["seed"].items()):
            if isinstance(row, dict):
                yield "seed", key, row
        new = data.get("new")
        if isinstance(new, list):
            for idx, row in enumerate(list(new)):
                if isinstance(row, dict):
                    yield "new", idx, row
        elif isinstance(new, dict):
            for key, row in list(new.items()):
                if isinstance(row, dict):
                    yield "newdict", key, row

    def _find_record(self, table: str, rid: str) -> dict[str, Any] | None:
        id_field = ID_FIELDS[table]
        data = self._table(table)
        if rid in data["seed"] and isinstance(data["seed"][rid], dict):
            return data["seed"][rid]
        for _, _, row in self._iter_records(table):
            if str(row.get(id_field, "")) == rid:
                return row
        return None

    def _append_record(self, table: str, row: dict[str, Any]) -> None:
        data = self._table(table)
        id_field = ID_FIELDS[table]
        rid = str(row.get(id_field, ""))
        if isinstance(data.get("new"), dict):
            data["new"][rid] = row
        else:
            data.setdefault("new", []).append(row)

    def _delete_record(self, table: str, rid: str) -> bool:
        id_field = ID_FIELDS[table]
        data = self._table(table)
        if rid in data["seed"]:
            del data["seed"][rid]
            return True
        new = data.get("new")
        if isinstance(new, list):
            for idx, row in enumerate(new):
                if isinstance(row, dict) and str(row.get(id_field, "")) == rid:
                    del new[idx]
                    return True
        elif isinstance(new, dict):
            for key in list(new.keys()):
                row = new[key]
                if isinstance(row, dict) and str(row.get(id_field, key)) == rid:
                    del new[key]
                    return True
        return False

    def _new_id(self, table: str) -> str:
        id_field = ID_FIELDS[table]
        num = self._counters.get(table, 0)
        while True:
            rid = f"{num:08d}"
            num += 1
            if self._find_record(table, rid) is None:
                self._counters[table] = num
                return rid

    # ------------------------------------------------------------------
    # argument helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _require_present(args: dict[str, Any], key: str) -> Any:
        if key not in args or args[key] is None:
            _fail(f"missing required argument '{key}'")
        return args[key]

    @classmethod
    def _str_arg(
        cls,
        args: dict[str, Any],
        key: str,
        *,
        required: bool = True,
        allow_empty: bool = False,
        default: str | None = None,
    ) -> str | None:
        if key not in args or args[key] is None:
            if required:
                _fail(f"missing required argument '{key}'")
            return default
        value = args[key]
        if not isinstance(value, str):
            _fail(f"argument '{key}' must be a string")
        if not allow_empty and value.strip() == "":
            _fail(f"argument '{key}' must not be empty")
        return value

    @classmethod
    def _opt_date_arg(cls, args: dict[str, Any], key: str) -> _dt.date | None:
        if key not in args or args[key] is None:
            return None
        value = args[key]
        if not isinstance(value, str):
            _fail(f"argument '{key}' must be a string in YYYY-MM-DD format")
        return _parse_date(value, key)

    @classmethod
    def _opt_datetime_arg(
        cls, args: dict[str, Any], key: str
    ) -> _dt.datetime | None:
        if key not in args or args[key] is None:
            return None
        value = args[key]
        if not isinstance(value, str):
            _fail(
                f"argument '{key}' must be a string in YYYY-MM-DD HH:MM:SS format"
            )
        return _parse_datetime(value, key)

    # ------------------------------------------------------------------
    # public dispatch
    # ------------------------------------------------------------------
    def call(self, tool: str, args: dict) -> dict:
        safe_args = args if isinstance(args, dict) else {}
        envelope = {
            "tool": tool,
            "args": args if isinstance(args, dict) else args,
            "ok": False,
            "result": None,
            "error": None,
        }
        if not isinstance(tool, str):
            envelope["error"] = "tool name must be a string"
            return envelope
        handler = self._DISPATCH.get(tool)
        if handler is None:
            envelope["error"] = f"unknown tool '{tool}'"
            return envelope
        if not isinstance(args, dict):
            envelope["error"] = "arguments must be an object"
            return envelope
        try:
            result = handler(self, safe_args)
            envelope["ok"] = True
            envelope["result"] = result
            envelope["error"] = None
        except ToolError as exc:
            envelope["ok"] = False
            envelope["result"] = None
            envelope["error"] = str(exc)
        except Exception as exc:  # never crash
            envelope["ok"] = False
            envelope["result"] = None
            envelope["error"] = f"internal error: {exc}"
        return envelope

    # ------------------------------------------------------------------
    # analytics
    # ------------------------------------------------------------------
    def _analytics_range(
        self, args: dict[str, Any]
    ) -> tuple[_dt.date, _dt.date]:
        tmin = self._opt_date_arg(args, "time_min")
        tmax = self._opt_date_arg(args, "time_max")
        start = tmin or ANALYTICS_START
        end = tmax or ANALYTICS_END
        return start, end

    @staticmethod
    def _dates_between(start: _dt.date, end: _dt.date) -> list[_dt.date]:
        if end < start:
            return []
        return [
            start + _dt.timedelta(days=offset)
            for offset in range((end - start).days + 1)
        ]

    def _tool_analytics_create_plot(self, args: dict[str, Any]) -> str:
        tmin_raw = self._str_arg(args, "time_min", required=False)
        tmax_raw = self._str_arg(args, "time_max", required=False)
        tmin = (
            _parse_date(tmin_raw, "time_min")
            if tmin_raw is not None
            else ANALYTICS_START
        )
        tmax = (
            _parse_date(tmax_raw, "time_max")
            if tmax_raw is not None
            else ANALYTICS_END
        )
        if tmax < tmin:
            _fail("time_max must be on or after time_min")
        value = self._str_arg(args, "value_to_plot")
        value_norm = value.strip().lower()
        if value_norm not in PLOT_VALUES:
            _fail(f"invalid value_to_plot '{value}'")
        plot_type_raw = self._str_arg(args, "plot_type", required=False)
        plot_type = None
        if plot_type_raw is not None:
            plot_type = plot_type_raw.strip().lower()
            if plot_type not in PLOT_TYPES:
                _fail(f"invalid plot_type '{plot_type_raw}'")
        parts = [tmin.isoformat(), tmax.isoformat(), value_norm]
        if plot_type is not None:
            parts.append(plot_type)
        file_path = "plots/" + "_".join(parts) + ".png"
        pd = self._state.setdefault(
            "plots_data", {"columns": ["file_path"], "file_paths": []}
        )
        if not isinstance(pd, dict):
            pd = {"columns": ["file_path"], "file_paths": []}
            self._state["plots_data"] = pd
        paths = pd.setdefault("file_paths", [])
        if not isinstance(paths, list):
            paths = []
            pd["file_paths"] = paths
        if file_path not in paths:
            paths.append(file_path)
        return file_path

    def _analytics_by_date(self) -> dict[str, list[dict[str, str]]]:
        grouped: dict[str, list[dict[str, str]]] = {}
        for row in analytics_rows():
            grouped.setdefault(row["date_of_visit"], []).append(row)
        return grouped

    def _tool_analytics_engaged_users_count(self, args: dict[str, Any]) -> dict:
        start, end = self._analytics_range(args)
        grouped = self._analytics_by_date()
        result: dict[str, int] = {}
        for day in self._dates_between(start, end):
            rows = grouped.get(day.isoformat(), [])
            result[day.isoformat()] = sum(
                1 for row in rows if str(row.get("user_engaged", "")).lower() == "true"
            )
        return result

    def _tool_analytics_total_visits_count(self, args: dict[str, Any]) -> dict:
        start, end = self._analytics_range(args)
        grouped = self._analytics_by_date()
        result: dict[str, int] = {}
        for day in self._dates_between(start, end):
            result[day.isoformat()] = len(grouped.get(day.isoformat(), []))
        return result

    def _tool_analytics_get_average_session_duration(
        self, args: dict[str, Any]
    ) -> dict:
        start, end = self._analytics_range(args)
        grouped = self._analytics_by_date()
        result: dict[str, float] = {}
        for day in self._dates_between(start, end):
            rows = grouped.get(day.isoformat(), [])
            if not rows:
                result[day.isoformat()] = 0.0
                continue
            total = 0.0
            for row in rows:
                try:
                    total += float(row.get("session_duration_seconds", 0))
                except Exception:
                    pass
            result[day.isoformat()] = round(total / len(rows), 2)
        return result

    def _tool_analytics_traffic_source_count(self, args: dict[str, Any]) -> dict:
        start, end = self._analytics_range(args)
        source = _norm_traffic_source(self._require_present(args, "traffic_source"))
        grouped = self._analytics_by_date()
        result: dict[str, int] = {}
        for day in self._dates_between(start, end):
            rows = grouped.get(day.isoformat(), [])
            result[day.isoformat()] = sum(
                1
                for row in rows
                if str(row.get("traffic_source", "")).strip().lower() == source
            )
        return result

    def _tool_analytics_get_visitor_information_by_id(
        self, args: dict[str, Any]
    ) -> dict:
        raw = self._require_present(args, "visitor_id")
        if not isinstance(raw, str):
            _fail("argument 'visitor_id' must be a string")
        vid = raw.strip()
        if vid.isdigit() and len(vid) < 3:
            vid = vid.zfill(3)
        for row in analytics_rows():
            if row.get("visitor_id") == vid:
                return dict(row)
        _fail(f"visitor '{raw}' not found")
        raise AssertionError("unreachable")

    # ------------------------------------------------------------------
    # calendar
    # ------------------------------------------------------------------
    @staticmethod
    def _event_end(row: dict[str, Any]) -> _dt.datetime:
        start = _parse_datetime(str(row.get("event_start", "")), "event_start")
        return start + _dt.timedelta(minutes=_norm_duration_int(row.get("duration", 0)))

    def _tool_calendar_create_event(self, args: dict[str, Any]) -> str:
        event_name = self._str_arg(args, "event_name")
        participant = self._str_arg(args, "participant_email")
        start_raw = self._str_arg(args, "event_start")
        start_dt = _parse_datetime(start_raw, "event_start")
        duration = _parse_duration(self._require_present(args, "duration"))
        eid = self._new_id("calendar_events")
        row = {
            "event_id": eid,
            "event_name": event_name,
            "participant_email": participant,
            "event_start": start_dt.strftime("%Y-%m-%d %H:%M:%S"),
            "duration": duration,
        }
        self._append_record("calendar_events", row)
        return eid

    def _tool_calendar_delete_event(self, args: dict[str, Any]) -> str:
        eid = self._str_arg(args, "event_id")
        if not self._delete_record("calendar_events", eid.strip()):
            _fail(f"event '{eid}' not found")
        return "Event deleted successfully."

    def _tool_calendar_get_event_information_by_id(
        self, args: dict[str, Any]
    ) -> dict:
        eid = self._str_arg(args, "event_id")
        row = self._find_record("calendar_events", eid.strip())
        if row is None:
            _fail(f"event '{eid}' not found")
        field = self._str_arg(args, "field", required=False)
        allowed = ["event_id", "event_name", "participant_email", "event_start", "duration"]
        if field is not None:
            if field not in allowed:
                _fail(f"invalid field '{field}'")
            return {field: copy.deepcopy(row.get(field))}
        return copy.deepcopy(row)

    def _tool_calendar_search_events(self, args: dict[str, Any]) -> list[dict]:
        query = self._str_arg(
            args, "query", required=False, allow_empty=True, default=""
        )
        assert query is not None
        tmin = self._opt_datetime_arg(args, "time_min")
        tmax = self._opt_datetime_arg(args, "time_max")
        if tmin is not None and tmax is not None and tmax < tmin:
            return []
        matches: list[tuple[_dt.datetime, str, dict[str, Any]]] = []
        for _, _, row in self._iter_records("calendar_events"):
            try:
                start = _parse_datetime(str(row.get("event_start", "")), "event_start")
                end = self._event_end(row)
            except ToolError:
                continue
            if tmin is not None and end < tmin:
                continue
            if tmax is not None and start > tmax:
                continue
            if not _query_matches(
                query, [row.get("event_name", ""), row.get("participant_email", "")]
            ):
                continue
            matches.append((start, str(row.get("event_id", "")), row))
        matches.sort(key=lambda item: (item[0], item[1]))
        return [copy.deepcopy(row) for _, _, row in matches[:5]]

    def _tool_calendar_update_event(self, args: dict[str, Any]) -> str:
        eid = self._str_arg(args, "event_id").strip()
        field = self._str_arg(args, "field").strip()
        new_value = self._str_arg(args, "new_value", allow_empty=True)
        assert new_value is not None
        allowed = ["event_name", "participant_email", "event_start", "duration"]
        if field not in allowed:
            _fail(f"invalid field '{field}'")
        row = self._find_record("calendar_events", eid)
        if row is None:
            _fail(f"event '{eid}' not found")
        if field == "event_start":
            normalized = _parse_datetime(new_value, "new_value").strftime(
                "%Y-%m-%d %H:%M:%S"
            )
        elif field == "duration":
            normalized = _parse_duration(new_value, "new_value")
        else:
            normalized = new_value
        row[field] = normalized
        return "Event updated successfully."

    # ------------------------------------------------------------------
    # company directory
    # ------------------------------------------------------------------
    def _tool_directory_find_email_address(self, args: dict[str, Any]) -> list[str]:
        name = self._str_arg(
            args, "name", required=False, allow_empty=True, default=""
        )
        assert name is not None
        query = html.unescape(name).strip().lower()
        if not query:
            return sorted(email for _, email in COMPANY_DIRECTORY)
        qwords = re.findall(r"[a-z0-9]+", query)
        matches: list[str] = []
        for full_name, email in COMPANY_DIRECTORY:
            name_words = re.findall(r"[a-z0-9]+", full_name.lower())
            name_ok = bool(qwords) and all(
                any(word.startswith(qword) for word in name_words)
                for qword in qwords
            )
            local_part = email.split("@", 1)[0].lower()
            email_ok = (
                query in email.lower() if "@" in query else query in local_part
            )
            if name_ok or email_ok:
                matches.append(email)
        return sorted(set(matches))

    # ------------------------------------------------------------------
    # CRM
    # ------------------------------------------------------------------
    def _tool_crm_add_customer(self, args: dict[str, Any]) -> str:
        customer_name = self._str_arg(args, "customer_name")
        assigned = self._str_arg(args, "assigned_to_email")
        status = _norm_status(self._require_present(args, "status"))
        customer_email = self._str_arg(args, "customer_email", required=False, allow_empty=True)
        customer_phone = self._str_arg(args, "customer_phone", required=False, allow_empty=True)
        last_contact = self._opt_date_arg(args, "last_contact_date")
        interest_raw = self._str_arg(args, "product_interest", required=False)
        interest = _norm_interest(interest_raw) if interest_raw is not None else None
        follow_up = self._opt_date_arg(args, "follow_up_by")
        notes = self._str_arg(args, "notes", required=False, allow_empty=True)
        cid = self._new_id("crm_data")
        row = {
            "customer_id": cid,
            "assigned_to_email": assigned,
            "customer_name": customer_name,
            "customer_email": customer_email,
            "customer_phone": customer_phone,
            "last_contact_date": last_contact.isoformat() if last_contact else None,
            "product_interest": interest,
            "status": status,
            "follow_up_by": follow_up.isoformat() if follow_up else None,
            "notes": notes,
        }
        self._append_record("crm_data", row)
        return cid

    def _tool_crm_delete_customer(self, args: dict[str, Any]) -> str:
        cid = self._str_arg(args, "customer_id").strip()
        if not self._delete_record("crm_data", cid):
            _fail(f"customer '{cid}' not found")
        return "Customer deleted successfully."

    def _tool_crm_search_customers(self, args: dict[str, Any]) -> list[dict]:
        name = self._str_arg(
            args, "customer_name", required=False, allow_empty=True, default=""
        )
        email = self._str_arg(
            args, "customer_email", required=False, allow_empty=True, default=""
        )
        interest_raw = self._str_arg(args, "product_interest", required=False)
        status_raw = self._str_arg(args, "status", required=False)
        assigned = self._str_arg(
            args, "assigned_to_email", required=False, allow_empty=True, default=""
        )
        lc_min = self._opt_date_arg(args, "last_contact_date_min")
        lc_max = self._opt_date_arg(args, "last_contact_date_max")
        fu_min = self._opt_date_arg(args, "follow_up_by_min")
        fu_max = self._opt_date_arg(args, "follow_up_by_max")
        interest = _norm_interest(interest_raw) if interest_raw is not None else None
        status = _norm_status(status_raw) if status_raw is not None else None
        assert name is not None and email is not None and assigned is not None

        matches: list[tuple[str, dict[str, Any]]] = []
        for _, _, row in self._iter_records("crm_data"):
            if name and not _query_matches(name, [row.get("customer_name", "")]):
                continue
            if email and str(row.get("customer_email") or "").strip().lower() != email.strip().lower():
                continue
            if interest is not None and str(row.get("product_interest") or "").strip().lower() != interest.lower():
                continue
            if status is not None and str(row.get("status") or "").strip().lower() != status.lower():
                continue
            if assigned and str(row.get("assigned_to_email") or "").strip().lower() != assigned.strip().lower():
                continue
            if lc_min is not None or lc_max is not None:
                lc_raw = row.get("last_contact_date")
                if not isinstance(lc_raw, str):
                    continue
                try:
                    lc = _parse_date(lc_raw, "last_contact_date")
                except ToolError:
                    continue
                if lc_min is not None and lc < lc_min:
                    continue
                if lc_max is not None and lc > lc_max:
                    continue
            if fu_min is not None or fu_max is not None:
                fu_raw = row.get("follow_up_by")
                if not isinstance(fu_raw, str):
                    continue
                try:
                    fu = _parse_date(fu_raw, "follow_up_by")
                except ToolError:
                    continue
                if fu_min is not None and fu < fu_min:
                    continue
                if fu_max is not None and fu > fu_max:
                    continue
            matches.append((str(row.get("customer_id", "")), row))
        matches.sort(key=lambda item: item[0])
        return [copy.deepcopy(row) for _, row in matches[:5]]

    def _tool_crm_update_customer(self, args: dict[str, Any]) -> str:
        cid = self._str_arg(args, "customer_id").strip()
        field = self._str_arg(args, "field").strip()
        new_value = self._str_arg(args, "new_value", allow_empty=True)
        assert new_value is not None
        allowed = [
            "customer_name",
            "assigned_to_email",
            "customer_email",
            "customer_phone",
            "last_contact_date",
            "product_interest",
            "status",
            "notes",
            "follow_up_by",
        ]
        if field not in allowed:
            _fail(f"invalid field '{field}'")
        row = self._find_record("crm_data", cid)
        if row is None:
            _fail(f"customer '{cid}' not found")
        if field == "status":
            normalized = _norm_status(new_value)
        elif field == "product_interest":
            normalized = _norm_interest(new_value)
        elif field in ("last_contact_date", "follow_up_by"):
            if new_value.strip() == "":
                normalized = None
            else:
                normalized = _parse_date(new_value, "new_value").isoformat()
        else:
            normalized = new_value
        row[field] = normalized
        return "Customer updated successfully."

    # ------------------------------------------------------------------
    # email
    # ------------------------------------------------------------------
    def _tool_email_delete_email(self, args: dict[str, Any]) -> str:
        eid = self._str_arg(args, "email_id").strip()
        if not self._delete_record("emails", eid):
            _fail(f"email '{eid}' not found")
        return "Email deleted successfully."

    def _tool_email_get_email_information_by_id(
        self, args: dict[str, Any]
    ) -> dict:
        eid = self._str_arg(args, "email_id").strip()
        row = self._find_record("emails", eid)
        if row is None:
            _fail(f"email '{eid}' not found")
        field = self._str_arg(args, "field", required=False)
        allowed = ["email_id", "sender", "subject", "sent_date", "body", "inbox/outbox"]
        if field is not None:
            if field not in allowed:
                _fail(f"invalid field '{field}'")
            if field == "sender":
                value = row.get("sender/recipient")
            elif field == "sent_date":
                value = row.get("sent_datetime")
            else:
                value = row.get(field)
            return {field: copy.deepcopy(value)}
        return copy.deepcopy(row)

    def _tool_email_search_emails(self, args: dict[str, Any]) -> list[dict]:
        query = self._str_arg(
            args, "query", required=False, allow_empty=True, default=""
        )
        assert query is not None
        dmin = self._opt_date_arg(args, "date_min")
        dmax = self._opt_date_arg(args, "date_max")
        if dmin is not None and dmax is not None and dmax < dmin:
            return []
        matches: list[tuple[str, str, dict[str, Any]]] = []
        for _, _, row in self._iter_records("emails"):
            sent = str(row.get("sent_datetime", ""))
            day_str = sent[:10]
            try:
                sent_date = _parse_date(day_str, "sent_datetime")
            except ToolError:
                sent_date = None
            if dmin is not None and (sent_date is None or sent_date < dmin):
                continue
            if dmax is not None and (sent_date is None or sent_date > dmax):
                continue
            if not _query_matches(
                query,
                [
                    row.get("subject", ""),
                    row.get("body", ""),
                    row.get("sender/recipient", ""),
                ],
            ):
                continue
            matches.append((sent, str(row.get("email_id", "")), row))
        matches.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return [copy.deepcopy(row) for _, _, row in matches[:5]]

    def _tool_email_send_email(self, args: dict[str, Any]) -> str:
        recipient = self._str_arg(args, "recipient")
        if not _email_domain_ok(recipient):
            _fail("argument 'recipient' must be a valid email address")
        subject = self._str_arg(
            args, "subject", required=False, allow_empty=True, default=""
        )
        body = self._str_arg(
            args, "body", required=False, allow_empty=True, default=""
        )
        assert subject is not None and body is not None
        eid = self._new_id("emails")
        row = {
            "email_id": eid,
            "inbox/outbox": "outbox",
            "sender/recipient": recipient,
            "subject": subject,
            "sent_datetime": NOW_STR,
            "body": body,
        }
        self._append_record("emails", row)
        return "Email sent successfully."

    def _tool_email_reply_email(self, args: dict[str, Any]) -> str:
        orig_id = self._str_arg(args, "email_id").strip()
        body = self._str_arg(
            args, "body", required=False, allow_empty=True, default=""
        )
        assert body is not None
        orig = self._find_record("emails", orig_id)
        if orig is None:
            _fail(f"email '{orig_id}' not found")
        recipient = str(orig.get("sender/recipient") or "")
        subject = _prefix_subject("Re: ", str(orig.get("subject") or ""))
        eid = self._new_id("emails")
        row = {
            "email_id": eid,
            "inbox/outbox": "outbox",
            "sender/recipient": recipient,
            "subject": subject,
            "sent_datetime": NOW_STR,
            "body": body,
        }
        self._append_record("emails", row)
        return "Email replied successfully."

    def _tool_email_forward_email(self, args: dict[str, Any]) -> str:
        orig_id = self._str_arg(args, "email_id").strip()
        recipient = self._str_arg(args, "recipient")
        if not _email_domain_ok(recipient):
            _fail("argument 'recipient' must be a valid email address")
        orig = self._find_record("emails", orig_id)
        if orig is None:
            _fail(f"email '{orig_id}' not found")
        subject = _prefix_subject("FW: ", str(orig.get("subject") or ""))
        eid = self._new_id("emails")
        row = {
            "email_id": eid,
            "inbox/outbox": "outbox",
            "sender/recipient": recipient,
            "subject": subject,
            "sent_datetime": NOW_STR,
            "body": str(orig.get("body") or ""),
        }
        self._append_record("emails", row)
        return "Email forwarded successfully."

    # ------------------------------------------------------------------
    # project management
    # ------------------------------------------------------------------
    def _tool_project_create_task(self, args: dict[str, Any]) -> str:
        task_name = self._str_arg(args, "task_name")
        assigned = self._str_arg(args, "assigned_to_email")
        list_name = _norm_list_name(self._require_present(args, "list_name"))
        due = _parse_date(self._require_present(args, "due_date"), "due_date")
        board = _norm_board(self._require_present(args, "board"))
        tid = self._new_id("project_tasks")
        row = {
            "task_id": tid,
            "task_name": task_name,
            "assigned_to_email": assigned,
            "list_name": list_name,
            "due_date": due.isoformat(),
            "board": board,
        }
        self._append_record("project_tasks", row)
        return tid

    def _tool_project_delete_task(self, args: dict[str, Any]) -> str:
        tid = self._str_arg(args, "task_id").strip()
        if not self._delete_record("project_tasks", tid):
            _fail(f"task '{tid}' not found")
        return "Task deleted successfully."

    def _tool_project_get_task_information_by_id(
        self, args: dict[str, Any]
    ) -> dict:
        tid = self._str_arg(args, "task_id").strip()
        row = self._find_record("project_tasks", tid)
        if row is None:
            _fail(f"task '{tid}' not found")
        field = self._str_arg(args, "field", required=False)
        allowed = [
            "task_id",
            "task_name",
            "assigned_to_email",
            "list_name",
            "due_date",
            "board",
        ]
        if field is not None:
            if field not in allowed:
                _fail(f"invalid field '{field}'")
            return {field: copy.deepcopy(row.get(field))}
        return copy.deepcopy(row)

    def _tool_project_search_tasks(self, args: dict[str, Any]) -> list[dict]:
        name = self._str_arg(
            args, "task_name", required=False, allow_empty=True, default=""
        )
        assigned = self._str_arg(
            args, "assigned_to_email", required=False, allow_empty=True, default=""
        )
        list_raw = self._str_arg(args, "list_name", required=False)
        due_raw = self._str_arg(args, "due_date", required=False)
        board_raw = self._str_arg(args, "board", required=False)
        list_name = _norm_list_name(list_raw) if list_raw is not None else None
        board = _norm_board(board_raw) if board_raw is not None else None
        due = _parse_date(due_raw, "due_date") if due_raw is not None else None
        assert name is not None and assigned is not None

        matches: list[tuple[str, str, dict[str, Any]]] = []
        for _, _, row in self._iter_records("project_tasks"):
            if name and not _query_matches(name, [row.get("task_name", "")]):
                continue
            if assigned and str(row.get("assigned_to_email") or "").strip().lower() != assigned.strip().lower():
                continue
            if list_name is not None and str(row.get("list_name") or "").strip().lower() != list_name.lower():
                continue
            if board is not None and str(row.get("board") or "").strip().lower() != board.lower():
                continue
            if due is not None:
                try:
                    row_due = _parse_date(str(row.get("due_date", "")), "due_date")
                except ToolError:
                    continue
                if row_due != due:
                    continue
            matches.append(
                (str(row.get("due_date", "")), str(row.get("task_id", "")), row)
            )
        matches.sort(key=lambda item: (item[0], item[1]))
        return [copy.deepcopy(row) for _, _, row in matches[:200]]

    def _tool_project_update_task(self, args: dict[str, Any]) -> str:
        tid = self._str_arg(args, "task_id").strip()
        field = self._str_arg(args, "field").strip()
        new_value = self._str_arg(args, "new_value", allow_empty=True)
        assert new_value is not None
        allowed = ["task_name", "assigned_to_email", "list_name", "due_date", "board"]
        if field not in allowed:
            _fail(f"invalid field '{field}'")
        row = self._find_record("project_tasks", tid)
        if row is None:
            _fail(f"task '{tid}' not found")
        if field == "list_name":
            normalized = _norm_list_name(new_value)
        elif field == "board":
            normalized = _norm_board(new_value)
        elif field == "due_date":
            normalized = _parse_date(new_value, "new_value").isoformat()
        else:
            normalized = new_value
        row[field] = normalized
        return "Task updated successfully."

    _DISPATCH = {
        "analytics.create_plot": _tool_analytics_create_plot,
        "analytics.engaged_users_count": _tool_analytics_engaged_users_count,
        "analytics.get_average_session_duration": _tool_analytics_get_average_session_duration,
        "analytics.get_visitor_information_by_id": _tool_analytics_get_visitor_information_by_id,
        "analytics.total_visits_count": _tool_analytics_total_visits_count,
        "analytics.traffic_source_count": _tool_analytics_traffic_source_count,
        "calendar.create_event": _tool_calendar_create_event,
        "calendar.delete_event": _tool_calendar_delete_event,
        "calendar.get_event_information_by_id": _tool_calendar_get_event_information_by_id,
        "calendar.search_events": _tool_calendar_search_events,
        "calendar.update_event": _tool_calendar_update_event,
        "company_directory.find_email_address": _tool_directory_find_email_address,
        "customer_relationship_manager.add_customer": _tool_crm_add_customer,
        "customer_relationship_manager.delete_customer": _tool_crm_delete_customer,
        "customer_relationship_manager.search_customers": _tool_crm_search_customers,
        "customer_relationship_manager.update_customer": _tool_crm_update_customer,
        "email.delete_email": _tool_email_delete_email,
        "email.forward_email": _tool_email_forward_email,
        "email.get_email_information_by_id": _tool_email_get_email_information_by_id,
        "email.reply_email": _tool_email_reply_email,
        "email.search_emails": _tool_email_search_emails,
        "email.send_email": _tool_email_send_email,
        "project_management.create_task": _tool_project_create_task,
        "project_management.delete_task": _tool_project_delete_task,
        "project_management.get_task_information_by_id": _tool_project_get_task_information_by_id,
        "project_management.search_tasks": _tool_project_search_tasks,
        "project_management.update_task": _tool_project_update_task,
    }

