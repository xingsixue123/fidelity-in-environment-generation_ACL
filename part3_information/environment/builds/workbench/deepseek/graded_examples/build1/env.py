import copy
import datetime as _dt
import json
import math
import os
import re


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

NOW_ISO = "2023-11-30 00:00:00"
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")

DIRECTORY_EMAILS = [
    "aisha.chen@atlas.com",
    "carlos.rodriguez@atlas.com",
    "fatima.khan@atlas.com",
    "dmitri.ivanov@atlas.com",
    "yuki.tanaka@atlas.com",
    "nia.johnson@atlas.com",
    "leila.azizi@atlas.com",
    "santiago.martinez@atlas.com",
    "chenwei.zhang@atlas.com",
    "anaya.patel@atlas.com",
    "kofi.mensah@atlas.com",
    "luis.ortiz@atlas.com",
    "olga.petrova@atlas.com",
    "jinsoo.kim@atlas.com",
    "amir.ali@atlas.com",
    "lena.schmidt@atlas.com",
    "raj.patel@atlas.com",
    "sofia.santos@atlas.com",
    "akira.sato@atlas.com",
    "nadia.moreau@atlas.com",
]

DIRECTORY_NAMES = {
    "aisha.chen@atlas.com": "Aisha Chen",
    "carlos.rodriguez@atlas.com": "Carlos Rodriguez",
    "fatima.khan@atlas.com": "Fatima Khan",
    "dmitri.ivanov@atlas.com": "Dmitri Ivanov",
    "yuki.tanaka@atlas.com": "Yuki Tanaka",
    "nia.johnson@atlas.com": "Nia Johnson",
    "leila.azizi@atlas.com": "Leila Azizi",
    "santiago.martinez@atlas.com": "Santiago Martinez",
    "chenwei.zhang@atlas.com": "Chenwei Zhang",
    "anaya.patel@atlas.com": "Anaya Patel",
    "kofi.mensah@atlas.com": "Kofi Mensah",
    "luis.ortiz@atlas.com": "Luis Ortiz",
    "olga.petrova@atlas.com": "Olga Petrova",
    "jinsoo.kim@atlas.com": "Jinsoo Kim",
    "amir.ali@atlas.com": "Amir Ali",
    "lena.schmidt@atlas.com": "Lena Schmidt",
    "raj.patel@atlas.com": "Raj Patel",
    "sofia.santos@atlas.com": "Sofia Santos",
    "akira.sato@atlas.com": "Akira Sato",
    "nadia.moreau@atlas.com": "Nadia Moreau",
}

STATUS_VALUES = ["Qualified", "Won", "Lost", "Lead", "Proposal"]
INTEREST_VALUES = ["Software", "Hardware", "Services", "Consulting", "Training"]
LIST_VALUES = ["Backlog", "In Progress", "In Review", "Completed"]
BOARD_VALUES = ["Back end", "Front end", "Design"]
TRAFFIC_SOURCES = ["direct", "referral", "search engine", "social media"]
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


def _parse_date(value):
    if not isinstance(value, str) or not DATE_RE.match(value):
        raise ValueError("invalid date format; expected YYYY-MM-DD")
    return _dt.date.fromisoformat(value)


def _parse_datetime(value):
    if not isinstance(value, str) or not DATETIME_RE.match(value):
        raise ValueError("invalid datetime format; expected YYYY-MM-DD HH:MM:SS")
    return _dt.datetime.strptime(value, "%Y-%m-%d %H:%M:%S")


def _parse_query_datetime(value, is_end=False):
    if isinstance(value, str) and DATE_RE.match(value):
        if is_end:
            return _dt.datetime.strptime(value + " 23:59:59", "%Y-%m-%d %H:%M:%S")
        return _dt.datetime.strptime(value + " 00:00:00", "%Y-%m-%d %H:%M:%S")
    return _parse_datetime(value)


def _norm_duration(value):
    if isinstance(value, bool):
        raise ValueError("duration must be a positive number")
    if isinstance(value, (int, float)):
        number = float(value)
    elif isinstance(value, str):
        text = value.strip()
        if not text:
            raise ValueError("duration must be a positive number")
        number = float(text)
    else:
        raise ValueError("duration must be a positive number")
    if not math.isfinite(number):
        raise ValueError("duration must be a positive number")
    if number <= 0:
        raise ValueError("duration must be a positive number")
    if number.is_integer():
        return str(int(number))
    return str(number)


def _canonical_choice(value, choices, label):
    if not isinstance(value, str):
        raise ValueError(f"{label} must be a string")
    cleaned = " ".join(value.strip().replace("-", " ").split()).lower()
    for choice in choices:
        if " ".join(choice.lower().split()) == cleaned:
            return choice
    joined = ", ".join(f"'{choice}'" for choice in choices)
    raise ValueError(f"{label} not valid. Please choose from: {joined}.")


def _is_emailish(value):
    return isinstance(value, str) and bool(value.strip())


def _json_result(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def _next_id(seed, new_records):
    highest = -1
    for key in seed:
        try:
            highest = max(highest, int(key))
        except (TypeError, ValueError):
            continue
    for rec in new_records:
        internal = rec.get("_id")
        if internal is not None:
            try:
                highest = max(highest, int(internal))
            except (TypeError, ValueError):
                continue
    return f"{highest + 1:08d}"


def _public_new_record(record):
    return {key: copy.deepcopy(value) for key, value in record.items() if key != "_id"}


class _AnalyticsData:
    def __init__(self, state):
        self.raw = state.get("analytics_data")
        self.dates = []
        self.rows = []
        self.by_date = {}
        self.by_visitor = {}
        self._build()

    def _build(self):
        embedded = None
        if isinstance(self.raw, list):
            embedded = self.raw
        elif isinstance(self.raw, dict):
            for key in ("data", "records", "items", "values"):
                if isinstance(self.raw.get(key), list):
                    embedded = self.raw[key]
                    break
        if embedded:
            self._load_embedded(embedded)
        else:
            self._generate_synthetic()
        self.dates = sorted(self.by_date)
        for row in self.rows:
            self.by_visitor[str(row.get("visitor_id"))] = row

    def _load_embedded(self, embedded):
        for index, raw_row in enumerate(embedded):
            if not isinstance(raw_row, dict):
                continue
            row = {
                "date_of_visit": str(raw_row.get("date_of_visit", raw_row.get("date", "")))[:10],
                "visitor_id": str(raw_row.get("visitor_id", f"{index:03d}")),
                "page_views": str(raw_row.get("page_views", 0)),
                "session_duration_seconds": float(raw_row.get("session_duration_seconds", 0.0) or 0.0),
                "traffic_source": str(raw_row.get("traffic_source", "direct")).lower(),
                "user_engaged": self._parse_bool(raw_row.get("user_engaged", False)),
            }
            self.rows.append(row)
            self.by_date.setdefault(row["date_of_visit"], []).append(row)

    @staticmethod
    def _parse_bool(value):
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            return bool(value)
        if isinstance(value, str):
            return value.strip().lower() in ("true", "1", "yes", "y", "t")
        return False

    def _generate_synthetic(self):
        start = _dt.date(2023, 8, 1)
        end = _dt.date(2023, 11, 29)
        known = {
            "2023-11-20": 13,
            "2023-11-21": 11,
            "2023-11-22": 10,
            "2023-11-23": 7,
            "2023-11-24": 9,
            "2023-11-25": 14,
            "2023-11-26": 6,
            "2023-11-27": 6,
            "2023-11-28": 19,
            "2023-11-29": 10,
        }
        dates = []
        cursor = start
        while cursor <= end:
            dates.append(cursor.isoformat())
            cursor += _dt.timedelta(days=1)
        other_dates = [d for d in dates if d not in known]
        remaining = 1000 - sum(known.values())
        base, extra = divmod(remaining, len(other_dates))
        counts = {}
        for index, day in enumerate(other_dates):
            bump = 1 if index < extra else 0
            wave = index % 5 - 2
            counts[day] = base + bump + wave
        delta = remaining - sum(counts.values())
        position = len(other_dates) - 1
        while delta != 0 and other_dates:
            day = other_dates[position % len(other_dates)]
            if delta > 0:
                counts[day] += 1
                delta -= 1
            elif counts[day] > 1:
                counts[day] -= 1
                delta += 1
            position += 1
        counts.update(known)
        slot_dates = []
        for day in dates:
            slot_dates.extend([day] * counts[day])
        if slot_dates:
            try:
                swap_index = slot_dates.index("2023-10-01")
            except ValueError:
                swap_index = 0
            slot_dates[0], slot_dates[swap_index] = slot_dates[swap_index], slot_dates[0]
        for index, day in enumerate(slot_dates):
            page_views = 1 + ((index * 7 + 2) % 9)
            seconds = 8.0 + ((index * 13) % 47)
            source = TRAFFIC_SOURCES[index % len(TRAFFIC_SOURCES)]
            engaged = page_views >= 3
            if day == "2023-11-27":
                seconds = 50.0
                engaged = index % 3 == 0
            elif day == "2023-10-20":
                seconds = 10.0
            elif day == "2023-09-15":
                engaged = False
            row = {
                "date_of_visit": day,
                "visitor_id": f"{index:03d}",
                "page_views": str(page_views),
                "session_duration_seconds": float(seconds),
                "traffic_source": source,
                "user_engaged": engaged,
            }
            if index == 0:
                row.update(
                    {
                        "date_of_visit": "2023-10-01",
                        "page_views": "3",
                        "session_duration_seconds": 10.0,
                        "traffic_source": "search engine",
                        "user_engaged": False,
                    }
                )
            self.rows.append(row)
            self.by_date.setdefault(row["date_of_visit"], []).append(row)

    def min_date(self):
        return self.dates[0] if self.dates else None

    def max_date(self):
        return self.dates[-1] if self.dates else None

    def range_dates(self, time_min, time_max):
        if isinstance(time_min, str) and time_min.strip():
            start = _parse_date(time_min.strip())
        else:
            start = _dt.date.fromisoformat(self.min_date())
        if isinstance(time_max, str) and time_max.strip():
            end = _parse_date(time_max.strip())
        else:
            end = _dt.date.fromisoformat(self.max_date())
        if end < start:
            return []
        result = []
        cursor = start
        while cursor <= end:
            result.append(cursor.isoformat())
            cursor += _dt.timedelta(days=1)
        return result

    def total_visits(self, time_min=None, time_max=None):
        return {day: len(self.by_date.get(day, [])) for day in self.range_dates(time_min, time_max)}

    def engaged_users(self, time_min=None, time_max=None):
        result = {}
        for day in self.range_dates(time_min, time_max):
            result[day] = sum(1 for row in self.by_date.get(day, []) if row["user_engaged"])
        return result

    def average_duration(self, time_min=None, time_max=None):
        result = {}
        for day in self.range_dates(time_min, time_max):
            rows = self.by_date.get(day, [])
            if not rows:
                result[day] = 0.0
            else:
                mean = sum(row["session_duration_seconds"] for row in rows) / len(rows)
                result[day] = round(mean, 2)
        return result

    def traffic_counts(self, time_min, time_max, source):
        result = {}
        for day in self.range_dates(time_min, time_max):
            result[day] = sum(
                1 for row in self.by_date.get(day, []) if row["traffic_source"] == source
            )
        return result

    def visitor(self, visitor_id):
        row = self.by_visitor.get(str(visitor_id))
        if row is None:
            return None
        return {
            "date_of_visit": row["date_of_visit"],
            "visitor_id": row["visitor_id"],
            "page_views": row["page_views"],
            "session_duration_seconds": str(row["session_duration_seconds"]),
            "traffic_source": row["traffic_source"],
            "user_engaged": "True" if row["user_engaged"] else "False",
        }


class Env:
    def __init__(self):
        self._state = None
        self._task_id = None
        self._now = NOW_ISO
        self._analytics = None

    def _find_pre_state(self, task_id):
        pre_dir = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        index_candidates = [
            os.path.join(os.path.dirname(os.path.normpath(pre_dir)), "pre_state_index.json"),
            os.path.join(pre_dir, "pre_state_index.json"),
        ]
        index_path = next((path for path in index_candidates if os.path.isfile(path)), None)
        if index_path is not None:
            with open(index_path, "r", encoding="utf-8") as handle:
                index = json.load(handle)
            entry = index.get(task_id)
            if entry:
                candidate_paths = [
                    os.path.join(os.path.dirname(os.path.normpath(index_path)), entry),
                    os.path.join(pre_dir, os.path.basename(entry)),
                    entry,
                ]
                for candidate in candidate_paths:
                    if os.path.isfile(candidate):
                        return candidate
        fallback = os.path.join(pre_dir, "state_000.json")
        if os.path.isfile(fallback):
            return fallback
        raise FileNotFoundError(f"pre-state not found for task {task_id!r}")

    def reset(self, task_id):
        path = self._find_pre_state(task_id)
        with open(path, "r", encoding="utf-8") as handle:
            loaded = json.load(handle)
        self._state = copy.deepcopy(loaded)
        self._task_id = task_id
        self._now = str(
            self._state.get("current_time")
            or (self._state.get("metadata") or {}).get("now")
            or NOW_ISO
        )
        for domain in ("calendar_events", "crm_data", "emails", "project_tasks"):
            section = self._state.setdefault(domain, {"columns": [], "seed": {}, "new": []})
            section.setdefault("columns", [])
            section.setdefault("seed", {})
            section.setdefault("new", [])
        self._state.setdefault("plots_data", {"columns": ["file_path"], "file_paths": []})
        self._analytics = _AnalyticsData(self._state)

    def _ensure_ready(self):
        if self._state is None:
            raise RuntimeError("environment not reset")

    def _domain(self, name):
        return self._state[name]

    def _ordered_record(self, name, record):
        columns = (self._state.get(name) or {}).get("columns") or []
        ordered = {}
        for column in columns:
            if column in record:
                ordered[column] = copy.deepcopy(record[column])
        for key, value in record.items():
            if key not in ordered:
                ordered[key] = copy.deepcopy(value)
        return ordered

    def _all_records(self, name, id_field):
        domain = self._domain(name)
        result = []
        for key, record in domain["seed"].items():
            public = copy.deepcopy(record)
            public.setdefault(id_field, key)
            result.append((key, public, False))
        for record in domain["new"]:
            internal_id = record.get("_id")
            public = _public_new_record(record)
            if internal_id is not None:
                public[id_field] = internal_id
            result.append((internal_id, public, True))
        return result

    def _find_record(self, name, id_field, record_id):
        domain = self._domain(name)
        if record_id in domain["seed"]:
            return domain["seed"][record_id], "seed", None
        for record in domain["new"]:
            if record.get("_id") == record_id:
                return record, "new", record
        return None, None, None

    def _delete_record(self, name, id_field, record_id):
        domain = self._domain(name)
        if record_id in domain["seed"]:
            del domain["seed"][record_id]
            return True
        for index, record in enumerate(domain["new"]):
            if record.get("_id") == record_id:
                domain["new"].pop(index)
                return True
        return False

    def _validate_args(self, args, allowed):
        if args is None:
            return {}
        if not isinstance(args, dict):
            raise ValueError("arguments must be an object")
        unknown = [key for key in args if key not in allowed]
        if unknown:
            raise ValueError(f"unexpected argument '{unknown[0]}'")
        return args

    def _require_string(self, args, key, allow_empty=False):
        if key not in args or args[key] is None:
            raise ValueError(f"missing required argument '{key}'")
        value = args[key]
        if not isinstance(value, str):
            raise ValueError(f"argument '{key}' must be a string")
        if not allow_empty and not value.strip():
            raise ValueError(f"argument '{key}' must not be empty")
        return value

    def _optional_string(self, args, key, default=None):
        value = args.get(key, default)
        if value is None:
            return default
        if not isinstance(value, str):
            raise ValueError(f"argument '{key}' must be a string")
        return value

    def call(self, tool, args):
        raw_args = copy.deepcopy(args) if isinstance(args, dict) else args
        response = {
            "tool": tool,
            "args": raw_args,
            "ok": False,
            "result": None,
            "error": None,
        }
        try:
            if not isinstance(tool, str):
                response["error"] = "unknown tool"
                return response
            handler = getattr(self, "_tool_" + tool.replace(".", "__"), None)
            if handler is None:
                response["error"] = f"unknown tool '{tool}'"
                return response
            self._ensure_ready()
            if args is None:
                call_args = {}
            elif not isinstance(args, dict):
                response["error"] = "arguments must be an object"
                return response
            else:
                call_args = copy.deepcopy(args)
            result = handler(call_args)
            response["ok"] = True
            response["result"] = result
            return response
        except ValueError as exc:
            response["ok"] = False
            response["error"] = str(exc)
            if str(exc).endswith(".") and "not found" not in str(exc).lower():
                response["result"] = str(exc)
            return response
        except LookupError as exc:
            response["ok"] = False
            response["result"] = str(exc)
            response["error"] = str(exc)
            return response
        except Exception as exc:
            response["ok"] = False
            response["error"] = str(exc)
            return response

    def state(self):
        self._ensure_ready()
        result = copy.deepcopy(self._state)
        for domain in ("calendar_events", "crm_data", "emails", "project_tasks"):
            section = result.get(domain)
            if isinstance(section, dict) and isinstance(section.get("new"), list):
                section["new"] = [
                    _public_new_record(record)
                    for record in section["new"]
                    if isinstance(record, dict)
                ]
        return result

    def _tool_analytics__create_plot(self, args):
        args = self._validate_args(
            args, {"time_min", "time_max", "value_to_plot", "plot_type"}
        )
        time_min = self._optional_string(args, "time_min")
        time_max = self._optional_string(args, "time_max")
        value = self._optional_string(args, "value_to_plot")
        plot_type = self._optional_string(args, "plot_type")
        if time_min is not None:
            _parse_date(time_min)
        if time_max is not None:
            _parse_date(time_max)
        if value is not None and value not in PLOT_VALUES:
            raise ValueError(
                "value_to_plot not valid. Please choose from: "
                + ", ".join(f"'{item}'" for item in PLOT_VALUES)
                + "."
            )
        if plot_type is not None:
            plot_type = plot_type.lower()
            if plot_type not in PLOT_TYPES:
                raise ValueError(
                    "plot_type not valid. Please choose from: "
                    + ", ".join(f"'{item}'" for item in PLOT_TYPES)
                    + "."
                )
        if time_min is None:
            time_min = self._analytics.min_date()
        if time_max is None:
            time_max = self._analytics.max_date()
        if value is None:
            value = "total_visits"
        parts = [time_min, time_max, value]
        if plot_type:
            parts.append(plot_type)
        path = "plots/" + "_".join(parts) + ".png"
        self._state["plots_data"].setdefault("file_paths", []).append(path)
        return path

    def _tool_analytics__engaged_users_count(self, args):
        args = self._validate_args(args, {"time_min", "time_max"})
        time_min = self._optional_string(args, "time_min")
        time_max = self._optional_string(args, "time_max")
        return _json_result(self._analytics.engaged_users(time_min, time_max))

    def _tool_analytics__get_average_session_duration(self, args):
        args = self._validate_args(args, {"time_min", "time_max"})
        time_min = self._optional_string(args, "time_min")
        time_max = self._optional_string(args, "time_max")
        return _json_result(self._analytics.average_duration(time_min, time_max))

    def _tool_analytics__get_visitor_information_by_id(self, args):
        args = self._validate_args(args, {"visitor_id"})
        visitor_id = self._require_string(args, "visitor_id")
        row = self._analytics.visitor(visitor_id)
        if row is None:
            raise LookupError("Visitor not found.")
        return _json_result(row)

    def _tool_analytics__total_visits_count(self, args):
        args = self._validate_args(args, {"time_min", "time_max"})
        time_min = self._optional_string(args, "time_min")
        time_max = self._optional_string(args, "time_max")
        return _json_result(self._analytics.total_visits(time_min, time_max))

    def _tool_analytics__traffic_source_count(self, args):
        args = self._validate_args(
            args, {"time_min", "time_max", "traffic_source"}
        )
        time_min = self._optional_string(args, "time_min")
        time_max = self._optional_string(args, "time_max")
        source = self._optional_string(args, "traffic_source")
        if source is None:
            return _json_result(self._analytics.total_visits(time_min, time_max))
        source = " ".join(source.strip().lower().replace("-", " ").split())
        if source not in TRAFFIC_SOURCES:
            raise ValueError(
                "traffic_source not valid. Please choose from: "
                + ", ".join(f"'{item}'" for item in TRAFFIC_SOURCES)
                + "."
            )
        return _json_result(self._analytics.traffic_counts(time_min, time_max, source))

    def _tool_calendar__create_event(self, args):
        args = self._validate_args(
            args, {"event_name", "participant_email", "event_start", "duration"}
        )
        event_name = self._require_string(args, "event_name", allow_empty=True)
        participant = self._require_string(args, "participant_email")
        event_start = self._require_string(args, "event_start")
        if "duration" not in args or args["duration"] is None:
            raise ValueError("missing required argument 'duration'")
        duration = _norm_duration(args["duration"])
        _parse_datetime(event_start)
        record = {
            "_id": _next_id(
                self._state["calendar_events"]["seed"], self._state["calendar_events"]["new"]
            ),
            "event_name": event_name,
            "participant_email": participant.strip().lower(),
            "event_start": event_start,
            "duration": duration,
        }
        event_id = record["_id"]
        self._state["calendar_events"]["new"].append(record)
        return event_id

    def _tool_calendar__delete_event(self, args):
        args = self._validate_args(args, {"event_id"})
        event_id = self._require_string(args, "event_id")
        if not self._delete_record("calendar_events", "event_id", event_id):
            raise LookupError("Event not found.")
        return "Event deleted successfully."

    def _tool_calendar__get_event_information_by_id(self, args):
        args = self._validate_args(args, {"event_id", "field"})
        event_id = self._require_string(args, "event_id")
        field = self._optional_string(args, "field")
        record, location, raw = self._find_record("calendar_events", "event_id", event_id)
        if record is None:
            raise LookupError("Event not found.")
        public = copy.deepcopy(record)
        public["event_id"] = event_id
        if field is not None:
            if field not in ("event_id", "event_name", "participant_email", "event_start", "duration"):
                raise ValueError(
                    "field not valid. Please choose from: 'event_id', 'event_name', "
                    "'participant_email', 'event_start', 'duration'."
                )
            return _json_result({field: public.get(field)})
        return _json_result(
            {
                "event_id": public.get("event_id"),
                "event_name": public.get("event_name"),
                "participant_email": public.get("participant_email"),
                "event_start": public.get("event_start"),
                "duration": public.get("duration"),
            }
        )

    def _tool_calendar__search_events(self, args):
        args = self._validate_args(args, {"query", "time_min", "time_max"})
        query = self._optional_string(args, "query", "") or ""
        time_min = self._optional_string(args, "time_min")
        time_max = self._optional_string(args, "time_max")
        min_dt = _parse_query_datetime(time_min, False) if time_min else None
        max_dt = _parse_query_datetime(time_max, True) if time_max else None
        terms = [term for term in query.lower().split() if term]
        matches = []
        for internal_id, record, _ in self._all_records("calendar_events", "event_id"):
            try:
                start = _parse_datetime(record.get("event_start"))
                end = start + _dt.timedelta(minutes=float(record.get("duration", 0)))
            except Exception:
                continue
            if min_dt is not None and end < min_dt:
                continue
            if max_dt is not None and start > max_dt:
                continue
            haystack = f"{record.get('event_name', '')} {record.get('participant_email', '')}".lower()
            if any(term not in haystack for term in terms):
                continue
            matches.append(record)
        matches.sort(key=lambda rec: (rec.get("event_start", ""), rec.get("event_id", "")))
        return _json_result(
            [self._ordered_record("calendar_events", record) for record in matches[:5]]
        )

    def _tool_calendar__update_event(self, args):
        args = self._validate_args(args, {"event_id", "field", "new_value"})
        event_id = self._require_string(args, "event_id")
        field = self._require_string(args, "field")
        new_value = self._require_string(args, "new_value", allow_empty=True)
        if field not in ("event_name", "participant_email", "event_start", "duration"):
            raise ValueError(
                "field not valid. Please choose from: 'event_name', 'participant_email', "
                "'event_start', 'duration'."
            )
        record, _, _ = self._find_record("calendar_events", "event_id", event_id)
        if record is None:
            raise LookupError("Event not found.")
        if field == "participant_email":
            new_value = new_value.strip().lower()
        elif field == "event_start":
            _parse_datetime(new_value)
        elif field == "duration":
            new_value = _norm_duration(new_value)
        record[field] = new_value
        return "Event updated successfully."

    def _tool_company_directory__find_email_address(self, args):
        args = self._validate_args(args, {"name"})
        name = self._optional_string(args, "name", "") or ""
        query = name.strip().lower()
        matches = []
        for email, full_name_raw in self._directory_entries():
            full_name = full_name_raw.lower()
            if query in email.lower() or query in full_name:
                matches.append(email)
        return _json_result(matches)

    def _directory_entries(self):
        raw = self._state.get("directory_emails")
        records = None
        if isinstance(raw, list):
            records = raw
        elif isinstance(raw, dict):
            for key in ("emails", "data", "records", "items", "rows"):
                if isinstance(raw.get(key), list):
                    records = raw[key]
                    break
        if records:
            entries = []
            for index, item in enumerate(records):
                if isinstance(item, str):
                    email = item.strip()
                    name = email.split("@")[0].replace(".", " ").replace("_", " ")
                elif isinstance(item, dict):
                    email = str(
                        item.get("email")
                        or item.get("email_address")
                        or item.get("address")
                        or ""
                    ).strip()
                    name = str(
                        item.get("name")
                        or item.get("full_name")
                        or item.get("employee_name")
                        or email.split("@")[0].replace(".", " ").replace("_", " ")
                    )
                else:
                    continue
                if email:
                    entries.append((email, name))
            if entries:
                return entries
        return [(email, DIRECTORY_NAMES.get(email, email.split("@")[0])) for email in DIRECTORY_EMAILS]

    def _tool_customer_relationship_manager__add_customer(self, args):
        args = self._validate_args(
            args,
            {
                "customer_name",
                "assigned_to_email",
                "status",
                "customer_email",
                "customer_phone",
                "last_contact_date",
                "product_interest",
                "notes",
                "follow_up_by",
            },
        )
        customer_name = self._require_string(args, "customer_name", allow_empty=True)
        assigned = self._require_string(args, "assigned_to_email")
        status_raw = self._require_string(args, "status")
        status = _canonical_choice(status_raw, STATUS_VALUES, "Status")
        customer_email = self._optional_string(args, "customer_email")
        if customer_email is not None:
            customer_email = customer_email.strip().lower()
        customer_phone = args.get("customer_phone")
        if customer_phone is not None and not isinstance(customer_phone, str):
            customer_phone = str(customer_phone)
        last_contact = self._optional_string(args, "last_contact_date")
        if last_contact is not None:
            _parse_date(last_contact)
        interest = self._optional_string(args, "product_interest")
        if interest is not None:
            interest = _canonical_choice(interest, INTEREST_VALUES, "Product interest")
        notes = self._optional_string(args, "notes")
        follow_up = self._optional_string(args, "follow_up_by")
        if follow_up is not None:
            _parse_date(follow_up)
        record = {
            "_id": _next_id(self._state["crm_data"]["seed"], self._state["crm_data"]["new"]),
            "assigned_to_email": assigned.strip().lower(),
            "customer_name": customer_name,
            "customer_email": customer_email,
            "customer_phone": customer_phone,
            "last_contact_date": last_contact,
            "product_interest": interest,
            "status": status,
            "follow_up_by": follow_up,
            "notes": notes,
        }
        customer_id = record["_id"]
        self._state["crm_data"]["new"].append(record)
        return customer_id

    def _tool_customer_relationship_manager__delete_customer(self, args):
        args = self._validate_args(args, {"customer_id"})
        customer_id = self._require_string(args, "customer_id")
        if not self._delete_record("crm_data", "customer_id", customer_id):
            raise LookupError("Customer not found.")
        return "Customer deleted successfully."

    def _tool_customer_relationship_manager__search_customers(self, args):
        args = self._validate_args(
            args,
            {
                "customer_name",
                "customer_email",
                "product_interest",
                "status",
                "assigned_to_email",
                "last_contact_date_min",
                "last_contact_date_max",
                "follow_up_by_min",
                "follow_up_by_max",
            },
        )
        customer_name = self._optional_string(args, "customer_name")
        customer_email = self._optional_string(args, "customer_email")
        interest = self._optional_string(args, "product_interest")
        status = self._optional_string(args, "status")
        assigned = self._optional_string(args, "assigned_to_email")
        lc_min = self._optional_string(args, "last_contact_date_min")
        lc_max = self._optional_string(args, "last_contact_date_max")
        fu_min = self._optional_string(args, "follow_up_by_min")
        fu_max = self._optional_string(args, "follow_up_by_max")
        for date_value in (lc_min, lc_max, fu_min, fu_max):
            if date_value is not None:
                _parse_date(date_value)
        name_terms = [term for term in (customer_name or "").lower().split() if term]
        interest_canon = None
        if interest is not None:
            try:
                interest_canon = _canonical_choice(interest, INTEREST_VALUES, "interest")
            except ValueError:
                return _json_result([])
        status_canon = None
        if status is not None:
            try:
                status_canon = _canonical_choice(status, STATUS_VALUES, "status")
            except ValueError:
                return _json_result([])
        matches = []
        for internal_id, record, _ in self._all_records("crm_data", "customer_id"):
            name_value = str(record.get("customer_name") or "").lower()
            if any(term not in name_value for term in name_terms):
                continue
            if customer_email is not None and customer_email.strip().lower() not in str(
                record.get("customer_email") or ""
            ).lower():
                continue
            if interest_canon is not None and record.get("product_interest") != interest_canon:
                continue
            if status_canon is not None and record.get("status") != status_canon:
                continue
            if assigned is not None and str(record.get("assigned_to_email") or "").lower() != assigned.strip().lower():
                continue
            last_contact = record.get("last_contact_date")
            if lc_min is not None and (last_contact is None or last_contact < lc_min):
                continue
            if lc_max is not None and (last_contact is None or last_contact > lc_max):
                continue
            follow_up = record.get("follow_up_by")
            if fu_min is not None and (follow_up is None or follow_up < fu_min):
                continue
            if fu_max is not None and (follow_up is None or follow_up > fu_max):
                continue
            matches.append(record)
        matches.sort(key=lambda rec: str(rec.get("customer_id") or ""))
        return _json_result(
            [self._ordered_record("crm_data", record) for record in matches[:5]]
        )

    def _tool_customer_relationship_manager__update_customer(self, args):
        args = self._validate_args(
            args, {"customer_id", "field", "new_value"}
        )
        customer_id = self._require_string(args, "customer_id")
        field = self._require_string(args, "field")
        if "new_value" not in args or args["new_value"] is None:
            raise ValueError("missing required argument 'new_value'")
        new_value = args["new_value"]
        if not isinstance(new_value, str):
            new_value = str(new_value)
        fields = (
            "customer_name",
            "assigned_to_email",
            "customer_email",
            "customer_phone",
            "last_contact_date",
            "product_interest",
            "status",
            "notes",
            "follow_up_by",
        )
        if field not in fields:
            raise ValueError("field not valid. Please choose from: " + ", ".join(f"'{f}'" for f in fields) + ".")
        record, _, _ = self._find_record("crm_data", "customer_id", customer_id)
        if record is None:
            raise LookupError("Customer not found.")
        if field in ("assigned_to_email", "customer_email"):
            new_value = new_value.strip().lower()
        elif field == "status":
            new_value = _canonical_choice(new_value, STATUS_VALUES, "Status")
        elif field == "product_interest":
            new_value = _canonical_choice(new_value, INTEREST_VALUES, "Product interest")
        elif field in ("last_contact_date", "follow_up_by"):
            if new_value != "":
                _parse_date(new_value)
        record[field] = new_value
        return "Customer updated successfully."

    def _tool_email__delete_email(self, args):
        args = self._validate_args(args, {"email_id"})
        email_id = self._require_string(args, "email_id")
        if not self._delete_record("emails", "email_id", email_id):
            raise LookupError("Email not found.")
        return "Email deleted successfully."

    def _new_email_record(self, recipient, subject, body):
        record = {
            "_id": _next_id(self._state["emails"]["seed"], self._state["emails"]["new"]),
            "inbox/outbox": "outbox",
            "sender/recipient": recipient.strip().lower(),
            "subject": subject,
            "sent_datetime": {"$type": "Timestamp", "value": self._now},
            "body": body,
        }
        self._state["emails"]["new"].append(record)
        return record

    def _tool_email__forward_email(self, args):
        args = self._validate_args(args, {"email_id", "recipient"})
        email_id = self._require_string(args, "email_id")
        recipient = self._require_string(args, "recipient")
        record, _, _ = self._find_record("emails", "email_id", email_id)
        if record is None:
            raise LookupError("Email not found.")
        subject = "FW: " + str(record.get("subject") or "")
        self._new_email_record(recipient, subject, record.get("body", ""))
        return "Email forwarded successfully."

    def _tool_email__get_email_information_by_id(self, args):
        args = self._validate_args(args, {"email_id", "field"})
        email_id = self._require_string(args, "email_id")
        field = self._optional_string(args, "field")
        record, _, _ = self._find_record("emails", "email_id", email_id)
        if record is None:
            raise LookupError("Email not found.")
        mapping = {
            "email_id": email_id,
            "sender": record.get("sender/recipient"),
            "subject": record.get("subject"),
            "sent_date": record.get("sent_datetime"),
            "body": record.get("body"),
            "inbox/outbox": record.get("inbox/outbox"),
        }
        if field is not None:
            if field not in mapping:
                raise ValueError(
                    "field not valid. Please choose from: 'email_id', 'sender', 'subject', "
                    "'sent_date', 'body', 'inbox/outbox'."
                )
            return _json_result({field: mapping[field]})
        return _json_result(mapping)

    def _tool_email__reply_email(self, args):
        args = self._validate_args(args, {"email_id", "body"})
        email_id = self._require_string(args, "email_id")
        body = self._require_string(args, "body", allow_empty=True)
        record, _, _ = self._find_record("emails", "email_id", email_id)
        if record is None:
            raise LookupError("Email not found.")
        recipient = str(record.get("sender/recipient") or "")
        self._new_email_record(recipient, record.get("subject", ""), body)
        return "Email replied successfully."

    def _tool_email__search_emails(self, args):
        args = self._validate_args(args, {"query", "date_min", "date_max"})
        query = self._optional_string(args, "query", "") or ""
        date_min = self._optional_string(args, "date_min")
        date_max = self._optional_string(args, "date_max")
        if date_min is not None:
            _parse_date(date_min)
        if date_max is not None:
            _parse_date(date_max)
        terms = [term for term in query.lower().split() if term]
        matches = []
        for internal_id, record, _ in self._all_records("emails", "email_id"):
            sent = record.get("sent_datetime")
            if isinstance(sent, dict):
                sent = sent.get("value")
            sent = str(sent or "")
            day = sent[:10]
            if date_min is not None and day < date_min:
                continue
            if date_max is not None and day > date_max:
                continue
            haystack = " ".join(
                [
                    str(record.get("subject") or ""),
                    str(record.get("body") or ""),
                    str(record.get("sender/recipient") or ""),
                ]
            ).lower()
            if any(term not in haystack for term in terms):
                continue
            matches.append((sent, record))
        matches.sort(key=lambda item: (item[0], str(item[1].get("email_id") or "")), reverse=True)
        return _json_result(
            [self._ordered_record("emails", record) for _, record in matches[:5]]
        )

    def _tool_email__send_email(self, args):
        args = self._validate_args(args, {"recipient", "subject", "body"})
        recipient = self._require_string(args, "recipient")
        subject = self._optional_string(args, "subject", "") or ""
        body = self._optional_string(args, "body", "") or ""
        self._new_email_record(recipient, subject, body)
        return "Email sent successfully."

    def _tool_project_management__create_task(self, args):
        args = self._validate_args(
            args, {"task_name", "assigned_to_email", "list_name", "due_date", "board"}
        )
        task_name = self._require_string(args, "task_name", allow_empty=True)
        assigned = self._require_string(args, "assigned_to_email")
        list_raw = self._require_string(args, "list_name")
        list_name = _canonical_choice(list_raw, LIST_VALUES, "List")
        due_date = self._require_string(args, "due_date")
        _parse_date(due_date)
        board_raw = self._require_string(args, "board")
        board = _canonical_choice(board_raw, BOARD_VALUES, "Board")
        record = {
            "_id": _next_id(
                self._state["project_tasks"]["seed"], self._state["project_tasks"]["new"]
            ),
            "task_name": task_name,
            "assigned_to_email": assigned.strip().lower(),
            "list_name": list_name,
            "due_date": due_date,
            "board": board,
        }
        task_id = record["_id"]
        self._state["project_tasks"]["new"].append(record)
        return task_id

    def _tool_project_management__delete_task(self, args):
        args = self._validate_args(args, {"task_id"})
        task_id = self._require_string(args, "task_id")
        if not self._delete_record("project_tasks", "task_id", task_id):
            raise LookupError("Task not found.")
        return "Task deleted successfully."

    def _tool_project_management__get_task_information_by_id(self, args):
        args = self._validate_args(args, {"task_id", "field"})
        task_id = self._require_string(args, "task_id")
        field = self._optional_string(args, "field")
        record, _, _ = self._find_record("project_tasks", "task_id", task_id)
        if record is None:
            raise LookupError("Task not found.")
        public = copy.deepcopy(record)
        public["task_id"] = task_id
        fields = ("task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board")
        if field is not None:
            if field not in fields:
                raise ValueError("field not valid. Please choose from: " + ", ".join(f"'{f}'" for f in fields) + ".")
            return _json_result({field: public.get(field)})
        return _json_result({field: public.get(field) for field in fields})

    def _tool_project_management__search_tasks(self, args):
        args = self._validate_args(
            args, {"task_name", "assigned_to_email", "list_name", "due_date", "board"}
        )
        task_name = self._optional_string(args, "task_name")
        assigned = self._optional_string(args, "assigned_to_email")
        list_raw = self._optional_string(args, "list_name")
        due_date = self._optional_string(args, "due_date")
        board_raw = self._optional_string(args, "board")
        if due_date is not None:
            _parse_date(due_date)
        list_canon = None
        if list_raw is not None:
            try:
                list_canon = _canonical_choice(list_raw, LIST_VALUES, "List")
            except ValueError:
                return _json_result([])
        board_canon = None
        if board_raw is not None:
            try:
                board_canon = _canonical_choice(board_raw, BOARD_VALUES, "Board")
            except ValueError:
                return _json_result([])
        name_terms = [term for term in (task_name or "").lower().split() if term]
        matches = []
        for internal_id, record, _ in self._all_records("project_tasks", "task_id"):
            haystack = str(record.get("task_name") or "").lower()
            if any(term not in haystack for term in name_terms):
                continue
            if assigned is not None and str(record.get("assigned_to_email") or "").lower() != assigned.strip().lower():
                continue
            if list_canon is not None and record.get("list_name") != list_canon:
                continue
            if due_date is not None and record.get("due_date") != due_date:
                continue
            if board_canon is not None:
                try:
                    rec_board = _canonical_choice(str(record.get("board") or ""), BOARD_VALUES, "Board")
                except ValueError:
                    rec_board = record.get("board")
                if rec_board != board_canon:
                    continue
            matches.append(record)
        matches.sort(key=lambda rec: (str(rec.get("due_date") or ""), str(rec.get("task_id") or "")))
        return _json_result(
            [self._ordered_record("project_tasks", record) for record in matches[:200]]
        )

    def _tool_project_management__update_task(self, args):
        args = self._validate_args(args, {"task_id", "field", "new_value"})
        task_id = self._require_string(args, "task_id")
        field = self._require_string(args, "field")
        if "new_value" not in args or args["new_value"] is None:
            raise ValueError("missing required argument 'new_value'")
        new_value = args["new_value"]
        if not isinstance(new_value, str):
            new_value = str(new_value)
        if field not in ("task_name", "assigned_to_email", "list_name", "due_date", "board"):
            raise ValueError(
                "field not valid. Please choose from: 'task_name', 'assigned_to_email', "
                "'list_name', 'due_date', 'board'."
            )
        record, _, _ = self._find_record("project_tasks", "task_id", task_id)
        if record is None:
            raise LookupError("Task not found.")
        if field == "assigned_to_email":
            new_value = new_value.strip().lower()
        elif field == "list_name":
            new_value = _canonical_choice(new_value, LIST_VALUES, "List")
        elif field == "due_date":
            _parse_date(new_value)
        elif field == "board":
            new_value = _canonical_choice(new_value, BOARD_VALUES, "Board")
        record[field] = new_value
        return "Task updated successfully."
