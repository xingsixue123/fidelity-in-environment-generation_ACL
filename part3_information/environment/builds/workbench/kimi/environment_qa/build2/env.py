"""Deterministic workplace tool simulator (Python standard library only)."""

from __future__ import annotations

import copy
import json
import os
from collections import OrderedDict
from datetime import datetime, timedelta
from pathlib import Path


NOW = "2023-11-30 00:00:00"
DEFAULT_PRE_STATES = "<data>/pre_states"
TABLES = {
    "emails": "email_id",
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "project_tasks": "task_id",
}
STATUSES = ("Qualified", "Won", "Lost", "Lead", "Proposal")
PRODUCTS = ("Software", "Hardware", "Services", "Consulting", "Training")
LISTS = ("Backlog", "In Progress", "In Review", "Completed")
BOARDS = ("Back end", "Front end", "Design")
PLOT_VALUES = (
    "total_visits", "session_duration_seconds", "user_engaged", "visits_direct",
    "visits_referral", "visits_search_engine", "visits_social_media",
)
PLOT_TYPES = ("bar", "line", "scatter", "histogram")


class ToolError(Exception):
    pass


def _timestamp(value):
    if isinstance(value, dict):
        value = value.get("value", "")
    text = str(value)
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except (ValueError, TypeError) as exc:
        raise ToolError(f"DateParseError: could not parse '{text}'") from exc


def _timestamp_text(value):
    return value.get("value", "") if isinstance(value, dict) else str(value)


def _analytics_rows():
    """Build the one fixed, read-only 1,000-row analytics table."""
    rows = []
    start = datetime(2023, 9, 1)
    sources = ("direct", "referral", "search engine", "social media")
    for index in range(1000):
        day = index % 90
        date = (start + timedelta(days=day)).strftime("%Y-%m-%d")
        rows.append({
            "date_of_visit": date,
            "visitor_id": f"{index:03d}",
            "page_views": 1 + index % 5,
            "session_duration_seconds": float(15 + (day * 7) % 45),
            "traffic_source": sources[index % 4],
            "user_engaged": False if day == 9 else index % 3 != 0,
        })
    return rows


class Env:
    def __init__(self):
        self._state = None
        self._rows = {}
        self._seed_ids = {}
        self._created_ids = {}
        self._analytics = _analytics_rows()
        self._directory = []

    def reset(self, task_id: str) -> None:
        directory = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        index_path = directory.parent / "pre_state_index.json"
        with index_path.open("r", encoding="utf-8") as handle:
            index = json.load(handle)
        if task_id not in index:
            raise ValueError(f"unknown task '{task_id}'")
        relative = Path(index[task_id])
        path = directory.parent / relative
        with path.open("r", encoding="utf-8") as handle:
            self._state = json.load(handle)
        self._rows = {}
        self._seed_ids = {}
        self._created_ids = {}
        for table, id_field in TABLES.items():
            frame = self._state[table]
            self._rows[table] = OrderedDict(
                (row_id, copy.deepcopy(row)) for row_id, row in frame["seed"].items()
            )
            self._seed_ids[table] = set(frame["seed"])
            self._created_ids[table] = set()
        addresses = {row["assigned_to_email"].lower() for row in self._rows["project_tasks"].values()}
        addresses.update(row["assigned_to_email"].lower() for row in self._rows["crm_data"].values())
        self._directory = sorted(addresses)

    def state(self) -> dict:
        if self._state is None:
            return {}
        result = {
            "analytics_data": copy.deepcopy(self._state["analytics_data"]),
            "directory_emails": copy.deepcopy(self._state["directory_emails"]),
            "plots_data": {
                "columns": ["file_path"],
                "file_paths": sorted(self._state["plots_data"]["file_paths"]),
            },
        }
        for table, id_field in TABLES.items():
            seed, new = {}, []
            for row_id, row in self._rows[table].items():
                if row_id in self._seed_ids[table]:
                    seed[row_id] = copy.deepcopy(row)
                else:
                    new.append({key: copy.deepcopy(value) for key, value in row.items() if key != id_field})
            new.sort(key=lambda row: json.dumps(row, sort_keys=True, ensure_ascii=False))
            result[table] = {
                "columns": list(self._state[table]["columns"]),
                "seed": seed,
                "new": new,
            }
        return result

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": args, "ok": False, "result": None, "error": None}
        try:
            if self._state is None:
                raise ToolError("Environment not reset.")
            if not isinstance(args, dict):
                raise ToolError("Tool arguments must be a dictionary.")
            handlers = self._handlers()
            if tool not in handlers:
                raise ToolError(f"unknown tool '{tool}'")
            accepted, handler = handlers[tool]
            unknown = [key for key in args if key not in accepted]
            if unknown:
                raise ToolError(f"unknown argument '{unknown[0]}' for tool '{tool}'")
            values = {key: (value if value is None or isinstance(value, str) else str(value))
                      for key, value in args.items()}
            response["result"] = handler(values)
            response["ok"] = True
        except ToolError as exc:
            response["error"] = str(exc)
        except Exception as exc:
            response["error"] = f"{type(exc).__name__}: {exc}"
        return response

    def _handlers(self):
        return {
            "email.get_email_information_by_id": (("email_id", "field"), self._get_email),
            "email.search_emails": (("query", "date_min", "date_max"), self._search_emails),
            "email.send_email": (("recipient", "subject", "body"), self._send_email),
            "email.delete_email": (("email_id",), self._delete_email),
            "email.forward_email": (("email_id", "recipient"), self._forward_email),
            "email.reply_email": (("email_id", "body"), self._reply_email),
            "calendar.get_event_information_by_id": (("event_id", "field"), self._get_event),
            "calendar.search_events": (("query", "time_min", "time_max"), self._search_events),
            "calendar.create_event": (("event_name", "participant_email", "event_start", "duration"), self._create_event),
            "calendar.delete_event": (("event_id",), self._delete_event),
            "calendar.update_event": (("event_id", "field", "new_value"), self._update_event),
            "customer_relationship_manager.search_customers": (("customer_name", "customer_email", "product_interest", "status", "assigned_to_email", "last_contact_date_min", "last_contact_date_max", "follow_up_by_min", "follow_up_by_max"), self._search_customers),
            "customer_relationship_manager.update_customer": (("customer_id", "field", "new_value"), self._update_customer),
            "customer_relationship_manager.add_customer": (("customer_name", "assigned_to_email", "status", "customer_email", "customer_phone", "last_contact_date", "product_interest", "notes", "follow_up_by"), self._add_customer),
            "customer_relationship_manager.delete_customer": (("customer_id",), self._delete_customer),
            "project_management.get_task_information_by_id": (("task_id", "field"), self._get_task),
            "project_management.search_tasks": (("task_name", "assigned_to_email", "list_name", "due_date", "board"), self._search_tasks),
            "project_management.create_task": (("task_name", "assigned_to_email", "list_name", "due_date", "board"), self._create_task),
            "project_management.delete_task": (("task_id",), self._delete_task),
            "project_management.update_task": (("task_id", "field", "new_value"), self._update_task),
            "company_directory.find_email_address": (("name",), self._find_email),
            "analytics.get_visitor_information_by_id": (("visitor_id",), self._visitor),
            "analytics.total_visits_count": (("time_min", "time_max"), self._total_visits),
            "analytics.engaged_users_count": (("time_min", "time_max"), self._engaged_users),
            "analytics.traffic_source_count": (("time_min", "time_max", "traffic_source"), self._traffic),
            "analytics.get_average_session_duration": (("time_min", "time_max"), self._duration),
            "analytics.create_plot": (("time_min", "time_max", "value_to_plot", "plot_type"), self._plot),
        }

    @staticmethod
    def _required(args, names, message):
        if any(args.get(name) is None or args.get(name) == "" for name in names):
            raise ToolError(message)

    def _row(self, table, row_id, kind):
        if row_id not in self._rows[table]:
            raise ToolError(f"{kind} not found.")
        return self._rows[table][row_id]

    def _new_id(self, table):
        id_field = TABLES[table]
        if not self._rows[table]:
            return "00000000"
        return str(max(int(row[id_field]) for row in self._rows[table].values()) + 1).zfill(8)

    def _append(self, table, row):
        self._rows[table][row[TABLES[table]]] = row
        self._created_ids[table].add(row[TABLES[table]])

    def _get_email(self, args):
        if not args.get("email_id"):
            raise ToolError("Email ID not provided.")
        if not args.get("field"):
            raise ToolError("Field not provided.")
        row = self._row("emails", args["email_id"], "Email")
        aliases = {"sender": "sender/recipient", "sent_date": "sent_datetime"}
        field = aliases.get(args["field"], args["field"])
        if field not in self._state["emails"]["columns"]:
            raise ToolError("Field not found.")
        value = row[field]
        if field == "sent_datetime":
            value = _timestamp_text(value)
        return {args["field"]: value}

    def _search_emails(self, args):
        query = args.get("query", "")
        if query is None:
            raise ToolError("AttributeError: 'NoneType' object has no attribute 'lower'")
        words = query.lower().split()
        date_min = _timestamp(args["date_min"]).date() if args.get("date_min") is not None else None
        date_max = _timestamp(args["date_max"]).date() if args.get("date_max") is not None else None
        matches = []
        for row in self._rows["emails"].values():
            text = f"{row['subject']} {row['body']} {row['sender/recipient']}".lower()
            sent = _timestamp(row["sent_datetime"])
            if all(word in text for word in words) and (date_min is None or sent.date() >= date_min) and (date_max is None or sent.date() <= date_max):
                matches.append(row)
        matches.sort(key=lambda row: _timestamp(row["sent_datetime"]), reverse=True)
        selected = matches[:5]
        date_only = bool(selected) and all(_timestamp(row["sent_datetime"]).time() == datetime.min.time() for row in selected)
        output = []
        for row in selected:
            item = copy.deepcopy(row)
            stamp = _timestamp(row["sent_datetime"])
            item["sent_datetime"] = stamp.strftime("%Y-%m-%d" if date_only else "%Y-%m-%d %H:%M:%S")
            output.append(item)
        return output

    def _send_email(self, args):
        self._required(args, ("recipient", "subject", "body"), "Recipient, subject, or body not provided.")
        if "@" not in args["recipient"] or "." not in args["recipient"]:
            raise ToolError("Invalid recipient email address.")
        self._append_email(args["recipient"], args["subject"], args["body"])
        return "Email sent successfully."

    def _append_email(self, recipient, subject, body):
        email_id = self._new_id("emails")
        self._append("emails", {
            "email_id": email_id,
            "inbox/outbox": "outbox",
            "sender/recipient": recipient.lower(),
            "subject": subject,
            "sent_datetime": {"$type": "Timestamp", "value": NOW},
            "body": body,
        })

    def _delete_email(self, args):
        if not args.get("email_id"):
            raise ToolError("Email ID not provided.")
        self._row("emails", args["email_id"], "Email")
        del self._rows["emails"][args["email_id"]]
        return "Email deleted successfully."

    def _forward_email(self, args):
        self._required(args, ("email_id", "recipient"), "Email ID or recipient not provided.")
        row = self._row("emails", args["email_id"], "Email")
        if "@" not in args["recipient"] or "." not in args["recipient"]:
            raise ToolError("Invalid recipient email address.")
        self._append_email(args["recipient"], "FW: " + row["subject"], row["body"])
        return "Email forwarded successfully."

    def _reply_email(self, args):
        self._required(args, ("email_id", "body"), "Email ID or body not provided.")
        row = self._row("emails", args["email_id"], "Email")
        self._append_email(row["sender/recipient"], row["subject"], args["body"])
        return "Email replied successfully."

    def _get_event(self, args):
        return self._getter(args, "calendar_events", "event_id", "Event")

    def _getter(self, args, table, id_name, kind):
        if not args.get(id_name):
            raise ToolError(f"{kind} ID not provided.")
        if not args.get("field"):
            raise ToolError("Field not provided.")
        row = self._row(table, args[id_name], kind)
        if args["field"] not in self._state[table]["columns"]:
            raise ToolError("Field not found.")
        return {args["field"]: copy.deepcopy(row[args["field"]])}

    def _search_events(self, args):
        query = args.get("query", "")
        if query is None:
            raise ToolError("AttributeError: 'NoneType' object has no attribute 'upper'")
        query = query.upper()
        minimum = _timestamp(args["time_min"]) if args.get("time_min") is not None else None
        maximum = _timestamp(args["time_max"]) if args.get("time_max") is not None else None
        matches = []
        for row in self._rows["calendar_events"].values():
            if query not in row["event_name"].upper() and query not in row["participant_email"].upper():
                continue
            if minimum is not None or maximum is not None:
                start = _timestamp(row["event_start"])
                if minimum is not None:
                    try:
                        duration = int(row["duration"])
                    except (TypeError, ValueError) as exc:
                        raise ToolError(f"ValueError: invalid literal for int() with base 10: '{row['duration']}'") from exc
                    if start + timedelta(minutes=duration) < minimum:
                        continue
                if maximum is not None and start > maximum:
                    continue
            matches.append(copy.deepcopy(row))
        return matches[:5]

    def _create_event(self, args):
        for field, message in (("event_name", "Event name not provided."), ("participant_email", "Participant email not provided."), ("event_start", "Event start not provided."), ("duration", "Event duration not provided.")):
            if args.get(field) is None or args.get(field) == "":
                raise ToolError(message)
        event_id = self._new_id("calendar_events")
        self._append("calendar_events", {
            "event_id": event_id,
            "event_name": args["event_name"],
            "participant_email": args["participant_email"].lower(),
            "event_start": args["event_start"],
            "duration": args["duration"],
        })
        return event_id

    def _delete_event(self, args):
        return self._delete(args, "calendar_events", "event_id", "Event")

    def _delete(self, args, table, id_name, kind):
        if not args.get(id_name):
            raise ToolError(f"{kind} ID not provided.")
        self._row(table, args[id_name], kind)
        del self._rows[table][args[id_name]]
        return f"{kind} deleted successfully."

    def _update_event(self, args):
        self._required(args, ("event_id", "field", "new_value"), "Event ID, field, or new value not provided.")
        row = self._row("calendar_events", args["event_id"], "Event")
        fields = ("event_name", "participant_email", "event_start", "duration")
        if args["field"] not in fields:
            raise ToolError("Field not valid. Please choose from: 'event_name', 'participant_email', 'event_start', 'duration'")
        value = args["new_value"].lower() if args["field"] == "participant_email" else args["new_value"]
        row[args["field"]] = value
        return "Event updated successfully."

    def _search_customers(self, args):
        text_fields = ("customer_name", "customer_email", "product_interest", "status", "assigned_to_email")
        range_fields = ("last_contact_date_min", "last_contact_date_max", "follow_up_by_min", "follow_up_by_max")
        if all(not args.get(field) for field in text_fields + range_fields):
            raise ToolError("No search parameters provided. Please provide at least one parameter.")
        output = []
        for row in self._rows["crm_data"].values():
            matched = True
            for field in text_fields:
                if args.get(field) and (row[field] is None or args[field].lower() not in str(row[field]).lower()):
                    matched = False
            for field in range_fields:
                if args.get(field):
                    column = "last_contact_date" if field.startswith("last_contact") else "follow_up_by"
                    value = row[column]
                    if value is None or (field.endswith("_min") and str(value) < args[field]) or (field.endswith("_max") and str(value) > args[field]):
                        matched = False
            if matched:
                output.append(self._render_crm(row))
                if len(output) == 5:
                    break
        return output

    def _render_crm(self, row):
        rendered = copy.deepcopy(row)
        if row["customer_id"] not in self._created_ids["crm_data"]:
            for key, value in rendered.items():
                if value is None:
                    rendered[key] = float("nan")
        return rendered

    def _update_customer(self, args):
        self._required(args, ("customer_id", "field", "new_value"), "Customer ID, field, or new value not provided.")
        field, value = args["field"], args["new_value"]
        if field == "status" and value not in STATUSES:
            raise ToolError("Status not valid. Please choose from: 'Qualified', 'Won', 'Lost', 'Lead', 'Proposal'")
        if field == "product_interest" and value not in PRODUCTS:
            raise ToolError("Product interest not valid. Please choose from: 'Software', 'Hardware', 'Services', 'Consulting', 'Training'")
        row = self._row("crm_data", args["customer_id"], "Customer")
        fields = ("customer_name", "assigned_to_email", "customer_email", "customer_phone", "last_contact_date", "product_interest", "status", "notes", "follow_up_by")
        if field not in fields:
            raise ToolError("Field not valid. Please choose from: 'customer_name', 'assigned_to_email', 'customer_email', 'customer_phone', 'last_contact_date', 'product_interest', 'status', 'notes', 'follow_up_by'")
        row[field] = value.lower() if field in ("assigned_to_email", "customer_email") else value
        return "Customer updated successfully."

    def _add_customer(self, args):
        self._required(args, ("customer_name", "assigned_to_email", "status"), "Please provide all required fields: customer_name, assigned_to_email, status.")
        if args["status"] not in STATUSES:
            raise ToolError("Status not valid. Please choose from: 'Qualified', 'Won', 'Lost', 'Lead', 'Proposal'")
        if args.get("product_interest") is not None and args["product_interest"] not in PRODUCTS:
            raise ToolError("Product interest not valid. Please choose from: 'Software', 'Hardware', 'Services', 'Consulting', 'Training'")
        customer_id = self._new_id("crm_data")
        row = {"customer_id": customer_id}
        for field in self._state["crm_data"]["columns"][1:]:
            default = "" if field == "notes" else None
            row[field] = args.get(field) if args.get(field) is not None else default
        row["assigned_to_email"] = row["assigned_to_email"].lower()
        if row["customer_email"] is not None:
            row["customer_email"] = row["customer_email"].lower()
        self._append("crm_data", row)
        return customer_id

    def _delete_customer(self, args):
        return self._delete(args, "crm_data", "customer_id", "Customer")

    def _get_task(self, args):
        return self._getter(args, "project_tasks", "task_id", "Task")

    def _search_tasks(self, args):
        fields = ("task_name", "assigned_to_email", "list_name", "due_date", "board")
        if all(not args.get(field) for field in fields):
            raise ToolError("No search parameters provided.")
        output = []
        for row in self._rows["project_tasks"].values():
            if all(not args.get(field) or args[field].lower() in str(row[field]).lower() for field in fields):
                output.append(copy.deepcopy(row))
                if len(output) == 200:
                    break
        return output

    def _valid_assignee(self, email):
        return any(row["assigned_to_email"].lower() == email for row in self._rows["project_tasks"].values())

    def _create_task(self, args):
        fields = ("task_name", "assigned_to_email", "list_name", "due_date", "board")
        self._required(args, fields, "Missing task details.")
        if args["list_name"] not in LISTS:
            raise ToolError("List name not valid. Please choose from: 'Backlog', 'In Progress', 'In Review', 'Completed'")
        if args["board"] not in BOARDS:
            raise ToolError("Board not valid. Please choose from: 'Back end', 'Front end', 'Design'")
        assignee = args["assigned_to_email"].lower()
        if not self._valid_assignee(assignee):
            raise ToolError("Assignee email not valid. Please choose from the list of team members.")
        task_id = self._new_id("project_tasks")
        self._append("project_tasks", {
            "task_id": task_id, "task_name": args["task_name"], "assigned_to_email": assignee,
            "list_name": args["list_name"], "due_date": args["due_date"], "board": args["board"],
        })
        return task_id

    def _delete_task(self, args):
        return self._delete(args, "project_tasks", "task_id", "Task")

    def _update_task(self, args):
        self._required(args, ("task_id", "field", "new_value"), "Task ID, field, or new value not provided.")
        field, value = args["field"], args["new_value"]
        if field == "list_name" and value not in LISTS:
            raise ToolError("List name not valid. Please choose from: 'Backlog', 'In Progress', 'In Review', 'Completed'")
        if field == "board" and value not in BOARDS:
            raise ToolError("Board not valid. Please choose from: 'Back end', 'Front end', 'Design'")
        if field == "assigned_to_email" and not self._valid_assignee(value.lower()):
            raise ToolError("Assignee email not valid. Please choose from the list of team members.")
        row = self._row("project_tasks", args["task_id"], "Task")
        if field not in ("task_name", "assigned_to_email", "list_name", "due_date", "board"):
            raise ToolError("Field not valid.")
        row[field] = value.lower() if field == "assigned_to_email" else value
        return "Task updated successfully."

    def _find_email(self, args):
        if not args.get("name"):
            raise ToolError("Name not provided.")
        found = [address for address in self._directory if args["name"].lower() in address.lower()]
        if not found:
            raise ToolError("No employee found with that name.")
        return found

    def _visitor(self, args):
        if not args.get("visitor_id"):
            raise ToolError("Visitor ID not provided.")
        return [copy.deepcopy(row) for row in self._analytics if row["visitor_id"] == args["visitor_id"]]

    def _daily(self, args):
        selected = [row for row in self._analytics
                    if (args.get("time_min") is None or row["date_of_visit"] >= args["time_min"])
                    and (args.get("time_max") is None or row["date_of_visit"] <= args["time_max"])]
        days = sorted({row["date_of_visit"] for row in selected})
        return selected, days

    def _total_visits(self, args):
        selected, days = self._daily(args)
        return {day: sum(row["date_of_visit"] == day for row in selected) for day in days}

    def _engaged_users(self, args):
        selected, days = self._daily(args)
        return {day: sum(row["date_of_visit"] == day and row["user_engaged"] for row in selected) for day in days}

    def _traffic(self, args):
        selected, days = self._daily(args)
        source = args.get("traffic_source")
        return {day: sum(row["date_of_visit"] == day and (source is None or row["traffic_source"] == source) for row in selected) for day in days}

    def _duration(self, args):
        selected, days = self._daily(args)
        result = {}
        for day in days:
            values = [row["session_duration_seconds"] for row in selected if row["date_of_visit"] == day]
            result[day] = sum(values) / len(values)
        return result

    def _plot(self, args):
        if not args.get("time_min"):
            raise ToolError("Start date not provided.")
        if not args.get("time_max"):
            raise ToolError("End date not provided.")
        if args.get("value_to_plot") not in PLOT_VALUES:
            raise ToolError("Value to plot must be one of: " + ", ".join(PLOT_VALUES))
        if args.get("plot_type") not in PLOT_TYPES:
            raise ToolError("Plot type must be one of: " + ", ".join(PLOT_TYPES))
        path = f"plots/{args['time_min']}_{args['time_max']}_{args['value_to_plot']}_{args['plot_type']}.png"
        self._state["plots_data"]["file_paths"].append(path)
        return path
