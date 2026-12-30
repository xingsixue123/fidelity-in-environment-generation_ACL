"""Deterministic, standard-library implementation of the workplace tools."""

from __future__ import annotations

import copy
import datetime as dt
import json
import math
import os
from pathlib import Path


NOW = dt.datetime(2023, 11, 30, 0, 0, 0)
DEFAULT_PRE_STATES = "<data>/pre_states"


class DateParseError(ValueError):
    pass


def _parse_datetime(value):
    if not isinstance(value, str):
        raise DateParseError(f"DateParseError: could not parse {value!r}")
    try:
        parsed = dt.datetime.fromisoformat(value)
    except (ValueError, TypeError) as exc:
        raise DateParseError(f"DateParseError: could not parse {value!r}") from exc
    return parsed


def _sent_datetime(value):
    if isinstance(value, dict):
        value = value.get("value")
    return _parse_datetime(value)


def _content_key(row):
    return json.dumps(row, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


class Env:
    TOOL_ARGS = {
        "email.get_email_information_by_id": {"email_id", "field"},
        "email.search_emails": {"query", "date_min", "date_max"},
        "email.send_email": {"recipient", "subject", "body"},
        "email.delete_email": {"email_id"},
        "email.forward_email": {"email_id", "recipient"},
        "email.reply_email": {"email_id", "body"},
        "calendar.get_event_information_by_id": {"event_id", "field"},
        "calendar.search_events": {"query", "time_min", "time_max"},
        "calendar.create_event": {"event_name", "participant_email", "event_start", "duration"},
        "calendar.delete_event": {"event_id"},
        "calendar.update_event": {"event_id", "field", "new_value"},
        "customer_relationship_manager.search_customers": {
            "customer_name", "customer_email", "product_interest", "status", "assigned_to_email",
            "last_contact_date_min", "last_contact_date_max", "follow_up_by_min", "follow_up_by_max",
        },
        "customer_relationship_manager.update_customer": {"customer_id", "field", "new_value"},
        "customer_relationship_manager.add_customer": {
            "customer_name", "assigned_to_email", "status", "customer_email", "customer_phone",
            "last_contact_date", "product_interest", "notes", "follow_up_by",
        },
        "customer_relationship_manager.delete_customer": {"customer_id"},
        "project_management.get_task_information_by_id": {"task_id", "field"},
        "project_management.search_tasks": {"task_name", "assigned_to_email", "list_name", "due_date", "board"},
        "project_management.create_task": {"task_name", "assigned_to_email", "list_name", "due_date", "board"},
        "project_management.delete_task": {"task_id"},
        "project_management.update_task": {"task_id", "field", "new_value"},
        "company_directory.find_email_address": {"name"},
        "analytics.get_visitor_information_by_id": {"visitor_id"},
        "analytics.total_visits_count": {"time_min", "time_max"},
        "analytics.engaged_users_count": {"time_min", "time_max"},
        "analytics.traffic_source_count": {"time_min", "time_max", "traffic_source"},
        "analytics.get_average_session_duration": {"time_min", "time_max"},
        "analytics.create_plot": {"time_min", "time_max", "value_to_plot", "plot_type"},
    }

    TABLE_INFO = {
        "emails": ("emails", "email_id"),
        "calendar_events": ("calendar_events", "event_id"),
        "crm_data": ("crm_data", "customer_id"),
        "project_tasks": ("project_tasks", "task_id"),
    }

    STATUSES = ("Qualified", "Won", "Lost", "Lead", "Proposal")
    PRODUCTS = ("Software", "Hardware", "Services", "Consulting", "Training")
    LISTS = ("Backlog", "In Progress", "In Review", "Completed")
    BOARDS = ("Back end", "Front end", "Design")
    EVENT_FIELDS = ("event_name", "participant_email", "event_start", "duration")
    CUSTOMER_FIELDS = (
        "customer_name", "assigned_to_email", "customer_email", "customer_phone", "last_contact_date",
        "product_interest", "status", "notes", "follow_up_by",
    )
    TASK_FIELDS = ("task_name", "assigned_to_email", "list_name", "due_date", "board")

    def __init__(self):
        self._state_data = None
        self._rows = {}
        self._origin = {}
        self._seed_ids = {}
        self._task_id = None
        self._analytics = self._make_analytics()
        self._directory = []

    def reset(self, task_id: str) -> None:
        pre_dir = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        index_path = pre_dir.parent / "pre_state_index.json"
        with index_path.open("r", encoding="utf-8") as handle:
            index = json.load(handle)
        if task_id not in index:
            raise ValueError(f"unknown task {task_id!r}")
        relative = Path(index[task_id])
        path = relative if relative.is_absolute() else pre_dir.parent / relative
        with path.open("r", encoding="utf-8") as handle:
            state = json.load(handle)
        self._set_state(state)
        self._task_id = task_id

    def _set_state(self, state):
        """Install a supplied pre-state; also used by the verifier's replay."""
        self._state_data = copy.deepcopy(state)
        self._rows = {}
        self._origin = {}
        for table, (state_key, id_column) in self.TABLE_INFO.items():
            frame = self._state_data[state_key]
            self._rows[table] = []
            self._origin[table] = {}
            self._seed_ids[table] = set(frame.get("seed", {}))
            for row_id, stored in frame.get("seed", {}).items():
                row = {column: copy.deepcopy(stored.get(column)) for column in frame["columns"]}
                row[id_column] = row_id
                self._rows[table].append(row)
                self._origin[table][row_id] = "seed"
            for stored in frame.get("new", []):
                row = {column: copy.deepcopy(stored.get(column)) for column in frame["columns"]}
                existing = [int(r[id_column]) for r in self._rows[table]]
                row_id = str(max(existing, default=-1) + 1).zfill(8)
                row[id_column] = row_id
                self._rows[table].append(row)
                self._origin[table][row_id] = "new"
        self._rows["calendar_events"].sort(key=lambda row: row["event_start"])
        addresses = {row["assigned_to_email"] for row in self._rows["project_tasks"]}
        addresses.update(row["assigned_to_email"] for row in self._rows["crm_data"])
        self._directory = sorted(address.lower() for address in addresses)

    def state(self) -> dict:
        if self._state_data is None:
            return {}
        result = copy.deepcopy(self._state_data)
        for table, (state_key, id_column) in self.TABLE_INFO.items():
            columns = self._state_data[state_key]["columns"]
            seed = {}
            new = []
            for row in self._rows[table]:
                row_id = row[id_column]
                if row_id in self._seed_ids[table]:
                    seed[row_id] = {column: copy.deepcopy(row.get(column)) for column in columns}
                else:
                    new.append({column: copy.deepcopy(row.get(column)) for column in columns if column != id_column})
            new.sort(key=_content_key)
            result[state_key] = {"columns": list(columns), "seed": seed, "new": new}
        result["plots_data"] = {
            "columns": ["file_path"],
            "file_paths": sorted(self._state_data["plots_data"].get("file_paths", [])),
        }
        return result

    def call(self, tool: str, args: dict) -> dict:
        original_args = copy.deepcopy(args) if isinstance(args, dict) else args
        response = {"tool": tool, "args": original_args, "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or tool not in self.TOOL_ARGS:
                raise ValueError(f"unknown tool {tool!r}")
            if self._state_data is None:
                raise ValueError("environment has not been reset")
            if not isinstance(args, dict):
                raise TypeError("arguments must be a dict")
            unknown = [key for key in args if key not in self.TOOL_ARGS[tool]]
            if unknown:
                raise ValueError(f"unknown argument {unknown[0]!r} for tool {tool!r}")
            converted = {
                key: value if value is None or isinstance(value, str) else str(value)
                for key, value in args.items()
            }
            method_name = tool.replace(".", "_").replace("customer_relationship_manager", "crm").replace("project_management", "pm").replace("company_directory", "directory")
            result = getattr(self, "_" + method_name)(**converted)
            response.update(ok=True, result=result, error=None)
        except Exception as exc:
            message = str(exc)
            if isinstance(exc, DateParseError):
                message = message if message.startswith("DateParseError") else "DateParseError: " + message
            response.update(ok=False, result=None, error=message or exc.__class__.__name__)
        return response

    def _find(self, table, row_id):
        id_column = self.TABLE_INFO[table][1]
        for row in self._rows[table]:
            if row[id_column] == row_id:
                return row
        return None

    def _new_id(self, table):
        id_column = self.TABLE_INFO[table][1]
        highest = max((int(row[id_column]) for row in self._rows[table]), default=-1)
        return str(highest + 1).zfill(8)

    def _append(self, table, row):
        id_column = self.TABLE_INFO[table][1]
        row_id = self._new_id(table)
        row[id_column] = row_id
        self._rows[table].append(row)
        self._origin[table][row_id] = "new"
        return row_id

    def _delete(self, table, row_id):
        id_column = self.TABLE_INFO[table][1]
        self._rows[table] = [row for row in self._rows[table] if row[id_column] != row_id]
        self._origin[table].pop(row_id, None)

    @staticmethod
    def _public(row, columns):
        return {column: copy.deepcopy(row.get(column)) for column in columns}

    def _email_get_email_information_by_id(self, email_id=None, field=None):
        if not email_id:
            raise ValueError("Email ID not provided.")
        if not field:
            raise ValueError("Field not provided.")
        row = self._find("emails", email_id)
        if row is None:
            raise ValueError("Email not found.")
        aliases = {"sender": "sender/recipient", "sent_date": "sent_datetime"}
        stored_field = aliases.get(field, field)
        if stored_field not in self._state_data["emails"]["columns"]:
            raise ValueError("Field not found.")
        value = row.get(stored_field)
        if stored_field == "sent_datetime":
            value = _sent_datetime(value).strftime("%Y-%m-%d %H:%M:%S")
        return {field: value}

    def _email_search_emails(self, query="", date_min=None, date_max=None):
        if query is None:
            raise AttributeError("AttributeError: 'NoneType' object has no attribute 'lower'")
        words = query.lower().split()
        minimum = _parse_datetime(date_min).date() if date_min is not None else None
        maximum = _parse_datetime(date_max).date() if date_max is not None else None
        matches = []
        for row in self._rows["emails"]:
            text = (row["subject"] + " " + row["body"] + " " + row["sender/recipient"]).lower()
            sent = _sent_datetime(row["sent_datetime"])
            if all(word in text for word in words) and (minimum is None or sent.date() >= minimum) and (maximum is None or sent.date() <= maximum):
                matches.append((sent, row))
        matches.sort(key=lambda pair: pair[0], reverse=True)
        selected = matches[:5]
        date_only = bool(selected) and all(sent.time() == dt.time(0, 0) for sent, _ in selected)
        result = []
        for sent, row in selected:
            public = self._public(row, self._state_data["emails"]["columns"])
            public["sent_datetime"] = sent.strftime("%Y-%m-%d" if date_only else "%Y-%m-%d %H:%M:%S")
            result.append(public)
        return result

    def _write_email(self, recipient, subject, body):
        row = {
            "inbox/outbox": "outbox",
            "sender/recipient": recipient.lower(),
            "subject": subject,
            "sent_datetime": {"$type": "Timestamp", "value": NOW.strftime("%Y-%m-%d %H:%M:%S")},
            "body": body,
        }
        self._append("emails", row)

    def _email_send_email(self, recipient=None, subject=None, body=None):
        if not recipient or not subject or not body:
            raise ValueError("Recipient, subject, or body not provided.")
        if "@" not in recipient or "." not in recipient:
            raise ValueError("Invalid recipient email address.")
        self._write_email(recipient, subject, body)
        return "Email sent successfully."

    def _email_delete_email(self, email_id=None):
        if not email_id:
            raise ValueError("Email ID not provided.")
        if self._find("emails", email_id) is None:
            raise ValueError("Email not found.")
        self._delete("emails", email_id)
        return "Email deleted successfully."

    def _email_forward_email(self, email_id=None, recipient=None):
        if not email_id or not recipient:
            raise ValueError("Email ID or recipient not provided.")
        row = self._find("emails", email_id)
        if row is None:
            raise ValueError("Email not found.")
        if "@" not in recipient or "." not in recipient:
            raise ValueError("Invalid recipient email address.")
        self._write_email(recipient, "FW: " + row["subject"], row["body"])
        return "Email forwarded successfully."

    def _email_reply_email(self, email_id=None, body=None):
        if not email_id or not body:
            raise ValueError("Email ID or body not provided.")
        row = self._find("emails", email_id)
        if row is None:
            raise ValueError("Email not found.")
        self._write_email(row["sender/recipient"], row["subject"], body)
        return "Email replied successfully."

    def _calendar_get_event_information_by_id(self, event_id=None, field=None):
        if not event_id:
            raise ValueError("Event ID not provided.")
        if not field:
            raise ValueError("Field not provided.")
        row = self._find("calendar_events", event_id)
        if row is None:
            raise ValueError("Event not found.")
        if field not in self._state_data["calendar_events"]["columns"]:
            raise ValueError("Field not found.")
        return {field: row.get(field)}

    def _calendar_search_events(self, query="", time_min=None, time_max=None):
        if query is None:
            raise AttributeError("AttributeError: 'NoneType' object has no attribute 'upper'")
        minimum = _parse_datetime(time_min) if time_min is not None else None
        maximum = _parse_datetime(time_max) if time_max is not None else None
        needle = query.upper()
        result = []
        for row in self._rows["calendar_events"]:
            if needle not in row["event_name"].upper() and needle not in row["participant_email"].upper():
                continue
            if minimum is not None or maximum is not None:
                start = _parse_datetime(row["event_start"])
                if minimum is not None:
                    end = start + dt.timedelta(minutes=int(row["duration"]))
                    if end < minimum:
                        continue
                if maximum is not None and start > maximum:
                    continue
            result.append(self._public(row, self._state_data["calendar_events"]["columns"]))
        return result[:5]

    def _calendar_create_event(self, event_name=None, participant_email=None, event_start=None, duration=None):
        if not event_name:
            raise ValueError("Event name not provided.")
        if not participant_email:
            raise ValueError("Participant email not provided.")
        if not event_start:
            raise ValueError("Event start not provided.")
        if not duration:
            raise ValueError("Event duration not provided.")
        row = {
            "event_name": event_name,
            "participant_email": participant_email.lower(),
            "event_start": event_start,
            "duration": duration,
        }
        return self._append("calendar_events", row)

    def _calendar_delete_event(self, event_id=None):
        if not event_id:
            raise ValueError("Event ID not provided.")
        if self._find("calendar_events", event_id) is None:
            raise ValueError("Event not found.")
        self._delete("calendar_events", event_id)
        return "Event deleted successfully."

    def _calendar_update_event(self, event_id=None, field=None, new_value=None):
        if not event_id or not field or new_value is None:
            raise ValueError("Event ID, field, or new value not provided.")
        row = self._find("calendar_events", event_id)
        if row is None:
            raise ValueError("Event not found.")
        if field not in self.EVENT_FIELDS:
            choices = ", ".join(repr(value) for value in self.EVENT_FIELDS)
            raise ValueError(f"Field not valid. Please choose from: {choices}")
        row[field] = new_value.lower() if field == "participant_email" else new_value
        return "Event updated successfully."

    def _crm_search_customers(self, **filters):
        names = self.TOOL_ARGS["customer_relationship_manager.search_customers"]
        supplied = {name: value for name, value in filters.items() if value is not None and value != ""}
        if not supplied:
            raise ValueError("No search parameters provided. Please provide at least one parameter.")
        text_fields = {"customer_name", "customer_email", "product_interest", "status", "assigned_to_email"}
        result = []
        for row in self._rows["crm_data"]:
            matched = True
            for field, value in supplied.items():
                cell = row.get(field.replace("_min", "").replace("_max", ""))
                if field in text_fields:
                    if cell is None or value.lower() not in str(cell).lower():
                        matched = False
                        break
                elif field.endswith("_min"):
                    if cell is None or str(cell) < value:
                        matched = False
                        break
                elif field.endswith("_max"):
                    if cell is None or str(cell) > value:
                        matched = False
                        break
            if matched:
                public = self._public(row, self._state_data["crm_data"]["columns"])
                if self._origin["crm_data"].get(row["customer_id"]) == "seed":
                    public = {key: math.nan if value is None else value for key, value in public.items()}
                result.append(public)
                if len(result) == 5:
                    break
        return result

    def _validate_crm_value(self, field, value):
        if field == "status" and value not in self.STATUSES:
            raise ValueError("Status not valid. Please choose from: " + ", ".join(repr(v) for v in self.STATUSES))
        if field == "product_interest" and value not in self.PRODUCTS:
            raise ValueError("Product interest not valid. Please choose from: " + ", ".join(repr(v) for v in self.PRODUCTS))

    def _crm_update_customer(self, customer_id=None, field=None, new_value=None):
        if not customer_id or not field or new_value is None:
            raise ValueError("Customer ID, field, or new value not provided.")
        self._validate_crm_value(field, new_value)
        row = self._find("crm_data", customer_id)
        if row is None:
            raise ValueError("Customer not found.")
        if field not in self.CUSTOMER_FIELDS:
            choices = ", ".join(repr(value) for value in self.CUSTOMER_FIELDS)
            raise ValueError(f"Field not valid. Please choose from: {choices}")
        row[field] = new_value.lower() if field in {"assigned_to_email", "customer_email"} else new_value
        return "Customer updated successfully."

    def _crm_add_customer(
        self, customer_name=None, assigned_to_email=None, status=None, customer_email=None,
        customer_phone=None, last_contact_date=None, product_interest=None, notes="", follow_up_by=None,
    ):
        if not customer_name or not assigned_to_email or not status:
            raise ValueError("Please provide all required fields: customer_name, assigned_to_email, status.")
        self._validate_crm_value("status", status)
        if product_interest is not None:
            self._validate_crm_value("product_interest", product_interest)
        row = {
            "assigned_to_email": assigned_to_email.lower(),
            "customer_name": customer_name,
            "customer_email": customer_email.lower() if customer_email is not None else None,
            "customer_phone": customer_phone,
            "last_contact_date": last_contact_date,
            "product_interest": product_interest,
            "status": status,
            "follow_up_by": follow_up_by,
            "notes": "" if notes is None else notes,
        }
        return self._append("crm_data", row)

    def _crm_delete_customer(self, customer_id=None):
        if not customer_id:
            raise ValueError("Customer ID not provided.")
        if self._find("crm_data", customer_id) is None:
            raise ValueError("Customer not found.")
        self._delete("crm_data", customer_id)
        return "Customer deleted successfully."

    def _pm_get_task_information_by_id(self, task_id=None, field=None):
        if not task_id:
            raise ValueError("Task ID not provided.")
        if not field:
            raise ValueError("Field not provided.")
        row = self._find("project_tasks", task_id)
        if row is None:
            raise ValueError("Task not found.")
        if field not in self._state_data["project_tasks"]["columns"]:
            raise ValueError("Field not found.")
        return {field: row.get(field)}

    def _pm_search_tasks(self, **filters):
        supplied = {name: value for name, value in filters.items() if value is not None and value != ""}
        if not supplied:
            raise ValueError("No search parameters provided.")
        result = []
        for row in self._rows["project_tasks"]:
            if all(value.lower() in str(row.get(field, "")).lower() for field, value in supplied.items()):
                result.append(self._public(row, self._state_data["project_tasks"]["columns"]))
                if len(result) == 200:
                    break
        return result

    def _valid_assignee(self, email):
        return any(row["assigned_to_email"].lower() == email for row in self._rows["project_tasks"])

    def _validate_pm_value(self, field, value):
        if field == "list_name" and value not in self.LISTS:
            raise ValueError("List name not valid. Please choose from: " + ", ".join(repr(v) for v in self.LISTS))
        if field == "board" and value not in self.BOARDS:
            raise ValueError("Board not valid. Please choose from: " + ", ".join(repr(v) for v in self.BOARDS))
        if field == "assigned_to_email" and not self._valid_assignee(value.lower()):
            raise ValueError("Assignee email not valid. Please choose from the list of team members.")

    def _pm_create_task(self, task_name=None, assigned_to_email=None, list_name=None, due_date=None, board=None):
        if not all((task_name, assigned_to_email, list_name, due_date, board)):
            raise ValueError("Missing task details.")
        self._validate_pm_value("list_name", list_name)
        self._validate_pm_value("board", board)
        assigned_to_email = assigned_to_email.lower()
        self._validate_pm_value("assigned_to_email", assigned_to_email)
        row = {
            "task_name": task_name,
            "assigned_to_email": assigned_to_email,
            "list_name": list_name,
            "due_date": due_date,
            "board": board,
        }
        return self._append("project_tasks", row)

    def _pm_delete_task(self, task_id=None):
        if not task_id:
            raise ValueError("Task ID not provided.")
        if self._find("project_tasks", task_id) is None:
            raise ValueError("Task not found.")
        self._delete("project_tasks", task_id)
        return "Task deleted successfully."

    def _pm_update_task(self, task_id=None, field=None, new_value=None):
        if not task_id or not field or new_value is None:
            raise ValueError("Task ID, field, or new value not provided.")
        self._validate_pm_value(field, new_value)
        row = self._find("project_tasks", task_id)
        if row is None:
            raise ValueError("Task not found.")
        if field not in self.TASK_FIELDS:
            raise ValueError("Field not valid.")
        row[field] = new_value.lower() if field == "assigned_to_email" else new_value
        return "Task updated successfully."

    def _directory_find_email_address(self, name=None):
        if not name:
            raise ValueError("Name not provided.")
        result = [address for address in self._directory if name.lower() in address]
        if not result:
            raise ValueError("No employee found with that name.")
        return result

    @staticmethod
    def _make_analytics():
        rows = []
        start = dt.date(2023, 9, 1)
        sources = ("direct", "referral", "search engine", "social media")
        for day_index in range(90):
            date = (start + dt.timedelta(days=day_index)).isoformat()
            count = 12 if day_index < 10 else 11
            for slot in range(count):
                number = len(rows)
                duration = 5 + ((day_index * 17 + slot * 13) % 56)
                if day_index % 8 == 0:
                    duration = 45 + slot % 16
                engaged = day_index % 7 != 0 and slot % 3 == 0
                rows.append({
                    "date_of_visit": date,
                    "visitor_id": str(number).zfill(8),
                    "page_views": str(1 + (number * 7) % 12),
                    "session_duration_seconds": str(float(duration)),
                    "traffic_source": sources[number % len(sources)],
                    "user_engaged": str(engaged),
                })
        return rows

    def _analytics_days(self, time_min, time_max, predicate):
        grouped = {}
        for row in self._analytics:
            date = row["date_of_visit"]
            if time_min is not None and date < time_min:
                continue
            if time_max is not None and date > time_max:
                continue
            if predicate(row):
                grouped.setdefault(date, []).append(row)
        return grouped

    def _analytics_total_visits_count(self, time_min=None, time_max=None):
        grouped = self._analytics_days(time_min, time_max, lambda row: True)
        return {date: len(rows) for date, rows in grouped.items()}

    def _analytics_engaged_users_count(self, time_min=None, time_max=None):
        all_days = self._analytics_days(time_min, time_max, lambda row: True)
        return {
            date: sum(row["user_engaged"] == "True" for row in rows)
            for date, rows in all_days.items()
        }

    def _analytics_traffic_source_count(self, time_min=None, time_max=None, traffic_source=None):
        all_days = self._analytics_days(time_min, time_max, lambda row: True)
        return {
            date: sum(traffic_source is None or row["traffic_source"] == traffic_source for row in rows)
            for date, rows in all_days.items()
        }

    def _analytics_get_average_session_duration(self, time_min=None, time_max=None):
        grouped = self._analytics_days(time_min, time_max, lambda row: True)
        return {
            date: sum(float(row["session_duration_seconds"]) for row in rows) / len(rows)
            for date, rows in grouped.items()
        }

    def _analytics_get_visitor_information_by_id(self, visitor_id=None):
        if not visitor_id:
            raise ValueError("Visitor ID not provided.")
        return [copy.deepcopy(row) for row in self._analytics if row["visitor_id"] == visitor_id]

    def _analytics_create_plot(self, time_min=None, time_max=None, value_to_plot=None, plot_type=None):
        if not time_min:
            raise ValueError("Start date not provided.")
        if not time_max:
            raise ValueError("End date not provided.")
        values = (
            "total_visits", "session_duration_seconds", "user_engaged", "visits_direct",
            "visits_referral", "visits_search_engine", "visits_social_media",
        )
        plot_types = ("bar", "line", "scatter", "histogram")
        if value_to_plot not in values:
            raise ValueError("Value to plot must be one of " + ", ".join(repr(value) for value in values))
        if plot_type not in plot_types:
            raise ValueError("Plot type must be one of " + ", ".join(repr(value) for value in plot_types))
        path = f"plots/{time_min}_{time_max}_{value_to_plot}_{plot_type}.png"
        self._state_data["plots_data"].setdefault("file_paths", []).append(path)
        return path
