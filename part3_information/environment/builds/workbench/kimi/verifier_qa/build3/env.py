import copy
import datetime as dt
import json
import os
import random
import re
from pathlib import Path


DEFAULT_PRE_STATES = "<data>/pre_states"
NOW = "2023-11-30 00:00:00"
TABLES = {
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
    "total_visits", "session_duration_seconds", "user_engaged",
    "visits_direct", "visits_referral", "visits_search_engine", "visits_social_media",
}


class Env:
    def __init__(self):
        self._state = {}
        self._new_ids = {}
        self._original_seed_ids = {}
        self._analytics = None
        self._directory = set()
        self.task_id = None

    def reset(self, task_id: str) -> None:
        self.task_id = task_id
        self._state = {}
        self._new_ids = {name: {} for name in TABLES}
        self._original_seed_ids = {}
        self._analytics = None
        self._directory = set()
        try:
            root = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
            with (root.parent / "pre_state_index.json").open(encoding="utf-8") as handle:
                index = json.load(handle)
            relative = index[task_id]
            path = root / Path(relative).name
            with path.open(encoding="utf-8") as handle:
                self._state = json.load(handle)
            for name in TABLES:
                self._original_seed_ids[name] = set(self._state[name]["seed"])
            for table, field in (("calendar_events", "participant_email"), ("project_tasks", "assigned_to_email"), ("crm_data", "assigned_to_email")):
                self._directory.update(row[field].lower() for row in self._state[table]["seed"].values())
        except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError):
            self._state = {}

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": args, "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str):
                raise ValueError("tool name must be a string")
            if not isinstance(args, dict):
                raise TypeError("arguments must be an object")
            if not self._state:
                raise RuntimeError("environment is not reset")
            handler = getattr(self, "_" + tool.replace(".", "_"), None)
            if handler is None or tool not in TOOL_ARGS:
                raise ValueError(f"unknown tool '{tool}'")
            self._validate_keys(tool, args)
            result = handler(args)
            response["ok"] = True
            response["result"] = result
        except Exception as exc:
            response["error"] = str(exc) or exc.__class__.__name__
        return response

    def _validate_keys(self, tool, args):
        unknown = set(args) - TOOL_ARGS[tool]
        if unknown:
            raise ValueError(f"unknown argument(s): {', '.join(sorted(unknown))}")

    @staticmethod
    def _string(args, name, required=True, default=None):
        if name not in args or args[name] is None:
            if required:
                raise ValueError(f"missing argument '{name}'")
            return default
        value = args[name]
        if not isinstance(value, str):
            raise TypeError(f"argument '{name}' must be a string")
        return value

    @staticmethod
    def _date(value, name):
        if not isinstance(value, str):
            raise TypeError(f"argument '{name}' must be a string")
        try:
            parsed = dt.datetime.strptime(value, "%Y-%m-%d").date()
        except ValueError as exc:
            raise ValueError(f"argument '{name}' must use YYYY-MM-DD") from exc
        if parsed.isoformat() != value:
            raise ValueError(f"argument '{name}' must use YYYY-MM-DD")
        return value

    @staticmethod
    def _datetime(value, name):
        if not isinstance(value, str):
            raise TypeError(f"argument '{name}' must be a string")
        try:
            parsed = dt.datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
        except ValueError as exc:
            raise ValueError(f"argument '{name}' must use YYYY-MM-DD HH:MM:SS") from exc
        if parsed.strftime("%Y-%m-%d %H:%M:%S") != value:
            raise ValueError(f"argument '{name}' must use YYYY-MM-DD HH:MM:SS")
        return value

    @staticmethod
    def _duration(value):
        if isinstance(value, bool) or not isinstance(value, (str, int)):
            raise TypeError("duration must be a whole number of minutes")
        text = str(value)
        if not re.fullmatch(r"[0-9]+", text) or int(text) <= 0:
            raise ValueError("duration must be a positive whole number of minutes")
        return text

    @staticmethod
    def _email(value, name="recipient"):
        if not isinstance(value, str) or not re.fullmatch(r"[^@\s,]+@[^@\s,]+", value.strip()):
            raise ValueError(f"argument '{name}' must be an email address")
        return value.strip().lower()

    def _rows(self, table):
        identifier = TABLES[table]
        for row_id, row in self._state[table]["seed"].items():
            yield row_id, row
        for row_id, row in self._new_ids[table].items():
            yield row_id, {identifier: row_id, **row}

    def _get(self, table, row_id):
        if not isinstance(row_id, str):
            raise TypeError("id must be a string")
        if row_id in self._state[table]["seed"]:
            return self._state[table]["seed"][row_id]
        if row_id in self._new_ids[table]:
            return {TABLES[table]: row_id, **self._new_ids[table][row_id]}
        raise KeyError(f"{TABLES[table]} '{row_id}' not found")

    def _insert(self, table, row):
        identifier = TABLES[table]
        ids = [int(row_id) for row_id, _ in self._rows(table)]
        row_id = f"{max(ids, default=-1) + 1:08d}"
        if row_id in self._original_seed_ids[table]:
            stored = {identifier: row_id, **row}
            self._state[table]["seed"][row_id] = stored
        else:
            stored = dict(row)
            self._state[table]["new"].append(stored)
            self._new_ids[table][row_id] = stored
            self._sort_new(table)
        return row_id

    def _sort_new(self, table):
        self._state[table]["new"].sort(
            key=lambda row: json.dumps(row, sort_keys=True, ensure_ascii=False)
        )

    def _delete(self, table, row_id, noun):
        if not isinstance(row_id, str):
            raise TypeError("id must be a string")
        if row_id in self._state[table]["seed"]:
            del self._state[table]["seed"][row_id]
        elif row_id in self._new_ids[table]:
            row = self._new_ids[table].pop(row_id)
            self._state[table]["new"] = [item for item in self._state[table]["new"] if item is not row]
        else:
            raise KeyError(f"{TABLES[table]} '{row_id}' not found")
        return f"{noun} deleted successfully."

    def _update(self, table, row_id, field, value, noun):
        if field == TABLES[table] or field not in self._state[table]["columns"]:
            raise ValueError(f"invalid field '{field}'")
        if row_id in self._state[table]["seed"]:
            self._state[table]["seed"][row_id][field] = value
        elif row_id in self._new_ids[table]:
            self._new_ids[table][row_id][field] = value
            self._sort_new(table)
        else:
            raise KeyError(f"{TABLES[table]} '{row_id}' not found")
        return f"{noun} updated successfully."

    @staticmethod
    def _timestamp(value):
        return value.get("value") if isinstance(value, dict) else value

    def _email_send_email(self, args):
        recipient = self._email(self._string(args, "recipient"))
        subject = self._string(args, "subject")
        body = self._string(args, "body")
        row = {
            "inbox/outbox": "outbox",
            "sender/recipient": recipient,
            "subject": subject,
            "sent_datetime": {"$type": "Timestamp", "value": NOW},
            "body": body,
        }
        self._insert("emails", row)
        return "Email sent successfully."

    def _email_reply_email(self, args):
        email_id = self._string(args, "email_id")
        body = self._string(args, "body")
        source = self._get("emails", email_id)
        row = {
            "inbox/outbox": "outbox",
            "sender/recipient": source["sender/recipient"].lower(),
            "subject": source["subject"],
            "sent_datetime": {"$type": "Timestamp", "value": NOW},
            "body": body,
        }
        self._insert("emails", row)
        return "Email replied successfully."

    def _email_forward_email(self, args):
        email_id = self._string(args, "email_id")
        recipient = self._email(self._string(args, "recipient"))
        source = self._get("emails", email_id)
        row = {
            "inbox/outbox": "outbox",
            "sender/recipient": recipient,
            "subject": "FW: " + source["subject"],
            "sent_datetime": {"$type": "Timestamp", "value": NOW},
            "body": source["body"],
        }
        self._insert("emails", row)
        return "Email forwarded successfully."

    def _email_delete_email(self, args):
        return self._delete("emails", self._string(args, "email_id"), "Email")

    def _email_get_email_information_by_id(self, args):
        row = copy.deepcopy(self._get("emails", self._string(args, "email_id")))
        field = self._string(args, "field", required=False)
        if field is None:
            return row
        if field == "sent_date":
            field = "sent_datetime"
        if field not in row:
            raise ValueError(f"invalid field '{field}'")
        return {field: row[field]}

    def _email_search_emails(self, args):
        query = self._string(args, "query", required=False, default="")
        date_min = self._string(args, "date_min", required=False)
        date_max = self._string(args, "date_max", required=False)
        if date_min is not None:
            self._date(date_min, "date_min")
        if date_max is not None:
            self._date(date_max, "date_max")
        terms = query.casefold().split()
        matches = []
        for row_id, row in self._rows("emails"):
            timestamp = self._timestamp(row["sent_datetime"])
            day = timestamp[:10]
            haystack = " ".join(str(row[key]) for key in ("subject", "body", "sender/recipient")).casefold()
            if all(term in haystack for term in terms) and (date_min is None or day >= date_min) and (date_max is None or day <= date_max):
                matches.append(copy.deepcopy(row))
        matches.sort(key=lambda row: (self._timestamp(row["sent_datetime"]), row["email_id"]), reverse=True)
        return matches[:5]

    def _calendar_create_event(self, args):
        name = self._string(args, "event_name")
        participant = self._email(self._string(args, "participant_email"), "participant_email")
        start = self._datetime(self._string(args, "event_start"), "event_start")
        duration = self._duration(args.get("duration"))
        row = {"event_name": name, "participant_email": participant, "event_start": start, "duration": duration}
        return self._insert("calendar_events", row)

    def _calendar_delete_event(self, args):
        return self._delete("calendar_events", self._string(args, "event_id"), "Event")

    def _calendar_get_event_information_by_id(self, args):
        return self._get_field("calendar_events", args, "event_id")

    def _calendar_update_event(self, args):
        row_id = self._string(args, "event_id")
        field = self._string(args, "field")
        value = self._string(args, "new_value") if field != "duration" else self._duration(args.get("new_value"))
        if field == "event_start":
            value = self._datetime(value, "new_value")
        elif field == "participant_email":
            value = self._email(value, "new_value")
        elif field not in {"event_name", "duration"}:
            raise ValueError(f"invalid field '{field}'")
        return self._update("calendar_events", row_id, field, value, "Event")

    def _calendar_search_events(self, args):
        query = self._string(args, "query", required=False, default="")
        time_min = self._string(args, "time_min", required=False)
        time_max = self._string(args, "time_max", required=False)
        if time_min is not None:
            self._datetime(time_min, "time_min")
        if time_max is not None:
            self._datetime(time_max, "time_max")
        matches = []
        for _, row in self._rows("calendar_events"):
            start = dt.datetime.strptime(row["event_start"], "%Y-%m-%d %H:%M:%S")
            end = start + dt.timedelta(minutes=int(row["duration"]))
            if time_min is not None and end < dt.datetime.strptime(time_min, "%Y-%m-%d %H:%M:%S"):
                continue
            if time_max is not None and row["event_start"] > time_max:
                continue
            haystack = (row["event_name"] + " " + row["participant_email"]).casefold()
            if all(term in haystack for term in query.casefold().split()):
                matches.append(copy.deepcopy(row))
        matches.sort(key=lambda row: (row["event_start"], row["event_id"]))
        return matches[:5]

    def _company_directory_find_email_address(self, args):
        name = self._string(args, "name").strip().casefold()
        if not name:
            return []
        addresses = set()
        for address in self._directory:
            local = address.split("@", 1)[0]
            full = local.replace(".", " ").casefold()
            if name == full or name in full.split() or name in local.split("."):
                addresses.add(address)
        return sorted(addresses)

    def _customer_relationship_manager_add_customer(self, args):
        name = self._string(args, "customer_name")
        assigned = self._email(self._string(args, "assigned_to_email"), "assigned_to_email")
        status = self._string(args, "status")
        if status not in STATUSES:
            raise ValueError("invalid status")
        product = self._string(args, "product_interest", required=False)
        if product is not None and product not in PRODUCTS:
            raise ValueError("invalid product_interest")
        row = {
            "assigned_to_email": assigned,
            "customer_name": name,
            "customer_email": None,
            "customer_phone": None,
            "last_contact_date": None,
            "product_interest": product,
            "status": status,
            "follow_up_by": None,
            "notes": None,
        }
        for field in ("customer_email", "assigned_to_email"):
            if field in args and args[field] is not None and field == "customer_email":
                row[field] = self._email(args[field], field)
        for field in ("customer_phone", "notes"):
            row[field] = self._string(args, field, required=False)
        for field in ("last_contact_date", "follow_up_by"):
            value = self._string(args, field, required=False)
            row[field] = self._date(value, field) if value is not None else None
        return self._insert("crm_data", row)

    def _customer_relationship_manager_delete_customer(self, args):
        return self._delete("crm_data", self._string(args, "customer_id"), "Customer")

    def _customer_relationship_manager_update_customer(self, args):
        row_id = self._string(args, "customer_id")
        field = self._string(args, "field")
        value = self._string(args, "new_value")
        if field == "status" and value not in STATUSES:
            raise ValueError("invalid status")
        if field == "product_interest" and value not in PRODUCTS:
            raise ValueError("invalid product_interest")
        if field in {"last_contact_date", "follow_up_by"}:
            value = self._date(value, "new_value")
        if field in {"assigned_to_email", "customer_email"}:
            value = self._email(value, "new_value")
        if field not in set(self._state["crm_data"]["columns"]) - {"customer_id"}:
            raise ValueError(f"invalid field '{field}'")
        return self._update("crm_data", row_id, field, value, "Customer")

    def _customer_relationship_manager_search_customers(self, args):
        date_fields = {"last_contact_date_min", "last_contact_date_max", "follow_up_by_min", "follow_up_by_max"}
        for field in date_fields:
            if field in args and args[field] is not None:
                self._date(args[field], field)
        for field in ("customer_name", "customer_email", "product_interest", "status", "assigned_to_email"):
            if field in args and args[field] is not None and not isinstance(args[field], str):
                raise TypeError(f"argument '{field}' must be a string")
        matches = []
        for _, row in self._rows("crm_data"):
            include = True
            for field in ("customer_name", "customer_email"):
                if args.get(field) is not None and args[field].casefold() not in (row[field] or "").casefold():
                    include = False
            for field in ("product_interest", "status"):
                if args.get(field) is not None and row[field] != args[field]:
                    include = False
            if args.get("assigned_to_email") is not None and row["assigned_to_email"] != args["assigned_to_email"].lower():
                include = False
            for prefix, field in (("last_contact_date", "last_contact_date"), ("follow_up_by", "follow_up_by")):
                low, high = args.get(prefix + "_min"), args.get(prefix + "_max")
                if low is not None and (row[field] is None or row[field] < low):
                    include = False
                if high is not None and (row[field] is None or row[field] > high):
                    include = False
            if include:
                matches.append(copy.deepcopy(row))
        matches.sort(key=lambda row: row["customer_id"])
        return matches[:5]

    def _project_management_create_task(self, args):
        row = {
            "task_name": self._string(args, "task_name"),
            "assigned_to_email": self._email(self._string(args, "assigned_to_email"), "assigned_to_email"),
            "list_name": self._string(args, "list_name"),
            "due_date": self._date(self._string(args, "due_date"), "due_date"),
            "board": self._string(args, "board"),
        }
        if row["list_name"] not in LISTS or row["board"] not in BOARDS:
            raise ValueError("invalid list_name or board")
        return self._insert("project_tasks", row)

    def _project_management_delete_task(self, args):
        return self._delete("project_tasks", self._string(args, "task_id"), "Task")

    def _project_management_get_task_information_by_id(self, args):
        return self._get_field("project_tasks", args, "task_id")

    def _project_management_update_task(self, args):
        row_id = self._string(args, "task_id")
        field = self._string(args, "field")
        value = self._string(args, "new_value")
        if field == "list_name" and value not in LISTS:
            raise ValueError("invalid list_name")
        if field == "board" and value not in BOARDS:
            raise ValueError("invalid board")
        if field == "due_date":
            value = self._date(value, "new_value")
        if field == "assigned_to_email":
            value = self._email(value, "new_value")
        if field not in set(self._state["project_tasks"]["columns"]) - {"task_id"}:
            raise ValueError(f"invalid field '{field}'")
        return self._update("project_tasks", row_id, field, value, "Task")

    def _project_management_search_tasks(self, args):
        for field in ("task_name", "assigned_to_email", "list_name", "due_date", "board"):
            if field in args and args[field] is not None and not isinstance(args[field], str):
                raise TypeError(f"argument '{field}' must be a string")
        if args.get("due_date") is not None:
            self._date(args["due_date"], "due_date")
        matches = []
        for _, row in self._rows("project_tasks"):
            include = True
            if args.get("task_name") is not None and args["task_name"].casefold() not in row["task_name"].casefold():
                include = False
            if args.get("assigned_to_email") is not None and row["assigned_to_email"] != args["assigned_to_email"].lower():
                include = False
            for field in ("list_name", "due_date", "board"):
                if args.get(field) is not None and row[field] != args[field]:
                    include = False
            if include:
                matches.append(copy.deepcopy(row))
        matches.sort(key=lambda row: row["task_id"])
        return matches[:200]

    def _get_field(self, table, args, id_field):
        row = copy.deepcopy(self._get(table, self._string(args, id_field)))
        field = self._string(args, "field", required=False)
        if field is None:
            return row
        if field not in row:
            raise ValueError(f"invalid field '{field}'")
        return {field: row[field]}

    def _analytics_rows_data(self):
        if self._analytics is None:
            generator = random.Random(1)
            rows = []
            start = dt.date(2023, 9, 1)
            sources = ["direct", "referral", "search engine", "social media"]
            for index in range(1000):
                rows.append({
                    "date_of_visit": (start + dt.timedelta(days=generator.randint(0, 89))).isoformat(),
                    "visitor_id": f"{index:03d}",
                    "visitors": str(generator.randint(1, 5)),
                    "page_views": str(generator.randint(1, 10)),
                    "session_duration_seconds": str(round(generator.uniform(5.0, 60.0), 1)),
                    "traffic_source": generator.choice(sources),
                    "user_engaged": generator.choice(["True", "False"]),
                })
            self._analytics = rows
            for row in self._analytics:
                row.pop("visitors", None)
        return self._analytics

    def _analytics_range(self, args):
        time_min = self._string(args, "time_min", required=False, default="2023-09-01")
        time_max = self._string(args, "time_max", required=False, default="2023-11-29")
        self._date(time_min, "time_min")
        self._date(time_max, "time_max")
        if time_min > time_max:
            raise ValueError("time_min must not be after time_max")
        return time_min, time_max

    def _analytics_daily(self, args, source=None):
        time_min, time_max = self._analytics_range(args)
        if source is not None and source not in SOURCES:
            raise ValueError("invalid traffic_source")
        result = {}
        if source is not None:
            for row in self._analytics_rows_data():
                day = row["date_of_visit"]
                if time_min <= day <= time_max:
                    result[day] = 0
        for row in self._analytics_rows_data():
            day = row["date_of_visit"]
            if time_min <= day <= time_max and (source is None or row["traffic_source"] == source):
                result[day] = result.get(day, 0) + 1
        return dict(sorted(result.items()))

    def _analytics_total_visits_count(self, args):
        return self._analytics_daily(args)

    def _analytics_traffic_source_count(self, args):
        source = self._string(args, "traffic_source")
        return self._analytics_daily(args, source)

    def _analytics_engaged_users_count(self, args):
        time_min, time_max = self._analytics_range(args)
        result = {}
        for row in self._analytics_rows_data():
            day = row["date_of_visit"]
            if time_min <= day <= time_max:
                result.setdefault(day, 0)
                if row["user_engaged"] == "True":
                    result[day] += 1
        return dict(sorted(result.items()))

    def _analytics_get_average_session_duration(self, args):
        time_min, time_max = self._analytics_range(args)
        values = {}
        for row in self._analytics_rows_data():
            day = row["date_of_visit"]
            if time_min <= day <= time_max:
                values.setdefault(day, []).append(float(row["session_duration_seconds"]))
        return {day: sum(items) / len(items) for day, items in sorted(values.items())}

    def _analytics_get_visitor_information_by_id(self, args):
        visitor_id = self._string(args, "visitor_id")
        for row in self._analytics_rows_data():
            if row["visitor_id"] == visitor_id:
                return copy.deepcopy(row)
        raise KeyError(f"visitor_id '{visitor_id}' not found")

    def _analytics_create_plot(self, args):
        time_min, time_max = self._analytics_range(args)
        value = self._string(args, "value_to_plot", required=False, default="total_visits")
        plot_type = self._string(args, "plot_type", required=False, default="line")
        if value not in PLOT_VALUES or plot_type not in {"bar", "line", "scatter", "histogram"}:
            raise ValueError("invalid value_to_plot or plot_type")
        path = f"plots/{time_min}_{time_max}_{value}_{plot_type}.png"
        self._state["plots_data"]["file_paths"].append(path)
        self._state["plots_data"]["file_paths"].sort()
        return path


TOOL_ARGS = {
    "analytics.create_plot": {"time_min", "time_max", "value_to_plot", "plot_type"},
    "analytics.engaged_users_count": {"time_min", "time_max"},
    "analytics.get_average_session_duration": {"time_min", "time_max"},
    "analytics.get_visitor_information_by_id": {"visitor_id"},
    "analytics.total_visits_count": {"time_min", "time_max"},
    "analytics.traffic_source_count": {"time_min", "time_max", "traffic_source"},
    "calendar.create_event": {"event_name", "participant_email", "event_start", "duration"},
    "calendar.delete_event": {"event_id"},
    "calendar.get_event_information_by_id": {"event_id", "field"},
    "calendar.search_events": {"query", "time_min", "time_max"},
    "calendar.update_event": {"event_id", "field", "new_value"},
    "company_directory.find_email_address": {"name"},
    "customer_relationship_manager.add_customer": {"customer_name", "assigned_to_email", "status", "customer_email", "customer_phone", "last_contact_date", "product_interest", "notes", "follow_up_by"},
    "customer_relationship_manager.delete_customer": {"customer_id"},
    "customer_relationship_manager.search_customers": {"customer_name", "customer_email", "product_interest", "status", "assigned_to_email", "last_contact_date_min", "last_contact_date_max", "follow_up_by_min", "follow_up_by_max"},
    "customer_relationship_manager.update_customer": {"customer_id", "field", "new_value"},
    "email.delete_email": {"email_id"},
    "email.forward_email": {"email_id", "recipient"},
    "email.get_email_information_by_id": {"email_id", "field"},
    "email.reply_email": {"email_id", "body"},
    "email.search_emails": {"query", "date_min", "date_max"},
    "email.send_email": {"recipient", "subject", "body"},
    "project_management.create_task": {"task_name", "assigned_to_email", "list_name", "due_date", "board"},
    "project_management.delete_task": {"task_id"},
    "project_management.get_task_information_by_id": {"task_id", "field"},
    "project_management.search_tasks": {"task_name", "assigned_to_email", "list_name", "due_date", "board"},
    "project_management.update_task": {"task_id", "field", "new_value"},
}
