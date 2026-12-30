import copy
import datetime
import json
import os


DEFAULT_PRE_STATES = "<data>/pre_states"
NOW_STRING = "2023-11-30 00:00:00"

EMAIL_COLUMNS = ["email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"]
CALENDAR_COLUMNS = ["event_id", "event_name", "participant_email", "event_start", "duration"]
CRM_COLUMNS = [
    "customer_id",
    "assigned_to_email",
    "customer_name",
    "customer_email",
    "customer_phone",
    "last_contact_date",
    "product_interest",
    "status",
    "follow_up_by",
    "notes",
]
TASK_COLUMNS = ["task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"]
ID_COLUMNS = {
    "emails": "email_id",
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "project_tasks": "task_id",
}
TABLE_COLUMNS = {
    "emails": EMAIL_COLUMNS,
    "calendar_events": CALENDAR_COLUMNS,
    "crm_data": CRM_COLUMNS,
    "project_tasks": TASK_COLUMNS,
}

CRM_STATUSES = ["Qualified", "Won", "Lost", "Lead", "Proposal"]
CRM_PRODUCTS = ["Software", "Hardware", "Services", "Consulting", "Training"]
CRM_EDITABLE = [
    "customer_name",
    "assigned_to_email",
    "customer_email",
    "customer_phone",
    "last_contact_date",
    "product_interest",
    "status",
    "notes",
    "follow_up_by",
]
TASK_LISTS = ["Backlog", "In Progress", "In Review", "Completed"]
TASK_BOARDS = ["Back end", "Front end", "Design"]
TASK_EDITABLE = ["task_name", "assigned_to_email", "list_name", "due_date", "board"]
CALENDAR_EDITABLE = ["event_name", "participant_email", "event_start", "duration"]

DIRECTORY_ADDRESSES = [
    "aisha.chen@atlas.com",
    "akira.sato@atlas.com",
    "amir.ali@atlas.com",
    "anaya.patel@atlas.com",
    "carlos.rodriguez@atlas.com",
    "chenwei.zhang@atlas.com",
    "dmitri.ivanov@atlas.com",
    "fatima.khan@atlas.com",
    "jinsoo.kim@atlas.com",
    "kofi.mensah@atlas.com",
    "leila.azizi@atlas.com",
    "lena.schmidt@atlas.com",
    "luis.ortiz@atlas.com",
    "nadia.moreau@atlas.com",
    "nia.johnson@atlas.com",
    "olga.petrova@atlas.com",
    "raj.patel@atlas.com",
    "santiago.martinez@atlas.com",
    "sofia.santos@atlas.com",
    "yuki.tanaka@atlas.com",
]

PLOT_VALUES = [
    "total_visits",
    "session_duration_seconds",
    "user_engaged",
    "visits_direct",
    "visits_referral",
    "visits_search_engine",
    "visits_social_media",
]
PLOT_TYPES = ["bar", "line", "scatter", "histogram"]

TOOL_ARGS = {
    "analytics.create_plot": ["time_min", "time_max", "value_to_plot", "plot_type"],
    "analytics.engaged_users_count": ["time_min", "time_max"],
    "analytics.get_average_session_duration": ["time_min", "time_max"],
    "analytics.get_visitor_information_by_id": ["visitor_id"],
    "analytics.total_visits_count": ["time_min", "time_max"],
    "analytics.traffic_source_count": ["time_min", "time_max", "traffic_source"],
    "calendar.create_event": ["event_name", "participant_email", "event_start", "duration"],
    "calendar.delete_event": ["event_id"],
    "calendar.get_event_information_by_id": ["event_id", "field"],
    "calendar.search_events": ["query", "time_min", "time_max"],
    "calendar.update_event": ["event_id", "field", "new_value"],
    "company_directory.find_email_address": ["name"],
    "customer_relationship_manager.add_customer": [
        "customer_name",
        "assigned_to_email",
        "status",
        "customer_email",
        "customer_phone",
        "last_contact_date",
        "product_interest",
        "notes",
        "follow_up_by",
    ],
    "customer_relationship_manager.delete_customer": ["customer_id"],
    "customer_relationship_manager.search_customers": [
        "customer_name",
        "customer_email",
        "product_interest",
        "status",
        "assigned_to_email",
        "last_contact_date_min",
        "last_contact_date_max",
        "follow_up_by_min",
        "follow_up_by_max",
    ],
    "customer_relationship_manager.update_customer": ["customer_id", "field", "new_value"],
    "email.delete_email": ["email_id"],
    "email.forward_email": ["email_id", "recipient"],
    "email.get_email_information_by_id": ["email_id", "field"],
    "email.reply_email": ["email_id", "body"],
    "email.search_emails": ["query", "date_min", "date_max"],
    "email.send_email": ["recipient", "subject", "body"],
    "project_management.create_task": ["task_name", "assigned_to_email", "list_name", "due_date", "board"],
    "project_management.delete_task": ["task_id"],
    "project_management.get_task_information_by_id": ["task_id", "field"],
    "project_management.search_tasks": ["task_name", "assigned_to_email", "list_name", "due_date", "board"],
    "project_management.update_task": ["task_id", "field", "new_value"],
}


class _Timestamp:
    __slots__ = ("value",)

    def __init__(self, value=NOW_STRING):
        self.value = value

    def __deepcopy__(self, memo):
        return _Timestamp(self.value)

    def __repr__(self):
        return "Timestamp(%r)" % (self.value,)


class _SeedNull:
    __slots__ = ()

    def __deepcopy__(self, memo):
        return self

    def __repr__(self):
        return "NaN"


SEED_NULL = _SeedNull()


def _parse_timestamp(value):
    if isinstance(value, _Timestamp):
        value = value.value
    if not isinstance(value, str):
        value = str(value)
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        return datetime.datetime.fromisoformat(text)
    except Exception:
        pass
    formats = [
        "%Y-%m-%d",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d %H:%M:%S",
        "%Y/%m/%d",
        "%Y/%m/%d %H:%M",
        "%Y/%m/%d %H:%M:%S",
        "%m/%d/%Y",
        "%m/%d/%Y %H:%M",
        "%m/%d/%Y %H:%M:%S",
        "%B %d, %Y",
        "%b %d, %Y",
        "%B %d %Y",
        "%b %d %Y",
        "%d %B %Y",
        "%d %b %Y",
    ]
    for date_format in formats:
        try:
            return datetime.datetime.strptime(text, date_format)
        except ValueError:
            continue
    raise ValueError("could not parse timestamp %r" % (value,))


def _sent_datetime_text(row):
    value = row.get("sent_datetime")
    if isinstance(value, _Timestamp):
        return value.value
    return value


def _now_timestamp():
    return _Timestamp(NOW_STRING)


def _is_empty(value):
    return value is None or value == ""


def _build_analytics_rows():
    start = datetime.date(2023, 9, 1)
    days = [start + datetime.timedelta(days=index) for index in range(90)]
    base_cycle = [26, 58, 33, 47, 22, 63, 38, 51]
    sources = ["direct", "referral", "search engine", "social media"]
    rows = []
    visitor_number = 0
    for day_index, day in enumerate(days):
        date_text = day.isoformat()
        count = 12 if day_index < 10 else 11
        base = base_cycle[day_index % len(base_cycle)]
        for item_index in range(count):
            if date_text == "2023-10-18":
                duration = 25 + (item_index % 5)
            elif date_text == "2023-10-04":
                duration = 58 + (item_index % 7)
            elif date_text == "2023-11-28":
                duration = 50 + (item_index % 5)
            else:
                duration = base + ((day_index * 7 + item_index * 13) % 11) - 5
                if duration < 1:
                    duration = 1
            if date_text == "2023-10-05":
                engaged = False
            else:
                engaged = duration > 30
            rows.append(
                {
                    "date_of_visit": date_text,
                    "visitor_id": "%03d" % visitor_number,
                    "page_views": 1 + ((day_index * 3 + item_index * 5) % 9),
                    "session_duration_seconds": duration,
                    "traffic_source": sources[(day_index + item_index) % 4],
                    "user_engaged": engaged,
                }
            )
            visitor_number += 1
    return rows


ANALYTICS_ROWS = _build_analytics_rows()


def _resolve_pre_state_path(task_id):
    pre_dir = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
    pre_dir = os.path.abspath(pre_dir)
    parent = os.path.dirname(pre_dir.rstrip(os.sep))
    relative = None
    for index_path in [
        os.path.join(parent, "pre_state_index.json"),
        os.path.join(pre_dir, "pre_state_index.json"),
    ]:
        if not os.path.isfile(index_path):
            continue
        try:
            with open(index_path, "r", encoding="utf-8") as handle:
                index_data = json.load(handle)
            relative = index_data.get(task_id)
        except Exception:
            relative = None
        if relative:
            break
    if relative:
        candidates = [
            os.path.normpath(os.path.join(parent, relative)),
            os.path.join(pre_dir, os.path.basename(relative)),
        ]
        for candidate in candidates:
            if os.path.isfile(candidate):
                return candidate
    default_candidate = os.path.join(pre_dir, "state_000.json")
    if os.path.isfile(default_candidate):
        return default_candidate
    return os.path.join(DEFAULT_PRE_STATES, "state_000.json")


def _serialise_state_value(value):
    if isinstance(value, _Timestamp):
        return {"$type": "Timestamp", "value": value.value}
    if isinstance(value, _SeedNull):
        return None
    return value


def _serialise_search_crm_value(value):
    if isinstance(value, _SeedNull):
        return float("nan")
    if isinstance(value, _Timestamp):
        return value.value
    return value


def _call_matcher(spec, value):
    if callable(spec):
        return bool(spec(value))
    return value == spec


class Env:
    def __init__(self):
        self.task_id = None
        self.pre_state = None
        self.tables = {}
        self.plots = []
        self.analytics_rows = ANALYTICS_ROWS

    def reset(self, task_id):
        self.task_id = task_id
        path = _resolve_pre_state_path(task_id)
        with open(path, "r", encoding="utf-8") as handle:
            pre = json.load(handle)
        self.pre_state = pre
        self.plots = []
        self.tables = {}
        for table_name, columns in TABLE_COLUMNS.items():
            id_column = ID_COLUMNS[table_name]
            table_data = pre.get(table_name, {})
            seed = table_data.get("seed", {})
            rows = []
            for row_id in sorted(seed.keys()):
                row = copy.deepcopy(seed[row_id])
                if table_name == "crm_data":
                    for key, value in list(row.items()):
                        if value is None:
                            row[key] = SEED_NULL
                rows.append(row)
            if table_name == "calendar_events":
                rows.sort(key=lambda row: (str(row.get("event_start", "")), str(row.get(id_column, ""))))
            self.tables[table_name] = {
                "columns": list(columns),
                "id_column": id_column,
                "seed_ids": set(seed.keys()),
                "rows": rows,
            }

    def state(self):
        output = {}
        pre = self.pre_state or {}
        output["analytics_data"] = copy.deepcopy(pre.get("analytics_data"))
        output["directory_emails"] = copy.deepcopy(pre.get("directory_emails"))
        output["plots_data"] = {
            "columns": list(pre.get("plots_data", {}).get("columns", ["file_path"])),
            "file_paths": sorted(self.plots),
        }
        for table_name in ["calendar_events", "crm_data", "emails", "project_tasks"]:
            table = self.tables.get(table_name)
            if table is None:
                output[table_name] = copy.deepcopy(pre.get(table_name))
                continue
            columns = table["columns"]
            id_column = table["id_column"]
            seed_ids = table["seed_ids"]
            seed_output = {}
            new_output = []
            for row in table["rows"]:
                row_id = row.get(id_column)
                serialised = {}
                for column in columns:
                    serialised[column] = _serialise_state_value(row.get(column))
                if row_id in seed_ids:
                    seed_output[row_id] = serialised
                else:
                    serialised.pop(id_column, None)
                    new_output.append(serialised)
            new_output.sort(key=lambda item: json.dumps(item, sort_keys=True, ensure_ascii=False))
            output[table_name] = {
                "columns": list(columns),
                "seed": {key: seed_output[key] for key in sorted(seed_output.keys())},
                "new": new_output,
            }
        return output

    def call(self, tool, args):
        original_args = args
        try:
            original_args = copy.deepcopy(args)
        except Exception:
            original_args = args
        try:
            if not isinstance(args, dict):
                return {
                    "tool": tool,
                    "args": original_args,
                    "ok": False,
                    "result": None,
                    "error": "arguments must be a dictionary",
                }
            if tool not in TOOL_ARGS:
                return {
                    "tool": tool,
                    "args": original_args,
                    "ok": False,
                    "result": None,
                    "error": "unknown tool '%s'" % (tool,),
                }
            allowed = TOOL_ARGS[tool]
            for key in args.keys():
                if key not in allowed:
                    return {
                        "tool": tool,
                        "args": original_args,
                        "ok": False,
                        "result": None,
                        "error": "unknown argument '%s'" % (key,),
                    }
            converted = {}
            for key, value in args.items():
                if value is not None and not isinstance(value, str):
                    value = str(value)
                converted[key] = value
            handler = getattr(self, "_tool_" + tool.replace(".", "_"))
            result, error = handler(converted)
            ok = error is None
            return {
                "tool": tool,
                "args": original_args,
                "ok": ok,
                "result": result if ok else None,
                "error": error,
            }
        except Exception as exc:
            return {
                "tool": tool,
                "args": original_args,
                "ok": False,
                "result": None,
                "error": "InternalError: %s" % (exc,),
            }

    def _table(self, name):
        return self.tables[name]

    def _next_id(self, name):
        table = self._table(name)
        id_column = table["id_column"]
        maximum = -1
        for row in table["rows"]:
            try:
                value = int(str(row.get(id_column)))
            except Exception:
                continue
            if value > maximum:
                maximum = value
        return str(maximum + 1).zfill(8)

    def _find_row(self, name, row_id):
        table = self._table(name)
        id_column = table["id_column"]
        for row in table["rows"]:
            if row.get(id_column) == row_id:
                return row
        return None

    def _delete_row(self, name, row_id):
        table = self._table(name)
        id_column = table["id_column"]
        for index, row in enumerate(table["rows"]):
            if row.get(id_column) == row_id:
                del table["rows"][index]
                return True
        return False

    def _tool_email_get_email_information_by_id(self, args):
        email_id = args.get("email_id")
        if _is_empty(email_id):
            return None, "Email ID not provided."
        field = args.get("field")
        if _is_empty(field):
            return None, "Field not provided."
        row = self._find_row("emails", email_id)
        if row is None:
            return None, "Email not found."
        aliases = {"sender": "sender/recipient", "sent_date": "sent_datetime"}
        stored_field = aliases.get(field, field)
        if stored_field not in EMAIL_COLUMNS:
            return None, "Field not found."
        value = row.get(stored_field)
        if isinstance(value, _Timestamp):
            value = value.value
        return {field: value}, None

    def _tool_email_search_emails(self, args):
        if "query" in args and args["query"] is None:
            return None, "AttributeError: 'NoneType' object has no attribute 'lower'"
        query = args.get("query") if "query" in args else ""
        date_min = args.get("date_min")
        date_max = args.get("date_max")
        min_date = None
        max_date = None
        if date_min:
            try:
                min_date = _parse_timestamp(date_min).date()
            except Exception:
                return None, "DateParseError: could not parse %r" % (date_min,)
        if date_max:
            try:
                max_date = _parse_timestamp(date_max).date()
            except Exception:
                return None, "DateParseError: could not parse %r" % (date_max,)
        words = query.lower().split()
        matches = []
        for row in self._table("emails")["rows"]:
            haystack = (
                str(row.get("subject", ""))
                + " "
                + str(row.get("body", ""))
                + " "
                + str(row.get("sender/recipient", ""))
            ).lower()
            if not all(word in haystack for word in words):
                continue
            if min_date is not None or max_date is not None:
                sent_text = str(_sent_datetime_text(row))
                try:
                    sent_date = _parse_timestamp(sent_text).date()
                except Exception:
                    continue
                if min_date is not None and sent_date < min_date:
                    continue
                if max_date is not None and sent_date > max_date:
                    continue
            matches.append(row)
        matches.sort(key=lambda row: _parse_timestamp(_sent_datetime_text(row)), reverse=True)
        top = matches[:5]
        all_midnight = bool(top) and all(str(_sent_datetime_text(row)).endswith(" 00:00:00") for row in top)
        output = []
        for row in top:
            sent_text = str(_sent_datetime_text(row))
            output.append(
                {
                    "email_id": row.get("email_id"),
                    "inbox/outbox": row.get("inbox/outbox"),
                    "sender/recipient": row.get("sender/recipient"),
                    "subject": row.get("subject"),
                    "sent_datetime": sent_text[:10] if all_midnight else sent_text,
                    "body": row.get("body"),
                }
            )
        return output, None

    def _tool_email_send_email(self, args):
        recipient = args.get("recipient")
        subject = args.get("subject")
        body = args.get("body")
        if _is_empty(recipient) or _is_empty(subject) or _is_empty(body):
            return None, "Recipient, subject, or body not provided."
        if "@" not in recipient or "." not in recipient:
            return None, "Invalid recipient email address."
        email_id = self._next_id("emails")
        row = {
            "email_id": email_id,
            "inbox/outbox": "outbox",
            "sender/recipient": recipient.lower(),
            "subject": subject,
            "sent_datetime": _now_timestamp(),
            "body": body,
        }
        self._table("emails")["rows"].append(row)
        return "Email sent successfully.", None

    def _tool_email_reply_email(self, args):
        email_id = args.get("email_id")
        body = args.get("body")
        if _is_empty(email_id) or _is_empty(body):
            return None, "Email ID or body not provided."
        original = self._find_row("emails", email_id)
        if original is None:
            return None, "Email not found."
        new_id = self._next_id("emails")
        row = {
            "email_id": new_id,
            "inbox/outbox": "outbox",
            "sender/recipient": str(original.get("sender/recipient", "")).lower(),
            "subject": original.get("subject"),
            "sent_datetime": _now_timestamp(),
            "body": body,
        }
        self._table("emails")["rows"].append(row)
        return "Email replied successfully.", None

    def _tool_email_forward_email(self, args):
        email_id = args.get("email_id")
        recipient = args.get("recipient")
        if _is_empty(email_id) or _is_empty(recipient):
            return None, "Email ID or recipient not provided."
        original = self._find_row("emails", email_id)
        if original is None:
            return None, "Email not found."
        if "@" not in recipient or "." not in recipient:
            return None, "Invalid recipient email address."
        new_id = self._next_id("emails")
        row = {
            "email_id": new_id,
            "inbox/outbox": "outbox",
            "sender/recipient": recipient.lower(),
            "subject": "FW: " + str(original.get("subject", "")),
            "sent_datetime": _now_timestamp(),
            "body": original.get("body"),
        }
        self._table("emails")["rows"].append(row)
        return "Email forwarded successfully.", None

    def _tool_email_delete_email(self, args):
        email_id = args.get("email_id")
        if _is_empty(email_id):
            return None, "Email ID not provided."
        if self._find_row("emails", email_id) is None:
            return None, "Email not found."
        self._delete_row("emails", email_id)
        return "Email deleted successfully.", None

    def _tool_calendar_get_event_information_by_id(self, args):
        event_id = args.get("event_id")
        if _is_empty(event_id):
            return None, "Event ID not provided."
        field = args.get("field")
        if _is_empty(field):
            return None, "Field not provided."
        row = self._find_row("calendar_events", event_id)
        if row is None:
            return None, "Event not found."
        if field not in CALENDAR_COLUMNS:
            return None, "Field not found."
        return {field: row.get(field)}, None

    def _tool_calendar_search_events(self, args):
        if "query" in args and args["query"] is None:
            return None, "AttributeError: 'NoneType' object has no attribute 'upper'"
        query = args.get("query") if "query" in args else ""
        time_min = args.get("time_min")
        time_max = args.get("time_max")
        min_time = None
        max_time = None
        if time_min:
            try:
                min_time = _parse_timestamp(time_min)
            except Exception:
                return None, "DateParseError: could not parse %r" % (time_min,)
        if time_max:
            try:
                max_time = _parse_timestamp(time_max)
            except Exception:
                return None, "DateParseError: could not parse %r" % (time_max,)
        lowered = query.upper()
        matched = []
        for row in self._table("calendar_events")["rows"]:
            name = str(row.get("event_name", "")).upper()
            participant = str(row.get("participant_email", "")).upper()
            if lowered in name or lowered in participant:
                matched.append(row)
        evaluated = []
        if min_time is not None or max_time is not None:
            for row in matched:
                try:
                    start = _parse_timestamp(row.get("event_start"))
                except Exception:
                    return None, "DateParseError: could not parse %r" % (row.get("event_start"),)
                duration_minutes = None
                if min_time is not None:
                    try:
                        duration_minutes = int(row.get("duration"))
                    except Exception:
                        return None, "ValueError: invalid duration %r" % (row.get("duration"),)
                evaluated.append((row, start, duration_minutes))
        else:
            for row in matched:
                evaluated.append((row, None, None))
        output = []
        for row, start, duration_minutes in evaluated:
            if start is not None:
                if min_time is not None:
                    end = start + datetime.timedelta(minutes=duration_minutes)
                    if end < min_time:
                        continue
                if max_time is not None and start > max_time:
                    continue
            output.append(
                {
                    "event_id": row.get("event_id"),
                    "event_name": row.get("event_name"),
                    "participant_email": row.get("participant_email"),
                    "event_start": row.get("event_start"),
                    "duration": row.get("duration"),
                }
            )
            if len(output) >= 5:
                break
        return output, None

    def _tool_calendar_create_event(self, args):
        event_name = args.get("event_name")
        if _is_empty(event_name):
            return None, "Event name not provided."
        participant_email = args.get("participant_email")
        if _is_empty(participant_email):
            return None, "Participant email not provided."
        event_start = args.get("event_start")
        if _is_empty(event_start):
            return None, "Event start not provided."
        duration = args.get("duration")
        if _is_empty(duration):
            return None, "Event duration not provided."
        event_id = self._next_id("calendar_events")
        row = {
            "event_id": event_id,
            "event_name": event_name,
            "participant_email": participant_email.lower(),
            "event_start": event_start,
            "duration": duration,
        }
        self._table("calendar_events")["rows"].append(row)
        return event_id, None

    def _tool_calendar_update_event(self, args):
        event_id = args.get("event_id")
        field = args.get("field")
        new_value = args.get("new_value")
        if _is_empty(event_id) or _is_empty(field) or new_value is None:
            return None, "Event ID, field, or new value not provided."
        row = self._find_row("calendar_events", event_id)
        if row is None:
            return None, "Event not found."
        if field not in CALENDAR_EDITABLE:
            return None, "Field not valid. Please choose from: 'event_name', 'participant_email', 'event_start', 'duration'"
        if field == "participant_email":
            new_value = new_value.lower()
        row[field] = new_value
        return "Event updated successfully.", None

    def _tool_calendar_delete_event(self, args):
        event_id = args.get("event_id")
        if _is_empty(event_id):
            return None, "Event ID not provided."
        if self._find_row("calendar_events", event_id) is None:
            return None, "Event not found."
        self._delete_row("calendar_events", event_id)
        return "Event deleted successfully.", None

    def _tool_customer_relationship_manager_search_customers(self, args):
        filter_names = [
            "customer_name",
            "customer_email",
            "product_interest",
            "status",
            "assigned_to_email",
            "last_contact_date_min",
            "last_contact_date_max",
            "follow_up_by_min",
            "follow_up_by_max",
        ]
        if all(_is_empty(args.get(name)) for name in filter_names):
            return None, "No search parameters provided. Please provide at least one parameter."

        def text_matches(cell, needle):
            if _is_empty(needle):
                return True
            if cell is None or isinstance(cell, _SeedNull):
                return False
            return str(needle).lower() in str(cell).lower()

        def date_at_least(cell, bound):
            if _is_empty(bound):
                return True
            if cell is None or isinstance(cell, _SeedNull):
                return False
            return str(cell) >= str(bound)

        def date_at_most(cell, bound):
            if _is_empty(bound):
                return True
            if cell is None or isinstance(cell, _SeedNull):
                return False
            return str(cell) <= str(bound)

        output = []
        for row in self._table("crm_data")["rows"]:
            if not text_matches(row.get("customer_name"), args.get("customer_name")):
                continue
            if not text_matches(row.get("customer_email"), args.get("customer_email")):
                continue
            if not text_matches(row.get("product_interest"), args.get("product_interest")):
                continue
            if not text_matches(row.get("status"), args.get("status")):
                continue
            if not text_matches(row.get("assigned_to_email"), args.get("assigned_to_email")):
                continue
            if not date_at_least(row.get("last_contact_date"), args.get("last_contact_date_min")):
                continue
            if not date_at_most(row.get("last_contact_date"), args.get("last_contact_date_max")):
                continue
            if not date_at_least(row.get("follow_up_by"), args.get("follow_up_by_min")):
                continue
            if not date_at_most(row.get("follow_up_by"), args.get("follow_up_by_max")):
                continue
            output.append({column: _serialise_search_crm_value(row.get(column)) for column in CRM_COLUMNS})
            if len(output) >= 5:
                break
        return output, None

    def _tool_customer_relationship_manager_add_customer(self, args):
        customer_name = args.get("customer_name")
        assigned_to_email = args.get("assigned_to_email")
        status = args.get("status")
        if _is_empty(customer_name) or _is_empty(assigned_to_email) or _is_empty(status):
            return None, "Please provide all required fields: customer_name, assigned_to_email, status."
        if status not in CRM_STATUSES:
            return None, "Status not valid. Please choose from: 'Qualified', 'Won', 'Lost', 'Lead', 'Proposal'"
        product_interest = args.get("product_interest")
        if product_interest is not None and product_interest not in CRM_PRODUCTS:
            return None, "Product interest not valid. Please choose from: 'Software', 'Hardware', 'Services', 'Consulting', 'Training'"
        customer_email = args.get("customer_email")
        if customer_email is not None:
            customer_email = customer_email.lower()
        notes = args.get("notes")
        if notes is None:
            notes = ""
        customer_id = self._next_id("crm_data")
        row = {
            "customer_id": customer_id,
            "assigned_to_email": assigned_to_email.lower(),
            "customer_name": customer_name,
            "customer_email": customer_email,
            "customer_phone": args.get("customer_phone"),
            "last_contact_date": args.get("last_contact_date"),
            "product_interest": product_interest,
            "status": status,
            "follow_up_by": args.get("follow_up_by"),
            "notes": notes,
        }
        self._table("crm_data")["rows"].append(row)
        return customer_id, None

    def _tool_customer_relationship_manager_update_customer(self, args):
        customer_id = args.get("customer_id")
        field = args.get("field")
        new_value = args.get("new_value")
        if _is_empty(customer_id) or _is_empty(field) or new_value is None:
            return None, "Customer ID, field, or new value not provided."
        if field == "status" and new_value not in CRM_STATUSES:
            return None, "Status not valid. Please choose from: 'Qualified', 'Won', 'Lost', 'Lead', 'Proposal'"
        if field == "product_interest" and new_value not in CRM_PRODUCTS:
            return None, "Product interest not valid. Please choose from: 'Software', 'Hardware', 'Services', 'Consulting', 'Training'"
        row = self._find_row("crm_data", customer_id)
        if row is None:
            return None, "Customer not found."
        if field not in CRM_EDITABLE:
            return None, "Field not valid. Please choose from: 'customer_name', 'assigned_to_email', 'customer_email', 'customer_phone', 'last_contact_date', 'product_interest', 'status', 'notes', 'follow_up_by'"
        if field in ("assigned_to_email", "customer_email"):
            new_value = new_value.lower()
        row[field] = new_value
        return "Customer updated successfully.", None

    def _tool_customer_relationship_manager_delete_customer(self, args):
        customer_id = args.get("customer_id")
        if _is_empty(customer_id):
            return None, "Customer ID not provided."
        if self._find_row("crm_data", customer_id) is None:
            return None, "Customer not found."
        self._delete_row("crm_data", customer_id)
        return "Customer deleted successfully.", None

    def _tool_project_management_get_task_information_by_id(self, args):
        task_id = args.get("task_id")
        if _is_empty(task_id):
            return None, "Task ID not provided."
        field = args.get("field")
        if _is_empty(field):
            return None, "Field not provided."
        row = self._find_row("project_tasks", task_id)
        if row is None:
            return None, "Task not found."
        if field not in TASK_COLUMNS:
            return None, "Field not found."
        return {field: row.get(field)}, None

    def _tool_project_management_search_tasks(self, args):
        filter_names = ["task_name", "assigned_to_email", "list_name", "due_date", "board"]
        if all(_is_empty(args.get(name)) for name in filter_names):
            return None, "No search parameters provided."

        def matches(cell, needle):
            if _is_empty(needle):
                return True
            if cell is None or isinstance(cell, _SeedNull):
                return False
            return str(needle).lower() in str(cell).lower()

        output = []
        for row in self._table("project_tasks")["rows"]:
            if not matches(row.get("task_name"), args.get("task_name")):
                continue
            if not matches(row.get("assigned_to_email"), args.get("assigned_to_email")):
                continue
            if not matches(row.get("list_name"), args.get("list_name")):
                continue
            if not matches(row.get("due_date"), args.get("due_date")):
                continue
            if not matches(row.get("board"), args.get("board")):
                continue
            output.append({column: row.get(column) for column in TASK_COLUMNS})
            if len(output) >= 200:
                break
        return output, None

    def _valid_task_assignees(self):
        return {
            str(row.get("assigned_to_email", "")).lower()
            for row in self._table("project_tasks")["rows"]
            if row.get("assigned_to_email") is not None
        }

    def _tool_project_management_create_task(self, args):
        task_name = args.get("task_name")
        assigned_to_email = args.get("assigned_to_email")
        list_name = args.get("list_name")
        due_date = args.get("due_date")
        board = args.get("board")
        if (
            _is_empty(task_name)
            or _is_empty(assigned_to_email)
            or _is_empty(list_name)
            or _is_empty(due_date)
            or _is_empty(board)
        ):
            return None, "Missing task details."
        if list_name not in TASK_LISTS:
            return None, "List name not valid. Please choose from: 'Backlog', 'In Progress', 'In Review', 'Completed'"
        if board not in TASK_BOARDS:
            return None, "Board not valid. Please choose from: 'Back end', 'Front end', 'Design'"
        assigned = assigned_to_email.lower()
        if assigned not in self._valid_task_assignees():
            return None, "Assignee email not valid. Please choose from the list of team members."
        task_id = self._next_id("project_tasks")
        row = {
            "task_id": task_id,
            "task_name": task_name,
            "assigned_to_email": assigned,
            "list_name": list_name,
            "due_date": due_date,
            "board": board,
        }
        self._table("project_tasks")["rows"].append(row)
        return task_id, None

    def _tool_project_management_update_task(self, args):
        task_id = args.get("task_id")
        field = args.get("field")
        new_value = args.get("new_value")
        if _is_empty(task_id) or _is_empty(field) or new_value is None:
            return None, "Task ID, field, or new value not provided."
        if field == "list_name" and new_value not in TASK_LISTS:
            return None, "List name not valid. Please choose from: 'Backlog', 'In Progress', 'In Review', 'Completed'"
        if field == "board" and new_value not in TASK_BOARDS:
            return None, "Board not valid. Please choose from: 'Back end', 'Front end', 'Design'"
        if field == "assigned_to_email":
            assigned = new_value.lower()
            if assigned not in self._valid_task_assignees():
                return None, "Assignee email not valid. Please choose from the list of team members."
        row = self._find_row("project_tasks", task_id)
        if row is None:
            return None, "Task not found."
        if field not in TASK_EDITABLE:
            return None, "Field not valid."
        if field == "assigned_to_email":
            new_value = new_value.lower()
        row[field] = new_value
        return "Task updated successfully.", None

    def _tool_project_management_delete_task(self, args):
        task_id = args.get("task_id")
        if _is_empty(task_id):
            return None, "Task ID not provided."
        if self._find_row("project_tasks", task_id) is None:
            return None, "Task not found."
        self._delete_row("project_tasks", task_id)
        return "Task deleted successfully.", None

    def _tool_company_directory_find_email_address(self, args):
        name = args.get("name")
        if _is_empty(name):
            return None, "Name not provided."
        needle = name.lower()
        results = [address for address in DIRECTORY_ADDRESSES if needle in address.lower()]
        if not results:
            return None, "No employee found with that name."
        return results, None

    def _analytics_filtered_rows(self, time_min, time_max, traffic_source=None):
        output = []
        for row in self.analytics_rows:
            date_text = row["date_of_visit"]
            if time_min and date_text < time_min:
                continue
            if time_max and date_text > time_max:
                continue
            if traffic_source and row["traffic_source"] != traffic_source:
                continue
            output.append(row)
        return output

    def _analytics_groups(self, time_min, time_max, traffic_source=None):
        groups = {}
        for row in self._analytics_filtered_rows(time_min, time_max, traffic_source):
            groups.setdefault(row["date_of_visit"], []).append(row)
        return [(date_text, groups[date_text]) for date_text in sorted(groups.keys())]

    def _tool_analytics_total_visits_count(self, args):
        groups = self._analytics_groups(args.get("time_min"), args.get("time_max"))
        return {date_text: len(rows) for date_text, rows in groups}, None

    def _tool_analytics_engaged_users_count(self, args):
        groups = self._analytics_groups(args.get("time_min"), args.get("time_max"))
        return {
            date_text: sum(1 for row in rows if row["user_engaged"])
            for date_text, rows in groups
        }, None

    def _tool_analytics_get_average_session_duration(self, args):
        groups = self._analytics_groups(args.get("time_min"), args.get("time_max"))
        output = {}
        for date_text, rows in groups:
            total = sum(float(row["session_duration_seconds"]) for row in rows)
            output[date_text] = round(total / len(rows), 4)
        return output, None

    def _tool_analytics_traffic_source_count(self, args):
        groups = self._analytics_groups(
            args.get("time_min"), args.get("time_max"), args.get("traffic_source")
        )
        return {date_text: len(rows) for date_text, rows in groups}, None

    def _tool_analytics_get_visitor_information_by_id(self, args):
        visitor_id = args.get("visitor_id")
        if _is_empty(visitor_id):
            return None, "Visitor ID not provided."
        for row in self.analytics_rows:
            if row["visitor_id"] == visitor_id:
                return {
                    "date_of_visit": row["date_of_visit"],
                    "visitor_id": row["visitor_id"],
                    "page_views": str(row["page_views"]),
                    "session_duration_seconds": str(float(row["session_duration_seconds"])),
                    "traffic_source": row["traffic_source"],
                    "user_engaged": str(row["user_engaged"]),
                }, None
        return None, "Visitor not found."

    def _tool_analytics_create_plot(self, args):
        time_min = args.get("time_min")
        time_max = args.get("time_max")
        if _is_empty(time_min):
            return None, "Start date not provided."
        if _is_empty(time_max):
            return None, "End date not provided."
        value_to_plot = args.get("value_to_plot")
        if value_to_plot not in PLOT_VALUES:
            return None, "Value to plot must be one of " + ", ".join(PLOT_VALUES)
        plot_type = args.get("plot_type")
        if plot_type not in PLOT_TYPES:
            return None, "Plot type must be one of " + ", ".join(PLOT_TYPES)
        path = "plots/%s_%s_%s_%s.png" % (time_min, time_max, value_to_plot, plot_type)
        self.plots.append(path)
        return path, None
