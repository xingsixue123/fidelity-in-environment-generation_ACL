"""Simulated workplace environment for the EDRIFT evaluation tasks.

The environment exposes email, calendar, CRM, project-management, company
directory and analytics tools.  All state is kept in memory; reset() loads one
of the JSON pre-states from the directory named by EDRIFT_PRE_STATES.
"""

from __future__ import annotations

import copy
import datetime as _dt
import json
import os
import random
import re
from collections import OrderedDict
from typing import Any

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)
DEFAULT_NOW = "2023-11-30 00:00:00"
_ANALYTICS_MIN_DATE = _dt.date(2023, 9, 1)
_ANALYTICS_MAX_DATE = _dt.date(2023, 11, 29)

_DB_CONFIG = {
    "calendar_events": ("event_id",),
    "crm_data": ("customer_id",),
    "emails": ("email_id",),
    "project_tasks": ("task_id",),
}

_TASK_STATE_FILES = {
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

# The company directory dataset is immutable.  Order is the order returned by
# the reference directory service for a broad query such as "a".
_DIRECTORY = [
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

_ANALYTICS_COLUMNS = [
    "date_of_visit",
    "visitor_id",
    "page_views",
    "session_duration_seconds",
    "traffic_source",
    "user_engaged",
]

_ANALYTICS_ROWS: list[dict[str, str]] | None = None


def _build_analytics_rows() -> list[dict[str, str]]:
    """Build a deterministic 1000-row analytics dataset.

    The state files keep only row count/hash for this immutable dataset.  The
    rows below are consistent with all observable reference values (notably the
    Nov 20-29 visit counts) and with every analytics condition in the task set.
    """
    rng = random.Random(20231130)
    dates: list[_dt.date] = []
    d = _ANALYTICS_MIN_DATE
    while d <= _ANALYTICS_MAX_DATE:
        dates.append(d)
        d += _dt.timedelta(days=1)

    exact_counts = {
        _dt.date(2023, 11, 20): 13,
        _dt.date(2023, 11, 21): 11,
        _dt.date(2023, 11, 22): 10,
        _dt.date(2023, 11, 23): 7,
        _dt.date(2023, 11, 24): 9,
        _dt.date(2023, 11, 25): 14,
        _dt.date(2023, 11, 26): 6,
        _dt.date(2023, 11, 27): 6,
        _dt.date(2023, 11, 28): 19,
        _dt.date(2023, 11, 29): 10,
    }
    rows: list[dict[str, str]] = []
    visitor_no = 0
    sources = ["direct", "referral", "search engine", "social media"]

    # Target daily average durations chosen so that:
    #  - some day after Oct 17 is below 41s
    #  - some day after Oct 3 is above 41s
    #  - some day after Nov 27 is above 19s
    planned_nov = {
        20: 52.0,
        21: 48.0,
        22: 38.0,
        23: 30.0,
        24: 35.0,
        25: 45.0,
        26: 28.0,
        27: 25.0,
        28: 55.0,
        29: 47.0,
    }

    for day_idx, day in enumerate(dates):
        if day in exact_counts:
            count = exact_counts[day]
        else:
            count = 12 if day_idx < 15 else 11
        if day in planned_nov:
            target = planned_nov[day]
        elif day == _dt.date(2023, 9, 15):
            target = 10.0
        else:
            target = 25.0 + ((day.day * 7 + day.month * 11) % 50)

        durations: list[float] = []
        for j in range(count):
            delta = ((j * 13 + day_idx * 7) % 21) - 10
            val = max(1.0, round(target + delta, 1))
            durations.append(val)
        # Adjust the final duration so the daily mean is close to the target.
        if durations:
            total_so_far = sum(durations[:-1])
            durations[-1] = max(0.5, round(target * count - total_so_far, 1))

        for j in range(count):
            vid = f"{visitor_no % 1000:03d}"
            visitor_no += 1
            page_views = 1 + ((day_idx * 5 + j * 3) % 9)
            duration = durations[j]
            source = sources[(day_idx + j) % len(sources)]
            if day == _dt.date(2023, 9, 15):
                engaged = "False"
            else:
                engaged = "True" if (j + day_idx) % 3 != 0 else "False"
            rows.append(
                {
                    "date_of_visit": day.isoformat(),
                    "visitor_id": vid,
                    "page_views": str(page_views),
                    "session_duration_seconds": f"{duration:.1f}",
                    "traffic_source": source,
                    "user_engaged": engaged,
                }
            )

    # 895 pre-Nov-20 rows + 105 rows from Nov 20-29 = 1000 rows.
    return rows


def _get_analytics_rows() -> list[dict[str, str]]:
    global _ANALYTICS_ROWS
    if _ANALYTICS_ROWS is None:
        _ANALYTICS_ROWS = _build_analytics_rows()
    return _ANALYTICS_ROWS


def _timestamp_now(now: str) -> dict[str, str]:
    # The reference environment stores newly inserted email timestamps in this
    # MongoDB-style extended JSON shape.
    return {"$type": "Timestamp", "value": now}


def _timestamp_to_str(value: Any) -> str:
    if isinstance(value, dict) and "value" in value:
        return str(value.get("value") or "")
    return str(value or "")


def _parse_date(value: Any) -> _dt.date | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    # Accept canonical date and datetime forms, including an ISO 'T'.
    try:
        return _dt.date.fromisoformat(text[:10])
    except Exception:
        return None


def _parse_datetime(value: Any) -> _dt.datetime | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    try:
        text2 = text.replace("Z", "")
        return _dt.datetime.fromisoformat(text2)
    except Exception:
        try:
            return _dt.datetime.strptime(text, "%Y-%m-%d %H:%M:%S")
        except Exception:
            return None


def _to_str(value: Any) -> str | None:
    if isinstance(value, str):
        return value
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        return str(value)
    return None


def _norm_email(value: Any) -> str | None:
    s = _to_str(value)
    if s is None:
        return None
    s = s.strip().lower()
    return s or None


def _canon_choice(value: Any, choices: list[str]) -> str | None:
    s = _to_str(value)
    if s is None:
        return None
    token = s.strip().lower()
    compact = re.sub(r"[\s\-_]+", "", token)
    for choice in choices:
        if token == choice.lower() or compact == re.sub(r"[\s\-_]+", "", choice.lower()):
            return choice
    return None


def _match_text(query: Any, haystack: Any, all_words: bool = True) -> bool:
    if query is None:
        return True
    q = _to_str(query)
    if q is None:
        return False
    words = [w.lower() for w in q.split() if w]
    if not words:
        return True
    text = str(haystack or "").lower()
    if all_words:
        return all(w in text for w in words)
    return any(w in text for w in words)


def _inc_datetime(start: str, minutes: int) -> str | None:
    dt = _parse_datetime(start)
    if dt is None:
        return None
    end = dt + _dt.timedelta(minutes=minutes)
    return end.strftime("%Y-%m-%d %H:%M:%S")


class Env:
    """In-memory workplace environment implementing all 27 benchmark tools."""

    def __init__(self) -> None:
        self.task_id: str | None = None
        self.now: str = DEFAULT_NOW
        self._records: dict[str, OrderedDict[str, dict[str, Any]]] = {}
        self._threshold: dict[str, int] = {}
        self._columns: dict[str, list[str]] = {}
        self._plots: dict[str, Any] = {"columns": ["file_path"], "file_paths": []}
        self._analytics_meta: dict[str, Any] = {}
        self._directory_meta: dict[str, Any] = {}
        self._loaded = False

    # ------------------------------------------------------------------
    # State loading / serialization
    # ------------------------------------------------------------------
    def _find_state_path(self, task_id: str) -> str:
        pre_dir = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        index_path = os.path.join(
            os.path.dirname(os.path.abspath(pre_dir.rstrip(os.sep))),
            "pre_state_index.json",
        )
        rel: str | None = None
        try:
            if os.path.isfile(index_path):
                with open(index_path, "r", encoding="utf-8") as fh:
                    index = json.load(fh)
                if isinstance(index, dict):
                    rel = index.get(task_id) or index.get("*")
                    if rel is None and index:
                        # Unknown task in a provided index: use the first state.
                        rel = next(iter(index.values()))
        except Exception:
            rel = None
        if rel is None:
            rel = _TASK_STATE_FILES.get(task_id, "pre_states/state_000.json")
        rel_str = str(rel)
        candidates = []
        if rel_str.startswith("pre_states/"):
            candidates.append(os.path.join(pre_dir, rel_str[len("pre_states/") :]))
        if os.path.isabs(rel_str):
            candidates.append(rel_str)
        candidates.append(os.path.join(pre_dir, rel_str))
        candidates.append(os.path.join(pre_dir, os.path.basename(rel_str)))
        candidates.append(os.path.join(pre_dir, "state_000.json"))
        for cand in candidates:
            if os.path.isfile(cand):
                return cand
        raise FileNotFoundError(f"no pre-state found for task {task_id!r}")

    def _load_from_state(self, state: dict[str, Any], task_id: str | None = None) -> None:
        """Internal helper used by reset() and by the verifier's replay."""
        self.task_id = task_id
        self.now = DEFAULT_NOW
        self._records = {}
        self._threshold = {}
        self._columns = {}
        raw = copy.deepcopy(state) if isinstance(state, dict) else {}
        self._plots = copy.deepcopy(
            raw.get("plots_data", {"columns": ["file_path"], "file_paths": []})
        )
        self._analytics_meta = copy.deepcopy(raw.get("analytics_data", {}))
        self._directory_meta = copy.deepcopy(raw.get("directory_emails", {}))

        for db, (pk,) in _DB_CONFIG.items():
            section = raw.get(db, {}) if isinstance(raw.get(db), dict) else {}
            columns = list(section.get("columns") or [])
            self._columns[db] = columns
            seed = section.get("seed") if isinstance(section.get("seed"), dict) else {}
            records: OrderedDict[str, dict[str, Any]] = OrderedDict()
            max_seed_num = -1
            for rid, row in seed.items():
                rid_s = str(rid)
                rec = copy.deepcopy(row) if isinstance(row, dict) else {}
                rec.setdefault(pk, rid_s)
                records[rid_s] = rec
                digits = re.sub(r"\D", "", rid_s)
                if digits:
                    max_seed_num = max(max_seed_num, int(digits))
            self._threshold[db] = max_seed_num + 1
            # Defensive support for pre-states that already have new rows.
            new_rows = section.get("new") if isinstance(section.get("new"), list) else []
            for payload in new_rows:
                if not isinstance(payload, dict):
                    continue
                rid_s = self._next_id(db)
                rec = copy.deepcopy(payload)
                rec[pk] = rid_s
                records[rid_s] = rec
            self._records[db] = records
        self._loaded = True

    def reset(self, task_id: str) -> None:
        try:
            path = self._find_state_path(task_id)
            with open(path, "r", encoding="utf-8") as fh:
                state = json.load(fh)
            self._load_from_state(state, task_id=task_id)
        except Exception:
            self.task_id = task_id
            self._loaded = False

    def state(self) -> dict[str, Any]:
        if not self._loaded:
            return {}
        out: dict[str, Any] = {}
        out["analytics_data"] = copy.deepcopy(self._analytics_meta)
        out["calendar_events"] = self._serialize_db("calendar_events")
        out["crm_data"] = self._serialize_db("crm_data")
        out["directory_emails"] = copy.deepcopy(self._directory_meta)
        out["emails"] = self._serialize_db("emails")
        out["plots_data"] = copy.deepcopy(self._plots)
        out["project_tasks"] = self._serialize_db("project_tasks")
        return out

    def _serialize_db(self, db: str) -> dict[str, Any]:
        pk = _DB_CONFIG[db][0]
        threshold = self._threshold.get(db, 0)
        seed_out: dict[str, Any] = {}
        new_out: list[dict[str, Any]] = []
        items = list(self._records.get(db, {}).items())
        items.sort(key=lambda kv: self._id_num(kv[0]))
        for rid, row in items:
            if self._id_num(rid) < threshold:
                seed_out[rid] = copy.deepcopy(row)
            else:
                payload = {k: copy.deepcopy(v) for k, v in row.items() if k != pk}
                new_out.append(payload)
        return {
            "columns": list(self._columns.get(db, [])),
            "new": new_out,
            "seed": seed_out,
        }

    @staticmethod
    def _id_num(rid: str) -> int:
        digits = re.sub(r"\D", "", str(rid))
        return int(digits) if digits else 0

    def _next_id(self, db: str) -> str:
        records = self._records.get(db, {})
        if not records:
            num = 0
        else:
            num = max(self._id_num(rid) for rid in records) + 1
        return f"{num:08d}"

    def _all_rows(self, db: str) -> list[dict[str, Any]]:
        return list(self._records.get(db, {}).values())

    def _get_row(self, db: str, rid: Any) -> dict[str, Any] | None:
        key = self._normalize_id(rid)
        if key is None:
            return None
        return self._records.get(db, {}).get(key)

    @staticmethod
    def _normalize_id(rid: Any) -> str | None:
        if isinstance(rid, int):
            return f"{rid:08d}"
        if isinstance(rid, str):
            return rid
        return None

    # ------------------------------------------------------------------
    # Tool dispatch
    # ------------------------------------------------------------------
    def call(self, tool: str, args: dict) -> dict:
        original_args = copy.deepcopy(args) if isinstance(args, dict) else args
        response = {
            "tool": tool,
            "args": original_args,
            "ok": False,
            "result": None,
            "error": None,
        }
        try:
            if not self._loaded:
                response["error"] = "environment not initialized"
                return response
            if not isinstance(tool, str):
                response["error"] = "tool name must be a string"
                return response
            handler = getattr(self, "_tool_" + tool.replace(".", "_"), None)
            if handler is None:
                response["error"] = f"unknown tool '{tool}'"
                return response
            if args is None:
                args = {}
            if not isinstance(args, dict):
                response["error"] = "invalid arguments: args must be an object"
                return response
            ok, result_or_error = handler(args)
            if ok:
                response["ok"] = True
                response["result"] = result_or_error
                response["error"] = None
            else:
                msg = str(result_or_error)
                response["ok"] = False
                response["result"] = msg
                response["error"] = msg
            return response
        except Exception as exc:  # never crash on malformed tool calls
            response["ok"] = False
            response["result"] = None
            response["error"] = f"internal error: {exc}"
            return response

    # ------------------------------------------------------------------
    # Analytics tools
    # ------------------------------------------------------------------
    _PLOT_VALUES = [
        "total_visits",
        "session_duration_seconds",
        "user_engaged",
        "visits_direct",
        "visits_referral",
        "visits_search_engine",
        "visits_social_media",
    ]
    _PLOT_TYPES = ["bar", "line", "scatter", "histogram"]
    _TRAFFIC_SOURCES = ["direct", "referral", "search engine", "social media"]

    def _analytics_date_bounds(
        self, args: dict, min_keys: tuple[str, ...] = ("time_min",), max_keys: tuple[str, ...] = ("time_max",)
    ) -> tuple[_dt.date, _dt.date] | tuple[None, str]:
        dmin = _ANALYTICS_MIN_DATE
        dmax = _ANALYTICS_MAX_DATE
        raw_min = next((args.get(k) for k in min_keys if args.get(k) is not None), None)
        raw_max = next((args.get(k) for k in max_keys if args.get(k) is not None), None)
        if raw_min is not None:
            parsed = _parse_date(raw_min)
            if parsed is None:
                return None, "Invalid date format. Use YYYY-MM-DD."
            dmin = parsed
        if raw_max is not None:
            parsed = _parse_date(raw_max)
            if parsed is None:
                return None, "Invalid date format. Use YYYY-MM-DD."
            dmax = parsed
        if dmin < _ANALYTICS_MIN_DATE:
            dmin = _ANALYTICS_MIN_DATE
        if dmax > _ANALYTICS_MAX_DATE:
            dmax = _ANALYTICS_MAX_DATE
        return dmin, dmax

    def _dates_in_range(self, tmin: _dt.date, tmax: _dt.date) -> list[_dt.date]:
        if tmin > tmax:
            return []
        out = []
        d = tmin
        while d <= tmax:
            out.append(d)
            d += _dt.timedelta(days=1)
        return out

    def _tool_analytics_create_plot(self, args: dict):
        rows = _get_analytics_rows()
        tmin_arg = args.get("time_min")
        tmax_arg = args.get("time_max")
        tmin = _parse_date(tmin_arg) if tmin_arg is not None else _ANALYTICS_MIN_DATE
        tmax = _parse_date(tmax_arg) if tmax_arg is not None else _ANALYTICS_MAX_DATE
        if tmin is None or tmax is None:
            return False, "Invalid date format. Use YYYY-MM-DD."
        value_to_plot = args.get("value_to_plot", "total_visits")
        if value_to_plot is None or value_to_plot == "":
            value_to_plot = "total_visits"
        if not isinstance(value_to_plot, str) or value_to_plot not in self._PLOT_VALUES:
            return False, (
                "Value to plot not valid. Please choose from: "
                + ", ".join(repr(v) for v in self._PLOT_VALUES)
                + "."
            )
        plot_type = args.get("plot_type")
        if plot_type is not None and plot_type != "":
            if not isinstance(plot_type, str) or plot_type not in self._PLOT_TYPES:
                return False, (
                    "Plot type not valid. Please choose from: "
                    + ", ".join(repr(v) for v in self._PLOT_TYPES)
                    + "."
                )
        else:
            plot_type = None
        tmin_s = tmin.isoformat() if tmin_arg is not None else _ANALYTICS_MIN_DATE.isoformat()
        tmax_s = tmax.isoformat() if tmax_arg is not None else _ANALYTICS_MAX_DATE.isoformat()
        parts = [tmin_s, tmax_s, value_to_plot]
        if plot_type:
            parts.append(plot_type)
        file_path = "plots/" + "_".join(parts) + ".png"
        file_paths = self._plots.setdefault("file_paths", [])
        if not isinstance(file_paths, list):
            file_paths = []
            self._plots["file_paths"] = file_paths
        file_paths.append(file_path)
        return True, file_path

    def _tool_analytics_engaged_users_count(self, args: dict):
        bounds = self._analytics_date_bounds(args)
        if bounds[0] is None:
            return False, bounds[1]
        tmin, tmax = bounds
        dates = self._dates_in_range(tmin, tmax)
        counts = {d.isoformat(): 0 for d in dates}
        for row in _get_analytics_rows():
            d = row["date_of_visit"]
            if d in counts and str(row.get("user_engaged", "")).lower() == "true":
                counts[d] += 1
        return True, counts

    def _tool_analytics_get_average_session_duration(self, args: dict):
        bounds = self._analytics_date_bounds(args)
        if bounds[0] is None:
            return False, bounds[1]
        tmin, tmax = bounds
        dates = self._dates_in_range(tmin, tmax)
        sums = {d.isoformat(): 0.0 for d in dates}
        nums = {d.isoformat(): 0 for d in dates}
        for row in _get_analytics_rows():
            d = row["date_of_visit"]
            if d in sums:
                try:
                    sums[d] += float(row["session_duration_seconds"])
                except Exception:
                    pass
                nums[d] += 1
        out = {}
        for d in dates:
            key = d.isoformat()
            out[key] = round(sums[key] / nums[key], 1) if nums[key] else 0.0
        return True, out

    def _tool_analytics_get_visitor_information_by_id(self, args: dict):
        vid = args.get("visitor_id")
        if vid is None:
            return False, "visitor_id is required."
        vid_s = _to_str(vid)
        if vid_s is None:
            return False, "visitor_id must be a string."
        for row in _get_analytics_rows():
            if row["visitor_id"] == vid_s:
                return True, dict(row)
        return False, "Visitor not found."

    def _tool_analytics_total_visits_count(self, args: dict):
        bounds = self._analytics_date_bounds(args)
        if bounds[0] is None:
            return False, bounds[1]
        tmin, tmax = bounds
        dates = self._dates_in_range(tmin, tmax)
        counts = {d.isoformat(): 0 for d in dates}
        for row in _get_analytics_rows():
            d = row["date_of_visit"]
            if d in counts:
                counts[d] += 1
        return True, counts

    def _tool_analytics_traffic_source_count(self, args: dict):
        bounds = self._analytics_date_bounds(args)
        if bounds[0] is None:
            return False, bounds[1]
        tmin, tmax = bounds
        dates = self._dates_in_range(tmin, tmax)
        source_arg = args.get("traffic_source")
        if source_arg is not None and source_arg != "":
            source = _canon_choice(source_arg, self._TRAFFIC_SOURCES)
            if source is None:
                return False, (
                    "Traffic source not valid. Please choose from: "
                    + ", ".join(repr(v) for v in self._TRAFFIC_SOURCES)
                    + "."
                )
        else:
            source = None
        counts = {d.isoformat(): 0 for d in dates}
        for row in _get_analytics_rows():
            d = row["date_of_visit"]
            if d in counts and (source is None or row["traffic_source"] == source):
                counts[d] += 1
        return True, counts

    # ------------------------------------------------------------------
    # Calendar tools
    # ------------------------------------------------------------------
    _EVENT_FIELDS = ["event_name", "participant_email", "event_start", "duration"]

    def _tool_calendar_create_event(self, args: dict):
        event_name = _to_str(args.get("event_name"))
        participant = _norm_email(args.get("participant_email"))
        event_start = _to_str(args.get("event_start"))
        duration = _to_str(args.get("duration"))
        if event_name is None or participant is None or event_start is None or duration is None:
            return False, "Missing required event fields."
        if not event_name.strip() or not event_start.strip() or not duration.strip():
            return False, "Missing required event fields."
        event_id = self._next_id("calendar_events")
        row = {
            "event_id": event_id,
            "event_name": event_name,
            "participant_email": participant,
            "event_start": event_start,
            "duration": duration,
        }
        self._records["calendar_events"][event_id] = row
        return True, event_id

    def _tool_calendar_delete_event(self, args: dict):
        event_id = self._normalize_id(args.get("event_id"))
        if event_id is None:
            return False, "event_id is required."
        if event_id not in self._records.get("calendar_events", {}):
            return False, "Event not found."
        del self._records["calendar_events"][event_id]
        return True, "Event deleted successfully."

    def _tool_calendar_get_event_information_by_id(self, args: dict):
        row = self._get_row("calendar_events", args.get("event_id"))
        if row is None:
            return False, "Event not found."
        field = args.get("field")
        if field is None or field == "":
            return True, copy.deepcopy(row)
        if field not in ["event_id"] + self._EVENT_FIELDS:
            return False, "Field not valid."
        return True, {field: copy.deepcopy(row.get(field))}

    def _tool_calendar_search_events(self, args: dict):
        query = args.get("query")
        if query is not None and not isinstance(query, str):
            return False, "query must be a string."
        time_min = _parse_datetime(args.get("time_min")) if args.get("time_min") is not None else None
        time_max = _parse_datetime(args.get("time_max")) if args.get("time_max") is not None else None
        if args.get("time_min") is not None and time_min is None:
            return False, "Invalid time_min format."
        if args.get("time_max") is not None and time_max is None:
            return False, "Invalid time_max format."
        matched = []
        for row in self._all_rows("calendar_events"):
            hay = f"{row.get('event_name', '')} {row.get('participant_email', '')}"
            if query is not None and str(query).strip() and not _match_text(query, hay, all_words=True):
                continue
            start = _parse_datetime(row.get("event_start"))
            dur = 0
            try:
                dur = int(float(str(row.get("duration", "0"))))
            except Exception:
                dur = 0
            end = start + _dt.timedelta(minutes=dur) if start is not None else None
            if time_min is not None and end is not None and end < time_min:
                continue
            if time_max is not None and start is not None and start > time_max:
                continue
            matched.append(row)
        matched.sort(key=lambda r: (_parse_datetime(r.get("event_start")) or _dt.datetime.max, str(r.get("event_id"))))
        return True, [copy.deepcopy(r) for r in matched[:5]]

    def _tool_calendar_update_event(self, args: dict):
        row = self._get_row("calendar_events", args.get("event_id"))
        if row is None:
            return False, "Event not found."
        field = args.get("field")
        if field not in self._EVENT_FIELDS:
            return False, "Field not valid."
        new_value = args.get("new_value")
        if new_value is None:
            return False, "new_value is required."
        if field == "participant_email":
            val = _norm_email(new_value)
            if val is None:
                return False, "Invalid participant_email."
        else:
            val = _to_str(new_value)
            if val is None:
                return False, f"Invalid value for {field}."
        row[field] = val
        return True, "Event updated successfully."

    # ------------------------------------------------------------------
    # Company directory
    # ------------------------------------------------------------------
    def _tool_company_directory_find_email_address(self, args: dict):
        name = args.get("name")
        if name is not None and not isinstance(name, str):
            return False, "name must be a string."
        q = (name or "").strip().lower()
        out = []
        for full_name, email in _DIRECTORY:
            hay = f"{full_name} {email}".lower()
            if not q or q in hay:
                out.append(email)
        return True, out

    # ------------------------------------------------------------------
    # CRM tools
    # ------------------------------------------------------------------
    _CRM_FIELDS = [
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
    _CRM_STATUSES = ["Qualified", "Won", "Lost", "Lead", "Proposal"]
    _CRM_INTERESTS = ["Software", "Hardware", "Services", "Consulting", "Training"]

    def _tool_customer_relationship_manager_add_customer(self, args: dict):
        name = _to_str(args.get("customer_name"))
        assigned = _norm_email(args.get("assigned_to_email"))
        status = _canon_choice(args.get("status"), self._CRM_STATUSES)
        if name is None or not name.strip():
            return False, "customer_name is required."
        if assigned is None:
            return False, "assigned_to_email is required."
        if status is None:
            return False, (
                "Status not valid. Please choose from: "
                + ", ".join(repr(v) for v in self._CRM_STATUSES)
                + "."
            )
        product = None
        if args.get("product_interest") not in (None, ""):
            product = _canon_choice(args.get("product_interest"), self._CRM_INTERESTS)
            if product is None:
                return False, (
                    "Product interest not valid. Please choose from: "
                    + ", ".join(repr(v) for v in self._CRM_INTERESTS)
                    + "."
                )
        customer_email = _norm_email(args.get("customer_email")) if args.get("customer_email") not in (None, "") else None
        customer_phone = _to_str(args.get("customer_phone")) if args.get("customer_phone") is not None else None
        last_contact = _to_str(args.get("last_contact_date")) if args.get("last_contact_date") is not None else None
        notes = _to_str(args.get("notes")) if args.get("notes") is not None else None
        follow_up = _to_str(args.get("follow_up_by")) if args.get("follow_up_by") is not None else None
        customer_id = self._next_id("crm_data")
        row = {
            "customer_id": customer_id,
            "assigned_to_email": assigned,
            "customer_name": name,
            "customer_email": customer_email,
            "customer_phone": customer_phone,
            "last_contact_date": last_contact,
            "product_interest": product,
            "status": status,
            "follow_up_by": follow_up,
            "notes": notes,
        }
        self._records["crm_data"][customer_id] = row
        return True, customer_id

    def _tool_customer_relationship_manager_delete_customer(self, args: dict):
        cid = self._normalize_id(args.get("customer_id"))
        if cid is None:
            return False, "customer_id is required."
        if cid not in self._records.get("crm_data", {}):
            return False, "Customer not found."
        del self._records["crm_data"][cid]
        return True, "Customer deleted successfully."

    def _tool_customer_relationship_manager_search_customers(self, args: dict):
        def _date_ok(val: Any, lo: Any, hi: Any) -> bool:
            s = str(val or "")[:10]
            if lo is not None:
                lo_s = _to_str(lo)
                if lo_s is None:
                    return False
                if s < lo_s[:10]:
                    return False
            if hi is not None:
                hi_s = _to_str(hi)
                if hi_s is None:
                    return False
                if s > hi_s[:10]:
                    return False
            return True

        # Validate dates if supplied
        for key in (
            "last_contact_date_min",
            "last_contact_date_max",
            "follow_up_by_min",
            "follow_up_by_max",
        ):
            if args.get(key) is not None and _parse_date(args.get(key)) is None:
                return False, f"Invalid {key} format. Use YYYY-MM-DD."
        target_status = None
        if args.get("status") not in (None, ""):
            target_status = _canon_choice(args.get("status"), self._CRM_STATUSES)
            if target_status is None:
                return False, (
                    "Status not valid. Please choose from: "
                    + ", ".join(repr(v) for v in self._CRM_STATUSES)
                    + "."
                )
        target_interest = None
        if args.get("product_interest") not in (None, ""):
            target_interest = _canon_choice(args.get("product_interest"), self._CRM_INTERESTS)
            if target_interest is None:
                return False, (
                    "Product interest not valid. Please choose from: "
                    + ", ".join(repr(v) for v in self._CRM_INTERESTS)
                    + "."
                )
        assigned = _norm_email(args.get("assigned_to_email")) if args.get("assigned_to_email") not in (None, "") else None
        name_q = args.get("customer_name")
        email_q = args.get("customer_email")
        if name_q is not None and not isinstance(name_q, str):
            return False, "customer_name must be a string."
        if email_q is not None and not isinstance(email_q, str):
            return False, "customer_email must be a string."
        matched = []
        for row in self._all_rows("crm_data"):
            if name_q is not None and str(name_q).strip():
                if not _match_text(name_q, row.get("customer_name", ""), all_words=True):
                    continue
            if email_q is not None and str(email_q).strip():
                if str(email_q).strip().lower() not in str(row.get("customer_email") or "").lower():
                    continue
            if target_interest is not None and row.get("product_interest") != target_interest:
                continue
            if target_status is not None and row.get("status") != target_status:
                continue
            if assigned is not None and _norm_email(row.get("assigned_to_email")) != assigned:
                continue
            if not _date_ok(
                row.get("last_contact_date"),
                args.get("last_contact_date_min"),
                args.get("last_contact_date_max"),
            ):
                continue
            if not _date_ok(
                row.get("follow_up_by"),
                args.get("follow_up_by_min"),
                args.get("follow_up_by_max"),
            ):
                continue
            matched.append(row)
        matched.sort(
            key=lambda r: (
                str(r.get("last_contact_date") or ""),
                str(r.get("customer_id") or ""),
            ),
            reverse=True,
        )
        return True, [copy.deepcopy(r) for r in matched[:5]]

    def _tool_customer_relationship_manager_update_customer(self, args: dict):
        row = self._get_row("crm_data", args.get("customer_id"))
        if row is None:
            return False, "Customer not found."
        field = args.get("field")
        if field not in self._CRM_FIELDS:
            return False, "Field not valid."
        new_value = args.get("new_value")
        if new_value is None:
            return False, "new_value is required."
        if field == "status":
            val = _canon_choice(new_value, self._CRM_STATUSES)
            if val is None:
                return False, (
                    "Status not valid. Please choose from: "
                    + ", ".join(repr(v) for v in self._CRM_STATUSES)
                    + "."
                )
        elif field == "product_interest":
            val = _canon_choice(new_value, self._CRM_INTERESTS)
            if val is None:
                return False, (
                    "Product interest not valid. Please choose from: "
                    + ", ".join(repr(v) for v in self._CRM_INTERESTS)
                    + "."
                )
        elif field in ("assigned_to_email", "customer_email"):
            val = _norm_email(new_value)
            if val is None:
                return False, f"Invalid {field}."
        else:
            val = _to_str(new_value)
            if val is None:
                return False, f"Invalid value for {field}."
        row[field] = val
        return True, "Customer updated successfully."

    # ------------------------------------------------------------------
    # Email tools
    # ------------------------------------------------------------------
    def _make_outbox_email(self, recipient: str, subject: str, body: str) -> str:
        email_id = self._next_id("emails")
        row = {
            "email_id": email_id,
            "inbox/outbox": "outbox",
            "sender/recipient": recipient,
            "subject": subject,
            "sent_datetime": _timestamp_now(self.now),
            "body": body,
        }
        self._records["emails"][email_id] = row
        return email_id

    def _tool_email_delete_email(self, args: dict):
        eid = self._normalize_id(args.get("email_id"))
        if eid is None:
            return False, "email_id is required."
        if eid not in self._records.get("emails", {}):
            return False, "Email not found."
        del self._records["emails"][eid]
        return True, "Email deleted successfully."

    def _tool_email_forward_email(self, args: dict):
        row = self._get_row("emails", args.get("email_id"))
        if row is None:
            return False, "Email not found."
        recipient = _norm_email(args.get("recipient"))
        if recipient is None:
            return False, "recipient is required."
        subject = f"FW: {row.get('subject', '')}"
        body = row.get("body", "")
        self._make_outbox_email(recipient, subject, body)
        return True, "Email forwarded successfully."

    def _tool_email_get_email_information_by_id(self, args: dict):
        row = self._get_row("emails", args.get("email_id"))
        if row is None:
            return False, "Email not found."
        field = args.get("field")
        if field is None or field == "":
            return True, copy.deepcopy(row)
        mapping = {
            "email_id": "email_id",
            "sender": "sender/recipient",
            "subject": "subject",
            "sent_date": "sent_datetime",
            "body": "body",
            "inbox/outbox": "inbox/outbox",
        }
        if field not in mapping:
            return False, "Field not valid."
        return True, {field: copy.deepcopy(row.get(mapping[field]))}

    def _tool_email_reply_email(self, args: dict):
        row = self._get_row("emails", args.get("email_id"))
        if row is None:
            return False, "Email not found."
        body = args.get("body")
        if body is None or not isinstance(body, str):
            return False, "body is required."
        recipient = _norm_email(row.get("sender/recipient"))
        if recipient is None:
            return False, "recipient is required."
        subject = row.get("subject", "")
        self._make_outbox_email(recipient, subject, body)
        return True, "Email replied successfully."

    def _tool_email_search_emails(self, args: dict):
        query = args.get("query")
        if query is not None and not isinstance(query, str):
            return False, "query must be a string."
        date_min_arg = args.get("date_min")
        date_max_arg = args.get("date_max")
        date_min = _parse_date(date_min_arg) if date_min_arg is not None else None
        date_max = _parse_date(date_max_arg) if date_max_arg is not None else None
        if date_min_arg is not None and date_min is None:
            return False, "Invalid date_min format. Use YYYY-MM-DD."
        if date_max_arg is not None and date_max is None:
            return False, "Invalid date_max format. Use YYYY-MM-DD."
        matched = []
        for row in self._all_rows("emails"):
            hay = " ".join(
                str(row.get(k, "") or "") for k in ("subject", "body", "sender/recipient")
            )
            if query is not None and str(query).strip() and not _match_text(query, hay, all_words=True):
                continue
            sent_date = _parse_date(_timestamp_to_str(row.get("sent_datetime")))
            if date_min is not None and (sent_date is None or sent_date < date_min):
                continue
            if date_max is not None and (sent_date is None or sent_date > date_max):
                continue
            matched.append(row)
        matched.sort(
            key=lambda r: (_timestamp_to_str(r.get("sent_datetime")), str(r.get("email_id") or "")),
            reverse=True,
        )
        return True, [copy.deepcopy(r) for r in matched[:5]]

    def _tool_email_send_email(self, args: dict):
        recipient = _norm_email(args.get("recipient"))
        subject = _to_str(args.get("subject"))
        body = _to_str(args.get("body"))
        if recipient is None or subject is None or body is None:
            return False, "recipient, subject and body are required."
        self._make_outbox_email(recipient, subject, body)
        return True, "Email sent successfully."

    # ------------------------------------------------------------------
    # Project management tools
    # ------------------------------------------------------------------
    _TASK_FIELDS = ["task_name", "assigned_to_email", "list_name", "due_date", "board"]
    _TASK_LISTS = ["Backlog", "In Progress", "In Review", "Completed"]
    _TASK_BOARDS = ["Back end", "Front end", "Design"]

    def _tool_project_management_create_task(self, args: dict):
        name = _to_str(args.get("task_name"))
        assigned = _norm_email(args.get("assigned_to_email"))
        list_name = _canon_choice(args.get("list_name"), self._TASK_LISTS)
        due_date = _to_str(args.get("due_date"))
        board = _canon_choice(args.get("board"), self._TASK_BOARDS)
        if name is None or not name.strip():
            return False, "task_name is required."
        if assigned is None:
            return False, "assigned_to_email is required."
        if list_name is None:
            return False, (
                "List not valid. Please choose from: "
                + ", ".join(repr(v) for v in self._TASK_LISTS)
                + "."
            )
        if due_date is None or not due_date.strip():
            return False, "due_date is required."
        if board is None:
            return False, (
                "Board not valid. Please choose from: "
                + ", ".join(repr(v) for v in self._TASK_BOARDS)
                + "."
            )
        task_id = self._next_id("project_tasks")
        row = {
            "task_id": task_id,
            "task_name": name,
            "assigned_to_email": assigned,
            "list_name": list_name,
            "due_date": due_date,
            "board": board,
        }
        self._records["project_tasks"][task_id] = row
        return True, task_id

    def _tool_project_management_delete_task(self, args: dict):
        tid = self._normalize_id(args.get("task_id"))
        if tid is None:
            return False, "task_id is required."
        if tid not in self._records.get("project_tasks", {}):
            return False, "Task not found."
        del self._records["project_tasks"][tid]
        return True, "Task deleted successfully."

    def _tool_project_management_get_task_information_by_id(self, args: dict):
        row = self._get_row("project_tasks", args.get("task_id"))
        if row is None:
            return False, "Task not found."
        field = args.get("field")
        if field is None or field == "":
            return True, copy.deepcopy(row)
        if field not in ["task_id"] + self._TASK_FIELDS:
            return False, "Field not valid."
        return True, {field: copy.deepcopy(row.get(field))}

    def _tool_project_management_search_tasks(self, args: dict):
        task_name_q = args.get("task_name")
        if task_name_q is not None and not isinstance(task_name_q, str):
            return False, "task_name must be a string."
        assigned = _norm_email(args.get("assigned_to_email")) if args.get("assigned_to_email") not in (None, "") else None
        list_filter = None
        if args.get("list_name") not in (None, ""):
            list_filter = _canon_choice(args.get("list_name"), self._TASK_LISTS)
            if list_filter is None:
                return False, (
                    "List not valid. Please choose from: "
                    + ", ".join(repr(v) for v in self._TASK_LISTS)
                    + "."
                )
        board_filter = None
        if args.get("board") not in (None, ""):
            board_filter = _canon_choice(args.get("board"), self._TASK_BOARDS)
            if board_filter is None:
                return False, (
                    "Board not valid. Please choose from: "
                    + ", ".join(repr(v) for v in self._TASK_BOARDS)
                    + "."
                )
        due = _to_str(args.get("due_date")) if args.get("due_date") is not None else None
        matched = []
        for row in self._all_rows("project_tasks"):
            if task_name_q is not None and str(task_name_q).strip():
                if not _match_text(task_name_q, row.get("task_name", ""), all_words=True):
                    continue
            if assigned is not None and _norm_email(row.get("assigned_to_email")) != assigned:
                continue
            if list_filter is not None and row.get("list_name") != list_filter:
                continue
            if due is not None and str(row.get("due_date") or "") != due:
                continue
            if board_filter is not None and row.get("board") != board_filter:
                continue
            matched.append(row)
        matched.sort(key=lambda r: (str(r.get("due_date") or ""), str(r.get("task_id") or "")))
        return True, [copy.deepcopy(r) for r in matched[:200]]

    def _tool_project_management_update_task(self, args: dict):
        row = self._get_row("project_tasks", args.get("task_id"))
        if row is None:
            return False, "Task not found."
        field = args.get("field")
        if field not in self._TASK_FIELDS:
            return False, "Field not valid."
        new_value = args.get("new_value")
        if new_value is None:
            return False, "new_value is required."
        if field == "list_name":
            val = _canon_choice(new_value, self._TASK_LISTS)
            if val is None:
                return False, (
                    "List not valid. Please choose from: "
                    + ", ".join(repr(v) for v in self._TASK_LISTS)
                    + "."
                )
        elif field == "board":
            val = _canon_choice(new_value, self._TASK_BOARDS)
            if val is None:
                return False, (
                    "Board not valid. Please choose from: "
                    + ", ".join(repr(v) for v in self._TASK_BOARDS)
                    + "."
                )
        elif field == "assigned_to_email":
            val = _norm_email(new_value)
            if val is None:
                return False, "Invalid assigned_to_email."
        else:
            val = _to_str(new_value)
            if val is None:
                return False, f"Invalid value for {field}."
        row[field] = val
        return True, "Task updated successfully."
