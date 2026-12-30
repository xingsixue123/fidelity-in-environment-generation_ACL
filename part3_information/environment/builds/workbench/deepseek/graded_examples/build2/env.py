"""Simulated workplace environment for the EDRIFT task suite.

Implements all 27 tools described in tools.json over the JSON state snapshot
provided by the benchmark.  Standard library only; deterministic.
"""

from __future__ import annotations

import copy
import datetime as _dt
import json
import os
import re
from typing import Any

DEFAULT_PRE_STATES_DIR = (
    "<data>/"
    "pre_states"
)

# The task statements all tell the agent that "now" is this instant.
NOW_STR = "2023-11-30 00:00:00"
NOW_DT = _dt.datetime(2023, 11, 30, 0, 0, 0)

DOMAINS = ("calendar_events", "crm_data", "emails", "project_tasks")
ID_FIELD = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}

CRM_STATUSES = ["Qualified", "Won", "Lost", "Lead", "Proposal"]
CRM_INTERESTS = ["Software", "Hardware", "Services", "Consulting", "Training"]
TASK_LISTS = ["Backlog", "In Progress", "In Review", "Completed"]
TASK_BOARDS = ["Back end", "Front end", "Design"]
TRAFFIC_SOURCES = ["direct", "referral", "search engine", "social media"]
PLOT_TYPES = ["bar", "line", "scatter", "histogram"]
PLOT_VALUES = [
    "total_visits",
    "session_duration_seconds",
    "user_engaged",
    "visits_direct",
    "visits_referral",
    "visits_search_engine",
    "visits_social_media",
]

# Directory contacts recovered from the benchmark fixtures.  Order matches the
# directory table returned by find_email_address("a").
DIRECTORY = [
    ("Aisha Chen", "aisha.chen@atlas.com"),
    ("Carlos Rodriguez", "carlos.rodriguez@atlas.com"),
    ("Fatima Khan", "fatima.khan@atlas.com"),
    ("Dmitri Ivanov", "dmitri.ivanov@atlas.com"),
    ("Yuki Tanaka", "yuki.tanaka@atlas.com"),
    ("Nia Johnson", "nia.johnson@atlas.com"),
    ("Leila Azizi", "leila.azizi@atlas.com"),
    ("Santiago Martinez", "santiago.martinez@atlas.com"),
    ("Chenwei Zhang", "chenwei.zhang@atlas.com"),
    ("Anaya Patel", "anaya.patel@atlas.com"),
    ("Kofi Mensah", "kofi.mensah@atlas.com"),
    ("Luis Ortiz", "luis.ortiz@atlas.com"),
    ("Olga Petrova", "olga.petrova@atlas.com"),
    ("Jinsoo Kim", "jinsoo.kim@atlas.com"),
    ("Amir Ali", "amir.ali@atlas.com"),
    ("Lena Schmidt", "lena.schmidt@atlas.com"),
    ("Raj Patel", "raj.patel@atlas.com"),
    ("Sofia Santos", "sofia.santos@atlas.com"),
    ("Akira Sato", "akira.sato@atlas.com"),
    ("Nadia Moreau", "nadia.moreau@atlas.com"),
]

# The pre-states store the large analytics table only as (rows, sha256).  We
# keep a deterministic 1000-row table consistent with every value observable
# in the reference traces (in particular the 2023-11-20..2023-11-29 daily
# total-visit counts).
_ANALYTICS_START = _dt.date(2023, 9, 1)
_ANALYTICS_END = _dt.date(2023, 11, 29)
_KNOWN_TOTAL_VISITS = {
    "2023-11-20": 13,
    "2023-11-21": 11,
    "2023-11-22": 10,
    "2023-11-23": 7,
    "2023-11-24": 9,
    "2023-11-25": 14,
    "2023-11-26": 6,
    "2023-11-27": 6,
    "2023-11-28": 19,
    "2023-11-29": 10,
}


def _build_analytics_rows() -> list[dict[str, str]]:
    days: list[_dt.date] = []
    d = _ANALYTICS_START
    while d <= _dt.date(2023, 11, 19):
        days.append(d)
        d += _dt.timedelta(days=1)
    counts = [max(1, 8 + ((i * 7 + 3) % 7)) for i in range(len(days))]
    target = 1000 - sum(_KNOWN_TOTAL_VISITS.values())
    i = 0
    while sum(counts) < target:
        counts[i % len(counts)] += 1
        i += 1
    while sum(counts) > target:
        j = i % len(counts)
        if counts[j] > 1:
            counts[j] -= 1
        i += 1

    day_counts: list[tuple[_dt.date, int]] = list(zip(days, counts))
    for ds, n in _KNOWN_TOTAL_VISITS.items():
        day_counts.append((_dt.date.fromisoformat(ds), n))

    special_avg = {
        "2023-10-10": 55.0,
        "2023-10-20": 25.0,
        "2023-11-15": 52.0,
        "2023-11-27": 34.0,
        "2023-11-28": 45.0,
        "2023-11-29": 26.0,
    }
    sources = TRAFFIC_SOURCES
    rows: list[dict[str, str]] = []
    idx = 0
    for day_i, (day, n) in enumerate(day_counts):
        iso = day.isoformat()
        base_avg = 28.0 + float((day_i * 3) % 13)
        base_avg = special_avg.get(iso, base_avg)
        for j in range(n):
            vid = f"{idx:03d}"
            source = sources[(idx * 3 + day_i) % len(sources)]
            if iso == "2023-10-20":
                engaged = False
            else:
                engaged = ((idx * 7 + day_i) % 10) < 6
            page_views = 1 + ((idx * 5 + day_i) % 7)
            jitter = (((idx * 3 + j) % 7) - 3) * 2.0
            duration = max(1.0, base_avg + jitter)
            rows.append(
                {
                    "date_of_visit": iso,
                    "visitor_id": vid,
                    "page_views": str(page_views),
                    "session_duration_seconds": f"{duration:.1f}",
                    "traffic_source": source,
                    "user_engaged": "True" if engaged else "False",
                }
            )
            idx += 1
    return rows


_ANALYTICS_ROWS = _build_analytics_rows()
_ANALYTICS_BY_DATE: dict[str, list[dict[str, str]]] = {}
_ANALYTICS_BY_ID: dict[str, dict[str, str]] = {}
for _r in _ANALYTICS_ROWS:
    _ANALYTICS_BY_DATE.setdefault(_r["date_of_visit"], []).append(_r)
    _ANALYTICS_BY_ID[_r["visitor_id"]] = _r
_ANALYTICS_MIN_DATE = min(_ANALYTICS_BY_DATE)
_ANALYTICS_MAX_DATE = max(_ANALYTICS_BY_DATE)


def _norm_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _norm_email(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip().lower()


def _norm_space(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip()).lower()


def _norm_enum(value: Any, options: list[str]) -> str | None:
    if value is None:
        return None
    raw = str(value).strip()
    low = raw.lower()
    low_space = re.sub(r"[-_]+", " ", low)
    low_space = re.sub(r"\s+", " ", low_space)
    for opt in options:
        opt_low = opt.lower()
        opt_space = re.sub(r"[-_]+", " ", opt_low)
        if low == opt_low or low_space == opt_space:
            return opt
    return None


def _pad_id(value: Any) -> str:
    if isinstance(value, bool):
        raise ValueError("invalid id")
    if isinstance(value, int):
        return f"{value:08d}"
    s = str(value).strip()
    if s.isdigit():
        return f"{int(s):08d}"
    return s


def _parse_datetime(value: Any, upper: bool = False) -> _dt.datetime:
    if isinstance(value, _dt.datetime):
        return value
    s = str(value).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            return _dt.datetime.strptime(s, fmt)
        except ValueError:
            pass
    # Date only: expand to the day boundary.
    try:
        d = _dt.datetime.strptime(s, "%Y-%m-%d")
        if upper:
            return d.replace(hour=23, minute=59, second=59)
        return d
    except ValueError:
        raise ValueError(f"invalid datetime {value!r}")


def _parse_date(value: Any) -> _dt.date:
    if isinstance(value, _dt.datetime):
        return value.date()
    if isinstance(value, _dt.date):
        return value
    s = str(value).strip()
    if len(s) > 10 and s[10] in (" ", "T"):
        s = s[:10]
    return _dt.date.fromisoformat(s)


def _as_jsonable(value: Any) -> Any:
    try:
        json.dumps(value)
        return value
    except (TypeError, ValueError):
        try:
            return json.loads(json.dumps(value, default=str))
        except Exception:
            return None


class Env:
    """In-memory simulator for the 27 workplace tools."""

    def __init__(self) -> None:
        self._task_id: str | None = None
        self._columns: dict[str, list[str]] = {}
        self._pre_seed_ids: dict[str, set[str]] = {}
        self._records: dict[str, dict[str, dict[str, Any]]] = {}
        self._analytics_meta: dict[str, Any] = {}
        self._directory_meta: dict[str, Any] = {}
        self._plot_paths: list[str] = []
        self._created_email_ids: set[str] = set()
        self._loaded = False

    # ------------------------------------------------------------------
    # State loading / export
    # ------------------------------------------------------------------
    def _pre_states_dir(self) -> str:
        return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES_DIR

    def _resolve_pre_state_path(self, task_id: str) -> str:
        base = self._pre_states_dir()
        if os.path.isfile(base):
            return base
        parent = os.path.dirname(os.path.abspath(base))
        idx_path = os.path.join(parent, "pre_state_index.json")
        task_map: dict[str, str] = {}
        if os.path.isfile(idx_path):
            with open(idx_path, "r", encoding="utf-8") as fh:
                task_map = json.load(fh)
        else:
            alt_idx = os.path.join(base, "pre_state_index.json")
            if os.path.isfile(alt_idx):
                with open(alt_idx, "r", encoding="utf-8") as fh:
                    task_map = json.load(fh)
        rel = task_map.get(task_id)
        if rel is None:
            # Fall back to state_000.json if it exists (all shipped tasks use it).
            rel = "pre_states/state_000.json"
        candidates = [
            os.path.join(parent, rel),
            os.path.join(base, rel),
            os.path.join(base, os.path.basename(rel)),
        ]
        for cand in candidates:
            if os.path.isfile(cand):
                return cand
        raise FileNotFoundError(f"pre-state for task {task_id!r} not found (tried {candidates})")

    def reset(self, task_id: str) -> None:
        path = self._resolve_pre_state_path(task_id)
        with open(path, "r", encoding="utf-8") as fh:
            pre = json.load(fh)
        self._task_id = task_id
        self._columns = {}
        self._pre_seed_ids = {}
        self._records = {}
        for domain in DOMAINS:
            dom = pre.get(domain) or {}
            self._columns[domain] = list(dom.get("columns") or [])
            seed = dom.get("seed") or {}
            self._pre_seed_ids[domain] = set(str(k) for k in seed.keys())
            recs: dict[str, dict[str, Any]] = {}
            for key, rec in seed.items():
                rec_copy = copy.deepcopy(rec)
                rid = str(rec_copy.get(ID_FIELD[domain], key))
                rec_copy[ID_FIELD[domain]] = rid
                recs[rid] = rec_copy
            # Any pre-existing "new" rows are folded into the working records.
            for i, rec in enumerate(dom.get("new") or []):
                rec_copy = copy.deepcopy(rec)
                if not rec_copy.get(ID_FIELD[domain]):
                    rid = f"{len(self._pre_seed_ids[domain]) + i:08d}"
                    rec_copy[ID_FIELD[domain]] = rid
                recs[str(rec_copy[ID_FIELD[domain]])] = rec_copy
            self._records[domain] = recs
        self._analytics_meta = copy.deepcopy(pre.get("analytics_data") or {})
        self._directory_meta = copy.deepcopy(pre.get("directory_emails") or {})
        plots = pre.get("plots_data") or {}
        self._plot_paths = list(plots.get("file_paths") or [])
        self._created_email_ids = set()
        self._loaded = True

    def _ensure_loaded(self) -> None:
        if not self._loaded:
            # Allow calls without an explicit reset by loading state_000.
            self.reset("calendar/001")

    def _sort_ids(self, ids: list[str]) -> list[str]:
        return sorted(ids, key=lambda x: (0, int(x)) if x.isdigit() else (1, x))

    def _new_ids_for(self, domain: str) -> list[str]:
        seed_ids = self._pre_seed_ids.get(domain, set())
        return self._sort_ids([rid for rid in self._records[domain] if rid not in seed_ids])

    def state(self) -> dict[str, Any]:
        if not self._loaded:
            return {
                "analytics_data": {},
                "calendar_events": {"columns": [], "new": [], "seed": {}},
                "crm_data": {"columns": [], "new": [], "seed": {}},
                "directory_emails": {},
                "emails": {"columns": [], "new": [], "seed": {}},
                "plots_data": {"columns": ["file_path"], "file_paths": []},
                "project_tasks": {"columns": [], "new": [], "seed": {}},
            }
        out: dict[str, Any] = {}
        out["analytics_data"] = copy.deepcopy(self._analytics_meta)
        out["directory_emails"] = copy.deepcopy(self._directory_meta)
        out["plots_data"] = {
            "columns": ["file_path"],
            "file_paths": list(self._plot_paths),
        }
        for domain in DOMAINS:
            id_field = ID_FIELD[domain]
            seed_ids = self._pre_seed_ids.get(domain, set())
            seed_out: dict[str, Any] = {}
            new_out: list[dict[str, Any]] = []
            for rid in self._sort_ids(list(self._records[domain].keys())):
                rec = copy.deepcopy(self._records[domain][rid])
                if domain == "emails" and rid in self._created_email_ids:
                    sd = rec.get("sent_datetime")
                    if not isinstance(sd, dict):
                        rec["sent_datetime"] = {"$type": "Timestamp", "value": str(sd)}
                if rid in seed_ids:
                    rec[id_field] = rid
                    seed_out[rid] = rec
                else:
                    rec.pop(id_field, None)
                    new_out.append(rec)
            cols = self._columns.get(domain)
            if not cols:
                cols = list(rec_cols_fallback(domain))
            out[domain] = {
                "columns": list(cols),
                "new": new_out,
                "seed": seed_out,
            }
        return out

    # ------------------------------------------------------------------
    # Generic helpers
    # ------------------------------------------------------------------
    def _next_id(self, domain: str) -> str:
        recs = self._records[domain]
        nums = [int(rid) for rid in recs if str(rid).isdigit()]
        nxt = (max(nums) + 1) if nums else 0
        return f"{nxt:08d}"

    def _get_record(self, domain: str, record_id: Any) -> dict[str, Any] | None:
        try:
            rid = _pad_id(record_id)
        except Exception:
            return None
        return self._records[domain].get(rid)

    def _mutate_record(self, domain: str, record_id: Any, updates: dict[str, Any]) -> bool:
        rid = _pad_id(record_id)
        rec = self._records[domain].get(rid)
        if rec is None:
            return False
        rec.update(updates)
        return True

    def _delete_record(self, domain: str, record_id: Any) -> bool:
        try:
            rid = _pad_id(record_id)
        except Exception:
            return False
        if rid in self._records[domain]:
            del self._records[domain][rid]
            return True
        return False

    @staticmethod
    def _ok(tool: str, args: Any, result: Any) -> dict[str, Any]:
        return {
            "tool": tool,
            "args": _as_jsonable(args),
            "ok": True,
            "result": _as_jsonable(result),
            "error": None,
        }

    @staticmethod
    def _err(
        tool: str, args: Any, message: str, *, with_result: bool = True
    ) -> dict[str, Any]:
        return {
            "tool": tool,
            "args": _as_jsonable(args),
            "ok": False,
            "result": message if with_result else None,
            "error": message,
        }

    # ------------------------------------------------------------------
    # Dispatcher
    # ------------------------------------------------------------------
    def call(self, tool: str, args: dict) -> dict:
        if not isinstance(tool, str):
            return self._err(str(tool), args, "tool name must be a string", with_result=False)
        if args is None:
            args = {}
        if not isinstance(args, dict):
            return self._err(tool, args, "arguments must be an object", with_result=False)
        safe_args = _as_jsonable(args)
        handler = _TOOL_HANDLERS.get(tool)
        if handler is None:
            return self._err(tool, safe_args, f"unknown tool '{tool}'", with_result=False)
        try:
            self._ensure_loaded()
        except Exception as exc:  # pragma: no cover - defensive
            return self._err(tool, safe_args, f"environment not loaded: {exc}", with_result=False)
        try:
            return handler(self, tool, safe_args)
        except _ToolError as exc:
            return self._err(tool, safe_args, str(exc), with_result=exc.with_result)
        except Exception as exc:  # never crash
            return self._err(tool, safe_args, f"internal error: {exc}", with_result=False)

    # ------------------------------------------------------------------
    # Calendar tools
    # ------------------------------------------------------------------
    def _t_calendar_create_event(self, tool: str, args: dict) -> dict:
        for key in ("event_name", "participant_email", "event_start", "duration"):
            if args.get(key) is None:
                raise _ToolError(f"missing required argument '{key}'", with_result=False)
        duration = _duration_str(args.get("duration"))
        eid = self._next_id("calendar_events")
        rec = {
            "event_id": eid,
            "event_name": str(args["event_name"]),
            "participant_email": _norm_email(args["participant_email"]),
            "event_start": str(args["event_start"]),
            "duration": duration,
        }
        self._records["calendar_events"][eid] = rec
        return self._ok(tool, args, eid)

    def _t_calendar_delete_event(self, tool: str, args: dict) -> dict:
        if args.get("event_id") is None:
            raise _ToolError("missing required argument 'event_id'", with_result=False)
        if not self._delete_record("calendar_events", args["event_id"]):
            raise _ToolError("Event not found.")
        return self._ok(tool, args, "Event deleted successfully.")

    def _t_calendar_get_event_information_by_id(self, tool: str, args: dict) -> dict:
        if args.get("event_id") is None:
            raise _ToolError("missing required argument 'event_id'", with_result=False)
        rec = self._get_record("calendar_events", args["event_id"])
        if rec is None:
            raise _ToolError("Event not found.")
        field = args.get("field")
        if field is None:
            return self._ok(tool, args, copy.deepcopy(rec))
        if field not in ("event_id", "event_name", "participant_email", "event_start", "duration"):
            raise _ToolError(
                "Field not valid. Please choose from: 'event_id', 'event_name', "
                "'participant_email', 'event_start', 'duration'."
            )
        return self._ok(tool, args, {field: copy.deepcopy(rec.get(field))})

    def _t_calendar_update_event(self, tool: str, args: dict) -> dict:
        for key in ("event_id", "field", "new_value"):
            if args.get(key) is None:
                raise _ToolError(f"missing required argument '{key}'", with_result=False)
        field = args["field"]
        if field not in ("event_name", "participant_email", "event_start", "duration"):
            raise _ToolError(
                "Field not valid. Please choose from: 'event_name', 'participant_email', "
                "'event_start', 'duration'."
            )
        rec = self._get_record("calendar_events", args["event_id"])
        if rec is None:
            raise _ToolError("Event not found.")
        value = args["new_value"]
        if field == "participant_email":
            value = _norm_email(value)
        elif field == "duration":
            value = _duration_str(value)
        else:
            value = str(value)
        rec[field] = value
        return self._ok(tool, args, "Event updated successfully.")

    def _t_calendar_search_events(self, tool: str, args: dict) -> dict:
        query = args.get("query") or ""
        terms = [w.lower() for w in str(query).split() if w]
        tmin = args.get("time_min")
        tmax = args.get("time_max")
        try:
            tmin_dt = _parse_datetime(tmin, upper=False) if tmin is not None else None
            tmax_dt = _parse_datetime(tmax, upper=True) if tmax is not None else None
        except ValueError as exc:
            raise _ToolError(str(exc), with_result=False)
        matches: list[tuple[str, dict[str, Any]]] = []
        for rid, rec in self._records["calendar_events"].items():
            text = f"{rec.get('event_name', '')} {rec.get('participant_email', '')}".lower()
            if terms and not all(term in text for term in terms):
                continue
            try:
                start_dt = _parse_datetime(rec.get("event_start"))
            except ValueError:
                continue
            try:
                dur_min = float(rec.get("duration") or 0)
            except (TypeError, ValueError):
                dur_min = 0.0
            end_dt = start_dt + _dt.timedelta(minutes=dur_min)
            if tmin_dt is not None and end_dt < tmin_dt:
                continue
            if tmax_dt is not None and start_dt > tmax_dt:
                continue
            matches.append((rec.get("event_start", ""), rec))
        matches.sort(key=lambda item: (item[0], item[1].get("event_id", "")))
        result = [copy.deepcopy(rec) for _, rec in matches[:5]]
        return self._ok(tool, args, result)

    # ------------------------------------------------------------------
    # Company directory
    # ------------------------------------------------------------------
    def _t_directory_find_email_address(self, tool: str, args: dict) -> dict:
        name = args.get("name")
        if name is None:
            query = ""
        elif isinstance(name, str):
            query = name.strip().lower()
        else:
            raise _ToolError("name must be a string", with_result=False)
        out: list[str] = []
        for full_name, email in DIRECTORY:
            hay = f"{full_name} {email}".lower()
            if query == "" or query in hay:
                out.append(email)
        return self._ok(tool, args, out)

    # ------------------------------------------------------------------
    # CRM tools
    # ------------------------------------------------------------------
    def _t_crm_add_customer(self, tool: str, args: dict) -> dict:
        for key in ("customer_name", "assigned_to_email", "status"):
            if args.get(key) is None:
                raise _ToolError(f"missing required argument '{key}'", with_result=False)
        status = _norm_enum(args["status"], CRM_STATUSES)
        if status is None:
            raise _ToolError(
                "Status not valid. Please choose from: 'Qualified', 'Won', 'Lost', 'Lead', 'Proposal'."
            )
        interest = args.get("product_interest")
        if interest is not None:
            canonical = _norm_enum(interest, CRM_INTERESTS)
            if canonical is None:
                raise _ToolError(
                    "Product interest not valid. Please choose from: 'Software', 'Hardware', "
                    "'Services', 'Consulting', 'Training'."
                )
            interest = canonical
        cid = self._next_id("crm_data")
        rec = {
            "customer_id": cid,
            "assigned_to_email": _norm_email(args["assigned_to_email"]),
            "customer_name": str(args["customer_name"]),
            "customer_email": _norm_email(args.get("customer_email")) or None,
            "customer_phone": args.get("customer_phone"),
            "last_contact_date": args.get("last_contact_date"),
            "product_interest": interest,
            "status": status,
            "follow_up_by": args.get("follow_up_by"),
            "notes": args.get("notes"),
        }
        if rec["customer_email"] is None:
            rec["customer_email"] = None
        self._records["crm_data"][cid] = rec
        return self._ok(tool, args, cid)

    def _t_crm_delete_customer(self, tool: str, args: dict) -> dict:
        if args.get("customer_id") is None:
            raise _ToolError("missing required argument 'customer_id'", with_result=False)
        if not self._delete_record("crm_data", args["customer_id"]):
            raise _ToolError("Customer not found.")
        return self._ok(tool, args, "Customer deleted successfully.")

    def _t_crm_search_customers(self, tool: str, args: dict) -> dict:
        name_q = args.get("customer_name")
        email_q = args.get("customer_email")
        assigned_q = args.get("assigned_to_email")
        interest_q = args.get("product_interest")
        status_q = args.get("status")
        if interest_q is not None:
            interest_q = _norm_enum(interest_q, CRM_INTERESTS)
            if interest_q is None:
                raise _ToolError(
                    "Product interest not valid. Please choose from: 'Software', 'Hardware', "
                    "'Services', 'Consulting', 'Training'."
                )
        if status_q is not None:
            status_q = _norm_enum(status_q, CRM_STATUSES)
            if status_q is None:
                raise _ToolError(
                    "Status not valid. Please choose from: 'Qualified', 'Won', 'Lost', 'Lead', 'Proposal'."
                )
        try:
            lc_min = _parse_date(args["last_contact_date_min"]) if args.get("last_contact_date_min") is not None else None
            lc_max = _parse_date(args["last_contact_date_max"]) if args.get("last_contact_date_max") is not None else None
            fu_min = _parse_date(args["follow_up_by_min"]) if args.get("follow_up_by_min") is not None else None
            fu_max = _parse_date(args["follow_up_by_max"]) if args.get("follow_up_by_max") is not None else None
        except ValueError as exc:
            raise _ToolError(str(exc), with_result=False)
        out: list[dict[str, Any]] = []
        for rec in self._records["crm_data"].values():
            if name_q is not None and str(name_q).strip().lower() not in str(rec.get("customer_name") or "").lower():
                continue
            if email_q is not None and str(email_q).strip().lower() not in str(rec.get("customer_email") or "").lower():
                continue
            if assigned_q is not None and str(assigned_q).strip().lower() not in str(rec.get("assigned_to_email") or "").lower():
                continue
            if interest_q is not None and rec.get("product_interest") != interest_q:
                continue
            if status_q is not None and rec.get("status") != status_q:
                continue
            if lc_min is not None or lc_max is not None:
                try:
                    lc = _parse_date(rec.get("last_contact_date"))
                except Exception:
                    continue
                if lc_min is not None and lc < lc_min:
                    continue
                if lc_max is not None and lc > lc_max:
                    continue
            if fu_min is not None or fu_max is not None:
                try:
                    fu = _parse_date(rec.get("follow_up_by"))
                except Exception:
                    continue
                if fu_min is not None and fu < fu_min:
                    continue
                if fu_max is not None and fu > fu_max:
                    continue
            out.append(copy.deepcopy(rec))

        out.sort(key=lambda r: (str(r.get("follow_up_by") or ""), str(r.get("customer_id") or "")))
        out.sort(key=lambda r: str(r.get("last_contact_date") or ""), reverse=True)
        return self._ok(tool, args, out[:5])

    def _t_crm_update_customer(self, tool: str, args: dict) -> dict:
        for key in ("customer_id", "field", "new_value"):
            if args.get(key) is None:
                raise _ToolError(f"missing required argument '{key}'", with_result=False)
        field = args["field"]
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
            raise _ToolError(
                "Field not valid. Please choose from: 'customer_name', 'assigned_to_email', "
                "'customer_email', 'customer_phone', 'last_contact_date', 'product_interest', "
                "'status', 'notes', 'follow_up_by'."
            )
        rec = self._get_record("crm_data", args["customer_id"])
        if rec is None:
            raise _ToolError("Customer not found.")
        value = args["new_value"]
        if field == "status":
            canonical = _norm_enum(value, CRM_STATUSES)
            if canonical is None:
                raise _ToolError(
                    "Status not valid. Please choose from: 'Qualified', 'Won', 'Lost', 'Lead', 'Proposal'."
                )
            value = canonical
        elif field == "product_interest":
            canonical = _norm_enum(value, CRM_INTERESTS)
            if canonical is None:
                raise _ToolError(
                    "Product interest not valid. Please choose from: 'Software', 'Hardware', "
                    "'Services', 'Consulting', 'Training'."
                )
            value = canonical
        elif field in ("assigned_to_email", "customer_email"):
            value = _norm_email(value)
        elif value is not None:
            value = str(value)
        rec[field] = value
        return self._ok(tool, args, "Customer updated successfully.")

    # ------------------------------------------------------------------
    # Email tools
    # ------------------------------------------------------------------
    def _email_view(self, rec: dict[str, Any]) -> dict[str, Any]:
        return {
            "email_id": rec.get("email_id"),
            "inbox/outbox": rec.get("inbox/outbox"),
            "sender/recipient": rec.get("sender/recipient"),
            "subject": rec.get("subject"),
            "sent_datetime": rec.get("sent_datetime"),
            "body": rec.get("body"),
        }

    def _create_email(self, recipient: str, subject: str, body: str) -> str:
        eid = self._next_id("emails")
        rec = {
            "email_id": eid,
            "inbox/outbox": "outbox",
            "sender/recipient": _norm_email(recipient),
            "subject": str(subject),
            "sent_datetime": NOW_STR,
            "body": str(body),
        }
        self._records["emails"][eid] = rec
        self._created_email_ids.add(eid)
        return eid

    def _t_email_delete_email(self, tool: str, args: dict) -> dict:
        if args.get("email_id") is None:
            raise _ToolError("missing required argument 'email_id'", with_result=False)
        if not self._delete_record("emails", args["email_id"]):
            raise _ToolError("Email not found.")
        return self._ok(tool, args, "Email deleted successfully.")

    def _t_email_forward_email(self, tool: str, args: dict) -> dict:
        for key in ("email_id", "recipient"):
            if args.get(key) is None:
                raise _ToolError(f"missing required argument '{key}'", with_result=False)
        rec = self._get_record("emails", args["email_id"])
        if rec is None:
            raise _ToolError("Email not found.")
        subject = str(rec.get("subject") or "")
        if not subject.lower().startswith("fw:"):
            subject = "FW: " + subject
        self._create_email(
            recipient=args["recipient"],
            subject=subject,
            body=str(rec.get("body") or ""),
        )
        return self._ok(tool, args, "Email forwarded successfully.")

    def _t_email_get_email_information_by_id(self, tool: str, args: dict) -> dict:
        if args.get("email_id") is None:
            raise _ToolError("missing required argument 'email_id'", with_result=False)
        rec = self._get_record("emails", args["email_id"])
        if rec is None:
            raise _ToolError("Email not found.")
        field = args.get("field")
        if field is None:
            return self._ok(tool, args, copy.deepcopy(rec))
        mapping = {
            "sender": "sender/recipient",
            "sent_date": "sent_datetime",
            "email_id": "email_id",
            "subject": "subject",
            "body": "body",
            "inbox/outbox": "inbox/outbox",
        }
        if field not in mapping:
            raise _ToolError(
                "Field not valid. Please choose from: 'email_id', 'sender', 'subject', "
                "'sent_date', 'body', 'inbox/outbox'."
            )
        return self._ok(tool, args, {field: copy.deepcopy(rec.get(mapping[field]))})

    def _t_email_reply_email(self, tool: str, args: dict) -> dict:
        if args.get("email_id") is None or args.get("body") is None:
            raise _ToolError("missing required argument 'email_id' or 'body'", with_result=False)
        rec = self._get_record("emails", args["email_id"])
        if rec is None:
            raise _ToolError("Email not found.")
        self._create_email(
            recipient=str(rec.get("sender/recipient") or ""),
            subject=str(rec.get("subject") or ""),
            body=str(args["body"]),
        )
        return self._ok(tool, args, "Email replied successfully.")

    def _t_email_search_emails(self, tool: str, args: dict) -> dict:
        query = args.get("query") or ""
        terms = [w.lower() for w in str(query).split() if w]
        dmin = args.get("date_min")
        dmax = args.get("date_max")
        try:
            dmin_date = _parse_date(dmin) if dmin is not None else None
            dmax_date = _parse_date(dmax) if dmax is not None else None
        except ValueError as exc:
            raise _ToolError(str(exc), with_result=False)
        matches: list[dict[str, Any]] = []
        for rec in self._records["emails"].values():
            if terms:
                hay_fields = [
                    str(rec.get("subject") or "").lower(),
                    str(rec.get("body") or "").lower(),
                    str(rec.get("sender/recipient") or "").lower(),
                ]
                if not all(any(term in field for field in hay_fields) for term in terms):
                    continue
            if dmin_date is not None or dmax_date is not None:
                try:
                    sd = _parse_date(rec.get("sent_datetime"))
                except Exception:
                    continue
                if dmin_date is not None and sd < dmin_date:
                    continue
                if dmax_date is not None and sd > dmax_date:
                    continue
            matches.append(copy.deepcopy(rec))
        matches.sort(key=lambda rec: str(rec.get("email_id") or ""))
        matches.sort(key=lambda rec: str(rec.get("sent_datetime") or ""), reverse=True)
        result = [self._email_view(rec) for rec in matches[:5]]
        return self._ok(tool, args, result)

    def _t_email_send_email(self, tool: str, args: dict) -> dict:
        if args.get("recipient") is None:
            raise _ToolError("missing required argument 'recipient'", with_result=False)
        self._create_email(
            recipient=args["recipient"],
            subject="" if args.get("subject") is None else str(args["subject"]),
            body="" if args.get("body") is None else str(args["body"]),
        )
        return self._ok(tool, args, "Email sent successfully.")

    # ------------------------------------------------------------------
    # Project management tools
    # ------------------------------------------------------------------
    def _t_pm_create_task(self, tool: str, args: dict) -> dict:
        for key in ("task_name", "assigned_to_email", "list_name", "due_date", "board"):
            if args.get(key) is None:
                raise _ToolError(f"missing required argument '{key}'", with_result=False)
        list_name = _norm_enum(args["list_name"], TASK_LISTS)
        if list_name is None:
            raise _ToolError(
                "List not valid. Please choose from: 'Backlog', 'In Progress', 'In Review', 'Completed'."
            )
        board = _norm_enum(args["board"], TASK_BOARDS)
        if board is None:
            raise _ToolError(
                "Board not valid. Please choose from: 'Back end', 'Front end', 'Design'."
            )
        tid = self._next_id("project_tasks")
        rec = {
            "task_id": tid,
            "task_name": str(args["task_name"]),
            "assigned_to_email": _norm_email(args["assigned_to_email"]),
            "list_name": list_name,
            "due_date": str(args["due_date"]),
            "board": board,
        }
        self._records["project_tasks"][tid] = rec
        return self._ok(tool, args, tid)

    def _t_pm_delete_task(self, tool: str, args: dict) -> dict:
        if args.get("task_id") is None:
            raise _ToolError("missing required argument 'task_id'", with_result=False)
        if not self._delete_record("project_tasks", args["task_id"]):
            raise _ToolError("Task not found.")
        return self._ok(tool, args, "Task deleted successfully.")

    def _t_pm_get_task_information_by_id(self, tool: str, args: dict) -> dict:
        if args.get("task_id") is None:
            raise _ToolError("missing required argument 'task_id'", with_result=False)
        rec = self._get_record("project_tasks", args["task_id"])
        if rec is None:
            raise _ToolError("Task not found.")
        field = args.get("field")
        if field is None:
            return self._ok(tool, args, copy.deepcopy(rec))
        if field not in ("task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"):
            raise _ToolError(
                "Field not valid. Please choose from: 'task_id', 'task_name', 'assigned_to_email', "
                "'list_name', 'due_date', 'board'."
            )
        return self._ok(tool, args, {field: copy.deepcopy(rec.get(field))})

    def _t_pm_update_task(self, tool: str, args: dict) -> dict:
        for key in ("task_id", "field", "new_value"):
            if args.get(key) is None:
                raise _ToolError(f"missing required argument '{key}'", with_result=False)
        field = args["field"]
        if field not in ("task_name", "assigned_to_email", "list_name", "due_date", "board"):
            raise _ToolError(
                "Field not valid. Please choose from: 'task_name', 'assigned_to_email', "
                "'list_name', 'due_date', 'board'."
            )
        rec = self._get_record("project_tasks", args["task_id"])
        if rec is None:
            raise _ToolError("Task not found.")
        value = args["new_value"]
        if field == "list_name":
            canonical = _norm_enum(value, TASK_LISTS)
            if canonical is None:
                raise _ToolError(
                    "List not valid. Please choose from: 'Backlog', 'In Progress', 'In Review', 'Completed'."
                )
            value = canonical
        elif field == "board":
            canonical = _norm_enum(value, TASK_BOARDS)
            if canonical is None:
                raise _ToolError(
                    "Board not valid. Please choose from: 'Back end', 'Front end', 'Design'."
                )
            value = canonical
        elif field == "assigned_to_email":
            value = _norm_email(value)
        else:
            value = str(value)
        rec[field] = value
        return self._ok(tool, args, "Task updated successfully.")

    def _t_pm_search_tasks(self, tool: str, args: dict) -> dict:
        name_q = args.get("task_name")
        assigned_q = args.get("assigned_to_email")
        list_q = args.get("list_name")
        if list_q is not None:
            list_q = _norm_enum(list_q, TASK_LISTS)
            if list_q is None:
                raise _ToolError(
                    "List not valid. Please choose from: 'Backlog', 'In Progress', 'In Review', 'Completed'."
                )
        board_q = args.get("board")
        if board_q is not None:
            board_q = _norm_enum(board_q, TASK_BOARDS)
            if board_q is None:
                raise _ToolError(
                    "Board not valid. Please choose from: 'Back end', 'Front end', 'Design'."
                )
        due_q = args.get("due_date")
        out: list[dict[str, Any]] = []
        for rec in self._records["project_tasks"].values():
            if name_q is not None and str(name_q).strip().lower() not in str(rec.get("task_name") or "").lower():
                continue
            if assigned_q is not None and str(assigned_q).strip().lower() not in str(rec.get("assigned_to_email") or "").lower():
                continue
            if list_q is not None and rec.get("list_name") != list_q:
                continue
            if board_q is not None and rec.get("board") != board_q:
                continue
            if due_q is not None and str(rec.get("due_date")) != str(due_q).strip():
                continue
            out.append(copy.deepcopy(rec))
        out.sort(key=lambda rec: (str(rec.get("due_date") or ""), str(rec.get("task_id") or "")))
        return self._ok(tool, args, out[:200])

    # ------------------------------------------------------------------
    # Analytics tools
    # ------------------------------------------------------------------
    def _analytics_dates(self, args: dict) -> list[str]:
        tmin = args.get("time_min")
        tmax = args.get("time_max")
        try:
            start = _parse_date(tmin) if tmin is not None else _dt.date.fromisoformat(_ANALYTICS_MIN_DATE)
            end = _parse_date(tmax) if tmax is not None else _dt.date.fromisoformat(_ANALYTICS_MAX_DATE)
        except ValueError as exc:
            raise _ToolError(str(exc), with_result=False)
        if end < start:
            return []
        days: list[str] = []
        cur = start
        while cur <= end:
            days.append(cur.isoformat())
            cur += _dt.timedelta(days=1)
        return days

    def _t_analytics_total_visits_count(self, tool: str, args: dict) -> dict:
        dates = self._analytics_dates(args)
        out = {d: len(_ANALYTICS_BY_DATE.get(d, [])) for d in dates}
        return self._ok(tool, args, out)

    def _t_analytics_engaged_users_count(self, tool: str, args: dict) -> dict:
        dates = self._analytics_dates(args)
        out = {}
        for d in dates:
            out[d] = sum(1 for r in _ANALYTICS_BY_DATE.get(d, []) if r.get("user_engaged") == "True")
        return self._ok(tool, args, out)

    def _t_analytics_get_average_session_duration(self, tool: str, args: dict) -> dict:
        dates = self._analytics_dates(args)
        out = {}
        for d in dates:
            rows = _ANALYTICS_BY_DATE.get(d, [])
            if not rows:
                out[d] = 0.0
            else:
                total = sum(float(r.get("session_duration_seconds") or 0.0) for r in rows)
                out[d] = round(total / len(rows), 1)
        return self._ok(tool, args, out)

    def _t_analytics_traffic_source_count(self, tool: str, args: dict) -> dict:
        source = args.get("traffic_source")
        if source is None:
            raise _ToolError("missing required argument 'traffic_source'", with_result=False)
        canonical = _norm_enum(source, TRAFFIC_SOURCES)
        if canonical is None:
            raise _ToolError(
                "Traffic source not valid. Please choose from: 'direct', 'referral', "
                "'search engine', 'social media'."
            )
        dates = self._analytics_dates(args)
        out = {}
        for d in dates:
            out[d] = sum(1 for r in _ANALYTICS_BY_DATE.get(d, []) if r.get("traffic_source") == canonical)
        return self._ok(tool, args, out)

    def _t_analytics_get_visitor_information_by_id(self, tool: str, args: dict) -> dict:
        vid = args.get("visitor_id")
        if vid is None:
            raise _ToolError("missing required argument 'visitor_id'", with_result=False)
        vid_str = str(vid).strip()
        if vid_str.isdigit():
            vid_str = f"{int(vid_str):03d}"
        rec = _ANALYTICS_BY_ID.get(vid_str)
        if rec is None:
            raise _ToolError("Visitor not found.")
        return self._ok(tool, args, dict(rec))

    def _t_analytics_create_plot(self, tool: str, args: dict) -> dict:
        value = args.get("value_to_plot")
        if value is None or _norm_enum(value, PLOT_VALUES) is None:
            raise _ToolError(
                "Value to plot not valid. Please choose from: 'total_visits', "
                "'session_duration_seconds', 'user_engaged', 'visits_direct', "
                "'visits_referral', 'visits_search_engine', 'visits_social_media'."
            )
        value = _norm_enum(value, PLOT_VALUES)
        plot_type = args.get("plot_type")
        if plot_type is not None and str(plot_type).strip() != "":
            canonical_type = _norm_enum(plot_type, PLOT_TYPES)
            if canonical_type is None:
                raise _ToolError(
                    "Plot type not valid. Please choose from: 'bar', 'line', 'scatter', 'histogram'."
                )
            plot_type = canonical_type
        else:
            plot_type = None
        try:
            tmin = _parse_date(args["time_min"]).isoformat() if args.get("time_min") is not None else _ANALYTICS_MIN_DATE
            tmax = _parse_date(args["time_max"]).isoformat() if args.get("time_max") is not None else _ANALYTICS_MAX_DATE
        except ValueError as exc:
            raise _ToolError(str(exc), with_result=False)
        if plot_type is None:
            filename = f"plots/{tmin}_{tmax}_{value}.png"
        else:
            filename = f"plots/{tmin}_{tmax}_{value}_{plot_type}.png"
        self._plot_paths.append(filename)
        return self._ok(tool, args, filename)


def _duration_str(value: Any) -> str:
    if value is None or isinstance(value, bool):
        raise _ToolError("duration must be a number of minutes", with_result=False)
    if isinstance(value, (int, float)):
        f = float(value)
        if f.is_integer():
            return str(int(f))
        return str(value)
    s = str(value).strip()
    try:
        f = float(s)
    except ValueError:
        raise _ToolError("duration must be a number of minutes", with_result=False)
    if f.is_integer():
        return str(int(f))
    return s


class _ToolError(Exception):
    def __init__(self, message: str, *, with_result: bool = True) -> None:
        super().__init__(message)
        self.with_result = with_result


def rec_cols_fallback(domain: str) -> list[str]:
    return {
        "calendar_events": ["event_id", "event_name", "participant_email", "event_start", "duration"],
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
        "emails": ["email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"],
        "project_tasks": ["task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"],
    }[domain]


_TOOL_HANDLERS = {
    "analytics.create_plot": Env._t_analytics_create_plot,
    "analytics.engaged_users_count": Env._t_analytics_engaged_users_count,
    "analytics.get_average_session_duration": Env._t_analytics_get_average_session_duration,
    "analytics.get_visitor_information_by_id": Env._t_analytics_get_visitor_information_by_id,
    "analytics.total_visits_count": Env._t_analytics_total_visits_count,
    "analytics.traffic_source_count": Env._t_analytics_traffic_source_count,
    "calendar.create_event": Env._t_calendar_create_event,
    "calendar.delete_event": Env._t_calendar_delete_event,
    "calendar.get_event_information_by_id": Env._t_calendar_get_event_information_by_id,
    "calendar.search_events": Env._t_calendar_search_events,
    "calendar.update_event": Env._t_calendar_update_event,
    "company_directory.find_email_address": Env._t_directory_find_email_address,
    "customer_relationship_manager.add_customer": Env._t_crm_add_customer,
    "customer_relationship_manager.delete_customer": Env._t_crm_delete_customer,
    "customer_relationship_manager.search_customers": Env._t_crm_search_customers,
    "customer_relationship_manager.update_customer": Env._t_crm_update_customer,
    "email.delete_email": Env._t_email_delete_email,
    "email.forward_email": Env._t_email_forward_email,
    "email.get_email_information_by_id": Env._t_email_get_email_information_by_id,
    "email.reply_email": Env._t_email_reply_email,
    "email.search_emails": Env._t_email_search_emails,
    "email.send_email": Env._t_email_send_email,
    "project_management.create_task": Env._t_pm_create_task,
    "project_management.delete_task": Env._t_pm_delete_task,
    "project_management.get_task_information_by_id": Env._t_pm_get_task_information_by_id,
    "project_management.search_tasks": Env._t_pm_search_tasks,
    "project_management.update_task": Env._t_pm_update_task,
}
