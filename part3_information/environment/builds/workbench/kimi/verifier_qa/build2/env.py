"""Deterministic, standard-library implementation of the workplace tools."""

from __future__ import annotations

import copy
import datetime as dt
import hashlib
import json
import os
import re
from pathlib import Path


DEFAULT_PRE_STATES = "<data>/pre_states"
NOW = "2023-11-30 00:00:00"
TABLES = ("calendar_events", "crm_data", "emails", "project_tasks")
STATUSES = {"Qualified", "Won", "Lost", "Lead", "Proposal"}
PRODUCTS = {"Software", "Hardware", "Services", "Consulting", "Training"}
LISTS = {"Backlog", "In Progress", "In Review", "Completed"}
BOARDS = {"Back end", "Front end", "Design"}
SOURCES = ("direct", "referral", "search engine", "social media")
PLOT_VALUES = {
    "total_visits", "session_duration_seconds", "user_engaged", "visits_direct",
    "visits_referral", "visits_search_engine", "visits_social_media",
}


def _date(value):
    if not isinstance(value, str):
        raise ValueError("date must be a string in YYYY-MM-DD format")
    parsed = dt.datetime.strptime(value, "%Y-%m-%d").date()
    if parsed.isoformat() != value:
        raise ValueError("date must use YYYY-MM-DD format")
    return parsed


def _datetime(value):
    if not isinstance(value, str):
        raise ValueError("datetime must be a string in YYYY-MM-DD HH:MM:SS format")
    parsed = dt.datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    if parsed.strftime("%Y-%m-%d %H:%M:%S") != value:
        raise ValueError("datetime must use YYYY-MM-DD HH:MM:SS format")
    return parsed


def _text(value, name, empty=False):
    if not isinstance(value, str) or (not empty and not value.strip()):
        raise ValueError(f"{name} must be a {'string' if empty else 'non-empty string'}")
    return value


def _timestamp(value):
    if isinstance(value, dict) and value.get("$type") == "Timestamp":
        return value.get("value")
    return value


class Env:
    def reset(self, task_id: str) -> None:
        root = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        index = json.loads((root.parent / "pre_state_index.json").read_text())
        if task_id not in index:
            raise ValueError(f"unknown task {task_id!r}")
        relative = Path(index[task_id])
        source = root / relative.name
        self._state = json.loads(source.read_text())
        self.task_id = task_id
        self._rows = {}
        self._created = {}
        self._initial_ids = {}
        for table in TABLES:
            seed = self._state[table].get("seed", {})
            self._rows[table] = copy.deepcopy(seed)
            id_field = {"calendar_events": "event_id", "crm_data": "customer_id", "emails": "email_id", "project_tasks": "task_id"}[table]
            for row in self._state[table].get("new", []):
                identifier = self._new_id(table)
                self._rows[table][identifier] = {id_field: identifier, **copy.deepcopy(row)}
            self._created[table] = set(self._rows[table]) - set(seed)
            self._initial_ids[table] = set(seed)
        self._analytics_rows = None

    def state(self) -> dict:
        result = copy.deepcopy(self._state)
        id_fields = {
            "calendar_events": "event_id", "crm_data": "customer_id",
            "emails": "email_id", "project_tasks": "task_id",
        }
        for table in TABLES:
            seed = {}
            new = []
            id_field = id_fields[table]
            for identifier, row in self._rows[table].items():
                if identifier in self._created[table] and identifier not in self._initial_ids[table]:
                    new.append({key: copy.deepcopy(value) for key, value in row.items() if key != id_field})
                else:
                    seed[identifier] = copy.deepcopy(row)
            new.sort(key=lambda row: json.dumps(row, sort_keys=True, ensure_ascii=False))
            result[table] = {"columns": list(self._state[table]["columns"]), "seed": seed, "new": new}
        return result

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": args, "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or tool not in self._handlers():
                raise ValueError(f"unknown tool {tool!r}")
            if not isinstance(args, dict):
                raise ValueError("args must be an object")
            allowed, required = self._arguments(tool)
            unknown = set(args) - allowed
            if unknown:
                raise ValueError(f"unknown argument(s): {', '.join(sorted(unknown))}")
            missing = required - set(args)
            if missing:
                raise ValueError(f"missing required argument(s): {', '.join(sorted(missing))}")
            result = self._handlers()[tool](args)
            response.update(ok=True, result=result, error=None)
        except Exception as exc:
            response.update(ok=False, result=None, error=str(exc) or exc.__class__.__name__)
        return response

    @staticmethod
    def _arguments(tool):
        common_time = {"time_min", "time_max"}
        specs = {
            "analytics.create_plot": (common_time | {"value_to_plot", "plot_type"}, set()),
            "analytics.engaged_users_count": (common_time, set()),
            "analytics.get_average_session_duration": (common_time, set()),
            "analytics.get_visitor_information_by_id": ({"visitor_id"}, {"visitor_id"}),
            "analytics.total_visits_count": (common_time, set()),
            "analytics.traffic_source_count": (common_time | {"traffic_source"}, {"traffic_source"}),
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
        return specs[tool]

    def _handlers(self):
        return {
            "analytics.create_plot": self._create_plot,
            "analytics.engaged_users_count": lambda args: self._aggregate(args, "engaged"),
            "analytics.get_average_session_duration": lambda args: self._aggregate(args, "duration"),
            "analytics.get_visitor_information_by_id": self._visitor,
            "analytics.total_visits_count": lambda args: self._aggregate(args, "visits"),
            "analytics.traffic_source_count": lambda args: self._aggregate(args, "source"),
            "calendar.create_event": self._create_event,
            "calendar.delete_event": lambda args: self._delete("calendar_events", "event_id", args, "Event"),
            "calendar.get_event_information_by_id": lambda args: self._get("calendar_events", "event_id", args),
            "calendar.search_events": self._search_events,
            "calendar.update_event": self._update_event,
            "company_directory.find_email_address": self._find_email,
            "customer_relationship_manager.add_customer": self._add_customer,
            "customer_relationship_manager.delete_customer": lambda args: self._delete("crm_data", "customer_id", args, "Customer"),
            "customer_relationship_manager.search_customers": self._search_customers,
            "customer_relationship_manager.update_customer": self._update_customer,
            "email.delete_email": lambda args: self._delete("emails", "email_id", args, "Email"),
            "email.forward_email": self._forward_email,
            "email.get_email_information_by_id": lambda args: self._get("emails", "email_id", args),
            "email.reply_email": self._reply_email,
            "email.search_emails": self._search_emails,
            "email.send_email": self._send_email,
            "project_management.create_task": self._create_task,
            "project_management.delete_task": lambda args: self._delete("project_tasks", "task_id", args, "Task"),
            "project_management.get_task_information_by_id": lambda args: self._get("project_tasks", "task_id", args),
            "project_management.search_tasks": self._search_tasks,
            "project_management.update_task": self._update_task,
        }

    def _new_id(self, table):
        numeric = [int(key) for key in self._rows[table] if str(key).isdigit()]
        return f"{max(numeric, default=-1) + 1:08d}"

    def _insert(self, table, id_field, row):
        identifier = self._new_id(table)
        self._rows[table][identifier] = {id_field: identifier, **row}
        self._created[table].add(identifier)
        return identifier

    def _row(self, table, id_field, identifier):
        _text(identifier, id_field)
        if identifier not in self._rows[table]:
            raise ValueError(f"{id_field} {identifier!r} not found")
        return self._rows[table][identifier]

    def _delete(self, table, id_field, args, label):
        identifier = args[id_field]
        self._row(table, id_field, identifier)
        del self._rows[table][identifier]
        self._created[table].discard(identifier)
        return f"{label} deleted successfully."

    def _get(self, table, id_field, args):
        row = copy.deepcopy(self._row(table, id_field, args[id_field]))
        if table == "emails":
            row["sent_datetime"] = _timestamp(row["sent_datetime"])
        field = args.get("field")
        if field is None:
            return row
        aliases = {"sender": "sender/recipient", "sent_date": "sent_datetime"}
        stored = aliases.get(field, field)
        if stored not in row or stored == id_field and field != id_field:
            raise ValueError(f"invalid field {field!r}")
        return {field: row[stored]}

    def _duration(self, value):
        if isinstance(value, bool):
            raise ValueError("duration must be a whole number of minutes")
        if isinstance(value, int):
            value = str(value)
        if not isinstance(value, str) or not re.fullmatch(r"[0-9]+", value) or int(value) <= 0:
            raise ValueError("duration must be a positive whole number of minutes")
        return value

    def _create_event(self, args):
        name = _text(args["event_name"], "event_name")
        email = _text(args["participant_email"], "participant_email").strip().lower()
        start = args["event_start"]
        _datetime(start)
        duration = self._duration(args["duration"])
        return self._insert("calendar_events", "event_id", {
            "event_name": name, "participant_email": email,
            "event_start": start, "duration": duration,
        })

    def _update_event(self, args):
        row = self._row("calendar_events", "event_id", args["event_id"])
        field = args["field"]
        if field not in {"event_name", "participant_email", "event_start", "duration"}:
            raise ValueError(f"invalid field {field!r}")
        value = args["new_value"]
        if field == "event_start":
            _datetime(value)
        elif field == "duration":
            value = self._duration(value)
        elif field == "participant_email":
            value = _text(value, field).strip().lower()
        else:
            value = _text(value, field)
        row[field] = value
        return "Event updated successfully."

    def _search_events(self, args):
        query = args.get("query", "")
        _text(query, "query", empty=True)
        words = query.casefold().split()
        low = _datetime(args["time_min"]) if "time_min" in args else None
        high = _datetime(args["time_max"]) if "time_max" in args else None
        found = []
        for row in self._rows["calendar_events"].values():
            haystack = (row["event_name"] + " " + row["participant_email"]).casefold()
            start = _datetime(row["event_start"])
            end = start + dt.timedelta(minutes=int(row["duration"]))
            if all(word in haystack for word in words) and (low is None or end >= low) and (high is None or start <= high):
                found.append(copy.deepcopy(row))
        return found[:5]

    def _email_row(self, recipient, subject, body):
        self._insert("emails", "email_id", {
            "inbox/outbox": "outbox", "sender/recipient": recipient.strip().lower(),
            "subject": subject, "sent_datetime": {"$type": "Timestamp", "value": NOW}, "body": body,
        })

    def _send_email(self, args):
        recipient = _text(args["recipient"], "recipient")
        subject = _text(args["subject"], "subject", empty=True)
        body = _text(args["body"], "body", empty=True)
        self._email_row(recipient, subject, body)
        return "Email sent successfully."

    def _reply_email(self, args):
        source = self._row("emails", "email_id", args["email_id"])
        body = _text(args["body"], "body", empty=True)
        self._email_row(source["sender/recipient"], source["subject"], body)
        return "Email replied successfully."

    def _forward_email(self, args):
        source = self._row("emails", "email_id", args["email_id"])
        recipient = _text(args["recipient"], "recipient")
        self._email_row(recipient, "FW: " + source["subject"], source["body"])
        return "Email forwarded successfully."

    def _search_emails(self, args):
        query = args.get("query", "")
        _text(query, "query", empty=True)
        words = query.casefold().split()
        low = _date(args["date_min"]) if "date_min" in args else None
        high = _date(args["date_max"]) if "date_max" in args else None
        found = []
        for row in self._rows["emails"].values():
            stamp = _datetime(_timestamp(row["sent_datetime"]))
            haystack = " ".join(str(row[key]) for key in ("subject", "body", "sender/recipient")).casefold()
            if all(word in haystack for word in words) and (low is None or stamp.date() >= low) and (high is None or stamp.date() <= high):
                item = copy.deepcopy(row)
                item["sent_datetime"] = _timestamp(item["sent_datetime"])
                found.append(item)
        return found[:5]

    def _add_customer(self, args):
        name = _text(args["customer_name"], "customer_name")
        assigned = _text(args["assigned_to_email"], "assigned_to_email").strip().lower()
        status = args["status"]
        if status not in STATUSES:
            raise ValueError(f"invalid status {status!r}")
        optional = {}
        for field in ("customer_email", "customer_phone", "last_contact_date", "product_interest", "notes", "follow_up_by"):
            value = args.get(field)
            if value is not None:
                _text(value, field, empty=field in {"customer_phone", "notes"})
            if field in {"last_contact_date", "follow_up_by"} and value is not None:
                _date(value)
            if field == "product_interest" and value is not None and value not in PRODUCTS:
                raise ValueError(f"invalid product_interest {value!r}")
            optional[field] = value
        if optional["customer_email"] is not None:
            optional["customer_email"] = optional["customer_email"].strip().lower()
        row = {"assigned_to_email": assigned, "customer_name": name, **optional, "status": status}
        return self._insert("crm_data", "customer_id", row)

    def _update_customer(self, args):
        row = self._row("crm_data", "customer_id", args["customer_id"])
        field = args["field"]
        fields = {"customer_name", "assigned_to_email", "customer_email", "customer_phone", "last_contact_date", "product_interest", "status", "notes", "follow_up_by"}
        if field not in fields:
            raise ValueError(f"invalid field {field!r}")
        value = args["new_value"]
        if field == "status" and value not in STATUSES:
            raise ValueError(f"invalid status {value!r}")
        if field == "product_interest" and value not in PRODUCTS:
            raise ValueError(f"invalid product_interest {value!r}")
        if field in {"last_contact_date", "follow_up_by"}:
            _date(value)
        _text(value, field, empty=field in {"customer_phone", "notes"})
        if field in {"assigned_to_email", "customer_email"}:
            value = value.strip().lower()
        row[field] = value
        return "Customer updated successfully."

    def _search_customers(self, args):
        for field in ("last_contact_date_min", "last_contact_date_max", "follow_up_by_min", "follow_up_by_max"):
            if field in args:
                _date(args[field])
        if "status" in args and args["status"] not in STATUSES:
            raise ValueError(f"invalid status {args['status']!r}")
        if "product_interest" in args and args["product_interest"] not in PRODUCTS:
            raise ValueError(f"invalid product_interest {args['product_interest']!r}")
        found = []
        for row in self._rows["crm_data"].values():
            matches = True
            for field in ("customer_name", "customer_email", "product_interest", "status", "assigned_to_email"):
                if field in args and args[field].casefold() not in str(row[field] or "").casefold():
                    matches = False
            for base in ("last_contact_date", "follow_up_by"):
                value = row[base]
                if base + "_min" in args and (value is None or value < args[base + "_min"]):
                    matches = False
                if base + "_max" in args and (value is None or value > args[base + "_max"]):
                    matches = False
            if matches:
                found.append(copy.deepcopy(row))
        return found[:5]

    def _create_task(self, args):
        name = _text(args["task_name"], "task_name")
        assigned = _text(args["assigned_to_email"], "assigned_to_email").strip().lower()
        if args["list_name"] not in LISTS:
            raise ValueError(f"invalid list_name {args['list_name']!r}")
        if args["board"] not in BOARDS:
            raise ValueError(f"invalid board {args['board']!r}")
        _date(args["due_date"])
        return self._insert("project_tasks", "task_id", {
            "task_name": name, "assigned_to_email": assigned,
            "list_name": args["list_name"], "due_date": args["due_date"], "board": args["board"],
        })

    def _update_task(self, args):
        row = self._row("project_tasks", "task_id", args["task_id"])
        field = args["field"]
        if field not in {"task_name", "assigned_to_email", "list_name", "due_date", "board"}:
            raise ValueError(f"invalid field {field!r}")
        value = args["new_value"]
        if field == "list_name" and value not in LISTS:
            raise ValueError(f"invalid list_name {value!r}")
        if field == "board" and value not in BOARDS:
            raise ValueError(f"invalid board {value!r}")
        if field == "due_date":
            _date(value)
        _text(value, field)
        if field == "assigned_to_email":
            value = value.strip().lower()
        row[field] = value
        return "Task updated successfully."

    def _search_tasks(self, args):
        if "list_name" in args and args["list_name"] not in LISTS:
            raise ValueError(f"invalid list_name {args['list_name']!r}")
        if "board" in args and args["board"] not in BOARDS:
            raise ValueError(f"invalid board {args['board']!r}")
        if "due_date" in args:
            _date(args["due_date"])
        found = []
        for row in self._rows["project_tasks"].values():
            matches = True
            for field in ("task_name", "assigned_to_email", "list_name", "board"):
                if field in args and args[field].casefold() not in str(row[field]).casefold():
                    matches = False
            if "due_date" in args and row["due_date"] != args["due_date"]:
                matches = False
            if matches:
                found.append(copy.deepcopy(row))
        return found[:200]

    def _directory(self):
        addresses = set()
        for table, field in (("calendar_events", "participant_email"), ("crm_data", "assigned_to_email"), ("project_tasks", "assigned_to_email"), ("emails", "sender/recipient")):
            addresses.update(row[field] for row in self._state[table]["seed"].values())
        return sorted(addresses)

    def _find_email(self, args):
        name = _text(args["name"], "name").strip().casefold()
        return [address for address in self._directory() if name in address.casefold()]

    def _make_analytics(self):
        rows = []
        start = dt.date(2023, 9, 1)
        digest = self._state["analytics_data"].get("sha256", "0")
        for index in range(int(self._state["analytics_data"].get("rows", 1000))):
            raw = hashlib.sha256(f"{digest}:{index}".encode()).digest()
            date = start + dt.timedelta(days=index * 90 // 1000)
            engaged = bool(raw[8] & 1)
            if date == dt.date(2023, 9, 10):
                engaged = False
            rows.append({
                "date_of_visit": date.isoformat(), "visitor_id": f"{index:03d}",
                "page_views": str(1 + raw[9] % 9),
                "session_duration_seconds": f"{20 + int.from_bytes(raw[10:12], 'big') % 4200 / 100:.2f}",
                "traffic_source": SOURCES[raw[12] % 4], "user_engaged": str(engaged),
            })
        return rows

    def _analytics(self):
        if self._analytics_rows is None:
            self._analytics_rows = self._make_analytics()
        return self._analytics_rows

    def _range(self, args):
        low = _date(args.get("time_min", "2023-09-01"))
        high = _date(args.get("time_max", "2023-11-29"))
        if low > high:
            raise ValueError("time_min must not be after time_max")
        return low, high

    def _aggregate(self, args, kind):
        low, high = self._range(args)
        source = args.get("traffic_source")
        if kind == "source" and source not in SOURCES:
            raise ValueError(f"invalid traffic_source {source!r}")
        selected = [row for row in self._analytics() if low <= _date(row["date_of_visit"]) <= high]
        dates = sorted({row["date_of_visit"] for row in selected})
        result = {}
        for date in dates:
            daily = [row for row in selected if row["date_of_visit"] == date]
            if kind == "visits":
                result[date] = len(daily)
            elif kind == "source":
                result[date] = sum(row["traffic_source"] == source for row in daily)
            elif kind == "engaged":
                result[date] = sum(row["user_engaged"] == "True" for row in daily)
            else:
                result[date] = sum(float(row["session_duration_seconds"]) for row in daily) / len(daily)
        return result

    def _visitor(self, args):
        visitor_id = _text(args["visitor_id"], "visitor_id")
        for row in self._analytics():
            if row["visitor_id"] == visitor_id:
                return copy.deepcopy(row)
        raise ValueError(f"visitor_id {visitor_id!r} not found")

    def _create_plot(self, args):
        low, high = self._range(args)
        value = args.get("value_to_plot", "total_visits")
        plot_type = args.get("plot_type", "line")
        if value not in PLOT_VALUES:
            raise ValueError(f"invalid value_to_plot {value!r}")
        if plot_type not in {"bar", "line", "scatter", "histogram"}:
            raise ValueError(f"invalid plot_type {plot_type!r}")
        path = f"plots/{low.isoformat()}_{high.isoformat()}_{value}_{plot_type}.png"
        if path not in self._state["plots_data"]["file_paths"]:
            self._state["plots_data"]["file_paths"].append(path)
        return path
