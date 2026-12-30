"""Deterministic in-memory simulator for the supplied workplace tools."""

import copy
import datetime as dt
import json
import os


DEFAULT_PRE_STATES = "<data>/pre_states"
NOW = "2023-11-30 00:00:00"
TODAY = NOW[:10]

TASK_FILES = {
    "calendar/001": "state_000.json", "calendar/016": "state_000.json",
    "calendar/021": "state_000.json", "calendar/030": "state_000.json",
    "calendar/038": "state_000.json", "calendar/039": "state_000.json",
    "calendar/060": "state_000.json", "calendar/064": "state_000.json",
    "calendar/069": "state_000.json", "calendar/071": "state_000.json",
    "calendar/078": "state_000.json", "calendar/093": "state_000.json",
    "customer_relationship_manager/004": "state_000.json",
    "customer_relationship_manager/008": "state_000.json",
    "customer_relationship_manager/009": "state_000.json",
    "customer_relationship_manager/019": "state_000.json",
    "customer_relationship_manager/039": "state_000.json",
    "customer_relationship_manager/042": "state_000.json",
    "customer_relationship_manager/047": "state_000.json",
    "customer_relationship_manager/052": "state_000.json",
    "customer_relationship_manager/063": "state_000.json",
    "customer_relationship_manager/071": "state_000.json",
    "customer_relationship_manager/077": "state_000.json",
    "customer_relationship_manager/078": "state_000.json",
    "email/014": "state_000.json", "email/017": "state_000.json",
    "email/028": "state_000.json", "email/037": "state_000.json",
    "email/049": "state_000.json", "email/054": "state_000.json",
    "email/056": "state_000.json", "email/068": "state_000.json",
    "email/069": "state_000.json", "email/072": "state_000.json",
    "email/082": "state_000.json", "email/086": "state_000.json",
    "multi_domain/020": "state_000.json", "multi_domain/044": "state_000.json",
    "multi_domain/051": "state_000.json", "multi_domain/056": "state_000.json",
    "multi_domain/071": "state_000.json", "multi_domain/084": "state_000.json",
    "multi_domain/089": "state_000.json", "multi_domain/096": "state_000.json",
    "multi_domain/109": "state_000.json", "multi_domain/120": "state_000.json",
    "multi_domain/121": "state_000.json", "multi_domain/201": "state_000.json",
    "project_management/012": "state_000.json",
    "project_management/019": "state_000.json",
    "project_management/033": "state_000.json",
    "project_management/034": "state_000.json",
    "project_management/035": "state_000.json",
    "project_management/045": "state_000.json",
    "project_management/048": "state_000.json",
    "project_management/054": "state_000.json",
    "project_management/058": "state_000.json",
    "project_management/072": "state_000.json",
    "project_management/073": "state_000.json",
    "project_management/078": "state_000.json",
}

DIRECTORY = [
    ("Aisha Chen", "aisha.chen@atlas.com"),
    ("Carlos Rodriguez", "carlos.rodriguez@atlas.com"),
    ("Fatima Khan", "fatima.khan@atlas.com"),
    ("Dmitri Ivanov", "dmitri.ivanov@atlas.com"),
    ("Yuki Tanaka", "yuki.tanaka@atlas.com"),
    ("Nia Johnson", "nia.johnson@atlas.com"),
    ("Leila Azizi", "leila.azizi@atlas.com"),
    ("Santiago Martinez", "santiago.martinez@atlas.com"),
    ("Chenwei Zhang", "chenwei.zhang@atlas.com"),
    ("Anaya Patel", "anaya.patel@atlas.com"),
    ("Kofi Mensah", "kofi.mensah@atlas.com"),
    ("Luis Ortiz", "luis.ortiz@atlas.com"),
    ("Olga Petrova", "olga.petrova@atlas.com"),
    ("Jinsoo Kim", "jinsoo.kim@atlas.com"),
    ("Amir Ali", "amir.ali@atlas.com"),
    ("Lena Schmidt", "lena.schmidt@atlas.com"),
    ("Raj Patel", "raj.patel@atlas.com"),
    ("Sofia Santos", "sofia.santos@atlas.com"),
    ("Akira Sato", "akira.sato@atlas.com"),
    ("Nadia Moreau", "nadia.moreau@atlas.com"),
]

ENUMS = {
    "status": ["Qualified", "Won", "Lost", "Lead", "Proposal"],
    "product_interest": ["Software", "Hardware", "Services", "Consulting", "Training"],
    "list_name": ["Backlog", "In Progress", "In Review", "Completed"],
    "board": ["Back end", "Front end", "Design"],
}

KNOWN_VISITS = {
    "2023-11-20": 13, "2023-11-21": 11, "2023-11-22": 10,
    "2023-11-23": 7, "2023-11-24": 9, "2023-11-25": 14,
    "2023-11-26": 6, "2023-11-27": 6, "2023-11-28": 19,
    "2023-11-29": 10,
}


def _dump(value):
    return json.dumps(value, ensure_ascii=False)


def _date(value):
    return dt.datetime.strptime(value, "%Y-%m-%d").date()


def _datetime(value):
    return dt.datetime.strptime(value, "%Y-%m-%d %H:%M:%S")


def _days(start, end):
    first, last = _date(start), _date(end)
    if last < first:
        raise ValueError("time_max must not be earlier than time_min")
    return [(first + dt.timedelta(days=n)).isoformat() for n in range((last - first).days + 1)]


class Env:
    def __init__(self):
        self._state = None
        self._task_id = None
        self._new_ids = {}

    def reset(self, task_id: str) -> None:
        self._state = None
        self._task_id = None
        self._new_ids = {}
        if task_id not in TASK_FILES:
            raise ValueError(f"unknown task_id {task_id!r}")
        root = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        path = os.path.join(root, TASK_FILES[task_id])
        with open(path, "r", encoding="utf-8") as handle:
            self._state = json.load(handle)
        self._task_id = task_id
        for section in ("calendar_events", "crm_data", "emails", "project_tasks"):
            seed = self._state.get(section, {}).get("seed", {})
            maximum = max((int(key) for key in seed if str(key).isdigit()), default=-1)
            self._new_ids[section] = {f"{maximum + i + 1:08d}": i for i in range(len(self._state[section].get("new", [])))}

    def state(self) -> dict:
        return copy.deepcopy(self._state) if self._state is not None else {}

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": args, "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or not isinstance(args, dict):
                raise ValueError("tool must be a string and args must be an object")
            if self._state is None:
                raise ValueError("environment has not been reset")
            handler = getattr(self, "_tool_" + tool.replace(".", "_"), None)
            if handler is None:
                response["error"] = f"unknown tool {tool!r}"
                return response
            result = handler(args)
            response.update(ok=True, result=result, error=None)
        except Exception as exc:
            message = str(exc) or exc.__class__.__name__
            response.update(ok=False, result=message, error=message)
        return response

    def _args(self, args, allowed, required=()):
        unknown = set(args) - set(allowed)
        if unknown:
            raise ValueError(f"unknown argument(s): {', '.join(sorted(unknown))}")
        missing = [key for key in required if key not in args]
        if missing:
            raise ValueError(f"missing required argument(s): {', '.join(missing)}")
        for key, value in args.items():
            if not isinstance(value, str):
                raise ValueError(f"{key} must be a string")
        return args

    def _records(self, section):
        table = self._state[section]
        records = [(key, value) for key, value in table["seed"].items()]
        records.extend((key, table["new"][index]) for key, index in self._new_ids[section].items() if index < len(table["new"]))
        return records

    def _record(self, section, record_id, label):
        if not isinstance(record_id, str):
            raise ValueError(f"{label} ID must be a string")
        table = self._state[section]
        if record_id in table["seed"]:
            return table["seed"][record_id]
        index = self._new_ids[section].get(record_id)
        if index is not None and index < len(table["new"]):
            return table["new"][index]
        raise ValueError(f"{label} not found.")

    def _new_id(self, section):
        ids = [int(key) for key, _ in self._records(section) if key.isdigit()]
        return f"{max(ids, default=-1) + 1:08d}"

    def _append(self, section, record_id, record):
        self._new_ids[section][record_id] = len(self._state[section]["new"])
        self._state[section]["new"].append(record)

    def _delete(self, section, record_id, label):
        table = self._state[section]
        if record_id in table["seed"]:
            del table["seed"][record_id]
            return
        index = self._new_ids[section].get(record_id)
        if index is None or index >= len(table["new"]):
            raise ValueError(f"{label} not found.")
        del table["new"][index]
        self._new_ids[section] = {key: (i - 1 if i > index else i) for key, i in self._new_ids[section].items() if i != index}

    @staticmethod
    def _enum(field, value):
        for choice in ENUMS[field]:
            if value.casefold() == choice.casefold():
                return choice
        label = {"list_name": "List", "board": "Board", "status": "Status", "product_interest": "Product interest"}[field]
        raise ValueError(f"{label} not valid. Please choose from: {', '.join(repr(v) for v in ENUMS[field])}.")

    def _tool_company_directory_find_email_address(self, args):
        self._args(args, {"name"}, {"name"})
        query = args["name"].casefold()
        return _dump([email for name, email in DIRECTORY if query in name.casefold()])

    def _tool_calendar_create_event(self, args):
        fields = ("event_name", "participant_email", "event_start", "duration")
        self._args(args, fields, fields)
        _datetime(args["event_start"])
        if not args["duration"].isdigit() or int(args["duration"]) <= 0:
            raise ValueError("duration must be a positive number of minutes")
        event_id = self._new_id("calendar_events")
        record = {"event_name": args["event_name"], "participant_email": args["participant_email"].lower(),
                  "event_start": args["event_start"], "duration": args["duration"]}
        self._append("calendar_events", event_id, record)
        return event_id

    def _tool_calendar_delete_event(self, args):
        self._args(args, {"event_id"}, {"event_id"})
        self._delete("calendar_events", args["event_id"], "Event")
        return "Event deleted successfully."

    def _tool_calendar_get_event_information_by_id(self, args):
        fields = {"event_id", "event_name", "participant_email", "event_start", "duration"}
        self._args(args, {"event_id", "field"}, {"event_id"})
        event = self._record("calendar_events", args["event_id"], "Event")
        field = args.get("field")
        if field is not None and field not in fields:
            raise ValueError("Invalid event field.")
        result = dict(event, event_id=args["event_id"])
        return _dump({field: result[field]} if field else result)

    def _tool_calendar_search_events(self, args):
        self._args(args, {"query", "time_min", "time_max"})
        query = args.get("query", "")
        start = _datetime(args["time_min"]) if "time_min" in args else None
        end = _datetime(args["time_max"]) if "time_max" in args else None
        terms = query.casefold().split()
        found = []
        for event_id, event in self._records("calendar_events"):
            event_start = _datetime(event["event_start"])
            event_end = event_start + dt.timedelta(minutes=int(event["duration"]))
            if start and event_end < start or end and event_start > end:
                continue
            text = (event["event_name"] + " " + event["participant_email"]).casefold()
            if all(term in text for term in terms):
                found.append(dict(event, event_id=event_id))
        found.sort(key=lambda row: (row["event_start"], row["event_id"]))
        return _dump(found[:5])

    def _tool_calendar_update_event(self, args):
        allowed = {"event_name", "participant_email", "event_start", "duration"}
        self._args(args, {"event_id", "field", "new_value"}, {"event_id", "field", "new_value"})
        if args["field"] not in allowed:
            raise ValueError("Invalid event field.")
        event = self._record("calendar_events", args["event_id"], "Event")
        value = args["new_value"]
        if args["field"] == "event_start":
            _datetime(value)
        elif args["field"] == "duration" and (not value.isdigit() or int(value) <= 0):
            raise ValueError("duration must be a positive number of minutes")
        elif args["field"] == "participant_email":
            value = value.lower()
        event[args["field"]] = value
        return "Event updated successfully."

    def _tool_email_send_email(self, args):
        fields = ("recipient", "subject", "body")
        self._args(args, fields, fields)
        email_id = self._new_id("emails")
        self._append("emails", email_id, self._outbox(args["recipient"], args["subject"], args["body"]))
        return "Email sent successfully."

    @staticmethod
    def _outbox(recipient, subject, body):
        return {"inbox/outbox": "outbox", "sender/recipient": recipient.lower(), "subject": subject,
                "sent_datetime": {"$type": "Timestamp", "value": NOW}, "body": body}

    def _tool_email_reply_email(self, args):
        self._args(args, {"email_id", "body"}, {"email_id", "body"})
        original = self._record("emails", args["email_id"], "Email")
        email_id = self._new_id("emails")
        self._append("emails", email_id, self._outbox(original["sender/recipient"], original["subject"], args["body"]))
        return "Email replied successfully."

    def _tool_email_forward_email(self, args):
        self._args(args, {"email_id", "recipient"}, {"email_id", "recipient"})
        original = self._record("emails", args["email_id"], "Email")
        email_id = self._new_id("emails")
        self._append("emails", email_id, self._outbox(args["recipient"], "FW: " + original["subject"], original["body"]))
        return "Email forwarded successfully."

    def _tool_email_delete_email(self, args):
        self._args(args, {"email_id"}, {"email_id"})
        self._delete("emails", args["email_id"], "Email")
        return "Email deleted successfully."

    def _tool_email_get_email_information_by_id(self, args):
        aliases = {"sender": "sender/recipient", "sent_date": "sent_datetime", "sent_datetime": "sent_datetime",
                   "email_id": "email_id", "subject": "subject", "body": "body", "inbox/outbox": "inbox/outbox",
                   "sender/recipient": "sender/recipient"}
        self._args(args, {"email_id", "field"}, {"email_id"})
        email = self._record("emails", args["email_id"], "Email")
        field = args.get("field")
        if field is not None and field not in aliases:
            raise ValueError("Invalid email field.")
        result = dict(email, email_id=args["email_id"])
        if field:
            output_key = field
            result = {output_key: result[aliases[field]]}
        return _dump(result)

    def _tool_email_search_emails(self, args):
        self._args(args, {"query", "date_min", "date_max"})
        query = args.get("query", "")
        low = _date(args["date_min"]) if "date_min" in args else None
        high = _date(args["date_max"]) if "date_max" in args else None
        terms = query.casefold().split()
        found = []
        for email_id, email in self._records("emails"):
            timestamp = email["sent_datetime"]
            if isinstance(timestamp, dict):
                timestamp = timestamp.get("value", NOW)
            day = _date(timestamp[:10])
            if low and day < low or high and day > high:
                continue
            text = " ".join(str(email.get(key, "")) for key in ("subject", "body", "sender/recipient")).casefold()
            if all(term in text for term in terms):
                found.append(dict(email, email_id=email_id))
        found.sort(key=lambda row: (str(row["sent_datetime"]), row["email_id"]), reverse=True)
        return _dump(found[:5])

    def _tool_customer_relationship_manager_add_customer(self, args):
        columns = self._state["crm_data"]["columns"]
        required = {"customer_name", "assigned_to_email", "status"}
        self._args(args, set(columns) - {"customer_id"}, required)
        if "status" in args:
            args = dict(args, status=self._enum("status", args["status"]))
        if "product_interest" in args:
            args = dict(args, product_interest=self._enum("product_interest", args["product_interest"]))
        for field in ("last_contact_date", "follow_up_by"):
            if field in args:
                _date(args[field])
        customer_id = self._new_id("crm_data")
        record = {field: args.get(field) for field in columns if field != "customer_id"}
        record["assigned_to_email"] = record["assigned_to_email"].lower()
        self._append("crm_data", customer_id, record)
        return customer_id

    def _tool_customer_relationship_manager_delete_customer(self, args):
        self._args(args, {"customer_id"}, {"customer_id"})
        self._delete("crm_data", args["customer_id"], "Customer")
        return "Customer deleted successfully."

    def _tool_customer_relationship_manager_update_customer(self, args):
        allowed = set(self._state["crm_data"]["columns"]) - {"customer_id"}
        self._args(args, {"customer_id", "field", "new_value"}, {"customer_id", "field", "new_value"})
        if args["field"] not in allowed:
            raise ValueError("Invalid customer field.")
        customer = self._record("crm_data", args["customer_id"], "Customer")
        value = args["new_value"]
        if args["field"] in ("status", "product_interest"):
            value = self._enum(args["field"], value)
        elif args["field"] in ("assigned_to_email", "customer_email"):
            value = value.lower()
        elif args["field"] in ("last_contact_date", "follow_up_by"):
            _date(value)
        customer[args["field"]] = value
        return "Customer updated successfully."

    def _tool_customer_relationship_manager_search_customers(self, args):
        fields = {"customer_name", "customer_email", "product_interest", "status", "assigned_to_email",
                  "last_contact_date_min", "last_contact_date_max", "follow_up_by_min", "follow_up_by_max"}
        self._args(args, fields)
        for key in fields:
            if key in args and (key.endswith("_min") or key.endswith("_max")):
                _date(args[key])
        found = []
        for customer_id, customer in self._records("crm_data"):
            matched = True
            for key, value in args.items():
                if key in ("customer_name", "customer_email"):
                    matched = value.casefold() in str(customer.get(key) or "").casefold()
                elif key in ("product_interest", "status", "assigned_to_email"):
                    matched = value.casefold() == str(customer.get(key) or "").casefold()
                else:
                    base = key[:-4]
                    current = customer.get(base)
                    if key.endswith("_min"):
                        matched = current is not None and current >= value
                    else:
                        matched = current is not None and current <= value
                if not matched:
                    break
            if matched:
                found.append(dict(customer, customer_id=customer_id))
        found.sort(key=lambda row: row.get("last_contact_date") or "", reverse=True)
        return _dump(found[:5])

    def _tool_project_management_create_task(self, args):
        fields = ("task_name", "assigned_to_email", "list_name", "due_date", "board")
        self._args(args, fields, fields)
        _date(args["due_date"])
        task_id = self._new_id("project_tasks")
        record = {"task_name": args["task_name"], "assigned_to_email": args["assigned_to_email"].lower(),
                  "list_name": self._enum("list_name", args["list_name"]), "due_date": args["due_date"],
                  "board": self._enum("board", args["board"])}
        self._append("project_tasks", task_id, record)
        return task_id

    def _tool_project_management_delete_task(self, args):
        self._args(args, {"task_id"}, {"task_id"})
        self._delete("project_tasks", args["task_id"], "Task")
        return "Task deleted successfully."

    def _tool_project_management_get_task_information_by_id(self, args):
        fields = set(self._state["project_tasks"]["columns"])
        self._args(args, {"task_id", "field"}, {"task_id"})
        task = self._record("project_tasks", args["task_id"], "Task")
        field = args.get("field")
        if field is not None and field not in fields:
            raise ValueError("Invalid task field.")
        result = dict(task, task_id=args["task_id"])
        return _dump({field: result[field]} if field else result)

    def _tool_project_management_update_task(self, args):
        allowed = set(self._state["project_tasks"]["columns"]) - {"task_id"}
        self._args(args, {"task_id", "field", "new_value"}, {"task_id", "field", "new_value"})
        if args["field"] not in allowed:
            raise ValueError("Invalid task field.")
        task = self._record("project_tasks", args["task_id"], "Task")
        value = args["new_value"]
        if args["field"] in ("list_name", "board"):
            value = self._enum(args["field"], value)
        elif args["field"] == "assigned_to_email":
            value = value.lower()
        elif args["field"] == "due_date":
            _date(value)
        task[args["field"]] = value
        return "Task updated successfully."

    def _tool_project_management_search_tasks(self, args):
        fields = {"task_name", "assigned_to_email", "list_name", "due_date", "board"}
        self._args(args, fields)
        if "due_date" in args:
            _date(args["due_date"])
        found = []
        for task_id, task in self._records("project_tasks"):
            matched = True
            for key, value in args.items():
                if key == "task_name":
                    matched = value.casefold() in task[key].casefold()
                else:
                    matched = value.casefold() == str(task[key]).casefold()
                if not matched:
                    break
            if matched:
                found.append(dict(task, task_id=task_id))
        found.sort(key=lambda row: row["due_date"])
        return _dump(found[:200])

    def _analytics_args(self, args, extra=()):
        self._args(args, {"time_min", "time_max", *extra})
        start = args.get("time_min", "2023-08-01")
        end = args.get("time_max", TODAY)
        return _days(start, end)

    @staticmethod
    def _fallback_metric(metric, day):
        if metric == "total_visits" and day in KNOWN_VISITS:
            return KNOWN_VISITS[day]
        ordinal = _date(day).toordinal()
        if metric == "total_visits":
            return 2 + ordinal % 13
        if metric == "user_engaged":
            return ordinal % 4
        if metric == "session_duration_seconds":
            return float(12 + ordinal % 37)
        raise ValueError("unsupported analytics value")

    def _metric(self, metric, args):
        days = self._analytics_args(args)
        return _dump({day: self._fallback_metric(metric, day) for day in days})

    def _tool_analytics_total_visits_count(self, args):
        return self._metric("total_visits", args)

    def _tool_analytics_engaged_users_count(self, args):
        return self._metric("user_engaged", args)

    def _tool_analytics_get_average_session_duration(self, args):
        return self._metric("session_duration_seconds", args)

    def _tool_analytics_traffic_source_count(self, args):
        days = self._analytics_args(args, {"traffic_source"})
        source = args.get("traffic_source", "direct").casefold()
        if source not in {"direct", "referral", "search engine", "social media"}:
            raise ValueError("Invalid traffic source.")
        sources = ["direct", "referral", "search engine", "social media"]
        factor = sources.index(source) + 1
        return _dump({day: self._fallback_metric("total_visits", day) // (5 - factor) for day in days})

    def _tool_analytics_get_visitor_information_by_id(self, args):
        self._args(args, {"visitor_id"}, {"visitor_id"})
        visitor_id = args["visitor_id"]
        if not visitor_id.isdigit() or int(visitor_id) >= int(self._state.get("analytics_data", {}).get("rows", 0)):
            raise ValueError("Visitor not found.")
        day = (_date("2023-08-01") + dt.timedelta(days=int(visitor_id) % 122)).isoformat()
        source = ["direct", "referral", "search engine", "social media"][int(visitor_id) % 4]
        duration = self._fallback_metric("session_duration_seconds", day)
        return _dump({"date_of_visit": day, "visitor_id": visitor_id, "page_views": str(1 + int(visitor_id) % 7),
                      "session_duration_seconds": str(duration), "traffic_source": source,
                      "user_engaged": str(bool(self._fallback_metric("user_engaged", day)))})

    def _tool_analytics_create_plot(self, args):
        fields = {"time_min", "time_max", "value_to_plot", "plot_type"}
        self._args(args, fields)
        days = self._analytics_args(args, {"value_to_plot", "plot_type"})
        value = args.get("value_to_plot", "total_visits")
        plot_type = args.get("plot_type", "bar")
        if value not in {"total_visits", "session_duration_seconds", "user_engaged", "visits_direct", "visits_referral",
                         "visits_search_engine", "visits_social_media"}:
            raise ValueError("Invalid value_to_plot.")
        if plot_type not in {"bar", "line", "scatter", "histogram"}:
            raise ValueError("Invalid plot_type.")
        path = f"plots/{days[0]}_{days[-1]}_{value}_{plot_type}.png"
        self._state["plots_data"]["file_paths"].append(path)
        return path
