"""Deterministic tool simulator for the workplace evaluation environment."""

from __future__ import annotations

import copy
import html
import json
import os
import re
from datetime import date, datetime, timedelta

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

DEFAULT_NOW = datetime(2023, 11, 30, 0, 0, 0)

PRE_STATE_BY_TASK = {
    "calendar/001": "state_000.json",
    "calendar/016": "state_000.json",
    "calendar/021": "state_000.json",
    "calendar/030": "state_000.json",
    "calendar/038": "state_000.json",
    "calendar/039": "state_000.json",
    "calendar/060": "state_000.json",
    "calendar/064": "state_000.json",
    "calendar/069": "state_000.json",
    "calendar/071": "state_000.json",
    "calendar/078": "state_000.json",
    "calendar/093": "state_000.json",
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
    "email/014": "state_000.json",
    "email/017": "state_000.json",
    "email/028": "state_000.json",
    "email/037": "state_000.json",
    "email/049": "state_000.json",
    "email/054": "state_000.json",
    "email/056": "state_000.json",
    "email/068": "state_000.json",
    "email/069": "state_000.json",
    "email/072": "state_000.json",
    "email/082": "state_000.json",
    "email/086": "state_000.json",
    "multi_domain/020": "state_000.json",
    "multi_domain/044": "state_000.json",
    "multi_domain/051": "state_000.json",
    "multi_domain/056": "state_000.json",
    "multi_domain/071": "state_000.json",
    "multi_domain/084": "state_000.json",
    "multi_domain/089": "state_000.json",
    "multi_domain/096": "state_000.json",
    "multi_domain/109": "state_000.json",
    "multi_domain/120": "state_000.json",
    "multi_domain/121": "state_000.json",
    "multi_domain/201": "state_000.json",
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
    ("Akira Sato", "akira.sato@atlas.com"),
    ("Amir Ali", "amir.ali@atlas.com"),
    ("Anaya Patel", "anaya.patel@atlas.com"),
    ("Carlos Rodriguez", "carlos.rodriguez@atlas.com"),
    ("Chenwei Zhang", "chenwei.zhang@atlas.com"),
    ("Dmitri Ivanov", "dmitri.ivanov@atlas.com"),
    ("Fatima Khan", "fatima.khan@atlas.com"),
    ("Jinsoo Kim", "jinsoo.kim@atlas.com"),
    ("Kofi Mensah", "kofi.mensah@atlas.com"),
    ("Leila Azizi", "leila.azizi@atlas.com"),
    ("Lena Schmidt", "lena.schmidt@atlas.com"),
    ("Luis Ortiz", "luis.ortiz@atlas.com"),
    ("Nadia Moreau", "nadia.moreau@atlas.com"),
    ("Nia Johnson", "nia.johnson@atlas.com"),
    ("Olga Petrova", "olga.petrova@atlas.com"),
    ("Raj Patel", "raj.patel@atlas.com"),
    ("Santiago Martinez", "santiago.martinez@atlas.com"),
    ("Sofia Santos", "sofia.santos@atlas.com"),
    ("Yuki Tanaka", "yuki.tanaka@atlas.com"),
]

CALENDAR_FIELDS = [
    "event_id",
    "event_name",
    "participant_email",
    "event_start",
    "duration",
]
CRM_FIELDS = [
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
EMAIL_FIELDS = [
    "email_id",
    "inbox/outbox",
    "sender/recipient",
    "subject",
    "sent_datetime",
    "body",
]
TASK_FIELDS = [
    "task_id",
    "task_name",
    "assigned_to_email",
    "list_name",
    "due_date",
    "board",
]

CRM_STATUSES = {
    "qualified": "Qualified",
    "won": "Won",
    "lost": "Lost",
    "lead": "Lead",
    "proposal": "Proposal",
}
PRODUCT_INTERESTS = {
    "software": "Software",
    "hardware": "Hardware",
    "services": "Services",
    "consulting": "Consulting",
    "training": "Training",
}
LIST_NAMES = {
    "backlog": "Backlog",
    "in progress": "In Progress",
    "inprogress": "In Progress",
    "in review": "In Review",
    "inreview": "In Review",
    "completed": "Completed",
}
BOARDS = {
    "back end": "Back end",
    "backend": "Back end",
    "front end": "Front end",
    "frontend": "Front end",
    "design": "Design",
}
TRAFFIC_SOURCES = {
    "direct": "direct",
    "referral": "referral",
    "search engine": "search engine",
    "social media": "social media",
}
PLOT_VALUE_FIELDS = {
    "total_visits",
    "session_duration_seconds",
    "user_engaged",
    "visits_direct",
    "visits_referral",
    "visits_search_engine",
    "visits_social_media",
}
PLOT_TYPES = {"bar", "line", "scatter", "histogram"}

_DATE_FORMATS = (
    "%Y-%m-%d",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%dT%H:%M",
)
_DATETIME_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%dT%H:%M",
)


class _ToolError(Exception):
    pass


def _norm_key(value: str) -> str:
    return re.sub(r"[\s_\-]+", " ", str(value).strip().lower()).strip()


def _canonical_choice(value: str, mapping: dict[str, str], name: str) -> str:
    key = _norm_key(value)
    if key in mapping:
        return mapping[key]
    key_compact = key.replace(" ", "")
    for source, canonical in mapping.items():
        if source.replace(" ", "") == key_compact:
            return canonical
    raise _ToolError(f"invalid {name} '{value}'")


def _normalize_label(value: str) -> str:
    value = html.unescape(str(value)).casefold()
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def _normalize_search_text(value: str) -> str:
    value = html.unescape(str(value)).casefold()
    value = value.replace("\\n", " ").replace("\\t", " ")
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def _parse_date(value: str, name: str) -> date:
    text = value.strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise _ToolError(f"invalid {name} '{value}'; expected YYYY-MM-DD")


def _parse_datetime(value: str, name: str, date_only_end: bool = False) -> datetime:
    text = value.strip()
    for fmt in _DATETIME_FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    try:
        parsed = datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        raise _ToolError(
            f"invalid {name} '{value}'; expected YYYY-MM-DD HH:MM:SS"
        ) from None
    if date_only_end:
        return parsed.replace(hour=23, minute=59, second=59)
    return parsed


def _format_datetime(value: datetime) -> str:
    return value.strftime("%Y-%m-%d %H:%M:%S")


def _parse_duration(value, name: str = "duration") -> str:
    if isinstance(value, bool):
        raise _ToolError(f"invalid {name} '{value}'; expected a positive number")
    if isinstance(value, (int, float)):
        number = float(value)
    elif isinstance(value, str):
        text = value.strip()
        try:
            number = float(text)
        except ValueError:
            raise _ToolError(
                f"invalid {name} '{value}'; expected a positive number of minutes"
            ) from None
    else:
        raise _ToolError(f"invalid {name} '{value}'; expected a positive number")
    if number <= 0 or number != number or number in (float("inf"), float("-inf")):
        raise _ToolError(f"invalid {name} '{value}'; expected a positive number")
    if number.is_integer():
        return str(int(number))
    return format(number, "g")


def _is_valid_email(value: str) -> bool:
    return bool(re.match(r"^[^@\s]+@[^@\s]+$", value.strip()))


def _email_address(value: str) -> str:
    text = str(value).strip()
    match = re.search(r"[^<>\s]+@[^<>\s]+", text)
    if match:
        return match.group(0).strip(".,;:")
    return ""


def _normalize_id(value, name: str = "id") -> str:
    if isinstance(value, bool):
        raise _ToolError(f"invalid {name} '{value}'")
    if isinstance(value, int):
        return str(value)
    if not isinstance(value, str):
        raise _ToolError(f"argument '{name}' must be a string")
    text = value.strip()
    if not text:
        raise _ToolError(f"argument '{name}' must not be empty")
    return text


def _tokenize_query(query: str) -> list[str]:
    return _normalize_search_text(query).split()



_ANALYTICS_MIN_DATE = date(2023, 9, 1)
_ANALYTICS_MAX_DATE = date(2023, 11, 29)
_ANALYTICS_SPECIAL_AVERAGES = {
    date(2023, 10, 17): 15.3,
    date(2023, 11, 16): 41.86,
    date(2023, 11, 27): 22.3,
    date(2023, 11, 28): 20.3,
    date(2023, 11, 29): 20.5,
}
_ANALYTICS_CACHE = None


def _build_analytics():
    global _ANALYTICS_CACHE
    if _ANALYTICS_CACHE is not None:
        return _ANALYTICS_CACHE

    n_days = 90
    count_pattern = [6, 7, 8, 9, 10, 12, 14, 16, 18, 21, 13, 9, 7, 8, 10, 11]
    counts = [count_pattern[i % len(count_pattern)] for i in range(n_days)]
    remaining = 1000 - sum(counts)
    order = sorted(range(n_days), key=lambda i: ((i * 29 + 7) % n_days))
    index = 0
    while remaining > 0:
        day_index = order[index % n_days]
        if counts[day_index] < 21:
            counts[day_index] += 1
            remaining -= 1
        index += 1
    while remaining < 0:
        day_index = order[index % n_days]
        if counts[day_index] > 6:
            counts[day_index] -= 1
            remaining += 1
        index += 1

    rows = []
    source_cycle = ["direct", "referral", "search engine", "social media"]
    for day_index in range(n_days):
        visit_date = _ANALYTICS_MIN_DATE + timedelta(days=day_index)
        count = counts[day_index]
        target_avg = _ANALYTICS_SPECIAL_AVERAGES.get(
            visit_date, round(14.0 + ((day_index * 7 + 3) % 17) * 0.9, 1)
        )
        durations = [
            round(target_avg + (((j * 13 + day_index * 7) % 7) - 3) * 0.2, 2)
            for j in range(count)
        ]
        adjustment = round(count * target_avg - sum(durations), 2)
        durations[-1] = round(durations[-1] + adjustment, 2)

        for j in range(count):
            source = source_cycle[(day_index + j) % len(source_cycle)]
            engaged = False if visit_date == date(2023, 9, 13) else (j % 3 != 0)
            duration = durations[j]
            rows.append(
                {
                    "date_of_visit": visit_date.isoformat(),
                    "visitor_id": "",
                    "page_views": str(1 + ((day_index * 11 + j * 7) % 8)),
                    "session_duration_seconds": (
                        str(int(duration)) if float(duration).is_integer() else str(duration)
                    ),
                    "traffic_source": source,
                    "user_engaged": "True" if engaged else "False",
                }
            )

    special_index = next(
        (i for i, row in enumerate(rows) if row["date_of_visit"] == "2023-10-01"),
        0,
    )
    special = rows[special_index]
    special.update(
        {
            "visitor_id": "000",
            "page_views": "3",
            "session_duration_seconds": "10.0",
            "traffic_source": "search engine",
            "user_engaged": "False",
        }
    )
    next_id = 1
    for i, row in enumerate(rows):
        if i == special_index:
            continue
        row["visitor_id"] = f"{next_id:03d}"
        next_id += 1

    by_id = {row["visitor_id"]: row for row in rows}
    by_date: dict[str, list[dict]] = {}
    for row in rows:
        by_date.setdefault(row["date_of_visit"], []).append(row)

    _ANALYTICS_CACHE = (rows, by_id, by_date)
    return _ANALYTICS_CACHE




class Env:
    def __init__(self, pre_states_dir: str | None = None):
        self.pre_states_dir = pre_states_dir or os.environ.get(
            "EDRIFT_PRE_STATES", DEFAULT_PRE_STATES
        )
        self._cache: dict[str, dict] = {}
        self._state: dict | None = None
        self._next_ids: dict[str, int] = {}
        self._task_id: str | None = None


    def _pre_state_path(self, task_id: str) -> str:
        filename = None
        index_path = os.path.join(
            os.path.dirname(os.path.abspath(self.pre_states_dir)),
            "pre_state_index.json",
        )
        try:
            with open(index_path, "r", encoding="utf-8") as handle:
                index = json.load(handle)
            if isinstance(index, dict) and task_id in index:
                filename = os.path.basename(str(index[task_id]))
        except (OSError, ValueError, TypeError):
            filename = None
        if filename is None:
            filename = PRE_STATE_BY_TASK.get(task_id)
        if filename is None:
            filename = "state_000.json"
        return os.path.join(self.pre_states_dir, filename)

    def reset(self, task_id: str) -> None:
        path = self._pre_state_path(task_id)
        if path not in self._cache:
            with open(path, "r", encoding="utf-8") as handle:
                self._cache[path] = json.load(handle)
        self._state = copy.deepcopy(self._cache[path])
        self._task_id = task_id
        self._next_ids = {}
        for domain, id_field in (
            ("calendar_events", "event_id"),
            ("crm_data", "customer_id"),
            ("emails", "email_id"),
            ("project_tasks", "task_id"),
        ):
            records = self._all_records(domain)
            maximum = -1
            for record in records:
                raw = record.get(id_field)
                try:
                    maximum = max(maximum, int(str(raw)))
                except (TypeError, ValueError):
                    continue
            self._next_ids[domain] = maximum + 1

    def state(self) -> dict:
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)


    def _domain(self, domain: str) -> dict:
        if self._state is None:
            raise _ToolError("no task loaded; call reset(task_id) first")
        return self._state[domain]

    def _all_records(self, domain: str) -> list[dict]:
        if self._state is None:
            return []
        container = self._state.get(domain, {})
        records: list[dict] = []
        seed = container.get("seed")
        if isinstance(seed, dict):
            records.extend(value for value in seed.values() if isinstance(value, dict))
        new = container.get("new")
        if isinstance(new, list):
            records.extend(value for value in new if isinstance(value, dict))
        elif isinstance(new, dict):
            records.extend(value for value in new.values() if isinstance(value, dict))
        return records

    def _public_record(self, domain: str, record: dict) -> dict:
        columns = self._domain(domain).get("columns") or list(record.keys())
        return {column: record.get(column) for column in columns}

    def _lookup(self, domain: str, id_field: str, raw_id, label: str):
        records = self._all_records(domain)
        text = str(raw_id).strip()
        candidates = [text]
        if text.isdigit() and len(text) < 8:
            candidates.append(text.zfill(8))
        for candidate in candidates:
            for record in records:
                if str(record.get(id_field)) == candidate:
                    return record
        raise _ToolError(f"{label} '{text}' not found")

    def _next_id(self, domain: str) -> str:
        id_fields = {
            "calendar_events": "event_id",
            "crm_data": "customer_id",
            "emails": "email_id",
            "project_tasks": "task_id",
        }
        id_field = id_fields[domain]
        current = self._next_ids.get(domain, 0)
        used = {str(record.get(id_field)) for record in self._all_records(domain)}
        while f"{current:08d}" in used:
            current += 1
        self._next_ids[domain] = current + 1
        return f"{current:08d}"

    def _remove_record(self, domain: str, id_field: str, raw_id, label: str) -> None:
        target = self._lookup(domain, id_field, raw_id, label)
        target_id = str(target.get(id_field))
        container = self._domain(domain)
        seed = container.get("seed")
        if isinstance(seed, dict):
            for key in list(seed.keys()):
                if key == target_id or str(seed[key].get(id_field)) == target_id:
                    del seed[key]
                    return
        new = container.get("new")
        if isinstance(new, list):
            for index, record in enumerate(new):
                if str(record.get(id_field)) == target_id:
                    new.pop(index)
                    return
        if isinstance(new, dict):
            for key in list(new.keys()):
                if key == target_id or str(new[key].get(id_field)) == target_id:
                    del new[key]
                    return

    def _append_record(self, domain: str, record: dict) -> None:
        container = self._domain(domain)
        new = container.setdefault("new", [])
        if isinstance(new, list):
            new.append(record)
        elif isinstance(new, dict):
            new[record.get("event_id") or record.get("customer_id") or record.get("email_id") or record.get("task_id")] = record
        else:
            container["new"] = [record]


    @staticmethod
    def _check_args(tool: str, args: dict, required=(), optional=()) -> None:
        if not isinstance(args, dict):
            raise _ToolError("args must be a JSON object")
        allowed = set(required) | set(optional)
        unexpected = sorted(set(args.keys()) - allowed)
        if unexpected:
            raise _ToolError(
                "unexpected argument(s): " + ", ".join(str(item) for item in unexpected)
            )
        for key in required:
            if key not in args or args[key] is None:
                raise _ToolError(f"missing required argument '{key}'")

    @staticmethod
    def _str_arg(
        args: dict,
        key: str,
        *,
        required: bool = True,
        allow_empty: bool = False,
    ) -> str | None:
        if key not in args or args[key] is None:
            if required:
                raise _ToolError(f"missing required argument '{key}'")
            return None
        value = args[key]
        if not isinstance(value, str):
            raise _ToolError(f"argument '{key}' must be a string")
        if not allow_empty and not value.strip():
            raise _ToolError(f"argument '{key}' must not be empty")
        return value

    @staticmethod
    def _id_arg(args: dict, key: str) -> str:
        if key not in args or args[key] is None:
            raise _ToolError(f"missing required argument '{key}'")
        return _normalize_id(args[key], key)

    @staticmethod
    def _date_arg(
        args: dict, key: str, *, required: bool = False
    ) -> tuple[date | None, str | None]:
        value = Env._str_arg(args, key, required=required, allow_empty=False)
        if value is None:
            return None, None
        parsed = _parse_date(value, key)
        return parsed, parsed.isoformat()

    @staticmethod
    def _datetime_arg(
        args: dict,
        key: str,
        *,
        required: bool = False,
        date_only_end: bool = False,
    ) -> datetime | None:
        value = Env._str_arg(args, key, required=required, allow_empty=False)
        if value is None:
            return None
        return _parse_datetime(value, key, date_only_end=date_only_end)

    @staticmethod
    def _email_arg(
        args: dict,
        key: str,
        *,
        required: bool = True,
        allow_empty: bool = False,
    ) -> str | None:
        value = Env._str_arg(args, key, required=required, allow_empty=allow_empty)
        if value is None:
            return None
        if not value.strip() and allow_empty:
            return ""
        address = _email_address(value)
        if not address or not _is_valid_email(address):
            raise _ToolError(f"invalid email address for '{key}': '{value}'")
        return address


    def call(self, tool: str, args: dict) -> dict:
        safe_args = None
        try:
            safe_args = self._json_safe(args)
            if not isinstance(tool, str) or tool not in _TOOL_HANDLERS:
                raise _ToolError(f"unknown tool '{tool}'")
            if not isinstance(args, dict):
                raise _ToolError("args must be a JSON object")
            if self._state is None:
                raise _ToolError("no task loaded; call reset(task_id) first")
            handler = _TOOL_HANDLERS[tool]
            result = handler(self, args)
            return {
                "tool": tool,
                "args": safe_args,
                "ok": True,
                "result": result,
                "error": None,
            }
        except _ToolError as exc:
            return {
                "tool": tool,
                "args": safe_args,
                "ok": False,
                "result": None,
                "error": str(exc),
            }
        except Exception as exc:
            return {
                "tool": tool,
                "args": safe_args,
                "ok": False,
                "result": None,
                "error": f"internal error: {exc}",
            }

    @staticmethod
    def _json_safe(value):
        try:
            json.dumps(value)
            return copy.deepcopy(value)
        except Exception:
            try:
                return repr(value)
            except Exception:
                return "<unserialisable>"


    def _analytics_rows_for_range(self, args: dict):
        _, start_text = self._date_arg(args, "time_min", required=False)
        _, end_text = self._date_arg(args, "time_max", required=False)
        start = date.fromisoformat(start_text) if start_text else _ANALYTICS_MIN_DATE
        end = date.fromisoformat(end_text) if end_text else _ANALYTICS_MAX_DATE
        if start > end:
            return []
        start = max(start, _ANALYTICS_MIN_DATE)
        end = min(end, _ANALYTICS_MAX_DATE)
        if start > end:
            return []
        return [
            (start + timedelta(days=offset)).isoformat()
            for offset in range((end - start).days + 1)
        ]

    def _analytics_total_visits_count(self, args: dict):
        self._check_args("analytics.total_visits_count", args, optional=("time_min", "time_max"))
        _, _, by_date = _build_analytics()
        result = {}
        for day in self._analytics_rows_for_range(args):
            result[day] = len(by_date.get(day, []))
        return result

    def _analytics_engaged_users_count(self, args: dict):
        self._check_args("analytics.engaged_users_count", args, optional=("time_min", "time_max"))
        _, _, by_date = _build_analytics()
        result = {}
        for day in self._analytics_rows_for_range(args):
            count = 0
            for row in by_date.get(day, []):
                if str(row.get("user_engaged", "")).strip().lower() in ("true", "1", "yes"):
                    count += 1
            result[day] = count
        return result

    def _analytics_get_average_session_duration(self, args: dict):
        self._check_args(
            "analytics.get_average_session_duration", args, optional=("time_min", "time_max")
        )
        _, _, by_date = _build_analytics()
        result = {}
        for day in self._analytics_rows_for_range(args):
            rows = by_date.get(day, [])
            if not rows:
                result[day] = 0.0
                continue
            total = 0.0
            for row in rows:
                try:
                    total += float(row.get("session_duration_seconds", 0))
                except (TypeError, ValueError):
                    continue
            result[day] = round(total / len(rows), 2)
        return result

    def _analytics_traffic_source_count(self, args: dict):
        self._check_args(
            "analytics.traffic_source_count",
            args,
            required=("traffic_source",),
            optional=("time_min", "time_max"),
        )
        source_raw = self._str_arg(args, "traffic_source")
        source = _canonical_choice(source_raw, TRAFFIC_SOURCES, "traffic_source")
        _, _, by_date = _build_analytics()
        result = {}
        for day in self._analytics_rows_for_range(args):
            result[day] = sum(
                1 for row in by_date.get(day, []) if row.get("traffic_source") == source
            )
        return result

    def _analytics_get_visitor_information_by_id(self, args: dict):
        self._check_args(
            "analytics.get_visitor_information_by_id",
            args,
            required=("visitor_id",),
        )
        raw = self._id_arg(args, "visitor_id")
        if raw.isdigit() and len(raw) < 3:
            raw = raw.zfill(3)
        _, by_id, _ = _build_analytics()
        row = by_id.get(raw)
        if row is None:
            raise _ToolError(f"visitor '{raw}' not found")
        return dict(row)

    def _analytics_create_plot(self, args: dict):
        self._check_args(
            "analytics.create_plot",
            args,
            required=("value_to_plot",),
            optional=("time_min", "time_max", "plot_type"),
        )
        value_raw = self._str_arg(args, "value_to_plot")
        value = _norm_key(value_raw).replace(" ", "_")
        if value not in PLOT_VALUE_FIELDS:
            raise _ToolError(f"invalid value_to_plot '{value_raw}'")
        _, start_text = self._date_arg(args, "time_min", required=False)
        _, end_text = self._date_arg(args, "time_max", required=False)
        if start_text is None:
            start_text = _ANALYTICS_MIN_DATE.isoformat()
        if end_text is None:
            end_text = _ANALYTICS_MAX_DATE.isoformat()
        plot_type_raw = self._str_arg(args, "plot_type", required=False)
        plot_type = None
        if plot_type_raw is not None:
            plot_type = _norm_key(plot_type_raw)
            if plot_type not in PLOT_TYPES:
                raise _ToolError(f"invalid plot_type '{plot_type_raw}'")
        parts = [start_text, end_text, value]
        if plot_type:
            parts.append(plot_type)
        file_path = "plots/" + "_".join(parts) + ".png"
        paths = self._domain("plots_data").setdefault("file_paths", [])
        if file_path not in paths:
            paths.append(file_path)
        return file_path


    def _directory_find_email_address(self, args: dict):
        self._check_args(
            "company_directory.find_email_address",
            args,
            required=("name",),
        )
        query = self._str_arg(args, "name")
        tokens = _tokenize_query(query)
        if not tokens:
            return []
        matches = []
        for name, email in DIRECTORY:
            haystack = _normalize_search_text(f"{name} {email}")
            if all(token in haystack for token in tokens):
                matches.append(email)
        return sorted(matches)


    def _calendar_create_event(self, args: dict):
        self._check_args(
            "calendar.create_event",
            args,
            required=("event_name", "event_start", "duration"),
            optional=("participant_email",),
        )
        event_name = self._str_arg(args, "event_name")
        participant = self._email_arg(
            args, "participant_email", required=False, allow_empty=True
        )
        start_raw = self._str_arg(args, "event_start")
        start = _parse_datetime(start_raw, "event_start")
        duration = _parse_duration(args.get("duration"), "duration")
        event_id = self._next_id("calendar_events")
        record = {
            "event_id": event_id,
            "event_name": event_name,
            "participant_email": participant,
            "event_start": _format_datetime(start),
            "duration": duration,
        }
        self._append_record("calendar_events", record)
        return event_id

    def _calendar_delete_event(self, args: dict):
        self._check_args("calendar.delete_event", args, required=("event_id",))
        event_id = self._id_arg(args, "event_id")
        self._remove_record("calendar_events", "event_id", event_id, "event")
        return "Event deleted successfully."

    def _calendar_get_event_information_by_id(self, args: dict):
        self._check_args(
            "calendar.get_event_information_by_id",
            args,
            required=("event_id",),
            optional=("field",),
        )
        event_id = self._id_arg(args, "event_id")
        field = self._str_arg(args, "field", required=False)
        record = self._lookup("calendar_events", "event_id", event_id, "event")
        if field is not None:
            if field not in CALENDAR_FIELDS:
                raise _ToolError(f"invalid field '{field}'")
            return {field: record.get(field)}
        return self._public_record("calendar_events", record)

    def _calendar_search_events(self, args: dict):
        self._check_args(
            "calendar.search_events",
            args,
            optional=("query", "time_min", "time_max"),
        )
        query = self._str_arg(args, "query", required=False, allow_empty=True) or ""
        time_min = self._datetime_arg(args, "time_min", required=False)
        time_max = self._datetime_arg(
            args, "time_max", required=False, date_only_end=True
        )
        tokens = _tokenize_query(query)

        matches = []
        for record in self._all_records("calendar_events"):
            combined = _normalize_search_text(
                f"{record.get('event_name') or ''} {record.get('participant_email') or ''}"
            )
            if tokens and not all(token in combined for token in tokens):
                continue
            try:
                start = _parse_datetime(str(record.get("event_start", "")), "event_start")
            except _ToolError:
                continue
            try:
                minutes = float(record.get("duration") or 0)
            except (TypeError, ValueError):
                minutes = 0.0
            end = start + timedelta(minutes=minutes)
            if time_min is not None and end < time_min:
                continue
            if time_max is not None and start > time_max:
                continue
            matches.append((start, str(record.get("event_id", "")), record))

        matches.sort(key=lambda item: (item[0], item[1]))
        return [
            self._public_record("calendar_events", record)
            for _, _, record in matches[:5]
        ]

    def _calendar_update_event(self, args: dict):
        self._check_args(
            "calendar.update_event",
            args,
            required=("event_id", "field", "new_value"),
        )
        event_id = self._id_arg(args, "event_id")
        field = self._str_arg(args, "field")
        if field not in ("event_name", "participant_email", "event_start", "duration"):
            raise _ToolError(f"invalid field '{field}'")
        record = self._lookup("calendar_events", "event_id", event_id, "event")
        if field == "event_name":
            new_value = self._str_arg(args, "new_value")
        elif field == "participant_email":
            new_value = self._email_arg(args, "new_value")
        elif field == "event_start":
            raw = self._str_arg(args, "new_value")
            new_value = _format_datetime(_parse_datetime(raw, "new_value"))
        else:
            new_value = _parse_duration(args.get("new_value"), "new_value")
        record[field] = new_value
        return "Event updated successfully."


    def _crm_add_customer(self, args: dict):
        self._check_args(
            "customer_relationship_manager.add_customer",
            args,
            required=("customer_name", "assigned_to_email", "status"),
            optional=(
                "customer_email",
                "customer_phone",
                "last_contact_date",
                "product_interest",
                "notes",
                "follow_up_by",
            ),
        )
        customer_name = self._str_arg(args, "customer_name")
        assigned_to = self._email_arg(args, "assigned_to_email")
        status = _canonical_choice(
            self._str_arg(args, "status"), CRM_STATUSES, "status"
        )
        customer_email = self._email_arg(
            args, "customer_email", required=False, allow_empty=True
        )
        customer_phone = self._str_arg(
            args, "customer_phone", required=False, allow_empty=True
        )
        last_contact, last_contact_text = self._date_arg(
            args, "last_contact_date", required=False
        )
        product_interest = None
        if args.get("product_interest") is not None:
            product_interest = _canonical_choice(
                self._str_arg(args, "product_interest"),
                PRODUCT_INTERESTS,
                "product_interest",
            )
        notes = self._str_arg(args, "notes", required=False, allow_empty=True)
        follow_up, follow_up_text = self._date_arg(
            args, "follow_up_by", required=False
        )
        customer_id = self._next_id("crm_data")
        record = {
            "customer_id": customer_id,
            "assigned_to_email": assigned_to,
            "customer_name": customer_name,
            "customer_email": customer_email,
            "customer_phone": customer_phone,
            "last_contact_date": last_contact_text,
            "product_interest": product_interest,
            "status": status,
            "follow_up_by": follow_up_text,
            "notes": notes,
        }
        self._append_record("crm_data", record)
        return customer_id

    def _crm_delete_customer(self, args: dict):
        self._check_args(
            "customer_relationship_manager.delete_customer",
            args,
            required=("customer_id",),
        )
        customer_id = self._id_arg(args, "customer_id")
        self._remove_record("crm_data", "customer_id", customer_id, "customer")
        return "Customer deleted successfully."

    def _crm_search_customers(self, args: dict):
        self._check_args(
            "customer_relationship_manager.search_customers",
            args,
            optional=(
                "customer_name",
                "customer_email",
                "product_interest",
                "status",
                "assigned_to_email",
                "last_contact_date_min",
                "last_contact_date_max",
                "follow_up_by_min",
                "follow_up_by_max",
            ),
        )
        name_tokens = _tokenize_query(
            self._str_arg(args, "customer_name", required=False, allow_empty=True) or ""
        )
        customer_email = self._str_arg(
            args, "customer_email", required=False, allow_empty=True
        )
        customer_email_norm = customer_email.strip().casefold() if customer_email else None
        product_interest = None
        if args.get("product_interest") is not None:
            product_interest = _canonical_choice(
                self._str_arg(args, "product_interest"),
                PRODUCT_INTERESTS,
                "product_interest",
            )
        status = None
        if args.get("status") is not None:
            status = _canonical_choice(self._str_arg(args, "status"), CRM_STATUSES, "status")
        assigned = None
        if args.get("assigned_to_email") is not None:
            assigned = _email_address(self._str_arg(args, "assigned_to_email"))
            if not assigned:
                raise _ToolError("invalid email address for 'assigned_to_email'")
        _, min_last_text = self._date_arg(args, "last_contact_date_min", required=False)
        _, max_last_text = self._date_arg(args, "last_contact_date_max", required=False)
        _, min_follow_text = self._date_arg(args, "follow_up_by_min", required=False)
        _, max_follow_text = self._date_arg(args, "follow_up_by_max", required=False)

        matches = []
        for record in self._all_records("crm_data"):
            if name_tokens:
                haystack = _normalize_search_text(record.get("customer_name") or "")
                if not all(token in haystack for token in name_tokens):
                    continue
            if customer_email_norm is not None:
                haystack = str(record.get("customer_email") or "").casefold()
                if customer_email_norm not in haystack:
                    continue
            if product_interest is not None:
                value = record.get("product_interest")
                try:
                    if value is None or _canonical_choice(value, PRODUCT_INTERESTS, "product_interest") != product_interest:
                        continue
                except _ToolError:
                    continue
            if status is not None:
                value = record.get("status")
                try:
                    if value is None or _canonical_choice(value, CRM_STATUSES, "status") != status:
                        continue
                except _ToolError:
                    continue
            if assigned is not None:
                rec_email = _email_address(str(record.get("assigned_to_email") or ""))
                if rec_email.casefold() != assigned.casefold():
                    continue
            last_text = str(record.get("last_contact_date") or "")
            if min_last_text is not None and (not last_text or last_text[:10] < min_last_text):
                continue
            if max_last_text is not None and (not last_text or last_text[:10] > max_last_text):
                continue
            follow_text = str(record.get("follow_up_by") or "")
            if min_follow_text is not None and (not follow_text or follow_text[:10] < min_follow_text):
                continue
            if max_follow_text is not None and (not follow_text or follow_text[:10] > max_follow_text):
                continue
            matches.append(record)

        matches.sort(key=lambda record: str(record.get("customer_id", "")))
        return [self._public_record("crm_data", record) for record in matches[:5]]

    def _crm_update_customer(self, args: dict):
        self._check_args(
            "customer_relationship_manager.update_customer",
            args,
            required=("customer_id", "field", "new_value"),
        )
        customer_id = self._id_arg(args, "customer_id")
        field = self._str_arg(args, "field")
        allowed = {
            "customer_name",
            "assigned_to_email",
            "customer_email",
            "customer_phone",
            "last_contact_date",
            "product_interest",
            "status",
            "notes",
            "follow_up_by",
        }
        if field not in allowed:
            raise _ToolError(f"invalid field '{field}'")
        record = self._lookup("crm_data", "customer_id", customer_id, "customer")
        if field == "customer_name":
            new_value = self._str_arg(args, "new_value")
        elif field in ("assigned_to_email", "customer_email"):
            new_value = self._email_arg(args, "new_value")
        elif field == "customer_phone":
            new_value = self._str_arg(args, "new_value", allow_empty=True)
        elif field in ("last_contact_date", "follow_up_by"):
            raw = self._str_arg(args, "new_value")
            new_value = _parse_date(raw, "new_value").isoformat()
        elif field == "product_interest":
            new_value = _canonical_choice(
                self._str_arg(args, "new_value"), PRODUCT_INTERESTS, "product_interest"
            )
        elif field == "status":
            new_value = _canonical_choice(
                self._str_arg(args, "new_value"), CRM_STATUSES, "status"
            )
        else:
            new_value = self._str_arg(args, "new_value", allow_empty=True)
        record[field] = new_value
        return "Customer updated successfully."


    def _delete_email_record(self, email_id: str) -> None:
        self._remove_record("emails", "email_id", email_id, "email")

    def _new_outbox_email(
        self, recipient: str, subject: str, body: str
    ) -> tuple[str, dict]:
        email_id = self._next_id("emails")
        record = {
            "email_id": email_id,
            "inbox/outbox": "outbox",
            "sender/recipient": recipient,
            "subject": subject,
            "sent_datetime": _format_datetime(DEFAULT_NOW),
            "body": body,
        }
        self._append_record("emails", record)
        return email_id, record

    def _email_send_email(self, args: dict):
        self._check_args(
            "email.send_email",
            args,
            required=("recipient", "subject", "body"),
        )
        recipient = self._email_arg(args, "recipient")
        subject = self._str_arg(args, "subject", allow_empty=True)
        body = self._str_arg(args, "body", allow_empty=True)
        self._new_outbox_email(recipient, subject, body)
        return "Email sent successfully."

    def _email_reply_email(self, args: dict):
        self._check_args("email.reply_email", args, required=("email_id", "body"))
        email_id = self._id_arg(args, "email_id")
        body = self._str_arg(args, "body", allow_empty=True)
        original = self._lookup("emails", "email_id", email_id, "email")
        recipient = str(original.get("sender/recipient") or "")
        original_subject = str(original.get("subject") or "")
        if re.match(r"^\s*re\s*:", original_subject, flags=re.IGNORECASE):
            subject = original_subject
        else:
            subject = f"Re: {original_subject}"
        self._new_outbox_email(recipient, subject, body)
        return "Email replied successfully."

    def _email_forward_email(self, args: dict):
        self._check_args(
            "email.forward_email", args, required=("email_id", "recipient")
        )
        email_id = self._id_arg(args, "email_id")
        recipient = self._email_arg(args, "recipient")
        original = self._lookup("emails", "email_id", email_id, "email")
        original_subject = str(original.get("subject") or "")
        if re.match(r"^\s*(fwd?|fw)\s*:", original_subject, flags=re.IGNORECASE):
            subject = original_subject
        else:
            subject = f"Fwd: {original_subject}"
        body = str(original.get("body") or "")
        self._new_outbox_email(recipient, subject, body)
        return "Email forwarded successfully."

    def _email_delete_email(self, args: dict):
        self._check_args("email.delete_email", args, required=("email_id",))
        email_id = self._id_arg(args, "email_id")
        self._delete_email_record(email_id)
        return "Email deleted successfully."

    def _email_get_email_information_by_id(self, args: dict):
        self._check_args(
            "email.get_email_information_by_id",
            args,
            required=("email_id",),
            optional=("field",),
        )
        email_id = self._id_arg(args, "email_id")
        field = self._str_arg(args, "field", required=False)
        record = self._lookup("emails", "email_id", email_id, "email")
        if field is not None:
            mapping = {
                "email_id": "email_id",
                "sender": "sender/recipient",
                "sender/recipient": "sender/recipient",
                "subject": "subject",
                "sent_date": "sent_datetime",
                "sent_datetime": "sent_datetime",
                "body": "body",
                "inbox/outbox": "inbox/outbox",
            }
            if field not in mapping:
                raise _ToolError(f"invalid field '{field}'")
            return {field: record.get(mapping[field])}
        return self._public_record("emails", record)

    def _email_search_emails(self, args: dict):
        self._check_args(
            "email.search_emails", args, optional=("query", "date_min", "date_max")
        )
        query = self._str_arg(args, "query", required=False, allow_empty=True) or ""
        tokens = _tokenize_query(query)
        min_date, _ = self._date_arg(args, "date_min", required=False)
        max_date, _ = self._date_arg(args, "date_max", required=False)

        matches = []
        for record in self._all_records("emails"):
            haystack = _normalize_search_text(
                f"{record.get('subject', '')} {record.get('body', '')} "
                f"{record.get('sender/recipient', '')}"
            )
            if tokens and not all(token in haystack for token in tokens):
                continue
            sent_raw = str(record.get("sent_datetime") or "")
            try:
                sent_dt = _parse_datetime(sent_raw, "sent_datetime")
            except _ToolError:
                if min_date is not None or max_date is not None:
                    continue
                sent_dt = datetime.min
            sent_day = sent_dt.date()
            if min_date is not None and sent_day < min_date:
                continue
            if max_date is not None and sent_day > max_date:
                continue
            matches.append((sent_dt, str(record.get("email_id", "")), record))

        matches.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return [
            self._public_record("emails", record) for _, _, record in matches[:5]
        ]


    def _project_create_task(self, args: dict):
        self._check_args(
            "project_management.create_task",
            args,
            required=(
                "task_name",
                "assigned_to_email",
                "list_name",
                "due_date",
                "board",
            ),
        )
        task_name = self._str_arg(args, "task_name")
        assigned_to = self._email_arg(args, "assigned_to_email")
        list_name = _canonical_choice(
            self._str_arg(args, "list_name"), LIST_NAMES, "list_name"
        )
        due_date = _parse_date(self._str_arg(args, "due_date"), "due_date").isoformat()
        board = _canonical_choice(self._str_arg(args, "board"), BOARDS, "board")
        task_id = self._next_id("project_tasks")
        record = {
            "task_id": task_id,
            "task_name": task_name,
            "assigned_to_email": assigned_to,
            "list_name": list_name,
            "due_date": due_date,
            "board": board,
        }
        self._append_record("project_tasks", record)
        return task_id

    def _project_delete_task(self, args: dict):
        self._check_args("project_management.delete_task", args, required=("task_id",))
        task_id = self._id_arg(args, "task_id")
        self._remove_record("project_tasks", "task_id", task_id, "task")
        return "Task deleted successfully."

    def _project_get_task_information_by_id(self, args: dict):
        self._check_args(
            "project_management.get_task_information_by_id",
            args,
            required=("task_id",),
            optional=("field",),
        )
        task_id = self._id_arg(args, "task_id")
        field = self._str_arg(args, "field", required=False)
        record = self._lookup("project_tasks", "task_id", task_id, "task")
        if field is not None:
            if field not in TASK_FIELDS:
                raise _ToolError(f"invalid field '{field}'")
            return {field: record.get(field)}
        return self._public_record("project_tasks", record)

    def _project_search_tasks(self, args: dict):
        self._check_args(
            "project_management.search_tasks",
            args,
            optional=(
                "task_name",
                "assigned_to_email",
                "list_name",
                "due_date",
                "board",
            ),
        )
        name_tokens = _tokenize_query(
            self._str_arg(args, "task_name", required=False, allow_empty=True) or ""
        )
        assigned = None
        if args.get("assigned_to_email") is not None:
            assigned = _email_address(self._str_arg(args, "assigned_to_email"))
            if not assigned:
                raise _ToolError("invalid email address for 'assigned_to_email'")
        list_name = None
        if args.get("list_name") is not None:
            list_name = _canonical_choice(
                self._str_arg(args, "list_name"), LIST_NAMES, "list_name"
            )
        due_date = None
        if args.get("due_date") is not None:
            due_date = _parse_date(self._str_arg(args, "due_date"), "due_date").isoformat()
        board = None
        if args.get("board") is not None:
            board = _canonical_choice(self._str_arg(args, "board"), BOARDS, "board")

        matches = []
        for record in self._all_records("project_tasks"):
            if name_tokens:
                haystack = _normalize_search_text(record.get("task_name") or "")
                if not all(token in haystack for token in name_tokens):
                    continue
            if assigned is not None:
                rec_email = _email_address(str(record.get("assigned_to_email") or ""))
                if rec_email.casefold() != assigned.casefold():
                    continue
            if list_name is not None:
                try:
                    if _canonical_choice(str(record.get("list_name") or ""), LIST_NAMES, "list_name") != list_name:
                        continue
                except _ToolError:
                    continue
            if due_date is not None and str(record.get("due_date") or "")[:10] != due_date:
                continue
            if board is not None:
                try:
                    if _canonical_choice(str(record.get("board") or ""), BOARDS, "board") != board:
                        continue
                except _ToolError:
                    continue
            matches.append(record)

        matches.sort(key=lambda record: str(record.get("task_id", "")))
        return [self._public_record("project_tasks", record) for record in matches[:200]]

    def _project_update_task(self, args: dict):
        self._check_args(
            "project_management.update_task",
            args,
            required=("task_id", "field", "new_value"),
        )
        task_id = self._id_arg(args, "task_id")
        field = self._str_arg(args, "field")
        if field not in ("task_name", "assigned_to_email", "list_name", "due_date", "board"):
            raise _ToolError(f"invalid field '{field}'")
        record = self._lookup("project_tasks", "task_id", task_id, "task")
        if field == "task_name":
            new_value = self._str_arg(args, "new_value")
        elif field == "assigned_to_email":
            new_value = self._email_arg(args, "new_value")
        elif field == "list_name":
            new_value = _canonical_choice(
                self._str_arg(args, "new_value"), LIST_NAMES, "list_name"
            )
        elif field == "due_date":
            new_value = _parse_date(
                self._str_arg(args, "new_value"), "new_value"
            ).isoformat()
        else:
            new_value = _canonical_choice(
                self._str_arg(args, "new_value"), BOARDS, "board"
            )
        record[field] = new_value
        return "Task updated successfully."


_TOOL_HANDLERS = {
    "analytics.create_plot": Env._analytics_create_plot,
    "analytics.engaged_users_count": Env._analytics_engaged_users_count,
    "analytics.get_average_session_duration": Env._analytics_get_average_session_duration,
    "analytics.get_visitor_information_by_id": Env._analytics_get_visitor_information_by_id,
    "analytics.total_visits_count": Env._analytics_total_visits_count,
    "analytics.traffic_source_count": Env._analytics_traffic_source_count,
    "calendar.create_event": Env._calendar_create_event,
    "calendar.delete_event": Env._calendar_delete_event,
    "calendar.get_event_information_by_id": Env._calendar_get_event_information_by_id,
    "calendar.search_events": Env._calendar_search_events,
    "calendar.update_event": Env._calendar_update_event,
    "company_directory.find_email_address": Env._directory_find_email_address,
    "customer_relationship_manager.add_customer": Env._crm_add_customer,
    "customer_relationship_manager.delete_customer": Env._crm_delete_customer,
    "customer_relationship_manager.search_customers": Env._crm_search_customers,
    "customer_relationship_manager.update_customer": Env._crm_update_customer,
    "email.delete_email": Env._email_delete_email,
    "email.forward_email": Env._email_forward_email,
    "email.get_email_information_by_id": Env._email_get_email_information_by_id,
    "email.reply_email": Env._email_reply_email,
    "email.search_emails": Env._email_search_emails,
    "email.send_email": Env._email_send_email,
    "project_management.create_task": Env._project_create_task,
    "project_management.delete_task": Env._project_delete_task,
    "project_management.get_task_information_by_id": Env._project_get_task_information_by_id,
    "project_management.search_tasks": Env._project_search_tasks,
    "project_management.update_task": Env._project_update_task,
}
