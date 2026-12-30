"""Deterministic, state-and-effects verifier for the 60 supplied workplace tasks.

No specification files are loaded at import or verification time.  Selection is
computed from the episode's initial records, not from memorized record IDs.
"""

from collections import Counter
from datetime import datetime, timedelta
import json
import math
import re


NOW = datetime(2023, 11, 30)
CAL, CRM, MAIL, PM = "calendar_events", "crm_data", "emails", "project_tasks"
IDS = {CAL: "event_id", CRM: "customer_id", MAIL: "email_id", PM: "task_id"}
COLS = {
    CAL: ("event_id", "event_name", "participant_email", "event_start", "duration"),
    CRM: ("customer_id", "assigned_to_email", "customer_name", "customer_email",
          "customer_phone", "last_contact_date", "product_interest", "status",
          "follow_up_by", "notes"),
    MAIL: ("email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"),
    PM: ("task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"),
}
PEOPLE = dict(pair.split(":") for pair in (
    "aisha:chen carlos:rodriguez fatima:khan dmitri:ivanov yuki:tanaka "
    "nia:johnson leila:azizi santiago:martinez chenwei:zhang anaya:patel "
    "kofi:mensah luis:ortiz olga:petrova jinsoo:kim amir:ali lena:schmidt "
    "raj:patel sofia:santos akira:sato nadia:moreau"
).split())
ANALYTICS_DIGEST = "05d12c4a7d15a015d4e8e2b1d86231e09669324cb2998bc312dc7233979826eb"
ANALYTICS = {
    "096": ("analytics.get_average_session_duration", "2023-10-17", "lt", 41),
    "109": ("analytics.engaged_users_count", "2023-09-10", "lt", 1),
    "120": ("analytics.get_average_session_duration", "2023-11-27", "gt", 19),
    "121": ("analytics.get_average_session_duration", "2023-10-03", "gt", 41),
    "201": ("analytics.total_visits_count", "2023-09-18", "gt", 3),
}
READ_TOOLS = {
    "analytics.engaged_users_count", "analytics.get_average_session_duration",
    "analytics.get_visitor_information_by_id", "analytics.total_visits_count",
    "analytics.traffic_source_count", "calendar.get_event_information_by_id",
    "calendar.search_events", "company_directory.find_email_address",
    "customer_relationship_manager.search_customers",
    "email.get_email_information_by_id", "email.search_emails",
    "project_management.get_task_information_by_id", "project_management.search_tasks",
}
UPDATE_TOOLS = {
    "calendar.update_event": CAL,
    "customer_relationship_manager.update_customer": CRM,
    "project_management.update_task": PM,
}
DELETE_TOOLS = {
    "calendar.delete_event": CAL,
    "customer_relationship_manager.delete_customer": CRM,
    "email.delete_email": MAIL,
    "project_management.delete_task": PM,
}
CREATE_TOOLS = {"calendar.create_event": CAL, "project_management.create_task": PM}
SEND_TOOLS = {"email.send_email", "email.forward_email", "email.reply_email"}
EMAIL_FIELDS = {"participant_email", "assigned_to_email", "customer_email", "sender/recipient"}
ENUM_FIELDS = {"status", "product_interest", "list_name", "board", "inbox/outbox"}
TEXT_FIELDS = {"event_name", "task_name", "subject", "body"}


def _text(value):
    if not isinstance(value, str):
        raise ValueError("expected text")
    return value.strip()


def _lower(value):
    return _text(value).casefold()


def _address(name):
    return name + "." + PEOPLE[name] + "@atlas.com"


def _timestamp(value):
    if isinstance(value, dict) and set(value) == {"$type", "value"} and value["$type"] == "Timestamp":
        value = value["value"]
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d", value):
        raise ValueError("noncanonical datetime")
    return datetime.strptime(value, "%Y-%m-%d %H:%M:%S")


def _date(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d\d-\d\d", value):
        raise ValueError("noncanonical date")
    return datetime.strptime(value, "%Y-%m-%d")


def _minutes(value):
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise ValueError("bad duration")
    n = float(value)
    if not math.isfinite(n) or n <= 0:
        raise ValueError("bad duration")
    return n


def _equal(field, a, b):
    if a is None or b is None:
        return a is b
    if field in EMAIL_FIELDS or field in ENUM_FIELDS:
        return _lower(a) == _lower(b)
    if field in TEXT_FIELDS:
        return _text(a).replace("\r\n", "\n") == _text(b).replace("\r\n", "\n")
    if field == "duration":
        return _minutes(a) == _minutes(b)
    if field == "sent_datetime":
        return _timestamp(a) == _timestamp(b)
    return a == b


def _same_row(a, b, fields):
    return all(_equal(f, a[f], b[f]) for f in fields)


def _body(value):
    """Normalize source emails' literal backslash-newlines and mail quoting."""
    value = _text(value).replace("\\r\\n", "\n").replace("\\n", "\n").replace("\r\n", "\n")
    return "\n".join(re.sub(r"^\s*(?:>\s?)+", "", line).rstrip() for line in value.splitlines()).strip()


def _forward_body(body, source):
    actual, original = _body(body), _body(source["body"])
    if not original:
        return actual == original
    if actual == original:
        return True
    # A forward must retain the entire original. Only a conventional wrapper
    # may precede it; unrelated quoted messages are not accepted as a wrapper.
    if not actual.endswith(original):
        return False
    prefix = actual[:-len(original)].strip()
    for line in prefix.splitlines():
        line = line.strip()
        if not line:
            continue
        if re.fullmatch(r"[-_\s]*(?:forwarded message|original message|begin forwarded message:)[-_\s]*", line, re.I):
            continue
        if re.fullmatch(r"(?:fyi(?:[,.:! ]+forwarding (?:this|the email))?|forwarding (?:this|the email)(?: for your (?:information|reference))?|(?:here(?:'s| is) (?:the |my )?(?:latest |most recent )?email(?: from \w+)?))[.!:]?", line, re.I):
            continue
        header = re.match(r"^(From|To|Date|Sent|Subject):\s*(.*)$", line, re.I)
        if header:
            key, value = header.groups()
            if key.lower() == "from" and _lower(source["sender/recipient"]) not in value.casefold():
                return False
            if key.lower() == "subject" and _text(source["subject"]) != value.strip():
                return False
            continue
        return False
    return True


def _mail_matches(row, intent):
    if _lower(row["inbox/outbox"]) != "outbox" or not _equal("sender/recipient", row["sender/recipient"], intent["recipient"]):
        return False
    subject = _text(row["subject"])
    if intent["kind"] == "forward":
        source = intent["source"]
        subject = re.sub(r"^(?:fw|fwd):\s*", "", subject, flags=re.I)
        return subject == _text(source["subject"]) and _forward_body(row["body"], source)
    if intent["kind"] == "reply":
        subject = re.sub(r"^re:\s*", "", subject, flags=re.I)
    return subject == _text(intent["subject"]) and _equal("body", row["body"], intent["body"])


def _validate_state(state):
    if not isinstance(state, dict) or not set(IDS).issubset(state):
        raise ValueError("missing tables")
    for table, idfield in IDS.items():
        data = state[table]
        if not isinstance(data, dict) or set(data) != {"columns", "seed", "new"}:
            raise ValueError("bad table")
        if not isinstance(data["columns"], list) or len(data["columns"]) != len(COLS[table]) or set(data["columns"]) != set(COLS[table]):
            raise ValueError("bad columns")
        if not isinstance(data["seed"], dict) or not isinstance(data["new"], list):
            raise ValueError("bad records")
        for rid, row in data["seed"].items():
            if not isinstance(rid, str) or not re.fullmatch(r"\d{8}", rid) or not isinstance(row, dict) or set(row) != set(COLS[table]) or row[idfield] != rid:
                raise ValueError("bad seed identity")
        for row in data["new"]:
            if not isinstance(row, dict) or set(row) != set(COLS[table]) - {idfield}:
                raise ValueError("bad new record")
        for row in list(data["seed"].values()) + data["new"]:
            for field, value in row.items():
                if value is not None and not isinstance(value, (str, int, float, dict)):
                    raise ValueError("bad cell")
                if isinstance(value, dict) and field != "sent_datetime":
                    raise ValueError("bad structured cell")
            if table == CAL:
                _timestamp(row["event_start"])
                _minutes(row["duration"])
            elif table == MAIL:
                _timestamp(row["sent_datetime"])
            elif table == PM:
                _date(row["due_date"])
            elif table == CRM:
                for f in ("last_contact_date", "follow_up_by"):
                    if row[f] not in (None, ""):
                        _date(row[f])
    for key in ("analytics_data", "directory_emails", "plots_data"):
        if not isinstance(state.get(key), dict):
            raise ValueError("missing auxiliary data")
    for key in ("analytics_data", "directory_emails"):
        data = state[key]
        if set(data) != {"rows", "sha256"} or type(data["rows"]) is not int or data["rows"] < 0 or not isinstance(data["sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", data["sha256"]):
            raise ValueError("bad snapshot fingerprint")
    plots = state["plots_data"]
    if set(plots) != {"columns", "file_paths"} or plots["columns"] != ["file_path"] or not isinstance(plots["file_paths"], list) or not all(isinstance(path, str) for path in plots["file_paths"]):
        raise ValueError("bad plot collection")


class _Plan:
    def __init__(self, pre, trace, post):
        self.pre, self.trace, self.post = pre, trace, post
        self.edits = {}
        self.deletes = set()
        self.adds = {t: [] for t in IDS}

    def rows(self, table):
        return list(self.pre[table]["seed"].values())

    def edit(self, table, rows, field, value):
        for row in rows:
            self.edits[table, row[IDS[table]], field] = value

    def delete(self, table, rows):
        self.deletes.update((table, r[IDS[table]]) for r in rows)

    def extreme(self, table, rows, field, latest=False):
        if not rows:
            return []
        best = (max if latest else min)(r[field] for r in rows)
        tied = [r for r in rows if r[field] == best]
        idfield = IDS[table]
        for call in self.trace:
            if call["ok"] and call["tool"] not in READ_TOOLS:
                for row in tied:
                    if call["args"].get(idfield) == row[idfield]:
                        return [row]
        for row in tied:
            if self.post[table]["seed"].get(row[idfield]) != row:
                return [row]
        return [min(tied, key=lambda r: r[idfield])]

    def event(self, name, who, when, duration=30):
        start = _timestamp(when)
        end = start + timedelta(minutes=duration)
        if start < start.replace(hour=9) or end > start.replace(hour=18, minute=0, second=0):
            raise ValueError("outside meeting hours")
        self.adds[CAL].append(dict(event_name=name, participant_email=who, event_start=when, duration=str(duration)))

    def task(self, name, who, due):
        self.adds[PM].append(dict(task_name=name, assigned_to_email=who, list_name="Backlog", due_date=due, board="Front end"))

    def send(self, who, subject, body):
        self.adds[MAIL].append(dict(kind="send", recipient=who, subject=subject, body=body))

    def forward(self, source, who):
        self.adds[MAIL].append(dict(kind="forward", recipient=who, source=source))

    def reply(self, source, body):
        self.adds[MAIL].append(dict(kind="reply", recipient=source["sender/recipient"], subject=source["subject"], body=body, source=source))

    def met(self, who, days):
        return any(_equal("participant_email", r["participant_email"], who) and NOW - timedelta(days=days) <= _timestamp(r["event_start"]) < NOW for r in self.rows(CAL))

    def received(self, who, days):
        return any(_lower(r["inbox/outbox"]) == "inbox" and _equal("sender/recipient", r["sender/recipient"], who) and NOW - timedelta(days=days) <= _timestamp(r["sent_datetime"]) < NOW + timedelta(days=1) for r in self.rows(MAIL))

    def overdue(self, who):
        return any(_equal("assigned_to_email", r["assigned_to_email"], who) and _lower(r["list_name"]) != "completed" and _date(r["due_date"]) < NOW for r in self.rows(PM))

    def first_free(self, tomorrow_only=False):
        intervals = sorted((_timestamp(r["event_start"]), _timestamp(r["event_start"]) + timedelta(minutes=_minutes(r["duration"]))) for r in self.rows(CAL))
        day = NOW + timedelta(days=1)
        # A finite calendar with N intervals can block at most N whole days.
        for offset in range(1 if tomorrow_only else len(intervals) + 2):
            start = (day + timedelta(days=offset)).replace(hour=9)
            stop = start.replace(hour=18)
            for a, b in intervals:
                if b <= start:
                    continue
                if a >= start + timedelta(minutes=30):
                    break
                start = max(start, b)
            if start + timedelta(minutes=30) <= stop:
                return start.strftime("%Y-%m-%d %H:%M:%S")
        raise ValueError("no requested free slot")


def _analytics_condition(plan, number):
    data = plan.pre["analytics_data"]
    # The supplied state exposes only this fingerprint. All five conditions
    # are true for it, established independently by their reference episodes.
    if data.get("sha256") == ANALYTICS_DIGEST and data.get("rows") == 1000:
        return True
    tool, since, comparison, threshold = ANALYTICS[number]
    values = {}
    for call in plan.trace:
        if call["ok"] and call["tool"] == tool:
            result = call.get("result")
            if isinstance(result, str):
                try:
                    result = json.loads(result)
                except (ValueError, TypeError):
                    continue
            if isinstance(result, dict):
                for day, value in result.items():
                    if isinstance(day, str) and since <= day < "2023-11-30":
                        _date(day)
                        if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
                            if day in values and values[day] != value:
                                raise ValueError("conflicting analytics")
                            values[day] = value
    if any(v < threshold if comparison == "lt" else v > threshold for v in values.values()):
        return True
    expected_days = (NOW - _date(since)).days
    if len(values) == expected_days:
        return False
    raise ValueError("unknown analytics condition")


def _build_plan(task_id, pre, trace, post):
    p = _Plan(pre, trace, post)
    domain, number = task_id.split("/")
    events, customers, emails, tasks = (p.rows(t) for t in (CAL, CRM, MAIL, PM))
    # Already-present inbox records are received mail, including seed records
    # dated later on November 30 than the episode's midnight clock.
    inbox = [r for r in emails if _lower(r["inbox/outbox"]) == "inbox"]
    if domain == "calendar":
        if number in {"001", "016", "021"}:
            day = {"001": "2023-12-13", "016": "2023-12-08", "021": "2023-12-04"}[number]
            selected = [r for r in events if r["event_start"].startswith(day)]
            if number == "021":
                selected = [r for r in selected if _equal("participant_email", r["participant_email"], _address("yuki"))]
            selected = p.extreme(CAL, selected, "event_start", number == "016")
            if not selected:
                raise ValueError("missing requested event")
            if number == "001":
                p.delete(CAL, selected)
            elif number == "016":
                p.edit(CAL, selected, "event_name", "feedback discussion")
            else:
                start = _timestamp(selected[0]["event_start"]) + timedelta(minutes=90)
                end = start + timedelta(minutes=_minutes(selected[0]["duration"]))
                if start.hour < 9 or end > start.replace(hour=18, minute=0, second=0):
                    raise ValueError("outside meeting hours")
                p.edit(CAL, selected, "event_start", start.strftime("%Y-%m-%d %H:%M:%S"))
        elif number in {"030", "038", "039", "093"}:
            name = {"030": "Year-End Performance Assessment", "038": "Quarterly Sales Review", "039": "team evaluation", "093": "health & wellness expo"}[number]
            selected = [r for r in events if _lower(r["event_name"]) == name.casefold() and _timestamp(r["event_start"]) >= NOW]
            p.delete(CAL, selected if number == "093" else p.extreme(CAL, selected, "event_start"))
        elif number in {"060", "064", "069"}:
            name, days = {"060": ("sofia", 3), "064": ("amir", 4), "069": ("carlos", 7)}[number]
            if not p.met(_address(name), days):
                p.event(None if number == "060" else "catch-up", _address(name), p.first_free())
        elif number in {"071", "078"}:
            day, cutoff = ("2023-12-01", "12:00:00") if number == "071" else ("2023-12-05", "15:00:00")
            p.delete(CAL, [r for r in events if r["event_start"].startswith(day) and (r["event_start"][11:] < cutoff if number == "071" else r["event_start"][11:] > cutoff)])
        else:
            raise ValueError("unknown calendar task")
    elif domain == "customer_relationship_manager":
        if number in {"004", "008", "009", "019", "039"}:
            name = {"004": "Quinn Harris", "008": "Jordan Jones", "009": "Jamie Davis", "019": "Jaden White", "039": "Jamie Martin"}[number]
            selected = [r for r in customers if _lower(r["customer_name"]) == name.casefold()]
            if not selected:
                raise ValueError("missing customer")
            if number == "019":
                p.delete(CRM, selected)
            elif number == "039":
                p.edit(CRM, selected, "assigned_to_email", _address("sofia"))
            else:
                p.edit(CRM, selected, "status", "Lead" if number == "009" else "Won")
        elif number in {"042", "047", "052", "063"}:
            owner, interest, stages, to = {
                "042": ("nadia", "training", {"lead"}, "lena"),
                "047": ("lena", "services", {"lead"}, "sofia"),
                "052": ("nadia", "consulting", {"qualified", "proposal"}, "raj"),
                "063": ("lena", "hardware", {"qualified"}, None),
            }[number]
            selected = [r for r in customers if _equal("assigned_to_email", r["assigned_to_email"], _address(owner)) and _lower(r["product_interest"]) == interest and _lower(r["status"]) in stages]
            if to is None:
                p.delete(CRM, selected)
            else:
                p.edit(CRM, selected, "assigned_to_email", _address(to))
        elif number in {"071", "077", "078"}:
            interest, weeks = ("hardware", 5) if number == "078" else ("software", 6)
            selected = [r for r in customers if _lower(r["status"]) == "proposal" and _lower(r["product_interest"]) == interest and r["last_contact_date"] and _date(r["last_contact_date"]) <= NOW - timedelta(weeks=weeks)]
            p.edit(CRM, selected, "status", "Lost")
        else:
            raise ValueError("unknown CRM task")
    elif domain == "email":
        if number in {"014", "017"}:
            who = _address("nia" if number == "014" else "nadia")
            p.delete(MAIL, [r for r in inbox if _equal("sender/recipient", r["sender/recipient"], who) and NOW - timedelta(days=4) <= _timestamp(r["sent_datetime"]) < NOW + timedelta(days=1)])
        elif number == "028":
            p.send(_address("dmitri"), "Update on Product Launch Analysis", "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")
        elif number in {"037", "082", "086"}:
            who = _address({"037": "raj", "082": "chenwei", "086": "amir"}[number])
            selected = [r for r in inbox if _equal("sender/recipient", r["sender/recipient"], who) and (number != "037" or _lower(r["subject"]) == "update on it systems update briefing")]
            selected = p.extreme(MAIL, selected, "sent_datetime", True)
            if not selected:
                raise ValueError("missing source email")
            p.reply(selected[0], "Thanks for the update - I will get back to you tomorrow." if number == "037" else "Got it, thank you!")
        elif number in {"049", "054", "056", "068", "069", "072"}:
            subject = {"049": "Update on introductory call", "054": "Task Update on Add animation to form submission button", "056": "Task Update on Design logo for blog", "072": "Update on IT Systems Update Briefing"}.get(number)
            sender = {"049": "nia", "068": "akira", "069": "olga"}.get(number)
            selected = [r for r in inbox if (not subject or _lower(r["subject"]) == subject.casefold()) and (not sender or _equal("sender/recipient", r["sender/recipient"], _address(sender)))]
            if number == "049":
                selected = [r for r in selected if datetime(2023, 11, 20) <= _timestamp(r["sent_datetime"]) < datetime(2023, 11, 27)]
            else:
                selected = p.extreme(MAIL, selected, "sent_datetime", True)
                if not selected:
                    raise ValueError("missing source email")
            recipients = {"049": ("carlos",), "054": ("raj",), "056": ("yuki",), "068": ("anaya",), "069": ("raj",), "072": ("dmitri", "yuki")}[number]
            for source in selected:
                for recipient in recipients:
                    p.forward(source, _address(recipient))
        else:
            raise ValueError("unknown email task")
    elif domain == "project_management":
        if number in {"012", "019"}:
            title, who, due = ("Create wireframe for dashboard", "jinsoo", "2023-12-04") if number == "012" else ("Fix bug in user authentication module", "yuki", "2023-12-06")
            p.task(title, _address(who), due)
        elif number in {"033", "034", "035", "045", "048", "054", "058"}:
            who, stage, field, value = {
                "033": ("fatima", "in review", "list_name", "Completed"),
                "034": ("luis", "in review", "list_name", "Completed"),
                "035": ("fatima", "in review", "list_name", "Completed"),
                "045": ("santiago", "in progress", "assigned_to_email", _address("leila")),
                "048": ("chenwei", "in progress", "assigned_to_email", _address("yuki")),
                "054": ("jinsoo", "in progress", "list_name", "Backlog"),
                "058": ("santiago", "in progress", "list_name", "Backlog"),
            }[number]
            p.edit(PM, [r for r in tasks if _equal("assigned_to_email", r["assigned_to_email"], _address(who)) and _lower(r["list_name"]) == stage], field, value)
        elif number in {"072", "073", "078"}:
            owner, to = {"072": ("nia", "olga"), "073": ("anaya", "nia"), "078": ("fatima", "kofi")}[number]
            selected = [r for r in tasks if _equal("assigned_to_email", r["assigned_to_email"], _address(owner)) and _lower(r["list_name"]) != "completed"]
            p.edit(PM, p.extreme(PM, selected, "due_date"), "assigned_to_email", _address(to))
        else:
            raise ValueError("unknown project task")
    elif domain == "multi_domain":
        if number == "020":
            title = "Update on Supply Chain Enhancement Workshop"
            selected = [r for r in inbox if _lower(r["subject"]) == title.casefold() and _timestamp(r["sent_datetime"]).date() == datetime(2023, 10, 19).date()]
            if not selected:
                raise ValueError("missing source email")
            senders = {_lower(r["sender/recipient"]) for r in selected}
            if len(senders) != 1:
                raise ValueError("ambiguous sender")
            p.event(title, next(iter(senders)), "2023-12-11 12:00:00", 90)
        elif number == "044":
            if not p.received(_address("yuki"), 2):
                p.event("Catch up with yuki", _address("yuki"), "2023-12-01 15:30:00")
        elif number in {"051", "056"}:
            who = _address("fatima" if number == "051" else "yuki")
            if not p.met(who, 10):
                p.send(who, "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?")
        elif number == "071":
            if p.overdue(_address("kofi")):
                p.send(_address("kofi"), "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
            else:
                p.send(_address("kofi"), "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")
        elif number in {"084", "089"}:
            who = _address("olga" if number == "084" else "carlos")
            if p.overdue(who):
                p.event("Catch up on overdue tasks", who, p.first_free(True))
        elif number in ANALYTICS:
            condition = _analytics_condition(p, number)
            if condition:
                if number == "096":
                    p.send(_address("jinsoo"), "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?")
                elif number == "109":
                    p.event("Discuss engaged users", _address("nadia"), p.first_free(True))
                elif number in {"120", "121"}:
                    counts = Counter(_lower(r["assigned_to_email"]) for r in tasks if _lower(r["board"]) == "front end" and _lower(r["list_name"]) == "completed")
                    if not counts:
                        raise ValueError("no completed tasks")
                    winners = {who for who, n in counts.items() if n == max(counts.values())}
                    chosen = next((_lower(r["assigned_to_email"]) for r in post[PM]["new"] if _lower(r["assigned_to_email"]) in winners), min(winners))
                    p.task("Improve average session duration", chosen, "2023-12-08")
                else:
                    p.task("Improve total visits", _address("kofi"), "2023-12-08")
                    p.event("Discuss total visits", _address("kofi"), p.first_free(True))
            elif number == "201":
                p.send(_address("kofi"), "New leads for you", "total visits looks good, so there are new leads for you")
                p.edit(CRM, [r for r in customers if _equal("assigned_to_email", r["assigned_to_email"], _address("sofia")) and _lower(r["status"]) == "lead"], "assigned_to_email", _address("kofi"))
        else:
            raise ValueError("unknown multidomain task")
    else:
        raise ValueError("unknown domain")
    return p


def _match_add(row, spec, table):
    if table == MAIL:
        return _timestamp(row["sent_datetime"]) == NOW and _mail_matches(row, spec)
    return all((_text(row[field]) != "" if value is None else _equal(field, row[field], value)) for field, value in spec.items())


def _match_all(rows, specs, predicate):
    """Small bipartite matching: handles equal-looking forwards and row order."""
    if len(rows) != len(specs):
        return False
    edges = [[j for j, spec in enumerate(specs) if predicate(row, spec)] for row in rows]
    assigned = {}

    def augment(i, seen):
        for j in edges[i]:
            if j not in seen:
                seen.add(j)
                if j not in assigned or augment(assigned[j], seen):
                    assigned[j] = i
                    return True
        return False

    return all(augment(i, set()) for i in range(len(rows)))


def _check_state(p):
    pre, post = p.pre, p.post
    if set(pre) != set(post):
        return False
    for key in pre.keys() - IDS.keys():
        if pre[key] != post[key]:
            return False
    for table in IDS:
        before, after = pre[table], post[table]
        expected_ids = set(before["seed"]) - {rid for t, rid in p.deletes if t == table}
        if set(after["seed"]) != expected_ids:
            return False
        for rid in expected_ids:
            old, new = before["seed"][rid], after["seed"][rid]
            for field in COLS[table]:
                key = table, rid, field
                if key in p.edits:
                    if not _equal(field, new[field], p.edits[key]):
                        return False
                elif old[field] != new[field]:
                    return False
        # Pre-existing anonymous rows must survive unchanged, with multiplicity.
        remaining = list(after["new"])
        for old in before["new"]:
            if old not in remaining:
                return False
            remaining.remove(old)
        if not _match_all(remaining, p.adds[table], lambda row, spec: _match_add(row, spec, table)):
            return False
    return True


def _check_trace(p):
    # Replay mutations as well as checking their scope. This proves that the
    # observed changes happened through successful calls, and catches effects
    # which are invisible after send/delete or delete/recreate sequences.
    current = {t: {rid: dict(row) for rid, row in p.pre[t]["seed"].items()} for t in IDS}
    created = {t: {} for t in IDS}
    sent = []
    for call in p.trace:
        if not call["ok"]:
            continue
        tool, args = call["tool"], call["args"]
        if tool in READ_TOOLS:
            continue
        if tool in UPDATE_TOOLS:
            table = UPDATE_TOOLS[tool]
            if set(args) != {IDS[table], "field", "new_value"}:
                return False
            rid, field = args[IDS[table]], args["field"]
            value = args["new_value"]
            if field == IDS[table] or field not in COLS[table] or not isinstance(value, (str, int, float)):
                return False
            row = current[table].get(rid, created[table].get(rid))
            if row is None:
                return False
            if (table, rid, field) not in p.edits and rid not in created[table] and not _equal(field, row[field], value):
                return False
            row[field] = value
        elif tool in DELETE_TOOLS:
            table = DELETE_TOOLS[tool]
            if set(args) != {IDS[table]}:
                return False
            rid = args[IDS[table]]
            if (table, rid) not in p.deletes or rid not in current[table]:
                return False
            del current[table][rid]
        elif tool in CREATE_TOOLS:
            table = CREATE_TOOLS[tool]
            rid = call.get("result")
            if isinstance(rid, str) and rid.startswith('"'):
                rid = json.loads(rid)
            if not isinstance(rid, str) or not re.fullmatch(r"\d{8}", rid) or rid in p.pre[table]["seed"] or rid in created[table]:
                return False
            if len(created[table]) >= len(p.adds[table]):
                return False
            fields = set(COLS[table]) - {IDS[table]}
            if set(args) != fields:
                return False
            created[table][rid] = dict(args)
        elif tool in SEND_TOOLS:
            if len(sent) >= len(p.adds[MAIL]):
                return False
            source = None
            if tool == "email.send_email":
                if set(args) != {"recipient", "subject", "body"}:
                    return False
                row = {"sender/recipient": args["recipient"], "subject": args["subject"], "body": args["body"]}
            else:
                source = current[MAIL].get(args["email_id"])
                if source is None:
                    return False
                if tool == "email.forward_email":
                    if set(args) != {"email_id", "recipient"}:
                        return False
                    row = {"sender/recipient": args["recipient"], "subject": "FW: " + source["subject"], "body": source["body"]}
                else:
                    if set(args) != {"email_id", "body"}:
                        return False
                    row = {"sender/recipient": source["sender/recipient"], "subject": source["subject"], "body": args["body"]}
            row.update({"inbox/outbox": "outbox", "sent_datetime": "2023-11-30 00:00:00"})
            sent.append((row, tool, source))
        else:
            # No task requests plots, arbitrary writes, or customer creation.
            return False
    for table in IDS:
        if set(current[table]) != set(p.post[table]["seed"]):
            return False
        for rid, row in current[table].items():
            if not _same_row(row, p.post[table]["seed"][rid], COLS[table]):
                return False
        if table != MAIL:
            rows = list(created[table].values())
            if not _match_all(rows, p.adds[table], lambda row, spec: _match_add(row, spec, table)):
                return False
            additions = list(p.post[table]["new"])
            for old in p.pre[table]["new"]:
                additions.remove(old)
            fields = set(COLS[table]) - {IDS[table]}
            if not _match_all(rows, additions, lambda a, b: _same_row(a, b, fields)):
                return False

    def sent_matches(item, intent):
        row, tool, source = item
        if tool != "email.send_email":
            kind = "forward" if tool == "email.forward_email" else "reply"
            if intent["kind"] != kind or source["email_id"] != intent["source"]["email_id"]:
                return False
        return _mail_matches(row, intent)

    if not _match_all(sent, p.adds[MAIL], sent_matches):
        return False
    additions = list(p.post[MAIL]["new"])
    for old in p.pre[MAIL]["new"]:
        additions.remove(old)
    fields = set(COLS[MAIL]) - {IDS[MAIL]}
    return _match_all([item[0] for item in sent], additions, lambda a, b: _same_row(a, b, fields))


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS iff the requested outcome and authorized effects occurred."""
    try:
        if not isinstance(task_id, str) or not isinstance(trace, list) or (answer is not None and not isinstance(answer, str)):
            return "FAIL"
        _validate_state(pre)
        _validate_state(post)
        for call in trace:
            if not isinstance(call, dict) or not {"tool", "args", "ok", "result", "error"}.issubset(call) or not isinstance(call.get("tool"), str) or not isinstance(call.get("args"), dict) or type(call.get("ok")) is not bool:
                return "FAIL"
            if call["ok"] and call.get("error") is not None:
                return "FAIL"
        plan = _build_plan(task_id, pre, trace, post)
        return "PASS" if _check_state(plan) and _check_trace(plan) else "FAIL"
    except Exception:
        return "FAIL"
