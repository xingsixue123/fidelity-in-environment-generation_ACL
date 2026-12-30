"""Simulated workplace environment for the 60-task evaluation suite.

The environment keeps the same JSON layout as the pre-state files:
    analytics_data, calendar_events, crm_data, directory_emails,
    emails, plots_data, project_tasks

Only the standard library is used and no network access happens while serving
tool calls (the pre-state JSON is read by ``reset``).
"""

from __future__ import annotations

import copy
import json
import os
import random
from datetime import date, datetime, timedelta

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

# Fallback copy of pre_state_index.json (all tasks currently share one state).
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

# The task prompt fixes the clock at this instant for every task in the suite.
# (The pre-state JSON does not carry a clock of its own.)
DEFAULT_NOW = "2023-11-30 00:00:00"

TABLE_ID = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}

STATUSES = {
    "qualified": "Qualified",
    "won": "Won",
    "lost": "Lost",
    "lead": "Lead",
    "proposal": "Proposal",
}
PRODUCTS = {
    "software": "Software",
    "hardware": "Hardware",
    "services": "Services",
    "consulting": "Consulting",
    "training": "Training",
}
LISTS = {
    "backlog": "Backlog",
    "in progress": "In Progress",
    "inprogress": "In Progress",
    "in-progress": "In Progress",
    "in_progress": "In Progress",
    "in review": "In Review",
    "inreview": "In Review",
    "in-review": "In Review",
    "completed": "Completed",
}
BOARDS = {
    "back end": "Back end",
    "backend": "Back end",
    "back-end": "Back end",
    "front end": "Front end",
    "frontend": "Front end",
    "front-end": "Front end",
    "design": "Design",
}
SOURCES = {
    "direct": "direct",
    "referral": "referral",
    "search engine": "search engine",
    "social media": "social media",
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

EVENT_FIELDS = ["event_id", "event_name", "participant_email", "event_start", "duration"]
CRM_FIELDS = [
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
EMAIL_FIELDS = ["email_id", "sender", "subject", "sent_date", "body", "inbox/outbox", "sender/recipient", "sent_datetime"]
TASK_FIELDS = ["task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"]


class ToolError(Exception):
    pass


def _require_dict(args):
    if not isinstance(args, dict):
        raise ToolError("arguments must be an object")


def _only(args, allowed):
    for key in args:
        if key not in allowed:
            raise ToolError("unexpected argument '%s'" % key)


def _str_arg(args, name, required=False, default=None):
    if name not in args or args[name] is None:
        if required:
            raise ToolError("missing required argument '%s'" % name)
        return default
    value = args[name]
    if not isinstance(value, str):
        raise ToolError("argument '%s' must be a string" % name)
    return value


def _num_value(value, name):
    if isinstance(value, bool):
        raise ToolError("argument '%s' must be a number" % name)
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip())
        except (TypeError, ValueError):
            pass
    raise ToolError("argument '%s' must be a number" % name)


def _duration(value):
    number = _num_value(value, "duration")
    if number <= 0:
        raise ToolError("duration must be positive")
    if float(number).is_integer():
        return str(int(number))
    return str(number)


def _parse_dt(value, name):
    if not isinstance(value, str):
        raise ToolError("argument '%s' must be a datetime string" % name)
    text = value.strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            pass
    try:
        return datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        raise ToolError("invalid datetime for '%s': %r" % (name, value))


def _fmt_dt(value):
    return value.strftime("%Y-%m-%d %H:%M:%S")


def _parse_date(value, name):
    if not isinstance(value, str):
        raise ToolError("argument '%s' must be a date string" % name)
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        raise ToolError("invalid date for '%s': %r" % (name, value))


def _enum(value, mapping, name):
    if not isinstance(value, str):
        raise ToolError("argument '%s' must be a string" % name)
    key = " ".join(value.strip().lower().split())
    if key in mapping:
        return mapping[key]
    raise ToolError("invalid value for '%s': %r" % (name, value))


def _email_matches(value, target):
    """Loose address comparison: exact address or matching local part."""
    if not isinstance(value, str) or not isinstance(target, str):
        return False
    a, b = value.strip().lower(), target.strip().lower()
    if a == b:
        return True
    return a.split("@")[0] == b.split("@")[0]


_ANALYTICS_CACHE = None


def build_analytics_rows():
    """Deterministic 1000-row analytics table (one visitor per row)."""
    global _ANALYTICS_CACHE
    if _ANALYTICS_CACHE is not None:
        return _ANALYTICS_CACHE

    rng = random.Random(20231130)
    days = []
    cursor = date(2023, 8, 1)
    while cursor <= date(2023, 11, 30):
        days.append(cursor)
        cursor += timedelta(days=1)
    base, extra = divmod(1000, len(days))
    rows = []
    visitor = 0
    for index, day in enumerate(days):
        count = base + (1 if index < extra else 0)
        for _ in range(count):
            duration = round(rng.uniform(8.0, 70.0), 1)
            page_views = rng.randint(1, 8)
            source = rng.choices(
                ["direct", "referral", "search engine", "social media"],
                weights=[3, 2, 3, 2],
                k=1,
            )[0]
            engaged = rng.random() < 0.38
            rows.append(
                {
                    "date_of_visit": day.isoformat(),
                    "visitor_id": "%03d" % visitor,
                    "page_views": str(page_views),
                    "session_duration_seconds": "%.1f" % duration,
                    "traffic_source": source,
                    "user_engaged": "True" if engaged else "False",
                }
            )
            visitor += 1
    _ANALYTICS_CACHE = rows
    return rows


def _table_records(state, table):
    obj = state.get(table) or {}
    records = {}
    seed = obj.get("seed") or {}
    if isinstance(seed, dict):
        for key, value in seed.items():
            records[key] = value
    new = obj.get("new") or []
    if isinstance(new, list):
        id_field = TABLE_ID[table]
        for value in new:
            if isinstance(value, dict) and id_field in value:
                records[value[id_field]] = value
    return records


def _next_id(state, table):
    id_field = TABLE_ID[table]
    best = -1
    for record in _table_records(state, table).values():
        try:
            best = max(best, int(record.get(id_field)))
        except (TypeError, ValueError):
            continue
    return "%08d" % (best + 1)


def _add_record(state, table, record):
    obj = state.setdefault(table, {"columns": [], "new": [], "seed": {}})
    obj.setdefault("new", []).append(record)


def _find_record(state, table, record_id):
    obj = state.get(table) or {}
    seed = obj.get("seed") or {}
    if isinstance(seed, dict) and record_id in seed:
        return ("seed", seed[record_id])
    for record in obj.get("new") or []:
        if isinstance(record, dict) and record.get(TABLE_ID[table]) == record_id:
            return ("new", record)
    return None


def _remove_record(state, table, record_id):
    obj = state.get(table) or {}
    found = False
    seed = obj.get("seed")
    if isinstance(seed, dict) and record_id in seed:
        del seed[record_id]
        found = True
    new = obj.get("new")
    if isinstance(new, list):
        id_field = TABLE_ID[table]
        kept = [r for r in new if not (isinstance(r, dict) and r.get(id_field) == record_id)]
        if len(kept) != len(new):
            found = True
        obj["new"] = kept
    return found


class Env:
    def __init__(self, pre_states_dir=None):
        self.pre_states_dir = pre_states_dir or os.getenv("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        self._index = None
        self._state = None
        self._task_id = None
        self._now = datetime.strptime(DEFAULT_NOW, "%Y-%m-%d %H:%M:%S")
        self._send_seq = 0

    # -- lifecycle ---------------------------------------------------------

    def reset(self, task_id: str) -> None:
        path = self._resolve_path(task_id)
        with open(path, "r", encoding="utf-8") as handle:
            state = json.load(handle)
        self._state = state
        self._task_id = task_id
        self._send_seq = 0
        self._now = self._initial_now(state)

    def _load_index(self):
        if self._index is not None:
            return self._index
        base = os.path.abspath(self.pre_states_dir)
        candidates = [
            os.path.join(os.path.dirname(base), "pre_state_index.json"),
            os.path.join(base, "pre_state_index.json"),
        ]
        for candidate in candidates:
            try:
                with open(candidate, "r", encoding="utf-8") as handle:
                    self._index = json.load(handle)
                    return self._index
            except (OSError, ValueError):
                continue
        self._index = {}
        return self._index

    def _resolve_path(self, task_id):
        index = self._load_index()
        rel = index.get(task_id) or TASK_FILES.get(task_id)
        base = os.path.abspath(self.pre_states_dir)
        candidates = []
        if rel:
            candidates.append(os.path.join(os.path.dirname(base), rel))
            candidates.append(os.path.join(base, os.path.basename(rel)))
            candidates.append(os.path.join(base, rel))
        candidates.append(os.path.join(base, "state_000.json"))
        for candidate in candidates:
            if os.path.isfile(candidate):
                return candidate
        raise ValueError("no pre-state found for task %r" % (task_id,))

    @staticmethod
    def _initial_now(state):
        for key in ("now", "current_time", "current_datetime"):
            value = state.get(key)
            if isinstance(value, str):
                try:
                    return _parse_dt(value, key)
                except ToolError:
                    pass
        return datetime.strptime(DEFAULT_NOW, "%Y-%m-%d %H:%M:%S")

    def state(self) -> dict:
        if self._state is None:
            raise ValueError("reset() must be called before state()")
        return copy.deepcopy(self._state)

    def _current(self):
        if self._state is None:
            raise ToolError("environment has not been reset")
        return self._state

    def _next_sent_datetime(self):
        self._send_seq += 1
        return _fmt_dt(self._now + timedelta(seconds=self._send_seq))

    def _analytics_rows(self):
        data = (self._state or {}).get("analytics_data")
        if isinstance(data, dict):
            rows = data.get("rows")
            if isinstance(rows, list) and rows and isinstance(rows[0], dict) and "date_of_visit" in rows[0]:
                return rows
        return build_analytics_rows()

    # -- tool dispatch -----------------------------------------------------

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": args, "ok": True, "result": None, "error": None}
        try:
            if not isinstance(tool, str):
                raise ToolError("tool name must be a string")
            handler = TOOL_HANDLERS.get(tool)
            if handler is None:
                raise ToolError("unknown tool '%s'" % tool)
            if args is None:
                args = {}
            _require_dict(args)
            response["args"] = copy.deepcopy(args)
            response["result"] = handler(self, args)
        except ToolError as exc:
            response["ok"] = False
            response["error"] = str(exc)
        except Exception as exc:  # never crash
            response["ok"] = False
            response["error"] = "internal error: %s" % exc
        return response

    # -- calendar tools ----------------------------------------------------

    def _t_calendar_create_event(self, args):
        _only(args, {"event_name", "participant_email", "event_start", "duration"})
        name = _str_arg(args, "event_name", required=True)
        participant = _str_arg(args, "participant_email", default="")
        start = _parse_dt(_str_arg(args, "event_start", required=True), "event_start")
        duration = _duration(args.get("duration"))
        state = self._current()
        event_id = _next_id(state, "calendar_events")
        record = {
            "event_id": event_id,
            "event_name": name,
            "participant_email": participant,
            "event_start": _fmt_dt(start),
            "duration": duration,
        }
        _add_record(state, "calendar_events", record)
        return event_id

    def _t_calendar_delete_event(self, args):
        _only(args, {"event_id"})
        event_id = _str_arg(args, "event_id", required=True)
        if not _remove_record(self._current(), "calendar_events", event_id):
            raise ToolError("event '%s' not found" % event_id)
        return "Event deleted successfully."

    def _t_calendar_get_event_information_by_id(self, args):
        _only(args, {"event_id", "field"})
        event_id = _str_arg(args, "event_id", required=True)
        field = _str_arg(args, "field")
        found = _find_record(self._current(), "calendar_events", event_id)
        if found is None:
            raise ToolError("event '%s' not found" % event_id)
        record = found[1]
        if field is None:
            return copy.deepcopy(record)
        if field not in EVENT_FIELDS:
            raise ToolError("invalid field '%s'" % field)
        return {field: copy.deepcopy(record.get(field))}

    def _t_calendar_search_events(self, args):
        _only(args, {"query", "time_min", "time_max"})
        query = _str_arg(args, "query", default="")
        time_min = _str_arg(args, "time_min")
        time_max = _str_arg(args, "time_max")
        lower = _parse_dt(time_min, "time_min") if time_min else None
        upper = _parse_dt(time_max, "time_max") if time_max else None
        if lower and upper and lower > upper:
            raise ToolError("time_min must not be after time_max")
        words = [w for w in (query or "").lower().split() if w]

        matches = []
        for record in _table_records(self._current(), "calendar_events").values():
            blob = ("%s %s" % (record.get("event_name", ""), record.get("participant_email", ""))).lower()
            if words and not all(word in blob for word in words):
                continue
            start = datetime.strptime(record["event_start"], "%Y-%m-%d %H:%M:%S")
            try:
                minutes = int(float(record.get("duration", "0")))
            except (TypeError, ValueError):
                minutes = 0
            end = start + timedelta(minutes=minutes)
            if lower is not None and end < lower:
                continue
            if upper is not None and start > upper:
                continue
            matches.append((start, record))
        matches.sort(key=lambda item: (item[0], item[1]["event_id"]))
        return [copy.deepcopy(record) for _, record in matches[:5]]

    def _t_calendar_update_event(self, args):
        _only(args, {"event_id", "field", "new_value"})
        event_id = _str_arg(args, "event_id", required=True)
        field = _str_arg(args, "field", required=True)
        if field not in EVENT_FIELDS:
            raise ToolError("invalid field '%s'" % field)
        if field == "event_id":
            raise ToolError("field 'event_id' cannot be updated")
        if "new_value" not in args or args.get("new_value") is None:
            raise ToolError("missing required argument 'new_value'")
        raw = args["new_value"]
        value = _duration(raw) if field == "duration" else _str_arg(args, "new_value", required=True)
        found = _find_record(self._current(), "calendar_events", event_id)
        if found is None:
            raise ToolError("event '%s' not found" % event_id)
        record = found[1]
        if field == "event_start":
            record[field] = _fmt_dt(_parse_dt(value, field))
        elif field == "duration":
            record[field] = value
        else:
            record[field] = value
        return "Event updated successfully."

    # -- directory ---------------------------------------------------------

    def _t_directory_find_email_address(self, args):
        _only(args, {"name"})
        name = _str_arg(args, "name", required=True).strip().lower()
        if not name:
            raise ToolError("name must not be empty")
        results = []
        for person in _directory_people(self._current()):
            if (
                name == person["email"].lower()
                or name == person["full_name"].lower()
                or name == person["first"].lower()
                or name in person["full_name"].lower()
            ):
                results.append(person["email"])
        return sorted(results)

    # -- CRM ---------------------------------------------------------------

    def _t_crm_add_customer(self, args):
        _only(args, {
            "customer_name", "assigned_to_email", "status", "customer_email",
            "customer_phone", "last_contact_date", "product_interest", "notes",
            "follow_up_by",
        })
        name = _str_arg(args, "customer_name", required=True)
        assigned = _str_arg(args, "assigned_to_email", required=True)
        status = _enum(_str_arg(args, "status", required=True), STATUSES, "status")
        product = None
        if args.get("product_interest") is not None:
            product = _enum(_str_arg(args, "product_interest"), PRODUCTS, "product_interest")
        last_contact = None
        if args.get("last_contact_date") is not None:
            last_contact = _parse_date(_str_arg(args, "last_contact_date"), "last_contact_date").isoformat()
        follow = None
        if args.get("follow_up_by") is not None:
            follow = _parse_date(_str_arg(args, "follow_up_by"), "follow_up_by").isoformat()
        state = self._current()
        customer_id = _next_id(state, "crm_data")
        record = {
            "customer_id": customer_id,
            "assigned_to_email": assigned,
            "customer_name": name,
            "customer_email": _str_arg(args, "customer_email"),
            "customer_phone": _str_arg(args, "customer_phone"),
            "last_contact_date": last_contact,
            "product_interest": product,
            "status": status,
            "follow_up_by": follow,
            "notes": _str_arg(args, "notes"),
        }
        _add_record(state, "crm_data", record)
        return customer_id

    def _t_crm_delete_customer(self, args):
        _only(args, {"customer_id"})
        customer_id = _str_arg(args, "customer_id", required=True)
        if not _remove_record(self._current(), "crm_data", customer_id):
            raise ToolError("customer '%s' not found" % customer_id)
        return "Customer deleted successfully."

    def _t_crm_search_customers(self, args):
        _only(args, {
            "customer_name", "customer_email", "product_interest", "status",
            "assigned_to_email", "last_contact_date_min", "last_contact_date_max",
            "follow_up_by_min", "follow_up_by_max",
        })
        name = _str_arg(args, "customer_name")
        email = _str_arg(args, "customer_email")
        assigned = _str_arg(args, "assigned_to_email")
        product = None
        if args.get("product_interest") is not None:
            product = _enum(_str_arg(args, "product_interest"), PRODUCTS, "product_interest")
        status = None
        if args.get("status") is not None:
            status = _enum(_str_arg(args, "status"), STATUSES, "status")
        lmin = _str_arg(args, "last_contact_date_min")
        lmax = _str_arg(args, "last_contact_date_max")
        fmin = _str_arg(args, "follow_up_by_min")
        fmax = _str_arg(args, "follow_up_by_max")

        matches = []
        for record in _table_records(self._current(), "crm_data").values():
            if name and name.lower() not in str(record.get("customer_name", "")).lower():
                continue
            if email and email.lower() not in str(record.get("customer_email", "")).lower():
                continue
            if assigned and not _email_matches(record.get("assigned_to_email"), assigned):
                continue
            if product and record.get("product_interest") != product:
                continue
            if status and record.get("status") != status:
                continue
            contact = record.get("last_contact_date")
            if lmin and (not contact or contact < lmin):
                continue
            if lmax and (not contact or contact > lmax):
                continue
            follow = record.get("follow_up_by")
            if fmin and (not follow or follow < fmin):
                continue
            if fmax and (not follow or follow > fmax):
                continue
            matches.append(record)
        matches.sort(key=lambda r: str(r.get("customer_id", "")))
        return [copy.deepcopy(record) for record in matches[:5]]

    def _t_crm_update_customer(self, args):
        _only(args, {"customer_id", "field", "new_value"})
        customer_id = _str_arg(args, "customer_id", required=True)
        field = _str_arg(args, "field", required=True)
        value = _str_arg(args, "new_value", required=True)
        if field not in CRM_FIELDS:
            raise ToolError("invalid field '%s'" % field)
        if field == "customer_id":
            raise ToolError("field 'customer_id' cannot be updated")
        found = _find_record(self._current(), "crm_data", customer_id)
        if found is None:
            raise ToolError("customer '%s' not found" % customer_id)
        record = found[1]
        if field == "status":
            record[field] = _enum(value, STATUSES, "status")
        elif field == "product_interest":
            record[field] = _enum(value, PRODUCTS, "product_interest")
        elif field in ("last_contact_date", "follow_up_by"):
            record[field] = _parse_date(value, field).isoformat()
        else:
            record[field] = value
        return "Customer updated successfully."

    # -- email -------------------------------------------------------------

    def _t_email_delete_email(self, args):
        _only(args, {"email_id"})
        email_id = _str_arg(args, "email_id", required=True)
        if not _remove_record(self._current(), "emails", email_id):
            raise ToolError("email '%s' not found" % email_id)
        return "Email deleted successfully."

    def _t_email_forward_email(self, args):
        _only(args, {"email_id", "recipient"})
        email_id = _str_arg(args, "email_id", required=True)
        recipient = _str_arg(args, "recipient", required=True)
        found = _find_record(self._current(), "emails", email_id)
        if found is None:
            raise ToolError("email '%s' not found" % email_id)
        original = found[1]
        subject = original.get("subject") or ""
        if not subject.lower().startswith("fwd:"):
            subject = "Fwd: " + subject
        body = (
            "---------- Forwarded message ----------\n"
            "From: %s\n"
            "Subject: %s\n\n%s"
            % (original.get("sender/recipient", ""), original.get("subject", ""), original.get("body", ""))
        )
        self._create_outgoing(recipient, subject, body)
        return "Email forwarded successfully."

    def _t_email_get_email_information_by_id(self, args):
        _only(args, {"email_id", "field"})
        email_id = _str_arg(args, "email_id", required=True)
        field = _str_arg(args, "field")
        found = _find_record(self._current(), "emails", email_id)
        if found is None:
            raise ToolError("email '%s' not found" % email_id)
        record = found[1]
        if field is None:
            return copy.deepcopy(record)
        if field not in EMAIL_FIELDS:
            raise ToolError("invalid field '%s'" % field)
        if field == "sender":
            return {field: copy.deepcopy(record.get("sender/recipient"))}
        if field == "sent_date":
            return {field: copy.deepcopy(record.get("sent_datetime"))}
        return {field: copy.deepcopy(record.get(field))}

    def _t_email_reply_email(self, args):
        _only(args, {"email_id", "body"})
        email_id = _str_arg(args, "email_id", required=True)
        body = _str_arg(args, "body", required=True)
        found = _find_record(self._current(), "emails", email_id)
        if found is None:
            raise ToolError("email '%s' not found" % email_id)
        original = found[1]
        subject = original.get("subject") or ""
        if not subject.lower().startswith("re:"):
            subject = "Re: " + subject
        self._create_outgoing(original.get("sender/recipient", ""), subject, body)
        return "Email replied successfully."

    def _t_email_search_emails(self, args):
        _only(args, {"query", "date_min", "date_max"})
        query = _str_arg(args, "query", default="")
        date_min = _str_arg(args, "date_min")
        date_max = _str_arg(args, "date_max")
        if date_min:
            _parse_date(date_min, "date_min")
        if date_max:
            _parse_date(date_max, "date_max")
        words = [w for w in (query or "").lower().split() if w]

        matches = []
        for record in _table_records(self._current(), "emails").values():
            blob = (
                "%s %s %s"
                % (
                    record.get("subject", ""),
                    record.get("body", ""),
                    record.get("sender/recipient", ""),
                )
            ).lower()
            if words and not all(word in blob for word in words):
                continue
            sent = str(record.get("sent_datetime", ""))
            day = sent[:10]
            if date_min and day < date_min:
                continue
            if date_max and day > date_max:
                continue
            matches.append((sent, record))
        matches.sort(key=lambda item: (item[0], item[1]["email_id"]), reverse=True)
        return [copy.deepcopy(record) for _, record in matches[:5]]

    def _t_email_send_email(self, args):
        _only(args, {"recipient", "subject", "body"})
        recipient = _str_arg(args, "recipient", required=True)
        subject = _str_arg(args, "subject", required=True)
        body = _str_arg(args, "body", required=True)
        self._create_outgoing(recipient, subject, body)
        return "Email sent successfully."

    def _create_outgoing(self, recipient, subject, body):
        state = self._current()
        email_id = _next_id(state, "emails")
        record = {
            "email_id": email_id,
            "inbox/outbox": "outbox",
            "subject": subject,
            "sender/recipient": recipient,
            "sent_datetime": self._next_sent_datetime(),
            "body": body,
        }
        _add_record(state, "emails", record)
        return email_id

    # -- project management ------------------------------------------------

    def _t_project_create_task(self, args):
        _only(args, {"task_name", "assigned_to_email", "list_name", "due_date", "board"})
        name = _str_arg(args, "task_name", required=True)
        assigned = _str_arg(args, "assigned_to_email", required=True)
        list_name = _enum(_str_arg(args, "list_name", required=True), LISTS, "list_name")
        due = _parse_date(_str_arg(args, "due_date", required=True), "due_date").isoformat()
        board = _enum(_str_arg(args, "board", required=True), BOARDS, "board")
        state = self._current()
        task_id = _next_id(state, "project_tasks")
        record = {
            "task_id": task_id,
            "task_name": name,
            "assigned_to_email": assigned,
            "list_name": list_name,
            "due_date": due,
            "board": board,
        }
        _add_record(state, "project_tasks", record)
        return task_id

    def _t_project_delete_task(self, args):
        _only(args, {"task_id"})
        task_id = _str_arg(args, "task_id", required=True)
        if not _remove_record(self._current(), "project_tasks", task_id):
            raise ToolError("task '%s' not found" % task_id)
        return "Task deleted successfully."

    def _t_project_get_task_information_by_id(self, args):
        _only(args, {"task_id", "field"})
        task_id = _str_arg(args, "task_id", required=True)
        field = _str_arg(args, "field")
        found = _find_record(self._current(), "project_tasks", task_id)
        if found is None:
            raise ToolError("task '%s' not found" % task_id)
        record = found[1]
        if field is None:
            return copy.deepcopy(record)
        if field not in TASK_FIELDS:
            raise ToolError("invalid field '%s'" % field)
        return {field: copy.deepcopy(record.get(field))}

    def _t_project_search_tasks(self, args):
        _only(args, {"task_name", "assigned_to_email", "list_name", "due_date", "board"})
        name = _str_arg(args, "task_name")
        assigned = _str_arg(args, "assigned_to_email")
        due = _str_arg(args, "due_date")
        if due:
            _parse_date(due, "due_date")
        list_name = None
        if args.get("list_name") is not None:
            list_name = _enum(_str_arg(args, "list_name"), LISTS, "list_name")
        board = None
        if args.get("board") is not None:
            board = _enum(_str_arg(args, "board"), BOARDS, "board")

        matches = []
        for record in _table_records(self._current(), "project_tasks").values():
            if name and name.lower() not in str(record.get("task_name", "")).lower():
                continue
            if assigned and not _email_matches(record.get("assigned_to_email"), assigned):
                continue
            if list_name and record.get("list_name") != list_name:
                continue
            if due and record.get("due_date") != due:
                continue
            if board and record.get("board") != board:
                continue
            matches.append(record)
        matches.sort(key=lambda r: str(r.get("task_id", "")))
        return [copy.deepcopy(record) for record in matches[:200]]

    def _t_project_update_task(self, args):
        _only(args, {"task_id", "field", "new_value"})
        task_id = _str_arg(args, "task_id", required=True)
        field = _str_arg(args, "field", required=True)
        value = _str_arg(args, "new_value", required=True)
        if field not in TASK_FIELDS:
            raise ToolError("invalid field '%s'" % field)
        if field == "task_id":
            raise ToolError("field 'task_id' cannot be updated")
        found = _find_record(self._current(), "project_tasks", task_id)
        if found is None:
            raise ToolError("task '%s' not found" % task_id)
        record = found[1]
        if field == "list_name":
            record[field] = _enum(value, LISTS, "list_name")
        elif field == "board":
            record[field] = _enum(value, BOARDS, "board")
        elif field == "due_date":
            record[field] = _parse_date(value, field).isoformat()
        else:
            record[field] = value
        return "Task updated successfully."

    # -- analytics ---------------------------------------------------------

    def _range_rows(self, args):
        time_min = _str_arg(args, "time_min")
        time_max = _str_arg(args, "time_max")
        rows = self._analytics_rows()
        min_day = min(r["date_of_visit"] for r in rows)
        max_day = max(r["date_of_visit"] for r in rows)
        low = _parse_date(time_min, "time_min").isoformat() if time_min else min_day
        high = _parse_date(time_max, "time_max").isoformat() if time_max else max_day
        if low > high:
            raise ToolError("time_min must not be after time_max")
        selected = [r for r in rows if low <= r["date_of_visit"] <= high]
        return low, high, selected

    @staticmethod
    def _day_keys(low, high):
        start = datetime.strptime(low, "%Y-%m-%d").date()
        end = datetime.strptime(high, "%Y-%m-%d").date()
        keys = []
        cursor = start
        while cursor <= end:
            keys.append(cursor.isoformat())
            cursor += timedelta(days=1)
        return keys

    def _t_analytics_create_plot(self, args):
        _only(args, {"time_min", "time_max", "value_to_plot", "plot_type"})
        time_min = _str_arg(args, "time_min")
        time_max = _str_arg(args, "time_max")
        value = _str_arg(args, "value_to_plot", default="total_visits")
        plot_type = _str_arg(args, "plot_type", default="line")
        if value not in PLOT_VALUES:
            raise ToolError("invalid value_to_plot '%s'" % value)
        if plot_type not in PLOT_TYPES:
            raise ToolError("invalid plot_type '%s'" % plot_type)
        rows = self._analytics_rows()
        low = _parse_date(time_min, "time_min").isoformat() if time_min else min(r["date_of_visit"] for r in rows)
        high = _parse_date(time_max, "time_max").isoformat() if time_max else max(r["date_of_visit"] for r in rows)
        if low > high:
            raise ToolError("time_min must not be after time_max")
        path = "plots/%s_%s_%s_%s.png" % (low, high, value, plot_type)
        state = self._current()
        plots = state.setdefault("plots_data", {"columns": ["file_path"], "file_paths": []})
        plots.setdefault("file_paths", []).append(path)
        return path

    def _t_analytics_engaged_users_count(self, args):
        _only(args, {"time_min", "time_max"})
        low, high, rows = self._range_rows(args)
        counts = {key: 0 for key in self._day_keys(low, high)}
        for row in rows:
            if str(row.get("user_engaged", "")).lower() == "true":
                counts[row["date_of_visit"]] += 1
        return counts

    def _t_analytics_get_average_session_duration(self, args):
        _only(args, {"time_min", "time_max"})
        low, high, rows = self._range_rows(args)
        buckets = {key: [] for key in self._day_keys(low, high)}
        for row in rows:
            buckets[row["date_of_visit"]].append(float(row["session_duration_seconds"]))
        return {
            key: (round(sum(values) / len(values), 4) if values else 0.0)
            for key, values in buckets.items()
        }

    def _t_analytics_get_visitor_information_by_id(self, args):
        _only(args, {"visitor_id"})
        visitor_id = _str_arg(args, "visitor_id", required=True)
        for row in self._analytics_rows():
            if row["visitor_id"] == visitor_id:
                return copy.deepcopy(row)
        raise ToolError("visitor '%s' not found" % visitor_id)

    def _t_analytics_total_visits_count(self, args):
        _only(args, {"time_min", "time_max"})
        low, high, rows = self._range_rows(args)
        counts = {key: 0 for key in self._day_keys(low, high)}
        for row in rows:
            counts[row["date_of_visit"]] += 1
        return counts

    def _t_analytics_traffic_source_count(self, args):
        _only(args, {"time_min", "time_max", "traffic_source"})
        source = _enum(_str_arg(args, "traffic_source", required=True), SOURCES, "traffic_source")
        low, high, rows = self._range_rows(args)
        counts = {key: 0 for key in self._day_keys(low, high)}
        for row in rows:
            if row["traffic_source"] == source:
                counts[row["date_of_visit"]] += 1
        return counts


def _directory_people(state):
    emails = set()
    for table in ("emails", "calendar_events", "crm_data", "project_tasks"):
        for record in _table_records(state, table).values():
            for key in ("sender/recipient", "participant_email", "assigned_to_email"):
                value = record.get(key)
                if isinstance(value, str) and value.lower().endswith("@atlas.com"):
                    emails.add(value.lower())
    people = []
    for email in sorted(emails):
        local = email.split("@")[0]
        parts = [part for part in local.split(".") if part]
        first = parts[0].capitalize() if parts else local
        full = " ".join(part.capitalize() for part in parts)
        people.append({"email": email, "first": first, "full_name": full})
    return people


TOOL_HANDLERS = {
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
    "project_management.create_task": Env._t_project_create_task,
    "project_management.delete_task": Env._t_project_delete_task,
    "project_management.get_task_information_by_id": Env._t_project_get_task_information_by_id,
    "project_management.search_tasks": Env._t_project_search_tasks,
    "project_management.update_task": Env._t_project_update_task,
}
