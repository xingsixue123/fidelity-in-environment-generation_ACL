"""Deterministic workplace tool simulator for the supplied evaluation state."""

from __future__ import annotations

import copy
import datetime as dt
import hashlib
import json
import os
import re
from pathlib import Path


NOW = "2023-11-30 00:00:00"
DEFAULT_PRE_STATES = "<data>/pre_states"

ADDRESSES = {
    "aisha": "aisha.chen@atlas.com",
    "akira": "akira.sato@atlas.com",
    "amir": "amir.ali@atlas.com",
    "anaya": "anaya.patel@atlas.com",
    "carlos": "carlos.rodriguez@atlas.com",
    "chenwei": "chenwei.zhang@atlas.com",
    "dmitri": "dmitri.ivanov@atlas.com",
    "fatima": "fatima.khan@atlas.com",
    "jinsoo": "jinsoo.kim@atlas.com",
    "kofi": "kofi.mensah@atlas.com",
    "leila": "leila.azizi@atlas.com",
    "lena": "lena.schmidt@atlas.com",
    "luis": "luis.ortiz@atlas.com",
    "nadia": "nadia.moreau@atlas.com",
    "nia": "nia.johnson@atlas.com",
    "olga": "olga.petrova@atlas.com",
    "raj": "raj.patel@atlas.com",
    "santiago": "santiago.martinez@atlas.com",
    "sofia": "sofia.santos@atlas.com",
    "yuki": "yuki.tanaka@atlas.com",
}

TABLE_ID = {
    "emails": "email_id",
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "project_tasks": "task_id",
}
STATUSES = {"Qualified", "Won", "Lost", "Lead", "Proposal"}
PRODUCTS = {"Software", "Hardware", "Services", "Consulting", "Training"}
LISTS = {"Backlog", "In Progress", "In Review", "Completed"}
BOARDS = {"Back end", "Front end", "Design"}
SOURCES = {"direct", "referral", "search engine", "social media"}
PLOT_VALUES = {
    "total_visits", "session_duration_seconds", "user_engaged", "visits_direct",
    "visits_referral", "visits_search_engine", "visits_social_media",
}


class ToolError(Exception):
    pass


def _datetime(value: str) -> dt.datetime:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", value):
        raise ToolError("expected datetime in YYYY-MM-DD HH:MM:SS format")
    try:
        return dt.datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    except ValueError as exc:
        raise ToolError("invalid datetime") from exc


def _date(value: str) -> dt.date:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ToolError("expected date in YYYY-MM-DD format")
    try:
        return dt.datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ToolError("invalid date") from exc


def _timestamp(value):
    if isinstance(value, dict) and value.get("$type") == "Timestamp":
        return value.get("value")
    return value


def _duration(value) -> str:
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise ToolError("duration must be a whole number of minutes")
    text = str(value)
    if not re.fullmatch(r"[0-9]+", text) or int(text) <= 0:
        raise ToolError("duration must be a positive whole number of minutes")
    return text


class Env:
    def reset(self, task_id: str) -> None:
        pre_dir = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        with (pre_dir.parent / "pre_state_index.json").open(encoding="utf-8") as handle:
            index = json.load(handle)
        if task_id not in index:
            raise ValueError(f"unknown task {task_id!r}")
        with (pre_dir.parent / index[task_id]).open(encoding="utf-8") as handle:
            self._state = json.load(handle)
        self.task_id = task_id
        self._original_ids = {
            table: set(self._state[table]["seed"]) for table in TABLE_ID
        }
        self._new_ids = {table: {} for table in TABLE_ID}

    def state(self) -> dict:
        return copy.deepcopy(getattr(self, "_state", {}))

    def call(self, tool: str, args: dict) -> dict:
        try:
            saved_args = copy.deepcopy(args)
        except Exception:
            saved_args = args
        response = {"tool": tool, "args": saved_args, "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or tool not in self._methods():
                raise ToolError(f"unknown tool {tool!r}")
            if not hasattr(self, "_state"):
                raise ToolError("environment has not been reset")
            if not isinstance(args, dict):
                raise ToolError("args must be an object")
            result = self._methods()[tool](args)
            response.update(ok=True, result=result, error=None)
        except ToolError as exc:
            response["error"] = str(exc)
        except Exception as exc:
            response["error"] = f"tool error: {exc}"
        return response

    def _methods(self):
        return {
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

    @staticmethod
    def _args(args, allowed, required=()):
        unknown = set(args) - set(allowed)
        if unknown:
            raise ToolError(f"unknown argument {sorted(unknown)[0]!r}")
        missing = [name for name in required if name not in args]
        if missing:
            raise ToolError(f"missing required argument {missing[0]!r}")

    @staticmethod
    def _text(args, name, required=True, default=None):
        if name not in args:
            if required:
                raise ToolError(f"missing required argument {name!r}")
            return default
        if not isinstance(args[name], str):
            raise ToolError(f"{name} must be a string")
        return args[name]

    @staticmethod
    def _choice(value, choices, field):
        if value not in choices:
            raise ToolError(f"invalid {field} {value!r}")
        return value

    def _rows(self, table):
        for row_id, row in self._state[table]["seed"].items():
            yield row_id, row
        for row_id, row in self._new_ids[table].items():
            yield row_id, row

    def _find_row(self, table, row_id):
        if row_id in self._state[table]["seed"]:
            return self._state[table]["seed"][row_id]
        if row_id in self._new_ids[table]:
            return self._new_ids[table][row_id]
        raise ToolError(f"{TABLE_ID[table]} {row_id!r} not found")

    def _add_row(self, table, row):
        ids = [int(row_id) for row_id, _ in self._rows(table)]
        row_id = f"{max(ids, default=-1) + 1:08d}"
        id_field = TABLE_ID[table]
        if row_id in self._original_ids[table]:
            stored = dict(row)
            stored[id_field] = row_id
            self._state[table]["seed"][row_id] = stored
        else:
            stored = dict(row)
            self._state[table]["new"].append(stored)
            self._new_ids[table][row_id] = stored
            self._state[table]["new"].sort(
                key=lambda item: json.dumps(item, sort_keys=True, ensure_ascii=False)
            )
        return row_id

    def _delete_row(self, table, row_id, noun):
        if row_id in self._state[table]["seed"]:
            del self._state[table]["seed"][row_id]
        elif row_id in self._new_ids[table]:
            row = self._new_ids[table].pop(row_id)
            self._state[table]["new"] = [
                item for item in self._state[table]["new"] if item is not row
            ]
        else:
            raise ToolError(f"{TABLE_ID[table]} {row_id!r} not found")
        return f"{noun} deleted successfully."

    def _get_row(self, table, args, fields, aliases=None):
        id_field = TABLE_ID[table]
        self._args(args, {id_field, "field"}, (id_field,))
        row_id = self._text(args, id_field)
        row = self._find_row(table, row_id)
        result = {id_field: row_id, **copy.deepcopy(row)}
        field = self._text(args, "field", required=False)
        if field is None:
            return result
        aliases = aliases or {}
        source = aliases.get(field, field)
        if source not in fields and source not in result:
            raise ToolError(f"invalid field {field!r}")
        if source == id_field:
            value = row_id
        else:
            value = result[source]
        return {field: value}

    def _send_row(self, recipient, subject, body):
        row = {
            "inbox/outbox": "outbox",
            "sender/recipient": recipient.lower(),
            "subject": subject,
            "sent_datetime": {"$type": "Timestamp", "value": NOW},
            "body": body,
        }
        self._add_row("emails", row)

    def _send_email(self, args):
        self._args(args, {"recipient", "subject", "body"}, ("recipient", "subject", "body"))
        recipient = self._text(args, "recipient")
        subject = self._text(args, "subject")
        body = self._text(args, "body")
        self._send_row(recipient, subject, body)
        return "Email sent successfully."

    def _reply_email(self, args):
        self._args(args, {"email_id", "body"}, ("email_id", "body"))
        source = self._find_row("emails", self._text(args, "email_id"))
        body = self._text(args, "body")
        self._send_row(source["sender/recipient"], source["subject"], body)
        return "Email replied successfully."

    def _forward_email(self, args):
        self._args(args, {"email_id", "recipient"}, ("email_id", "recipient"))
        source = self._find_row("emails", self._text(args, "email_id"))
        recipient = self._text(args, "recipient")
        self._send_row(recipient, "FW: " + source["subject"], source["body"])
        return "Email forwarded successfully."

    def _delete_email(self, args):
        self._args(args, {"email_id"}, ("email_id",))
        return self._delete_row("emails", self._text(args, "email_id"), "Email")

    def _get_email(self, args):
        fields = set(self._state["emails"]["columns"])
        aliases = {"sender": "sender/recipient", "recipient": "sender/recipient", "sent_date": "sent_datetime"}
        return self._get_row("emails", args, fields, aliases)

    def _search_emails(self, args):
        allowed = {"query", "date_min", "date_max"}
        self._args(args, allowed)
        query = self._text(args, "query", required=False, default="")
        date_min = self._text(args, "date_min", required=False)
        date_max = self._text(args, "date_max", required=False)
        lower = _date(date_min) if date_min is not None else None
        upper = _date(date_max) if date_max is not None else None
        words = query.casefold().split()
        matches = []
        for row_id, row in self._rows("emails"):
            haystack = " ".join(str(row.get(key, "")) for key in ("subject", "body", "sender/recipient")).casefold()
            if any(word not in haystack for word in words):
                continue
            sent = _datetime(_timestamp(row["sent_datetime"]))
            if lower is not None and sent.date() < lower:
                continue
            if upper is not None and sent.date() > upper:
                continue
            matches.append((sent, row_id, row))
        matches.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return [{"email_id": row_id, **copy.deepcopy(row)} for _, row_id, row in matches[:5]]

    def _create_event(self, args):
        fields = {"event_name", "participant_email", "event_start", "duration"}
        self._args(args, fields, fields)
        name = self._text(args, "event_name")
        email = self._text(args, "participant_email").lower()
        start = self._text(args, "event_start")
        _datetime(start)
        duration = _duration(args["duration"])
        row = {"event_name": name, "participant_email": email, "event_start": start, "duration": duration}
        return self._add_row("calendar_events", row)

    def _delete_event(self, args):
        self._args(args, {"event_id"}, ("event_id",))
        return self._delete_row("calendar_events", self._text(args, "event_id"), "Event")

    def _get_event(self, args):
        return self._get_row("calendar_events", args, set(self._state["calendar_events"]["columns"]))

    def _search_events(self, args):
        allowed = {"query", "time_min", "time_max"}
        self._args(args, allowed)
        query = self._text(args, "query", required=False, default="")
        time_min = self._text(args, "time_min", required=False)
        time_max = self._text(args, "time_max", required=False)
        lower = _datetime(time_min) if time_min is not None else None
        upper = _datetime(time_max) if time_max is not None else None
        words = query.casefold().split()
        matches = []
        for row_id, row in self._rows("calendar_events"):
            haystack = (row["event_name"] + " " + row["participant_email"]).casefold()
            if any(word not in haystack for word in words):
                continue
            start = _datetime(row["event_start"])
            end = start + dt.timedelta(minutes=int(row["duration"]))
            if lower is not None and end < lower:
                continue
            if upper is not None and start > upper:
                continue
            matches.append((start, row_id, row))
        matches.sort(key=lambda item: (item[0], item[1]))
        return [{"event_id": row_id, **copy.deepcopy(row)} for _, row_id, row in matches[:5]]

    def _update_event(self, args):
        allowed = {"event_id", "field", "new_value"}
        self._args(args, allowed, allowed)
        row = self._find_row("calendar_events", self._text(args, "event_id"))
        field = self._text(args, "field")
        self._choice(field, {"event_name", "participant_email", "event_start", "duration"}, "field")
        value = self._text(args, "new_value") if field != "duration" else _duration(args["new_value"])
        if field == "event_start":
            _datetime(value)
        elif field == "participant_email":
            value = value.lower()
        row[field] = value
        return "Event updated successfully."

    def _find_email(self, args):
        self._args(args, {"name"}, ("name",))
        name = self._text(args, "name").casefold().strip()
        found = []
        for address in ADDRESSES.values():
            local = address.split("@")[0]
            full_name = local.replace(".", " ")
            if name in full_name.casefold():
                found.append(address)
        return sorted(found)

    def _add_customer(self, args):
        required = {"customer_name", "assigned_to_email", "status"}
        optional = {"customer_email", "customer_phone", "last_contact_date", "product_interest", "notes", "follow_up_by"}
        self._args(args, required | optional, required)
        row = {}
        for field in self._state["crm_data"]["columns"]:
            if field == "customer_id":
                continue
            value = self._text(args, field, required=field in required)
            if field in {"last_contact_date", "follow_up_by"} and value is not None:
                _date(value)
            if field == "status":
                self._choice(value, STATUSES, field)
            if field == "product_interest" and value is not None:
                self._choice(value, PRODUCTS, field)
            if field == "assigned_to_email" and value is not None:
                value = value.lower()
            row[field] = value
        return self._add_row("crm_data", row)

    def _delete_customer(self, args):
        self._args(args, {"customer_id"}, ("customer_id",))
        return self._delete_row("crm_data", self._text(args, "customer_id"), "Customer")

    def _search_customers(self, args):
        allowed = {
            "customer_name", "customer_email", "product_interest", "status", "assigned_to_email",
            "last_contact_date_min", "last_contact_date_max", "follow_up_by_min", "follow_up_by_max",
        }
        self._args(args, allowed)
        values = {field: self._text(args, field, required=False) for field in allowed}
        for field in ("last_contact_date_min", "last_contact_date_max", "follow_up_by_min", "follow_up_by_max"):
            if values[field] is not None:
                _date(values[field])
        if values["status"] is not None:
            self._choice(values["status"], STATUSES, "status")
        if values["product_interest"] is not None:
            self._choice(values["product_interest"], PRODUCTS, "product_interest")
        matches = []
        for row_id, row in self._rows("crm_data"):
            if values["customer_name"] is not None and values["customer_name"].casefold() not in row["customer_name"].casefold():
                continue
            if values["customer_email"] is not None and values["customer_email"].casefold() not in (row["customer_email"] or "").casefold():
                continue
            if values["assigned_to_email"] is not None and values["assigned_to_email"].lower() != row["assigned_to_email"].lower():
                continue
            if values["status"] is not None and values["status"] != row["status"]:
                continue
            if values["product_interest"] is not None and values["product_interest"] != row["product_interest"]:
                continue
            failed = False
            for prefix, field in (("last_contact_date", "last_contact_date"), ("follow_up_by", "follow_up_by")):
                current = row[field]
                low, high = values[prefix + "_min"], values[prefix + "_max"]
                if low is not None and (current is None or current < low):
                    failed = True
                if high is not None and (current is None or current > high):
                    failed = True
            if not failed:
                matches.append((row_id, row))
        matches.sort(key=lambda item: item[0])
        return [{"customer_id": row_id, **copy.deepcopy(row)} for row_id, row in matches[:5]]

    def _update_customer(self, args):
        allowed = {"customer_id", "field", "new_value"}
        self._args(args, allowed, allowed)
        row = self._find_row("crm_data", self._text(args, "customer_id"))
        field = self._text(args, "field")
        fields = set(self._state["crm_data"]["columns"]) - {"customer_id"}
        self._choice(field, fields, "field")
        value = self._text(args, "new_value")
        if field == "status":
            self._choice(value, STATUSES, field)
        elif field == "product_interest":
            self._choice(value, PRODUCTS, field)
        elif field in {"last_contact_date", "follow_up_by"}:
            _date(value)
        elif field == "assigned_to_email":
            value = value.lower()
        row[field] = value
        return "Customer updated successfully."

    def _create_task(self, args):
        fields = {"task_name", "assigned_to_email", "list_name", "due_date", "board"}
        self._args(args, fields, fields)
        row = {
            "task_name": self._text(args, "task_name"),
            "assigned_to_email": self._text(args, "assigned_to_email").lower(),
            "list_name": self._choice(self._text(args, "list_name"), LISTS, "list_name"),
            "due_date": self._text(args, "due_date"),
            "board": self._choice(self._text(args, "board"), BOARDS, "board"),
        }
        _date(row["due_date"])
        return self._add_row("project_tasks", row)

    def _delete_task(self, args):
        self._args(args, {"task_id"}, ("task_id",))
        return self._delete_row("project_tasks", self._text(args, "task_id"), "Task")

    def _get_task(self, args):
        return self._get_row("project_tasks", args, set(self._state["project_tasks"]["columns"]))

    def _search_tasks(self, args):
        allowed = {"task_name", "assigned_to_email", "list_name", "due_date", "board"}
        self._args(args, allowed)
        values = {field: self._text(args, field, required=False) for field in allowed}
        if values["list_name"] is not None:
            self._choice(values["list_name"], LISTS, "list_name")
        if values["board"] is not None:
            self._choice(values["board"], BOARDS, "board")
        if values["due_date"] is not None:
            _date(values["due_date"])
        matches = []
        for row_id, row in self._rows("project_tasks"):
            if values["task_name"] is not None and values["task_name"].casefold() not in row["task_name"].casefold():
                continue
            if values["assigned_to_email"] is not None and values["assigned_to_email"].lower() != row["assigned_to_email"].lower():
                continue
            if any(values[field] is not None and values[field] != row[field] for field in ("list_name", "due_date", "board")):
                continue
            matches.append((row_id, row))
        matches.sort(key=lambda item: item[0])
        return [{"task_id": row_id, **copy.deepcopy(row)} for row_id, row in matches[:200]]

    def _update_task(self, args):
        allowed = {"task_id", "field", "new_value"}
        self._args(args, allowed, allowed)
        row = self._find_row("project_tasks", self._text(args, "task_id"))
        field = self._text(args, "field")
        self._choice(field, {"task_name", "assigned_to_email", "list_name", "due_date", "board"}, "field")
        value = self._text(args, "new_value")
        if field == "list_name":
            self._choice(value, LISTS, field)
        elif field == "board":
            self._choice(value, BOARDS, field)
        elif field == "due_date":
            _date(value)
        elif field == "assigned_to_email":
            value = value.lower()
        row[field] = value
        return "Task updated successfully."

    @staticmethod
    def _analytics_row(visitor_id):
        digest = hashlib.sha256(f"edrift:{visitor_id}".encode()).digest()
        start = dt.date(2023, 9, 1)
        visit_date = start + dt.timedelta(days=int.from_bytes(digest[:4], "big") % 90)
        source = ("direct", "referral", "search engine", "social media")[digest[4] % 4]
        return {
            "date_of_visit": visit_date.isoformat(),
            "visitor_id": str(visitor_id),
            "page_views": str(1 + digest[5] % 8),
            "session_duration_seconds": str(5.0 + (int.from_bytes(digest[6:8], "big") % 5600) / 100),
            "traffic_source": source,
            "user_engaged": str(digest[8] % 3 == 0),
        }

    def _analytics_range(self, args, extra=()):
        self._args(args, {"time_min", "time_max", *extra})
        time_min = self._text(args, "time_min", required=False, default="2023-09-01")
        time_max = self._text(args, "time_max", required=False, default="2023-11-29")
        low, high = _date(time_min), _date(time_max)
        if low > high:
            raise ToolError("time_min must not be after time_max")
        return low, high

    def _analytics_aggregate(self, args, source=None):
        low, high = self._analytics_range(args, ("traffic_source",) if source is not None else ())
        if source is not None:
            source = self._choice(self._text(args, "traffic_source"), SOURCES, "traffic_source")
        days = (low + dt.timedelta(days=index) for index in range((high - low).days + 1))
        result = {day.isoformat(): [0, 0.0, 0] for day in days}
        for visitor_id in range(1000):
            row = self._analytics_row(visitor_id)
            day = row["date_of_visit"]
            if day not in result or (source is not None and row["traffic_source"] != source):
                continue
            result[day][0] += 1
            result[day][1] += float(row["session_duration_seconds"])
            result[day][2] += row["user_engaged"] == "True"
        return result

    def _total_visits(self, args):
        return {day: values[0] for day, values in self._analytics_aggregate(args).items()}

    def _engaged_users(self, args):
        return {day: values[2] for day, values in self._analytics_aggregate(args).items()}

    def _average_duration(self, args):
        return {
            day: (values[1] / values[0] if values[0] else 0.0)
            for day, values in self._analytics_aggregate(args).items()
        }

    def _traffic_source(self, args):
        return {day: values[0] for day, values in self._analytics_aggregate(args, source=True).items()}

    def _visitor(self, args):
        self._args(args, {"visitor_id"}, ("visitor_id",))
        visitor_id = self._text(args, "visitor_id")
        if not visitor_id.isdigit() or not 0 <= int(visitor_id) < 1000:
            raise ToolError("visitor_id not found")
        return self._analytics_row(visitor_id)

    def _create_plot(self, args):
        extra = ("value_to_plot", "plot_type")
        low, high = self._analytics_range(args, extra)
        value = self._text(args, "value_to_plot", required=False, default="total_visits")
        plot_type = self._text(args, "plot_type", required=False, default="line")
        self._choice(value, PLOT_VALUES, "value_to_plot")
        self._choice(plot_type, {"bar", "line", "scatter", "histogram"}, "plot_type")
        path = f"plots/{low.isoformat()}_{high.isoformat()}_{value}_{plot_type}.png"
        self._state["plots_data"]["file_paths"].append(path)
        return path
