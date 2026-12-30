"""Deterministic, in-memory implementation of the workplace tools."""

from __future__ import annotations

import copy
import datetime as dt
import json
import os
from pathlib import Path
from typing import Any, Callable


DEFAULT_PRE_STATES = "<data>/pre_states"
NOW = dt.datetime(2023, 11, 30, 0, 0, 0)
STATUSES = {"Qualified", "Won", "Lost", "Lead", "Proposal"}
PRODUCTS = {"Software", "Hardware", "Services", "Consulting", "Training"}
LISTS = {"Backlog", "In Progress", "In Review", "Completed"}
BOARDS = {"Back end", "Front end", "Design"}
TRAFFIC_SOURCES = {"direct", "referral", "search engine", "social media"}
PLOT_VALUES = {
    "total_visits", "session_duration_seconds", "user_engaged",
    "visits_direct", "visits_referral", "visits_search_engine", "visits_social_media",
}
PLOT_TYPES = {"bar", "line", "scatter", "histogram"}


class ToolError(ValueError):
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


def _duration(value: str) -> int:
    if not isinstance(value, str):
        raise ToolError("duration must be a string containing minutes")
    try:
        minutes = int(value)
    except ValueError:
        raise ToolError("duration must be an integer number of minutes")
    if minutes <= 0 or str(minutes) != value:
        raise ToolError("duration must be a positive integer number of minutes")
    return minutes


def _truthy(value: Any) -> bool:
    return value is True or (isinstance(value, (int, float)) and value != 0) or (
        isinstance(value, str) and value.strip().casefold() in {"true", "1", "yes"}
    )


class Env:
    def __init__(self) -> None:
        self._state = self._empty_state()
        self._task_id: str | None = None
        self._reset_error = "environment has not been reset"
        self._tools: dict[str, tuple[set[str], set[str], Callable[..., Any]]] = {
            "analytics.create_plot": (set(), {"time_min", "time_max", "value_to_plot", "plot_type"}, self._create_plot),
            "analytics.engaged_users_count": (set(), {"time_min", "time_max"}, self._engaged_users_count),
            "analytics.get_average_session_duration": (set(), {"time_min", "time_max"}, self._average_session_duration),
            "analytics.get_visitor_information_by_id": ({"visitor_id"}, {"visitor_id"}, self._visitor_information),
            "analytics.total_visits_count": (set(), {"time_min", "time_max"}, self._total_visits_count),
            "analytics.traffic_source_count": (set(), {"time_min", "time_max", "traffic_source"}, self._traffic_source_count),
            "calendar.create_event": ({"event_name", "participant_email", "event_start", "duration"}, {"event_name", "participant_email", "event_start", "duration"}, self._create_event),
            "calendar.delete_event": ({"event_id"}, {"event_id"}, self._delete_event),
            "calendar.get_event_information_by_id": ({"event_id"}, {"event_id", "field"}, self._event_information),
            "calendar.search_events": (set(), {"query", "time_min", "time_max"}, self._search_events),
            "calendar.update_event": ({"event_id", "field", "new_value"}, {"event_id", "field", "new_value"}, self._update_event),
            "company_directory.find_email_address": ({"name"}, {"name"}, self._find_email_address),
            "customer_relationship_manager.add_customer": ({"customer_name", "assigned_to_email", "status"}, {"customer_name", "assigned_to_email", "status", "customer_email", "customer_phone", "last_contact_date", "product_interest", "notes", "follow_up_by"}, self._add_customer),
            "customer_relationship_manager.delete_customer": ({"customer_id"}, {"customer_id"}, self._delete_customer),
            "customer_relationship_manager.search_customers": (set(), {"customer_name", "customer_email", "product_interest", "status", "assigned_to_email", "last_contact_date_min", "last_contact_date_max", "follow_up_by_min", "follow_up_by_max"}, self._search_customers),
            "customer_relationship_manager.update_customer": ({"customer_id", "field", "new_value"}, {"customer_id", "field", "new_value"}, self._update_customer),
            "email.delete_email": ({"email_id"}, {"email_id"}, self._delete_email),
            "email.forward_email": ({"email_id", "recipient"}, {"email_id", "recipient"}, self._forward_email),
            "email.get_email_information_by_id": ({"email_id"}, {"email_id", "field"}, self._email_information),
            "email.reply_email": ({"email_id", "body"}, {"email_id", "body"}, self._reply_email),
            "email.search_emails": (set(), {"query", "date_min", "date_max"}, self._search_emails),
            "email.send_email": ({"recipient", "subject", "body"}, {"recipient", "subject", "body"}, self._send_email),
            "project_management.create_task": ({"task_name", "assigned_to_email", "list_name", "due_date", "board"}, {"task_name", "assigned_to_email", "list_name", "due_date", "board"}, self._create_task),
            "project_management.delete_task": ({"task_id"}, {"task_id"}, self._delete_task),
            "project_management.get_task_information_by_id": ({"task_id"}, {"task_id", "field"}, self._task_information),
            "project_management.search_tasks": (set(), {"task_name", "assigned_to_email", "list_name", "due_date", "board"}, self._search_tasks),
            "project_management.update_task": ({"task_id", "field", "new_value"}, {"task_id", "field", "new_value"}, self._update_task),
        }

    @staticmethod
    def _empty_state() -> dict[str, Any]:
        return {
            "analytics_data": {"rows": 0, "sha256": None},
            "calendar_events": {"columns": ["event_id", "event_name", "participant_email", "event_start", "duration"], "new": [], "seed": {}},
            "crm_data": {"columns": ["customer_id", "assigned_to_email", "customer_name", "customer_email", "customer_phone", "last_contact_date", "product_interest", "status", "follow_up_by", "notes"], "new": [], "seed": {}},
            "directory_emails": {"rows": 0, "sha256": None},
            "emails": {"columns": ["email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"], "new": [], "seed": {}},
            "plots_data": {"columns": ["file_path"], "file_paths": []},
            "project_tasks": {"columns": ["task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"], "new": [], "seed": {}},
        }

    def reset(self, task_id: str) -> None:
        self._task_id = task_id if isinstance(task_id, str) else None
        self._state = self._empty_state()
        self._reset_error = None
        try:
            if not isinstance(task_id, str):
                raise ToolError("task_id must be a string")
            root = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)).resolve()
            index_path = root.parent / "pre_state_index.json"
            with index_path.open("r", encoding="utf-8") as handle:
                index = json.load(handle)
            relative = index[task_id]
            state_path = (root.parent / relative).resolve()
            if root.parent not in state_path.parents:
                raise ToolError("pre-state path escapes the specification directory")
            with state_path.open("r", encoding="utf-8") as handle:
                loaded = json.load(handle)
            if not isinstance(loaded, dict):
                raise ToolError("pre-state is not a JSON object")
            self._state = loaded
        except Exception as exc:
            self._state = self._empty_state()
            self._reset_error = f"could not reset task {task_id!r}: {exc}"

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": args, "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or tool not in self._tools:
                raise ToolError(f"unknown tool {tool!r}")
            if self._reset_error:
                raise ToolError(self._reset_error)
            if not isinstance(args, dict):
                raise ToolError("args must be a JSON object")
            required, allowed, function = self._tools[tool]
            if any(not isinstance(key, str) for key in args):
                raise ToolError("argument names must be strings")
            unknown = set(args) - allowed
            if unknown:
                raise ToolError(f"unknown argument(s): {', '.join(sorted(unknown))}")
            missing = required - set(args)
            if missing:
                raise ToolError(f"missing required argument(s): {', '.join(sorted(missing))}")
            for key, value in args.items():
                if not isinstance(value, str):
                    raise ToolError(f"argument {key!r} must be a string")
            result = function(**args)
            json.dumps(result, allow_nan=False)
            response.update(ok=True, result=result, error=None)
        except Exception as exc:
            response.update(ok=False, result=None, error=str(exc) or exc.__class__.__name__)
        return response

    def _records(self, section: str) -> list[dict]:
        data = self._state[section]
        return list(data.get("seed", {}).values()) + list(data.get("new", []))

    def _find(self, section: str, key: str, identifier: str) -> dict:
        for record in self._records(section):
            if record.get(key) == identifier:
                return record
        raise ToolError(f"{key} {identifier!r} was not found")

    def _delete(self, section: str, key: str, identifier: str, label: str) -> str:
        data = self._state[section]
        if identifier in data.get("seed", {}):
            del data["seed"][identifier]
            return f"{label} deleted successfully."
        for index, record in enumerate(data.get("new", [])):
            if record.get(key) == identifier:
                del data["new"][index]
                return f"{label} deleted successfully."
        raise ToolError(f"{key} {identifier!r} was not found")

    def _next_id(self, section: str, key: str) -> str:
        numbers = [int(record[key]) for record in self._records(section) if str(record.get(key, "")).isdigit()]
        number = max(numbers, default=-1) + 1
        if number > 99_999_999:
            raise ToolError("no more 8-digit IDs are available")
        return f"{number:08d}"

    @staticmethod
    def _query_match(query: str, text: str) -> bool:
        words = query.casefold().split()
        folded = text.casefold()
        return all(word in folded for word in words)

    def _analytics_rows(self) -> list[dict]:
        data = self._state.get("analytics_data", {})
        for key in ("data", "seed", "records", "rows"):
            value = data.get(key)
            if isinstance(value, list):
                return [row for row in value if isinstance(row, dict)]
            if isinstance(value, dict):
                return [row for row in value.values() if isinstance(row, dict)]
        return []

    def _analytics_range(self, time_min: str | None, time_max: str | None) -> tuple[dt.date | None, dt.date | None, list[dict]]:
        lower = _date(time_min) if time_min is not None else None
        upper = _date(time_max) if time_max is not None else None
        if lower and upper and lower > upper:
            raise ToolError("time_min must not be after time_max")
        rows = []
        for row in self._analytics_rows():
            try:
                day = _date(str(row["date_of_visit"]))
            except (KeyError, ToolError):
                continue
            if (lower is None or day >= lower) and (upper is None or day <= upper):
                rows.append(row)
        return lower, upper, rows

    @staticmethod
    def _date_keys(lower: dt.date | None, upper: dt.date | None, rows: list[dict]) -> list[str]:
        days = sorted({_date(str(row["date_of_visit"])) for row in rows})
        if lower is None:
            lower = days[0] if days else None
        if upper is None:
            upper = days[-1] if days else None
        if lower is None or upper is None:
            return []
        return [(lower + dt.timedelta(days=offset)).isoformat() for offset in range((upper - lower).days + 1)]

    def _aggregate(self, time_min: str | None, time_max: str | None, mode: str, source: str | None = None) -> dict[str, Any]:
        lower, upper, rows = self._analytics_range(time_min, time_max)
        result: dict[str, Any] = {}
        for key in self._date_keys(lower, upper, rows):
            selected = [row for row in rows if str(row.get("date_of_visit")) == key]
            if mode == "traffic":
                selected = [row for row in selected if str(row.get("traffic_source", "")).casefold() == source]
                result[key] = len(selected)
            elif mode == "visits":
                result[key] = len(selected)
            elif mode == "engaged":
                result[key] = sum(_truthy(row.get("user_engaged")) for row in selected)
            else:
                durations = []
                for row in selected:
                    try:
                        durations.append(float(row.get("session_duration_seconds", 0)))
                    except (TypeError, ValueError):
                        pass
                result[key] = sum(durations) / len(durations) if durations else 0.0
        return result

    def _engaged_users_count(self, time_min: str | None = None, time_max: str | None = None) -> dict:
        return self._aggregate(time_min, time_max, "engaged")

    def _average_session_duration(self, time_min: str | None = None, time_max: str | None = None) -> dict:
        return self._aggregate(time_min, time_max, "average")

    def _total_visits_count(self, time_min: str | None = None, time_max: str | None = None) -> dict:
        return self._aggregate(time_min, time_max, "visits")

    def _traffic_source_count(self, time_min: str | None = None, time_max: str | None = None, traffic_source: str | None = None) -> dict:
        if traffic_source not in TRAFFIC_SOURCES:
            raise ToolError(f"traffic_source must be one of {sorted(TRAFFIC_SOURCES)}")
        return self._aggregate(time_min, time_max, "traffic", traffic_source)

    def _visitor_information(self, visitor_id: str) -> dict:
        matches = [copy.deepcopy(row) for row in self._analytics_rows() if str(row.get("visitor_id")) == visitor_id]
        if not matches:
            raise ToolError(f"visitor_id {visitor_id!r} was not found")
        return matches[0] if len(matches) == 1 else {"visits": matches}

    def _create_plot(self, time_min: str | None = None, time_max: str | None = None, value_to_plot: str = "total_visits", plot_type: str = "bar") -> str:
        if value_to_plot not in PLOT_VALUES:
            raise ToolError(f"value_to_plot must be one of {sorted(PLOT_VALUES)}")
        if plot_type not in PLOT_TYPES:
            raise ToolError(f"plot_type must be one of {sorted(PLOT_TYPES)}")
        lower, upper, rows = self._analytics_range(time_min, time_max)
        if lower is None:
            dates = sorted(str(row.get("date_of_visit")) for row in rows)
            lower = _date(dates[0]) if dates else None
        if upper is None:
            dates = sorted(str(row.get("date_of_visit")) for row in rows)
            upper = _date(dates[-1]) if dates else None
        start = lower.isoformat() if lower else ""
        end = upper.isoformat() if upper else ""
        path = f"plots/{start}_{end}_{value_to_plot}_{plot_type}.png"
        self._state["plots_data"].setdefault("file_paths", []).append(path)
        return path

    def _create_event(self, event_name: str, participant_email: str, event_start: str, duration: str) -> str:
        if not event_name or not participant_email:
            raise ToolError("event_name and participant_email must not be empty")
        _datetime(event_start)
        _duration(duration)
        identifier = self._next_id("calendar_events", "event_id")
        self._state["calendar_events"].setdefault("new", []).append({
            "event_id": identifier, "event_name": event_name,
            "participant_email": participant_email, "event_start": event_start, "duration": duration,
        })
        return identifier

    def _delete_event(self, event_id: str) -> str:
        return self._delete("calendar_events", "event_id", event_id, "Event")

    def _event_information(self, event_id: str, field: str | None = None) -> dict:
        event = self._find("calendar_events", "event_id", event_id)
        if field is None:
            return copy.deepcopy(event)
        if field not in self._state["calendar_events"]["columns"]:
            raise ToolError(f"invalid event field {field!r}")
        return {field: copy.deepcopy(event.get(field))}

    def _search_events(self, query: str | None = None, time_min: str | None = None, time_max: str | None = None) -> list:
        lower = _datetime(time_min) if time_min is not None else None
        upper = _datetime(time_max) if time_max is not None else None
        if lower and upper and lower > upper:
            raise ToolError("time_min must not be after time_max")
        events = []
        for event in self._records("calendar_events"):
            start = _datetime(event["event_start"])
            end = start + dt.timedelta(minutes=int(event["duration"]))
            if lower is not None and end < lower:
                continue
            if upper is not None and start > upper:
                continue
            text = f"{event.get('event_name', '')} {event.get('participant_email', '')}"
            if query is not None and not self._query_match(query, text):
                continue
            events.append(copy.deepcopy(event))
        events.sort(key=lambda event: (event["event_start"], event["event_id"]))
        return events[:5]

    def _update_event(self, event_id: str, field: str, new_value: str) -> str:
        if field not in {"event_name", "participant_email", "event_start", "duration"}:
            raise ToolError(f"invalid event field {field!r}")
        if field == "event_start":
            _datetime(new_value)
        elif field == "duration":
            _duration(new_value)
        elif not new_value:
            raise ToolError(f"{field} must not be empty")
        self._find("calendar_events", "event_id", event_id)[field] = new_value
        return "Event updated successfully."

    def _find_email_address(self, name: str) -> list:
        if not name.strip():
            return []
        addresses = set()
        for section, field in (("calendar_events", "participant_email"), ("crm_data", "assigned_to_email"), ("emails", "sender/recipient"), ("project_tasks", "assigned_to_email")):
            for record in self._records(section):
                address = record.get(field)
                if isinstance(address, str) and address.casefold().endswith("@atlas.com"):
                    addresses.add(address)
        matches = []
        for address in addresses:
            local = address.split("@", 1)[0]
            full_name = local.replace(".", " ")
            if self._query_match(name, full_name):
                matches.append(address)
        return sorted(matches)

    def _add_customer(self, customer_name: str, assigned_to_email: str, status: str, customer_email: str | None = None, customer_phone: str | None = None, last_contact_date: str | None = None, product_interest: str | None = None, notes: str | None = None, follow_up_by: str | None = None) -> str:
        if not customer_name or not assigned_to_email:
            raise ToolError("customer_name and assigned_to_email must not be empty")
        if status not in STATUSES:
            raise ToolError(f"status must be one of {sorted(STATUSES)}")
        if product_interest is not None and product_interest not in PRODUCTS:
            raise ToolError(f"product_interest must be one of {sorted(PRODUCTS)}")
        if last_contact_date is not None:
            _date(last_contact_date)
        if follow_up_by is not None:
            _date(follow_up_by)
        identifier = self._next_id("crm_data", "customer_id")
        self._state["crm_data"].setdefault("new", []).append({
            "customer_id": identifier, "assigned_to_email": assigned_to_email,
            "customer_name": customer_name, "customer_email": customer_email,
            "customer_phone": customer_phone, "last_contact_date": last_contact_date,
            "product_interest": product_interest, "status": status,
            "follow_up_by": follow_up_by, "notes": notes,
        })
        return identifier

    def _delete_customer(self, customer_id: str) -> str:
        return self._delete("crm_data", "customer_id", customer_id, "Customer")

    def _search_customers(self, **filters: str) -> list:
        for key in ("last_contact_date_min", "last_contact_date_max", "follow_up_by_min", "follow_up_by_max"):
            if key in filters:
                _date(filters[key])
        if "status" in filters and filters["status"] not in STATUSES:
            raise ToolError("invalid status")
        if "product_interest" in filters and filters["product_interest"] not in PRODUCTS:
            raise ToolError("invalid product_interest")
        customers = []
        for customer in self._records("crm_data"):
            matched = True
            for key, value in filters.items():
                if key in {"customer_name", "customer_email"}:
                    matched = value.casefold() in str(customer.get(key) or "").casefold()
                elif key.endswith("_min"):
                    field = key[:-4]
                    matched = customer.get(field) is not None and customer[field] >= value
                elif key.endswith("_max"):
                    field = key[:-4]
                    matched = customer.get(field) is not None and customer[field] <= value
                else:
                    matched = str(customer.get(key) or "").casefold() == value.casefold()
                if not matched:
                    break
            if matched:
                customers.append(copy.deepcopy(customer))
        customers.sort(key=lambda customer: customer["customer_id"])
        return customers[:5]

    def _update_customer(self, customer_id: str, field: str, new_value: str) -> str:
        fields = set(self._state["crm_data"]["columns"]) - {"customer_id"}
        if field not in fields:
            raise ToolError(f"invalid customer field {field!r}")
        if field == "status" and new_value not in STATUSES:
            raise ToolError("invalid status")
        if field == "product_interest" and new_value not in PRODUCTS:
            raise ToolError("invalid product_interest")
        if field in {"last_contact_date", "follow_up_by"}:
            _date(new_value)
        if field in {"customer_name", "assigned_to_email"} and not new_value:
            raise ToolError(f"{field} must not be empty")
        self._find("crm_data", "customer_id", customer_id)[field] = new_value
        return "Customer updated successfully."

    def _new_email(self, recipient: str, subject: str, body: str) -> str:
        if not recipient:
            raise ToolError("recipient must not be empty")
        identifier = self._next_id("emails", "email_id")
        self._state["emails"].setdefault("new", []).append({
            "email_id": identifier, "inbox/outbox": "outbox", "sender/recipient": recipient,
            "subject": subject, "sent_datetime": NOW.strftime("%Y-%m-%d %H:%M:%S"), "body": body,
        })
        return identifier

    def _delete_email(self, email_id: str) -> str:
        return self._delete("emails", "email_id", email_id, "Email")

    def _forward_email(self, email_id: str, recipient: str) -> str:
        original = copy.deepcopy(self._find("emails", "email_id", email_id))
        self._new_email(recipient, original.get("subject", ""), original.get("body", ""))
        return "Email forwarded successfully."

    def _email_information(self, email_id: str, field: str | None = None) -> dict:
        email = self._find("emails", "email_id", email_id)
        if field is None:
            return copy.deepcopy(email)
        aliases = {"sender": "sender/recipient", "sent_date": "sent_datetime"}
        requested_field = field
        stored_field = aliases.get(field, field)
        if stored_field not in self._state["emails"]["columns"]:
            raise ToolError(f"invalid email field {field!r}")
        return {requested_field: copy.deepcopy(email.get(stored_field))}

    def _reply_email(self, email_id: str, body: str) -> str:
        original = copy.deepcopy(self._find("emails", "email_id", email_id))
        subject = original.get("subject", "")
        if not subject.casefold().startswith("re:"):
            subject = "Re: " + subject
        self._new_email(original.get("sender/recipient", ""), subject, body)
        return "Email replied successfully."

    def _search_emails(self, query: str | None = None, date_min: str | None = None, date_max: str | None = None) -> list:
        lower = _date(date_min) if date_min is not None else None
        upper = _date(date_max) if date_max is not None else None
        if lower and upper and lower > upper:
            raise ToolError("date_min must not be after date_max")
        emails = []
        for email in self._records("emails"):
            day = _date(email["sent_datetime"][:10])
            if lower is not None and day < lower:
                continue
            if upper is not None and day > upper:
                continue
            text = f"{email.get('subject', '')} {email.get('body', '')} {email.get('sender/recipient', '')}"
            if query is not None and not self._query_match(query, text):
                continue
            emails.append(copy.deepcopy(email))
        emails.sort(key=lambda email: (email["sent_datetime"], email["email_id"]), reverse=True)
        return emails[:5]

    def _send_email(self, recipient: str, subject: str, body: str) -> str:
        self._new_email(recipient, subject, body)
        return "Email sent successfully."

    def _create_task(self, task_name: str, assigned_to_email: str, list_name: str, due_date: str, board: str) -> str:
        if not task_name or not assigned_to_email:
            raise ToolError("task_name and assigned_to_email must not be empty")
        if list_name not in LISTS:
            raise ToolError(f"list_name must be one of {sorted(LISTS)}")
        if board not in BOARDS:
            raise ToolError(f"board must be one of {sorted(BOARDS)}")
        _date(due_date)
        identifier = self._next_id("project_tasks", "task_id")
        self._state["project_tasks"].setdefault("new", []).append({
            "task_id": identifier, "task_name": task_name, "assigned_to_email": assigned_to_email,
            "list_name": list_name, "due_date": due_date, "board": board,
        })
        return identifier

    def _delete_task(self, task_id: str) -> str:
        return self._delete("project_tasks", "task_id", task_id, "Task")

    def _task_information(self, task_id: str, field: str | None = None) -> dict:
        task = self._find("project_tasks", "task_id", task_id)
        if field is None:
            return copy.deepcopy(task)
        if field not in self._state["project_tasks"]["columns"]:
            raise ToolError(f"invalid task field {field!r}")
        return {field: copy.deepcopy(task.get(field))}

    def _search_tasks(self, **filters: str) -> list:
        if "due_date" in filters:
            _date(filters["due_date"])
        if "list_name" in filters and filters["list_name"] not in LISTS:
            raise ToolError("invalid list_name")
        if "board" in filters and filters["board"] not in BOARDS:
            raise ToolError("invalid board")
        tasks = []
        for task in self._records("project_tasks"):
            matched = True
            for key, value in filters.items():
                if key == "task_name":
                    matched = value.casefold() in str(task.get(key, "")).casefold()
                else:
                    matched = str(task.get(key, "")).casefold() == value.casefold()
                if not matched:
                    break
            if matched:
                tasks.append(copy.deepcopy(task))
        tasks.sort(key=lambda task: task["task_id"])
        return tasks[:200]

    def _update_task(self, task_id: str, field: str, new_value: str) -> str:
        if field not in {"task_name", "assigned_to_email", "list_name", "due_date", "board"}:
            raise ToolError(f"invalid task field {field!r}")
        if field == "list_name" and new_value not in LISTS:
            raise ToolError("invalid list_name")
        if field == "board" and new_value not in BOARDS:
            raise ToolError("invalid board")
        if field == "due_date":
            _date(new_value)
        if field in {"task_name", "assigned_to_email"} and not new_value:
            raise ToolError(f"{field} must not be empty")
        self._find("project_tasks", "task_id", task_id)[field] = new_value
        return "Task updated successfully."
