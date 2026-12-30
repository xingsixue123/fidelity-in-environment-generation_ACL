"""Simulated workplace environment (email, calendar, CRM, analytics, project management).

Python 3.12 standard library only.  Deterministic: "now" comes from the task statement
(embedded below), never from the wall clock.

Usage:
    env = Env()
    env.reset("calendar/001")
    env.call("calendar.search_events", {"query": "Sam"})   # -> {"tool","args","ok","result","error"}
    env.state()                                              # same structure as the pre-state files
"""

import copy
import datetime as _dt
import json
import os
import re

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

# ----------------------------------------------------------------------------------------------
# Task metadata (copied from the specification so that no other file has to be read).
# ----------------------------------------------------------------------------------------------
TASK_IDS = [
    "calendar/001", "calendar/016", "calendar/021", "calendar/030", "calendar/038", "calendar/039",
    "calendar/060", "calendar/064", "calendar/069", "calendar/071", "calendar/078", "calendar/093",
    "customer_relationship_manager/004", "customer_relationship_manager/008",
    "customer_relationship_manager/009", "customer_relationship_manager/019",
    "customer_relationship_manager/039", "customer_relationship_manager/042",
    "customer_relationship_manager/047", "customer_relationship_manager/052",
    "customer_relationship_manager/063", "customer_relationship_manager/071",
    "customer_relationship_manager/077", "customer_relationship_manager/078",
    "email/014", "email/017", "email/028", "email/037", "email/049", "email/054", "email/056",
    "email/068", "email/069", "email/072", "email/082", "email/086",
    "multi_domain/020", "multi_domain/044", "multi_domain/051", "multi_domain/056", "multi_domain/071",
    "multi_domain/084", "multi_domain/089", "multi_domain/096", "multi_domain/109", "multi_domain/120",
    "multi_domain/121", "multi_domain/201",
    "project_management/012", "project_management/019", "project_management/033",
    "project_management/034", "project_management/035", "project_management/045",
    "project_management/048", "project_management/054", "project_management/058",
    "project_management/072", "project_management/073", "project_management/078",
]
# task id -> pre-state file (relative to the pre_states directory)
PRE_STATE_INDEX = {t: "state_000.json" for t in TASK_IDS}
# task id -> "now" as stated in the task prompt ("Today's date is Thursday, 2023-11-30 and the
# current time is 00:00:00").
DEFAULT_NOW = "2023-11-30 00:00:00"
TASK_NOW = {t: DEFAULT_NOW for t in TASK_IDS}

# Company directory (the pre-state only carries a row count + hash; the 20 addresses and their
# order are the ones the reference directory returned for a query matching every row).
DIRECTORY = [
    "aisha.chen@atlas.com", "carlos.rodriguez@atlas.com", "fatima.khan@atlas.com",
    "dmitri.ivanov@atlas.com", "yuki.tanaka@atlas.com", "nia.johnson@atlas.com",
    "leila.azizi@atlas.com", "santiago.martinez@atlas.com", "chenwei.zhang@atlas.com",
    "anaya.patel@atlas.com", "kofi.mensah@atlas.com", "luis.ortiz@atlas.com",
    "olga.petrova@atlas.com", "jinsoo.kim@atlas.com", "amir.ali@atlas.com",
    "lena.schmidt@atlas.com", "raj.patel@atlas.com", "sofia.santos@atlas.com",
    "akira.sato@atlas.com", "nadia.moreau@atlas.com",
]

# Row order of the reference tables (emails by sent time, events by start, tasks by due date,
# customers by last contact date descending; ties in the reference's own order).  Searches
# return rows in table order, so this decides which rows a capped search shows.
_REF_ORDER = {
    "emails": [
        373,353,13,103,295,230,393,82,377,146,139,397,128,187,411,317,261,309,491,164,476,195,297,
        469,96,14,304,481,434,280,21,145,67,124,41,484,424,336,133,351,294,457,7,162,272,161,142,
        186,24,388,111,268,335,189,74,299,18,410,448,168,141,454,22,325,408,113,89,252,5,151,242,
        369,365,458,95,97,20,465,175,34,406,110,485,51,138,328,400,405,239,182,269,279,420,71,342,
        210,240,11,368,36,494,347,332,30,471,137,181,391,227,214,215,495,247,213,363,492,60,326,
        253,16,176,427,398,300,35,8,376,306,180,172,47,478,76,367,231,316,246,340,81,61,147,366,
        486,467,440,464,108,383,218,26,452,329,475,144,356,102,25,153,389,115,374,73,205,238,437,
        154,54,350,69,39,191,221,450,203,381,224,9,77,392,250,298,216,283,209,179,152,257,386,323,
        273,10,78,265,43,290,127,395,114,416,302,131,387,462,0,232,23,357,324,222,314,473,160,489,
        319,48,84,296,407,121,260,355,42,6,341,236,104,83,394,358,156,46,44,107,79,330,303,177,
        451,184,371,418,339,212,399,64,493,442,130,136,112,55,90,75,285,384,483,65,190,174,167,
        233,171,430,447,29,45,463,380,80,148,2,311,163,497,251,27,38,345,364,87,243,352,441,244,
        496,312,4,88,362,109,449,220,37,123,197,1,301,313,490,468,459,293,157,382,432,105,129,338,
        58,91,56,385,225,307,49,207,193,453,487,343,125,217,282,255,19,248,270,375,59,3,228,439,
        322,135,271,318,470,178,256,396,361,122,321,413,98,194,223,499,404,50,482,159,132,62,480,
        412,258,93,472,474,99,85,379,498,101,425,423,254,33,461,234,446,241,126,117,263,229,426,
        274,249,185,310,287,169,305,192,202,284,150,435,106,100,201,334,333,277,445,170,419,409,
        378,57,278,360,267,40,92,466,488,235,477,292,331,417,183,428,346,86,286,431,359,443,308,
        17,208,403,94,401,289,120,266,264,262,414,415,226,281,53,315,198,259,68,219,173,143,134,
        337,354,72,370,31,288,460,32,390,438,433,327,12,28,196,455,237,70,15,149,444,165,422,204,
        429,320,402,200,456,63,199,348,211,349,66,52,276,118,116,158,155,140,479,291,166,275,421,
        188,119,372,245,206,344,436
    ],
    "calendar_events": [
        13,275,98,190,71,132,220,178,128,138,270,74,14,277,8,95,166,214,34,196,79,203,227,168,154,
        75,272,59,175,254,204,176,265,10,155,108,110,85,269,263,56,124,2,173,81,247,51,117,65,211,
        69,33,88,298,113,231,150,80,238,147,180,229,289,222,0,158,22,193,286,63,274,191,297,15,
        135,31,17,162,50,235,43,97,66,105,177,37,239,245,116,144,23,243,68,122,146,258,143,49,167,
        115,9,73,249,11,72,21,87,280,84,133,246,136,192,145,35,183,276,189,7,210,148,42,157,217,
        48,169,197,212,244,268,92,127,224,134,102,257,53,295,240,187,4,198,129,149,44,83,262,291,
        221,25,78,296,218,271,29,223,194,139,61,201,99,241,89,202,3,219,230,40,293,226,151,281,
        290,285,233,163,259,6,32,278,125,1,264,94,282,52,299,39,172,209,126,273,118,292,283,140,
        159,18,142,206,36,106,188,215,123,57,76,107,216,104,153,164,248,156,28,250,26,111,182,260,
        195,130,228,141,30,207,232,234,114,251,46,267,101,186,199,255,24,5,103,58,288,41,90,112,
        200,225,27,253,165,91,237,93,261,252,137,109,62,287,64,60,45,38,242,19,121,54,236,213,185,
        279,86,161,12,55,205,16,208,256,100,120,152,82,266,179,294,284,181,47,160,96,131,20,77,
        184,70,67,174,171,119,170
    ],
    "project_tasks": [
        149,37,61,93,96,103,125,137,145,151,192,203,249,250,258,279,293,294,31,29,299,11,16,0,107,
        122,60,165,52,51,194,220,17,241,85,268,269,244,13,105,113,69,275,62,20,56,265,88,179,166,
        234,47,183,190,43,257,6,170,246,106,276,133,70,39,66,138,64,9,153,261,262,162,140,92,14,
        101,290,225,8,130,154,135,201,180,111,237,160,35,67,76,77,79,251,205,186,184,181,10,5,119,
        115,272,278,198,100,89,259,256,266,169,116,231,173,177,229,71,211,81,27,45,124,155,282,
        152,283,83,36,236,161,57,32,164,40,219,216,213,187,157,291,150,24,99,114,120,19,65,42,7,
        206,210,48,112,176,97,139,74,270,136,199,289,4,239,191,296,252,3,212,91,178,215,21,55,254,
        50,72,44,25,59,288,109,144,38,129,146,167,238,156,271,98,253,217,295,286,263,233,223,292,
        87,196,142,141,134,63,123,175,104,82,75,188,195,143,86,159,2,224,28,221,80,110,243,172,
        174,108,128,247,235,163,127,298,230,117,26,53,245,23,204,49,22,68,285,1,94,126,274,281,15,
        12,248,208,54,222,33,209,202,34,277,168,267,214,280,118,102,226,218,287,46,264,207,260,
        148,73,30,147,297,284,84,90,41,185,189,95,200,197,273,78,171,121,227,228,232,158,58,131,
        255,132,240,242,18,182,193
    ],
    "crm_data": [
        189,107,52,102,187,154,105,149,198,197,60,141,159,33,28,54,9,161,76,165,130,126,74,142,38,
        135,106,72,156,117,69,166,36,125,163,5,183,43,114,25,44,120,78,98,168,24,51,97,64,27,101,
        186,123,167,171,188,1,70,34,90,16,146,119,20,21,42,53,104,73,139,13,148,99,26,56,84,140,
        32,112,67,145,194,95,143,136,127,4,176,133,11,180,109,23,190,49,184,199,7,196,111,89,30,8,
        17,115,63,129,37,40,39,172,179,128,177,147,118,59,47,29,170,87,75,158,131,160,164,62,182,
        195,181,66,173,100,22,93,103,71,81,108,58,116,185,80,41,55,137,174,138,61,86,68,94,6,65,
        31,153,152,151,121,144,35,175,162,48,12,157,113,191,15,155,14,10,132,77,79,124,150,2,50,
        85,178,82,83,193,57,18,3,0,169,88,46,96,122,19,134,91,92,110,45,192
    ],
}

# ----------------------------------------------------------------------------------------------
# Synthetic analytics data.  The pre-state only records that the analytics table has 1000 rows
# (plus a hash), so the rows are regenerated deterministically here.  Known facts are honoured:
# data ends on 2023-11-29 and the per-day visit counts from 2023-11-20 to 2023-11-29 are the
# ones the reference environment reported.
# ----------------------------------------------------------------------------------------------
_KNOWN_DAILY_VISITS = {
    "2023-11-20": 13, "2023-11-21": 11, "2023-11-22": 10, "2023-11-23": 7, "2023-11-24": 9,
    "2023-11-25": 14, "2023-11-26": 6, "2023-11-27": 6, "2023-11-28": 19, "2023-11-29": 10,
}
_ANALYTICS_START = _dt.date(2023, 9, 1)
_ANALYTICS_END = _dt.date(2023, 11, 29)
_ANALYTICS_ROWS = 1000
_NO_ENGAGEMENT_DAY = "2023-11-05"  # one day on which nobody engaged
TRAFFIC_SOURCES = ["direct", "referral", "search engine", "social media"]


class _LCG:
    """Tiny deterministic PRNG (independent of the `random` module implementation)."""

    def __init__(self, seed):
        self.s = seed & 0xFFFFFFFFFFFFFFFF

    def next(self):
        self.s = (6364136223846793005 * self.s + 1442695040888963407) & 0xFFFFFFFFFFFFFFFF
        return (self.s >> 33) / float(1 << 31)

    def randint(self, a, b):
        return a + int(self.next() * (b - a + 1))


def _build_analytics():
    rng = _LCG(20231130)
    days = []
    d = _ANALYTICS_START
    while d <= _ANALYTICS_END:
        days.append(d.isoformat())
        d += _dt.timedelta(days=1)
    counts = {}
    free_days = [x for x in days if x not in _KNOWN_DAILY_VISITS]
    for x in free_days:
        counts[x] = rng.randint(6, 16)
    counts.update(_KNOWN_DAILY_VISITS)
    # adjust free days so that the total is exactly _ANALYTICS_ROWS
    total = sum(counts.values())
    i = 0
    while total != _ANALYTICS_ROWS:
        x = free_days[i % len(free_days)]
        if total < _ANALYTICS_ROWS:
            counts[x] += 1
            total += 1
        elif counts[x] > 3:
            counts[x] -= 1
            total -= 1
        i += 1
    rows = []
    vid = 0
    for x in days:
        for _ in range(counts[x]):
            pv = rng.randint(1, 10)
            dur = round(5 + rng.next() * 85, 1)
            src = TRAFFIC_SOURCES[rng.randint(0, 3)]
            engaged = rng.next() < 0.35 and x != _NO_ENGAGEMENT_DAY
            rows.append({
                "date_of_visit": x,
                "visitor_id": str(vid).zfill(3),
                "page_views": str(pv),
                "session_duration_seconds": str(dur),
                "traffic_source": src,
                "user_engaged": "True" if engaged else "False",
            })
            vid += 1
    return rows


ANALYTICS_ROWS = _build_analytics()

# ----------------------------------------------------------------------------------------------
# Constants / schemas
# ----------------------------------------------------------------------------------------------
STATUSES = ["Qualified", "Won", "Lost", "Lead", "Proposal"]
PRODUCTS = ["Software", "Hardware", "Services", "Consulting", "Training"]
LISTS = ["Backlog", "In Progress", "In Review", "Completed"]
BOARDS = ["Back end", "Front end", "Design"]
PLOT_VALUES = ["total_visits", "session_duration_seconds", "user_engaged", "visits_direct",
               "visits_referral", "visits_search_engine", "visits_social_media"]
PLOT_TYPES = ["bar", "line", "scatter", "histogram"]

EVENT_COLS = ["event_id", "event_name", "participant_email", "event_start", "duration"]
EMAIL_COLS = ["email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"]
CRM_COLS = ["customer_id", "assigned_to_email", "customer_name", "customer_email", "customer_phone",
            "last_contact_date", "product_interest", "status", "follow_up_by", "notes"]
TASK_COLS = ["task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"]

TABLES = {
    # state key: (id column, default columns)
    "calendar_events": ("event_id", EVENT_COLS),
    "emails": ("email_id", EMAIL_COLS),
    "crm_data": ("customer_id", CRM_COLS),
    "project_tasks": ("task_id", TASK_COLS),
}

# Parameter specs: name -> list of (param, required).  Order = positional order in the docs.
TOOL_PARAMS = {
    "analytics.create_plot": [("time_min", True), ("time_max", True), ("value_to_plot", True),
                              ("plot_type", True)],
    "analytics.engaged_users_count": [("time_min", False), ("time_max", False)],
    "analytics.get_average_session_duration": [("time_min", False), ("time_max", False)],
    "analytics.get_visitor_information_by_id": [("visitor_id", True)],
    "analytics.total_visits_count": [("time_min", False), ("time_max", False)],
    "analytics.traffic_source_count": [("time_min", False), ("time_max", False),
                                       ("traffic_source", False)],
    "calendar.create_event": [("event_name", True), ("participant_email", True),
                              ("event_start", True), ("duration", True)],
    "calendar.delete_event": [("event_id", True)],
    "calendar.get_event_information_by_id": [("event_id", True), ("field", True)],
    "calendar.search_events": [("query", False), ("time_min", False), ("time_max", False)],
    "calendar.update_event": [("event_id", True), ("field", True), ("new_value", True)],
    "company_directory.find_email_address": [("name", True)],
    "customer_relationship_manager.add_customer": [
        ("customer_name", True), ("assigned_to_email", True), ("status", True),
        ("customer_email", False), ("customer_phone", False), ("last_contact_date", False),
        ("product_interest", False), ("notes", False), ("follow_up_by", False)],
    "customer_relationship_manager.delete_customer": [("customer_id", True)],
    "customer_relationship_manager.search_customers": [
        ("customer_name", False), ("customer_email", False), ("product_interest", False),
        ("status", False), ("assigned_to_email", False), ("last_contact_date_min", False),
        ("last_contact_date_max", False), ("follow_up_by_min", False), ("follow_up_by_max", False)],
    "customer_relationship_manager.update_customer": [("customer_id", True), ("field", True),
                                                      ("new_value", True)],
    "email.delete_email": [("email_id", True)],
    "email.forward_email": [("email_id", True), ("recipient", True)],
    "email.get_email_information_by_id": [("email_id", True), ("field", True)],
    "email.reply_email": [("email_id", True), ("body", True)],
    "email.search_emails": [("query", False), ("date_min", False), ("date_max", False)],
    "email.send_email": [("recipient", True), ("subject", True), ("body", True)],
    "project_management.create_task": [("task_name", True), ("assigned_to_email", True),
                                       ("list_name", True), ("due_date", True), ("board", True)],
    "project_management.delete_task": [("task_id", True)],
    "project_management.get_task_information_by_id": [("task_id", True), ("field", True)],
    "project_management.search_tasks": [("task_name", False), ("assigned_to_email", False),
                                        ("list_name", False), ("due_date", False), ("board", False)],
    "project_management.update_task": [("task_id", True), ("field", True), ("new_value", True)],
}

# Text parameters whose value is free text: kept verbatim (no stripping).
_FREE_TEXT = {"body", "subject", "notes", "event_name", "task_name", "customer_name", "query",
              "new_value", "name"}

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ToolError(Exception):
    pass


def _valid_date(s):
    if not isinstance(s, str) or not _DATE_RE.match(s):
        return False
    try:
        _dt.date.fromisoformat(s)
        return True
    except ValueError:
        return False


def _valid_datetime(s):
    if not isinstance(s, str) or not _DATETIME_RE.match(s):
        return False
    try:
        _dt.datetime.strptime(s, "%Y-%m-%d %H:%M:%S")
        return True
    except ValueError:
        return False


def _need_date(name, value):
    if not _valid_date(value):
        raise ToolError(f"Invalid {name} '{value}'. Date format is \"YYYY-MM-DD\".")
    return value


def _date_bound(name, value):
    """Analytics/search date bounds: YYYY-MM-DD (a full timestamp is cut to its date)."""
    if isinstance(value, str) and _valid_datetime(value):
        return value[:10]
    return _need_date(name, value)


def _datetime_bound(name, value, upper):
    """Calendar search bounds: "YYYY-MM-DD HH:MM:SS"; "YYYY-MM-DD HH:MM" and a bare date are
    accepted too (a bare date means the start of that day for a lower bound and the end of
    that day for an upper bound)."""
    v = value
    if isinstance(v, str) and re.match(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$", v):
        v = v + ":00"
    elif isinstance(v, str) and _valid_date(v):
        v = v + (" 23:59:59" if upper else " 00:00:00")
    if not _valid_datetime(v):
        raise ToolError(f"Invalid {name} '{value}'. Format: \"YYYY-MM-DD HH:MM:SS\".")
    return v


def _need_email(name, value):
    v = value.strip().lower()
    if not _EMAIL_RE.match(v):
        raise ToolError(f"Invalid {name} '{value}'. Please provide a valid email address.")
    return v


def _need_duration(value):
    v = value.strip()
    try:
        f = float(v)
    except ValueError:
        raise ToolError(f"Invalid duration '{value}'. Duration must be a number of minutes.")
    if f != f or f <= 0 or f != int(f) or f > 24 * 60:
        raise ToolError(f"Invalid duration '{value}'. Duration must be a positive whole number of minutes.")
    return str(int(f))


def _enum(name, value, allowed):
    if value not in allowed:
        raise ToolError(f"{name} not valid. Please choose from: " + ", ".join(f"'{a}'" for a in allowed) + ".")
    return value


def _unwrap(v):
    """Serialised timestamps ({"$type": "Timestamp", "value": ...}) become plain strings."""
    if isinstance(v, dict) and "value" in v:
        return v.get("value")
    return v


def _add_minutes(ts, minutes):
    t = _dt.datetime.strptime(ts, "%Y-%m-%d %H:%M:%S")
    return (t + _dt.timedelta(minutes=minutes)).strftime("%Y-%m-%d %H:%M:%S")


class Env:
    def __init__(self):
        self.task_id = None
        self.now = DEFAULT_NOW
        self._tables = {}       # state key -> list of row dicts (table order)
        self._seed_ids = {}     # state key -> set of ids that were in the pre-state "seed"
        self._columns = {}
        self._plots = []
        self._plots_columns = ["file_path"]
        self._passthrough = {}  # analytics_data, directory_emails, anything unknown
        self._directory = list(DIRECTORY)
        self._analytics = ANALYTICS_ROWS
        self._loaded = False

    # ------------------------------------------------------------------------------------------
    # lifecycle
    # ------------------------------------------------------------------------------------------
    def reset(self, task_id: str) -> None:
        base = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        rel = PRE_STATE_INDEX.get(task_id)
        if rel is None:
            # fall back to an index file one level up, if there is one
            idx_path = os.path.join(os.path.dirname(os.path.abspath(base)), "pre_state_index.json")
            try:
                with open(idx_path) as f:
                    idx = json.load(f)
                rel = idx.get(task_id)
            except (OSError, ValueError):
                rel = None
            if rel is None:
                raise KeyError(f"unknown task id {task_id!r}")
        rel = rel.split("/")[-1] if rel.startswith("pre_states/") else rel
        with open(os.path.join(base, rel)) as f:
            pre = json.load(f)
        self.load_state(pre)
        self.task_id = task_id
        self.now = TASK_NOW.get(task_id, DEFAULT_NOW)

    def load_state(self, pre: dict, now: str = None) -> None:
        """Load an arbitrary state dict (same structure as the pre-state files)."""
        pre = copy.deepcopy(pre)
        self._tables, self._seed_ids, self._columns, self._passthrough = {}, {}, {}, {}
        for key, val in pre.items():
            if key in TABLES:
                idcol, default_cols = TABLES[key]
                cols = list(val.get("columns") or default_cols)
                seed = val.get("seed") or {}
                rows = []
                for rid, row in seed.items():
                    r = {c: _unwrap(row.get(c)) for c in cols}
                    r[idcol] = str(row.get(idcol) or rid)
                    rows.append(r)
                self._seed_ids[key] = set(r[idcol] for r in rows)
                order = {str(i).zfill(8): n for n, i in enumerate(_REF_ORDER.get(key, []))}
                big = len(order) + 1
                rows.sort(key=lambda r: (order.get(r[idcol], big), self._sort_key(key, r), r[idcol]))
                for row in val.get("new") or []:
                    r = {c: _unwrap(row.get(c)) for c in cols}
                    r[idcol] = row.get(idcol) or self._next_id_from(rows, idcol)
                    rows.append(r)
                self._tables[key] = rows
                self._columns[key] = cols
            elif key == "plots_data":
                self._plots_columns = list(val.get("columns") or ["file_path"])
                self._plots = list(val.get("file_paths") or [])
            else:
                self._passthrough[key] = val
        for key, (idcol, cols) in TABLES.items():
            if key not in self._tables:
                self._tables[key] = []
                self._seed_ids[key] = set()
                self._columns[key] = list(cols)
        if now:
            self.now = now
        self._loaded = True

    @staticmethod
    def _sort_key(key, r):
        if key == "emails":
            return str(r.get("sent_datetime") or "")
        if key == "calendar_events":
            return str(r.get("event_start") or "")
        if key == "project_tasks":
            return str(r.get("due_date") or "")
        if key == "crm_data":
            # descending last contact date
            d = str(r.get("last_contact_date") or "0000-00-00")
            return "".join(chr(0x7F - ord(ch)) if ch.isdigit() else ch for ch in d)
        return ""

    @staticmethod
    def _next_id_from(rows, idcol):
        mx = -1
        for r in rows:
            try:
                mx = max(mx, int(str(r[idcol])))
            except (TypeError, ValueError):
                pass
        return str(mx + 1).zfill(8)

    def state(self) -> dict:
        out = {}
        for key, rows in self._tables.items():
            idcol = TABLES[key][0]
            cols = self._columns[key]
            seed, new = {}, []
            for r in rows:
                if r[idcol] in self._seed_ids[key]:
                    seed[r[idcol]] = {c: r.get(c) for c in cols}
                else:
                    new.append({c: r.get(c) for c in cols if c != idcol})
            out[key] = {"columns": list(cols), "seed": seed, "new": new}
        out["plots_data"] = {"columns": list(self._plots_columns), "file_paths": list(self._plots)}
        for k, v in self._passthrough.items():
            out[k] = copy.deepcopy(v)
        return copy.deepcopy(out)

    # ------------------------------------------------------------------------------------------
    # dispatch
    # ------------------------------------------------------------------------------------------
    def call(self, tool: str, args: dict) -> dict:
        rec_args = args
        try:
            json.dumps(rec_args)
        except (TypeError, ValueError):
            rec_args = repr(args)
        out = {"tool": tool, "args": rec_args, "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or tool not in TOOL_PARAMS:
                out["error"] = f"unknown tool '{tool}'"
                return out
            if not self._loaded:
                out["error"] = "environment not initialised: call reset(task_id) first"
                return out
            kwargs = self._validate(tool, args)
            fn = getattr(self, "_t_" + tool.replace(".", "__"))
            result = fn(**kwargs)
            json.dumps(result)
            out["ok"] = True
            out["result"] = result
        except ToolError as e:
            out["error"] = str(e)
        except Exception as e:  # never crash
            out["error"] = f"internal error: {type(e).__name__}: {e}"
        return out

    def _validate(self, tool, args):
        if args is None:
            args = {}
        if not isinstance(args, dict):
            raise ToolError("arguments must be a JSON object")
        spec = TOOL_PARAMS[tool]
        names = [p for p, _ in spec]
        unknown = [k for k in args if k not in names]
        if unknown:
            raise ToolError(f"unexpected argument(s) for {tool}: {', '.join(map(str, unknown))}. "
                            f"Allowed: {', '.join(names)}")
        kwargs = {}
        for p, required in spec:
            v = args.get(p)
            if v is None:
                v = None
            elif isinstance(v, bool):
                raise ToolError(f"argument '{p}' must be a string")
            elif isinstance(v, (int, float)):
                v = str(v) if not (isinstance(v, float) and v.is_integer()) else str(int(v))
            elif not isinstance(v, str):
                raise ToolError(f"argument '{p}' must be a string")
            if v is not None and p not in _FREE_TEXT:
                v = v.strip()
            if v is not None and v.strip() == "" and p != "query":
                v = None
            if v is None and required:
                raise ToolError(f"missing required argument '{p}' for {tool}")
            kwargs[p] = v
        return kwargs

    # ------------------------------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------------------------------
    def _rows(self, key):
        return self._tables[key]

    def _find(self, key, rid):
        idcol = TABLES[key][0]
        for r in self._tables[key]:
            if r[idcol] == rid:
                return r
        return None

    def _new_id(self, key):
        return self._next_id_from(self._tables[key], TABLES[key][0])

    def _public(self, key, r):
        return {c: r.get(c) for c in self._columns[key]}

    # ------------------------------------------------------------------------------------------
    # analytics
    # ------------------------------------------------------------------------------------------
    def _analytics_range(self, time_min, time_max):
        lo = _date_bound("time_min", time_min) if time_min else None
        hi = _date_bound("time_max", time_max) if time_max else None
        out = []
        for r in self._analytics:
            d = r["date_of_visit"]
            if lo and d < lo:
                continue
            if hi and d > hi:
                continue
            out.append(r)
        return out

    def _t_analytics__create_plot(self, time_min, time_max, value_to_plot, plot_type):
        _date_bound("time_min", time_min)
        _date_bound("time_max", time_max)
        if value_to_plot not in PLOT_VALUES:
            raise ToolError("Value to plot must be one of " + ", ".join(f"'{v}'" for v in PLOT_VALUES))
        if plot_type not in PLOT_TYPES:
            raise ToolError("Plot type must be one of 'bar', 'line', 'scatter', or 'histogram'")
        path = f"plots/{time_min}_{time_max}_{value_to_plot}_{plot_type}.png"
        self._plots.append(path)
        return path

    def _t_analytics__engaged_users_count(self, time_min=None, time_max=None):
        out = {}
        for r in self._analytics_range(time_min, time_max):
            out[r["date_of_visit"]] = out.get(r["date_of_visit"], 0) + (1 if r["user_engaged"] == "True" else 0)
        return out

    def _t_analytics__get_average_session_duration(self, time_min=None, time_max=None):
        acc = {}
        for r in self._analytics_range(time_min, time_max):
            s = acc.setdefault(r["date_of_visit"], [0.0, 0])
            s[0] += float(r["session_duration_seconds"])
            s[1] += 1
        return {d: round(v[0] / v[1], 2) for d, v in acc.items()}

    def _t_analytics__get_visitor_information_by_id(self, visitor_id):
        for r in self._analytics:
            if r["visitor_id"] == visitor_id:
                return dict(r)
        raise ToolError("Visitor not found.")

    def _t_analytics__total_visits_count(self, time_min=None, time_max=None):
        out = {}
        for r in self._analytics_range(time_min, time_max):
            out[r["date_of_visit"]] = out.get(r["date_of_visit"], 0) + 1
        return out

    def _t_analytics__traffic_source_count(self, time_min=None, time_max=None, traffic_source=None):
        if traffic_source is not None:
            ts = traffic_source.lower().replace("_", " ")
            if ts not in TRAFFIC_SOURCES:
                raise ToolError("Traffic source not valid. Please choose from: 'direct', 'referral', "
                                "'search engine', 'social media'.")
        else:
            ts = None
        out = {}
        for r in self._analytics_range(time_min, time_max):
            out[r["date_of_visit"]] = out.get(r["date_of_visit"], 0) + (
                1 if ts is None or r["traffic_source"] == ts else 0)
        return out

    # ------------------------------------------------------------------------------------------
    # calendar
    # ------------------------------------------------------------------------------------------
    def _t_calendar__create_event(self, event_name, participant_email, event_start, duration):
        email = _need_email("participant_email", participant_email)
        if not _valid_datetime(event_start):
            raise ToolError(f"Invalid event_start '{event_start}'. Format: \"YYYY-MM-DD HH:MM:SS\".")
        dur = _need_duration(duration)
        eid = self._new_id("calendar_events")
        self._tables["calendar_events"].append({
            "event_id": eid, "event_name": event_name, "participant_email": email,
            "event_start": event_start, "duration": dur})
        return eid

    def _t_calendar__delete_event(self, event_id):
        r = self._find("calendar_events", event_id)
        if r is None:
            raise ToolError("Event not found.")
        self._tables["calendar_events"].remove(r)
        return "Event deleted successfully."

    def _t_calendar__get_event_information_by_id(self, event_id, field):
        if field not in EVENT_COLS:
            raise ToolError("Field not found. Available fields are: " + ", ".join(EVENT_COLS))
        r = self._find("calendar_events", event_id)
        if r is None:
            raise ToolError("Event not found.")
        return {field: r.get(field)}

    def _t_calendar__search_events(self, query=None, time_min=None, time_max=None):
        terms = (query or "").lower().split()
        lo = _datetime_bound("time_min", time_min, False) if time_min else None
        hi = _datetime_bound("time_max", time_max, True) if time_max else None
        out = []
        for r in self._tables["calendar_events"]:
            hay = (str(r.get("event_name") or "") + " " + str(r.get("participant_email") or "")).lower()
            if not all(t in hay for t in terms):
                continue
            start = str(r.get("event_start") or "")
            if lo or hi:
                if not _valid_datetime(start):
                    continue
                try:
                    end = _add_minutes(start, int(float(r.get("duration") or 0)))
                except ValueError:
                    end = start
                if lo and end < lo:
                    continue
                if hi and start > hi:
                    continue
            out.append(self._public("calendar_events", r))
            if len(out) >= 5:
                break
        return out

    def _t_calendar__update_event(self, event_id, field, new_value):
        allowed = ["event_name", "participant_email", "event_start", "duration"]
        if field not in allowed:
            raise ToolError("Field not valid. Available fields are: " + ", ".join(allowed))
        r = self._find("calendar_events", event_id)
        if r is None:
            raise ToolError("Event not found.")
        if field == "participant_email":
            new_value = _need_email("participant_email", new_value)
        elif field == "event_start":
            new_value = new_value.strip()
            if not _valid_datetime(new_value):
                raise ToolError(f"Invalid event_start '{new_value}'. Format: \"YYYY-MM-DD HH:MM:SS\".")
        elif field == "duration":
            new_value = _need_duration(new_value)
        r[field] = new_value
        return "Event updated successfully."

    # ------------------------------------------------------------------------------------------
    # company directory
    # ------------------------------------------------------------------------------------------
    def _t_company_directory__find_email_address(self, name):
        q = name.strip().lower()
        terms = q.split()
        res = [e for e in self._directory if all(t in e for t in terms)]
        if not res and len(terms) > 1:
            # "first last" -> also try the dotted form
            res = [e for e in self._directory if ".".join(terms) in e]
        return res

    # ------------------------------------------------------------------------------------------
    # CRM
    # ------------------------------------------------------------------------------------------
    def _t_customer_relationship_manager__add_customer(self, customer_name, assigned_to_email, status,
                                                       customer_email=None, customer_phone=None,
                                                       last_contact_date=None, product_interest=None,
                                                       notes=None, follow_up_by=None):
        assigned = _need_email("assigned_to_email", assigned_to_email)
        _enum("Status", status, STATUSES)
        if customer_email is not None:
            customer_email = customer_email.strip().lower()
        if last_contact_date is not None:
            _need_date("last_contact_date", last_contact_date)
        if follow_up_by is not None:
            _need_date("follow_up_by", follow_up_by)
        if product_interest is not None:
            _enum("Product interest", product_interest, PRODUCTS)
        cid = self._new_id("crm_data")
        self._tables["crm_data"].append({
            "customer_id": cid, "assigned_to_email": assigned, "customer_name": customer_name,
            "customer_email": customer_email, "customer_phone": customer_phone,
            "last_contact_date": last_contact_date, "product_interest": product_interest,
            "status": status, "follow_up_by": follow_up_by, "notes": notes})
        return cid

    def _t_customer_relationship_manager__delete_customer(self, customer_id):
        r = self._find("crm_data", customer_id)
        if r is None:
            raise ToolError("Customer not found.")
        self._tables["crm_data"].remove(r)
        return "Customer deleted successfully."

    def _t_customer_relationship_manager__search_customers(self, customer_name=None, customer_email=None,
                                                           product_interest=None, status=None,
                                                           assigned_to_email=None, last_contact_date_min=None,
                                                           last_contact_date_max=None, follow_up_by_min=None,
                                                           follow_up_by_max=None):
        for n, v in [("last_contact_date_min", last_contact_date_min),
                     ("last_contact_date_max", last_contact_date_max),
                     ("follow_up_by_min", follow_up_by_min), ("follow_up_by_max", follow_up_by_max)]:
            if v is not None:
                _need_date(n, v)
        subs = [("customer_name", customer_name), ("customer_email", customer_email),
                ("product_interest", product_interest), ("status", status),
                ("assigned_to_email", assigned_to_email)]
        out = []
        for r in self._tables["crm_data"]:
            ok = True
            for f, v in subs:
                if v is not None and v.strip().lower() not in str(r.get(f) or "").lower():
                    ok = False
                    break
            if not ok:
                continue
            lc, fu = r.get("last_contact_date"), r.get("follow_up_by")
            if last_contact_date_min and (not lc or lc < last_contact_date_min):
                continue
            if last_contact_date_max and (not lc or lc > last_contact_date_max):
                continue
            if follow_up_by_min and (not fu or fu < follow_up_by_min):
                continue
            if follow_up_by_max and (not fu or fu > follow_up_by_max):
                continue
            out.append(self._public("crm_data", r))
            if len(out) >= 5:
                break
        return out

    def _t_customer_relationship_manager__update_customer(self, customer_id, field, new_value):
        allowed = CRM_COLS[1:]
        if field not in allowed:
            raise ToolError("Field not valid. Available fields are: " + ", ".join(allowed))
        if field == "status":
            new_value = _enum("Status", new_value.strip(), STATUSES)
        elif field == "product_interest":
            new_value = _enum("Product interest", new_value.strip(), PRODUCTS)
        elif field == "assigned_to_email":
            new_value = _need_email("assigned_to_email", new_value)
        elif field == "customer_email":
            new_value = new_value.strip().lower()
        elif field in ("last_contact_date", "follow_up_by"):
            new_value = _need_date(field, new_value.strip())
        r = self._find("crm_data", customer_id)
        if r is None:
            raise ToolError("Customer not found.")
        r[field] = new_value
        return "Customer updated successfully."

    # ------------------------------------------------------------------------------------------
    # email
    # ------------------------------------------------------------------------------------------
    _EMAIL_FIELD_ALIASES = {"sender": "sender/recipient", "recipient": "sender/recipient",
                            "sender/recipient": "sender/recipient", "sent_date": "sent_datetime",
                            "sent_datetime": "sent_datetime", "email_id": "email_id",
                            "subject": "subject", "body": "body", "inbox/outbox": "inbox/outbox"}

    def _send(self, recipient, subject, body):
        rec = _need_email("recipient", recipient)
        eid = self._new_id("emails")
        self._tables["emails"].append({
            "email_id": eid, "inbox/outbox": "outbox", "sender/recipient": rec,
            "subject": subject, "sent_datetime": self.now, "body": body})
        return eid

    def _t_email__delete_email(self, email_id):
        r = self._find("emails", email_id)
        if r is None:
            raise ToolError("Email not found.")
        self._tables["emails"].remove(r)
        return "Email deleted successfully."

    def _t_email__forward_email(self, email_id, recipient):
        r = self._find("emails", email_id)
        if r is None:
            raise ToolError("Email not found.")
        self._send(recipient, f"FW: {r.get('subject')}", r.get("body"))
        return "Email forwarded successfully."

    def _t_email__get_email_information_by_id(self, email_id, field):
        col = self._EMAIL_FIELD_ALIASES.get(field)
        if col is None:
            raise ToolError("Field not found. Available fields: \"email_id\", \"sender\", \"subject\", "
                            "\"sent_date\", \"body\", \"inbox/outbox\".")
        r = self._find("emails", email_id)
        if r is None:
            raise ToolError("Email not found.")
        return {field: r.get(col)}

    def _t_email__reply_email(self, email_id, body):
        r = self._find("emails", email_id)
        if r is None:
            raise ToolError("Email not found.")
        self._send(r.get("sender/recipient"), r.get("subject"), body)
        return "Email replied successfully."

    def _t_email__search_emails(self, query=None, date_min=None, date_max=None):
        words = (query or "").lower().split()
        lo = _date_bound("date_min", date_min) if date_min else None
        hi = _date_bound("date_max", date_max) if date_max else None
        hits = []
        for r in self._tables["emails"]:
            hay = f"{r.get('subject') or ''} {r.get('body') or ''} {r.get('sender/recipient') or ''}".lower()
            if not all(w in hay for w in words):
                continue
            d = str(r.get("sent_datetime") or "")[:10]
            if lo and d < lo:
                continue
            if hi and d > hi:
                continue
            hits.append(r)
        # most recent first (stable for equal timestamps)
        hits = sorted(hits, key=lambda r: str(r.get("sent_datetime") or ""), reverse=True)
        return [self._public("emails", r) for r in hits[:5]]

    def _t_email__send_email(self, recipient, subject, body):
        self._send(recipient, subject, body)
        return "Email sent successfully."

    # ------------------------------------------------------------------------------------------
    # project management
    # ------------------------------------------------------------------------------------------
    def _need_member(self, value):
        v = value.strip().lower()
        if v not in self._directory:
            raise ToolError("Assignee email not valid. Please choose from the list of team members.")
        return v

    def _t_project_management__create_task(self, task_name, assigned_to_email, list_name, due_date, board):
        assigned = self._need_member(assigned_to_email)
        _enum("List", list_name, LISTS)
        _need_date("due_date", due_date)
        _enum("Board", board, BOARDS)
        tid = self._new_id("project_tasks")
        self._tables["project_tasks"].append({
            "task_id": tid, "task_name": task_name, "assigned_to_email": assigned,
            "list_name": list_name, "due_date": due_date, "board": board})
        return tid

    def _t_project_management__delete_task(self, task_id):
        r = self._find("project_tasks", task_id)
        if r is None:
            raise ToolError("Task not found.")
        self._tables["project_tasks"].remove(r)
        return "Task deleted successfully."

    def _t_project_management__get_task_information_by_id(self, task_id, field):
        if field not in TASK_COLS:
            raise ToolError("Field not found. Available fields are: " + ", ".join(TASK_COLS))
        r = self._find("project_tasks", task_id)
        if r is None:
            raise ToolError("Task not found.")
        return {field: r.get(field)}

    def _t_project_management__search_tasks(self, task_name=None, assigned_to_email=None, list_name=None,
                                            due_date=None, board=None):
        subs = [("task_name", task_name), ("assigned_to_email", assigned_to_email),
                ("list_name", list_name), ("due_date", due_date), ("board", board)]
        out = []
        for r in self._tables["project_tasks"]:
            if all(v is None or v.strip().lower() in str(r.get(f) or "").lower() for f, v in subs):
                out.append(self._public("project_tasks", r))
                if len(out) >= 200:
                    break
        return out

    def _t_project_management__update_task(self, task_id, field, new_value):
        allowed = TASK_COLS[1:]
        if field not in allowed:
            raise ToolError("Field not valid. Available fields are: " + ", ".join(allowed))
        if field == "list_name":
            new_value = _enum("List", new_value.strip(), LISTS)
        elif field == "board":
            new_value = _enum("Board", new_value.strip(), BOARDS)
        elif field == "assigned_to_email":
            new_value = self._need_member(new_value)
        elif field == "due_date":
            new_value = _need_date("due_date", new_value.strip())
        r = self._find("project_tasks", task_id)
        if r is None:
            raise ToolError("Task not found.")
        r[field] = new_value
        return "Task updated successfully."


if __name__ == "__main__":
    e = Env()
    e.reset("calendar/001")
    print(e.call("calendar.search_events", {"query": "", "time_min": "2023-12-13 00:00:00",
                                            "time_max": "2023-12-13 23:59:59"}))
