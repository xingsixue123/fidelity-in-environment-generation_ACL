"""Deterministic, standard-library simulator for the supplied workplace tasks."""

from __future__ import annotations

import copy
import datetime as dt
import json
import os
from pathlib import Path
import re
from typing import Any


DEFAULT_PRE_STATES = "<data>/pre_states"
NOW = dt.datetime(2023, 11, 30, 0, 0, 0)
ANALYTICS_MAX = dt.date(2023, 11, 29)
ANALYTICS_MIN = dt.date(2023, 8, 1)

TASKS = """calendar/001 calendar/016 calendar/021 calendar/030 calendar/038 calendar/039 calendar/060 calendar/064 calendar/069 calendar/071 calendar/078 calendar/093 customer_relationship_manager/004 customer_relationship_manager/008 customer_relationship_manager/009 customer_relationship_manager/019 customer_relationship_manager/039 customer_relationship_manager/042 customer_relationship_manager/047 customer_relationship_manager/052 customer_relationship_manager/063 customer_relationship_manager/071 customer_relationship_manager/077 customer_relationship_manager/078 email/014 email/017 email/028 email/037 email/049 email/054 email/056 email/068 email/069 email/072 email/082 email/086 multi_domain/020 multi_domain/044 multi_domain/051 multi_domain/056 multi_domain/071 multi_domain/084 multi_domain/089 multi_domain/096 multi_domain/109 multi_domain/120 multi_domain/121 multi_domain/201 project_management/012 project_management/019 project_management/033 project_management/034 project_management/035 project_management/045 project_management/048 project_management/054 project_management/058 project_management/072 project_management/073 project_management/078""".split()

DIRECTORY = [
    "aisha.chen@atlas.com", "carlos.rodriguez@atlas.com", "fatima.khan@atlas.com",
    "dmitri.ivanov@atlas.com", "yuki.tanaka@atlas.com", "nia.johnson@atlas.com",
    "leila.azizi@atlas.com", "santiago.martinez@atlas.com", "chenwei.zhang@atlas.com",
    "anaya.patel@atlas.com", "kofi.mensah@atlas.com", "luis.ortiz@atlas.com",
    "olga.petrova@atlas.com", "jinsoo.kim@atlas.com", "amir.ali@atlas.com",
    "lena.schmidt@atlas.com", "raj.patel@atlas.com", "sofia.santos@atlas.com",
    "akira.sato@atlas.com", "nadia.moreau@atlas.com",
]

# The only raw daily analytics observations exposed anywhere in the read-only input.
KNOWN_TOTAL_VISITS = {
    "2023-11-20": 13, "2023-11-21": 11, "2023-11-22": 10,
    "2023-11-23": 7, "2023-11-24": 9, "2023-11-25": 14,
    "2023-11-26": 6, "2023-11-27": 6, "2023-11-28": 19,
    "2023-11-29": 10,
}

SCHEMAS = {
    "analytics.create_plot": (["time_min", "time_max", "value_to_plot", "plot_type"], []),
    "analytics.engaged_users_count": (["time_min", "time_max"], []),
    "analytics.get_average_session_duration": (["time_min", "time_max"], []),
    "analytics.get_visitor_information_by_id": (["visitor_id"], []),
    "analytics.total_visits_count": (["time_min", "time_max"], []),
    "analytics.traffic_source_count": (["time_min", "time_max", "traffic_source"], []),
    "calendar.create_event": (["event_name", "participant_email", "event_start", "duration"], ["event_name", "participant_email", "event_start", "duration"]),
    "calendar.delete_event": (["event_id"], ["event_id"]),
    "calendar.get_event_information_by_id": (["event_id", "field"], ["event_id"]),
    "calendar.search_events": (["query", "time_min", "time_max"], []),
    "calendar.update_event": (["event_id", "field", "new_value"], ["event_id", "field", "new_value"]),
    "company_directory.find_email_address": (["name"], ["name"]),
    "customer_relationship_manager.add_customer": (["customer_name", "assigned_to_email", "status", "customer_email", "customer_phone", "last_contact_date", "product_interest", "notes", "follow_up_by"], ["customer_name", "assigned_to_email", "status"]),
    "customer_relationship_manager.delete_customer": (["customer_id"], ["customer_id"]),
    "customer_relationship_manager.search_customers": (["customer_name", "customer_email", "product_interest", "status", "assigned_to_email", "last_contact_date_min", "last_contact_date_max", "follow_up_by_min", "follow_up_by_max"], []),
    "customer_relationship_manager.update_customer": (["customer_id", "field", "new_value"], ["customer_id", "field", "new_value"]),
    "email.delete_email": (["email_id"], ["email_id"]),
    "email.forward_email": (["email_id", "recipient"], ["email_id", "recipient"]),
    "email.get_email_information_by_id": (["email_id", "field"], ["email_id"]),
    "email.reply_email": (["email_id", "body"], ["email_id", "body"]),
    "email.search_emails": (["query", "date_min", "date_max"], []),
    "email.send_email": (["recipient", "subject", "body"], ["recipient", "subject", "body"]),
    "project_management.create_task": (["task_name", "assigned_to_email", "list_name", "due_date", "board"], ["task_name", "assigned_to_email", "list_name", "due_date", "board"]),
    "project_management.delete_task": (["task_id"], ["task_id"]),
    "project_management.get_task_information_by_id": (["task_id", "field"], ["task_id"]),
    "project_management.search_tasks": (["task_name", "assigned_to_email", "list_name", "due_date", "board"], []),
    "project_management.update_task": (["task_id", "field", "new_value"], ["task_id", "field", "new_value"]),
}

EVENT_FIELDS = {"event_id", "event_name", "participant_email", "event_start", "duration"}
TASK_FIELDS = {"task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"}
CUSTOMER_FIELDS = {"customer_id", "customer_name", "assigned_to_email", "customer_email", "customer_phone", "last_contact_date", "product_interest", "status", "notes", "follow_up_by"}
EMAIL_FIELDS = {"email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body", "sender", "recipient", "sent_date"}
STATUSES = {"qualified": "Qualified", "won": "Won", "lost": "Lost", "lead": "Lead", "proposal": "Proposal"}
PRODUCTS = {"software": "Software", "hardware": "Hardware", "services": "Services", "consulting": "Consulting", "training": "Training"}
LISTS = {"backlog": "Backlog", "in progress": "In Progress", "in review": "In Review", "completed": "Completed"}
BOARDS = {"back end": "Back end", "front end": "Front end", "design": "Design"}


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _date(value: Any) -> dt.date:
    if not isinstance(value, str):
        raise ValueError("date must be a string in YYYY-MM-DD format")
    return dt.date.fromisoformat(value)


def _datetime(value: Any) -> dt.datetime:
    if not isinstance(value, str):
        raise ValueError("datetime must be a string in YYYY-MM-DD HH:MM:SS format")
    return dt.datetime.strptime(value, "%Y-%m-%d %H:%M:%S")


def _timestamp(value: Any) -> Any:
    if isinstance(value, dict) and value.get("$type") == "Timestamp":
        return value.get("value")
    return value


class Env:
    def __init__(self) -> None:
        self._state: dict[str, Any] = {}
        self.task_id: str | None = None
        self._new_ids: dict[str, dict[int, str]] = {}

    def reset(self, task_id: str) -> None:
        try:
            if task_id not in TASKS:
                raise ValueError(f"unknown task '{task_id}'")
            root = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
            index_path = root.parent / "pre_state_index.json"
            relative = "pre_states/state_000.json"
            if index_path.is_file():
                with index_path.open(encoding="utf-8") as handle:
                    relative = json.load(handle)[task_id]
                path = root.parent / relative
            else:
                path = root / "state_000.json"
            with path.open(encoding="utf-8") as handle:
                loaded = json.load(handle)
            if not isinstance(loaded, dict):
                raise ValueError("pre-state is not an object")
            self._state = loaded
            self.task_id = task_id
            self._new_ids = {name: {} for name in ("emails", "calendar_events", "project_tasks", "crm_data")}
        except Exception:
            self._state = {}
            self.task_id = None
            self._new_ids = {}

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": args, "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or tool not in SCHEMAS:
                raise ValueError(f"unknown tool '{tool}'")
            if not self._state:
                raise ValueError("environment is not reset")
            if not isinstance(args, dict):
                raise ValueError("args must be an object")
            allowed, required = SCHEMAS[tool]
            for key in args:
                if key not in allowed:
                    raise ValueError(f"unexpected argument '{key}'")
            for key in required:
                if key not in args or args[key] is None:
                    raise ValueError(f"missing required argument '{key}'")
            for key, value in args.items():
                if not isinstance(value, str):
                    raise ValueError(f"argument '{key}' must be a string")
            result = self._dispatch(tool, args)
            response["ok"] = True
            response["result"] = result
        except Exception as exc:
            message = str(exc) or exc.__class__.__name__
            response["error"] = message
            if message.endswith("not found."):
                response["result"] = message
        return response

    def _dispatch(self, tool: str, args: dict) -> Any:
        handlers = {
            "analytics.create_plot": self._create_plot,
            "analytics.engaged_users_count": self._engaged_users,
            "analytics.get_average_session_duration": self._average_duration,
            "analytics.get_visitor_information_by_id": self._visitor,
            "analytics.total_visits_count": self._total_visits,
            "analytics.traffic_source_count": self._traffic_source,
            "calendar.create_event": self._create_event,
            "calendar.delete_event": self._delete_event,
            "calendar.get_event_information_by_id": self._get_event,
            "calendar.search_events": self._search_events,
            "calendar.update_event": self._update_event,
            "company_directory.find_email_address": self._find_email,
            "customer_relationship_manager.add_customer": self._add_customer,
            "customer_relationship_manager.delete_customer": self._delete_customer,
            "customer_relationship_manager.search_customers": self._search_customers,
            "customer_relationship_manager.update_customer": self._update_customer,
            "email.delete_email": self._delete_email,
            "email.forward_email": self._forward_email,
            "email.get_email_information_by_id": self._get_email,
            "email.reply_email": self._reply_email,
            "email.search_emails": self._search_emails,
            "email.send_email": self._send_email,
            "project_management.create_task": self._create_task,
            "project_management.delete_task": self._delete_task,
            "project_management.get_task_information_by_id": self._get_task,
            "project_management.search_tasks": self._search_tasks,
            "project_management.update_task": self._update_task,
        }
        return handlers[tool](args)

    def _records(self, section: str) -> list[tuple[str, dict]]:
        data = self._state[section]
        records = [(key, value) for key, value in data["seed"].items()]
        for index, value in enumerate(data["new"]):
            identifier = self._new_ids.get(section, {}).get(index, value.get(next((k for k in value if k.endswith("_id")), ""), ""))
            records.append((identifier, value))
        return records

    def _locate(self, section: str, identifier: str, label: str) -> tuple[str, dict]:
        if not isinstance(identifier, str) or not re.fullmatch(r"\d{8}", identifier):
            raise ValueError(f"invalid {label.lower()} ID")
        seed = self._state[section]["seed"]
        if identifier in seed:
            return identifier, seed[identifier]
        for index, generated in self._new_ids.get(section, {}).items():
            if generated == identifier:
                return identifier, self._state[section]["new"][index]
        raise ValueError(f"{label} not found.")

    def _delete(self, section: str, identifier: str, label: str) -> str:
        seed = self._state[section]["seed"]
        if identifier in seed:
            del seed[identifier]
            return f"{label} deleted successfully."
        for index, generated in list(self._new_ids.get(section, {}).items()):
            if generated == identifier:
                del self._state[section]["new"][index]
                self._new_ids[section] = {i: v for i, v in self._new_ids[section].items() if i != index}
                self._new_ids[section] = {(i - 1 if i > index else i): v for i, v in self._new_ids[section].items()}
                return f"{label} deleted successfully."
        raise ValueError(f"{label} not found.")

    def _next_id(self, section: str) -> str:
        ids = [int(key) for key in self._state[section]["seed"] if str(key).isdigit()]
        ids += [int(value) for value in self._new_ids.get(section, {}).values() if value.isdigit()]
        return f"{max(ids, default=-1) + 1:08d}"

    def _append(self, section: str, record: dict) -> str:
        identifier = self._next_id(section)
        index = len(self._state[section]["new"])
        self._state[section]["new"].append(record)
        self._new_ids[section][index] = identifier
        return identifier

    def _range(self, args: dict) -> tuple[dt.date, dt.date]:
        start = _date(args.get("time_min", str(ANALYTICS_MIN)))
        end = _date(args.get("time_max", str(ANALYTICS_MAX)))
        if start > end:
            raise ValueError("time_min must not be after time_max")
        return start, end

    def _create_plot(self, args: dict) -> str:
        start, end = self._range(args)
        value = args.get("value_to_plot", "total_visits")
        kind = args.get("plot_type", "line")
        if value not in {"total_visits", "session_duration_seconds", "user_engaged", "visits_direct", "visits_referral", "visits_search_engine", "visits_social_media"}:
            raise ValueError("invalid value_to_plot")
        if kind not in {"bar", "line", "scatter", "histogram"}:
            raise ValueError("invalid plot_type")
        path = f"plots/{start}_{end}_{value}_{kind}.png"
        if path not in self._state["plots_data"]["file_paths"]:
            self._state["plots_data"]["file_paths"].append(path)
        return path

    def _total_visits(self, args: dict) -> str:
        start, end = self._range(args)
        if start < dt.date(2023, 11, 20) or end > ANALYTICS_MAX:
            raise ValueError("Analytics data not found.")
        return _json({day: value for day, value in KNOWN_TOTAL_VISITS.items() if start <= dt.date.fromisoformat(day) <= end})

    def _engaged_users(self, args: dict) -> str:
        self._range(args)
        raise ValueError("Analytics data not found.")

    def _average_duration(self, args: dict) -> str:
        self._range(args)
        raise ValueError("Analytics data not found.")

    def _traffic_source(self, args: dict) -> str:
        self._range(args)
        source = args.get("traffic_source")
        if source is not None and source.casefold() not in {"direct", "referral", "search engine", "social media"}:
            raise ValueError("invalid traffic_source")
        raise ValueError("Analytics data not found.")

    def _visitor(self, args: dict) -> str:
        raise ValueError("Visitor not found.")

    def _create_event(self, args: dict) -> str:
        start = _datetime(args["event_start"])
        duration = int(args["duration"])
        if duration <= 0:
            raise ValueError("duration must be positive")
        record = {"event_name": args["event_name"], "participant_email": args["participant_email"], "event_start": start.strftime("%Y-%m-%d %H:%M:%S"), "duration": str(duration)}
        return self._append("calendar_events", record)

    def _delete_event(self, args: dict) -> str:
        return self._delete("calendar_events", args["event_id"], "Event")

    def _get_event(self, args: dict) -> str:
        _, record = self._locate("calendar_events", args["event_id"], "Event")
        field = args.get("field")
        if field is not None and field not in EVENT_FIELDS:
            raise ValueError("invalid event field")
        result = dict(record)
        result.setdefault("event_id", args["event_id"])
        return _json({field: result.get(field)} if field else result)

    def _search_events(self, args: dict) -> str:
        start = _datetime(args["time_min"]) if "time_min" in args else None
        end = _datetime(args["time_max"]) if "time_max" in args else None
        words = args.get("query", "").casefold().split()
        found = []
        for identifier, record in self._records("calendar_events"):
            event_start = _datetime(record["event_start"])
            event_end = event_start + dt.timedelta(minutes=int(record["duration"]))
            haystack = (record.get("event_name", "") + " " + record.get("participant_email", "")).casefold()
            if all(word in haystack for word in words) and (start is None or event_end >= start) and (end is None or event_start <= end):
                item = dict(record)
                item.setdefault("event_id", identifier)
                found.append(item)
        found.sort(key=lambda item: (item["event_start"], item["event_id"]))
        return _json(found[:5])

    def _update_event(self, args: dict) -> str:
        _, record = self._locate("calendar_events", args["event_id"], "Event")
        field, value = args["field"], args["new_value"]
        if field not in EVENT_FIELDS - {"event_id"}:
            raise ValueError("invalid event field")
        if field == "event_start":
            value = _datetime(value).strftime("%Y-%m-%d %H:%M:%S")
        if field == "duration":
            if int(value) <= 0:
                raise ValueError("duration must be positive")
            value = str(int(value))
        record[field] = value
        return "Event updated successfully."

    def _find_email(self, args: dict) -> str:
        query = args["name"].casefold().replace(" ", "")
        return _json([email for email in DIRECTORY if query in email.split("@")[0].replace(".", "")])

    def _add_customer(self, args: dict) -> str:
        status = STATUSES.get(args["status"].casefold())
        if not status:
            raise ValueError("invalid customer status")
        product = args.get("product_interest")
        if product is not None and product.casefold() not in PRODUCTS:
            raise ValueError("invalid product_interest")
        for key in ("last_contact_date", "follow_up_by"):
            if key in args:
                _date(args[key])
        record = {key: args.get(key) for key in ("customer_name", "assigned_to_email", "customer_email", "customer_phone", "last_contact_date", "product_interest", "follow_up_by", "notes")}
        record["status"] = status
        if product is not None:
            record["product_interest"] = PRODUCTS[product.casefold()]
        ordered = {key: record.get(key) for key in self._state["crm_data"]["columns"] if key != "customer_id"}
        return self._append("crm_data", ordered)

    def _delete_customer(self, args: dict) -> str:
        return self._delete("crm_data", args["customer_id"], "Customer")

    def _search_customers(self, args: dict) -> str:
        for key in ("last_contact_date_min", "last_contact_date_max", "follow_up_by_min", "follow_up_by_max"):
            if key in args:
                _date(args[key])
        found = []
        for identifier, record in self._records("crm_data"):
            matches = True
            for key, value in args.items():
                if key.endswith("_min") or key.endswith("_max"):
                    field = key[:-4]
                    current = record.get(field)
                    if current is None or (key.endswith("_min") and current < value) or (key.endswith("_max") and current > value):
                        matches = False
                elif value.casefold() not in str(record.get(key, "")).casefold():
                    matches = False
                if not matches:
                    break
            if matches:
                item = dict(record)
                item.setdefault("customer_id", identifier)
                found.append(item)
        found.sort(key=lambda item: (item.get("last_contact_date") or "", item.get("customer_id") or ""), reverse=True)
        return _json(found[:5])

    def _update_customer(self, args: dict) -> str:
        _, record = self._locate("crm_data", args["customer_id"], "Customer")
        field, value = args["field"], args["new_value"]
        if field not in CUSTOMER_FIELDS - {"customer_id"}:
            raise ValueError("invalid customer field")
        if field == "status":
            if value.casefold() not in STATUSES:
                raise ValueError("invalid customer status")
            value = STATUSES[value.casefold()]
        elif field == "product_interest":
            if value.casefold() not in PRODUCTS:
                raise ValueError("invalid product_interest")
            value = PRODUCTS[value.casefold()]
        elif field in {"last_contact_date", "follow_up_by"}:
            value = str(_date(value))
        record[field] = value
        return "Customer updated successfully."

    def _new_email(self, recipient: str, subject: str, body: str) -> str:
        record = {"inbox/outbox": "outbox", "sender/recipient": recipient, "subject": subject, "sent_datetime": {"$type": "Timestamp", "value": NOW.strftime("%Y-%m-%d %H:%M:%S")}, "body": body}
        self._append("emails", record)
        return "Email sent successfully."

    def _send_email(self, args: dict) -> str:
        return self._new_email(args["recipient"], args["subject"], args["body"])

    def _delete_email(self, args: dict) -> str:
        return self._delete("emails", args["email_id"], "Email")

    def _forward_email(self, args: dict) -> str:
        _, record = self._locate("emails", args["email_id"], "Email")
        self._new_email(args["recipient"], "FW: " + record.get("subject", ""), record.get("body", ""))
        return "Email forwarded successfully."

    def _reply_email(self, args: dict) -> str:
        _, record = self._locate("emails", args["email_id"], "Email")
        self._new_email(record.get("sender/recipient", ""), record.get("subject", ""), args["body"])
        return "Email replied successfully."

    def _get_email(self, args: dict) -> str:
        _, record = self._locate("emails", args["email_id"], "Email")
        aliases = {"sender": "sender/recipient", "recipient": "sender/recipient", "sent_date": "sent_datetime"}
        field = aliases.get(args.get("field"), args.get("field"))
        if field is not None and field not in EMAIL_FIELDS and field not in {"sender/recipient", "sent_datetime"}:
            raise ValueError("invalid email field")
        result = {key: _timestamp(value) for key, value in record.items()}
        result.setdefault("email_id", args["email_id"])
        if args.get("field") in aliases:
            return _json({args["field"]: result.get(aliases[args["field"]])})
        return _json({field: result.get(field)} if field else result)

    def _search_emails(self, args: dict) -> str:
        start = _date(args["date_min"]) if "date_min" in args else None
        end = _date(args["date_max"]) if "date_max" in args else None
        if start and end and start > end:
            raise ValueError("date_min must not be after date_max")
        words = args.get("query", "").casefold().split()
        found = []
        for identifier, record in self._records("emails"):
            sent = _datetime(_timestamp(record["sent_datetime"]))
            haystack = " ".join(str(record.get(key, "")) for key in ("subject", "body", "sender/recipient")).casefold()
            if all(word in haystack for word in words) and (start is None or sent.date() >= start) and (end is None or sent.date() <= end):
                item = {key: _timestamp(value) for key, value in record.items()}
                item.setdefault("email_id", identifier)
                found.append(item)
        found.sort(key=lambda item: (item["sent_datetime"], item["email_id"]), reverse=True)
        return _json(found[:5])

    def _create_task(self, args: dict) -> str:
        list_name = LISTS.get(args["list_name"].casefold())
        board = BOARDS.get(args["board"].casefold())
        if not list_name:
            raise ValueError("List not valid. Please choose from: 'Backlog', 'In Progress', 'In Review', 'Completed'.")
        if not board:
            raise ValueError("invalid board")
        record = {"task_name": args["task_name"], "assigned_to_email": args["assigned_to_email"], "list_name": list_name, "due_date": str(_date(args["due_date"])), "board": board}
        return self._append("project_tasks", record)

    def _delete_task(self, args: dict) -> str:
        return self._delete("project_tasks", args["task_id"], "Task")

    def _get_task(self, args: dict) -> str:
        _, record = self._locate("project_tasks", args["task_id"], "Task")
        field = args.get("field")
        if field is not None and field not in TASK_FIELDS:
            raise ValueError("invalid task field")
        result = dict(record)
        result.setdefault("task_id", args["task_id"])
        return _json({field: result.get(field)} if field else result)

    def _search_tasks(self, args: dict) -> str:
        if "due_date" in args:
            _date(args["due_date"])
        found = []
        for identifier, record in self._records("project_tasks"):
            if all(value.casefold() in str(record.get(key, "")).casefold() for key, value in args.items()):
                item = dict(record)
                item.setdefault("task_id", identifier)
                found.append(item)
        found.sort(key=lambda item: (item["due_date"], item["task_id"]))
        return _json(found[:200])

    def _update_task(self, args: dict) -> str:
        _, record = self._locate("project_tasks", args["task_id"], "Task")
        field, value = args["field"], args["new_value"]
        if field not in TASK_FIELDS - {"task_id"}:
            raise ValueError("invalid task field")
        if field == "list_name":
            if value.casefold() not in LISTS:
                raise ValueError("List not valid. Please choose from: 'Backlog', 'In Progress', 'In Review', 'Completed'.")
            value = LISTS[value.casefold()]
        elif field == "board":
            if value.casefold() not in BOARDS:
                raise ValueError("invalid board")
            value = BOARDS[value.casefold()]
        elif field == "due_date":
            value = str(_date(value))
        record[field] = value
        return "Task updated successfully."
