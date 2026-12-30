"""End-state verifier for the sixty supplied, fixed-seed workplace tasks.

No filesystem, clock, network, third-party dependencies, or agent-answer checks.
The trace is used only for irreversible sends and original-record identity.
See DECISIONS.md for the fixed analytics assumptions necessitated by hashed data.
"""

from collections import Counter
from dataclasses import dataclass
from difflib import SequenceMatcher
import re


_SCHEMAS = {
    "calendar_events": ("event_id", "event_name", "participant_email", "event_start", "duration"),
    "crm_data": ("customer_id", "assigned_to_email", "customer_name", "customer_email",
                 "customer_phone", "last_contact_date", "product_interest", "status",
                 "follow_up_by", "notes"),
    "emails": ("email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"),
    "project_tasks": ("task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"),
}
_READ_ONLY = ("analytics_data", "directory_emails", "plots_data")
_NOW = {"$type": "Timestamp", "value": "2023-11-30 00:00:00"}
_PEOPLE = {
    "amir": "amir.ali@atlas.com", "anaya": "anaya.patel@atlas.com",
    "carlos": "carlos.rodriguez@atlas.com", "chenwei": "chenwei.zhang@atlas.com",
    "dmitri": "dmitri.ivanov@atlas.com", "fatima": "fatima.khan@atlas.com",
    "jinsoo": "jinsoo.kim@atlas.com", "kofi": "kofi.mensah@atlas.com",
    "leila": "leila.azizi@atlas.com", "lena": "lena.schmidt@atlas.com",
    "luis": "luis.ortiz@atlas.com", "nadia": "nadia.moreau@atlas.com",
    "nia": "nia.johnson@atlas.com", "olga": "olga.petrova@atlas.com",
    "raj": "raj.patel@atlas.com", "sofia": "sofia.santos@atlas.com",
    "yuki": "yuki.tanaka@atlas.com",
}

# These branches cannot be recovered from a SHA256 digest. They are fixed,
# explicit assumptions, never inferred from the agent's analytics reads.
_ANALYTICS_TRUE = {"096": True, "109": True, "120": True, "121": True, "201": True}


def _equal(a, b):
    """JSON equality with types preserved (in particular, True is not 1)."""
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_equal(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_equal(x, y) for x, y in zip(a, b))
    return a == b


@dataclass(frozen=True)
class _Text:
    value: str
    quoted: bool = True

    def matches(self, actual):
        if not isinstance(actual, str):
            return False
        a, b = actual.strip(), self.value.strip()
        return a == b if self.quoted else a.casefold() == b.casefold()


@dataclass(frozen=True)
class _Choice:
    values: tuple

    def matches(self, actual):
        return any(_equal(actual, v) for v in self.values)


@dataclass(frozen=True)
class _Subject:
    value: str
    forward: bool

    def matches(self, actual):
        if not isinstance(actual, str):
            return False
        actual = actual.strip()
        prefixes = r"^(?:(?:fw|fwd):\s*)+" if self.forward else r"^(?:re:\s*)+"
        actual = re.sub(prefixes, "", actual, flags=re.I)
        return actual.casefold() == self.value.strip().casefold()


def _words(text):
    # Normalization is ONLY for detecting extra forwarded material, never for
    # accepting a retyped source body or a different rendering of its breaks.
    return re.findall(r"\w+", re.sub(r"\\+n", " ", text).casefold())


@dataclass(frozen=True)
class _ForwardBody:
    original: str
    other_bodies: tuple

    def matches(self, actual):
        if not isinstance(actual, str) or not self.original or self.original not in actual:
            return False
        before, _, after = actual.partition(self.original)
        cover = before + "\n" + after
        if not cover.strip():
            return True
        # Repeating the source is not a cover note.
        if self.original in cover:
            return False
        cover_words = _words(cover)
        counts = Counter(cover_words)
        for body in self.other_bodies:
            if body and body in cover:
                return False
            words = _words(body)
            if not words or len(cover_words) < .88 * len(words):
                continue
            # Cheap multiset filter avoids expensive fuzzy comparisons for
            # ordinary short cover notes. Ninety percent covers small typos.
            if sum((Counter(words) & counts).values()) < .90 * len(words):
                continue
            matched = sum(b.size for b in SequenceMatcher(
                None, words, cover_words, autojunk=False).get_matching_blocks())
            if matched >= .90 * len(words):
                return False
        return True


def _matches(actual, expected):
    if isinstance(expected, (_Text, _Choice, _Subject, _ForwardBody)):
        return expected.matches(actual)
    return _equal(actual, expected)


def _row_matches(actual, expected):
    return actual.keys() == expected.keys() and all(
        _matches(actual[k], v) for k, v in expected.items())


def _multiset_matches(rows, patterns, subset=False):
    """Bipartite matching; row order and tool-call order never matter."""
    if len(rows) > len(patterns) or (not subset and len(rows) != len(patterns)):
        return False
    edges = [[i for i, p in enumerate(patterns) if _row_matches(r, p)] for r in rows]
    assigned = {}

    def place(row, seen):
        for p in edges[row]:
            if p not in seen:
                seen.add(p)
                if p not in assigned or place(assigned[p], seen):
                    assigned[p] = row
                    return True
        return False

    return all(place(i, set()) for i in range(len(rows)))


class _Plan:
    def __init__(self):
        self.deleted = {t: set() for t in _SCHEMAS}
        self.updated = {t: {} for t in _SCHEMAS}
        self.added = {t: [] for t in _SCHEMAS}

    def delete(self, table, *ids):
        self.deleted[table].update(ids)

    def update(self, table, ids, field, value):
        for row_id in ids:
            self.updated[table].setdefault(row_id, {})[field] = value

    def event(self, who, name, start="2023-12-01 13:00:00", duration="30"):
        self.added["calendar_events"].append({
            "event_name": _Text(name), "participant_email": _Text(_PEOPLE[who], False),
            "event_start": start, "duration": duration,
        })

    def email(self, who, subject, body):
        self.added["emails"].append({
            "inbox/outbox": "outbox", "sender/recipient": _Text(_PEOPLE.get(who, who), False),
            "subject": subject if isinstance(subject, _Subject) else _Text(subject),
            "body": body if isinstance(body, _ForwardBody) else _Text(body),
            "sent_datetime": _NOW,
        })

    def task(self, who, name, due, quoted=True):
        self.added["project_tasks"].append({
            "task_name": _Text(name, quoted), "assigned_to_email": _Text(_PEOPLE[who], False),
            "list_name": "Backlog", "due_date": due, "board": "Front end",
        })


_NO_CHANGE = {
    "calendar/060", "calendar/078", "customer_relationship_manager/042",
    "customer_relationship_manager/063", "customer_relationship_manager/071",
    "customer_relationship_manager/077", "multi_domain/056", "multi_domain/089",
    "project_management/045", "project_management/058",
}
_DELETIONS = {
    "calendar/001": ("calendar_events", ("00000256",)),
    "calendar/030": ("calendar_events", ("00000091",)),
    "calendar/038": ("calendar_events", ("00000121",)),
    "calendar/039": ("calendar_events", ("00000047",)),
    "calendar/071": ("calendar_events", ("00000165", "00000091")),
    "calendar/093": ("calendar_events", ("00000082",)),
    "customer_relationship_manager/019": ("crm_data", ("00000052",)),
    "email/014": ("emails", ("00000066",)),
    "email/017": ("emails", ("00000070", "00000479")),
}
_UPDATES = {
    "calendar/016": ("calendar_events", ("00000185",), "event_name", _Text("feedback discussion", False)),
    "calendar/021": ("calendar_events", ("00000062",), "event_start", "2023-12-04 16:00:00"),
    "customer_relationship_manager/004": ("crm_data", ("00000107",), "status", "Won"),
    "customer_relationship_manager/008": ("crm_data", ("00000027",), "status", "Won"),
    "customer_relationship_manager/009": ("crm_data", ("00000007",), "status", "Lead"),
    "customer_relationship_manager/039": ("crm_data", ("00000193",), "assigned_to_email", _Text(_PEOPLE["sofia"], False)),
    "customer_relationship_manager/047": ("crm_data", ("00000034", "00000110", "00000177"), "assigned_to_email", _Text(_PEOPLE["sofia"], False)),
    "customer_relationship_manager/052": ("crm_data", ("00000027",), "assigned_to_email", _Text(_PEOPLE["raj"], False)),
    "customer_relationship_manager/078": ("crm_data", ("00000058", "00000088", "00000132", "00000195"), "status", "Lost"),
    "project_management/033": ("project_tasks", ("00000035",), "list_name", "Completed"),
    "project_management/034": ("project_tasks", ("00000249", "00000272", "00000280", "00000296"), "list_name", "Completed"),
    "project_management/035": ("project_tasks", ("00000035",), "list_name", "Completed"),
    "project_management/048": ("project_tasks", ("00000137",), "assigned_to_email", _Text(_PEOPLE["yuki"], False)),
    "project_management/054": ("project_tasks", ("00000214", "00000267"), "list_name", "Backlog"),
    "project_management/072": ("project_tasks", ("00000162",), "assigned_to_email", _Text(_PEOPLE["olga"], False)),
    "project_management/073": ("project_tasks", ("00000122",), "assigned_to_email", _Text(_PEOPLE["nia"], False)),
    "project_management/078": ("project_tasks", ("00000066",), "assigned_to_email", _Text(_PEOPLE["kofi"], False)),
}
_FORWARDS = {
    "email/049": ("00000308", ("carlos",)),
    "email/054": ("00000349", ("raj",)),
    "email/056": ("00000415", ("yuki",)),
    "email/068": ("00000429", ("anaya",)),
    "email/069": ("00000206", ("raj",)),
    "email/072": ("00000412", ("dmitri", "yuki")),
}
_REPLIES = {
    "email/037": ("00000001", "Thanks for the update - I will get back to you tomorrow."),
    "email/082": ("00000211", "Got it, thank you!"),
    "email/086": ("00000188", "Got it, thank you!"),
}


def _plan(task_id, pre):
    p = _Plan()
    if task_id in _NO_CHANGE:
        return p
    if task_id in _DELETIONS:
        table, ids = _DELETIONS[task_id]
        p.delete(table, *ids)
    elif task_id in _UPDATES:
        p.update(*_UPDATES[task_id])
    elif task_id in _FORWARDS:
        source_id, recipients = _FORWARDS[task_id]
        source = pre["emails"]["seed"][source_id]
        bodies = tuple({r["body"] for r in pre["emails"]["seed"].values()
                        if r["body"] and r["body"] != source["body"]})
        # Sorting makes iteration deterministic across Python hash seeds.
        body = _ForwardBody(source["body"], tuple(sorted(bodies)))
        for who in recipients:
            p.email(who, _Subject(source["subject"], True), body)
    elif task_id in _REPLIES:
        source_id, body = _REPLIES[task_id]
        source = pre["emails"]["seed"][source_id]
        p.email(source["sender/recipient"], _Subject(source["subject"], False), body)
    elif task_id == "email/028":
        p.email("dmitri", "Update on Product Launch Analysis",
                "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
                "When are you free?\n\nThanks,\n\nSam")
    elif task_id in ("calendar/064", "calendar/069"):
        p.event("amir" if task_id.endswith("064") else "carlos", "catch-up")
    elif task_id == "multi_domain/020":
        p.event("chenwei", "Update on Supply Chain Enhancement Workshop", "2023-12-11 12:00:00", "90")
    elif task_id == "multi_domain/044":
        p.event("yuki", "Catch up with yuki", "2023-12-01 15:30:00")
    elif task_id == "multi_domain/051":
        p.email("fatima", "Catch up soon?",
                "We haven't caught up in a while - can you send some availability over next week?")
    elif task_id == "multi_domain/071":
        p.email("kofi", "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
    elif task_id == "multi_domain/084":
        p.event("olga", "Catch up on overdue tasks")
    elif task_id == "multi_domain/096":
        if _ANALYTICS_TRUE["096"]:
            p.email("jinsoo", "Update on average session duration",
                    "I noticed average session duration was less than 41 - can you update me?")
    elif task_id == "multi_domain/109":
        p.event("nadia", "Discuss engaged users")
    elif task_id in ("multi_domain/120", "multi_domain/121"):
        if _ANALYTICS_TRUE[task_id[-3:]]:
            p.task("nia", "Improve average session duration", _Choice(("2023-12-01", "2023-12-08")))
    elif task_id == "multi_domain/201":
        if _ANALYTICS_TRUE["201"]:
            p.task("kofi", "Improve total visits", _Choice(("2023-12-01", "2023-12-08")))
            p.event("kofi", "Discuss total visits")
        else:
            p.email("kofi", "New leads for you", "total visits looks good, so there are new leads for you")
            p.update("crm_data", ("00000010", "00000013", "00000021", "00000025", "00000051", "00000116"),
                     "assigned_to_email", _Text(_PEOPLE["kofi"], False))
    elif task_id == "project_management/012":
        p.task("jinsoo", "Create wireframe for dashboard", "2023-12-04", False)
    elif task_id == "project_management/019":
        p.task("yuki", "Fix bug in user authentication module", "2023-12-06", False)
    else:
        raise ValueError("Unknown task")
    return p


def _validate_state(state, initial=False):
    if type(state) is not dict or set(state) != set(_SCHEMAS) | set(_READ_ONLY):
        return False
    for table, columns in _SCHEMAS.items():
        data = state[table]
        if type(data) is not dict or set(data) != {"columns", "seed", "new"}:
            return False
        if not _equal(data["columns"], list(columns)):
            return False
        if type(data["seed"]) is not dict or type(data["new"]) is not list:
            return False
        if initial and data["new"]:
            return False
        for row_id, row in data["seed"].items():
            if not isinstance(row_id, str) or not re.fullmatch(r"[0-9]{8}", row_id):
                return False
            if type(row) is not dict or set(row) != set(columns) or row[columns[0]] != row_id:
                return False
        for row in data["new"]:
            if type(row) is not dict or set(row) != set(columns[1:]):
                return False
        for row in list(data["seed"].values()) + data["new"]:
            for field, value in row.items():
                if value is None or type(value) is str:
                    continue
                if table == "emails" and field == "sent_datetime" and type(value) is dict:
                    if set(value) == {"$type", "value"} and value["$type"] == "Timestamp" and type(value["value"]) is str:
                        continue
                return False
    for key in ("analytics_data", "directory_emails"):
        data = state[key]
        if type(data) is not dict or set(data) != {"rows", "sha256"}:
            return False
        if type(data["rows"]) is not int or data["rows"] < 0:
            return False
        if type(data["sha256"]) is not str or not re.fullmatch(r"[0-9a-f]{64}", data["sha256"]):
            return False
    plots = state["plots_data"]
    return (type(plots) is dict and set(plots) == {"columns", "file_paths"}
            and _equal(plots["columns"], ["file_path"])
            and type(plots["file_paths"]) is list
            and all(type(v) is str for v in plots["file_paths"]))


_DELETE_TOOLS = {
    "calendar.delete_event": ("calendar_events", "event_id", "Event deleted successfully."),
    "customer_relationship_manager.delete_customer": ("crm_data", "customer_id", "Customer deleted successfully."),
    "email.delete_email": ("emails", "email_id", "Email deleted successfully."),
    "project_management.delete_task": ("project_tasks", "task_id", "Task deleted successfully."),
}
_SEND_TOOLS = {
    "email.send_email": "Email sent successfully.",
    "email.reply_email": "Email replied successfully.",
    "email.forward_email": "Email forwarded successfully.",
}
_OTHER_TOOLS = {
    "analytics.create_plot", "analytics.engaged_users_count", "analytics.get_average_session_duration",
    "analytics.get_visitor_information_by_id", "analytics.total_visits_count", "analytics.traffic_source_count",
    "calendar.create_event", "calendar.get_event_information_by_id", "calendar.search_events", "calendar.update_event",
    "company_directory.find_email_address", "customer_relationship_manager.add_customer",
    "customer_relationship_manager.search_customers", "customer_relationship_manager.update_customer",
    "email.get_email_information_by_id", "email.search_emails", "project_management.create_task",
    "project_management.get_task_information_by_id", "project_management.search_tasks", "project_management.update_task",
}


def _trace_ok(trace, pre, plan):
    if type(trace) is not list:
        return False
    emails = dict(pre["emails"]["seed"])
    sent_ids = set()
    sends = []
    for call in trace:
        if type(call) is not dict or not {"tool", "args", "ok", "result", "error"} <= call.keys():
            return False
        tool, args, ok, result = call["tool"], call["args"], call["ok"], call["result"]
        if type(tool) is not str or type(args) is not dict or type(ok) is not bool:
            return False
        if not all(type(k) is str for k in args):
            return False
        if not ok:
            continue
        if tool not in _OTHER_TOOLS and tool not in _DELETE_TOOLS and tool not in _SEND_TOOLS:
            return False
        if tool in _DELETE_TOOLS:
            table, id_field, success = _DELETE_TOOLS[tool]
            if not _successful(result, success):
                continue
            row_id = args[id_field]
            if type(row_id) is not str or not re.fullmatch(r"[0-9]{8}", row_id):
                return False
            if row_id in pre[table]["seed"] and row_id not in plan.deleted[table]:
                return False
            if table == "emails":
                if row_id in sent_ids:
                    return False
                emails.pop(row_id, None)
        elif tool in _SEND_TOOLS:
            if not _successful(result, _SEND_TOOLS[tool]):
                continue
            if len(sends) >= len(plan.added["emails"]):
                return False
            if tool == "email.send_email":
                recipient, subject, body = args["recipient"], args["subject"], args["body"]
            else:
                original = emails[args["email_id"]]
                if tool == "email.reply_email":
                    recipient = original["sender/recipient"]
                    subject, body = original["subject"], args["body"]
                else:
                    recipient = args["recipient"]
                    subject, body = "FW: " + original["subject"], original["body"]
            if not all(type(v) is str for v in (recipient, subject, body)):
                return False
            row = {"inbox/outbox": "outbox", "sender/recipient": recipient.lower(),
                   "subject": subject, "body": body, "sent_datetime": _NOW}
            row_id = f"{max((int(i) for i in emails), default=-1) + 1:08d}"
            emails[row_id] = row
            sent_ids.add(row_id)
            sends.append(row)
    return _multiset_matches(sends, plan.added["emails"], subset=True)


def _successful(result, success):
    """A non-raising tool can still return a failure message."""
    if type(result) is str and result.strip().casefold() == success.casefold():
        return True
    if type(result) is str and re.search(
            r"not found|does not exist|no .*found|invalid|error|failed|failure|cannot|can't|must be|unable", result, re.I):
        return False
    # An unknown mutation result is malformed, not evidence of a harmless read.
    raise ValueError("Unrecognized mutation result")


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS exactly when the requested database outcome is satisfied.

    The answer is deliberately ignored. Invalid or unsupported inputs fail
    closed; callers' states and traces are never mutated.
    """
    try:
        if type(task_id) is not str or not _validate_state(pre, True) or not _validate_state(post):
            return "FAIL"
        plan = _plan(task_id, pre)
        if any(not _equal(pre[t], post[t]) for t in _READ_ONLY):
            return "FAIL"
        for table in _SCHEMAS:
            before, after = pre[table]["seed"], post[table]["seed"]
            if not plan.deleted[table] <= before.keys() or not plan.updated[table].keys() <= before.keys():
                return "FAIL"
            if after.keys() != before.keys() - plan.deleted[table]:
                return "FAIL"
            for row_id, row in after.items():
                expected = dict(before[row_id])
                expected.update(plan.updated[table].get(row_id, {}))
                if not _row_matches(row, expected):
                    return "FAIL"
            if not _multiset_matches(post[table]["new"], plan.added[table]):
                return "FAIL"
        return "PASS" if _trace_ok(trace, pre, plan) else "FAIL"
    except Exception:
        return "FAIL"
