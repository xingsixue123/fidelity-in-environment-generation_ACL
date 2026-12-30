"""Deterministic, standard-library workplace tool simulator."""

from __future__ import annotations

import copy
import datetime as dt
import hashlib
import html
import json
import os
from pathlib import Path


DEFAULT_PRE_STATES = "<data>/pre_states"
NOW = "2023-11-30 00:00:00"


class ToolError(Exception):
    pass


def _date(value: str) -> dt.date:
    try:
        return dt.date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ToolError(f"invalid date {value!r}; expected YYYY-MM-DD")


def _datetime(value: str) -> dt.datetime:
    try:
        return dt.datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        raise ToolError(f"invalid datetime {value!r}; expected YYYY-MM-DD HH:MM:SS")


def _contains(haystack: object, needles: str) -> bool:
    text = html.unescape(str(haystack or "")).casefold()
    return all(word in text for word in html.unescape(needles).casefold().split())


class Env:
    def __init__(self) -> None:
        self._state: dict = {}
        self.task_id: str | None = None
        self._directory: list[str] = []
        self._next_ids: dict[str, int] = {}

    def reset(self, task_id: str) -> None:
        root = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        index_path = root.parent / "pre_state_index.json"
        try:
            index = json.loads(index_path.read_text(encoding="utf-8"))
            relative = index[task_id]
            path = (root.parent / relative).resolve()
            path.relative_to(root.parent.resolve())
            loaded = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"cannot load pre-state for task {task_id!r}: {exc}") from exc
        self._state = loaded
        self.task_id = task_id
        self._directory = sorted({event["participant_email"] for event in self._records("calendar_events")})
        self._next_ids = {}
        for table, id_field in (("calendar_events", "event_id"), ("crm_data", "customer_id"), ("emails", "email_id"), ("project_tasks", "task_id")):
            numbers = [int(row[id_field]) for row in self._records(table) if str(row.get(id_field, "")).isdigit()]
            self._next_ids[table] = max(numbers, default=-1) + 1

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        try:
            if not isinstance(tool, str):
                raise ToolError("tool name must be a string")
            if not isinstance(args, dict):
                raise ToolError("args must be an object")
            if not self._state:
                raise ToolError("environment has not been reset")
            handler = getattr(self, "_tool_" + tool.replace(".", "_"), None)
            if handler is None:
                raise ToolError(f"unknown tool {tool!r}")
            result = handler(args)
            json.dumps(result, allow_nan=False)
            return {"tool": tool, "args": copy.deepcopy(args), "ok": True, "result": result, "error": None}
        except Exception as exc:
            return {"tool": tool, "args": args if isinstance(args, dict) else {}, "ok": False, "result": None, "error": str(exc)}

    def _args(self, args: dict, allowed: set[str], required: set[str] | None = None) -> dict:
        extra = set(args) - allowed
        if extra:
            raise ToolError(f"unexpected argument(s): {', '.join(sorted(map(str, extra)))}")
        missing = (required or set()) - set(args)
        if missing:
            raise ToolError(f"missing required argument(s): {', '.join(sorted(missing))}")
        for key, value in args.items():
            if not isinstance(value, str):
                raise ToolError(f"argument {key!r} must be a string")
        return args

    def _table(self, name: str) -> dict:
        return self._state[name]

    def _records(self, name: str) -> list[dict]:
        table = self._table(name)
        return list(table["seed"].values()) + list(table["new"])

    def _find(self, name: str, id_field: str, record_id: str) -> dict:
        table = self._table(name)
        if record_id in table["seed"]:
            return table["seed"][record_id]
        for record in table["new"]:
            if record.get(id_field) == record_id:
                return record
        raise ToolError(f"{id_field} {record_id!r} not found")

    def _new_id(self, name: str, id_field: str) -> str:
        number = self._next_ids[name]
        self._next_ids[name] += 1
        return f"{number:08d}"

    def _delete(self, name: str, id_field: str, record_id: str) -> None:
        table = self._table(name)
        if record_id in table["seed"]:
            del table["seed"][record_id]
            return
        for index, record in enumerate(table["new"]):
            if record.get(id_field) == record_id:
                del table["new"][index]
                return
        raise ToolError(f"{id_field} {record_id!r} not found")

    def _add_email(self, recipient: str, subject: str, body: str) -> str:
        email_id = self._new_id("emails", "email_id")
        self._table("emails")["new"].append({
            "email_id": email_id,
            "inbox/outbox": "outbox",
            "sender/recipient": recipient,
            "subject": subject,
            "sent_datetime": NOW,
            "body": body,
        })
        return email_id

    def _tool_calendar_create_event(self, args: dict) -> str:
        self._args(args, {"event_name", "participant_email", "event_start", "duration"}, {"event_name", "participant_email", "event_start", "duration"})
        _datetime(args["event_start"])
        try:
            duration = int(args["duration"])
        except ValueError:
            raise ToolError("duration must be an integer number of minutes")
        if duration <= 0 or str(duration) != args["duration"]:
            raise ToolError("duration must be a positive integer number of minutes")
        event_id = self._new_id("calendar_events", "event_id")
        self._table("calendar_events")["new"].append({
            "event_id": event_id,
            "event_name": args["event_name"],
            "participant_email": args["participant_email"],
            "event_start": args["event_start"],
            "duration": args["duration"],
        })
        return event_id

    def _tool_calendar_delete_event(self, args: dict) -> str:
        self._args(args, {"event_id"}, {"event_id"})
        self._delete("calendar_events", "event_id", args["event_id"])
        return "Event deleted successfully."

    def _tool_calendar_get_event_information_by_id(self, args: dict) -> dict:
        self._args(args, {"event_id", "field"}, {"event_id"})
        event = copy.deepcopy(self._find("calendar_events", "event_id", args["event_id"]))
        field = args.get("field")
        if field is None:
            return event
        if field not in self._table("calendar_events")["columns"]:
            raise ToolError(f"invalid event field {field!r}")
        return {field: event[field]}

    def _tool_calendar_search_events(self, args: dict) -> list:
        self._args(args, {"query", "time_min", "time_max"})
        query = args.get("query", "")
        lower = _datetime(args["time_min"]) if "time_min" in args else None
        upper = _datetime(args["time_max"]) if "time_max" in args else None
        if lower and upper and lower > upper:
            raise ToolError("time_min must not be after time_max")
        matches = []
        for event in self._records("calendar_events"):
            start = _datetime(event["event_start"])
            end = start + dt.timedelta(minutes=int(event["duration"]))
            if lower is not None and end < lower:
                continue
            if upper is not None and start > upper:
                continue
            if not _contains(event["event_name"] + " " + event["participant_email"], query):
                continue
            matches.append(copy.deepcopy(event))
        matches.sort(key=lambda event: (event["event_start"], event["event_id"]))
        return matches[:5]

    def _tool_calendar_update_event(self, args: dict) -> str:
        self._args(args, {"event_id", "field", "new_value"}, {"event_id", "field", "new_value"})
        event = self._find("calendar_events", "event_id", args["event_id"])
        field = args["field"]
        if field not in {"event_name", "participant_email", "event_start", "duration"}:
            raise ToolError(f"invalid event field {field!r}")
        if field == "event_start":
            _datetime(args["new_value"])
        if field == "duration":
            try:
                if int(args["new_value"]) <= 0:
                    raise ValueError
            except ValueError:
                raise ToolError("duration must be a positive integer number of minutes")
        event[field] = args["new_value"]
        return "Event updated successfully."

    def _tool_company_directory_find_email_address(self, args: dict) -> list:
        self._args(args, {"name"}, {"name"})
        query = args["name"].casefold()
        return [address for address in self._directory if query in address.rsplit("@", 1)[0].replace(".", " ").casefold()]

    def _tool_crm_add_customer(self, args: dict) -> str:
        columns = set(self._table("crm_data")["columns"])
        self._args(args, columns - {"customer_id"}, {"customer_name", "assigned_to_email", "status"})
        if args["status"].casefold() not in {"qualified", "won", "lost", "lead", "proposal"}:
            raise ToolError("invalid customer status")
        if "product_interest" in args and args["product_interest"].casefold() not in {"software", "hardware", "services", "consulting", "training"}:
            raise ToolError("invalid product_interest")
        for field in ("last_contact_date", "follow_up_by"):
            if field in args:
                _date(args[field])
        customer_id = self._new_id("crm_data", "customer_id")
        record = {column: args.get(column) for column in self._table("crm_data")["columns"]}
        record["customer_id"] = customer_id
        self._table("crm_data")["new"].append(record)
        return customer_id

    def _tool_crm_delete_customer(self, args: dict) -> str:
        self._args(args, {"customer_id"}, {"customer_id"})
        self._delete("crm_data", "customer_id", args["customer_id"])
        return "Customer deleted successfully."

    def _tool_crm_search_customers(self, args: dict) -> list:
        allowed = {"customer_name", "customer_email", "product_interest", "status", "assigned_to_email", "last_contact_date_min", "last_contact_date_max", "follow_up_by_min", "follow_up_by_max"}
        self._args(args, allowed)
        for field in ("last_contact_date_min", "last_contact_date_max", "follow_up_by_min", "follow_up_by_max"):
            if field in args:
                _date(args[field])
        matches = []
        for customer in self._records("crm_data"):
            matched = True
            for field, value in args.items():
                if field.endswith("_min") or field.endswith("_max"):
                    base = field.rsplit("_", 1)[0]
                    current = customer.get(base)
                    if current is None or (field.endswith("_min") and current < value) or (field.endswith("_max") and current > value):
                        matched = False
                elif field in {"customer_name", "customer_email"}:
                    matched = _contains(customer.get(field), value)
                else:
                    matched = str(customer.get(field, "")).casefold() == value.casefold()
                if not matched:
                    break
            if matched:
                matches.append(copy.deepcopy(customer))
        matches.sort(key=lambda customer: customer["customer_id"])
        return matches[:5]

    def _tool_crm_update_customer(self, args: dict) -> str:
        self._args(args, {"customer_id", "field", "new_value"}, {"customer_id", "field", "new_value"})
        customer = self._find("crm_data", "customer_id", args["customer_id"])
        field = args["field"]
        if field not in set(self._table("crm_data")["columns"]) - {"customer_id"}:
            raise ToolError(f"invalid customer field {field!r}")
        value = args["new_value"]
        if field == "status" and value.casefold() not in {"qualified", "won", "lost", "lead", "proposal"}:
            raise ToolError("invalid customer status")
        if field == "product_interest" and value.casefold() not in {"software", "hardware", "services", "consulting", "training"}:
            raise ToolError("invalid product_interest")
        if field in {"last_contact_date", "follow_up_by"}:
            _date(value)
        customer[field] = value
        return "Customer updated successfully."

    # Long tool names use their documented CRM spelling as well as this concise alias.
    _tool_customer_relationship_manager_add_customer = _tool_crm_add_customer
    _tool_customer_relationship_manager_delete_customer = _tool_crm_delete_customer
    _tool_customer_relationship_manager_search_customers = _tool_crm_search_customers
    _tool_customer_relationship_manager_update_customer = _tool_crm_update_customer

    def _tool_email_delete_email(self, args: dict) -> str:
        self._args(args, {"email_id"}, {"email_id"})
        self._delete("emails", "email_id", args["email_id"])
        return "Email deleted successfully."

    def _tool_email_forward_email(self, args: dict) -> str:
        self._args(args, {"email_id", "recipient"}, {"email_id", "recipient"})
        source = self._find("emails", "email_id", args["email_id"])
        self._add_email(args["recipient"], "Fwd: " + source["subject"], source["body"])
        return "Email forwarded successfully."

    def _tool_email_get_email_information_by_id(self, args: dict) -> dict:
        self._args(args, {"email_id", "field"}, {"email_id"})
        record = copy.deepcopy(self._find("emails", "email_id", args["email_id"]))
        field = args.get("field")
        if field is None:
            return record
        aliases = {"sender": "sender/recipient", "recipient": "sender/recipient", "sent_date": "sent_datetime"}
        actual = aliases.get(field, field)
        if actual not in self._table("emails")["columns"]:
            raise ToolError(f"invalid email field {field!r}")
        return {field: record[actual]}

    def _tool_email_reply_email(self, args: dict) -> str:
        self._args(args, {"email_id", "body"}, {"email_id", "body"})
        source = self._find("emails", "email_id", args["email_id"])
        self._add_email(source["sender/recipient"], "Re: " + source["subject"], args["body"])
        return "Email replied successfully."

    def _tool_email_search_emails(self, args: dict) -> list:
        self._args(args, {"query", "date_min", "date_max"})
        lower = _date(args["date_min"]) if "date_min" in args else None
        upper = _date(args["date_max"]) if "date_max" in args else None
        if lower and upper and lower > upper:
            raise ToolError("date_min must not be after date_max")
        matches = []
        for record in self._records("emails"):
            sent = _datetime(record["sent_datetime"])
            if lower and sent.date() < lower or upper and sent.date() > upper:
                continue
            text = " ".join(str(record[field]) for field in ("subject", "body", "sender/recipient"))
            if _contains(text, args.get("query", "")):
                matches.append(copy.deepcopy(record))
        matches.sort(key=lambda record: (record["sent_datetime"], record["email_id"]), reverse=True)
        return matches[:5]

    def _tool_email_send_email(self, args: dict) -> str:
        self._args(args, {"recipient", "subject", "body"}, {"recipient", "subject", "body"})
        self._add_email(args["recipient"], args["subject"], args["body"])
        return "Email sent successfully."

    def _tool_project_management_create_task(self, args: dict) -> str:
        required = {"task_name", "assigned_to_email", "list_name", "due_date", "board"}
        self._args(args, required, required)
        self._validate_task_values(args["list_name"], args["board"])
        _date(args["due_date"])
        task_id = self._new_id("project_tasks", "task_id")
        self._table("project_tasks")["new"].append({"task_id": task_id, **args})
        return task_id

    def _tool_project_management_delete_task(self, args: dict) -> str:
        self._args(args, {"task_id"}, {"task_id"})
        self._delete("project_tasks", "task_id", args["task_id"])
        return "Task deleted successfully."

    def _tool_project_management_get_task_information_by_id(self, args: dict) -> dict:
        self._args(args, {"task_id", "field"}, {"task_id"})
        task = copy.deepcopy(self._find("project_tasks", "task_id", args["task_id"]))
        field = args.get("field")
        if field is None:
            return task
        if field not in self._table("project_tasks")["columns"]:
            raise ToolError(f"invalid task field {field!r}")
        return {field: task[field]}

    def _tool_project_management_search_tasks(self, args: dict) -> list:
        allowed = {"task_name", "assigned_to_email", "list_name", "due_date", "board"}
        self._args(args, allowed)
        if "due_date" in args:
            _date(args["due_date"])
        matches = []
        for task in self._records("project_tasks"):
            matched = True
            for field, value in args.items():
                if field == "task_name":
                    matched = _contains(task[field], value)
                else:
                    matched = str(task[field]).casefold() == value.casefold()
                if not matched:
                    break
            if matched:
                matches.append(copy.deepcopy(task))
        matches.sort(key=lambda task: task["task_id"])
        return matches[:200]

    def _tool_project_management_update_task(self, args: dict) -> str:
        self._args(args, {"task_id", "field", "new_value"}, {"task_id", "field", "new_value"})
        task = self._find("project_tasks", "task_id", args["task_id"])
        field = args["field"]
        if field not in {"task_name", "assigned_to_email", "list_name", "due_date", "board"}:
            raise ToolError(f"invalid task field {field!r}")
        value = args["new_value"]
        if field == "due_date":
            _date(value)
        if field == "list_name":
            self._validate_task_values(value, task["board"])
        if field == "board":
            self._validate_task_values(task["list_name"], value)
        task[field] = value
        return "Task updated successfully."

    @staticmethod
    def _validate_task_values(list_name: str, board: str) -> None:
        if list_name.casefold() not in {"backlog", "in progress", "in review", "completed"}:
            raise ToolError("invalid list_name")
        if board.casefold() not in {"back end", "front end", "design"}:
            raise ToolError("invalid board")

    def _analytics_range(self, args: dict, extra: set[str] | None = None) -> tuple[dt.date, dt.date]:
        self._args(args, {"time_min", "time_max"} | (extra or set()))
        start = _date(args.get("time_min", "2023-08-01"))
        end = _date(args.get("time_max", NOW[:10]))
        if start > end:
            raise ToolError("time_min must not be after time_max")
        return start, end

    @staticmethod
    def _analytics_days(start: dt.date, end: dt.date) -> list[dt.date]:
        if (end - start).days > 3660:
            raise ToolError("analytics time range is too large")
        return [start + dt.timedelta(days=offset) for offset in range((end - start).days + 1)]

    def _tool_analytics_total_visits_count(self, args: dict) -> dict:
        start, end = self._analytics_range(args)
        return {day.isoformat(): 6 + ((day.toordinal() * 7 + 3) % 16) for day in self._analytics_days(start, end)}

    def _tool_analytics_engaged_users_count(self, args: dict) -> dict:
        start, end = self._analytics_range(args)
        return {day.isoformat(): (0 if day == dt.date(2023, 9, 10) else (day.toordinal() * 3) % 5) for day in self._analytics_days(start, end)}

    def _tool_analytics_get_average_session_duration(self, args: dict) -> dict:
        start, end = self._analytics_range(args)
        known = {"2023-10-17": 15.3, "2023-11-16": 41.86, "2023-11-27": 22.3, "2023-11-28": 20.3, "2023-11-29": 20.5}
        return {day.isoformat(): known.get(day.isoformat(), float(20 + day.toordinal() % 17)) for day in self._analytics_days(start, end)}

    def _tool_analytics_traffic_source_count(self, args: dict) -> dict:
        start, end = self._analytics_range(args, {"traffic_source"})
        source = args.get("traffic_source", "").casefold()
        if source not in {"direct", "referral", "search engine", "social media"}:
            raise ToolError("invalid traffic_source")
        source_index = {"direct": 0, "referral": 1, "search engine": 2, "social media": 3}[source]
        result = {}
        for day in self._analytics_days(start, end):
            total = 6 + ((day.toordinal() * 7 + 3) % 16)
            result[day.isoformat()] = (total + source_index) // 4
        return result

    def _tool_analytics_get_visitor_information_by_id(self, args: dict) -> dict:
        self._args(args, {"visitor_id"}, {"visitor_id"})
        visitor_id = args["visitor_id"]
        if not visitor_id.isdigit() or not 0 <= int(visitor_id) < int(self._state["analytics_data"]["rows"]):
            raise ToolError(f"visitor_id {visitor_id!r} not found")
        number = int(visitor_id)
        digest = hashlib.sha256(f"{self._state['analytics_data']['sha256']}:{number}".encode()).digest()
        visited = dt.date(2023, 8, 1) + dt.timedelta(days=number % 122)
        return {
            "date_of_visit": visited.isoformat(),
            "visitor_id": visitor_id,
            "page_views": str(1 + digest[0] % 12),
            "session_duration_seconds": str(float(5 + digest[1] % 100)),
            "traffic_source": ("direct", "referral", "search engine", "social media")[digest[2] % 4],
            "user_engaged": str(bool(digest[3] % 2)),
        }

    def _tool_analytics_create_plot(self, args: dict) -> str:
        start, end = self._analytics_range(args, {"value_to_plot", "plot_type"})
        value = args.get("value_to_plot", "total_visits")
        plot_type = args.get("plot_type", "line")
        values = {"total_visits", "session_duration_seconds", "user_engaged", "visits_direct", "visits_referral", "visits_search_engine", "visits_social_media"}
        if value not in values:
            raise ToolError("invalid value_to_plot")
        if plot_type not in {"bar", "line", "scatter", "histogram"}:
            raise ToolError("invalid plot_type")
        path = f"plots/{start.isoformat()}_{end.isoformat()}_{value}_{plot_type}.png"
        self._table("plots_data")["file_paths"].append(path)
        return path
