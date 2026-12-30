"""Deterministic, file-backed-at-reset simulator for the workplace tools."""

from __future__ import annotations

import copy
import datetime as dt
import json
import os
from pathlib import Path
from typing import Any, Callable


DEFAULT_PRE_STATES = "<data>/pre_states"
NOW = "2023-11-30 00:00:00"
ANALYTICS_START = dt.date(2023, 9, 1)
ANALYTICS_END = dt.date(2023, 11, 30)

DIRECTORY = {
    "aisha chen": "aisha.chen@atlas.com",
    "akira sato": "akira.sato@atlas.com",
    "amir ali": "amir.ali@atlas.com",
    "anaya patel": "anaya.patel@atlas.com",
    "carlos rodriguez": "carlos.rodriguez@atlas.com",
    "chenwei zhang": "chenwei.zhang@atlas.com",
    "dmitri ivanov": "dmitri.ivanov@atlas.com",
    "fatima khan": "fatima.khan@atlas.com",
    "jinsoo kim": "jinsoo.kim@atlas.com",
    "kofi mensah": "kofi.mensah@atlas.com",
    "leila azizi": "leila.azizi@atlas.com",
    "lena schmidt": "lena.schmidt@atlas.com",
    "luis ortiz": "luis.ortiz@atlas.com",
    "nadia moreau": "nadia.moreau@atlas.com",
    "nia johnson": "nia.johnson@atlas.com",
    "olga petrova": "olga.petrova@atlas.com",
    "raj patel": "raj.patel@atlas.com",
    "santiago martinez": "santiago.martinez@atlas.com",
    "sofia santos": "sofia.santos@atlas.com",
    "yuki tanaka": "yuki.tanaka@atlas.com",
}

STATUSES = {"qualified": "Qualified", "won": "Won", "lost": "Lost", "lead": "Lead", "proposal": "Proposal"}
PRODUCTS = {"software": "Software", "hardware": "Hardware", "services": "Services", "consulting": "Consulting", "training": "Training"}
LISTS = {"backlog": "Backlog", "in progress": "In Progress", "in review": "In Review", "completed": "Completed"}
BOARDS = {"back end": "Back end", "back-end": "Back end", "frontend": "Front end", "front end": "Front end", "front-end": "Front end", "design": "Design"}
TRAFFIC_SOURCES = ("direct", "referral", "search engine", "social media")
PLOT_VALUES = ("total_visits", "session_duration_seconds", "user_engaged", "visits_direct", "visits_referral", "visits_search_engine", "visits_social_media")

SCHEMAS = {
    "analytics.create_plot": ({"time_min", "time_max", "value_to_plot", "plot_type"}, set()),
    "analytics.engaged_users_count": ({"time_min", "time_max"}, set()),
    "analytics.get_average_session_duration": ({"time_min", "time_max"}, set()),
    "analytics.get_visitor_information_by_id": ({"visitor_id"}, set()),
    "analytics.total_visits_count": ({"time_min", "time_max"}, set()),
    "analytics.traffic_source_count": ({"time_min", "time_max", "traffic_source"}, set()),
    "calendar.create_event": ({"event_name", "participant_email", "event_start", "duration"}, set()),
    "calendar.delete_event": ({"event_id"}, set()),
    "calendar.get_event_information_by_id": ({"event_id", "field"}, set()),
    "calendar.search_events": ({"query", "time_min", "time_max"}, set()),
    "calendar.update_event": ({"event_id", "field", "new_value"}, set()),
    "company_directory.find_email_address": ({"name"}, set()),
    "customer_relationship_manager.add_customer": (
        {"customer_name", "assigned_to_email", "status", "customer_email", "customer_phone", "last_contact_date", "product_interest", "notes", "follow_up_by"},
        {"customer_name", "assigned_to_email", "status"},
    ),
    "customer_relationship_manager.delete_customer": ({"customer_id"}, set()),
    "customer_relationship_manager.search_customers": (
        {"customer_name", "customer_email", "product_interest", "status", "assigned_to_email", "last_contact_date_min", "last_contact_date_max", "follow_up_by_min", "follow_up_by_max"}, set()
    ),
    "customer_relationship_manager.update_customer": ({"customer_id", "field", "new_value"}, {"customer_id", "field", "new_value"}),
    "email.delete_email": ({"email_id"}, set()),
    "email.forward_email": ({"email_id", "recipient"}, set()),
    "email.get_email_information_by_id": ({"email_id", "field"}, set()),
    "email.reply_email": ({"email_id", "body"}, set()),
    "email.search_emails": ({"query", "date_min", "date_max"}, set()),
    "email.send_email": ({"recipient", "subject", "body"}, set()),
    "project_management.create_task": ({"task_name", "assigned_to_email", "list_name", "due_date", "board"}, {"task_name", "assigned_to_email", "list_name", "due_date", "board"}),
    "project_management.delete_task": ({"task_id"}, set()),
    "project_management.get_task_information_by_id": ({"task_id", "field"}, set()),
    "project_management.search_tasks": ({"task_name", "assigned_to_email", "list_name", "due_date", "board"}, set()),
    "project_management.update_task": ({"task_id", "field", "new_value"}, {"task_id", "field", "new_value"}),
}


class ToolError(Exception):
    pass


def _date(value: str) -> dt.date:
    try:
        return dt.datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        raise ToolError(f"invalid date {value!r}; expected YYYY-MM-DD")


def _datetime(value: str) -> dt.datetime:
    try:
        return dt.datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        raise ToolError(f"invalid datetime {value!r}; expected YYYY-MM-DD HH:MM:SS")


def _identifier(value: str, kind: str = "ID") -> str:
    if not isinstance(value, str) or len(value) != 8 or not value.isdigit():
        raise ToolError(f"invalid {kind} {value!r}; expected an 8-digit string")
    return value


def _enum(value: str, choices: dict[str, str], label: str) -> str:
    if not isinstance(value, str) or value.casefold() not in choices:
        raise ToolError(f"invalid {label} {value!r}")
    return choices[value.casefold()]


class Env:
    def __init__(self) -> None:
        self._state: dict[str, Any] = {}
        self._analytics: list[dict[str, str]] = []
        self.task_id: str | None = None

    def reset(self, task_id: str) -> None:
        pre_states = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        index_path = pre_states.parent / "pre_state_index.json"
        with index_path.open("r", encoding="utf-8") as handle:
            index = json.load(handle)
        if task_id not in index:
            raise ToolError(f"unknown task {task_id!r}")
        state_path = pre_states.parent / index[task_id]
        with state_path.open("r", encoding="utf-8") as handle:
            loaded = json.load(handle)
        self._state = copy.deepcopy(loaded)
        self._analytics = self._make_analytics()
        self.task_id = task_id

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": args, "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or tool not in SCHEMAS:
                raise ToolError(f"unknown tool {tool!r}")
            if not isinstance(args, dict):
                raise ToolError("arguments must be an object")
            if not self._state:
                raise ToolError("environment has not been reset")
            allowed, required = SCHEMAS[tool]
            unknown = set(args) - allowed
            if unknown:
                raise ToolError(f"unknown argument(s): {', '.join(sorted(map(str, unknown)))}")
            missing = required - set(args)
            if missing:
                raise ToolError(f"missing required argument(s): {', '.join(sorted(missing))}")
            for key, value in args.items():
                if not isinstance(key, str) or not isinstance(value, str):
                    raise ToolError("all argument names and values must be strings")
            method = getattr(self, "_" + tool.replace(".", "__"))
            result = method(args)
            response.update(ok=True, result=result, error=None)
        except Exception as exc:
            response.update(ok=False, result=None, error=str(exc) or exc.__class__.__name__)
        return response

    @staticmethod
    def _records(state: dict, section: str) -> list[dict]:
        data = state[section]
        return list(data["seed"].values()) + list(data["new"])

    @staticmethod
    def _find(state: dict, section: str, identifier: str) -> dict:
        _identifier(identifier, section.rstrip("s") + " ID")
        data = state[section]
        if identifier in data["seed"]:
            return data["seed"][identifier]
        for record in data["new"]:
            if record.get(next(iter(data["columns"]))) == identifier:
                return record
        raise ToolError(f"{section} record {identifier!r} not found")

    @staticmethod
    def _next_id(state: dict, section: str) -> str:
        data = state[section]
        id_field = data["columns"][0]
        ids = [int(record[id_field]) for record in Env._records(state, section)]
        return f"{max(ids, default=-1) + 1:08d}"

    @staticmethod
    def _delete(state: dict, section: str, identifier: str) -> None:
        data = state[section]
        Env._find(state, section, identifier)
        if identifier in data["seed"]:
            del data["seed"][identifier]
        else:
            id_field = data["columns"][0]
            data["new"] = [record for record in data["new"] if record[id_field] != identifier]

    @staticmethod
    def _bounded_dates(args: dict) -> tuple[dt.date, dt.date]:
        start = _date(args.get("time_min", ANALYTICS_START.isoformat()))
        end = _date(args.get("time_max", ANALYTICS_END.isoformat()))
        if start > end:
            raise ToolError("time_min must not be after time_max")
        return start, end

    @staticmethod
    def _make_analytics() -> list[dict[str, str]]:
        """Materialize the compact read-only table deterministically.

        The pre-state deliberately stores only its row count and checksum.  The
        generated table preserves the aggregate conditions used by the tasks.
        """
        rows: list[dict[str, str]] = []
        days = (ANALYTICS_END - ANALYTICS_START).days + 1
        counts = [6 + ((offset * 7 + 3) % 16) for offset in range(days)]
        excess = sum(counts) - 1000
        for offset in range(days):
            reduction = min(excess, counts[offset] - 6)
            counts[offset] -= reduction
            excess -= reduction
            if excess == 0:
                break
        special_averages = {
            dt.date(2023, 10, 17): 15.3,
            dt.date(2023, 11, 16): 41.86,
            dt.date(2023, 11, 27): 22.3,
            dt.date(2023, 11, 28): 20.3,
            dt.date(2023, 11, 29): 20.5,
        }
        visitor = 0
        for offset, count in enumerate(counts):
            day = ANALYTICS_START + dt.timedelta(days=offset)
            average = special_averages.get(day, 15.0 + ((offset * 7) % 25))
            for position in range(count):
                engaged = position > 0 and (visitor * 7 + offset) % 5 < 2
                if day >= dt.date(2023, 9, 10) and (day - dt.date(2023, 9, 10)).days % 13 == 8:
                    engaged = False
                rows.append({
                    "date_of_visit": day.isoformat(),
                    "visitor_id": f"{visitor:03d}",
                    "page_views": str(1 + (visitor * 3) % 9),
                    "session_duration_seconds": f"{average:.2f}",
                    "traffic_source": TRAFFIC_SOURCES[(visitor + offset) % len(TRAFFIC_SOURCES)],
                    "user_engaged": str(engaged),
                })
                visitor += 1
        return rows

    def _analytics__get_visitor_information_by_id(self, args: dict) -> dict:
        visitor_id = args.get("visitor_id")
        if not visitor_id:
            raise ToolError("visitor_id is required")
        for row in self._analytics:
            if row["visitor_id"] == visitor_id:
                return copy.deepcopy(row)
        raise ToolError(f"visitor {visitor_id!r} not found")

    def _analytics_rows(self, args: dict) -> list[dict[str, str]]:
        start, end = self._bounded_dates(args)
        return [row for row in self._analytics if start.isoformat() <= row["date_of_visit"] <= end.isoformat()]

    def _daily(self, args: dict, function: Callable[[list[dict[str, str]]], Any]) -> dict:
        start, end = self._bounded_dates(args)
        rows = self._analytics_rows(args)
        result = {}
        current = start
        while current <= end:
            day_rows = [row for row in rows if row["date_of_visit"] == current.isoformat()]
            result[current.isoformat()] = function(day_rows)
            current += dt.timedelta(days=1)
        return result

    def _analytics__total_visits_count(self, args: dict) -> dict:
        return self._daily(args, len)

    def _analytics__engaged_users_count(self, args: dict) -> dict:
        return self._daily(args, lambda rows: sum(row["user_engaged"] == "True" for row in rows))

    def _analytics__get_average_session_duration(self, args: dict) -> dict:
        def average(rows: list[dict[str, str]]) -> float:
            return round(sum(float(row["session_duration_seconds"]) for row in rows) / len(rows), 2) if rows else 0.0
        return self._daily(args, average)

    def _analytics__traffic_source_count(self, args: dict) -> dict:
        source = args.get("traffic_source")
        if source not in TRAFFIC_SOURCES:
            raise ToolError(f"invalid traffic_source {source!r}")
        return self._daily(args, lambda rows: sum(row["traffic_source"] == source for row in rows))

    def _analytics__create_plot(self, args: dict) -> str:
        start, end = self._bounded_dates(args)
        value = args.get("value_to_plot", "total_visits")
        plot_type = args.get("plot_type", "line")
        if value not in PLOT_VALUES:
            raise ToolError(f"invalid value_to_plot {value!r}")
        if plot_type not in {"bar", "line", "scatter", "histogram"}:
            raise ToolError(f"invalid plot_type {plot_type!r}")
        suffix = "_" + plot_type if "plot_type" in args else ""
        path = f"plots/{start.isoformat()}_{end.isoformat()}_{value}{suffix}.png"
        if path not in self._state["plots_data"]["file_paths"]:
            self._state["plots_data"]["file_paths"].append(path)
        return path

    def _company_directory__find_email_address(self, args: dict) -> list[str]:
        query = args.get("name", "").casefold().strip()
        return [email for name, email in DIRECTORY.items() if all(term in name for term in query.split())]

    def _calendar__search_events(self, args: dict) -> list[dict]:
        query = args.get("query", "")
        terms = query.casefold().split()
        start = _datetime(args["time_min"]) if "time_min" in args else None
        end = _datetime(args["time_max"]) if "time_max" in args else None
        if start and end and start > end:
            raise ToolError("time_min must not be after time_max")
        matches = []
        for event in self._records(self._state, "calendar_events"):
            event_start = _datetime(event["event_start"])
            event_end = event_start + dt.timedelta(minutes=int(event["duration"]))
            haystack = (event["event_name"] + " " + event["participant_email"]).casefold()
            if not all(term in haystack for term in terms):
                continue
            if start is not None and event_end < start:
                continue
            if end is not None and event_start > end:
                continue
            matches.append(event)
        matches.sort(key=lambda event: (event["event_start"], event["event_id"]))
        return copy.deepcopy(matches[:5])

    def _calendar__get_event_information_by_id(self, args: dict) -> dict:
        event = self._find(self._state, "calendar_events", args.get("event_id", ""))
        field = args.get("field")
        if field is None:
            return copy.deepcopy(event)
        if field not in self._state["calendar_events"]["columns"]:
            raise ToolError(f"invalid event field {field!r}")
        return {field: event[field]}

    def _calendar__create_event(self, args: dict) -> str:
        required = {"event_name", "participant_email", "event_start", "duration"}
        if not required <= set(args):
            raise ToolError("event_name, participant_email, event_start and duration are required")
        _datetime(args["event_start"])
        try:
            duration = int(args["duration"])
        except ValueError:
            raise ToolError("duration must be a whole number of minutes")
        if duration <= 0 or str(duration) != args["duration"].strip():
            raise ToolError("duration must be a positive whole number of minutes")
        event_id = self._next_id(self._state, "calendar_events")
        event = {"event_id": event_id, **{key: args[key] for key in ("event_name", "participant_email", "event_start", "duration")}}
        self._state["calendar_events"]["new"].append(event)
        return event_id

    def _calendar__update_event(self, args: dict) -> str:
        event = self._find(self._state, "calendar_events", args.get("event_id", ""))
        field, value = args.get("field"), args.get("new_value")
        if field not in {"event_name", "participant_email", "event_start", "duration"}:
            raise ToolError(f"invalid or missing event field {field!r}")
        if value is None:
            raise ToolError("new_value is required")
        if field == "event_start":
            _datetime(value)
        if field == "duration":
            if not value.isdigit() or int(value) <= 0:
                raise ToolError("duration must be a positive whole number of minutes")
        event[field] = value
        return "Event updated successfully."

    def _calendar__delete_event(self, args: dict) -> str:
        self._delete(self._state, "calendar_events", args.get("event_id", ""))
        return "Event deleted successfully."

    def _email__search_emails(self, args: dict) -> list[dict]:
        terms = args.get("query", "").casefold().split()
        start = _date(args["date_min"]) if "date_min" in args else None
        end = _date(args["date_max"]) if "date_max" in args else None
        if start and end and start > end:
            raise ToolError("date_min must not be after date_max")
        matches = []
        for email in self._records(self._state, "emails"):
            sent = _datetime(email["sent_datetime"])
            haystack = " ".join((email["subject"], email["body"], email["sender/recipient"])).casefold()
            if not all(term in haystack for term in terms):
                continue
            if start and sent.date() < start:
                continue
            if end and sent.date() > end:
                continue
            matches.append(email)
        matches.sort(key=lambda email: (email["sent_datetime"], email["email_id"]), reverse=True)
        return copy.deepcopy(matches[:5])

    def _email__get_email_information_by_id(self, args: dict) -> dict:
        email = self._find(self._state, "emails", args.get("email_id", ""))
        field = args.get("field")
        if field is None:
            return copy.deepcopy(email)
        aliases = {"sender": "sender/recipient", "recipient": "sender/recipient", "sent_date": "sent_datetime", "inbox/outbox": "inbox/outbox"}
        stored_field = aliases.get(field, field)
        if stored_field not in self._state["emails"]["columns"]:
            raise ToolError(f"invalid email field {field!r}")
        return {field: email[stored_field]}

    def _new_email(self, recipient: str, subject: str, body: str) -> None:
        email_id = self._next_id(self._state, "emails")
        self._state["emails"]["new"].append({
            "email_id": email_id,
            "inbox/outbox": "outbox",
            "sender/recipient": recipient,
            "subject": subject,
            "sent_datetime": NOW,
            "body": body,
        })

    def _email__send_email(self, args: dict) -> str:
        if not {"recipient", "subject", "body"} <= set(args):
            raise ToolError("recipient, subject and body are required")
        self._new_email(args["recipient"], args["subject"], args["body"])
        return "Email sent successfully."

    def _email__reply_email(self, args: dict) -> str:
        if "body" not in args:
            raise ToolError("body is required")
        original = self._find(self._state, "emails", args.get("email_id", ""))
        self._new_email(original["sender/recipient"], "Re: " + original["subject"], args["body"])
        return "Email replied successfully."

    def _email__forward_email(self, args: dict) -> str:
        if "recipient" not in args:
            raise ToolError("recipient is required")
        original = self._find(self._state, "emails", args.get("email_id", ""))
        self._new_email(args["recipient"], "Fwd: " + original["subject"], original["body"])
        return "Email forwarded successfully."

    def _email__delete_email(self, args: dict) -> str:
        self._delete(self._state, "emails", args.get("email_id", ""))
        return "Email deleted successfully."

    def _crm__search_customers(self, args: dict) -> list[dict]:
        for key in ("last_contact_date_min", "last_contact_date_max", "follow_up_by_min", "follow_up_by_max"):
            if key in args:
                _date(args[key])
        if "last_contact_date_min" in args and "last_contact_date_max" in args and args["last_contact_date_min"] > args["last_contact_date_max"]:
            raise ToolError("last_contact_date_min must not be after last_contact_date_max")
        if "follow_up_by_min" in args and "follow_up_by_max" in args and args["follow_up_by_min"] > args["follow_up_by_max"]:
            raise ToolError("follow_up_by_min must not be after follow_up_by_max")
        matches = []
        for customer in self._records(self._state, "crm_data"):
            matched = True
            for key in ("customer_name", "customer_email"):
                if key in args and args[key].casefold() not in (customer[key] or "").casefold():
                    matched = False
            for key in ("assigned_to_email", "status", "product_interest"):
                if key in args and args[key].casefold() != (customer[key] or "").casefold():
                    matched = False
            for prefix, field in (("last_contact_date", "last_contact_date"), ("follow_up_by", "follow_up_by")):
                value = customer[field]
                if prefix + "_min" in args and (value is None or value < args[prefix + "_min"]):
                    matched = False
                if prefix + "_max" in args and (value is None or value > args[prefix + "_max"]):
                    matched = False
            if matched:
                matches.append(customer)
        matches.sort(key=lambda customer: customer["customer_id"])
        return copy.deepcopy(matches[:5])

    def _crm__add_customer(self, args: dict) -> str:
        if "status" in args:
            args = {**args, "status": _enum(args["status"], STATUSES, "status")}
        if "product_interest" in args:
            args = {**args, "product_interest": _enum(args["product_interest"], PRODUCTS, "product_interest")}
        for key in ("last_contact_date", "follow_up_by"):
            if key in args:
                _date(args[key])
        customer_id = self._next_id(self._state, "crm_data")
        record = {column: None for column in self._state["crm_data"]["columns"]}
        record["customer_id"] = customer_id
        record.update(args)
        self._state["crm_data"]["new"].append(record)
        return customer_id

    def _crm__update_customer(self, args: dict) -> str:
        customer = self._find(self._state, "crm_data", args["customer_id"])
        field, value = args["field"], args["new_value"]
        if field not in self._state["crm_data"]["columns"][1:]:
            raise ToolError(f"invalid customer field {field!r}")
        if field == "status":
            value = _enum(value, STATUSES, "status")
        elif field == "product_interest":
            value = _enum(value, PRODUCTS, "product_interest")
        elif field in {"last_contact_date", "follow_up_by"}:
            _date(value)
        customer[field] = value
        return "Customer updated successfully."

    def _crm__delete_customer(self, args: dict) -> str:
        self._delete(self._state, "crm_data", args["customer_id"])
        return "Customer deleted successfully."

    def _project_management__search_tasks(self, args: dict) -> list[dict]:
        if "due_date" in args:
            _date(args["due_date"])
        matches = []
        for task in self._records(self._state, "project_tasks"):
            if "task_name" in args and args["task_name"].casefold() not in task["task_name"].casefold():
                continue
            if any(key in args and args[key].casefold() != task[key].casefold() for key in ("assigned_to_email", "list_name", "due_date", "board")):
                continue
            matches.append(task)
        matches.sort(key=lambda task: task["task_id"])
        return copy.deepcopy(matches[:200])

    def _project_management__get_task_information_by_id(self, args: dict) -> dict:
        task = self._find(self._state, "project_tasks", args.get("task_id", ""))
        field = args.get("field")
        if field is None:
            return copy.deepcopy(task)
        if field not in self._state["project_tasks"]["columns"]:
            raise ToolError(f"invalid task field {field!r}")
        return {field: task[field]}

    def _project_management__create_task(self, args: dict) -> str:
        _date(args["due_date"])
        list_name = _enum(args["list_name"], LISTS, "list_name")
        board = _enum(args["board"], BOARDS, "board")
        task_id = self._next_id(self._state, "project_tasks")
        self._state["project_tasks"]["new"].append({
            "task_id": task_id,
            "task_name": args["task_name"],
            "assigned_to_email": args["assigned_to_email"],
            "list_name": list_name,
            "due_date": args["due_date"],
            "board": board,
        })
        return task_id

    def _project_management__update_task(self, args: dict) -> str:
        task = self._find(self._state, "project_tasks", args["task_id"])
        field, value = args["field"], args["new_value"]
        if field not in {"task_name", "assigned_to_email", "list_name", "due_date", "board"}:
            raise ToolError(f"invalid task field {field!r}")
        if field == "list_name":
            value = _enum(value, LISTS, "list_name")
        elif field == "board":
            value = _enum(value, BOARDS, "board")
        elif field == "due_date":
            _date(value)
        task[field] = value
        return "Task updated successfully."

    def _project_management__delete_task(self, args: dict) -> str:
        self._delete(self._state, "project_tasks", args["task_id"])
        return "Task deleted successfully."

    _customer_relationship_manager__search_customers = _crm__search_customers
    _customer_relationship_manager__add_customer = _crm__add_customer
    _customer_relationship_manager__update_customer = _crm__update_customer
    _customer_relationship_manager__delete_customer = _crm__delete_customer
