"""Deterministic workplace tool simulator.

Only the pre-state index and the selected pre-state are read from disk.  The
module deliberately does not create plot files: plots are represented by their
paths in ``plots_data`` just as they are in the supplied state.
"""

from __future__ import annotations

import copy
import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any


DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)


class ToolError(Exception):
    pass


def _arguments(**items: tuple[str, ...]) -> dict[str, tuple[bool, set[str]]]:
    return {name: (spec[0] == "required", set(spec[1:])) for name, spec in items.items()}


# Empty schemas in tools.json do not provide machine-readable properties, so
# these are transcribed from the documented parameter lists.
SPECS = _arguments(
    **{
        "analytics.create_plot": ("optional", "time_min", "time_max", "value_to_plot", "plot_type"),
        "analytics.engaged_users_count": ("optional", "time_min", "time_max"),
        "analytics.get_average_session_duration": ("optional", "time_min", "time_max"),
        "analytics.get_visitor_information_by_id": ("required", "visitor_id"),
        "analytics.total_visits_count": ("optional", "time_min", "time_max"),
        "analytics.traffic_source_count": ("optional", "time_min", "time_max", "traffic_source"),
        "calendar.create_event": ("required", "event_name", "participant_email", "event_start", "duration"),
        "calendar.delete_event": ("required", "event_id"),
        "calendar.get_event_information_by_id": ("required", "event_id", "field"),
        "calendar.search_events": ("optional", "query", "time_min", "time_max"),
        "calendar.update_event": ("required", "event_id", "field", "new_value"),
        "company_directory.find_email_address": ("required", "name"),
        "customer_relationship_manager.add_customer": (
            "required", "customer_name", "assigned_to_email", "status", "customer_email",
            "customer_phone", "last_contact_date", "product_interest", "notes", "follow_up_by",
        ),
        "customer_relationship_manager.delete_customer": ("required", "customer_id"),
        "customer_relationship_manager.search_customers": (
            "optional", "customer_name", "customer_email", "product_interest", "status",
            "assigned_to_email", "last_contact_date_min", "last_contact_date_max",
            "follow_up_by_min", "follow_up_by_max",
        ),
        "customer_relationship_manager.update_customer": ("required", "customer_id", "field", "new_value"),
        "email.delete_email": ("required", "email_id"),
        "email.forward_email": ("required", "email_id", "recipient"),
        "email.get_email_information_by_id": ("required", "email_id", "field"),
        "email.reply_email": ("required", "email_id", "body"),
        "email.search_emails": ("optional", "query", "date_min", "date_max"),
        "email.send_email": ("required", "recipient", "subject", "body"),
        "project_management.create_task": (
            "required", "task_name", "assigned_to_email", "list_name", "due_date", "board",
        ),
        "project_management.delete_task": ("required", "task_id"),
        "project_management.get_task_information_by_id": ("required", "task_id", "field"),
        "project_management.search_tasks": (
            "optional", "task_name", "assigned_to_email", "list_name", "due_date", "board",
        ),
        "project_management.update_task": ("required", "task_id", "field", "new_value"),
    }
)

REQUIRED = {
    "customer_relationship_manager.add_customer": {"customer_name", "assigned_to_email", "status"},
}
for _name, (_required, _fields) in SPECS.items():
    if _required:
        REQUIRED[_name] = set(_fields)
# ``field`` is optional in the three get-information tools.
for _name in (
    "calendar.get_event_information_by_id",
    "email.get_email_information_by_id",
    "project_management.get_task_information_by_id",
):
    REQUIRED[_name].discard("field")
# Optional analytics ranges default to the available data's full range.
REQUIRED["analytics.traffic_source_count"] = {"traffic_source"}
REQUIRED["analytics.create_plot"] = set()
REQUIRED["customer_relationship_manager.add_customer"] = {
    "customer_name", "assigned_to_email", "status",
}


class Env:
    def reset(self, task_id: str) -> None:
        root = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        with (root.parent / "pre_state_index.json").open("r", encoding="utf-8") as handle:
            index = json.load(handle)
        if not isinstance(task_id, str) or task_id not in index:
            raise ValueError(f"unknown task_id {task_id!r}")
        relative = Path(index[task_id])
        if relative.is_absolute() or ".." in relative.parts or relative.parts[0] != "pre_states":
            raise ValueError("invalid pre-state path in index")
        # Index paths are relative to the index's directory, not to pre_states.
        with (root.parent / relative).open("r", encoding="utf-8") as handle:
            loaded = json.load(handle)
        if not isinstance(loaded, dict):
            raise ValueError("pre-state must be a JSON object")
        self._state = loaded
        self.task_id = task_id
        configured_now = loaded.get("current_datetime", loaded.get("now", "2023-11-30 00:00:00"))
        self._now = self._datetime(configured_now, "current_datetime")

    def state(self) -> dict:
        self._require_reset()
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        result: Any = None
        error: str | None = None
        try:
            self._require_reset()
            if not isinstance(tool, str) or tool not in SPECS:
                raise ToolError(f"unknown tool {tool!r}")
            self._validate_args(tool, args)
            handler = getattr(self, "_" + tool.replace(".", "_"))
            result = handler(args)
            json.dumps(result, allow_nan=False)
        except Exception as exc:
            # Tool calls are an agent-facing boundary: bad input and absent data
            # become ordinary failed calls rather than exceptions.
            result = None
            error = str(exc) or exc.__class__.__name__
        return {
            "tool": tool,
            "args": copy.deepcopy(args) if isinstance(args, dict) else args,
            "ok": error is None,
            "result": result,
            "error": error,
        }

    def _require_reset(self) -> None:
        if not hasattr(self, "_state"):
            raise ToolError("environment has not been reset")

    @staticmethod
    def _validate_args(tool: str, args: dict) -> None:
        if not isinstance(args, dict):
            raise ToolError("args must be an object")
        unknown = set(args) - SPECS[tool][1]
        if unknown:
            raise ToolError(f"unknown argument(s): {', '.join(sorted(map(str, unknown)))}")
        missing = REQUIRED.get(tool, set()) - set(args)
        if missing:
            raise ToolError(f"missing required argument(s): {', '.join(sorted(missing))}")
        for key, value in args.items():
            if not isinstance(value, str):
                raise ToolError(f"argument {key!r} must be a string")
            if key in REQUIRED.get(tool, set()) and not value.strip():
                raise ToolError(f"argument {key!r} must not be empty")

    @staticmethod
    def _date(value: str, field: str = "date") -> datetime:
        try:
            parsed = datetime.strptime(value, "%Y-%m-%d")
        except (TypeError, ValueError):
            raise ToolError(f"{field} must use YYYY-MM-DD format") from None
        if parsed.strftime("%Y-%m-%d") != value:
            raise ToolError(f"{field} must use YYYY-MM-DD format")
        return parsed

    @staticmethod
    def _datetime(value: str, field: str = "datetime") -> datetime:
        try:
            parsed = datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
        except (TypeError, ValueError):
            raise ToolError(f"{field} must use YYYY-MM-DD HH:MM:SS format") from None
        if parsed.strftime("%Y-%m-%d %H:%M:%S") != value:
            raise ToolError(f"{field} must use YYYY-MM-DD HH:MM:SS format")
        return parsed

    @staticmethod
    def _email(value: str, field: str = "email") -> str:
        if not isinstance(value, str) or value.strip() != value or "@" not in value or " " in value:
            raise ToolError(f"invalid {field} address")
        return value

    @staticmethod
    def _identifier(value: str, kind: str) -> str:
        if not isinstance(value, str) or len(value) != 8 or not value.isdigit():
            raise ToolError(f"{kind} must be an 8-digit ID")
        return value

    def _domain(self, name: str) -> dict:
        try:
            domain = self._state[name]
            if not isinstance(domain, dict) or not isinstance(domain.get("seed"), dict):
                raise TypeError
            domain.setdefault("new", [])
            if not isinstance(domain["new"], list):
                raise TypeError
            return domain
        except (KeyError, TypeError):
            raise ToolError(f"missing or invalid {name} data") from None

    def _rows(self, name: str) -> list[dict]:
        domain = self._domain(name)
        return list(domain["seed"].values()) + list(domain["new"])

    def _find(self, name: str, id_field: str, identifier: str) -> tuple[dict, dict | None, int | None]:
        self._identifier(identifier, id_field)
        domain = self._domain(name)
        if identifier in domain["seed"]:
            return domain["seed"][identifier], None, None
        for index, row in enumerate(domain["new"]):
            if isinstance(row, dict) and row.get(id_field) == identifier:
                return row, domain, index
        raise ToolError(f"{id_field} {identifier!r} not found")

    def _delete(self, name: str, id_field: str, identifier: str) -> None:
        _row, new_domain, index = self._find(name, id_field, identifier)
        if new_domain is None:
            del self._state[name]["seed"][identifier]
        else:
            del new_domain["new"][index]

    def _next_id(self, name: str, id_field: str) -> str:
        numbers = []
        for row in self._rows(name):
            value = row.get(id_field)
            if isinstance(value, str) and value.isdigit():
                numbers.append(int(value))
        return f"{max(numbers, default=-1) + 1:08d}"

    @staticmethod
    def _terms_match(query: str, text: str) -> bool:
        return all(term in text for term in query.casefold().split())

    @staticmethod
    def _canonical(value: str, choices: tuple[str, ...], field: str) -> str:
        lookup = {choice.casefold(): choice for choice in choices}
        lookup.update({choice.replace(" ", "").casefold(): choice for choice in choices})
        lookup.update({choice.replace(" ", "-").casefold(): choice for choice in choices})
        try:
            return lookup[value.strip().casefold()]
        except KeyError:
            raise ToolError(f"invalid {field}: {value!r}") from None

    # Calendar -------------------------------------------------------------

    def _calendar_create_event(self, args: dict) -> str:
        start = self._datetime(args["event_start"], "event_start")
        try:
            minutes = int(args["duration"])
        except (TypeError, ValueError):
            raise ToolError("duration must be a positive integer number of minutes") from None
        if minutes <= 0 or str(minutes) != args["duration"].strip():
            raise ToolError("duration must be a positive integer number of minutes")
        self._email(args["participant_email"], "participant_email")
        identifier = self._next_id("calendar_events", "event_id")
        row = {
            "event_id": identifier,
            "event_name": args["event_name"],
            "participant_email": args["participant_email"],
            "event_start": start.strftime("%Y-%m-%d %H:%M:%S"),
            "duration": str(minutes),
        }
        self._domain("calendar_events")["new"].append(row)
        return identifier

    def _calendar_delete_event(self, args: dict) -> str:
        self._delete("calendar_events", "event_id", args["event_id"])
        return "Event deleted successfully."

    def _calendar_get_event_information_by_id(self, args: dict) -> dict:
        row, _, _ = self._find("calendar_events", "event_id", args["event_id"])
        field = args.get("field")
        if field is None:
            return copy.deepcopy(row)
        if field not in self._domain("calendar_events")["columns"]:
            raise ToolError(f"invalid event field {field!r}")
        return {field: copy.deepcopy(row.get(field))}

    def _calendar_search_events(self, args: dict) -> list:
        query = args.get("query", "")
        lower = self._datetime(args["time_min"], "time_min") if "time_min" in args else None
        upper = self._datetime(args["time_max"], "time_max") if "time_max" in args else None
        if lower and upper and lower > upper:
            raise ToolError("time_min must not be after time_max")
        matches = []
        for row in self._rows("calendar_events"):
            start = self._datetime(row["event_start"], "stored event_start")
            end = start + timedelta(minutes=int(row["duration"]))
            text = (row.get("event_name", "") + " " + row.get("participant_email", "")).casefold()
            if not self._terms_match(query, text):
                continue
            if lower is not None and end < lower:
                continue
            if upper is not None and start > upper:
                continue
            matches.append(row)
        matches.sort(key=lambda row: (row["event_start"], row["event_id"]))
        return copy.deepcopy(matches[:5])

    def _calendar_update_event(self, args: dict) -> str:
        row, _, _ = self._find("calendar_events", "event_id", args["event_id"])
        field = args["field"]
        if field not in {"event_name", "participant_email", "event_start", "duration"}:
            raise ToolError(f"invalid event field {field!r}")
        value = args["new_value"]
        if field == "event_start":
            value = self._datetime(value, "event_start").strftime("%Y-%m-%d %H:%M:%S")
        elif field == "duration":
            try:
                minutes = int(value)
            except ValueError:
                raise ToolError("duration must be a positive integer") from None
            if minutes <= 0:
                raise ToolError("duration must be a positive integer")
            value = str(minutes)
        elif field == "participant_email":
            self._email(value, "participant_email")
        elif not value:
            raise ToolError("event_name must not be empty")
        row[field] = value
        return "Event updated successfully."

    # Email ----------------------------------------------------------------

    def _new_email(self, recipient: str, subject: str, body: str) -> str:
        self._email(recipient, "recipient")
        identifier = self._next_id("emails", "email_id")
        self._domain("emails")["new"].append({
            "email_id": identifier,
            "inbox/outbox": "outbox",
            "sender/recipient": recipient,
            "subject": subject,
            "sent_datetime": self._now.strftime("%Y-%m-%d %H:%M:%S"),
            "body": body,
        })
        return identifier

    def _email_send_email(self, args: dict) -> str:
        self._new_email(args["recipient"], args["subject"], args["body"])
        return "Email sent successfully."

    def _email_reply_email(self, args: dict) -> str:
        original, _, _ = self._find("emails", "email_id", args["email_id"])
        subject = original.get("subject", "")
        if not subject.casefold().startswith("re:"):
            subject = "Re: " + subject
        self._new_email(original["sender/recipient"], subject, args["body"])
        return "Email replied successfully."

    def _email_forward_email(self, args: dict) -> str:
        original, _, _ = self._find("emails", "email_id", args["email_id"])
        subject = original.get("subject", "")
        if not subject.casefold().startswith("fwd:"):
            subject = "Fwd: " + subject
        self._new_email(args["recipient"], subject, original.get("body", ""))
        return "Email forwarded successfully."

    def _email_delete_email(self, args: dict) -> str:
        self._delete("emails", "email_id", args["email_id"])
        return "Email deleted successfully."

    def _email_get_email_information_by_id(self, args: dict) -> dict:
        row, _, _ = self._find("emails", "email_id", args["email_id"])
        field = args.get("field")
        if field is None:
            return copy.deepcopy(row)
        aliases = {
            "sender": "sender/recipient",
            "recipient": "sender/recipient",
            "sender/recipient": "sender/recipient",
            "sent_date": "sent_datetime",
            "sent_datetime": "sent_datetime",
            "email_id": "email_id",
            "subject": "subject",
            "body": "body",
            "inbox/outbox": "inbox/outbox",
        }
        if field not in aliases:
            raise ToolError(f"invalid email field {field!r}")
        return {field: copy.deepcopy(row.get(aliases[field]))}

    def _email_search_emails(self, args: dict) -> list:
        query = args.get("query", "")
        lower = self._date(args["date_min"], "date_min") if "date_min" in args else None
        upper = self._date(args["date_max"], "date_max") if "date_max" in args else None
        if lower and upper and lower > upper:
            raise ToolError("date_min must not be after date_max")
        matches = []
        for row in self._rows("emails"):
            sent = self._datetime(row["sent_datetime"], "stored sent_datetime")
            text = " ".join(str(row.get(key, "")) for key in ("subject", "body", "sender/recipient")).casefold()
            if not self._terms_match(query, text):
                continue
            if lower is not None and sent.date() < lower.date():
                continue
            if upper is not None and sent.date() > upper.date():
                continue
            matches.append(row)
        matches.sort(key=lambda row: (row["sent_datetime"], row["email_id"]), reverse=True)
        return copy.deepcopy(matches[:5])

    # CRM ------------------------------------------------------------------

    _STATUSES = ("Qualified", "Won", "Lost", "Lead", "Proposal")
    _PRODUCTS = ("Software", "Hardware", "Services", "Consulting", "Training")

    def _customer_relationship_manager_add_customer(self, args: dict) -> str:
        identifier = self._next_id("crm_data", "customer_id")
        row = {column: None for column in self._domain("crm_data")["columns"]}
        row["customer_id"] = identifier
        for key, value in args.items():
            row[key] = value
        row["status"] = self._canonical(row["status"], self._STATUSES, "status")
        if row.get("product_interest") is not None:
            row["product_interest"] = self._canonical(row["product_interest"], self._PRODUCTS, "product_interest")
        self._email(row["assigned_to_email"], "assigned_to_email")
        if row.get("customer_email") is not None:
            self._email(row["customer_email"], "customer_email")
        for field in ("last_contact_date", "follow_up_by"):
            if row.get(field) is not None:
                self._date(row[field], field)
        self._domain("crm_data")["new"].append(row)
        return identifier

    def _customer_relationship_manager_delete_customer(self, args: dict) -> str:
        self._delete("crm_data", "customer_id", args["customer_id"])
        return "Customer deleted successfully."

    def _customer_relationship_manager_update_customer(self, args: dict) -> str:
        row, _, _ = self._find("crm_data", "customer_id", args["customer_id"])
        field = args["field"]
        allowed = set(self._domain("crm_data")["columns"]) - {"customer_id"}
        if field not in allowed:
            raise ToolError(f"invalid customer field {field!r}")
        value = args["new_value"]
        if field == "status":
            value = self._canonical(value, self._STATUSES, "status")
        elif field == "product_interest":
            value = self._canonical(value, self._PRODUCTS, "product_interest")
        elif field in {"last_contact_date", "follow_up_by"}:
            self._date(value, field)
        elif field in {"assigned_to_email", "customer_email"}:
            self._email(value, field)
        row[field] = value
        return "Customer updated successfully."

    def _customer_relationship_manager_search_customers(self, args: dict) -> list:
        for field in ("last_contact_date_min", "last_contact_date_max", "follow_up_by_min", "follow_up_by_max"):
            if field in args:
                self._date(args[field], field)
        if "status" in args:
            status = self._canonical(args["status"], self._STATUSES, "status")
        if "product_interest" in args:
            product = self._canonical(args["product_interest"], self._PRODUCTS, "product_interest")
        matches = []
        for row in self._rows("crm_data"):
            if "customer_name" in args and args["customer_name"].casefold() not in str(row.get("customer_name", "")).casefold():
                continue
            if "customer_email" in args and args["customer_email"].casefold() not in str(row.get("customer_email", "")).casefold():
                continue
            if "assigned_to_email" in args and args["assigned_to_email"].casefold() != str(row.get("assigned_to_email", "")).casefold():
                continue
            if "status" in args and row.get("status") != status:
                continue
            if "product_interest" in args and row.get("product_interest") != product:
                continue
            failed = False
            for prefix, column in (("last_contact_date", "last_contact_date"), ("follow_up_by", "follow_up_by")):
                value = row.get(column)
                for suffix, is_minimum in (("_min", True), ("_max", False)):
                    key = prefix + suffix
                    if key not in args:
                        continue
                    if value is None or (value < args[key] if is_minimum else value > args[key]):
                        failed = True
            if not failed:
                matches.append(row)
        matches.sort(key=lambda row: row["customer_id"])
        return copy.deepcopy(matches[:5])

    # Project management ---------------------------------------------------

    _LISTS = ("Backlog", "In Progress", "In Review", "Completed")
    _BOARDS = ("Back end", "Front end", "Design")

    def _project_management_create_task(self, args: dict) -> str:
        self._date(args["due_date"], "due_date")
        self._email(args["assigned_to_email"], "assigned_to_email")
        identifier = self._next_id("project_tasks", "task_id")
        row = {
            "task_id": identifier,
            "task_name": args["task_name"],
            "assigned_to_email": args["assigned_to_email"],
            "list_name": self._canonical(args["list_name"], self._LISTS, "list_name"),
            "due_date": args["due_date"],
            "board": self._canonical(args["board"], self._BOARDS, "board"),
        }
        self._domain("project_tasks")["new"].append(row)
        return identifier

    def _project_management_delete_task(self, args: dict) -> str:
        self._delete("project_tasks", "task_id", args["task_id"])
        return "Task deleted successfully."

    def _project_management_update_task(self, args: dict) -> str:
        row, _, _ = self._find("project_tasks", "task_id", args["task_id"])
        field = args["field"]
        if field not in {"task_name", "assigned_to_email", "list_name", "due_date", "board"}:
            raise ToolError(f"invalid task field {field!r}")
        value = args["new_value"]
        if field == "list_name":
            value = self._canonical(value, self._LISTS, "list_name")
        elif field == "board":
            value = self._canonical(value, self._BOARDS, "board")
        elif field == "due_date":
            self._date(value, "due_date")
        elif field == "assigned_to_email":
            self._email(value, "assigned_to_email")
        row[field] = value
        return "Task updated successfully."

    def _project_management_get_task_information_by_id(self, args: dict) -> dict:
        row, _, _ = self._find("project_tasks", "task_id", args["task_id"])
        field = args.get("field")
        if field is None:
            return copy.deepcopy(row)
        if field not in self._domain("project_tasks")["columns"]:
            raise ToolError(f"invalid task field {field!r}")
        return {field: copy.deepcopy(row.get(field))}

    def _project_management_search_tasks(self, args: dict) -> list:
        if "due_date" in args:
            self._date(args["due_date"], "due_date")
        list_name = self._canonical(args["list_name"], self._LISTS, "list_name") if "list_name" in args else None
        board = self._canonical(args["board"], self._BOARDS, "board") if "board" in args else None
        matches = []
        for row in self._rows("project_tasks"):
            if "task_name" in args and args["task_name"].casefold() not in str(row.get("task_name", "")).casefold():
                continue
            if "assigned_to_email" in args and args["assigned_to_email"].casefold() != str(row.get("assigned_to_email", "")).casefold():
                continue
            if list_name is not None and row.get("list_name") != list_name:
                continue
            if board is not None and row.get("board") != board:
                continue
            if "due_date" in args and row.get("due_date") != args["due_date"]:
                continue
            matches.append(row)
        matches.sort(key=lambda row: row["task_id"])
        return copy.deepcopy(matches[:200])

    # Company directory ----------------------------------------------------

    def _company_directory_find_email_address(self, args: dict) -> list:
        data = self._state.get("directory_emails", {})
        candidates: set[str] = set()
        raw = data.get("data", data.get("seed", [])) if isinstance(data, dict) else []
        if isinstance(raw, dict):
            raw = list(raw.values())
        if isinstance(raw, list):
            for row in raw:
                if isinstance(row, str) and "@" in row:
                    candidates.add(row)
                elif isinstance(row, dict):
                    for key in ("email", "email_address", "work_email"):
                        if isinstance(row.get(key), str):
                            candidates.add(row[key])
        if not candidates:
            # Compact states retain only a directory hash.  Employee addresses
            # are nevertheless present in the other workplace databases.
            for domain, field in (
                ("calendar_events", "participant_email"),
                ("emails", "sender/recipient"),
                ("crm_data", "assigned_to_email"),
                ("project_tasks", "assigned_to_email"),
            ):
                try:
                    candidates.update(str(row[field]) for row in self._rows(domain) if row.get(field))
                except ToolError:
                    pass
        query = args["name"].casefold().strip()
        matches = []
        for address in candidates:
            local = address.split("@", 1)[0].replace(".", " ").replace("_", " ")
            searchable = (local + " " + address).casefold()
            if self._terms_match(query, searchable):
                matches.append(address)
        return sorted(set(matches))

    # Analytics ------------------------------------------------------------

    def _analytics_rows(self) -> list[dict]:
        data = self._state.get("analytics_data", {})
        if not isinstance(data, dict):
            raise ToolError("analytics data is unavailable")
        raw = data.get("data", data.get("seed"))
        if raw is None and isinstance(data.get("rows"), list):
            raw = data["rows"]
        if isinstance(raw, dict):
            raw = list(raw.values())
        if not isinstance(raw, list) or not all(isinstance(row, dict) for row in raw):
            raise ToolError("analytics rows are unavailable in this pre-state")
        return raw

    def _analytics_range(self, args: dict) -> tuple[datetime, datetime, list[dict]]:
        rows = self._analytics_rows()
        dates = [self._date(str(row["date_of_visit"]), "stored date_of_visit") for row in rows]
        if not dates and ("time_min" not in args or "time_max" not in args):
            raise ToolError("cannot infer a range from empty analytics data")
        lower = self._date(args["time_min"], "time_min") if "time_min" in args else min(dates)
        upper = self._date(args["time_max"], "time_max") if "time_max" in args else max(dates)
        if lower > upper:
            raise ToolError("time_min must not be after time_max")
        selected = [row for row in rows if lower.date() <= self._date(str(row["date_of_visit"])).date() <= upper.date()]
        return lower, upper, selected

    @staticmethod
    def _daily_counts(lower: datetime, upper: datetime, selected: list[dict], predicate) -> dict:
        output = {}
        current = lower
        while current <= upper:
            key = current.strftime("%Y-%m-%d")
            output[key] = sum(1 for row in selected if row.get("date_of_visit") == key and predicate(row))
            current += timedelta(days=1)
        return output

    def _analytics_total_visits_count(self, args: dict) -> dict:
        lower, upper, rows = self._analytics_range(args)
        return self._daily_counts(lower, upper, rows, lambda row: True)

    def _analytics_engaged_users_count(self, args: dict) -> dict:
        lower, upper, rows = self._analytics_range(args)
        return self._daily_counts(lower, upper, rows, lambda row: str(row.get("user_engaged", "")).casefold() == "true")

    def _analytics_traffic_source_count(self, args: dict) -> dict:
        source = self._canonical(args["traffic_source"], ("direct", "referral", "search engine", "social media"), "traffic_source")
        lower, upper, rows = self._analytics_range(args)
        return self._daily_counts(lower, upper, rows, lambda row: str(row.get("traffic_source", "")).casefold() == source)

    def _analytics_get_average_session_duration(self, args: dict) -> dict:
        lower, upper, rows = self._analytics_range(args)
        output = {}
        current = lower
        while current <= upper:
            key = current.strftime("%Y-%m-%d")
            durations = [float(row["session_duration_seconds"]) for row in rows if row.get("date_of_visit") == key]
            output[key] = sum(durations) / len(durations) if durations else 0.0
            current += timedelta(days=1)
        return output

    def _analytics_get_visitor_information_by_id(self, args: dict) -> dict:
        for row in self._analytics_rows():
            if str(row.get("visitor_id")) == args["visitor_id"]:
                return copy.deepcopy(row)
        raise ToolError(f"visitor_id {args['visitor_id']!r} not found")

    def _analytics_create_plot(self, args: dict) -> str:
        lower, upper, _rows = self._analytics_range(args)
        value = args.get("value_to_plot", "total_visits")
        self._canonical(value, (
            "total_visits", "session_duration_seconds", "user_engaged", "visits_direct",
            "visits_referral", "visits_search_engine", "visits_social_media",
        ), "value_to_plot")
        plot_type = self._canonical(args.get("plot_type", "line"), ("bar", "line", "scatter", "histogram"), "plot_type")
        path = f"plots/{lower:%Y-%m-%d}_{upper:%Y-%m-%d}_{value}_{plot_type}.png"
        plots = self._state.get("plots_data")
        if not isinstance(plots, dict):
            raise ToolError("plots_data is unavailable")
        plots.setdefault("file_paths", []).append(path)
        return path
