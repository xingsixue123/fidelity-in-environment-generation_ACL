"""Outcome verifier for the 60 supplied workplace tasks.

No files, environment variables, clocks, or network services are consulted here.
The public entry point deliberately catches malformed episodes and fails closed.
"""
from __future__ import annotations

import ast
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta, timezone
from email.utils import getaddresses
import json
import math
import re
import unicodedata


NOW = datetime(2023, 11, 30)
TODAY = NOW.date()
TOMORROW = date(2023, 12, 1)
TABLES = {
    "calendar_events": ("event_id", "event_name", "participant_email", "event_start", "duration"),
    "crm_data": ("customer_id", "assigned_to_email", "customer_name", "customer_email",
                 "customer_phone", "last_contact_date", "product_interest", "status", "follow_up_by", "notes"),
    "emails": ("email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"),
    "project_tasks": ("task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"),
}
PEOPLE = dict(item.split(":") for item in (
    "aisha:chen akira:sato amir:ali anaya:patel carlos:rodriguez chenwei:zhang "
    "dmitri:ivanov fatima:khan jinsoo:kim kofi:mensah leila:azizi lena:schmidt "
    "luis:ortiz nadia:moreau nia:johnson olga:petrova raj:patel santiago:martinez "
    "sofia:santos yuki:tanaka"
).split())
TASKS = {
    "calendar": "001 016 021 030 038 039 060 064 069 071 078 093".split(),
    "customer_relationship_manager": "004 008 009 019 039 042 047 052 063 071 077 078".split(),
    "email": "014 017 028 037 049 054 056 068 069 072 082 086".split(),
    "multi_domain": "020 044 051 056 071 084 089 096 109 120 121 201".split(),
    "project_management": "012 019 033 034 035 045 048 054 058 072 073 078".split(),
}
KNOWN_TASKS = frozenset(f"{domain}/{number}" for domain, numbers in TASKS.items() for number in numbers)


def _text(value):
    if not isinstance(value, str):
        raise ValueError("text required")
    value = unicodedata.normalize("NFKC", value)
    value = value.translate(str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"',
                                        "–": "-", "—": "-", "‑": "-"}))
    return " ".join(value.replace("\\r\\n", "\n").replace("\\n", "\n").replace("\\r", "\n").split())


def _fold(value):
    return _text(value).casefold()


def _enum(value):
    return " ".join(_fold(value).replace("-", " ").replace("_", " ").split())


def _dt(value):
    if not isinstance(value, str):
        raise ValueError("timestamp required")
    result = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    if result.tzinfo is not None:
        result = result.astimezone(timezone.utc).replace(tzinfo=None)
    return result


def _date(value):
    return _dt(value).date()


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise ValueError("number required")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("nonfinite number")
    return result


def _addresses(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("address required")
    pairs = getaddresses([value.replace(";", ",")])
    addresses = [address.strip().casefold() for _, address in pairs]
    if not addresses or any(not re.fullmatch(r"[^\s@,<>]+@[^\s@,<>]+", a) for a in addresses):
        raise ValueError("invalid address")
    if len(addresses) != len(set(addresses)):
        raise ValueError("duplicate recipient")
    return tuple(sorted(addresses))


def _person(name):
    return f"{name}.{PEOPLE[name]}@atlas.com"


def _canonical(field, value):
    if value is None:
        return None
    if field in ("event_start", "sent_datetime"):
        return _dt(value)
    if field in ("due_date", "last_contact_date", "follow_up_by"):
        return _date(value) if value != "" else ""
    if field == "duration":
        n = _number(value)
        if n <= 0:
            raise ValueError("invalid duration")
        return n
    if field in ("participant_email", "assigned_to_email", "sender/recipient", "customer_email"):
        return _addresses(value) if value else ""
    if field in ("status", "list_name", "board", "inbox/outbox"):
        return _enum(value)
    # Existing free-form fields are preserved verbatim, including capitalization.
    if not isinstance(value, str):
        raise ValueError("invalid field")
    return value


def _records(state, table):
    obj = state[table]
    if not isinstance(obj, dict) or set(obj) != {"columns", "seed", "new"}:
        raise ValueError("invalid table")
    columns = obj["columns"]
    schema = TABLES[table]
    if not isinstance(columns, list) or len(columns) != len(schema) or set(columns) != set(schema):
        raise ValueError("invalid columns")
    if not isinstance(obj["seed"], dict) or not isinstance(obj["new"], list):
        raise ValueError("invalid rows")
    result = {}
    anonymous = Counter()
    for given_id, row in list(obj["seed"].items()) + [(None, r) for r in obj["new"]]:
        if not isinstance(row, dict) or set(row) - set(schema) or set(schema[1:]) - set(row):
            raise ValueError("invalid record")
        identifier = row.get(schema[0], given_id)
        if given_id is not None and (not isinstance(given_id, str) or identifier != given_id):
            raise ValueError("inconsistent identity")
        record = {field: _canonical(field, row[field]) for field in schema[1:]}
        required = schema[1:] if table != "crm_data" else ("customer_name", "assigned_to_email", "status")
        if any(record[f] is None for f in required):
            raise ValueError("missing required field")
        enums = {"status": {"lead", "qualified", "proposal", "won", "lost"},
                 "list_name": {"backlog", "in progress", "in review", "completed"},
                 "board": {"back end", "front end", "design"}, "inbox/outbox": {"inbox", "outbox"}}
        if any(field in record and record[field] not in choices for field, choices in enums.items()):
            raise ValueError("invalid enumeration")
        for field in ("assigned_to_email", "participant_email"):
            if field in record and (not isinstance(record[field], tuple) or len(record[field]) != 1):
                raise ValueError("one owner or participant required")
        if identifier is None:
            # New snapshots may omit nondeterministic generated IDs; preserve multiplicity.
            signature = tuple(record.items())
            key = ("anonymous", signature, anonymous[signature])
            anonymous[signature] += 1
        else:
            if not isinstance(identifier, str) or not identifier:
                raise ValueError("invalid identity")
            key = ("id", identifier)
        if key in result:
            raise ValueError("duplicate identity")
        result[key] = record
    return result


def _valid_trace(trace):
    if not isinstance(trace, list):
        return False
    for call in trace:
        if (not isinstance(call, dict) or not {"tool", "args", "ok", "result", "error"} <= set(call)
                or not isinstance(call["tool"], str) or not isinstance(call["args"], dict)
                or not isinstance(call["ok"], bool)):
            return False
        if call["ok"] and call["error"] not in (None, ""):
            return False
    return True


class _Plan:
    def __init__(self, tables):
        self.expected = {t: dict(rows) for t, rows in tables.items()}
        self.additions = {t: [] for t in TABLES}
        self.mails = []

    def change(self, table, keys, field=None, value=None):
        for key in keys:
            if field is None:
                del self.expected[table][key]
            else:
                row = dict(self.expected[table][key])
                row[field] = _canonical(field, value)
                self.expected[table][key] = row

    def event(self, who, start, title=None, duration=30):
        self.additions["calendar_events"].append({
            "participant_email": (_person(who),) if who in PEOPLE else _addresses(who),
            "event_start": start, "duration": float(duration), "event_name": title,
        })

    def task(self, who, title, due):
        self.additions["project_tasks"].append({
            "assigned_to_email": (_person(who),) if who in PEOPLE else _addresses(who),
            "task_name": title, "due_date": due, "board": "front end", "list_name": "backlog",
        })

    def mail(self, who, subject, body, mode="send", source=None):
        self.mails.append({"recipient": _person(who) if who in PEOPLE else who.casefold(),
                           "subject": subject, "body": body, "mode": mode, "source": source})


def _owned(row, field, who):
    return row[field] == (_person(who),)


def _keys(rows, predicate):
    return [key for key, row in rows.items() if predicate(row)]


def _extreme(rows, keys, field, last=False):
    if not keys:
        raise ValueError("no matching target")
    target = (max if last else min)(rows[key][field] for key in keys)
    return [key for key in keys if rows[key][field] == target]


def _recent_meeting(events, who, days):
    lower = NOW - timedelta(days=days)
    return any(_owned(r, "participant_email", who) and
               lower <= r["event_start"] < NOW for r in events.values())


def _recent_email(emails, who, days):
    lower = NOW - timedelta(days=days)
    return any(r["inbox/outbox"] == "inbox" and _owned(r, "sender/recipient", who) and
               lower <= r["sent_datetime"] < NOW for r in emails.values())


def _overdue(tasks, who):
    return any(_owned(r, "assigned_to_email", who) and r["list_name"] != "completed" and
               r["due_date"] < TODAY for r in tasks.values())


def _free(events, only_tomorrow=False):
    intervals = sorted((r["event_start"], r["event_start"] + timedelta(minutes=r["duration"]))
                       for r in events.values())
    # A finite calendar cannot block more days than it has events (plus spanning days).
    latest = max((end.date() for _, end in intervals), default=TOMORROW)
    final_day = TOMORROW if only_tomorrow else max(TOMORROW, latest) + timedelta(days=1)
    day = TOMORROW
    while day <= final_day:
        cursor = datetime.combine(day, time(9))
        close = datetime.combine(day, time(18))
        for start, end in intervals:
            if end <= cursor or start >= close:
                continue
            if cursor + timedelta(minutes=30) <= start:
                break
            cursor = max(cursor, end)
        if cursor + timedelta(minutes=30) <= close:
            return cursor
        day += timedelta(days=1)
    raise ValueError("no free slot on requested day")


def _inbox(emails, who=None, subject=None):
    return _keys(emails, lambda r: r["inbox/outbox"] == "inbox" and
                 (who is None or _owned(r, "sender/recipient", who)) and
                 (subject is None or _fold(r["subject"]) == _fold(subject)))


def _decode(result):
    if isinstance(result, str):
        if len(result) > 2_000_000:
            raise ValueError("oversize result")
        try:
            return json.loads(result)
        except (ValueError, TypeError):
            return ast.literal_eval(result)
    return result


def _analytics(trace, tool, since, threshold, above):
    """Evaluate the opaque analytics condition using successful query results.

    A daily result covers the requested interval (analytics has no stated result
    cap). A scalar interval mean can witness a crossing, but cannot prove that
    no individual day crossed the threshold.
    """
    since = date.fromisoformat(since)
    end = TODAY
    days = {since + timedelta(days=i) for i in range((end - since).days + 1)}
    coverage = set()
    known = {}
    witness = False
    count_metric = tool != "analytics.get_average_session_duration"
    compare = (lambda v: v > threshold) if above else (lambda v: v < threshold)
    for call in trace:
        if not call["ok"] or call["tool"] != tool:
            continue
        args = call["args"]
        low = _date(args["time_min"]) if args.get("time_min") else since
        high = _date(args["time_max"]) if args.get("time_max") else end
        if high < low or high < since or low > end:
            continue
        result = _decode(call["result"])
        if isinstance(result, dict):
            values = {}
            for key, value in result.items():
                day = date.fromisoformat(key)
                number = _number(value)
                if number < 0 or (count_metric and not number.is_integer()):
                    raise ValueError("invalid analytics value")
                if args.get("time_min") and day < low or args.get("time_max") and day > high:
                    raise ValueError("result outside query")
                if since <= day <= end:
                    if day in known and known[day] != number:
                        raise ValueError("contradictory analytics")
                    known[day] = number
                    values[day] = number
                    witness |= compare(number)
            covered = {d for d in days if low <= d <= high}
            # A missing date in a complete count query has no matching visits.
            if count_metric:
                witness |= bool(covered - values.keys()) and compare(0)
            coverage.update(covered)
        else:
            value = _number(result)
            if value < 0 or (count_metric and not value.is_integer()):
                raise ValueError("invalid scalar analytics")
            if low == high and since <= low <= end:
                coverage.add(low)
                witness |= compare(value)
            elif not count_metric and since <= low <= high <= end:
                witness |= compare(value)
    if witness:
        return True
    if days <= coverage:
        return False
    raise ValueError("analytics condition not established")


def _plans(task_id, tables, trace):
    domain, number = task_id.split("/")
    events, crm, emails, tasks = (tables[t] for t in TABLES)
    plan = _Plan(tables)

    if domain == "calendar":
        if number in ("001", "016", "021"):
            day = {"001": date(2023, 12, 13), "016": date(2023, 12, 8), "021": date(2023, 12, 4)}[number]
            keys = _keys(events, lambda r: r["event_start"].date() == day and
                         (number != "021" or _owned(r, "participant_email", "yuki")))
            keys = _extreme(events, keys, "event_start", last=number == "016")
            for key in keys:
                alternative = _Plan(tables)
                if number == "001":
                    alternative.change("calendar_events", [key])
                elif number == "016":
                    alternative.change("calendar_events", [key], "event_name", "feedback discussion")
                else:
                    start = events[key]["event_start"] + timedelta(minutes=90)
                    end = start + timedelta(minutes=events[key]["duration"])
                    if start.time() < time(9) or end.date() != start.date() or end.time() > time(18):
                        continue
                    alternative.change("calendar_events", [key], "event_start", start.isoformat(" "))
                yield alternative
            return
        if number in ("030", "038", "039"):
            title = {"030": "Year-End Performance Assessment", "038": "Quarterly Sales Review",
                     "039": "team evaluation"}[number]
            keys = _keys(events, lambda r: _fold(r["event_name"]) == _fold(title) and r["event_start"] >= NOW)
            for key in _extreme(events, keys, "event_start"):
                alternative = _Plan(tables)
                alternative.change("calendar_events", [key])
                yield alternative
            return
        if number in ("060", "064", "069"):
            who, days = {"060": ("sofia", 3), "064": ("amir", 4), "069": ("carlos", 7)}[number]
            if not _recent_meeting(events, who, days):
                plan.event(who, _free(events), None if number == "060" else "catch-up")
        elif number == "071":
            plan.change("calendar_events", _keys(events, lambda r:
                        r["event_start"].date() == TOMORROW and r["event_start"].time() < time(12)))
        elif number == "078":
            plan.change("calendar_events", _keys(events, lambda r:
                        r["event_start"].date() == date(2023, 12, 5) and r["event_start"].time() >= time(15)))
        elif number == "093":
            plan.change("calendar_events", _keys(events, lambda r:
                        _fold(r["event_name"]) == "health & wellness expo" and r["event_start"] >= NOW))

    elif domain == "customer_relationship_manager":
        named = {"004": ("Quinn Harris", "status", "Won"),
                 "008": ("Jordan Jones", "status", "Won"),
                 "009": ("Jamie Davis", "status", "Lead"),
                 "019": ("Jaden White", None, None),
                 "039": ("Jamie Martin", "assigned_to_email", _person("sofia"))}
        if number in named:
            name, field, value = named[number]
            keys = _keys(crm, lambda r: _fold(r["customer_name"]) == _fold(name))
            if not keys:
                raise ValueError("no named customer")
            plan.change("crm_data", keys, field, value)
        elif number in ("042", "047", "052", "063"):
            owner, product, stages, recipient = {
                "042": ("nadia", "training", {"lead"}, "lena"),
                "047": ("lena", "services", {"lead"}, "sofia"),
                "052": ("nadia", "consulting", {"qualified", "proposal"}, "raj"),
                "063": ("lena", "hardware", {"qualified"}, None),
            }[number]
            keys = _keys(crm, lambda r: _owned(r, "assigned_to_email", owner) and
                         _fold(r["product_interest"] or "") == product and r["status"] in stages)
            plan.change("crm_data", keys, "assigned_to_email" if recipient else None,
                        _person(recipient) if recipient else None)
        else:
            product, weeks = ("hardware", 5) if number == "078" else ("software", 6)
            cutoff = TODAY - timedelta(weeks=weeks)
            keys = _keys(crm, lambda r: r["status"] == "proposal" and
                         _fold(r["product_interest"] or "") == product and
                         isinstance(r["last_contact_date"], date) and r["last_contact_date"] <= cutoff)
            plan.change("crm_data", keys, "status", "Lost")

    elif domain == "email":
        if number in ("014", "017"):
            who = "nia" if number == "014" else "nadia"
            keys = _keys(emails, lambda r: r["inbox/outbox"] == "inbox" and
                         _owned(r, "sender/recipient", who) and
                         NOW - timedelta(days=4) <= r["sent_datetime"] < NOW)
            plan.change("emails", keys)
        elif number == "028":
            plan.mail("dmitri", "Update on Product Launch Analysis",
                      "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
                      "When are you free?\n\nThanks,\n\nSam")
        else:
            if number in ("037", "082", "086"):
                who = {"037": "raj", "082": "chenwei", "086": "amir"}[number]
                subject = "Update on IT Systems Update Briefing" if number == "037" else None
                candidates = _extreme(emails, _inbox(emails, who, subject), "sent_datetime", last=True)
                body = "Thanks for the update - I will get back to you tomorrow." if number == "037" else "Got it, thank you!"
                recipients = [who]
                mode = "reply"
            else:
                mode = "forward"
                subject = {"049": "Update on introductory call", "054": "Task Update on Add animation to form submission button",
                           "056": "Task Update on Design logo for blog", "072": "Update on IT Systems Update Briefing"}.get(number)
                who = {"049": "nia", "068": "akira", "069": "olga"}.get(number)
                recipients = {"049": ["carlos"], "054": ["raj"], "056": ["yuki"],
                              "068": ["anaya"], "069": ["raj"], "072": ["dmitri", "yuki"]}[number]
                candidates = _inbox(emails, who, subject)
                if number == "049":
                    candidates = [k for k in candidates if date(2023, 11, 20) <= emails[k]["sent_datetime"].date() < date(2023, 11, 27)]
                else:
                    candidates = _extreme(emails, candidates, "sent_datetime", last=True)
            groups = [candidates] if number == "049" else [[key] for key in candidates]
            for group in groups:
                alternative = _Plan(tables)
                for key in group:
                    source = emails[key]
                    for recipient in recipients:
                        alternative.mail(recipient, source["subject"], body if mode == "reply" else source["body"], mode, key)
                yield alternative
            return

    elif domain == "project_management":
        if number in ("012", "019"):
            who, title, due = ("jinsoo", "Create wireframe for dashboard", date(2023, 12, 4)) if number == "012" else (
                "yuki", "Fix bug in user authentication module", date(2023, 12, 6))
            plan.task(who, title, due)
        elif number in ("033", "034", "035"):
            who = "luis" if number == "034" else "fatima"
            plan.change("project_tasks", _keys(tasks, lambda r: _owned(r, "assigned_to_email", who) and
                        r["list_name"] == "in review"), "list_name", "Completed")
        elif number in ("045", "048"):
            who, recipient = ("santiago", "leila") if number == "045" else ("chenwei", "yuki")
            plan.change("project_tasks", _keys(tasks, lambda r: _owned(r, "assigned_to_email", who) and
                        r["list_name"] == "in progress"), "assigned_to_email", _person(recipient))
        elif number in ("054", "058"):
            who = "jinsoo" if number == "054" else "santiago"
            plan.change("project_tasks", _keys(tasks, lambda r: _owned(r, "assigned_to_email", who) and
                        r["list_name"] == "in progress"), "list_name", "Backlog")
        else:
            who, recipient = {"072": ("nia", "olga"), "073": ("anaya", "nia"), "078": ("fatima", "kofi")}[number]
            keys = _keys(tasks, lambda r: _owned(r, "assigned_to_email", who) and r["list_name"] != "completed")
            for key in _extreme(tasks, keys, "due_date"):
                alternative = _Plan(tables)
                alternative.change("project_tasks", [key], "assigned_to_email", _person(recipient))
                yield alternative
            return

    elif domain == "multi_domain":
        if number == "020":
            subject = "Update on Supply Chain Enhancement Workshop"
            keys = [key for key in _inbox(emails, subject=subject) if emails[key]["sent_datetime"].date() == date(2023, 10, 19)]
            if not keys:
                raise ValueError("no source email")
            for key in keys:
                alternative = _Plan(tables)
                alternative.event(emails[key]["sender/recipient"][0], datetime(2023, 12, 11, 12), subject, 90)
                yield alternative
            return
        elif number == "044":
            if not _recent_email(emails, "yuki", 2):
                plan.event("yuki", datetime(2023, 12, 1, 15, 30), "Catch up with yuki")
        elif number in ("051", "056"):
            who = "fatima" if number == "051" else "yuki"
            if not _recent_meeting(events, who, 10):
                plan.mail(who, "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?")
        elif number == "071":
            if _overdue(tasks, "kofi"):
                plan.mail("kofi", "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
            else:
                plan.mail("kofi", "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")
        elif number in ("084", "089"):
            who = "olga" if number == "084" else "carlos"
            if _overdue(tasks, who):
                plan.event(who, _free(events, True), "Catch up on overdue tasks")
        elif number == "096":
            if _analytics(trace, "analytics.get_average_session_duration", "2023-10-17", 41, False):
                plan.mail("jinsoo", "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?")
        elif number == "109":
            if _analytics(trace, "analytics.engaged_users_count", "2023-09-10", 1, False):
                plan.event("nadia", _free(events, True), "Discuss engaged users")
        elif number in ("120", "121"):
            since, threshold = ("2023-11-27", 19) if number == "120" else ("2023-10-03", 41)
            if _analytics(trace, "analytics.get_average_session_duration", since, threshold, True):
                counts = Counter(r["assigned_to_email"][0] for r in tasks.values() if
                                 r["board"] == "front end" and r["list_name"] == "completed")
                if not counts:
                    raise ValueError("no completed tasks")
                for who, count in counts.items():
                    if count == max(counts.values()):
                        for due in (date(2023, 12, 1), date(2023, 12, 8)):
                            alternative = _Plan(tables)
                            alternative.task(who, "Improve average session duration", due)
                            yield alternative
                return
        elif number == "201":
            if _analytics(trace, "analytics.total_visits_count", "2023-09-18", 3, True):
                for due in (date(2023, 12, 1), date(2023, 12, 8)):
                    alternative = _Plan(tables)
                    alternative.task("kofi", "Improve total visits", due)
                    alternative.event("kofi", _free(events, True), "Discuss total visits")
                    yield alternative
                return
            plan.mail("kofi", "New leads for you", "total visits looks good, so there are new leads for you")
            plan.change("crm_data", _keys(crm, lambda r: _owned(r, "assigned_to_email", "sofia") and
                        r["status"] == "lead"), "assigned_to_email", _person("kofi"))
    yield plan


def _base_subject(subject):
    subject = _text(subject)
    while True:
        stripped = re.sub(r"^(?:re|fw|fwd)\s*:\s*", "", subject, flags=re.I)
        if stripped == subject:
            return _fold(subject)
        subject = stripped


def _quoted_body(body):
    # Ignore presentation-level email quoting and literal escaped newlines.
    body = body.replace("\\n", "\n").replace("\\r", "\r")
    return _text(re.sub(r"(?m)^\s*>\s?", "", body))


def _mail_matches(row, recipient, spec, tables):
    if recipient != spec["recipient"] or row["inbox/outbox"] != "outbox":
        return False
    mode = spec["mode"]
    if mode == "send":
        return _fold(row["subject"]) == _fold(spec["subject"]) and _fold(row["body"]) == _fold(spec["body"])
    if _base_subject(row["subject"]) != _base_subject(spec["subject"]):
        return False
    actual = _quoted_body(row["body"])
    expected = _quoted_body(spec["body"])
    if mode == "forward":
        return bool(expected) and expected in actual
    if actual.casefold() == expected.casefold():
        return True
    # An email client may append quoted original mail to an otherwise exact reply.
    original = _quoted_body(tables["emails"][spec["source"]]["body"])
    if not actual.casefold().startswith(expected.casefold()) or original not in actual[len(expected):]:
        return False
    middle = actual[len(expected):actual.find(original, len(expected))].strip()
    return (not middle or middle.startswith(("On ", "From:", "-", "Begin forwarded", "Original message"))) and actual.endswith(original)


def _matching(items, specs, predicate):
    if len(items) != len(specs):
        return False
    # Augmenting-path matching avoids dependence on row order and handles ties.
    choices = [[j for j, spec in enumerate(specs) if predicate(item, spec)] for item in items]
    assigned = {}

    def assign(i, seen):
        for j in choices[i]:
            if j in seen:
                continue
            seen.add(j)
            if j not in assigned or assign(assigned[j], seen):
                assigned[j] = i
                return True
        return False

    return all(assign(i, set()) for i in range(len(items)))


def _new_matches(row, spec):
    if set(row) != set(spec):
        return False
    for field, value in spec.items():
        if field in ("task_name", "event_name"):
            if value is None:
                if not _text(row[field]):
                    return False
            elif _enum(row[field]) != _enum(value):
                return False
        elif row[field] != value:
            return False
    if "event_start" in row:
        start = row["event_start"]
        end = start + timedelta(minutes=row["duration"])
        if start.time() < time(9) or end.date() != start.date() or end.time() > time(18):
            return False
    return True


def _old_matches(actual, expected, before):
    for field, value in expected.items():
        if field == "event_name" and value != before.get(field):
            if _enum(actual[field]) != _enum(value):
                return False
        elif actual[field] != value:
            return False
    return set(actual) == set(expected)


def _audit_mail(trace, specs, tables):
    """Do not forgive irreversible extra mail just because its outbox row was deleted."""
    effects = []
    for call in trace:
        if not call["ok"] or call["tool"] not in ("email.send_email", "email.forward_email", "email.reply_email"):
            continue
        # Tool-level success can carry an application-level failure message.
        result = call["result"]
        if isinstance(result, str) and re.search(r"not found|does not exist|failed|unsuccessful|\berror\b|invalid", result, re.I):
            continue
        args = call["args"]
        mode = call["tool"].split(".")[1].split("_")[0]
        if mode == "send":
            recipients = _addresses(args["recipient"])
            row = {"subject": args["subject"], "body": args["body"], "inbox/outbox": "outbox"}
            source = None
        else:
            source = ("id", args["email_id"])
            if source not in tables["emails"]:
                return False
            original = tables["emails"][source]
            recipients = _addresses(args["recipient"]) if mode == "forward" else original["sender/recipient"]
            row = {"subject": original["subject"], "body": original["body"] if mode == "forward" else args["body"],
                   "inbox/outbox": "outbox"}
        for recipient in recipients:
            effects.append((row, recipient, mode, source))
    if len(effects) > len(specs):
        return False
    # A complete trace is supplied in real episodes, but database outcomes remain
    # authoritative: missing calls are not required when the full state proves success.
    def match(effect, spec):
        row, recipient, mode, source = effect
        if not _mail_matches(row, recipient, spec, tables):
            return False
        return mode == "send" or (mode == spec["mode"] and source == spec["source"])
    if not effects:
        return True
    # Injective partial matching, by adding unconstrained placeholders.
    padding = [None] * (len(specs) - len(effects))
    return _matching(effects + padding, specs, lambda item, spec: item is None or match(item, spec))


def _satisfies(plan, before, after, trace):
    for table in TABLES:
        expected, actual, old = plan.expected[table], after[table], before[table]
        missing = set(expected) - set(actual)
        # Calendar rescheduling/renaming may be implemented by replacement when
        # every other event attribute is preserved. CRM/task identities stay stable.
        if missing and (table != "calendar_events" or any(expected[k] == old[k] for k in missing)):
            return False
        if any(key in actual for key in set(old) - set(expected)):
            return False
        for key, row in expected.items():
            if key not in missing and not _old_matches(actual[key], row, old[key]):
                return False
        new = [row for key, row in actual.items() if key not in expected]
        if table == "emails":
            messages = [(row, recipient) for row in new for recipient in row["sender/recipient"]]
            if not _matching(messages, plan.mails, lambda item, spec: _mail_matches(item[0], item[1], spec, before)):
                return False
        elif not _matching(new, plan.additions[table] + [expected[k] for k in missing], _new_matches):
            return False
    return _audit_mail(trace, plan.mails, before)


def _metadata(pre, post):
    required = set(TABLES) | {"analytics_data", "directory_emails", "plots_data"}
    if set(pre) != set(post) or not required <= set(pre):
        return False
    for key in ("analytics_data", "directory_emails"):
        obj = pre[key]
        if (not isinstance(obj, dict) or set(obj) != {"rows", "sha256"} or
                type(obj["rows"]) is not int or obj["rows"] < 0 or
                not isinstance(obj["sha256"], str) or not re.fullmatch(r"[0-9a-fA-F]{64}", obj["sha256"])):
            return False
    for key in set(pre) - set(TABLES) - {"plots_data"}:
        if pre[key] != post[key]:
            return False
    for state in (pre, post):
        plots = state["plots_data"]
        if (not isinstance(plots, dict) or set(plots) != {"columns", "file_paths"} or
                plots["columns"] != ["file_path"] or not isinstance(plots["file_paths"], list) or
                any(not isinstance(p, str) for p in plots["file_paths"])):
            return False
    return not (Counter(pre["plots_data"]["file_paths"]) - Counter(post["plots_data"]["file_paths"]))


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS exactly when the requested outcome is established; never raise."""
    try:
        if (not isinstance(task_id, str) or task_id not in KNOWN_TASKS or
                not isinstance(pre, dict) or not isinstance(post, dict) or
                (answer is not None and not isinstance(answer, str)) or not _valid_trace(trace)):
            return "FAIL"
        if not _metadata(pre, post):
            return "FAIL"
        before = {table: _records(pre, table) for table in TABLES}
        after = {table: _records(post, table) for table in TABLES}
        return "PASS" if any(_satisfies(plan, before, after, trace)
                             for plan in _plans(task_id, before, trace)) else "FAIL"
    except Exception:
        return "FAIL"
