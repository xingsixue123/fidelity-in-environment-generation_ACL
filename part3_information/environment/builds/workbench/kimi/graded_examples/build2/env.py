"""Deterministic, standard-library-only workplace tool simulator."""

from __future__ import annotations

import copy
import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any


DEFAULT_PRE_STATES = "<data>/pre_states"
NOW = "2023-11-30 00:00:00"

DIRECTORY = [
    "aisha.chen@atlas.com", "carlos.rodriguez@atlas.com",
    "fatima.khan@atlas.com", "dmitri.ivanov@atlas.com",
    "yuki.tanaka@atlas.com", "nia.johnson@atlas.com",
    "leila.azizi@atlas.com", "santiago.martinez@atlas.com",
    "chenwei.zhang@atlas.com", "anaya.patel@atlas.com",
    "kofi.mensah@atlas.com", "luis.ortiz@atlas.com",
    "olga.petrova@atlas.com", "jinsoo.kim@atlas.com",
    "amir.ali@atlas.com", "lena.schmidt@atlas.com",
    "raj.patel@atlas.com", "sofia.santos@atlas.com",
    "akira.sato@atlas.com", "nadia.moreau@atlas.com",
]

SCHEMAS = {
    "analytics.create_plot": ({"time_min", "time_max", "value_to_plot", "plot_type"}, set()),
    "analytics.engaged_users_count": ({"time_min", "time_max"}, set()),
    "analytics.get_average_session_duration": ({"time_min", "time_max"}, set()),
    "analytics.get_visitor_information_by_id": ({"visitor_id"}, set()),
    "analytics.total_visits_count": ({"time_min", "time_max"}, set()),
    "analytics.traffic_source_count": ({"time_min", "time_max", "traffic_source"}, set()),
    "calendar.create_event": ({"event_name", "participant_email", "event_start", "duration"}, {"event_name", "participant_email", "event_start", "duration"}),
    "calendar.delete_event": ({"event_id"}, {"event_id"}),
    "calendar.get_event_information_by_id": ({"event_id", "field"}, {"event_id"}),
    "calendar.search_events": ({"query", "time_min", "time_max"}, set()),
    "calendar.update_event": ({"event_id", "field", "new_value"}, {"event_id", "field", "new_value"}),
    "company_directory.find_email_address": ({"name"}, {"name"}),
    "customer_relationship_manager.add_customer": ({"customer_name", "assigned_to_email", "status", "customer_email", "customer_phone", "last_contact_date", "product_interest", "notes", "follow_up_by"}, {"customer_name", "assigned_to_email", "status"}),
    "customer_relationship_manager.delete_customer": ({"customer_id"}, {"customer_id"}),
    "customer_relationship_manager.search_customers": ({"customer_name", "customer_email", "product_interest", "status", "assigned_to_email", "last_contact_date_min", "last_contact_date_max", "follow_up_by_min", "follow_up_by_max"}, set()),
    "customer_relationship_manager.update_customer": ({"customer_id", "field", "new_value"}, {"customer_id", "field", "new_value"}),
    "email.delete_email": ({"email_id"}, {"email_id"}),
    "email.forward_email": ({"email_id", "recipient"}, {"email_id", "recipient"}),
    "email.get_email_information_by_id": ({"email_id", "field"}, {"email_id"}),
    "email.reply_email": ({"email_id", "body"}, {"email_id", "body"}),
    "email.search_emails": ({"query", "date_min", "date_max"}, set()),
    "email.send_email": ({"recipient", "subject", "body"}, {"recipient", "subject", "body"}),
    "project_management.create_task": ({"task_name", "assigned_to_email", "list_name", "due_date", "board"}, {"task_name", "assigned_to_email", "list_name", "due_date", "board"}),
    "project_management.delete_task": ({"task_id"}, {"task_id"}),
    "project_management.get_task_information_by_id": ({"task_id", "field"}, {"task_id"}),
    "project_management.search_tasks": ({"task_name", "assigned_to_email", "list_name", "due_date", "board"}, set()),
    "project_management.update_task": ({"task_id", "field", "new_value"}, {"task_id", "field", "new_value"}),
}

STATUS = {x.lower(): x for x in ["Qualified", "Won", "Lost", "Lead", "Proposal"]}
PRODUCT = {x.lower(): x for x in ["Software", "Hardware", "Services", "Consulting", "Training"]}
LIST = {x.lower(): x for x in ["Backlog", "In Progress", "In Review", "Completed"]}
BOARD = {x.lower(): x for x in ["Back end", "Front end", "Design"]}
PLOT_VALUES = {"total_visits", "session_duration_seconds", "user_engaged", "visits_direct", "visits_referral", "visits_search_engine", "visits_social_media"}
PLOT_TYPES = {"bar", "line", "scatter", "histogram"}
TRAFFIC = {"direct", "referral", "search engine", "social media"}


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _day(value: str) -> str:
    datetime.strptime(value, "%Y-%m-%d")
    return value


def _moment(value: str) -> str:
    datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    return value


def _timestamp(value: Any) -> str:
    if isinstance(value, dict) and value.get("$type") == "Timestamp":
        return str(value.get("value", ""))
    return str(value)


class Env:
    def __init__(self) -> None:
        self._state: dict[str, Any] = {}
        self.task_id = ""
        self._new_ids: dict[str, list[str]] = {}

    def reset(self, task_id: str) -> None:
        self.task_id = str(task_id)
        self._state = {}
        self._new_ids = {}
        try:
            folder = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
            index_path = folder.parent / "pre_state_index.json"
            with index_path.open("r", encoding="utf-8") as handle:
                index = json.load(handle)
            relative = index[self.task_id]
            candidate = folder.parent / relative
            if not candidate.is_file():
                candidate = folder / Path(relative).name
            with candidate.open("r", encoding="utf-8") as handle:
                self._state = json.load(handle)
            for domain in ("calendar_events", "crm_data", "emails", "project_tasks"):
                seed = self._state.get(domain, {}).get("seed", {})
                maximum = max((int(key) for key in seed if str(key).isdigit()), default=-1)
                ids = []
                for offset, row in enumerate(self._state.get(domain, {}).get("new", []), 1):
                    supplied = row.get({"calendar_events": "event_id", "crm_data": "customer_id", "emails": "email_id", "project_tasks": "task_id"}[domain])
                    ids.append(str(supplied) if supplied is not None else f"{maximum + offset:08d}")
                self._new_ids[domain] = ids
        except Exception:
            self._state = {}
            self._new_ids = {}

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        saved_args = args if isinstance(args, dict) else {}
        response = {"tool": tool, "args": copy.deepcopy(saved_args), "ok": False, "result": None, "error": None}
        known = isinstance(tool, str) and tool in SCHEMAS
        try:
            if not known:
                raise ValueError(f"unknown tool '{tool}'")
            if not isinstance(args, dict):
                raise ValueError("arguments must be an object")
            allowed, required = SCHEMAS[tool]
            unknown = set(args) - allowed
            if unknown:
                raise ValueError(f"unknown argument(s): {', '.join(sorted(map(str, unknown)))}")
            missing = required - set(args)
            if missing:
                raise ValueError(f"missing required argument(s): {', '.join(sorted(missing))}")
            if not self._state:
                raise ValueError("environment has not been reset")
            result = self._dispatch(tool, args)
            response.update(ok=True, result=result, error=None)
        except Exception as exc:
            message = str(exc) or exc.__class__.__name__
            response.update(ok=False, result=None if not known else message, error=message)
        return response

    def _dispatch(self, tool: str, args: dict) -> Any:
        if tool.startswith("calendar."):
            return self._calendar(tool[9:], args)
        if tool.startswith("email."):
            return self._email(tool[6:], args)
        if tool.startswith("customer_relationship_manager."):
            return self._crm(tool[30:], args)
        if tool.startswith("project_management."):
            return self._project(tool[19:], args)
        if tool.startswith("company_directory."):
            return self._directory(args)
        return self._analytics(tool[10:], args)

    @staticmethod
    def _strings(args: dict, names: set[str]) -> None:
        for name in names:
            if name in args and not isinstance(args[name], str):
                raise ValueError(f"{name} must be a string")

    def _records(self, domain: str, id_field: str) -> list[dict]:
        table = self._state.get(domain, {})
        rows = [copy.deepcopy(row) for row in table.get("seed", {}).values()]
        new_rows = [copy.deepcopy(row) for row in table.get("new", [])]
        for index, row in enumerate(new_rows):
            row[id_field] = self._new_ids[domain][index]
        columns = table.get("columns", [])
        return [{key: row.get(key) for key in columns} for row in rows + new_rows]

    def _find(self, domain: str, id_field: str, record_id: str) -> tuple[dict, str]:
        self._strings({id_field: record_id}, {id_field})
        table = self._state.get(domain, {})
        if record_id in table.get("seed", {}):
            return table["seed"][record_id], "seed"
        for index, allocated in enumerate(self._new_ids.get(domain, [])):
            if allocated == record_id:
                return table["new"][index], f"new:{index}"
        raise ValueError(f"{id_field[:-3].capitalize()} not found.")

    def _delete(self, domain: str, id_field: str, record_id: str, label: str) -> str:
        _, location = self._find(domain, id_field, record_id)
        table = self._state[domain]
        if location == "seed":
            del table["seed"][record_id]
        else:
            index = int(location.split(":")[1])
            table["new"].pop(index)
            self._new_ids[domain].pop(index)
        return f"{label} deleted successfully."

    def _next_id(self, domain: str, id_field: str) -> str:
        values = [int(key) for key in self._state[domain].get("seed", {}) if str(key).isdigit()]
        values += [int(key) for key in self._new_ids[domain] if key.isdigit()]
        return f"{max(values, default=-1) + 1:08d}"

    def _calendar(self, operation: str, args: dict) -> Any:
        self._strings(args, set(args) - {"duration"})
        if operation == "create_event":
            start = _moment(args["event_start"])
            duration = args["duration"]
            if isinstance(duration, bool) or not isinstance(duration, (str, int, float)):
                raise ValueError("duration must be minutes")
            minutes = int(duration)
            if minutes <= 0 or float(duration) != minutes:
                raise ValueError("duration must be a positive whole number")
            event_id = self._next_id("calendar_events", "event_id")
            row = {"event_name": args["event_name"], "participant_email": args["participant_email"].lower(), "event_start": start, "duration": str(minutes)}
            self._state["calendar_events"]["new"].append(row)
            self._new_ids["calendar_events"].append(event_id)
            return event_id
        if operation == "delete_event":
            return self._delete("calendar_events", "event_id", args["event_id"], "Event")
        if operation == "get_event_information_by_id":
            row, _ = self._find("calendar_events", "event_id", args["event_id"])
            result = dict(row, event_id=args["event_id"])
            field = args.get("field")
            if field is not None:
                if field not in {"event_id", "event_name", "participant_email", "event_start", "duration"}:
                    raise ValueError("Invalid event field.")
                result = {field: result[field]}
            return _json(result)
        if operation == "update_event":
            row, _ = self._find("calendar_events", "event_id", args["event_id"])
            field, value = args["field"], args["new_value"]
            if field not in {"event_name", "participant_email", "event_start", "duration"}:
                raise ValueError("Invalid event field.")
            if field == "event_start":
                value = _moment(value)
            elif field == "participant_email":
                value = value.lower()
            elif field == "duration":
                if int(value) <= 0:
                    raise ValueError("duration must be positive")
                value = str(int(value))
            row[field] = value
            return "Event updated successfully."
        if operation == "search_events":
            for key in ("time_min", "time_max"):
                if key in args:
                    _moment(args[key])
            terms = args.get("query", "").lower().split()
            rows = self._records("calendar_events", "event_id")
            def matches(row: dict) -> bool:
                haystack = (row["event_name"] + " " + row["participant_email"]).lower()
                start = datetime.strptime(row["event_start"], "%Y-%m-%d %H:%M:%S")
                end = start + timedelta(minutes=int(row["duration"]))
                return (all(term in haystack for term in terms)
                        and ("time_min" not in args or end >= datetime.strptime(args["time_min"], "%Y-%m-%d %H:%M:%S"))
                        and ("time_max" not in args or start <= datetime.strptime(args["time_max"], "%Y-%m-%d %H:%M:%S")))
            rows = sorted(filter(matches, rows), key=lambda row: (row["event_start"], row["event_id"]))[:5]
            return _json(rows)
        raise ValueError(f"unknown tool 'calendar.{operation}'")

    def _email(self, operation: str, args: dict) -> Any:
        self._strings(args, set(args))
        if operation in {"send_email", "reply_email", "forward_email"}:
            if operation == "send_email":
                recipient, subject, body = args["recipient"], args["subject"], args["body"]
            else:
                source, _ = self._find("emails", "email_id", args["email_id"])
                recipient = args["recipient"] if operation == "forward_email" else source["sender/recipient"]
                subject = ("FW: " + source["subject"]) if operation == "forward_email" else source["subject"]
                body = source["body"] if operation == "forward_email" else args["body"]
            email_id = self._next_id("emails", "email_id")
            self._state["emails"]["new"].append({
                "inbox/outbox": "outbox", "sender/recipient": recipient.lower(),
                "subject": subject, "sent_datetime": {"$type": "Timestamp", "value": NOW}, "body": body,
            })
            self._new_ids["emails"].append(email_id)
            return f"Email {'sent' if operation == 'send_email' else 'replied' if operation == 'reply_email' else 'forwarded'} successfully."
        if operation == "delete_email":
            return self._delete("emails", "email_id", args["email_id"], "Email")
        if operation == "get_email_information_by_id":
            row, _ = self._find("emails", "email_id", args["email_id"])
            result = dict(row, email_id=args["email_id"])
            field = args.get("field")
            aliases = {"sender": "sender/recipient", "recipient": "sender/recipient", "sent_date": "sent_datetime", "sent_datetime": "sent_datetime", "email_id": "email_id", "inbox/outbox": "inbox/outbox", "subject": "subject", "body": "body"}
            if field is not None:
                if field not in aliases:
                    raise ValueError("Invalid email field.")
                result = {field: result[aliases[field]]}
            return _json(result)
        if operation == "search_emails":
            for key in ("date_min", "date_max"):
                if key in args:
                    _day(args[key])
            terms = args.get("query", "").lower().split()
            rows = self._records("emails", "email_id")
            def matches(row: dict) -> bool:
                haystack = " ".join(str(row.get(key, "")) for key in ("subject", "body", "sender/recipient")).lower()
                sent = _timestamp(row["sent_datetime"])[:10]
                return (all(term in haystack for term in terms)
                        and ("date_min" not in args or sent >= args["date_min"])
                        and ("date_max" not in args or sent <= args["date_max"]))
            rows = sorted(filter(matches, rows), key=lambda row: (_timestamp(row["sent_datetime"]), row["email_id"]), reverse=True)[:5]
            return _json(rows)
        raise ValueError(f"unknown tool 'email.{operation}'")

    def _crm(self, operation: str, args: dict) -> Any:
        self._strings(args, set(args))
        if operation == "add_customer":
            status = STATUS.get(args["status"].lower())
            if status is None:
                raise ValueError("Invalid customer status.")
            product = args.get("product_interest")
            if product is not None:
                product = PRODUCT.get(product.lower())
                if product is None:
                    raise ValueError("Invalid product interest.")
            for key in ("last_contact_date", "follow_up_by"):
                if key in args:
                    _day(args[key])
            customer_id = self._next_id("crm_data", "customer_id")
            row = {"assigned_to_email": args["assigned_to_email"].lower(), "customer_name": args["customer_name"], "customer_email": args.get("customer_email"), "customer_phone": args.get("customer_phone"), "last_contact_date": args.get("last_contact_date"), "product_interest": product, "status": status, "follow_up_by": args.get("follow_up_by"), "notes": args.get("notes")}
            if row["customer_email"] is not None:
                row["customer_email"] = row["customer_email"].lower()
            self._state["crm_data"]["new"].append(row)
            self._new_ids["crm_data"].append(customer_id)
            return customer_id
        if operation == "delete_customer":
            return self._delete("crm_data", "customer_id", args["customer_id"], "Customer")
        if operation == "update_customer":
            row, _ = self._find("crm_data", "customer_id", args["customer_id"])
            fields = {"customer_name", "assigned_to_email", "customer_email", "customer_phone", "last_contact_date", "product_interest", "status", "notes", "follow_up_by"}
            field, value = args["field"], args["new_value"]
            if field not in fields:
                raise ValueError("Invalid customer field.")
            if field == "status":
                value = STATUS.get(value.lower())
                if value is None:
                    raise ValueError("Invalid customer status.")
            elif field == "product_interest":
                value = PRODUCT.get(value.lower())
                if value is None:
                    raise ValueError("Invalid product interest.")
            elif field in {"last_contact_date", "follow_up_by"}:
                value = _day(value)
            elif field in {"assigned_to_email", "customer_email"}:
                value = value.lower()
            row[field] = value
            return "Customer updated successfully."
        if operation == "search_customers":
            for key in ("last_contact_date_min", "last_contact_date_max", "follow_up_by_min", "follow_up_by_max"):
                if key in args:
                    _day(args[key])
            rows = self._records("crm_data", "customer_id")
            def matches(row: dict) -> bool:
                for key in ("customer_name", "customer_email"):
                    if key in args and args[key].lower() not in str(row.get(key) or "").lower():
                        return False
                for key in ("product_interest", "status", "assigned_to_email"):
                    if key in args and str(row.get(key) or "").lower() != args[key].lower():
                        return False
                for prefix, field in (("last_contact_date", "last_contact_date"), ("follow_up_by", "follow_up_by")):
                    value = row.get(field)
                    if prefix + "_min" in args and (value is None or value < args[prefix + "_min"]):
                        return False
                    if prefix + "_max" in args and (value is None or value > args[prefix + "_max"]):
                        return False
                return True
            rows = sorted(filter(matches, rows), key=lambda row: (row.get("last_contact_date") or "", row["customer_id"]), reverse=True)[:5]
            return _json(rows)
        raise ValueError(f"unknown tool 'customer_relationship_manager.{operation}'")

    def _project(self, operation: str, args: dict) -> Any:
        self._strings(args, set(args))
        if operation == "create_task":
            list_name = LIST.get(args["list_name"].lower())
            board = BOARD.get(args["board"].lower().replace("-", " "))
            if list_name is None or board is None:
                raise ValueError("Invalid list or board.")
            due = _day(args["due_date"])
            task_id = self._next_id("project_tasks", "task_id")
            self._state["project_tasks"]["new"].append({"task_name": args["task_name"], "assigned_to_email": args["assigned_to_email"].lower(), "list_name": list_name, "due_date": due, "board": board})
            self._new_ids["project_tasks"].append(task_id)
            return task_id
        if operation == "delete_task":
            return self._delete("project_tasks", "task_id", args["task_id"], "Task")
        if operation == "get_task_information_by_id":
            row, _ = self._find("project_tasks", "task_id", args["task_id"])
            result = dict(row, task_id=args["task_id"])
            field = args.get("field")
            if field is not None:
                if field not in {"task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"}:
                    raise ValueError("Invalid task field.")
                result = {field: result[field]}
            return _json(result)
        if operation == "update_task":
            row, _ = self._find("project_tasks", "task_id", args["task_id"])
            field, value = args["field"], args["new_value"]
            if field not in {"task_name", "assigned_to_email", "list_name", "due_date", "board"}:
                raise ValueError("Invalid task field.")
            if field == "list_name":
                value = LIST.get(value.lower())
                if value is None:
                    raise ValueError("Invalid list name.")
            elif field == "board":
                value = BOARD.get(value.lower().replace("-", " "))
                if value is None:
                    raise ValueError("Invalid board.")
            elif field == "due_date":
                value = _day(value)
            elif field == "assigned_to_email":
                value = value.lower()
            row[field] = value
            return "Task updated successfully."
        if operation == "search_tasks":
            if "due_date" in args:
                _day(args["due_date"])
            rows = self._records("project_tasks", "task_id")
            def matches(row: dict) -> bool:
                if "task_name" in args and args["task_name"].lower() not in row["task_name"].lower():
                    return False
                for key in ("assigned_to_email", "list_name", "due_date", "board"):
                    if key not in args:
                        continue
                    wanted = args[key].lower()
                    if key in {"list_name", "board"}:
                        wanted = wanted.replace("-", " ")
                    if str(row[key]).lower() != wanted:
                        return False
                return True
            rows = sorted(filter(matches, rows), key=lambda row: (row["due_date"], row["task_id"]))[:200]
            return _json(rows)
        raise ValueError(f"unknown tool 'project_management.{operation}'")

    def _directory(self, args: dict) -> str:
        self._strings(args, {"name"})
        query = args["name"].lower().strip()
        result = [email for email in DIRECTORY if query in email.split("@")[0].replace(".", " ")]
        return _json(result)

    def _analytics(self, operation: str, args: dict) -> Any:
        self._strings(args, set(args))
        if operation == "create_plot":
            for key in ("time_min", "time_max"):
                if key in args:
                    _day(args[key])
            start = args.get("time_min", "2023-10-01")
            end = args.get("time_max", "2023-11-29")
            if start > end:
                raise ValueError("time_min must not be after time_max")
            value = args.get("value_to_plot", "total_visits")
            plot_type = args.get("plot_type", "line")
            if value not in PLOT_VALUES or plot_type not in PLOT_TYPES:
                raise ValueError("Invalid plot value or type.")
            path = f"plots/{start}_{end}_{value}_{plot_type}.png"
            self._state["plots_data"]["file_paths"].append(path)
            return path
        if operation == "get_visitor_information_by_id":
            if "visitor_id" not in args:
                raise ValueError("missing required argument(s): visitor_id")
            raise ValueError("Analytics visitor data is unavailable in this pre-state.")
        for key in ("time_min", "time_max"):
            if key in args:
                _day(args[key])
        start = args.get("time_min", "2023-10-01")
        end = args.get("time_max", "2023-11-29")
        if start > end:
            raise ValueError("time_min must not be after time_max")
        known_visits = {"2023-11-20": 13, "2023-11-21": 11, "2023-11-22": 10, "2023-11-23": 7, "2023-11-24": 9, "2023-11-25": 14, "2023-11-26": 6, "2023-11-27": 6, "2023-11-28": 19, "2023-11-29": 10}
        def ranged(values: dict[str, Any]) -> str:
            return _json({key: value for key, value in values.items() if start <= key <= end})
        if operation == "total_visits_count":
            return ranged(known_visits)
        if operation == "traffic_source_count":
            source = args.get("traffic_source", "direct")
            if source not in TRAFFIC:
                raise ValueError("Invalid traffic source.")
            raise ValueError("Traffic-source rows are unavailable in this pre-state.")
        if operation == "engaged_users_count":
            return ranged({"2023-09-10": 0})
        if operation == "get_average_session_duration":
            return ranged({"2023-10-03": 42.0, "2023-10-17": 40.0, "2023-11-27": 20.0})
        raise ValueError(f"unknown tool 'analytics.{operation}'")
