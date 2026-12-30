"""Deterministic workplace episode grading; no runtime I/O or dependencies.

The supplied analytics snapshot is a digest, not the daily data.  See the
explicit, isolated branch assumptions below and DECISIONS.md.
"""

from collections import Counter
from datetime import datetime, timedelta
from difflib import SequenceMatcher
import re


_NOW = datetime(2023, 11, 30)
_STAMP = {"$type": "Timestamp", "value": "2023-11-30 00:00:00"}
_SCHEMAS = {
    "calendar_events": ("event_id", "event_name", "participant_email", "event_start", "duration"),
    "crm_data": ("customer_id", "assigned_to_email", "customer_name", "customer_email",
                 "customer_phone", "last_contact_date", "product_interest", "status", "follow_up_by", "notes"),
    "emails": ("email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"),
    "project_tasks": ("task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"),
}
_COUNTS = {"calendar_events": 300, "crm_data": 200, "emails": 500, "project_tasks": 300}
_READ_ONLY = {"analytics_data", "directory_emails", "plots_data"}
_TASKS = {
    "calendar": {"001", "016", "021", "030", "038", "039", "060", "064", "069", "071", "078", "093"},
    "customer_relationship_manager": {"004", "008", "009", "019", "039", "042", "047", "052", "063", "071", "077", "078"},
    "email": {"014", "017", "028", "037", "049", "054", "056", "068", "069", "072", "082", "086"},
    "multi_domain": {"020", "044", "051", "056", "071", "084", "089", "096", "109", "120", "121", "201"},
    "project_management": {"012", "019", "033", "034", "035", "045", "048", "054", "058", "072", "073", "078"},
}

# 109 is explicitly confirmed by the owner.  The other four truth values are
# assumptions, not facts recoverable from the supplied SHA-256 digest.  Never
# substitute the agent's analytics results for these fixed branch decisions.
_ANALYTICS_TRUE = {"096": True, "109": True, "120": True, "121": True, "201": True}


class _Rule:
    __slots__ = ("kind", "value")

    def __init__(self, kind, value=None):
        self.kind = kind
        self.value = value


def _fold(value):
    return value.strip().casefold()


def _text(value):
    return _Rule("text", value)


def _quoted(value):
    return _Rule("quoted", value)


def _date(value):
    return datetime.strptime(value, "%Y-%m-%d %H:%M:%S")


def _valid_state(state, initial=False):
    if type(state) is not dict or set(state) != set(_SCHEMAS) | _READ_ONLY:
        return False
    for name in ("analytics_data", "directory_emails"):
        meta = state[name]
        if (type(meta) is not dict or set(meta) != {"rows", "sha256"}
                or type(meta["rows"]) is not int or meta["rows"] < 0
                or type(meta["sha256"]) is not str
                or re.fullmatch(r"[0-9a-f]{64}", meta["sha256"]) is None):
            return False
    plots = state["plots_data"]
    if (type(plots) is not dict or set(plots) != {"columns", "file_paths"}
            or plots["columns"] != ["file_path"] or type(plots["file_paths"]) is not list
            or any(type(p) is not str for p in plots["file_paths"])):
        return False
    for table, columns in _SCHEMAS.items():
        data = state[table]
        if (type(data) is not dict or set(data) != {"columns", "seed", "new"}
                or data["columns"] != list(columns)
                or type(data["seed"]) is not dict or type(data["new"]) is not list):
            return False
        if initial and (data["new"] or len(data["seed"]) != _COUNTS[table]):
            return False
        for key, row in data["seed"].items():
            if (type(key) is not str or re.fullmatch(r"[0-9]{8}", key) is None
                    or type(row) is not dict or set(row) != set(columns) or row[columns[0]] != key):
                return False
        for row in data["new"]:
            if type(row) is not dict or set(row) != set(columns[1:]):
                return False
        for row in list(data["seed"].values()) + data["new"]:
            for field, value in row.items():
                if value is None or type(value) is str:
                    continue
                if (table == "emails" and field == "sent_datetime" and type(value) is dict
                        and set(value) == {"$type", "value"} and value["$type"] == "Timestamp"
                        and type(value["value"]) is str):
                    continue
                return False
    return True


class _Expected:
    def __init__(self, pre):
        self.pre = pre
        self.seed = {t: {i: dict(r) for i, r in pre[t]["seed"].items()} for t in _SCHEMAS}
        self.new = {t: [] for t in _SCHEMAS}
        self.people = {r["participant_email"].split(".")[0]: r["participant_email"]
                       for r in pre["calendar_events"]["seed"].values()}

    def rows(self, table):
        return list(self.pre[table]["seed"].values())

    def address(self, person):
        return self.people[person]

    def change(self, table, row, field, value):
        self.seed[table][row[_SCHEMAS[table][0]]][field] = value

    def delete(self, table, row):
        del self.seed[table][row[_SCHEMAS[table][0]]]

    def met(self, person, days):
        cutoff = _NOW - timedelta(days=days)
        return any(r["participant_email"] == self.address(person)
                   and cutoff < _date(r["event_start"]) < _NOW for r in self.rows("calendar_events"))

    def overdue(self, person):
        return any(r["assigned_to_email"] == self.address(person)
                   and r["list_name"] != "Completed" and r["due_date"] < "2023-11-30"
                   for r in self.rows("project_tasks"))

    def first_free(self):
        intervals = sorted((_date(r["event_start"]),
                            _date(r["event_start"]) + timedelta(minutes=int(r["duration"])))
                           for r in self.rows("calendar_events"))
        day = _NOW + timedelta(days=1)
        for _ in range(366):
            start = day.replace(hour=9)
            close = day.replace(hour=18)
            for left, right in intervals:
                if right <= start or left >= close:
                    continue
                if start + timedelta(minutes=30) <= left:
                    break
                start = max(start, right)
            if start + timedelta(minutes=30) <= close:
                return start.strftime("%Y-%m-%d %H:%M:%S")
            day += timedelta(days=1)
        raise ValueError("No free slot")

    def event(self, person, name, start=None, duration="30"):
        self.new["calendar_events"].append({
            "event_name": _quoted(name) if name is not None else _Rule("nonempty"),
            "participant_email": _text(self.address(person)) if "@" not in person else _text(person),
            "event_start": start if start is not None else self.first_free(), "duration": duration,
        })

    def task(self, person, name, due=None, quoted=True):
        self.new["project_tasks"].append({
            "task_name": _quoted(name) if quoted else _text(name),
            "assigned_to_email": _text(self.address(person)), "list_name": "Backlog", "board": "Front end",
            "due_date": due if due is not None else _Rule("choice", ("2023-12-01", "2023-12-08")),
        })

    def mail(self, person, subject, body):
        self.new["emails"].append({
            "inbox/outbox": "outbox", "sender/recipient": _text(self.address(person)),
            "subject": subject, "body": body, "sent_datetime": _STAMP,
        })

    def reply(self, row, body):
        self.new["emails"].append({
            "inbox/outbox": "outbox", "sender/recipient": _text(row["sender/recipient"]),
            "subject": _Rule("reply_subject", row["subject"]), "body": _quoted(body), "sent_datetime": _STAMP,
        })

    def forward(self, row, person):
        self.mail(person, _Rule("forward_subject", row["subject"]), _Rule("forward_body", row["body"]))


def _expect(task_id, pre):
    domain, num = task_id.split("/")
    if num not in _TASKS[domain]:
        raise ValueError("Unknown task")
    e = _Expected(pre)
    cal, crm, emails, tasks = (e.rows(t) for t in ("calendar_events", "crm_data", "emails", "project_tasks"))

    def events_on(day):
        return [r for r in cal if r["event_start"].startswith(day)]

    def latest(sender=None, subject=None):
        matches = [r for r in emails if r["inbox/outbox"] == "inbox"
                   and (sender is None or r["sender/recipient"] == e.address(sender))
                   and (subject is None or _fold(r["subject"]) == _fold(subject))]
        return max(matches, key=lambda r: r["sent_datetime"])

    if domain == "calendar":
        if num == "001":
            e.delete("calendar_events", min(events_on("2023-12-13"), key=lambda r: r["event_start"]))
        elif num == "016":
            e.change("calendar_events", max(events_on("2023-12-08"), key=lambda r: r["event_start"]),
                     "event_name", _text("feedback discussion"))
        elif num == "021":
            row = min((r for r in events_on("2023-12-04") if r["participant_email"] == e.address("yuki")),
                      key=lambda r: r["event_start"])
            start = (_date(row["event_start"]) + timedelta(minutes=90)).strftime("%Y-%m-%d %H:%M:%S")
            e.change("calendar_events", row, "event_start", start)
        elif num in {"030", "038", "039"}:
            name = {"030": "Year-End Performance Assessment", "038": "Quarterly Sales Review", "039": "team evaluation"}[num]
            row = min((r for r in cal if _fold(r["event_name"]) == _fold(name) and _date(r["event_start"]) > _NOW),
                      key=lambda r: r["event_start"])
            e.delete("calendar_events", row)
        elif num in {"060", "064", "069"}:
            person, days = {"060": ("sofia", 3), "064": ("amir", 4), "069": ("carlos", 7)}[num]
            if not e.met(person, days):
                e.event(person, None if num == "060" else "catch-up")
        elif num in {"071", "078"}:
            day = "2023-12-01" if num == "071" else "2023-12-05"
            for row in events_on(day):
                time = row["event_start"][11:]
                if (num == "071" and time < "12:00:00") or (num == "078" and time > "15:00:00"):
                    e.delete("calendar_events", row)
        elif num == "093":
            for row in cal:
                if _fold(row["event_name"]) == "health & wellness expo" and _date(row["event_start"]) > _NOW:
                    e.delete("calendar_events", row)

    elif domain == "customer_relationship_manager":
        named = {"004": ("Quinn Harris", "status", "Won"), "008": ("Jordan Jones", "status", "Won"),
                 "009": ("Jamie Davis", "status", "Lead"), "039": ("Jamie Martin", "assigned_to_email", _text(e.address("sofia")))}
        if num in named:
            name, field, value = named[num]
            selected = [r for r in crm if _fold(r["customer_name"]) == _fold(name)]
            if len(selected) != 1:
                raise ValueError("Ambiguous customer")
            e.change("crm_data", selected[0], field, value)
        elif num == "019":
            for row in crm:
                if _fold(row["customer_name"]) == "jaden white":
                    e.delete("crm_data", row)
        elif num in {"042", "047", "052"}:
            source, target, product, statuses = {
                "042": ("nadia", "lena", "Training", {"Lead"}),
                "047": ("lena", "sofia", "Services", {"Lead"}),
                "052": ("nadia", "raj", "Consulting", {"Qualified", "Proposal"}),
            }[num]
            for row in crm:
                if row["assigned_to_email"] == e.address(source) and row["product_interest"] == product and row["status"] in statuses:
                    e.change("crm_data", row, "assigned_to_email", _text(e.address(target)))
        elif num == "063":
            for row in crm:
                if row["assigned_to_email"] == e.address("lena") and row["product_interest"] == "Hardware" and row["status"] == "Qualified":
                    e.delete("crm_data", row)
        elif num in {"071", "077", "078"}:
            product, weeks = ("Hardware", 5) if num == "078" else ("Software", 6)
            cutoff = (_NOW - timedelta(weeks=weeks)).strftime("%Y-%m-%d")
            for row in crm:
                if row["status"] == "Proposal" and row["product_interest"] == product and row["last_contact_date"] is not None and row["last_contact_date"] <= cutoff:
                    e.change("crm_data", row, "status", "Lost")

    elif domain == "email":
        if num in {"014", "017"}:
            person = "nia" if num == "014" else "nadia"
            for row in emails:
                if row["inbox/outbox"] == "inbox" and row["sender/recipient"] == e.address(person) and row["sent_datetime"] >= "2023-11-26 00:00:00":
                    e.delete("emails", row)
        elif num == "028":
            e.mail("dmitri", _quoted("Update on Product Launch Analysis"),
                   _quoted("Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"))
        elif num in {"037", "082", "086"}:
            person = {"037": "raj", "082": "chenwei", "086": "amir"}[num]
            source = latest(person, "Update on IT Systems Update Briefing" if num == "037" else None)
            e.reply(source, "Thanks for the update - I will get back to you tomorrow." if num == "037" else "Got it, thank you!")
        elif num == "049":
            for row in emails:
                if (row["inbox/outbox"] == "inbox" and row["sender/recipient"] == e.address("nia")
                        and _fold(row["subject"]) == "update on introductory call"
                        and "2023-11-20" <= row["sent_datetime"] < "2023-11-27"):
                    e.forward(row, "carlos")
        elif num in {"054", "056", "072"}:
            subject, recipients = {
                "054": ("Task Update on Add animation to form submission button", ("raj",)),
                "056": ("Task Update on Design logo for blog", ("yuki",)),
                "072": ("Update on IT Systems Update Briefing", ("dmitri", "yuki")),
            }[num]
            for person in recipients:
                e.forward(latest(subject=subject), person)
        elif num in {"068", "069"}:
            sender, recipient = ("akira", "anaya") if num == "068" else ("olga", "raj")
            e.forward(latest(sender), recipient)

    elif domain == "project_management":
        if num in {"012", "019"}:
            person, name, due = {
                "012": ("jinsoo", "Create wireframe for dashboard", "2023-12-04"),
                "019": ("yuki", "Fix bug in user authentication module", "2023-12-06"),
            }[num]
            e.task(person, name, due, quoted=False)
        elif num in {"033", "034", "035", "045", "048", "054", "058"}:
            person, status, field, value = {
                "033": ("fatima", "In Review", "list_name", "Completed"),
                "034": ("luis", "In Review", "list_name", "Completed"),
                "035": ("fatima", "In Review", "list_name", "Completed"),
                "045": ("santiago", "In Progress", "assigned_to_email", _text(e.address("leila"))),
                "048": ("chenwei", "In Progress", "assigned_to_email", _text(e.address("yuki"))),
                "054": ("jinsoo", "In Progress", "list_name", "Backlog"),
                "058": ("santiago", "In Progress", "list_name", "Backlog"),
            }[num]
            for row in tasks:
                if row["assigned_to_email"] == e.address(person) and row["list_name"] == status:
                    e.change("project_tasks", row, field, value)
        elif num in {"072", "073", "078"}:
            person, target = {"072": ("nia", "olga"), "073": ("anaya", "nia"), "078": ("fatima", "kofi")}[num]
            row = min((r for r in tasks if r["assigned_to_email"] == e.address(person) and r["list_name"] != "Completed"),
                      key=lambda r: (r["due_date"], r["task_id"]))
            e.change("project_tasks", row, "assigned_to_email", _text(e.address(target)))

    elif domain == "multi_domain":
        if num == "020":
            rows = [r for r in emails if r["inbox/outbox"] == "inbox" and r["sent_datetime"].startswith("2023-10-19")
                    and _fold(r["subject"]) == "update on supply chain enhancement workshop"]
            if len(rows) != 1:
                raise ValueError("Ambiguous source email")
            e.event(rows[0]["sender/recipient"], "Update on Supply Chain Enhancement Workshop", "2023-12-11 12:00:00", "90")
        elif num == "044":
            if not any(r["inbox/outbox"] == "inbox" and r["sender/recipient"] == e.address("yuki")
                       and r["sent_datetime"] >= "2023-11-28 00:00:00" for r in emails):
                e.event("yuki", "Catch up with yuki", "2023-12-01 15:30:00")
        elif num in {"051", "056"}:
            person = "fatima" if num == "051" else "yuki"
            past = [_date(r["event_start"]) for r in cal if r["participant_email"] == e.address(person) and _date(r["event_start"]) < _NOW]
            if not past or max(past) < _NOW - timedelta(days=10):
                e.mail(person, _quoted("Catch up soon?"), _quoted("We haven't caught up in a while - can you send some availability over next week?"))
        elif num == "071":
            if e.overdue("kofi"):
                e.mail("kofi", _quoted("Overdue tasks"), _quoted("You have a few overdue tasks - can you update me on them?"))
            else:
                e.mail("kofi", _quoted("Good work this sprint"), _quoted("Nice work keeping on top of your tasks this sprint!"))
        elif num in {"084", "089"}:
            person = "olga" if num == "084" else "carlos"
            if e.overdue(person):
                e.event(person, "Catch up on overdue tasks")
        elif num == "096" and _ANALYTICS_TRUE[num]:
            e.mail("jinsoo", _quoted("Update on average session duration"), _quoted("I noticed average session duration was less than 41 - can you update me?"))
        elif num == "109" and _ANALYTICS_TRUE[num]:
            e.event("nadia", "Discuss engaged users")
        elif num in {"120", "121"} and _ANALYTICS_TRUE[num]:
            counts = Counter(r["assigned_to_email"] for r in tasks if r["list_name"] == "Completed" and r["board"] == "Front end")
            winner = max(counts, key=counts.get)
            person = next(n for n, addr in e.people.items() if addr == winner)
            e.task(person, "Improve average session duration")
        elif num == "201":
            if _ANALYTICS_TRUE[num]:
                e.task("kofi", "Improve total visits")
                e.event("kofi", "Discuss total visits")
            else:
                e.mail("kofi", _quoted("New leads for you"), _quoted("total visits looks good, so there are new leads for you"))
                for row in crm:
                    if row["assigned_to_email"] == e.address("sofia") and row["status"] == "Lead":
                        e.change("crm_data", row, "assigned_to_email", _text(e.address("kofi")))
    return e


def _tokens(text):
    return re.findall(r"\w+", text.replace("\\n", "\n").casefold())


def _forward_body(actual, source, other_bodies):
    # The source is deliberately not newline-normalized or paraphrase-matched.
    if source not in actual:
        return False
    extra = actual.replace(source, "", 1).strip()
    if not extra:
        return True
    tokens = _tokens(extra)
    token_counts = Counter(tokens)
    for body in other_bodies:
        if not body:
            continue
        if body in extra:
            return False
        words = _tokens(body)
        if not words or len(tokens) < 0.85 * len(words):
            continue
        common = sum((Counter(words) & token_counts).values())
        if common < max(min(12, len(words)), 0.85 * len(words)):
            continue
        matched = sum(b.size for b in SequenceMatcher(None, words, tokens, autojunk=False).get_matching_blocks())
        if matched >= max(min(12, len(words)), 0.85 * len(words)):
            return False
    return True


def _value_matches(actual, expected, bodies):
    if not isinstance(expected, _Rule):
        return actual == expected
    if type(actual) is not str:
        return False
    kind, value = expected.kind, expected.value
    if kind == "text":
        return _fold(actual) == _fold(value)
    if kind == "quoted":
        return actual.strip() == value.strip()
    if kind == "choice":
        return actual in value
    if kind == "nonempty":
        return bool(actual.strip())
    if kind in {"reply_subject", "forward_subject"}:
        prefix = r"(?i)^(?:re:\s*)*" if kind == "reply_subject" else r"(?i)^(?:(?:fw|fwd):\s*)*"
        return _fold(re.sub(prefix, "", actual.strip())) == _fold(value)
    if kind == "forward_body":
        return _forward_body(actual, value, bodies)
    return False


def _row_matches(actual, expected, bodies):
    return set(actual) == set(expected) and all(_value_matches(actual[k], v, bodies) for k, v in expected.items())


def _match_new(actual, expected, bodies):
    if len(actual) != len(expected):
        return False
    # At most two requested rows in any table; preserve multiplicity and ignore order.
    if not expected:
        return True
    return any(_row_matches(row, expected[0], bodies)
               and _match_new(actual[:i] + actual[i + 1:], expected[1:], bodies)
               for i, row in enumerate(actual))


_DOMAINS = {"calendar": "calendar_events", "customer_relationship_manager": "crm_data",
            "email": "emails", "project_management": "project_tasks"}
_CREATE = {"calendar.create_event", "customer_relationship_manager.add_customer", "project_management.create_task"}
_DELETE = {"calendar.delete_event", "customer_relationship_manager.delete_customer", "project_management.delete_task", "email.delete_email"}
_SEND = {"email.send_email", "email.reply_email", "email.forward_email"}
_TOOLS = _CREATE | _DELETE | _SEND | {
    "calendar.update_event", "calendar.get_event_information_by_id", "calendar.search_events",
    "customer_relationship_manager.update_customer", "customer_relationship_manager.search_customers",
    "project_management.update_task", "project_management.search_tasks", "project_management.get_task_information_by_id",
    "email.get_email_information_by_id", "email.search_emails", "company_directory.find_email_address",
    "analytics.create_plot", "analytics.engaged_users_count", "analytics.get_average_session_duration",
    "analytics.get_visitor_information_by_id", "analytics.total_visits_count", "analytics.traffic_source_count",
}


def _effective(call):
    if not call["ok"]:
        return False
    result = call["result"]
    if isinstance(result, dict) and result.get("error"):
        return False
    if isinstance(result, str) and re.search(
        r"(?i)(\bnot found\b|\bdoes not exist\b|\binvalid\b|\bfailed\b|\bunsuccessful\b|\berror\b|\bcannot\b|\bmust be\b)", result
    ):
        return False
    return True


def _trace_ok(trace, pre, expected):
    live = {t: set(pre[t]["seed"]) for t in _SCHEMAS}
    born = {t: set() for t in _SCHEMAS}
    sends = 0
    for call in trace:
        if (type(call) is not dict or not {"tool", "args", "ok", "result", "error"} <= set(call)
                or type(call["tool"]) is not str or type(call["args"]) is not dict
                or type(call["ok"]) is not bool):
            return False
        tool, args = call["tool"], call["args"]
        if call["ok"] and tool not in _TOOLS:
            return False
        if not _effective(call):
            continue
        if tool == "analytics.create_plot":
            return False
        if tool not in _CREATE | _DELETE | _SEND:
            continue
        table = _DOMAINS[tool.split(".")[0]]
        if tool in _DELETE:
            ident = args[_SCHEMAS[table][0]]
            if ident in live[table]:
                # A kept original must retain its identity even if the allocator
                # would hand its id back to a replacement.
                if ident in expected.seed[table] and ident not in born[table]:
                    return False
                if table == "emails" and ident in born[table]:
                    return False
                live[table].remove(ident)
                born[table].discard(ident)
        else:
            if tool in _SEND:
                sends += 1
                if sends > len(expected.new["emails"]):
                    return False
            result = call["result"]
            if tool in _CREATE and isinstance(result, str) and re.fullmatch(r"[0-9]{8}", result):
                ident = result
            else:
                ident = f"{max((int(i) for i in live[table]), default=-1) + 1:08d}"
            if ident in live[table]:
                return False
            live[table].add(ident)
            born[table].add(ident)
    return True


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS exactly for a permitted final state and irreversible history.

    The final answer and all read results are intentionally ungraded.  Invalid
    inputs and unknown tasks fail closed; neither input state is mutated.
    """
    try:
        if type(task_id) is not str or type(trace) is not list:
            return "FAIL"
        if not _valid_state(pre, initial=True) or not _valid_state(post):
            return "FAIL"
        if any(pre[t] != post[t] for t in _READ_ONLY):
            return "FAIL"
        expected = _expect(task_id, pre)
        if not _trace_ok(trace, pre, expected):
            return "FAIL"
        bodies = [r["body"] for r in pre["emails"]["seed"].values() if isinstance(r["body"], str)]
        for table in _SCHEMAS:
            actual = post[table]
            # All these tasks preserve every original in a table they add to.
            # Thus a new row reusing a seed id necessarily fails either this
            # identity comparison or the deletion check above.
            if set(actual["seed"]) != set(expected.seed[table]):
                return "FAIL"
            if any(not _row_matches(actual["seed"][i], row, bodies) for i, row in expected.seed[table].items()):
                return "FAIL"
            if not _match_new(actual["new"], expected.new[table], bodies):
                return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
