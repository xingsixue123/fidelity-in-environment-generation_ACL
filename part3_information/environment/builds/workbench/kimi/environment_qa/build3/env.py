import copy
import datetime as dt
import json
import math
import os
from pathlib import Path


NOW = dt.datetime(2023, 11, 30, 0, 0, 0)
DEFAULT_PRE_STATES = "<data>/pre_states"

TABLE_INFO = {
    "emails": ("emails", "email_id"),
    "calendar_events": ("calendar_events", "event_id"),
    "crm_data": ("crm_data", "customer_id"),
    "project_tasks": ("project_tasks", "task_id"),
}

TOOL_ARGS = {
    "email.get_email_information_by_id": ("email_id", "field"),
    "email.search_emails": ("query", "date_min", "date_max"),
    "email.send_email": ("recipient", "subject", "body"),
    "email.delete_email": ("email_id",),
    "email.forward_email": ("email_id", "recipient"),
    "email.reply_email": ("email_id", "body"),
    "calendar.get_event_information_by_id": ("event_id", "field"),
    "calendar.search_events": ("query", "time_min", "time_max"),
    "calendar.create_event": ("event_name", "participant_email", "event_start", "duration"),
    "calendar.delete_event": ("event_id",),
    "calendar.update_event": ("event_id", "field", "new_value"),
    "customer_relationship_manager.search_customers": (
        "customer_name", "customer_email", "product_interest", "status", "assigned_to_email",
        "last_contact_date_min", "last_contact_date_max", "follow_up_by_min", "follow_up_by_max",
    ),
    "customer_relationship_manager.update_customer": ("customer_id", "field", "new_value"),
    "customer_relationship_manager.add_customer": (
        "customer_name", "assigned_to_email", "status", "customer_email", "customer_phone",
        "last_contact_date", "product_interest", "notes", "follow_up_by",
    ),
    "customer_relationship_manager.delete_customer": ("customer_id",),
    "project_management.get_task_information_by_id": ("task_id", "field"),
    "project_management.search_tasks": ("task_name", "assigned_to_email", "list_name", "due_date", "board"),
    "project_management.create_task": ("task_name", "assigned_to_email", "list_name", "due_date", "board"),
    "project_management.delete_task": ("task_id",),
    "project_management.update_task": ("task_id", "field", "new_value"),
    "company_directory.find_email_address": ("name",),
    "analytics.get_visitor_information_by_id": ("visitor_id",),
    "analytics.total_visits_count": ("time_min", "time_max"),
    "analytics.engaged_users_count": ("time_min", "time_max"),
    "analytics.traffic_source_count": ("time_min", "time_max", "traffic_source"),
    "analytics.get_average_session_duration": ("time_min", "time_max"),
    "analytics.create_plot": ("time_min", "time_max", "value_to_plot", "plot_type"),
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


def _parse_datetime(value):
    if value is None:
        return None
    text = str(value)
    try:
        return dt.datetime.fromisoformat(text)
    except (ValueError, TypeError):
        pass
    for fmt in ("%Y/%m/%d", "%Y/%m/%d %H:%M:%S", "%Y-%m-%d %H:%M:%S.%f"):
        try:
            return dt.datetime.strptime(text, fmt)
        except ValueError:
            pass
    raise ValueError(f"DateParseError: could not parse {text!r}")


def _json_value(value):
    if isinstance(value, dt.datetime):
        return {"$type": "Timestamp", "value": value.strftime("%Y-%m-%d %H:%M:%S")}
    return copy.deepcopy(value)


def _timestamp_text(value):
    if isinstance(value, dt.datetime):
        return value
    return _parse_datetime(value)


class Env:
    def __init__(self):
        self._pre = None
        self._tables = {}
        self._seed_ids = {}
        self._created_ids = {}
        self._plots = []
        self._analytics = self._make_analytics()
        self._directory = []

    def reset(self, task_id: str) -> None:
        root = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        with (root.parent / "pre_state_index.json").open("r", encoding="utf-8") as handle:
            index = json.load(handle)
        relative = index[task_id]
        path = root.parent / relative
        with path.open("r", encoding="utf-8") as handle:
            self._load_pre(json.load(handle))

    def _load_pre(self, pre):
        self._pre = copy.deepcopy(pre)
        self._tables = {}
        self._seed_ids = {}
        self._created_ids = {}
        for state_name, (_, id_column) in TABLE_INFO.items():
            table = pre[state_name]
            rows = [copy.deepcopy(row) for row in table["seed"].values()]
            if state_name == "calendar_events":
                rows.sort(key=lambda row: row["event_start"])
            self._tables[state_name] = rows
            self._seed_ids[state_name] = set(table["seed"])
            self._created_ids[state_name] = set()
        self._plots = list(pre["plots_data"]["file_paths"])
        task_people = []
        for row in self._tables["project_tasks"]:
            address = row["assigned_to_email"]
            if address not in task_people:
                task_people.append(address)
        for row in self._tables["crm_data"]:
            address = row["assigned_to_email"]
            if address not in task_people:
                task_people.append(address)
        self._directory = task_people

    def state(self) -> dict:
        if self._pre is None:
            return {}
        result = {
            "analytics_data": copy.deepcopy(self._pre["analytics_data"]),
            "directory_emails": copy.deepcopy(self._pre["directory_emails"]),
            "plots_data": {"columns": ["file_path"], "file_paths": sorted(self._plots)},
        }
        for state_name, table in self._tables.items():
            id_column = TABLE_INFO[state_name][1]
            seed = {}
            new = []
            for row in table:
                encoded = {key: _json_value(value) for key, value in row.items()}
                row_id = row[id_column]
                if row_id in self._seed_ids[state_name]:
                    seed[row_id] = encoded
                else:
                    encoded.pop(id_column, None)
                    new.append(encoded)
            new.sort(key=lambda row: json.dumps(row, sort_keys=True, ensure_ascii=False))
            result[state_name] = {
                "columns": copy.deepcopy(self._pre[state_name]["columns"]),
                "new": new,
                "seed": seed,
            }
        return result

    def call(self, tool: str, args: dict) -> dict:
        original_args = copy.deepcopy(args) if isinstance(args, dict) else args
        response = {"tool": tool, "args": original_args, "ok": False, "result": None, "error": None}
        try:
            if tool not in TOOL_ARGS:
                raise ValueError(f"unknown tool '{tool}'")
            if not isinstance(args, dict):
                raise TypeError("arguments must be a dictionary")
            unknown = [key for key in args if key not in TOOL_ARGS[tool]]
            if unknown:
                raise ValueError(f"unknown argument '{unknown[0]}' for tool '{tool}'")
            converted = {
                key: (value if value is None or isinstance(value, str) else str(value))
                for key, value in args.items()
            }
            result = self._dispatch(tool, converted)
            response["ok"] = True
            response["result"] = result
        except Exception as exc:
            response["error"] = str(exc) or exc.__class__.__name__
        return response

    def _dispatch(self, tool, args):
        if tool.startswith("email."):
            return self._email(tool, args)
        if tool.startswith("calendar."):
            return self._calendar(tool, args)
        if tool.startswith("customer_relationship_manager."):
            return self._crm(tool, args)
        if tool.startswith("project_management."):
            return self._project(tool, args)
        if tool == "company_directory.find_email_address":
            name = args.get("name")
            if not name:
                raise ValueError("Name not provided.")
            matches = [address for address in self._directory if name.lower() in address.lower()]
            if not matches:
                raise ValueError("No employee found with that name.")
            return matches
        return self._analytics_call(tool, args)

    def _rows(self, table):
        return self._tables[table]

    def _find(self, table, row_id):
        id_column = TABLE_INFO[table][1]
        for row in self._rows(table):
            if row[id_column] == row_id:
                return row
        return None

    def _next_id(self, table):
        id_column = TABLE_INFO[table][1]
        maximum = max(int(row[id_column]) for row in self._rows(table))
        return str(maximum + 1).zfill(8)

    def _append(self, table, row):
        self._rows(table).append(row)
        self._created_ids[table].add(row[TABLE_INFO[table][1]])

    def _delete(self, table, row):
        self._rows(table).remove(row)

    @staticmethod
    def _getter(rows, row_id, field, id_column, missing_id, not_found):
        if not row_id:
            raise ValueError(missing_id)
        if not field:
            raise ValueError("Field not provided.")
        row = next((item for item in rows if item[id_column] == row_id), None)
        if row is None:
            raise ValueError(not_found)
        aliases = {"sender": "sender/recipient", "sent_date": "sent_datetime"}
        stored_field = aliases.get(field, field)
        if stored_field not in row:
            raise ValueError("Field not found.")
        value = row[stored_field]
        if isinstance(value, dt.datetime):
            value = value.strftime("%Y-%m-%d %H:%M:%S")
        return {field: copy.deepcopy(value)}

    def _email(self, tool, args):
        rows = self._rows("emails")
        if tool == "email.get_email_information_by_id":
            return self._getter(rows, args.get("email_id"), args.get("field"), "email_id",
                                "Email ID not provided.", "Email not found.")
        if tool == "email.search_emails":
            query = args["query"] if "query" in args else ""
            if query is None:
                raise AttributeError("'NoneType' object has no attribute 'lower'")
            words = query.lower().split()
            date_min = _parse_datetime(args.get("date_min")).date() if args.get("date_min") is not None else None
            date_max = _parse_datetime(args.get("date_max")).date() if args.get("date_max") is not None else None
            matches = []
            for row in rows:
                haystack = (row["subject"] + " " + row["body"] + " " + row["sender/recipient"]).lower()
                if not all(word in haystack for word in words):
                    continue
                sent = _timestamp_text(row["sent_datetime"])
                if date_min is not None and sent.date() < date_min:
                    continue
                if date_max is not None and sent.date() > date_max:
                    continue
                matches.append((sent, row))
            matches.sort(key=lambda item: item[0], reverse=True)
            selected = [row for _, row in matches[:5]]
            date_only = bool(selected) and all(_timestamp_text(row["sent_datetime"]).time() == dt.time() for row in selected)
            output = []
            for row in selected:
                item = copy.deepcopy(row)
                sent = _timestamp_text(row["sent_datetime"])
                item["sent_datetime"] = sent.strftime("%Y-%m-%d" if date_only else "%Y-%m-%d %H:%M:%S")
                output.append(item)
            return output
        if tool == "email.send_email":
            recipient, subject, body = args.get("recipient"), args.get("subject"), args.get("body")
            if not recipient or not subject or not body:
                raise ValueError("Recipient, subject, or body not provided.")
            self._check_recipient(recipient)
            self._send(recipient, subject, body)
            return "Email sent successfully."
        if tool == "email.reply_email":
            email_id, body = args.get("email_id"), args.get("body")
            if not email_id or not body:
                raise ValueError("Email ID or body not provided.")
            row = self._find("emails", email_id)
            if row is None:
                raise ValueError("Email not found.")
            self._send(row["sender/recipient"], row["subject"], body)
            return "Email replied successfully."
        if tool == "email.forward_email":
            email_id, recipient = args.get("email_id"), args.get("recipient")
            if not email_id or not recipient:
                raise ValueError("Email ID or recipient not provided.")
            row = self._find("emails", email_id)
            if row is None:
                raise ValueError("Email not found.")
            self._check_recipient(recipient)
            self._send(recipient, "FW: " + row["subject"], row["body"])
            return "Email forwarded successfully."
        if tool == "email.delete_email":
            email_id = args.get("email_id")
            if not email_id:
                raise ValueError("Email ID not provided.")
            row = self._find("emails", email_id)
            if row is None:
                raise ValueError("Email not found.")
            self._delete("emails", row)
            return "Email deleted successfully."
        raise ValueError(f"unknown tool '{tool}'")

    @staticmethod
    def _check_recipient(recipient):
        if "@" not in recipient or "." not in recipient:
            raise ValueError("Invalid recipient email address.")

    def _send(self, recipient, subject, body):
        row = {
            "email_id": self._next_id("emails"),
            "inbox/outbox": "outbox",
            "sender/recipient": recipient.lower(),
            "subject": subject,
            "sent_datetime": NOW,
            "body": body,
        }
        self._append("emails", row)

    def _calendar(self, tool, args):
        rows = self._rows("calendar_events")
        if tool == "calendar.get_event_information_by_id":
            return self._getter(rows, args.get("event_id"), args.get("field"), "event_id",
                                "Event ID not provided.", "Event not found.")
        if tool == "calendar.search_events":
            query = args["query"] if "query" in args else ""
            if query is None:
                raise AttributeError("'NoneType' object has no attribute 'upper'")
            query = query.upper()
            time_min = _parse_datetime(args.get("time_min")) if args.get("time_min") is not None else None
            time_max = _parse_datetime(args.get("time_max")) if args.get("time_max") is not None else None
            matches = []
            for row in rows:
                if query not in row["event_name"].upper() and query not in row["participant_email"].upper():
                    continue
                if time_min is not None or time_max is not None:
                    start = _parse_datetime(row["event_start"])
                    if time_min is not None:
                        end = start + dt.timedelta(minutes=int(row["duration"]))
                        if end < time_min:
                            continue
                    if time_max is not None and start > time_max:
                        continue
                matches.append(copy.deepcopy(row))
            return matches[:5]
        if tool == "calendar.create_event":
            for key, message in (
                ("event_name", "Event name not provided."),
                ("participant_email", "Participant email not provided."),
                ("event_start", "Event start not provided."),
                ("duration", "Event duration not provided."),
            ):
                if not args.get(key):
                    raise ValueError(message)
            row = {
                "event_id": self._next_id("calendar_events"),
                "event_name": args["event_name"],
                "participant_email": args["participant_email"].lower(),
                "event_start": args["event_start"],
                "duration": args["duration"],
            }
            self._append("calendar_events", row)
            return row["event_id"]
        if tool == "calendar.update_event":
            event_id, field, value = args.get("event_id"), args.get("field"), args.get("new_value")
            if not event_id or not field or value is None:
                raise ValueError("Event ID, field, or new value not provided.")
            row = self._find("calendar_events", event_id)
            if row is None:
                raise ValueError("Event not found.")
            fields = ("event_name", "participant_email", "event_start", "duration")
            if field not in fields:
                raise ValueError("Field not valid. Please choose from: 'event_name', 'participant_email', 'event_start', 'duration'")
            row[field] = value.lower() if field == "participant_email" else value
            return "Event updated successfully."
        if tool == "calendar.delete_event":
            event_id = args.get("event_id")
            if not event_id:
                raise ValueError("Event ID not provided.")
            row = self._find("calendar_events", event_id)
            if row is None:
                raise ValueError("Event not found.")
            self._delete("calendar_events", row)
            return "Event deleted successfully."
        raise ValueError(f"unknown tool '{tool}'")

    def _crm(self, tool, args):
        if tool == "customer_relationship_manager.search_customers":
            fields = (
                "customer_name", "customer_email", "product_interest", "status", "assigned_to_email",
                "last_contact_date_min", "last_contact_date_max", "follow_up_by_min", "follow_up_by_max",
            )
            if not any(args.get(field) for field in fields):
                raise ValueError("No search parameters provided. Please provide at least one parameter.")
            output = []
            for row in self._rows("crm_data"):
                matched = True
                for field in fields[:5]:
                    needle = args.get(field)
                    if needle and (row[field] is None or needle.lower() not in str(row[field]).lower()):
                        matched = False
                        break
                if not matched:
                    continue
                for field, lower, upper in (
                    ("last_contact_date", "last_contact_date_min", "last_contact_date_max"),
                    ("follow_up_by", "follow_up_by_min", "follow_up_by_max"),
                ):
                    low, high = args.get(lower), args.get(upper)
                    value = row[field]
                    if low and (value is None or value < low):
                        matched = False
                    if high and (value is None or value > high):
                        matched = False
                if matched:
                    item = copy.deepcopy(row)
                    if row["customer_id"] not in self._created_ids["crm_data"]:
                        for key, value in item.items():
                            if value is None:
                                item[key] = math.nan
                    output.append(item)
                    if len(output) == 5:
                        break
            return output
        if tool == "customer_relationship_manager.add_customer":
            if not args.get("customer_name") or not args.get("assigned_to_email") or not args.get("status"):
                raise ValueError("Please provide all required fields: customer_name, assigned_to_email, status.")
            self._check_status(args["status"])
            if args.get("product_interest") is not None:
                self._check_product(args["product_interest"])
            row = {"customer_id": self._next_id("crm_data")}
            for field in (
                "assigned_to_email", "customer_name", "customer_email", "customer_phone",
                "last_contact_date", "product_interest", "status", "follow_up_by", "notes",
            ):
                row[field] = args.get(field)
            row["assigned_to_email"] = row["assigned_to_email"].lower()
            if row["customer_email"] is not None:
                row["customer_email"] = row["customer_email"].lower()
            if row["notes"] is None:
                row["notes"] = ""
            self._append("crm_data", row)
            return row["customer_id"]
        if tool == "customer_relationship_manager.update_customer":
            customer_id, field, value = args.get("customer_id"), args.get("field"), args.get("new_value")
            if not customer_id or not field or value is None:
                raise ValueError("Customer ID, field, or new value not provided.")
            fields = (
                "customer_name", "assigned_to_email", "customer_email", "customer_phone",
                "last_contact_date", "product_interest", "status", "notes", "follow_up_by",
            )
            if field not in fields:
                raise ValueError("Field not valid. Please choose from: 'customer_name', 'assigned_to_email', 'customer_email', 'customer_phone', 'last_contact_date', 'product_interest', 'status', 'notes', 'follow_up_by'")
            if field == "status":
                self._check_status(value)
            if field == "product_interest":
                self._check_product(value)
            row = self._find("crm_data", customer_id)
            if row is None:
                raise ValueError("Customer not found.")
            row[field] = value.lower() if field in ("assigned_to_email", "customer_email") else value
            return "Customer updated successfully."
        if tool == "customer_relationship_manager.delete_customer":
            customer_id = args.get("customer_id")
            if not customer_id:
                raise ValueError("Customer ID not provided.")
            row = self._find("crm_data", customer_id)
            if row is None:
                raise ValueError("Customer not found.")
            self._delete("crm_data", row)
            return "Customer deleted successfully."
        raise ValueError(f"unknown tool '{tool}'")

    @staticmethod
    def _check_status(value):
        if value not in STATUSES:
            raise ValueError("Status not valid. Please choose from: 'Qualified', 'Won', 'Lost', 'Lead', 'Proposal'")

    @staticmethod
    def _check_product(value):
        if value not in PRODUCTS:
            raise ValueError("Product interest not valid. Please choose from: 'Software', 'Hardware', 'Services', 'Consulting', 'Training'")

    def _project(self, tool, args):
        if tool == "project_management.get_task_information_by_id":
            return self._getter(self._rows("project_tasks"), args.get("task_id"), args.get("field"), "task_id",
                                "Task ID not provided.", "Task not found.")
        if tool == "project_management.search_tasks":
            fields = ("task_name", "assigned_to_email", "list_name", "due_date", "board")
            if not any(args.get(field) for field in fields):
                raise ValueError("No search parameters provided.")
            output = []
            for row in self._rows("project_tasks"):
                if all(not args.get(field) or args[field].lower() in str(row[field]).lower() for field in fields):
                    output.append(copy.deepcopy(row))
                    if len(output) == 200:
                        break
            return output
        if tool == "project_management.create_task":
            fields = ("task_name", "assigned_to_email", "list_name", "due_date", "board")
            if not all(args.get(field) for field in fields):
                raise ValueError("Missing task details.")
            self._check_list(args["list_name"])
            self._check_board(args["board"])
            assignee = args["assigned_to_email"].lower()
            self._check_assignee(assignee)
            row = {"task_id": self._next_id("project_tasks")}
            row.update({field: args[field] for field in fields})
            row["assigned_to_email"] = assignee
            self._append("project_tasks", row)
            return row["task_id"]
        if tool == "project_management.update_task":
            task_id, field, value = args.get("task_id"), args.get("field"), args.get("new_value")
            if not task_id or not field or value is None:
                raise ValueError("Task ID, field, or new value not provided.")
            if field == "list_name":
                self._check_list(value)
            elif field == "board":
                self._check_board(value)
            elif field == "assigned_to_email":
                self._check_assignee(value.lower())
            row = self._find("project_tasks", task_id)
            if row is None:
                raise ValueError("Task not found.")
            if field not in ("task_name", "assigned_to_email", "list_name", "due_date", "board"):
                raise ValueError("Field not valid.")
            row[field] = value.lower() if field == "assigned_to_email" else value
            return "Task updated successfully."
        if tool == "project_management.delete_task":
            task_id = args.get("task_id")
            if not task_id:
                raise ValueError("Task ID not provided.")
            row = self._find("project_tasks", task_id)
            if row is None:
                raise ValueError("Task not found.")
            self._delete("project_tasks", row)
            return "Task deleted successfully."
        raise ValueError(f"unknown tool '{tool}'")

    @staticmethod
    def _check_list(value):
        if value not in LISTS:
            raise ValueError("List name not valid. Please choose from: 'Backlog', 'In Progress', 'In Review', 'Completed'")

    @staticmethod
    def _check_board(value):
        if value not in BOARDS:
            raise ValueError("Board not valid. Please choose from: 'Back end', 'Front end', 'Design'")

    def _check_assignee(self, value):
        if not any(row["assigned_to_email"] == value for row in self._rows("project_tasks")):
            raise ValueError("Assignee email not valid. Please choose from the list of team members.")

    @staticmethod
    def _make_analytics():
        start = dt.date(2023, 9, 1)
        rows = []
        for index in range(1000):
            day = index % 90
            duration = 20.0 + float((index * 17) % 43)
            rows.append({
                "date_of_visit": (start + dt.timedelta(days=day)).isoformat(),
                "visitor_id": str(index % 200).zfill(8),
                "page_views": str(1 + index % 8),
                "session_duration_seconds": str(duration),
                "traffic_source": ("direct", "referral", "search engine", "social media")[index % 4],
                "user_engaged": False if day == 20 else index % 3 != 0,
            })
        return rows

    def _analytics_call(self, tool, args):
        if tool == "analytics.get_visitor_information_by_id":
            visitor_id = args.get("visitor_id")
            if not visitor_id:
                raise ValueError("Visitor ID not provided.")
            return [copy.deepcopy(row) for row in self._analytics if row["visitor_id"] == visitor_id]
        if tool == "analytics.create_plot":
            if not args.get("time_min"):
                raise ValueError("Start date not provided.")
            if not args.get("time_max"):
                raise ValueError("End date not provided.")
            value = args.get("value_to_plot")
            if value not in PLOT_VALUES:
                raise ValueError("Value to plot must be one of: " + ", ".join(PLOT_VALUES))
            plot_type = args.get("plot_type")
            if plot_type not in PLOT_TYPES:
                raise ValueError("Plot type must be one of: " + ", ".join(PLOT_TYPES))
            path = f"plots/{args['time_min']}_{args['time_max']}_{value}_{plot_type}.png"
            self._plots.append(path)
            return path
        rows = self._analytics
        time_min, time_max = args.get("time_min"), args.get("time_max")
        if time_min is not None:
            rows = [row for row in rows if row["date_of_visit"] >= time_min]
        if time_max is not None:
            rows = [row for row in rows if row["date_of_visit"] <= time_max]
        if tool == "analytics.traffic_source_count" and args.get("traffic_source") is not None:
            rows = [row for row in rows if row["traffic_source"] == args["traffic_source"]]
        dates = sorted({row["date_of_visit"] for row in rows})
        if tool in ("analytics.total_visits_count", "analytics.traffic_source_count"):
            return {date: sum(row["date_of_visit"] == date for row in rows) for date in dates}
        if tool == "analytics.engaged_users_count":
            return {date: sum(row["date_of_visit"] == date and row["user_engaged"] for row in rows) for date in dates}
        if tool == "analytics.get_average_session_duration":
            output = {}
            for date in dates:
                values = [float(row["session_duration_seconds"]) for row in rows if row["date_of_visit"] == date]
                output[date] = sum(values) / len(values)
            return output
        raise ValueError(f"unknown tool '{tool}'")
