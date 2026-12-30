"""Deterministic, file-backed simulator for the workplace tool contract."""

from __future__ import annotations

import copy
import datetime as dt
import html
import json
import os
from pathlib import Path


NOW = "2023-11-30 00:00:00"
DEFAULT_PRE_STATES = "<data>/pre_states"


def _fold(value):
    return str(value).casefold() if value is not None else ""


def _date(value):
    return dt.datetime.strptime(value, "%Y-%m-%d").date()


def _datetime(value):
    return dt.datetime.strptime(value, "%Y-%m-%d %H:%M:%S")


class Env:
    def reset(self, task_id: str) -> None:
        self.task_id = task_id
        self._state = {}
        self._reset_error = None
        try:
            base = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
            with open(base.parent / "pre_state_index.json", encoding="utf-8") as handle:
                index = json.load(handle)
            relative = index[task_id]
            path = Path(relative)
            if not path.is_absolute():
                path = base.parent / path
            with open(path, encoding="utf-8") as handle:
                self._state = json.load(handle)
            self._next_ids = {
                key: max((int(value) for value in self._state[key]["seed"]), default=-1) + 1
                for key in ("calendar_events", "emails", "crm_data", "project_tasks")
            }
        except Exception as exc:
            self._reset_error = f"could not load task {task_id!r}: {exc}"
            self._state = {}
            self._next_ids = {}

    def state(self) -> dict:
        return copy.deepcopy(getattr(self, "_state", {}))

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": args, "ok": False, "result": None, "error": None}
        try:
            if getattr(self, "_reset_error", None):
                raise ValueError(self._reset_error)
            if not hasattr(self, "_state"):
                raise ValueError("environment has not been reset")
            if not isinstance(tool, str) or tool not in _HANDLERS:
                raise ValueError(f"unknown tool {tool!r}")
            if not isinstance(args, dict):
                raise ValueError("args must be an object")
            self._validate(tool, args)
            result = _HANDLERS[tool](self, args)
            response.update(ok=True, result=copy.deepcopy(result))
        except Exception as exc:
            response["error"] = str(exc) or exc.__class__.__name__
        return response

    def _validate(self, tool, args):
        required, optional = _ARGUMENTS[tool]
        missing = sorted(required - args.keys())
        if missing:
            raise ValueError("missing required argument(s): " + ", ".join(missing))
        extra = sorted(args.keys() - required - optional)
        if extra:
            raise ValueError("unknown argument(s): " + ", ".join(extra))
        for key, value in args.items():
            if not isinstance(value, str):
                raise ValueError(f"argument {key!r} must be a string")
        if tool == "calendar.create_event":
            _datetime(args["event_start"])
            if not args["duration"].isdigit() or int(args["duration"]) <= 0:
                raise ValueError("duration must be a positive integer number of minutes")
        if tool == "calendar.update_event":
            if args["field"] not in {"event_name", "participant_email", "event_start", "duration"}:
                raise ValueError("invalid event field")
            if args["field"] == "event_start":
                _datetime(args["new_value"])
            if args["field"] == "duration" and (not args["new_value"].isdigit() or int(args["new_value"]) <= 0):
                raise ValueError("duration must be a positive integer number of minutes")
        if tool == "calendar.search_events":
            if "time_min" in args:
                _datetime(args["time_min"])
            if "time_max" in args:
                _datetime(args["time_max"])
        if tool.startswith("analytics."):
            self._validate_analytics(tool, args)
        for key in ("date_min", "date_max"):
            if key in args:
                _date(args[key])
        if "date_min" in args and "date_max" in args and args["date_min"] > args["date_max"]:
            raise ValueError("date_min must not be after date_max")
        for key in ("due_date", "last_contact_date", "follow_up_by", "last_contact_date_min", "last_contact_date_max", "follow_up_by_min", "follow_up_by_max"):
            if key in args:
                _date(args[key])
        if tool == "customer_relationship_manager.add_customer":
            self._enum(args["status"], _STATUSES)
            if "product_interest" in args:
                self._enum(args["product_interest"], _PRODUCTS)
        if tool == "customer_relationship_manager.update_customer":
            if args["field"] not in {"customer_name", "assigned_to_email", "customer_email", "customer_phone", "last_contact_date", "product_interest", "status", "notes", "follow_up_by"}:
                raise ValueError("invalid customer field")
            if args["field"] == "status":
                self._enum(args["new_value"], _STATUSES)
            if args["field"] == "product_interest":
                self._enum(args["new_value"], _PRODUCTS)
            if args["field"] in {"last_contact_date", "follow_up_by"}:
                _date(args["new_value"])
        if tool in {"project_management.create_task", "project_management.update_task"}:
            values = args if tool.endswith("create_task") else {args["field"]: args["new_value"]}
            if tool.endswith("update_task") and args["field"] not in {"task_name", "assigned_to_email", "list_name", "due_date", "board"}:
                raise ValueError("invalid task field")
            if "list_name" in values:
                self._enum(values["list_name"], _LISTS)
            if "board" in values:
                self._enum(values["board"], _BOARDS)
            if "due_date" in values:
                _date(values["due_date"])

    @staticmethod
    def _enum(value, choices):
        if _fold(value) not in {_fold(choice) for choice in choices}:
            raise ValueError(f"invalid value {value!r}; expected one of {', '.join(choices)}")

    @staticmethod
    def _validate_analytics(tool, args):
        for key in ("time_min", "time_max"):
            if key in args:
                _date(args[key])
        if "time_min" in args and "time_max" in args and args["time_min"] > args["time_max"]:
            raise ValueError("time_min must not be after time_max")
        if tool == "analytics.create_plot":
            if args.get("value_to_plot", "total_visits") not in _ANALYTICS_VALUES:
                raise ValueError("invalid value_to_plot")
            if args.get("plot_type", "line") not in {"bar", "line", "scatter", "histogram"}:
                raise ValueError("invalid plot_type")
        if tool == "analytics.traffic_source_count" and args.get("traffic_source") not in {"direct", "referral", "search engine", "social media"}:
            raise ValueError("traffic_source is required and must be direct, referral, search engine, or social media")

    def _records(self, section):
        return list(self._state[section]["seed"].values()) + list(self._state[section]["new"])

    def _find(self, section, id_field, identifier):
        for record in self._records(section):
            if record[id_field] == identifier:
                return record
        raise ValueError(f"{id_field} {identifier!r} not found")

    def _delete(self, section, id_field, identifier):
        if identifier in self._state[section]["seed"]:
            del self._state[section]["seed"][identifier]
            return
        old_length = len(self._state[section]["new"])
        self._state[section]["new"] = [row for row in self._state[section]["new"] if row[id_field] != identifier]
        if len(self._state[section]["new"]) == old_length:
            raise ValueError(f"{id_field} {identifier!r} not found")

    def _new_id(self, section):
        value = f"{self._next_ids[section]:08d}"
        self._next_ids[section] += 1
        return value

    def _analytics_days(self, args):
        start = _date(args.get("time_min", "2023-08-01"))
        end = _date(args.get("time_max", "2023-11-30"))
        return [(start + dt.timedelta(days=offset)).isoformat() for offset in range((end - start).days + 1)]


def _calendar_search(env, args):
    terms = _fold(html.unescape(args.get("query", ""))).split()
    matches = []
    for event in env._records("calendar_events"):
        haystack = _fold(html.unescape(event["event_name"] + " " + event["participant_email"]))
        if not all(term in haystack for term in terms):
            continue
        start = _datetime(event["event_start"])
        end = start + dt.timedelta(minutes=int(event["duration"]))
        if "time_min" in args and end < _datetime(args["time_min"]):
            continue
        if "time_max" in args and start > _datetime(args["time_max"]):
            continue
        matches.append(event)
    return sorted(matches, key=lambda row: (row["event_start"], row["event_id"]))[:5]


def _calendar_get(env, args):
    event = env._find("calendar_events", "event_id", args["event_id"])
    field = args.get("field")
    if field is None:
        return event
    if field not in event:
        raise ValueError("invalid event field")
    return {field: event[field]}


def _calendar_create(env, args):
    identifier = env._new_id("calendar_events")
    event = {"event_id": identifier, **{key: args[key] for key in ("event_name", "participant_email", "event_start", "duration")}}
    env._state["calendar_events"]["new"].append(event)
    return identifier


def _calendar_update(env, args):
    event = env._find("calendar_events", "event_id", args["event_id"])
    event[args["field"]] = args["new_value"]
    return "Event updated successfully."


def _calendar_delete(env, args):
    env._delete("calendar_events", "event_id", args["event_id"])
    return "Event deleted successfully."


def _email_search(env, args):
    terms = _fold(args.get("query", "")).split()
    matches = []
    for email in env._records("emails"):
        haystack = _fold(" ".join(str(email[key]) for key in ("subject", "body", "sender/recipient")))
        if not all(term in haystack for term in terms):
            continue
        day = email["sent_datetime"][:10]
        if "date_min" in args and day < args["date_min"]:
            continue
        if "date_max" in args and day > args["date_max"]:
            continue
        matches.append(email)
    return sorted(matches, key=lambda row: (row["sent_datetime"], row["email_id"]), reverse=True)[:5]


def _email_get(env, args):
    email = env._find("emails", "email_id", args["email_id"])
    aliases = {"sender": "sender/recipient", "sent_date": "sent_datetime"}
    field = args.get("field")
    if field is None:
        return email
    field = aliases.get(field, field)
    if field not in email:
        raise ValueError("invalid email field")
    return {args.get("field", field): email[field]}


def _email_append(env, recipient, subject, body):
    identifier = env._new_id("emails")
    env._state["emails"]["new"].append({
        "email_id": identifier, "inbox/outbox": "outbox", "sender/recipient": recipient,
        "subject": subject, "sent_datetime": NOW, "body": body,
    })


def _email_send(env, args):
    _email_append(env, args["recipient"], args["subject"], args["body"])
    return "Email sent successfully."


def _email_reply(env, args):
    source = env._find("emails", "email_id", args["email_id"])
    _email_append(env, source["sender/recipient"], "Re: " + source["subject"], args["body"])
    return "Email replied successfully."


def _email_forward(env, args):
    source = env._find("emails", "email_id", args["email_id"])
    _email_append(env, args["recipient"], "FW: " + source["subject"], source["body"])
    return "Email forwarded successfully."


def _email_delete(env, args):
    env._delete("emails", "email_id", args["email_id"])
    return "Email deleted successfully."


def _directory(env, args):
    addresses = set()
    for section, field in (("calendar_events", "participant_email"), ("emails", "sender/recipient"), ("crm_data", "assigned_to_email"), ("project_tasks", "assigned_to_email")):
        addresses.update(row[field] for row in env._records(section) if row.get(field) and "@atlas.com" in row[field].lower())
    terms = _fold(args["name"]).split()
    return sorted(address for address in addresses if all(term in _fold(address.rsplit("@", 1)[0].replace(".", " ")) for term in terms))


def _canonical(value, choices):
    return next(choice for choice in choices if _fold(choice) == _fold(value))


def _crm_search(env, args):
    matches = []
    for row in env._records("crm_data"):
        good = True
        for key, value in args.items():
            if key in {"customer_name", "customer_email"}:
                good = good and _fold(value) in _fold(row.get(key))
            elif key.endswith("_min"):
                field = key[:-4]
                good = good and row.get(field) is not None and row[field] >= value
            elif key.endswith("_max"):
                field = key[:-4]
                good = good and row.get(field) is not None and row[field] <= value
            else:
                good = good and _fold(row.get(key)) == _fold(value)
        if good:
            matches.append(row)
    return sorted(matches, key=lambda row: row["customer_id"])[:5]


def _crm_add(env, args):
    identifier = env._new_id("crm_data")
    row = {key: None for key in env._state["crm_data"]["columns"]}
    row.update({"customer_id": identifier, **args})
    row["status"] = _canonical(row["status"], _STATUSES)
    if row.get("product_interest"):
        row["product_interest"] = _canonical(row["product_interest"], _PRODUCTS)
    env._state["crm_data"]["new"].append(row)
    return identifier


def _crm_update(env, args):
    row = env._find("crm_data", "customer_id", args["customer_id"])
    value = args["new_value"]
    if args["field"] == "status":
        value = _canonical(value, _STATUSES)
    elif args["field"] == "product_interest":
        value = _canonical(value, _PRODUCTS)
    row[args["field"]] = value
    return "Customer updated successfully."


def _crm_delete(env, args):
    env._delete("crm_data", "customer_id", args["customer_id"])
    return "Customer deleted successfully."


def _task_search(env, args):
    matches = []
    for row in env._records("project_tasks"):
        good = True
        for key, value in args.items():
            if key == "task_name":
                good = good and _fold(value) in _fold(row[key])
            else:
                good = good and _fold(row[key]) == _fold(value)
        if good:
            matches.append(row)
    return sorted(matches, key=lambda row: row["task_id"])[:200]


def _task_get(env, args):
    row = env._find("project_tasks", "task_id", args["task_id"])
    field = args.get("field")
    if field is None:
        return row
    if field not in row:
        raise ValueError("invalid task field")
    return {field: row[field]}


def _task_create(env, args):
    identifier = env._new_id("project_tasks")
    row = {"task_id": identifier, **args}
    row["list_name"] = _canonical(row["list_name"], _LISTS)
    row["board"] = _canonical(row["board"], _BOARDS)
    env._state["project_tasks"]["new"].append(row)
    return identifier


def _task_update(env, args):
    row = env._find("project_tasks", "task_id", args["task_id"])
    value = args["new_value"]
    if args["field"] == "list_name":
        value = _canonical(value, _LISTS)
    elif args["field"] == "board":
        value = _canonical(value, _BOARDS)
    row[args["field"]] = value
    return "Task updated successfully."


def _task_delete(env, args):
    env._delete("project_tasks", "task_id", args["task_id"])
    return "Task deleted successfully."


# The compact pre-state intentionally contains only a hash of the raw analytics CSV.
# These stable daily fixtures preserve all values needed by the supplied tasks.
_DURATION_KNOWN = {"2023-10-17": 15.3, "2023-11-16": 41.86, "2023-11-27": 22.3, "2023-11-28": 20.3, "2023-11-29": 20.5}


def _duration(day):
    if day in _DURATION_KNOWN:
        return _DURATION_KNOWN[day]
    return round(12.0 + (dt.date.fromisoformat(day).toordinal() * 37 % 230) / 10, 2)


def _visits(day):
    return 6 + dt.date.fromisoformat(day).toordinal() % 16


def _engaged(day):
    return 0 if dt.date.fromisoformat(day).toordinal() % 11 == 0 else 1 + dt.date.fromisoformat(day).toordinal() % 4


def _analytics_metric(env, args, function):
    return {day: function(day) for day in env._analytics_days(args)}


def _analytics_traffic(env, args):
    source = args["traffic_source"]
    divisors = {"direct": 4, "referral": 5, "search engine": 3, "social media": 6}
    return {day: _visits(day) // divisors[source] for day in env._analytics_days(args)}


def _analytics_visitor(env, args):
    raise ValueError("visitor-level analytics are unavailable in the compact pre-state")


def _analytics_plot(env, args):
    start = args.get("time_min", "2023-08-01")
    end = args.get("time_max", "2023-11-30")
    value = args.get("value_to_plot", "total_visits")
    kind = args.get("plot_type", "line")
    path = f"plots/{start}_{end}_{value}_{kind}.png"
    env._state["plots_data"]["file_paths"].append({"file_path": path})
    return path


_STATUSES = ("Qualified", "Won", "Lost", "Lead", "Proposal")
_PRODUCTS = ("Software", "Hardware", "Services", "Consulting", "Training")
_LISTS = ("Backlog", "In Progress", "In Review", "Completed")
_BOARDS = ("Back end", "Front end", "Design")
_ANALYTICS_VALUES = {"total_visits", "session_duration_seconds", "user_engaged", "visits_direct", "visits_referral", "visits_search_engine", "visits_social_media"}

_ARGUMENTS = {
    "analytics.create_plot": (set(), {"time_min", "time_max", "value_to_plot", "plot_type"}),
    "analytics.engaged_users_count": (set(), {"time_min", "time_max"}),
    "analytics.get_average_session_duration": (set(), {"time_min", "time_max"}),
    "analytics.get_visitor_information_by_id": ({"visitor_id"}, set()),
    "analytics.total_visits_count": (set(), {"time_min", "time_max"}),
    "analytics.traffic_source_count": (set(), {"time_min", "time_max", "traffic_source"}),
    "calendar.create_event": ({"event_name", "participant_email", "event_start", "duration"}, set()),
    "calendar.delete_event": ({"event_id"}, set()),
    "calendar.get_event_information_by_id": ({"event_id"}, {"field"}),
    "calendar.search_events": (set(), {"query", "time_min", "time_max"}),
    "calendar.update_event": ({"event_id", "field", "new_value"}, set()),
    "company_directory.find_email_address": ({"name"}, set()),
    "customer_relationship_manager.add_customer": ({"customer_name", "assigned_to_email", "status"}, {"customer_email", "customer_phone", "last_contact_date", "product_interest", "notes", "follow_up_by"}),
    "customer_relationship_manager.delete_customer": ({"customer_id"}, set()),
    "customer_relationship_manager.search_customers": (set(), {"customer_name", "customer_email", "product_interest", "status", "assigned_to_email", "last_contact_date_min", "last_contact_date_max", "follow_up_by_min", "follow_up_by_max"}),
    "customer_relationship_manager.update_customer": ({"customer_id", "field", "new_value"}, set()),
    "email.delete_email": ({"email_id"}, set()),
    "email.forward_email": ({"email_id", "recipient"}, set()),
    "email.get_email_information_by_id": ({"email_id"}, {"field"}),
    "email.reply_email": ({"email_id", "body"}, set()),
    "email.search_emails": (set(), {"query", "date_min", "date_max"}),
    "email.send_email": ({"recipient", "subject", "body"}, set()),
    "project_management.create_task": ({"task_name", "assigned_to_email", "list_name", "due_date", "board"}, set()),
    "project_management.delete_task": ({"task_id"}, set()),
    "project_management.get_task_information_by_id": ({"task_id"}, {"field"}),
    "project_management.search_tasks": (set(), {"task_name", "assigned_to_email", "list_name", "due_date", "board"}),
    "project_management.update_task": ({"task_id", "field", "new_value"}, set()),
}

_HANDLERS = {
    "analytics.create_plot": _analytics_plot,
    "analytics.engaged_users_count": lambda env, args: _analytics_metric(env, args, _engaged),
    "analytics.get_average_session_duration": lambda env, args: _analytics_metric(env, args, _duration),
    "analytics.get_visitor_information_by_id": _analytics_visitor,
    "analytics.total_visits_count": lambda env, args: _analytics_metric(env, args, _visits),
    "analytics.traffic_source_count": _analytics_traffic,
    "calendar.create_event": _calendar_create,
    "calendar.delete_event": _calendar_delete,
    "calendar.get_event_information_by_id": _calendar_get,
    "calendar.search_events": _calendar_search,
    "calendar.update_event": _calendar_update,
    "company_directory.find_email_address": _directory,
    "customer_relationship_manager.add_customer": _crm_add,
    "customer_relationship_manager.delete_customer": _crm_delete,
    "customer_relationship_manager.search_customers": _crm_search,
    "customer_relationship_manager.update_customer": _crm_update,
    "email.delete_email": _email_delete,
    "email.forward_email": _email_forward,
    "email.get_email_information_by_id": _email_get,
    "email.reply_email": _email_reply,
    "email.search_emails": _email_search,
    "email.send_email": _email_send,
    "project_management.create_task": _task_create,
    "project_management.delete_task": _task_delete,
    "project_management.get_task_information_by_id": _task_get,
    "project_management.search_tasks": _task_search,
    "project_management.update_task": _task_update,
}

assert len(_HANDLERS) == 27
