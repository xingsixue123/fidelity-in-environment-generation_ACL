"""Deterministic, standard-library workplace tool simulator."""

from __future__ import annotations

import copy
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import random
import re


DEFAULT_PRE_STATES = "<data>/pre_states"
NOW = dt.datetime(2023, 11, 30, 0, 0, 0)

DIRECTORY = {
    "Aisha Chen": "aisha.chen@atlas.com",
    "Akira Sato": "akira.sato@atlas.com",
    "Amir Ali": "amir.ali@atlas.com",
    "Anaya Patel": "anaya.patel@atlas.com",
    "Carlos Rodriguez": "carlos.rodriguez@atlas.com",
    "Chenwei Zhang": "chenwei.zhang@atlas.com",
    "Dmitri Ivanov": "dmitri.ivanov@atlas.com",
    "Fatima Khan": "fatima.khan@atlas.com",
    "Jinsoo Kim": "jinsoo.kim@atlas.com",
    "Kofi Mensah": "kofi.mensah@atlas.com",
    "Leila Azizi": "leila.azizi@atlas.com",
    "Lena Schmidt": "lena.schmidt@atlas.com",
    "Luis Ortiz": "luis.ortiz@atlas.com",
    "Nadia Moreau": "nadia.moreau@atlas.com",
    "Nia Johnson": "nia.johnson@atlas.com",
    "Olga Petrova": "olga.petrova@atlas.com",
    "Raj Patel": "raj.patel@atlas.com",
    "Santiago Martinez": "santiago.martinez@atlas.com",
    "Sofia Santos": "sofia.santos@atlas.com",
    "Yuki Tanaka": "yuki.tanaka@atlas.com",
}

STATUSES = ("Qualified", "Won", "Lost", "Lead", "Proposal")
PRODUCTS = ("Software", "Hardware", "Services", "Consulting", "Training")
LISTS = ("Backlog", "In Progress", "In Review", "Completed")
BOARDS = ("Back end", "Front end", "Design")
TRAFFIC_SOURCES = ("direct", "referral", "search engine", "social media")
PLOT_VALUES = (
    "total_visits",
    "session_duration_seconds",
    "user_engaged",
    "visits_direct",
    "visits_referral",
    "visits_search_engine",
    "visits_social_media",
)

ARGUMENTS = {
    "analytics.create_plot": ({"time_min", "time_max", "value_to_plot", "plot_type"}, set()),
    "analytics.engaged_users_count": ({"time_min", "time_max"}, set()),
    "analytics.get_average_session_duration": ({"time_min", "time_max"}, set()),
    "analytics.get_visitor_information_by_id": ({"visitor_id"}, {"visitor_id"}),
    "analytics.total_visits_count": ({"time_min", "time_max"}, set()),
    "analytics.traffic_source_count": ({"time_min", "time_max", "traffic_source"}, {"traffic_source"}),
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


class ToolError(ValueError):
    pass


def _blank_state() -> dict:
    return {
        "analytics_data": {"rows": 0, "sha256": hashlib.sha256(b"").hexdigest()},
        "calendar_events": {"columns": ["event_id", "event_name", "participant_email", "event_start", "duration"], "new": [], "seed": {}},
        "crm_data": {"columns": ["customer_id", "assigned_to_email", "customer_name", "customer_email", "customer_phone", "last_contact_date", "product_interest", "status", "notes", "follow_up_by"], "new": [], "seed": {}},
        "directory_emails": {"rows": 20, "sha256": ""},
        "emails": {"columns": ["email_id", "inbox/outbox", "sender/recipient", "sent_datetime", "subject", "body"], "new": [], "seed": {}},
        "plots_data": {"columns": ["file_path"], "file_paths": []},
        "project_tasks": {"columns": ["task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"], "new": [], "seed": {}},
    }


def synthetic_analytics_rows(state: dict) -> list[dict]:
    """Reconstruct stable rows when a pre-state contains only their checksum."""
    metadata = state.get("analytics_data", {})
    if isinstance(metadata, dict) and isinstance(metadata.get("data"), list):
        return copy.deepcopy(metadata["data"])
    count = int(metadata.get("rows", 0)) if isinstance(metadata, dict) else 0
    checksum = str(metadata.get("sha256", "")) if isinstance(metadata, dict) else ""
    seed = int(hashlib.sha256(checksum.encode()).hexdigest()[:16], 16)
    rng = random.Random(seed)
    start = dt.date(2023, 1, 1)
    rows = []
    for index in range(count):
        visit_date = start + dt.timedelta(days=rng.randrange(334))
        rows.append({
            "date_of_visit": visit_date.isoformat(),
            "visitor_id": f"{index:03d}",
            "page_views": str(rng.randint(1, 12)),
            "session_duration_seconds": str(float(rng.randint(1, 2400)) / 10),
            "traffic_source": rng.choice(TRAFFIC_SOURCES),
            "user_engaged": str(rng.random() < 0.55),
        })
    return rows


def _date(value: str) -> dt.date:
    try:
        return dt.datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError) as exc:
        raise ToolError(f"invalid date {value!r}; expected YYYY-MM-DD") from exc


def _datetime(value: str) -> dt.datetime:
    try:
        return dt.datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError) as exc:
        raise ToolError(f"invalid datetime {value!r}; expected YYYY-MM-DD HH:MM:SS") from exc


def _email(value: str) -> str:
    if not re.fullmatch(r"[^\s@]+@[^\s@]+", value):
        raise ToolError(f"invalid email address {value!r}")
    return value


def _choice(value: str, choices: tuple[str, ...], label: str) -> str:
    folded = value.casefold().replace("_", " ").replace("-", " ")
    for choice in choices:
        if folded == choice.casefold().replace("-", " "):
            return choice
    raise ToolError(f"invalid {label} {value!r}; expected one of {', '.join(choices)}")


def _words_match(query: str, text: str) -> bool:
    folded = text.casefold()
    return all(word in folded for word in query.casefold().split())


class Env:
    def __init__(self) -> None:
        self._state = _blank_state()
        self._task_id: str | None = None
        self._load_error = "reset(task_id) must be called before tools are used"
        self._now = NOW
        self._analytics_cache: list[dict] | None = None

    def reset(self, task_id: str) -> None:
        self._task_id = task_id
        self._now = NOW
        self._analytics_cache = None
        try:
            pre_dir = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
            with (pre_dir.parent / "pre_state_index.json").open(encoding="utf-8") as handle:
                index = json.load(handle)
            relative_path = index[task_id]
            with (pre_dir / Path(relative_path).name).open(encoding="utf-8") as handle:
                loaded = json.load(handle)
            if not isinstance(loaded, dict):
                raise ToolError("pre-state is not a JSON object")
            self._state = loaded
            self._load_error = ""
        except Exception as exc:
            self._state = _blank_state()
            self._load_error = f"could not reset task {task_id!r}: {exc}"

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        try:
            safe_args = copy.deepcopy(args)
        except Exception:
            safe_args = repr(args)
        response = {"tool": tool, "args": safe_args, "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or tool not in ARGUMENTS:
                raise ToolError(f"unknown tool {tool!r}")
            if self._load_error:
                raise ToolError(self._load_error)
            if not isinstance(args, dict):
                raise ToolError("arguments must be a JSON object")
            allowed, required = ARGUMENTS[tool]
            unknown = sorted(set(args) - allowed)
            if unknown:
                raise ToolError(f"unknown argument(s): {', '.join(unknown)}")
            missing = sorted(key for key in required if key not in args)
            if missing:
                raise ToolError(f"missing required argument(s): {', '.join(missing)}")
            for key, value in args.items():
                if not isinstance(value, str):
                    raise ToolError(f"argument {key!r} must be a string")
            method = getattr(self, "_" + tool.replace(".", "_"))
            result = method(args)
            json.dumps(result, allow_nan=False)
            response.update(ok=True, result=result, error=None)
        except Exception as exc:
            response.update(ok=False, result=None, error=str(exc) or exc.__class__.__name__)
        return response

    def _records(self, table: str) -> list[dict]:
        group = self._state[table]
        return list(group["seed"].values()) + list(group["new"])

    def _find(self, table: str, id_field: str, record_id: str) -> dict:
        for record in self._records(table):
            if record.get(id_field) == record_id:
                return record
        raise ToolError(f"{id_field} {record_id!r} was not found")

    def _delete(self, table: str, id_field: str, record_id: str) -> None:
        group = self._state[table]
        if record_id in group["seed"]:
            del group["seed"][record_id]
            return
        for index, record in enumerate(group["new"]):
            if record.get(id_field) == record_id:
                del group["new"][index]
                return
        raise ToolError(f"{id_field} {record_id!r} was not found")

    def _next_id(self, table: str, id_field: str) -> str:
        numbers = [int(record[id_field]) for record in self._records(table) if str(record.get(id_field, "")).isdigit()]
        return f"{max(numbers, default=-1) + 1:08d}"

    @staticmethod
    def _field(record: dict, field: str | None, fields: tuple[str, ...]) -> dict:
        if field is None or field == "":
            return copy.deepcopy(record)
        if field not in fields:
            raise ToolError(f"invalid field {field!r}; expected one of {', '.join(fields)}")
        return {field: copy.deepcopy(record[field])}

    def _analytics_range(self, args: dict) -> tuple[dt.date, dt.date, list[dict]]:
        if self._analytics_cache is None:
            self._analytics_cache = synthetic_analytics_rows(self._state)
        rows = self._analytics_cache
        dates = [_date(row["date_of_visit"]) for row in rows]
        minimum = _date(args["time_min"]) if args.get("time_min") else min(dates, default=NOW.date())
        maximum = _date(args["time_max"]) if args.get("time_max") else max(dates, default=NOW.date())
        if minimum > maximum:
            raise ToolError("time_min must not be after time_max")
        return minimum, maximum, rows

    def _analytics_daily(self, args: dict, mode: str, source: str | None = None) -> dict:
        minimum, maximum, rows = self._analytics_range(args)
        selected = []
        for row in rows:
            day = _date(row["date_of_visit"])
            if minimum <= day <= maximum and (source is None or row["traffic_source"] == source):
                selected.append(row)
        answer = {}
        day = minimum
        while day <= maximum:
            daily = [row for row in selected if row["date_of_visit"] == day.isoformat()]
            if mode == "count":
                value = len(daily)
            elif mode == "engaged":
                value = sum(row["user_engaged"] == "True" for row in daily)
            else:
                value = round(sum(float(row["session_duration_seconds"]) for row in daily) / len(daily), 1) if daily else 0.0
            answer[day.isoformat()] = value
            day += dt.timedelta(days=1)
        return answer

    def _analytics_total_visits_count(self, args: dict) -> dict:
        return self._analytics_daily(args, "count")

    def _analytics_engaged_users_count(self, args: dict) -> dict:
        return self._analytics_daily(args, "engaged")

    def _analytics_get_average_session_duration(self, args: dict) -> dict:
        return self._analytics_daily(args, "average")

    def _analytics_traffic_source_count(self, args: dict) -> dict:
        source = _choice(args["traffic_source"], TRAFFIC_SOURCES, "traffic_source")
        return self._analytics_daily(args, "count", source)

    def _analytics_get_visitor_information_by_id(self, args: dict) -> dict:
        if self._analytics_cache is None:
            self._analytics_cache = synthetic_analytics_rows(self._state)
        for row in self._analytics_cache:
            if row["visitor_id"] == args["visitor_id"]:
                return copy.deepcopy(row)
        raise ToolError(f"visitor_id {args['visitor_id']!r} was not found")

    def _analytics_create_plot(self, args: dict) -> str:
        minimum, maximum, _ = self._analytics_range(args)
        value = args.get("value_to_plot") or "total_visits"
        plot_type = args.get("plot_type") or "bar"
        if value not in PLOT_VALUES:
            raise ToolError(f"invalid value_to_plot {value!r}")
        if plot_type not in ("bar", "line", "scatter", "histogram"):
            raise ToolError(f"invalid plot_type {plot_type!r}")
        path = f"plots/{minimum.isoformat()}_{maximum.isoformat()}_{value}_{plot_type}.png"
        if path not in self._state["plots_data"]["file_paths"]:
            self._state["plots_data"]["file_paths"].append(path)
        return path

    def _company_directory_find_email_address(self, args: dict) -> list[str]:
        query = args["name"].strip().casefold()
        if not query:
            raise ToolError("name must not be empty")
        return sorted(email for name, email in DIRECTORY.items() if _words_match(query, name))

    def _calendar_search_events(self, args: dict) -> list[dict]:
        query = args.get("query", "")
        minimum = _datetime(args["time_min"]) if args.get("time_min") else None
        maximum = _datetime(args["time_max"]) if args.get("time_max") else None
        if minimum and maximum and minimum > maximum:
            raise ToolError("time_min must not be after time_max")
        matches = []
        for event in self._records("calendar_events"):
            start = _datetime(event["event_start"])
            end = start + dt.timedelta(minutes=int(event["duration"]))
            if minimum and end < minimum:
                continue
            if maximum and start > maximum:
                continue
            if not _words_match(query, event["event_name"] + " " + event["participant_email"]):
                continue
            matches.append(event)
        matches.sort(key=lambda event: (event["event_start"], event["event_id"]))
        return copy.deepcopy(matches[:5])

    def _calendar_get_event_information_by_id(self, args: dict) -> dict:
        event = self._find("calendar_events", "event_id", args["event_id"])
        return self._field(event, args.get("field"), ("event_id", "event_name", "participant_email", "event_start", "duration"))

    def _calendar_create_event(self, args: dict) -> str:
        if not args["event_name"]:
            raise ToolError("event_name must not be empty")
        start = _datetime(args["event_start"])
        try:
            duration = int(args["duration"])
        except ValueError as exc:
            raise ToolError("duration must be a positive integer number of minutes") from exc
        if duration <= 0 or str(duration) != args["duration"]:
            raise ToolError("duration must be a positive integer number of minutes")
        event_id = self._next_id("calendar_events", "event_id")
        self._state["calendar_events"]["new"].append({
            "event_id": event_id,
            "event_name": args["event_name"],
            "participant_email": _email(args["participant_email"]),
            "event_start": start.strftime("%Y-%m-%d %H:%M:%S"),
            "duration": str(duration),
        })
        return event_id

    def _calendar_update_event(self, args: dict) -> str:
        event = self._find("calendar_events", "event_id", args["event_id"])
        field, value = args["field"], args["new_value"]
        if field not in ("event_name", "participant_email", "event_start", "duration"):
            raise ToolError(f"invalid field {field!r}")
        if not value:
            raise ToolError("new_value must not be empty")
        if field == "event_start":
            value = _datetime(value).strftime("%Y-%m-%d %H:%M:%S")
        elif field == "participant_email":
            value = _email(value)
        elif field == "duration":
            if not value.isdigit() or int(value) <= 0:
                raise ToolError("duration must be a positive integer number of minutes")
        event[field] = value
        return "Event updated successfully."

    def _calendar_delete_event(self, args: dict) -> str:
        self._delete("calendar_events", "event_id", args["event_id"])
        return "Event deleted successfully."

    def _email_search_emails(self, args: dict) -> list[dict]:
        query = args.get("query", "")
        minimum = _date(args["date_min"]) if args.get("date_min") else None
        maximum = _date(args["date_max"]) if args.get("date_max") else None
        if minimum and maximum and minimum > maximum:
            raise ToolError("date_min must not be after date_max")
        matches = []
        for email in self._records("emails"):
            sent = _datetime(email["sent_datetime"])
            if minimum and sent.date() < minimum:
                continue
            if maximum and sent.date() > maximum:
                continue
            text = email["subject"] + " " + email["body"] + " " + email["sender/recipient"]
            if _words_match(query, text):
                matches.append(email)
        matches.sort(key=lambda email: (email["sent_datetime"], email["email_id"]), reverse=True)
        return copy.deepcopy(matches[:5])

    def _email_get_email_information_by_id(self, args: dict) -> dict:
        email = self._find("emails", "email_id", args["email_id"])
        fields = ("email_id", "inbox/outbox", "sender/recipient", "sent_datetime", "subject", "body")
        field = args.get("field")
        aliases = {"sender": "sender/recipient", "sent_date": "sent_datetime"}
        if field in aliases:
            return {field: copy.deepcopy(email[aliases[field]])}
        return self._field(email, field, fields)

    def _new_email(self, recipient: str, subject: str, body: str) -> None:
        email_id = self._next_id("emails", "email_id")
        self._state["emails"]["new"].append({
            "email_id": email_id,
            "inbox/outbox": "outbox",
            "sender/recipient": _email(recipient),
            "sent_datetime": self._now.strftime("%Y-%m-%d %H:%M:%S"),
            "subject": subject,
            "body": body,
        })

    def _email_send_email(self, args: dict) -> str:
        if not args["subject"]:
            raise ToolError("subject must not be empty")
        self._new_email(args["recipient"], args["subject"], args["body"])
        return "Email sent successfully."

    def _email_reply_email(self, args: dict) -> str:
        original = self._find("emails", "email_id", args["email_id"])
        subject = original["subject"]
        if not subject.casefold().startswith("re:"):
            subject = "Re: " + subject
        self._new_email(original["sender/recipient"], subject, args["body"])
        return "Email replied successfully."

    def _email_forward_email(self, args: dict) -> str:
        original = self._find("emails", "email_id", args["email_id"])
        subject = original["subject"]
        if not subject.casefold().startswith("fwd:"):
            subject = "Fwd: " + subject
        self._new_email(args["recipient"], subject, original["body"])
        return "Email forwarded successfully."

    def _email_delete_email(self, args: dict) -> str:
        self._delete("emails", "email_id", args["email_id"])
        return "Email deleted successfully."

    def _customer_relationship_manager_search_customers(self, args: dict) -> list[dict]:
        date_fields = ("last_contact_date_min", "last_contact_date_max", "follow_up_by_min", "follow_up_by_max")
        parsed = {key: _date(args[key]) for key in date_fields if args.get(key)}
        if parsed.get("last_contact_date_min") and parsed.get("last_contact_date_max") and parsed["last_contact_date_min"] > parsed["last_contact_date_max"]:
            raise ToolError("last_contact_date_min must not be after last_contact_date_max")
        if parsed.get("follow_up_by_min") and parsed.get("follow_up_by_max") and parsed["follow_up_by_min"] > parsed["follow_up_by_max"]:
            raise ToolError("follow_up_by_min must not be after follow_up_by_max")
        matches = []
        for customer in self._records("crm_data"):
            if args.get("customer_name") and args["customer_name"].casefold() not in customer["customer_name"].casefold():
                continue
            exact_match = True
            for field in ("customer_email", "assigned_to_email"):
                if args.get(field) and args[field].casefold() != str(customer.get(field) or "").casefold():
                    exact_match = False
            for field, choices in (("status", STATUSES), ("product_interest", PRODUCTS)):
                if args.get(field) and _choice(args[field], choices, field) != customer.get(field):
                    exact_match = False
            if not exact_match:
                continue
            for prefix, field in (("last_contact_date", "last_contact_date"), ("follow_up_by", "follow_up_by")):
                value = customer.get(field)
                if parsed.get(prefix + "_min") and (not value or _date(value) < parsed[prefix + "_min"]):
                    exact_match = False
                if parsed.get(prefix + "_max") and (not value or _date(value) > parsed[prefix + "_max"]):
                    exact_match = False
            if exact_match:
                matches.append(customer)
        matches.sort(key=lambda customer: customer["customer_id"])
        return copy.deepcopy(matches[:5])

    def _customer_relationship_manager_add_customer(self, args: dict) -> str:
        if not args["customer_name"]:
            raise ToolError("customer_name must not be empty")
        customer_id = self._next_id("crm_data", "customer_id")
        customer = {field: args.get(field) for field in self._state["crm_data"]["columns"] if field != "customer_id"}
        customer["customer_id"] = customer_id
        customer["status"] = _choice(args["status"], STATUSES, "status")
        _email(args["assigned_to_email"])
        if args.get("customer_email"):
            _email(args["customer_email"])
        if args.get("product_interest"):
            customer["product_interest"] = _choice(args["product_interest"], PRODUCTS, "product_interest")
        for field in ("last_contact_date", "follow_up_by"):
            if args.get(field):
                _date(args[field])
        self._state["crm_data"]["new"].append(customer)
        return customer_id

    def _customer_relationship_manager_update_customer(self, args: dict) -> str:
        customer = self._find("crm_data", "customer_id", args["customer_id"])
        field, value = args["field"], args["new_value"]
        fields = ("customer_name", "assigned_to_email", "customer_email", "customer_phone", "last_contact_date", "product_interest", "status", "notes", "follow_up_by")
        if field not in fields:
            raise ToolError(f"invalid field {field!r}")
        if field == "status":
            value = _choice(value, STATUSES, "status")
        elif field == "product_interest":
            value = _choice(value, PRODUCTS, "product_interest")
        elif field in ("last_contact_date", "follow_up_by") and value:
            _date(value)
        elif field in ("assigned_to_email", "customer_email") and value:
            _email(value)
        customer[field] = value
        return "Customer updated successfully."

    def _customer_relationship_manager_delete_customer(self, args: dict) -> str:
        self._delete("crm_data", "customer_id", args["customer_id"])
        return "Customer deleted successfully."

    def _project_management_search_tasks(self, args: dict) -> list[dict]:
        if args.get("due_date"):
            _date(args["due_date"])
        matches = []
        for task in self._records("project_tasks"):
            if args.get("task_name") and args["task_name"].casefold() not in task["task_name"].casefold():
                continue
            matched = True
            if args.get("assigned_to_email") and args["assigned_to_email"].casefold() != task["assigned_to_email"].casefold():
                matched = False
            if args.get("list_name") and _choice(args["list_name"], LISTS, "list_name") != task["list_name"]:
                matched = False
            if args.get("board") and _choice(args["board"], BOARDS, "board") != task["board"]:
                matched = False
            if args.get("due_date") and args["due_date"] != task["due_date"]:
                matched = False
            if matched:
                matches.append(task)
        matches.sort(key=lambda task: task["task_id"])
        return copy.deepcopy(matches[:200])

    def _project_management_get_task_information_by_id(self, args: dict) -> dict:
        task = self._find("project_tasks", "task_id", args["task_id"])
        return self._field(task, args.get("field"), ("task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"))

    def _project_management_create_task(self, args: dict) -> str:
        if not args["task_name"]:
            raise ToolError("task_name must not be empty")
        _date(args["due_date"])
        _email(args["assigned_to_email"])
        task_id = self._next_id("project_tasks", "task_id")
        self._state["project_tasks"]["new"].append({
            "task_id": task_id,
            "task_name": args["task_name"],
            "assigned_to_email": args["assigned_to_email"],
            "list_name": _choice(args["list_name"], LISTS, "list_name"),
            "due_date": args["due_date"],
            "board": _choice(args["board"], BOARDS, "board"),
        })
        return task_id

    def _project_management_update_task(self, args: dict) -> str:
        task = self._find("project_tasks", "task_id", args["task_id"])
        field, value = args["field"], args["new_value"]
        if field not in ("task_name", "assigned_to_email", "list_name", "due_date", "board"):
            raise ToolError(f"invalid field {field!r}")
        if not value:
            raise ToolError("new_value must not be empty")
        if field == "list_name":
            value = _choice(value, LISTS, "list_name")
        elif field == "board":
            value = _choice(value, BOARDS, "board")
        elif field == "due_date":
            _date(value)
        elif field == "assigned_to_email":
            _email(value)
        task[field] = value
        return "Task updated successfully."

    def _project_management_delete_task(self, args: dict) -> str:
        self._delete("project_tasks", "task_id", args["task_id"])
        return "Task deleted successfully."
