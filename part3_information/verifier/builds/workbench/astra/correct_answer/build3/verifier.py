"""Outcome verifier for the sixty workplace tasks; standard library, no I/O."""
from __future__ import annotations

from collections import Counter
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from email.utils import getaddresses
import json
import math
import re
import unicodedata


NOW = datetime(2023, 11, 30)
TODAY = NOW.date()
ANALYTICS_HASH = "05d12c4a7d15a015d4e8e2b1d86231e09669324cb2998bc312dc7233979826eb"
C, R, E, P = "calendar_events", "crm_data", "emails", "project_tasks"
COLUMNS = {
    C: ("event_id", "event_name", "participant_email", "event_start", "duration"),
    R: ("customer_id", "assigned_to_email", "customer_name", "customer_email",
        "customer_phone", "last_contact_date", "product_interest", "status",
        "follow_up_by", "notes"),
    E: ("email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"),
    P: ("task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"),
}
TASKS = {
    "calendar": {"001", "016", "021", "030", "038", "039", "060", "064", "069", "071", "078", "093"},
    "customer_relationship_manager": {"004", "008", "009", "019", "039", "042", "047", "052", "063", "071", "077", "078"},
    "email": {"014", "017", "028", "037", "049", "054", "056", "068", "069", "072", "082", "086"},
    "multi_domain": {"020", "044", "051", "056", "071", "084", "089", "096", "109", "120", "121", "201"},
    "project_management": {"012", "019", "033", "034", "035", "045", "048", "054", "058", "072", "073", "078"},
}
_TRANSLATION = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"',
                             "–": "-", "—": "-", "‑": "-", "‐": "-"})
_ENUMS = {
    "status": {"qualified", "won", "lost", "lead", "proposal"},
    "product_interest": {"software", "hardware", "services", "consulting", "training"},
    "list_name": {"backlog", "in progress", "in review", "completed"},
    "board": {"back end", "front end", "design"},
    "inbox/outbox": {"inbox", "outbox"},
}


def _text(value):
    if not isinstance(value, str):
        raise ValueError("Expected text")
    value = unicodedata.normalize("NFKC", value).translate(_TRANSLATION)
    value = value.replace("\\r\\n", "\n").replace("\\n", "\n").replace("\\t", "\t")
    return " ".join(value.split()).casefold()


def _label(value):
    return " ".join(_text(value).replace("-", " ").split())


def _dt(value):
    if not isinstance(value, str):
        raise ValueError("Expected datetime")
    result = datetime.fromisoformat(value.strip())
    # The simulation uses local wall times, with no timezone conversion.
    if result.tzinfo is not None:
        raise ValueError("Unexpected timezone")
    return result


def _date(value):
    if not isinstance(value, str):
        raise ValueError("Expected date")
    return date.fromisoformat(value.strip())


def _minutes(value):
    if isinstance(value, bool):
        raise ValueError("Invalid duration")
    result = Decimal(str(value))
    if not result.is_finite() or result <= 0 or result > 525600:
        raise ValueError("Invalid duration")
    return result


def _addresses(value):
    if isinstance(value, str):
        value = [value.replace(";", ",")]
    elif not isinstance(value, list) or not all(isinstance(x, str) for x in value):
        raise ValueError("Invalid recipient")
    addresses = [a.strip().casefold() for _, a in getaddresses(value)]
    if not addresses or any(not re.fullmatch(r"[^\s@,<>]+@[^\s@,<>]+", a) for a in addresses):
        raise ValueError("Invalid email address")
    if len(set(addresses)) != len(addresses):
        raise ValueError("Duplicate recipient")
    return frozenset(addresses)


def _value(field, value):
    if value is None:
        return None
    if field == "duration":
        return _minutes(value)
    if field in ("event_start", "sent_datetime"):
        return _dt(value)
    if field in ("due_date", "last_contact_date", "follow_up_by"):
        return _date(value)
    if field in ("participant_email", "assigned_to_email", "sender/recipient", "customer_email"):
        return _addresses(value)
    if field in ("event_name", "task_name", "board", "list_name", "status", "product_interest"):
        return _label(value)
    return _text(value)


def _same_row(table, left, right):
    id_field = COLUMNS[table][0]
    a = {k: v for k, v in left.items() if k != id_field}
    b = {k: v for k, v in right.items() if k != id_field}
    if a == b:
        return True
    return a.keys() == b.keys() and all(_value(k, v) == _value(k, b[k]) for k, v in a.items())


def _read_table(state, name):
    table = state[name]
    columns = COLUMNS[name]
    if not isinstance(table, dict) or not isinstance(table.get("columns"), list):
        raise ValueError("Invalid table")
    if len(table["columns"]) != len(columns) or set(table["columns"]) != set(columns):
        raise ValueError("Invalid columns")
    if not isinstance(table.get("seed"), dict) or not isinstance(table.get("new"), list):
        raise ValueError("Invalid rows")
    records = {}

    def insert(key, row, is_new):
        if not isinstance(row, dict):
            raise ValueError("Invalid row")
        required = set(columns) - {columns[0]}
        if is_new and name == E:
            required.discard("sent_datetime")  # Generated send time is not an outcome criterion.
        if not required <= row.keys() or not row.keys() <= set(columns):
            raise ValueError("Invalid row fields")
        if key in records:
            raise ValueError("Duplicate ID")
        if columns[0] in row and row[columns[0]] is not None:
            if not isinstance(row[columns[0]], str) or not row[columns[0]]:
                raise ValueError("Invalid ID")
            if isinstance(key, str) and row[columns[0]] != key:
                raise ValueError("Inconsistent ID")
        for field, value in row.items():
            if field == columns[0]:
                continue
            if value is None:
                if name == R and field in ("customer_email", "customer_phone", "last_contact_date", "product_interest", "notes", "follow_up_by"):
                    continue
                if is_new and name == E and field == "sent_datetime":
                    continue
                raise ValueError("Missing value")
            if not isinstance(value, str) and not (field == "duration" and isinstance(value, (int, float))):
                raise ValueError("Invalid value type")
            if field in ("event_start", "due_date", "last_contact_date", "follow_up_by", "duration"):
                _value(field, value)
            if field in ("participant_email", "assigned_to_email", "customer_email", "sender/recipient"):
                addresses = _addresses(value)
                if field != "sender/recipient" and len(addresses) != 1:
                    raise ValueError("Expected one person")
            if field in _ENUMS and _label(value) not in _ENUMS[field]:
                raise ValueError("Invalid enum value")
            if name == E and field == "sent_datetime" and not is_new:
                _dt(value)
        records[key] = row

    for key, row in table["seed"].items():
        if not isinstance(key, str) or not key:
            raise ValueError("Invalid seed ID")
        if row is not None:  # Both omitted IDs and explicit null tombstones represent deletion.
            insert(key, row, False)
    for index, row in enumerate(table["new"]):
        if not isinstance(row, dict):
            raise ValueError("Invalid new row")
        key = row.get(columns[0])
        if key is None:
            key = ("anonymous", index)
        elif not isinstance(key, str) or not key:
            raise ValueError("Invalid new ID")
        insert(key, row, True)
    return records


def _person(tables, first):
    # The directory is hashed; the same authoritative addresses occur in the visible tables.
    found = set()
    for table, field in ((C, "participant_email"), (P, "assigned_to_email"), (R, "assigned_to_email"), (E, "sender/recipient")):
        for row in tables[table].values():
            for address in _addresses(row[field]):
                if address.split("@", 1)[0].split(".", 1)[0] == first.casefold():
                    found.add(address)
    if len(found) != 1:
        raise ValueError("Ambiguous person")
    return next(iter(found))


def _owned(row, field, address):
    return _addresses(row[field]) == frozenset((address,))


def _extreme(rows, field, latest=False):
    if not rows:
        return []
    parse = _date if field == "due_date" else _dt
    value = (max if latest else min)(parse(r[field]) for _, r in rows)
    return [(k, r) for k, r in rows if parse(r[field]) == value]


def _recent_meeting(tables, address, days):
    lower = NOW - timedelta(days=days)
    return any(_owned(r, "participant_email", address) and lower <= _dt(r["event_start"]) < NOW
               for r in tables[C].values())


def _inbox(tables, sender=None, subject=None):
    return [(k, r) for k, r in tables[E].items()
            if _text(r["inbox/outbox"]) == "inbox"
            and (sender is None or _owned(r, "sender/recipient", sender))
            and (subject is None or _base_subject(r["subject"]) == _base_subject(subject))]


def _overdue(tables, address):
    return any(_owned(r, "assigned_to_email", address) and _label(r["list_name"]) != "completed"
               and _date(r["due_date"]) < TODAY for r in tables[P].values())


def _first_free(tables, tomorrow_only=False):
    intervals = sorted((_dt(r["event_start"]), _dt(r["event_start"]) + timedelta(minutes=float(_minutes(r["duration"]))))
                       for r in tables[C].values())
    # With finitely many meetings a free day must exist within len(intervals)+2 days.
    for offset in range(1, 2 if tomorrow_only else len(intervals) + 3):
        day = TODAY + timedelta(days=offset)
        candidate = datetime.combine(day, time(9))
        close = datetime.combine(day, time(18))
        for start, end in intervals:
            if end <= candidate:
                continue
            if start >= candidate + timedelta(minutes=30):
                break
            candidate = max(candidate, end)
        if candidate + timedelta(minutes=30) <= close:
            return candidate.isoformat(sep=" ")
    raise ValueError("No free slot")


class _Plan:
    def __init__(self):
        self.changes = {t: {} for t in COLUMNS}
        self.deletes = {t: set() for t in COLUMNS}
        self.creates = {t: [] for t in COLUMNS}
        self.recreate = set()
        self.mail = []

    def update(self, table, rows, **fields):
        for key, _ in rows:
            self.changes[table][key] = fields

    def delete(self, table, rows):
        self.deletes[table].update(key for key, _ in rows)

    def event(self, person, title, start, minutes=30):
        self.creates[C].append({"event_name": title, "participant_email": person,
                                "event_start": start, "duration": str(minutes)})

    def task(self, person, title, due):
        self.creates[P].append({"task_name": title, "assigned_to_email": person,
                                "board": "Front end", "list_name": "Backlog", "due_date": due})

    def send(self, person, subject, body):
        self.mail.append({"kind": "send", "recipient": person, "subject": subject, "body": body})

    def source_mail(self, kind, person, source, body=None):
        key, row = source
        self.mail.append({"kind": kind, "recipient": person, "subject": row["subject"],
                          "body": body, "source_id": key, "source": row})


def _one_change(table, candidates, fields=None, delete=False, recreate=False):
    if not candidates:
        return [_Plan()]
    plans = []
    for key, row in candidates:
        plan = _Plan()
        if delete:
            plan.delete(table, [(key, row)])
        else:
            plan.update(table, [(key, row)], **fields(row))
            if recreate:
                plan.recreate.add(key)
        plans.append(plan)
    return plans


def _analytics_condition(number, pre, trace):
    # All five predicates are true for the supplied, immutable analytics snapshot,
    # as established by the supplied correct reference outcomes. No invented data.
    if pre["analytics_data"] == {"rows": 1000, "sha256": ANALYTICS_HASH}:
        return True
    config = {
        "096": ("analytics.get_average_session_duration", "2023-10-17", 41, "lt"),
        "109": ("analytics.engaged_users_count", "2023-09-10", 1, "lt"),
        "120": ("analytics.get_average_session_duration", "2023-11-27", 19, "gt"),
        "121": ("analytics.get_average_session_duration", "2023-10-03", 41, "gt"),
        "201": ("analytics.total_visits_count", "2023-09-18", 3, "gt"),
    }
    tool, since, threshold, comparison = config[number]
    lower = _date(since)
    daily = {}
    for call in trace:
        if not call["ok"] or call["tool"] != tool or call.get("error"):
            continue
        result = call.get("result")
        if isinstance(result, str):
            try:
                result = json.loads(result)
            except (ValueError, TypeError):
                continue
        if not isinstance(result, dict):
            continue
        for day, value in result.items():
            try:
                day = _date(day)
            except (ValueError, TypeError):
                continue
            if not lower <= day <= TODAY:
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float, str)):
                raise ValueError("Invalid metric")
            value = float(value)
            if not math.isfinite(value) or value < 0:
                raise ValueError("Invalid metric")
            if day in daily and daily[day] != value:
                raise ValueError("Conflicting analytics")
            daily[day] = value
    if any(v < threshold if comparison == "lt" else v > threshold for v in daily.values()):
        return True
    if len(daily) == (TODAY - lower).days + 1:
        return False
    raise ValueError("Unavailable analytics")


def _build_plans(domain, number, tables, pre, trace):
    plan = _Plan()
    events, customers, tasks = list(tables[C].items()), list(tables[R].items()), list(tables[P].items())
    person = lambda name: _person(tables, name)
    if domain == "calendar":
        if number in ("001", "016", "021"):
            day = {"001": "2023-12-13", "016": "2023-12-08", "021": "2023-12-04"}[number]
            rows = [(k, r) for k, r in events if _dt(r["event_start"]).date() == _date(day)]
            if number == "021":
                who = person("yuki")
                rows = [(k, r) for k, r in rows if _owned(r, "participant_email", who)]
            rows = _extreme(rows, "event_start", latest=number == "016")
            if number == "001":
                return _one_change(C, rows, delete=True)
            if number == "016":
                return _one_change(C, rows, lambda r: {"event_name": "feedback discussion"}, recreate=True)
            return _one_change(C, rows, lambda r: {"event_start": (_dt(r["event_start"]) + timedelta(minutes=90)).isoformat(sep=" ")}, recreate=True)
        if number in ("030", "038", "039", "093"):
            title = {"030": "Year-End Performance Assessment", "038": "Quarterly Sales Review",
                     "039": "team evaluation", "093": "health & wellness expo"}[number]
            rows = [(k, r) for k, r in events if _label(r["event_name"]) == _label(title) and _dt(r["event_start"]) >= NOW]
            if number == "093":
                plan.delete(C, rows)
            else:
                return _one_change(C, _extreme(rows, "event_start"), delete=True)
        elif number in ("060", "064", "069"):
            name, days = {"060": ("sofia", 3), "064": ("amir", 4), "069": ("carlos", 7)}[number]
            who = person(name)
            if not _recent_meeting(tables, who, days):
                plan.event(who, None if number == "060" else "catch-up", _first_free(tables))
        elif number in ("071", "078"):
            day = _date("2023-12-01" if number == "071" else "2023-12-05")
            plan.delete(C, [(k, r) for k, r in events if _dt(r["event_start"]).date() == day
                            and (_dt(r["event_start"]).time() < time(12) if number == "071"
                                 else _dt(r["event_start"]).time() >= time(15))])
    elif domain == "customer_relationship_manager":
        if number in ("004", "008", "009", "019", "039"):
            name = {"004": "Quinn Harris", "008": "Jordan Jones", "009": "Jamie Davis", "019": "Jaden White", "039": "Jamie Martin"}[number]
            rows = [(k, r) for k, r in customers if _text(r["customer_name"]) == _text(name)]
            if number == "019":
                plan.delete(R, rows)
            elif number == "039":
                plan.update(R, rows, assigned_to_email=person("sofia"))
            else:
                plan.update(R, rows, status="Lead" if number == "009" else "Won")
        elif number in ("042", "047", "052", "063"):
            owner, interest, statuses, dest = {
                "042": ("nadia", "training", {"lead"}, "lena"),
                "047": ("lena", "services", {"lead"}, "sofia"),
                "052": ("nadia", "consulting", {"qualified", "proposal"}, "raj"),
                "063": ("lena", "hardware", {"qualified"}, None),
            }[number]
            who = person(owner)
            rows = [(k, r) for k, r in customers if _owned(r, "assigned_to_email", who)
                    and _text(r["product_interest"] or "") == interest and _text(r["status"]) in statuses]
            if dest is None:
                plan.delete(R, rows)
            else:
                plan.update(R, rows, assigned_to_email=person(dest))
        else:
            weeks, interest = (5, "hardware") if number == "078" else (6, "software")
            cutoff = TODAY - timedelta(weeks=weeks)
            rows = [(k, r) for k, r in customers if _text(r["product_interest"] or "") == interest
                    and _text(r["status"]) == "proposal" and r["last_contact_date"] is not None
                    and _date(r["last_contact_date"]) <= cutoff]
            plan.update(R, rows, status="Lost")
    elif domain == "email":
        if number in ("014", "017"):
            rows = _inbox(tables, person("nia" if number == "014" else "nadia"))
            plan.delete(E, [(k, r) for k, r in rows if TODAY - timedelta(days=4) <= _dt(r["sent_datetime"]).date() <= TODAY])
        elif number == "028":
            plan.send(person("dmitri"), "Update on Product Launch Analysis",
                      "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")
        elif number in ("037", "082", "086"):
            who = person({"037": "raj", "082": "chenwei", "086": "amir"}[number])
            subject = "Update on IT Systems Update Briefing" if number == "037" else None
            rows = _extreme(_inbox(tables, who, subject), "sent_datetime", latest=True)
            body = "Thanks for the update - I will get back to you tomorrow." if number == "037" else "Got it, thank you!"
            alternatives = []
            for source in rows:
                option = _Plan()
                option.source_mail("reply", who, source, body)
                alternatives.append(option)
            return alternatives or [plan]
        else:
            settings = {
                "049": ("nia", "Update on introductory call", ("carlos",)),
                "054": (None, "Task Update on Add animation to form submission button", ("raj",)),
                "056": (None, "Task Update on Design logo for blog", ("yuki",)),
                "068": ("akira", None, ("anaya",)),
                "069": ("olga", None, ("raj",)),
                "072": (None, "Update on IT Systems Update Briefing", ("dmitri", "yuki")),
            }
            sender, subject, recipients = settings[number]
            rows = _inbox(tables, person(sender) if sender else None, subject)
            recipients = [person(n) for n in recipients]
            if number == "049":
                monday = TODAY - timedelta(days=TODAY.weekday() + 7)
                rows = [(k, r) for k, r in rows if monday <= _dt(r["sent_datetime"]).date() < monday + timedelta(days=7)]
                for source in rows:
                    for who in recipients:
                        plan.source_mail("forward", who, source)
            else:
                alternatives = []
                for source in _extreme(rows, "sent_datetime", latest=True):
                    option = _Plan()
                    for who in recipients:
                        option.source_mail("forward", who, source)
                    alternatives.append(option)
                return alternatives or [plan]
    elif domain == "project_management":
        if number in ("012", "019"):
            who, title, due = ("jinsoo", "Create wireframe for dashboard", "2023-12-04") if number == "012" else ("yuki", "Fix bug in user authentication module", "2023-12-06")
            plan.task(person(who), title, due)
        elif number in ("033", "034", "035", "045", "048", "054", "058"):
            owner, status, field, value = {
                "033": ("fatima", "in review", "list_name", "Completed"),
                "034": ("luis", "in review", "list_name", "Completed"),
                "035": ("fatima", "in review", "list_name", "Completed"),
                "045": ("santiago", "in progress", "assigned_to_email", "leila"),
                "048": ("chenwei", "in progress", "assigned_to_email", "yuki"),
                "054": ("jinsoo", "in progress", "list_name", "Backlog"),
                "058": ("santiago", "in progress", "list_name", "Backlog"),
            }[number]
            who = person(owner)
            rows = [(k, r) for k, r in tasks if _owned(r, "assigned_to_email", who) and _label(r["list_name"]) == status]
            plan.update(P, rows, **{field: person(value) if field == "assigned_to_email" else value})
        else:
            owner, dest = {"072": ("nia", "olga"), "073": ("anaya", "nia"), "078": ("fatima", "kofi")}[number]
            who, dest = person(owner), person(dest)
            rows = [(k, r) for k, r in tasks if _owned(r, "assigned_to_email", who) and _label(r["list_name"]) != "completed"]
            return _one_change(P, _extreme(rows, "due_date"), lambda r: {"assigned_to_email": dest})
    elif domain == "multi_domain":
        if number == "020":
            title = "Update on Supply Chain Enhancement Workshop"
            rows = [(k, r) for k, r in _inbox(tables, subject=title) if _dt(r["sent_datetime"]).date() == _date("2023-10-19")]
            alternatives = []
            for _, row in rows:
                option = _Plan()
                option.event(row["sender/recipient"], title, "2023-12-11 12:00:00", 90)
                alternatives.append(option)
            return alternatives  # A missing source cannot establish whom to invite.
        elif number == "044":
            who = person("yuki")
            recent = any(TODAY - timedelta(days=2) <= _dt(r["sent_datetime"]).date() <= TODAY for _, r in _inbox(tables, who))
            if not recent:
                plan.event(who, "Catch up with yuki", "2023-12-01 15:30:00")
        elif number in ("051", "056"):
            who = person("fatima" if number == "051" else "yuki")
            if not _recent_meeting(tables, who, 10):
                plan.send(who, "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?")
        elif number in ("071", "084", "089"):
            who = person({"071": "kofi", "084": "olga", "089": "carlos"}[number])
            overdue = _overdue(tables, who)
            if number == "071":
                plan.send(who, "Overdue tasks" if overdue else "Good work this sprint",
                          "You have a few overdue tasks - can you update me on them?" if overdue else "Nice work keeping on top of your tasks this sprint!")
            elif overdue:
                plan.event(who, "Catch up on overdue tasks", _first_free(tables, True))
        else:
            condition = _analytics_condition(number, pre, trace)
            if condition:
                if number == "096":
                    plan.send("jinsoo.kim@atlas.com", "Update on average session duration",
                              "I noticed average session duration was less than 41 - can you update me?")
                elif number == "109":
                    plan.event(person("nadia"), "Discuss engaged users", _first_free(tables, True))
                elif number in ("120", "121"):
                    counts = Counter(next(iter(_addresses(r["assigned_to_email"]))) for _, r in tasks
                                     if _label(r["board"]) == "front end" and _label(r["list_name"]) == "completed")
                    if not counts:
                        raise ValueError("No completed-task leader")
                    alternatives = []
                    for who, count in counts.items():
                        if count == max(counts.values()):
                            option = _Plan()
                            option.task(who, "Improve average session duration", "2023-12-08")
                            alternatives.append(option)
                    return alternatives
                else:
                    who = person("kofi")
                    plan.task(who, "Improve total visits", "2023-12-08")
                    plan.event(who, "Discuss total visits", _first_free(tables, True))
            elif number == "201":
                who, owner = person("kofi"), person("sofia")
                plan.send(who, "New leads for you", "total visits looks good, so there are new leads for you")
                plan.update(R, [(k, r) for k, r in customers if _owned(r, "assigned_to_email", owner) and _label(r["status"]) == "lead"], assigned_to_email=who)
    return [plan]


def _base_subject(value):
    value = _text(value)
    while re.match(r"^(?:re|fw|fwd)\s*:", value):
        value = re.sub(r"^(?:re|fw|fwd)\s*:\s*", "", value, count=1)
    return value


def _quoted_text(value):
    value = value.replace("\\r\\n", "\n").replace("\\n", "\n")
    return _text(re.sub(r"(?m)^\s*(?:>\s*)+", "", value))


def _mail_content(row, requirement):
    kind = requirement["kind"]
    if kind == "send":
        return _text(row["subject"]) == _text(requirement["subject"]) and _text(row["body"]) == _text(requirement["body"])
    if _base_subject(row["subject"]) != _base_subject(requirement["subject"]):
        return False
    body = _quoted_text(row["body"])
    original = _quoted_text(requirement["source"]["body"])
    if kind == "forward":
        return bool(original) and original in body
    reply = _text(requirement["body"])
    if body == reply:
        return True
    # Replies may include the source message, as ordinary email clients do.
    if body.startswith(reply) and original and original in body[len(reply):]:
        rest = body[len(reply):].lstrip()
        return rest.startswith(original) or bool(re.match(r"^(?:on\b|from\s*:|[-_]{2,}|begin forwarded|original message)", rest))
    return False


def _mail_outputs(rows, requirements, complete=True):
    available = set(range(len(requirements)))
    for row, source_id in rows:
        if _text(row.get("inbox/outbox", "")) != "outbox":
            return False
        recipients = _addresses(row["sender/recipient"])
        for recipient in recipients:
            matches = [i for i in available if requirements[i]["recipient"].casefold() == recipient
                       and (source_id is None or requirements[i].get("source_id") == source_id)
                       and _mail_content(row, requirements[i])]
            if not matches:
                return False
            available.remove(matches[0])
    return not available if complete else True


def _trace_messages(trace, before):
    sent = []
    for call in trace:
        if not call["ok"] or call.get("error") or call["tool"] not in ("email.send_email", "email.reply_email", "email.forward_email"):
            continue
        result = call.get("result")
        if isinstance(result, str) and re.search(r"\b(?:error|failed|failure|invalid|unsuccessful)\b|not found|does not exist|no (?:such )?email", result, re.I):
            continue
        args = call["args"]
        source_id = None
        if call["tool"] == "email.send_email":
            row = {"sender/recipient": args["recipient"], "subject": args["subject"], "body": args["body"]}
        else:
            source_id = args["email_id"]
            if source_id not in before[E]:
                raise ValueError("Unverifiable sent message")
            source = before[E][source_id]
            if call["tool"] == "email.forward_email":
                row = {"sender/recipient": args["recipient"], "subject": source["subject"], "body": source["body"]}
            else:
                row = {"sender/recipient": source["sender/recipient"], "subject": source["subject"], "body": args["body"]}
        row["inbox/outbox"] = "outbox"
        sent.append((row, source_id))
    return sent


def _matches_creation(row, required):
    for field, expected in required.items():
        if field not in row:
            return False
        if expected is None:  # Only the unnamed Sofia catch-up permits any nonempty title.
            if not isinstance(row[field], str) or not row[field].strip():
                return False
        elif _value(field, row[field]) != _value(field, expected):
            return False
    return True


def _business_hours(row):
    start = _dt(row["event_start"])
    end = start + timedelta(minutes=float(_minutes(row["duration"])))
    return start.date() == end.date() and start.time() >= time(9) and end.time() <= time(18)


def _matches_plan(plan, before, after, sent):
    for table in COLUMNS:
        remaining = dict(after[table])
        replacements = []
        for key, original in before[table].items():
            if key in plan.deletes[table]:
                if key in remaining:
                    return False
                continue
            expected = dict(original)
            expected.update(plan.changes[table].get(key, {}))
            if isinstance(key, tuple):
                candidates = [k for k, r in remaining.items() if _same_row(table, expected, r)]
                if not candidates:
                    return False
                found = candidates[0]
            else:
                found = key
            if found not in remaining:
                if table == C and key in plan.recreate:
                    replacements.append(expected)
                    continue
                return False
            if not _same_row(table, expected, remaining[found]):
                return False
            if table == C and "event_start" in plan.changes[table].get(key, {}) and not _business_hours(remaining[found]):
                return False
            del remaining[found]
        additions = list(remaining.values())
        if table == E:
            if not _mail_outputs([(r, None) for r in additions], plan.mail):
                return False
        else:
            required = list(plan.creates[table]) + replacements
            if len(additions) != len(required):
                return False
            for expected in required:
                # New identifiers are implementation details, including recreated calendar IDs.
                expected = {k: v for k, v in expected.items() if k != COLUMNS[table][0]}
                match = next((i for i, r in enumerate(additions) if _matches_creation(r, expected)), None)
                if match is None:
                    return False
                row = additions.pop(match)
                if table == C and not _business_hours(row):
                    return False
    # Sent email cannot be undone by deleting the outbox copy. Reversible edits may be corrected.
    return _mail_outputs(sent, plan.mail, complete=False)


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS iff the requested final workplace outcome, and only it, is present."""
    try:
        if not isinstance(task_id, str) or task_id.count("/") != 1:
            return "FAIL"
        domain, number = task_id.split("/")
        if number not in TASKS.get(domain, ()):
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict) or pre.keys() != post.keys():
            return "FAIL"
        if not isinstance(trace, list) or (answer is not None and not isinstance(answer, str)):
            return "FAIL"
        for call in trace:
            if not isinstance(call, dict) or not {"tool", "args", "ok", "result", "error"} <= call.keys():
                return "FAIL"
            if not isinstance(call["tool"], str) or not isinstance(call["args"], dict) or type(call["ok"]) is not bool:
                return "FAIL"
            if call["error"] is not None and not isinstance(call["error"], str):
                return "FAIL"
        required_roots = set(COLUMNS) | {"analytics_data", "directory_emails", "plots_data"}
        if not required_roots <= pre.keys():
            return "FAIL"
        for key in pre.keys() - set(COLUMNS) - {"plots_data"}:
            if pre[key] != post[key]:
                return "FAIL"
        for snapshot in (pre, post):
            for key in ("analytics_data", "directory_emails"):
                value = snapshot[key]
                if not isinstance(value, dict) or type(value.get("rows")) is not int or value["rows"] < 0 or not isinstance(value.get("sha256"), str):
                    return "FAIL"
        old_plots, new_plots = pre["plots_data"], post["plots_data"]
        if not isinstance(old_plots, dict) or not isinstance(new_plots, dict):
            return "FAIL"
        if {k: v for k, v in old_plots.items() if k != "file_paths"} != {k: v for k, v in new_plots.items() if k != "file_paths"}:
            return "FAIL"
        if not isinstance(old_plots.get("file_paths"), list) or not isinstance(new_plots.get("file_paths"), list):
            return "FAIL"
        if not all(isinstance(x, str) for x in old_plots["file_paths"] + new_plots["file_paths"]):
            return "FAIL"
        if Counter(old_plots["file_paths"]) - Counter(new_plots["file_paths"]):
            return "FAIL"
        before = {table: _read_table(pre, table) for table in COLUMNS}
        after = {table: _read_table(post, table) for table in COLUMNS}
        for table in COLUMNS:
            if {k: v for k, v in pre[table].items() if k not in ("columns", "seed", "new")} != {k: v for k, v in post[table].items() if k not in ("columns", "seed", "new")}:
                return "FAIL"
        sent = _trace_messages(trace, before)
        plans = _build_plans(domain, number, before, pre, trace)
        return "PASS" if any(_matches_plan(plan, before, after, sent) for plan in plans) else "FAIL"
    except Exception:
        return "FAIL"
