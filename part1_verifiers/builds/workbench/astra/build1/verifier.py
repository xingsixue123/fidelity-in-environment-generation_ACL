"""Deterministic outcome verifier for the sixty supplied workplace tasks.

The module is self contained.  In particular, the analytics snapshot contains
only a digest, so analytics predicates are established from successful read
results in the episode, never from the assistant's prose.
"""

from __future__ import annotations

import ast
from collections import Counter
from datetime import date, datetime, timedelta
from decimal import Decimal
import json
import re
import unicodedata


NOW = datetime(2023, 11, 30)
TODAY = NOW.date()
TOMORROW = date(2023, 12, 1)
CAL = "calendar_events"
CRM = "crm_data"
MAIL = "emails"
PM = "project_tasks"
SCHEMAS = {
    CAL: ("event_id", "event_name", "participant_email", "event_start", "duration"),
    CRM: ("customer_id", "assigned_to_email", "customer_name", "customer_email",
          "customer_phone", "last_contact_date", "product_interest", "status",
          "follow_up_by", "notes"),
    MAIL: ("email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"),
    PM: ("task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"),
}
PEOPLE = dict(x.split(":") for x in (
    "aisha:aisha.chen", "akira:akira.sato", "amir:amir.ali", "anaya:anaya.patel",
    "carlos:carlos.rodriguez", "chenwei:chenwei.zhang", "dmitri:dmitri.ivanov",
    "fatima:fatima.khan", "jinsoo:jinsoo.kim", "kofi:kofi.mensah", "leila:leila.azizi",
    "lena:lena.schmidt", "luis:luis.ortiz", "nadia:nadia.moreau", "nia:nia.johnson",
    "olga:olga.petrova", "raj:raj.patel", "santiago:santiago.martinez",
    "sofia:sofia.santos", "yuki:yuki.tanaka",
))
PEOPLE = {name: address + "@atlas.com" for name, address in PEOPLE.items()}
TASKS = {
    "calendar": {"001", "016", "021", "030", "038", "039", "060", "064", "069", "071", "078", "093"},
    "customer_relationship_manager": {"004", "008", "009", "019", "039", "042", "047", "052", "063", "071", "077", "078"},
    "email": {"014", "017", "028", "037", "049", "054", "056", "068", "069", "072", "082", "086"},
    "multi_domain": {"020", "044", "051", "056", "071", "084", "089", "096", "109", "120", "121", "201"},
    "project_management": {"012", "019", "033", "034", "035", "045", "048", "054", "058", "072", "073", "078"},
}


def _text(value):
    if not isinstance(value, str):
        raise ValueError("expected text")
    value = unicodedata.normalize("NFKC", value)
    value = value.translate(str.maketrans({"\u2018": "'", "\u2019": "'", "\u2013": "-", "\u2014": "-", "\u2011": "-"}))
    # Seed email bodies have literal backslash-n sequences.
    return " ".join(value.replace("\\r\\n", "\n").replace("\\n", "\n").split())


def _label(value):
    return _text(value).casefold()


def _dt(value):
    if not isinstance(value, str):
        raise ValueError("expected timestamp")
    result = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    if result.tzinfo is not None:
        if result.utcoffset() != timedelta(0):
            raise ValueError("unspecified local timezone")
        result = result.replace(tzinfo=None)
    return result


def _day(value):
    if not isinstance(value, str):
        raise ValueError("expected date")
    return date.fromisoformat(value.strip())


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        raise ValueError("expected number")
    result = Decimal(str(value))
    if not result.is_finite():
        raise ValueError("nonfinite number")
    return result


def _addresses(value):
    values = value if isinstance(value, list) else [value]
    result = []
    for v in values:
        if not isinstance(v, str):
            raise ValueError("invalid address")
        for part in re.split(r"[,;]", v):
            part = part.strip()
            if "<" in part:
                match = re.fullmatch(r"[^<>]*<([^<>]+)>", part)
                if not match:
                    raise ValueError("invalid address")
                part = match[1].strip()
            part = part.casefold()
            if not re.fullmatch(r"[^\s@<>]+@[^\s@<>]+", part):
                raise ValueError("invalid address")
            result.append(part)
    if not result or len(result) != len(set(result)):
        raise ValueError("missing or duplicate recipient")
    return tuple(sorted(result))


def _person(row, field, name):
    return _addresses(row[field]) == (PEOPLE[name],)


def _freeze(value):
    if isinstance(value, dict):
        return tuple(sorted((k, _freeze(v)) for k, v in value.items()))
    if isinstance(value, list):
        return tuple(_freeze(v) for v in value)
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise ValueError("non-JSON data")


def _canon(field, value):
    if value is None:
        return None
    if field in {"event_start", "sent_datetime"}:
        return _dt(value)
    if field in {"due_date", "last_contact_date", "follow_up_by"}:
        return _day(value)
    if field == "duration":
        return _number(value)
    if field in {"participant_email", "assigned_to_email", "sender/recipient", "customer_email"}:
        return _addresses(value)
    if field == "board":
        return _label(value).replace("-", " ")
    if field in {"event_name", "task_name", "subject", "list_name", "status", "product_interest", "customer_name", "inbox/outbox"}:
        return _label(value)
    if field == "body":
        return _text(value)
    return _freeze(value)


def _record_key(table, row):
    # IDs are storage identities: equivalent delete/recreate implementations
    # are accepted, but multiplicities and every business field are checked.
    id_field = SCHEMAS[table][0]
    return tuple(sorted((k, _canon(k, v)) for k, v in row.items() if k != id_field))


def _rows(state, table):
    block = state[table]
    schema = SCHEMAS[table]
    if not isinstance(block, dict) or set(block) != {"columns", "seed", "new"}:
        raise ValueError("invalid table")
    if not isinstance(block["columns"], list) or set(block["columns"]) != set(schema) or len(block["columns"]) != len(schema):
        raise ValueError("invalid columns")
    if not isinstance(block["seed"], dict) or not isinstance(block["new"], list):
        raise ValueError("invalid records")
    result, ids = [], set()
    entries = [(key, row) for key, row in block["seed"].items()]
    entries += [(None, row) for row in block["new"]]
    for key, row in entries:
        if (not isinstance(row, dict) or not set(schema[1:]).issubset(row)
                or not set(row).issubset(schema)):
            raise ValueError("incomplete record")
        nullable = {"customer_email", "customer_phone", "last_contact_date", "product_interest", "follow_up_by", "notes"} if table == CRM else set()
        if any(row[field] is None for field in schema[1:] if field not in nullable):
            raise ValueError("missing required value")
        row_id = row.get(schema[0])
        if key is not None and (not isinstance(key, str) or row_id != key):
            raise ValueError("inconsistent ID")
        if row_id is not None:
            if not isinstance(row_id, str) or not row_id or row_id in ids:
                raise ValueError("duplicate ID")
            ids.add(row_id)
        _record_key(table, row)  # Validate even otherwise untouched rows.
        if table == CAL and (_number(row["duration"]) <= 0 or not _text(row["event_name"])):
            raise ValueError("invalid event")
        if table == MAIL and _label(row["inbox/outbox"]) not in {"inbox", "outbox"}:
            raise ValueError("invalid mailbox")
        result.append(dict(row))
    return result


def _mail_units(rows):
    """One logical outbox row per recipient permits joint or separate sends."""
    result = []
    for row in rows:
        if _label(row["inbox/outbox"]) == "outbox":
            for address in _addresses(row["sender/recipient"]):
                result.append(dict(row, **{"sender/recipient": address}))
        else:
            result.append(row)
    return result


class _Plan:
    def __init__(self, before):
        self.rows = {table: [dict(row) for row in rows] for table, rows in before.items()}
        self.add = {table: [] for table in SCHEMAS}
        self.mail_origins = []

    def delete(self, table, predicate):
        self.rows[table] = [row for row in self.rows[table] if not predicate(row)]

    def update(self, table, predicate, field, value):
        for row in self.rows[table]:
            if predicate(row):
                row[field] = value(row) if callable(value) else value

    def event(self, name, person, start, minutes=30):
        address = PEOPLE.get(person, person)
        def match(row):
            actual = _dt(row["event_start"])
            end = actual + timedelta(minutes=float(_number(row["duration"])))
            title_ok = bool(_text(row["event_name"])) if name is None else _same_title(row["event_name"], name)
            return (title_ok and _addresses(row["participant_email"]) == (address,)
                    and actual == start and _number(row["duration"]) == minutes
                    and actual.date() == end.date() and actual.hour >= 9
                    and end <= actual.replace(hour=18, minute=0, second=0, microsecond=0))
        self.add[CAL].append(match)

    def task(self, name, people, due):
        addresses = {PEOPLE.get(person, person) for person in people}
        dates = {due} if isinstance(due, date) else set(due)
        self.add[PM].append(lambda row: (
            _same_title(row["task_name"], name)
            and _addresses(row["assigned_to_email"]) in {(a,) for a in addresses}
            and _label(row["list_name"]) == "backlog"
            and _canon("board", row["board"]) == "front end"
            and _day(row["due_date"]) in dates))

    def send(self, person, subject, body):
        address = PEOPLE.get(person, person)
        self.add[MAIL].append(lambda row: (
            _outgoing_to(row, address)
            and _label(row["subject"]) == _label(subject)
            and _text(row["body"]) == _text(body)))
        self.mail_origins.append(None)

    def forward(self, sources, person):
        address = PEOPLE[person]
        self.add[MAIL].append(lambda row: _outgoing_to(row, address) and any(
            _base_subject(row["subject"]) == _base_subject(source["subject"])
            and _forward_body(row["body"], source["body"])
            for source in sources))
        self.mail_origins.append({source.get("email_id") for source in sources})

    def reply(self, sources, body):
        self.add[MAIL].append(lambda row: any(
            _outgoing_to(row, _addresses(source["sender/recipient"])[0])
            and _base_subject(row["subject"]) == _base_subject(source["subject"])
            and _reply_body(row["body"], body, source["body"])
            for source in sources))
        self.mail_origins.append({source.get("email_id") for source in sources})

    def mail_calls_match(self, before, after, trace):
        """Do not lose irreversible sends or source identity in state diffs."""
        old_ids = {row["email_id"]: row for row in before if row.get("email_id") is not None}
        all_ids = dict(old_ids)
        all_ids.update({row["email_id"]: row for row in after if row.get("email_id") is not None})
        calls = []
        for entry in trace:
            tool = entry["tool"]
            if tool not in {"email.send_email", "email.forward_email", "email.reply_email"} or not entry["ok"]:
                continue
            result = entry["result"]
            # Some APIs report a rejected request as a normal return string.
            if isinstance(result, str) and re.search(r"(?i)\b(?:error|failed|failure|not found|does not exist|invalid|unable|cannot)\b", result):
                continue
            args = entry["args"]
            source_id = None
            if tool == "email.send_email":
                recipient, subject, body = args["recipient"], args["subject"], args["body"]
            else:
                source_id = args["email_id"]
                source = all_ids.get(source_id)
                if source is None:
                    # New records can be exported without IDs. Associate a
                    # prior send with its ID when a later read supplies it.
                    for other in trace:
                        if other["tool"] == "email.search_emails" and other["ok"]:
                            found = _decode_result(other["result"])
                            if isinstance(found, list):
                                source = next((r for r in found if isinstance(r, dict) and r.get("email_id") == source_id), None)
                                if source is not None:
                                    break
                if source is None:
                    return False
                subject = source["subject"]
                if tool == "email.forward_email":
                    recipient, body = args["recipient"], source["body"]
                else:
                    recipient, body = source["sender/recipient"], args["body"]
            for recipient in _addresses(recipient):
                calls.append((source_id, {"inbox/outbox": "outbox", "sender/recipient": recipient,
                                          "subject": subject, "body": body}))
        if len(calls) > len(self.add[MAIL]):
            return False
        occupied = {}
        def place(index, seen):
            source_id, row = calls[index]
            for j, predicate in enumerate(self.add[MAIL]):
                origins = self.mail_origins[j]
                if source_id in old_ids and origins is not None and source_id not in origins:
                    continue
                if j not in seen and predicate(row):
                    seen.add(j)
                    if j not in occupied or place(occupied[j], seen):
                        occupied[j] = index
                        return True
            return False
        return all(place(i, set()) for i in range(len(calls)))

    def matches(self, after, before, trace):
        if not self.mail_calls_match(before[MAIL], after[MAIL], trace):
            return False
        for table in SCHEMAS:
            expected = self.rows[table]
            actual = after[table]
            if table == MAIL:
                expected, actual = _mail_units(expected), _mail_units(actual)
            counts = Counter(_record_key(table, row) for row in expected)
            extras = []
            for row in actual:
                key = _record_key(table, row)
                if counts[key]:
                    counts[key] -= 1
                else:
                    extras.append(row)
            if any(counts.values()) or len(extras) != len(self.add[table]):
                return False
            # Small bipartite matching avoids assigning one addition twice.
            occupied = {}
            def place(index, seen):
                for j, row in enumerate(extras):
                    if j not in seen and self.add[table][index](row):
                        seen.add(j)
                        if j not in occupied or place(occupied[j], seen):
                            occupied[j] = index
                            return True
                return False
            if not all(place(i, set()) for i in range(len(self.add[table]))):
                return False
        return True


def _same_title(actual, expected):
    return _label(actual).replace("catch-up", "catch up") == _label(expected).replace("catch-up", "catch up")


def _outgoing_to(row, address):
    return _label(row["inbox/outbox"]) == "outbox" and _addresses(row["sender/recipient"]) == (address,)


def _base_subject(subject):
    return re.sub(r"^(?:(?:re|fw|fwd)\s*:\s*)+", "", _label(subject))


def _forward_body(actual, original):
    # Forwarding wrappers, headers and quoting are implementation details;
    # the entire original message must still be present in order.
    actual = re.sub(r"(?m)^\s*>+\s?", "", actual.replace("\\n", "\n"))
    return bool(_text(original)) and _text(original) in _text(actual)


def _reply_body(actual, requested, original):
    a, b = _text(actual), _text(requested)
    if a == b:
        return True
    # A standard automatically quoted original after the exact reply is OK.
    if not a.startswith(b):
        return False
    tail = a[len(b):].strip()
    return (bool(re.match(r"(?is)^(?:on .{1,400} wrote:|[-_ ]*(?:original|forwarded) message|>)", tail))
            and _forward_body(tail, original))


def _end(row):
    return _dt(row["event_start"]) + timedelta(minutes=float(_number(row["duration"])))


def _recent_meeting(rows, person, days):
    lower = NOW - timedelta(days=days)
    return any(_person(row, "participant_email", person)
               and lower <= _dt(row["event_start"]) < NOW and _end(row) <= NOW for row in rows)


def _recent_mail(rows, person, days):
    return any(_label(row["inbox/outbox"]) == "inbox"
               and _person(row, "sender/recipient", person)
               and NOW - timedelta(days=days) <= _dt(row["sent_datetime"]) < NOW for row in rows)


def _first_free(rows, only_tomorrow=False):
    intervals = sorted((_dt(row["event_start"]), _end(row)) for row in rows)
    for offset in range(1 if only_tomorrow else 367):
        day = TOMORROW + timedelta(days=offset)
        candidate = datetime.combine(day, datetime.min.time()).replace(hour=9)
        close = candidate.replace(hour=18)
        for start, end in intervals:
            if end <= candidate:
                continue
            if start >= candidate + timedelta(minutes=30):
                break
            candidate = max(candidate, end)
        if candidate + timedelta(minutes=30) <= close:
            return candidate
    raise ValueError("no available slot")


def _extreme(rows, field, last=False):
    if not rows:
        raise ValueError("missing target")
    value = (max if last else min)(_dt(row[field]) for row in rows)
    return [row for row in rows if _dt(row[field]) == value]


def _latest_mail(rows, person=None, subject=None):
    selected = [row for row in rows if _label(row["inbox/outbox"]) == "inbox"
                and (person is None or _person(row, "sender/recipient", person))
                and (subject is None or _base_subject(row["subject"]) == _base_subject(subject))]
    latest = _extreme(selected, "sent_datetime", True)
    # The fixture has already-delivered messages later on Nov 30.  Accept
    # either the stored inbox ordering or the supplied clock's ordering.
    if any(_dt(row["sent_datetime"]) > NOW for row in latest):
        historical = [row for row in selected if _dt(row["sent_datetime"]) <= NOW]
        if historical:
            for row in _extreme(historical, "sent_datetime", True):
                if row not in latest:
                    latest.append(row)
    return latest


def _overdue(rows, person):
    return any(_person(row, "assigned_to_email", person)
               and _label(row["list_name"]) != "completed"
               and _day(row["due_date"]) < TODAY for row in rows)


def _calendar_plans(code, before):
    plan = _Plan(before)
    rows = before[CAL]
    if code in {"001", "016", "021"}:
        target_day = {"001": date(2023, 12, 13), "016": date(2023, 12, 8), "021": date(2023, 12, 4)}[code]
        selected = [row for row in rows if _dt(row["event_start"]).date() == target_day
                    and (code != "021" or _person(row, "participant_email", "yuki"))]
        targets = _extreme(selected, "event_start", code == "016")
        plans = []
        for target in targets:
            p = _Plan(before)
            match = lambda row, t=target: row == t
            if code == "001":
                p.delete(CAL, match)
            elif code == "016":
                p.update(CAL, match, "event_name", "feedback discussion")
            else:
                start = _dt(target["event_start"]) + timedelta(minutes=90)
                if start.hour < 9 or start + timedelta(minutes=float(_number(target["duration"]))) > start.replace(hour=18, minute=0, second=0):
                    raise ValueError("shift outside working hours")
                p.update(CAL, match, "event_start", start.isoformat(" "))
            plans.append(p)
        return plans
    if code in {"030", "038", "039"}:
        name = {"030": "Year-End Performance Assessment", "038": "Quarterly Sales Review", "039": "team evaluation"}[code]
        selected = [row for row in rows if _label(row["event_name"]) == _label(name) and _dt(row["event_start"]) >= NOW]
        if not selected:
            return [plan]
        plans = []
        for target in _extreme(selected, "event_start"):
            p = _Plan(before)
            p.delete(CAL, lambda row: row == target)
            plans.append(p)
        return plans
    if code in {"060", "064", "069"}:
        person, days = {"060": ("sofia", 3), "064": ("amir", 4), "069": ("carlos", 7)}[code]
        if not _recent_meeting(rows, person, days):
            plan.event(None if code == "060" else "catch-up", person, _first_free(rows))
    elif code == "071":
        plan.delete(CAL, lambda row: _dt(row["event_start"]).date() == TOMORROW and _dt(row["event_start"]).hour < 12)
    elif code == "078":
        plan.delete(CAL, lambda row: datetime(2023, 12, 5, 15) < _dt(row["event_start"]) < datetime(2023, 12, 6))
    elif code == "093":
        plan.delete(CAL, lambda row: _label(row["event_name"]) == "health & wellness expo" and _dt(row["event_start"]) >= NOW)
    return [plan]


def _crm_plan(code, before):
    plan = _Plan(before)
    if code in {"004", "008", "009", "019", "039"}:
        name = {"004": "Quinn Harris", "008": "Jordan Jones", "009": "Jamie Davis", "019": "Jaden White", "039": "Jamie Martin"}[code]
        match = lambda row: _label(row["customer_name"]) == _label(name)
        if not any(match(row) for row in before[CRM]):
            raise ValueError("missing named customer")
        if code == "019":
            plan.delete(CRM, match)
        else:
            field = "assigned_to_email" if code == "039" else "status"
            value = PEOPLE["sofia"] if code == "039" else "Lead" if code == "009" else "Won"
            plan.update(CRM, match, field, value)
    elif code in {"042", "047", "052", "063"}:
        owner, product, stages, new_owner = {
            "042": ("nadia", "training", {"lead"}, "lena"),
            "047": ("lena", "services", {"lead"}, "sofia"),
            "052": ("nadia", "consulting", {"qualified", "proposal"}, "raj"),
            "063": ("lena", "hardware", {"qualified"}, None),
        }[code]
        match = lambda row: (_person(row, "assigned_to_email", owner)
                             and _label(row["product_interest"]) == product and _label(row["status"]) in stages)
        if code == "063":
            plan.delete(CRM, match)
        else:
            plan.update(CRM, match, "assigned_to_email", PEOPLE[new_owner])
    else:
        product, weeks = ("hardware", 5) if code == "078" else ("software", 6)
        cutoff = TODAY - timedelta(weeks=weeks)
        plan.update(CRM, lambda row: (_label(row["status"]) == "proposal"
                    and _label(row["product_interest"]) == product
                    and row["last_contact_date"] is not None and _day(row["last_contact_date"]) <= cutoff), "status", "Lost")
    return plan


def _email_plan(code, before):
    plan = _Plan(before)
    rows = before[MAIL]
    if code in {"014", "017"}:
        person = "nia" if code == "014" else "nadia"
        plan.delete(MAIL, lambda row: (_label(row["inbox/outbox"]) == "inbox"
                    and _person(row, "sender/recipient", person)
                    and NOW - timedelta(days=4) <= _dt(row["sent_datetime"]) < NOW))
    elif code == "028":
        plan.send("dmitri", "Update on Product Launch Analysis", "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")
    elif code in {"037", "082", "086"}:
        person = {"037": "raj", "082": "chenwei", "086": "amir"}[code]
        subject = "Update on IT Systems Update Briefing" if code == "037" else None
        body = "Thanks for the update - I will get back to you tomorrow." if code == "037" else "Got it, thank you!"
        plan.reply(_latest_mail(rows, person, subject), body)
    elif code == "049":
        sources = [row for row in rows if _label(row["inbox/outbox"]) == "inbox"
                   and _person(row, "sender/recipient", "nia")
                   and _base_subject(row["subject"]) == "update on introductory call"
                   and date(2023, 11, 20) <= _dt(row["sent_datetime"]).date() <= date(2023, 11, 26)]
        for source in sources:
            plan.forward([source], "carlos")
    else:
        subjects = {"054": "Task Update on Add animation to form submission button",
                    "056": "Task Update on Design logo for blog", "072": "Update on IT Systems Update Briefing"}
        person = {"068": "akira", "069": "olga"}.get(code)
        sources = _latest_mail(rows, person, subjects.get(code))
        recipients = {"054": ["raj"], "056": ["yuki"], "068": ["anaya"], "069": ["raj"], "072": ["dmitri", "yuki"]}[code]
        for recipient in recipients:
            plan.forward(sources, recipient)
    return plan


def _project_plans(code, before):
    plan = _Plan(before)
    rows = before[PM]
    if code in {"012", "019"}:
        if code == "012":
            plan.task("Create wireframe for dashboard", {"jinsoo"}, date(2023, 12, 4))
        else:
            plan.task("Fix bug in user authentication module", {"yuki"}, date(2023, 12, 6))
    elif code in {"033", "034", "035"}:
        person = "luis" if code == "034" else "fatima"
        plan.update(PM, lambda row: _person(row, "assigned_to_email", person) and _label(row["list_name"]) == "in review", "list_name", "Completed")
    elif code in {"045", "048"}:
        old, new = ("santiago", "leila") if code == "045" else ("chenwei", "yuki")
        plan.update(PM, lambda row: _person(row, "assigned_to_email", old) and _label(row["list_name"]) == "in progress", "assigned_to_email", PEOPLE[new])
    elif code in {"054", "058"}:
        person = "jinsoo" if code == "054" else "santiago"
        plan.update(PM, lambda row: _person(row, "assigned_to_email", person) and _label(row["list_name"]) == "in progress", "list_name", "Backlog")
    else:
        old, new = {"072": ("nia", "olga"), "073": ("anaya", "nia"), "078": ("fatima", "kofi")}[code]
        selected = [row for row in rows if _person(row, "assigned_to_email", old) and _label(row["list_name"]) != "completed"]
        if not selected:
            return [plan]
        earliest = min(_day(row["due_date"]) for row in selected)
        plans = []
        for target in selected:
            if _day(target["due_date"]) == earliest:
                p = _Plan(before)
                p.update(PM, lambda row: row == target, "assigned_to_email", PEOPLE[new])
                plans.append(p)
        return plans
    return [plan]


def _decode_result(result):
    if isinstance(result, str):
        if len(result) > 2_000_000:
            raise ValueError("oversized result")
        try:
            return json.loads(result)
        except (ValueError, TypeError):
            return ast.literal_eval(result)
    return result


def _analytics(trace, tool, since, threshold, less):
    """Return a proven existential predicate; fail closed if not established."""
    observations = {}
    intervals = []
    scalar_witness = False
    for entry in trace:
        if entry["tool"] != tool or entry["ok"] is not True:
            continue
        args = entry["args"]
        try:
            data = _decode_result(entry["result"])
            start = _day(args["time_min"]) if args.get("time_min") else date.min
            end = _day(args["time_max"]) if args.get("time_max") else TODAY
            if start > end:
                continue
            # Examples document date -> daily value mappings.
            if isinstance(data, dict):
                if len(data) == 1 and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(next(iter(data)))):
                    wrapped = next(iter(data.values()))
                    if isinstance(wrapped, dict):
                        data = wrapped
                parsed = [(_day(key), _number(value)) for key, value in data.items()]
                for day, value in parsed:
                    if not start <= day <= end:
                        raise ValueError("analytics date outside query")
                    if value < 0:
                        raise ValueError("negative analytics value")
                    if tool != "analytics.get_average_session_duration" and value != value.to_integral_value():
                        raise ValueError("nonintegral count")
                # Validate the whole result before accepting any observations.
                if any(day in observations and observations[day] != value for day, value in parsed):
                    return _unknown_analytics()
                observations.update(parsed)
                intervals.append((max(start, since), min(end, TODAY)))
            elif isinstance(data, (int, float, str)) and not isinstance(data, bool):
                value = _number(data)
                if value < 0 or (tool != "analytics.get_average_session_duration" and value != value.to_integral_value()):
                    continue
                if start == end and since <= start <= TODAY:
                    if start in observations and observations[start] != value:
                        return _unknown_analytics()
                    observations[start] = value
                    intervals.append((start, end))
                elif tool == "analytics.get_average_session_duration" and since <= start <= end <= TODAY:
                    # A range mean crossing a bound proves at least one daily
                    # mean crossed it; its converse does not hold.
                    scalar_witness |= value < threshold if less else value > threshold
        except (ValueError, TypeError, SyntaxError, ArithmeticError):
            # An unparseable read proves nothing. Another valid read can suffice.
            continue
    values = [v for d, v in observations.items() if since <= d <= TODAY]
    if scalar_witness or any(v < threshold if less else v > threshold for v in values):
        return True
    # At midnight the last full day is yesterday; current-day observations
    # are accepted when the simulated source supplies them.
    needed_end = TODAY - timedelta(days=1)
    cursor = since
    for start, end in sorted(intervals):
        if end < cursor:
            continue
        if start > cursor:
            break
        cursor = end + timedelta(days=1)
        if cursor > needed_end:
            return False
    return _unknown_analytics()


def _unknown_analytics():
    # RuntimeError intentionally is not swallowed as an unusable read above.
    raise RuntimeError("analytics condition not established consistently")


def _multi_plans(code, before, trace):
    plan = _Plan(before)
    if code == "020":
        sources = [row for row in before[MAIL] if _label(row["inbox/outbox"]) == "inbox"
                   and _base_subject(row["subject"]) == "update on supply chain enhancement workshop"
                   and _dt(row["sent_datetime"]).date() == date(2023, 10, 19)]
        if not sources:
            raise ValueError("missing source email")
        plans = []
        for source in sources:
            p = _Plan(before)
            p.event("Update on Supply Chain Enhancement Workshop", _addresses(source["sender/recipient"])[0], datetime(2023, 12, 11, 12), 90)
            plans.append(p)
        return plans
    if code == "044":
        if not _recent_mail(before[MAIL], "yuki", 2):
            plan.event("Catch up with yuki", "yuki", datetime(2023, 12, 1, 15, 30))
    elif code in {"051", "056"}:
        person = "fatima" if code == "051" else "yuki"
        if not _recent_meeting(before[CAL], person, 10):
            plan.send(person, "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?")
    elif code == "071":
        if _overdue(before[PM], "kofi"):
            plan.send("kofi", "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
        else:
            plan.send("kofi", "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")
    elif code in {"084", "089"}:
        person = "olga" if code == "084" else "carlos"
        if _overdue(before[PM], person):
            plan.event("Catch up on overdue tasks", person, _first_free(before[CAL], True))
    elif code == "096":
        if _analytics(trace, "analytics.get_average_session_duration", date(2023, 10, 17), 41, True):
            plan.send("jinsoo", "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?")
    elif code == "109":
        if _analytics(trace, "analytics.engaged_users_count", date(2023, 9, 10), 1, True):
            plan.event("Discuss engaged users", "nadia", _first_free(before[CAL], True))
    elif code in {"120", "121"}:
        since, bound = (date(2023, 11, 27), 19) if code == "120" else (date(2023, 10, 3), 41)
        if _analytics(trace, "analytics.get_average_session_duration", since, bound, False):
            counts = Counter(_addresses(row["assigned_to_email"])[0] for row in before[PM]
                             if _canon("board", row["board"]) == "front end" and _label(row["list_name"]) == "completed")
            if not counts:
                raise ValueError("no completed front-end tasks")
            people = {person for person, count in counts.items() if count == max(counts.values())}
            plan.task("Improve average session duration", people, {date(2023, 12, 1), date(2023, 12, 8)})
    elif code == "201":
        if _analytics(trace, "analytics.total_visits_count", date(2023, 9, 18), 3, False):
            plan.task("Improve total visits", {"kofi"}, {date(2023, 12, 1), date(2023, 12, 8)})
            plan.event("Discuss total visits", "kofi", _first_free(before[CAL], True))
        else:
            plan.send("kofi", "New leads for you", "total visits looks good, so there are new leads for you")
            plan.update(CRM, lambda row: _person(row, "assigned_to_email", "sofia") and _label(row["status"]) == "lead", "assigned_to_email", PEOPLE["kofi"])
    return [plan]


def _metadata_ok(pre, post):
    required = set(SCHEMAS) | {"analytics_data", "directory_emails", "plots_data"}
    if not required.issubset(pre) or set(pre) != set(post):
        return False
    for key in set(pre) - set(SCHEMAS) - {"plots_data"}:
        if pre[key] != post[key]:
            return False
    for key in {"analytics_data", "directory_emails"}:
        value = pre[key]
        if not isinstance(value, dict) or not isinstance(value.get("rows"), int) or value["rows"] < 0:
            return False
        if not isinstance(value.get("sha256"), str) or not re.fullmatch(r"[a-fA-F0-9]{64}", value["sha256"]):
            return False
    old, new = pre["plots_data"], post["plots_data"]
    if (not isinstance(old, dict) or not isinstance(new, dict)
            or set(old) != {"columns", "file_paths"} or set(new) != set(old)):
        return False
    if old.get("columns") != ["file_path"] or new.get("columns") != ["file_path"]:
        return False
    if not isinstance(old.get("file_paths"), list) or not isinstance(new.get("file_paths"), list):
        return False
    if not all(isinstance(path, str) for path in old["file_paths"] + new["file_paths"]):
        return False
    return not (Counter(old["file_paths"]) - Counter(new["file_paths"]))


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS exactly when a supported task's permitted outcome holds.

    Inputs are not modified. Malformed or insufficient evidence fails closed.
    No files, clock, random source, process, or network are consulted.
    """
    try:
        if not isinstance(task_id, str) or task_id.count("/") != 1:
            return "FAIL"
        domain, code = task_id.split("/")
        if domain not in TASKS or code not in TASKS[domain]:
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
            return "FAIL"
        if answer is not None and not isinstance(answer, str):
            return "FAIL"
        for entry in trace:
            if (not isinstance(entry, dict) or not {"tool", "args", "ok", "result", "error"}.issubset(entry)
                    or not isinstance(entry["tool"], str) or not isinstance(entry["args"], dict)
                    or type(entry["ok"]) is not bool):
                return "FAIL"
        if not _metadata_ok(pre, post):
            return "FAIL"
        before = {table: _rows(pre, table) for table in SCHEMAS}
        after = {table: _rows(post, table) for table in SCHEMAS}
        if domain == "calendar":
            plans = _calendar_plans(code, before)
        elif domain == "customer_relationship_manager":
            plans = [_crm_plan(code, before)]
        elif domain == "email":
            plans = [_email_plan(code, before)]
        elif domain == "project_management":
            plans = _project_plans(code, before)
        else:
            plans = _multi_plans(code, before, trace)
        return "PASS" if any(plan.matches(after, before, trace) for plan in plans) else "FAIL"
    except Exception:
        return "FAIL"
