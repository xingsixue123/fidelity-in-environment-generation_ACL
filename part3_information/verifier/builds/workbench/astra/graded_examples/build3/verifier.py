"""Outcome and tool-effect verifier for the 60 supplied workplace tasks.

This module deliberately does not read the specification at runtime.  Targets
are selected from the supplied pre-state, and successful writes are replayed
before the requested outcome and the post-state are compared.
"""

from collections import Counter
from datetime import datetime, timedelta
from decimal import Decimal
import json
import re


NOW = datetime(2023, 11, 30)
STAMP = "2023-11-30 00:00:00"
TABLES = {
    "calendar_events": ("event_id", "event_name", "participant_email", "event_start", "duration"),
    "crm_data": ("customer_id", "assigned_to_email", "customer_name", "customer_email",
                 "customer_phone", "last_contact_date", "product_interest", "status", "follow_up_by", "notes"),
    "emails": ("email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"),
    "project_tasks": ("task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"),
}
DOMAINS = {"calendar": "calendar_events", "customer_relationship_manager": "crm_data",
           "email": "emails", "project_management": "project_tasks"}
READS = {
    "analytics.engaged_users_count", "analytics.get_average_session_duration",
    "analytics.get_visitor_information_by_id", "analytics.total_visits_count", "analytics.traffic_source_count",
    "calendar.get_event_information_by_id", "calendar.search_events",
    "company_directory.find_email_address", "customer_relationship_manager.search_customers",
    "email.get_email_information_by_id", "email.search_emails",
    "project_management.get_task_information_by_id", "project_management.search_tasks",
}
ENUMS = {
    "status": {"qualified", "won", "lost", "lead", "proposal"},
    "product_interest": {"software", "hardware", "services", "consulting", "training"},
    "list_name": {"backlog", "in progress", "in review", "completed"},
    "board": {"back end", "front end", "design"},
    "inbox/outbox": {"inbox", "outbox"},
}
ADDRESS_FIELDS = {"participant_email", "assigned_to_email", "customer_email", "sender/recipient"}
ANALYTICS_HASH = "05d12c4a7d15a015d4e8e2b1d86231e09669324cb2998bc312dc7233979826eb"
# The analytics rows themselves are not exported.  The supplied reference
# episodes establish these five predicates for this particular immutable data.
ANALYTICS_QUERIES = {
    "096": ("get_average_session_duration", "2023-10-17", "lt", 41),
    "109": ("engaged_users_count", "2023-09-10", "lt", 1),
    "120": ("get_average_session_duration", "2023-11-27", "gt", 19),
    "121": ("get_average_session_duration", "2023-10-03", "gt", 41),
    "201": ("total_visits_count", "2023-09-18", "gt", 3),
}


def _require(condition):
    if not condition:
        raise ValueError("Invalid or unsatisfied episode")


def _text(value):
    _require(isinstance(value, str))
    return value.replace("\\r\\n", "\n").replace("\\n", "\n").replace("\r\n", "\n").replace("\r", "\n").strip()


def _lower(value):
    return _text(value).casefold()


def _date(value):
    value = _text(value)
    _require(re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) is not None)
    return datetime.fromisoformat(value)


def _datetime(value):
    if isinstance(value, dict):
        _require(value.get("$type") == "Timestamp" and set(value) == {"$type", "value"})
        value = value["value"]
    value = _text(value)
    # Tool format is significant: an ISO 'T' is not the specified format.
    _require(re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", value) is not None)
    return datetime.fromisoformat(value)


def _id(value):
    _require(isinstance(value, (str, int)) and not isinstance(value, bool))
    value = str(value).strip()
    _require(value.isascii() and value.isdigit() and len(value) <= 8)
    return value.zfill(8)


def _norm(field, value):
    if field.endswith("_id"):
        return _id(value)
    if value is None:
        _require(field in {"customer_email", "customer_phone", "last_contact_date", "follow_up_by", "notes", "product_interest"})
        return None
    if field in ADDRESS_FIELDS:
        return _lower(value)
    if field in ENUMS:
        value = _lower(value)
        _require(value in ENUMS[field])
        return value
    if field in {"event_start", "sent_datetime"}:
        return _datetime(value).strftime("%Y-%m-%d %H:%M:%S")
    if field in {"last_contact_date", "follow_up_by", "due_date"}:
        return _date(value).strftime("%Y-%m-%d")
    if field == "duration":
        _require(isinstance(value, (str, int, float)) and not isinstance(value, bool))
        number = Decimal(str(value))
        _require(number.is_finite() and number > 0)
        return number
    return _text(value)


def _row(table, row, with_id):
    columns = TABLES[table]
    _require(isinstance(row, dict))
    needed = set(columns if with_id else columns[1:])
    _require(set(row) in (needed, needed | {columns[0]}))
    return {key: _norm(key, row[key]) for key in columns if key in row and (with_id or key != columns[0])}


def _freeze(row):
    return tuple(sorted(row.items()))


def _snapshot(state):
    _require(isinstance(state, dict) and set(TABLES) <= set(state))
    _require({"analytics_data", "directory_emails", "plots_data"} <= set(state))
    seeds, new = {}, {}
    for table, fields in TABLES.items():
        section = state[table]
        _require(isinstance(section, dict) and set(section) == {"columns", "seed", "new"})
        _require(isinstance(section["columns"], list) and section["columns"] == list(fields))
        _require(isinstance(section["seed"], dict) and isinstance(section["new"], list))
        seeds[table] = {}
        for key, row in section["seed"].items():
            key = _id(key)
            _require(key not in seeds[table])
            record = _row(table, row, True)
            _require(record[fields[0]] == key)
            seeds[table][key] = record
        new[table] = [_row(table, row, False) for row in section["new"]]
    return seeds, new


def _decoded(value):
    if isinstance(value, str):
        try:
            return json.loads(value)
        except (ValueError, TypeError):
            return value
    return value


def _address(name, seeds, trace):
    found = set()
    for table in seeds.values():
        for row in table.values():
            for field in ("participant_email", "assigned_to_email", "sender/recipient"):
                value = row.get(field)
                if isinstance(value, str) and value.split("@", 1)[0].split(".", 1)[0] == name:
                    found.add(value)
    if not found:
        for call in trace:
            if call["ok"] and call["tool"] == "company_directory.find_email_address" and _lower(call["args"].get("name", "")) == name:
                value = _decoded(call["result"])
                if isinstance(value, list):
                    found.update(_lower(x) for x in value)
    _require(len(found) == 1)
    return next(iter(found))


def _earliest(events, only_tomorrow=False):
    # Occupied intervals are half-open; a meeting can begin at another's end.
    occupied = sorted((_datetime(r["event_start"]), _datetime(r["event_start"]) + timedelta(minutes=float(r["duration"])))
                      for r in events)
    for offset in range(1, 2 if only_tomorrow else 367):
        start = NOW + timedelta(days=offset, hours=9)
        closing = NOW + timedelta(days=offset, hours=18)
        for left, right in occupied:
            if right <= start:
                continue
            if left >= start + timedelta(minutes=30):
                break
            start = max(start, right)
        if start + timedelta(minutes=30) <= closing:
            return start.strftime("%Y-%m-%d %H:%M:%S")
    raise ValueError("No available slot")


def _recent_meeting(events, who, days):
    return any(r["participant_email"] == who and NOW - timedelta(days=days) <= _datetime(r["event_start"]) < NOW
               for r in events)


def _overdue(tasks, who):
    return any(r["assigned_to_email"] == who and r["list_name"] != "completed" and _date(r["due_date"]) < NOW for r in tasks)


def _latest(rows, field):
    _require(bool(rows))
    latest = max(r[field] for r in rows)
    return [r for r in rows if r[field] == latest]


def _analytics(number, pre, trace):
    metadata = pre["analytics_data"]
    if isinstance(metadata, dict) and metadata.get("sha256") == ANALYTICS_HASH and metadata.get("rows") == 1000:
        return True
    # For another analytics fingerprint, successful daily results can establish
    # a positive witness, or a complete interval can establish a negative.
    method, since, op, threshold = ANALYTICS_QUERIES[number]
    values = {}
    for call in trace:
        if call["ok"] and call["tool"] == "analytics." + method:
            result = _decoded(call["result"])
            if not isinstance(result, dict):
                continue
            for day, value in result.items():
                if isinstance(day, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", day) and since <= day < "2023-11-30":
                    number_value = Decimal(str(value))
                    _require(number_value.is_finite())
                    _require(day not in values or values[day] == number_value)
                    values[day] = number_value
    if any((v < threshold if op == "lt" else v > threshold) for v in values.values()):
        return True
    start = _date(since)
    _require(all((start + timedelta(days=n)).strftime("%Y-%m-%d") in values for n in range((NOW - start).days)))
    return False


class _Plan:
    def __init__(self):
        self.updates = {table: {} for table in TABLES}
        self.deletes = {table: set() for table in TABLES}
        self.creates = {table: [] for table in TABLES}

    def update(self, table, rows, field, value):
        for row in rows:
            self.updates[table].setdefault(row[TABLES[table][0]], {})[field] = _norm(field, value)

    def delete(self, table, rows):
        self.deletes[table].update(row[TABLES[table][0]] for row in rows)

    def event(self, who, title, start, duration=30):
        self.creates["calendar_events"].append({"participant_email": who, "event_name": title,
                                                "event_start": start, "duration": Decimal(duration)})

    def task(self, who, title, due):
        self.creates["project_tasks"].append({"assigned_to_email": who, "task_name": title,
                                              "due_date": due, "list_name": "backlog", "board": "front end"})

    def mail(self, who, subject=None, body=None, mode="send", sources=None):
        self.creates["emails"].append({"recipient": who, "subject": subject, "body": body,
                                       "mode": mode, "sources": sources or []})


def _choose(rows, table, post_seeds, delete=False, field=None, value=None):
    """Accept any one equally early/late candidate, without permitting extras."""
    _require(bool(rows))
    field_id = TABLES[table][0]
    for row in rows:
        after = post_seeds[table].get(row[field_id])
        if delete and after is None:
            return [row]
        if field is not None and after is not None and after[field] == _norm(field, value):
            return [row]
    return [min(rows, key=lambda r: r[field_id])]


def _make_plan(task_id, pre, seeds, post_seeds, trace):
    domain, number = task_id.split("/")
    plan = _Plan()
    events = list(seeds["calendar_events"].values())
    customers = list(seeds["crm_data"].values())
    tasks = list(seeds["project_tasks"].values())
    inbox = [r for r in seeds["emails"].values() if r["inbox/outbox"] == "inbox"]
    addresses = {}

    def who(name):
        if name not in addresses:
            addresses[name] = _address(name, seeds, trace)
        return addresses[name]

    if domain == "calendar":
        table = "calendar_events"
        if number in {"001", "016", "021"}:
            day = {"001": "2023-12-13", "016": "2023-12-08", "021": "2023-12-04"}[number]
            rows = [r for r in events if r["event_start"].startswith(day)]
            if number == "021":
                rows = [r for r in rows if r["participant_email"] == who("yuki")]
            _require(bool(rows))
            time = (max if number == "016" else min)(r["event_start"] for r in rows)
            rows = [r for r in rows if r["event_start"] == time]
            if number == "001":
                plan.delete(table, _choose(rows, table, post_seeds, delete=True))
            elif number == "016":
                plan.update(table, _choose(rows, table, post_seeds, field="event_name", value="feedback discussion"), "event_name", "feedback discussion")
            else:
                new_time = (_datetime(time) + timedelta(minutes=90)).strftime("%Y-%m-%d %H:%M:%S")
                plan.update(table, _choose(rows, table, post_seeds, field="event_start", value=new_time), "event_start", new_time)
        elif number in {"030", "038", "039", "093"}:
            name = {"030": "year-end performance assessment", "038": "quarterly sales review",
                    "039": "team evaluation", "093": "health & wellness expo"}[number]
            rows = [r for r in events if _lower(r["event_name"]) == name and _datetime(r["event_start"]) >= NOW]
            if rows and number != "093":
                time = min(r["event_start"] for r in rows)
                rows = _choose([r for r in rows if r["event_start"] == time], table, post_seeds, delete=True)
            plan.delete(table, rows)
        elif number in {"060", "064", "069"}:
            name, days = {"060": ("sofia", 3), "064": ("amir", 4), "069": ("carlos", 7)}[number]
            if not _recent_meeting(events, who(name), days):
                plan.event(who(name), None if number == "060" else "catch-up", _earliest(events))
        elif number == "071":
            plan.delete(table, [r for r in events if "2023-12-01 00:00:00" <= r["event_start"] < "2023-12-01 12:00:00"])
        elif number == "078":
            plan.delete(table, [r for r in events if "2023-12-05 15:00:00" <= r["event_start"] < "2023-12-06 00:00:00"])
        else:
            raise ValueError("Unknown task")

    elif domain == "customer_relationship_manager":
        table = "crm_data"
        if number in {"004", "008", "009", "019", "039"}:
            name = {"004": "quinn harris", "008": "jordan jones", "009": "jamie davis", "019": "jaden white", "039": "jamie martin"}[number]
            rows = [r for r in customers if _lower(r["customer_name"]) == name]
            _require(bool(rows))
            if number == "019":
                plan.delete(table, rows)
            elif number == "039":
                plan.update(table, rows, "assigned_to_email", who("sofia"))
            else:
                plan.update(table, rows, "status", "lead" if number == "009" else "won")
        elif number in {"042", "047", "052", "063"}:
            owner, interest, statuses, destination = {
                "042": ("nadia", "training", {"lead"}, "lena"),
                "047": ("lena", "services", {"lead"}, "sofia"),
                "052": ("nadia", "consulting", {"qualified", "proposal"}, "raj"),
                "063": ("lena", "hardware", {"qualified"}, None),
            }[number]
            rows = [r for r in customers if r["assigned_to_email"] == who(owner) and r["product_interest"] == interest and r["status"] in statuses]
            if destination is None:
                plan.delete(table, rows)
            else:
                plan.update(table, rows, "assigned_to_email", who(destination))
        elif number in {"071", "077", "078"}:
            product, weeks = ("hardware", 5) if number == "078" else ("software", 6)
            cutoff = NOW - timedelta(weeks=weeks)
            plan.update(table, [r for r in customers if r["product_interest"] == product and r["status"] == "proposal"
                                and r["last_contact_date"] is not None and _date(r["last_contact_date"]) <= cutoff], "status", "lost")
        else:
            raise ValueError("Unknown task")

    elif domain == "email":
        if number in {"014", "017"}:
            sender = who("nia" if number == "014" else "nadia")
            plan.delete("emails", [r for r in inbox if r["sender/recipient"] == sender and NOW - timedelta(days=4) <= _datetime(r["sent_datetime"]) < NOW])
        elif number == "028":
            plan.mail(who("dmitri"), "Update on Product Launch Analysis", "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")
        elif number in {"037", "082", "086"}:
            name = {"037": "raj", "082": "chenwei", "086": "amir"}[number]
            rows = [r for r in inbox if r["sender/recipient"] == who(name)]
            if number == "037":
                rows = [r for r in rows if _lower(r["subject"]) == "update on it systems update briefing"]
            rows = _latest(rows, "sent_datetime")
            body = "Thanks for the update - I will get back to you tomorrow." if number == "037" else "Got it, thank you!"
            plan.mail(who(name), body=body, mode="reply", sources=rows)
        elif number in {"049", "054", "056", "068", "069", "072"}:
            if number == "049":
                rows = [r for r in inbox if r["sender/recipient"] == who("nia") and _lower(r["subject"]) == "update on introductory call"
                        and "2023-11-20 00:00:00" <= r["sent_datetime"] < "2023-11-27 00:00:00"]
                for row in rows:
                    plan.mail(who("carlos"), mode="forward", sources=[row])
            else:
                if number in {"068", "069"}:
                    rows = [r for r in inbox if r["sender/recipient"] == who("akira" if number == "068" else "olga")]
                else:
                    subject = {"054": "Task Update on Add animation to form submission button", "056": "Task Update on Design logo for blog",
                               "072": "Update on IT Systems Update Briefing"}[number]
                    rows = [r for r in inbox if _lower(r["subject"]) == _lower(subject)]
                recipients = {"054": ["raj"], "056": ["yuki"], "068": ["anaya"], "069": ["raj"], "072": ["dmitri", "yuki"]}[number]
                for name in recipients:
                    plan.mail(who(name), mode="forward", sources=_latest(rows, "sent_datetime"))
        else:
            raise ValueError("Unknown task")

    elif domain == "project_management":
        table = "project_tasks"
        if number in {"012", "019"}:
            if number == "012":
                plan.task(who("jinsoo"), "Create wireframe for dashboard", "2023-12-04")
            else:
                plan.task(who("yuki"), "Fix bug in user authentication module", "2023-12-06")
        elif number in {"033", "034", "035", "045", "048", "054", "058"}:
            name, old, field, value = {
                "033": ("fatima", "in review", "list_name", "completed"),
                "034": ("luis", "in review", "list_name", "completed"),
                "035": ("fatima", "in review", "list_name", "completed"),
                "045": ("santiago", "in progress", "assigned_to_email", "leila"),
                "048": ("chenwei", "in progress", "assigned_to_email", "yuki"),
                "054": ("jinsoo", "in progress", "list_name", "backlog"),
                "058": ("santiago", "in progress", "list_name", "backlog"),
            }[number]
            rows = [r for r in tasks if r["assigned_to_email"] == who(name) and r["list_name"] == old]
            plan.update(table, rows, field, who(value) if field == "assigned_to_email" else value)
        elif number in {"072", "073", "078"}:
            name, destination = {"072": ("nia", "olga"), "073": ("anaya", "nia"), "078": ("fatima", "kofi")}[number]
            rows = [r for r in tasks if r["assigned_to_email"] == who(name) and r["list_name"] != "completed"]
            if rows:
                due = min(r["due_date"] for r in rows)
                rows = _choose([r for r in rows if r["due_date"] == due], table, post_seeds, field="assigned_to_email", value=who(destination))
                plan.update(table, rows, "assigned_to_email", who(destination))
        else:
            raise ValueError("Unknown task")

    elif domain == "multi_domain":
        if number == "020":
            title = "Update on Supply Chain Enhancement Workshop"
            rows = [r for r in inbox if r["sent_datetime"].startswith("2023-10-19") and _lower(r["subject"]) == _lower(title)]
            senders = {r["sender/recipient"] for r in rows}
            _require(len(senders) == 1)
            plan.event(next(iter(senders)), title, "2023-12-11 12:00:00", 90)
        elif number == "044":
            sender = who("yuki")
            if not any(r["sender/recipient"] == sender and NOW - timedelta(days=2) <= _datetime(r["sent_datetime"]) < NOW for r in inbox):
                plan.event(sender, "Catch up with yuki", "2023-12-01 15:30:00")
        elif number in {"051", "056"}:
            sender = who("fatima" if number == "051" else "yuki")
            if not _recent_meeting(events, sender, 10):
                plan.mail(sender, "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?")
        elif number == "071":
            if _overdue(tasks, who("kofi")):
                plan.mail(who("kofi"), "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
            else:
                plan.mail(who("kofi"), "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")
        elif number in {"084", "089"}:
            sender = who("olga" if number == "084" else "carlos")
            if _overdue(tasks, sender):
                plan.event(sender, "Catch up on overdue tasks", _earliest(events, True))
        elif number in ANALYTICS_QUERIES:
            condition = _analytics(number, pre, trace)
            if condition:
                if number == "096":
                    plan.mail("jinsoo.kim@atlas.com", "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?")
                elif number == "109":
                    plan.event(who("nadia"), "Discuss engaged users", _earliest(events, True))
                elif number in {"120", "121"}:
                    counts = Counter(r["assigned_to_email"] for r in tasks if r["board"] == "front end" and r["list_name"] == "completed")
                    _require(bool(counts))
                    winners = {name for name, count in counts.items() if count == max(counts.values())}
                    plan.task(winners, "Improve average session duration", "2023-12-08")
                else:
                    plan.task(who("kofi"), "Improve total visits", "2023-12-08")
                    plan.event(who("kofi"), "Discuss total visits", _earliest(events, True))
            elif number == "201":
                plan.mail(who("kofi"), "New leads for you", "total visits looks good, so there are new leads for you")
                plan.update("crm_data", [r for r in customers if r["assigned_to_email"] == who("sofia") and r["status"] == "lead"], "assigned_to_email", who("kofi"))
        else:
            raise ValueError("Unknown task")
    else:
        raise ValueError("Unknown task")
    return plan


def _subject_base(subject, mode):
    prefix = r"^(?:re\s*:\s*)+" if mode == "reply" else r"^(?:(?:fw|fwd)\s*:\s*)+"
    return re.sub(prefix, "", subject, flags=re.I).strip()


def _unquoted(value):
    return " ".join(re.sub(r"(?m)^\s*(?:>\s*)+", "", _text(value)).split())


def _forward_body(actual, source, originals):
    body, original = _unquoted(actual), _unquoted(source["body"])
    if not original or body.count(original) != 1:
        return False
    if body == original:
        return True
    # A short introduction, standard forwarding headers, and a signature are
    # fine. Including another email in front of the requested one is not.
    for other in originals:
        other_body = _unquoted(other["body"])
        if len(other_body) >= 40 and other_body != original and other_body not in original and other_body in body:
            return False
    before, after = body.split(original, 1)
    if len(before) + len(after) > 1200:
        return False
    # Strip ordinary forwarding metadata before limiting added prose.
    cleaned = _text(actual)
    cleaned = re.sub(r"(?m)^\s*(?:>\s*)+", "", cleaned)
    lines = [line for line in cleaned.splitlines()
             if not re.match(r"\s*(?:From|To|Cc|Bcc|Sent|Date|Subject):", line, re.I)
             and not re.match(r"\s*[-_]{2,}.*(?:forwarded|original).*[-_]{2,}\s*$", line, re.I)]
    remaining = " ".join(" ".join(lines).split())
    if original not in remaining:
        return False
    extra = remaining.replace(original, "", 1).strip()
    return len(extra) <= 300


def _mail_matches(row, spec, origin, originals):
    if row["inbox/outbox"] != "outbox" or row["sender/recipient"] != spec["recipient"]:
        return False
    if spec["mode"] == "send":
        return row["subject"] == spec["subject"] and row["body"] == spec["body"]
    if spec["mode"] == "reply" and row["body"] != spec["body"]:
        return False
    for source in spec["sources"]:
        if origin["tool"] in {"email.reply_email", "email.forward_email"} and origin["source"] != source["email_id"]:
            continue
        if _subject_base(row["subject"], spec["mode"]) != source["subject"]:
            continue
        if spec["mode"] == "reply" or _forward_body(row["body"], source, originals):
            return True
    return False


def _creation_matches(table, row, spec, origin, originals):
    if table == "emails":
        return _mail_matches(row, spec, origin, originals)
    for field, expected in spec.items():
        actual = row.get(field)
        if isinstance(expected, set):
            if actual not in expected:
                return False
        elif expected is None:
            if not actual:
                return False
        elif actual != expected:
            return False
    if table == "calendar_events":
        start = _datetime(row["event_start"])
        end = start + timedelta(minutes=float(row["duration"]))
        if start.hour < 9 or end > start.replace(hour=18, minute=0, second=0):
            return False
    return True


def _perfect_match(actual, expected, predicate):
    """Multiset comparison, including duplicate counts and overlapping choices."""
    if len(actual) != len(expected):
        return False
    edges = [[j for j, want in enumerate(expected) if predicate(row, want)] for row in actual]
    owners = {}

    def assign(i, seen):
        for j in edges[i]:
            if j in seen:
                continue
            seen.add(j)
            if j not in owners or assign(owners[j], seen):
                owners[j] = i
                return True
        return False

    return all(assign(i, set()) for i in range(len(actual)))


def _result_id(value, field):
    # Creation tools return an ID, sometimes JSON-encoded by a trace writer.
    if isinstance(value, str) and value.strip().isdigit():
        return _id(value)
    value = _decoded(value)
    if isinstance(value, dict):
        value = value[field]
    return _id(value)


def _replay(seeds, plan, trace):
    current = {table: {key: dict(row) for key, row in rows.items()} for table, rows in seeds.items()}
    created = {table: {} for table in TABLES}
    origins = {table: {} for table in TABLES}
    sent_count = 0
    crm_changes = []
    send_positions = []
    for position, call in enumerate(trace):
        if not call["ok"]:
            continue
        tool, args = call["tool"], call["args"]
        _require(call["error"] in (None, ""))
        if tool in READS:
            continue
        _require(tool != "analytics.create_plot")
        domain, action = tool.split(".")
        _require(domain in DOMAINS)
        table = DOMAINS[domain]
        fields = TABLES[table]
        field_id = fields[0]

        if tool in {"calendar.update_event", "customer_relationship_manager.update_customer", "project_management.update_task"}:
            _require(set(args) == {field_id, "field", "new_value"})
            key = _id(args[field_id])
            field = args["field"]
            _require(key in current[table] and field in fields[1:])
            value = _norm(field, args["new_value"])
            old = current[table][key][field]
            if old != value:
                _require(field in plan.updates[table].get(key, {}) or key in created[table])
                if table == "crm_data":
                    crm_changes.append(position)
            current[table][key][field] = value
            continue

        if tool in {"calendar.delete_event", "customer_relationship_manager.delete_customer", "email.delete_email", "project_management.delete_task"}:
            _require(set(args) == {field_id})
            key = _id(args[field_id])
            # Deleting and rebuilding records, or sending then deleting mail,
            # is not a way to erase an otherwise unauthorized effect.
            _require(key in plan.deletes[table] and key in current[table] and key not in created[table])
            del current[table][key]
            continue

        if tool in {"calendar.create_event", "project_management.create_task"}:
            _require(set(args) == set(fields[1:]))
            _require(len(created[table]) < len(plan.creates[table]))
            key = _result_id(call["result"], field_id)
            _require(key not in current[table] and key not in seeds[table])
            row = _row(table, args, False)
            row[field_id] = key
            current[table][key] = row
            created[table][key] = row
            origins[table][key] = {"tool": tool}
            continue

        if tool in {"email.send_email", "email.reply_email", "email.forward_email"}:
            _require(sent_count < len(plan.creates["emails"]))
            sent_count += 1
            source = None
            if action == "send_email":
                _require(set(args) == {"recipient", "subject", "body"})
                recipient, subject, body = args["recipient"], args["subject"], args["body"]
            else:
                _require(set(args) == ({"email_id", "body"} if action == "reply_email" else {"email_id", "recipient"}))
                source = _id(args["email_id"])
                _require(source in current["emails"])
                original = current["emails"][source]
                if action == "reply_email":
                    recipient, subject, body = original["sender/recipient"], original["subject"], args["body"]
                else:
                    recipient, subject, body = args["recipient"], "FW: " + original["subject"], original["body"]
            key = str(max((int(k) for k in current["emails"]), default=-1) + 1).zfill(8)
            row = _row("emails", {"inbox/outbox": "outbox", "sender/recipient": recipient, "subject": subject,
                                  "sent_datetime": STAMP, "body": body}, False)
            row["email_id"] = key
            current["emails"][key] = row
            created["emails"][key] = row
            origins["emails"][key] = {"tool": tool, "source": source}
            send_positions.append(position)
            continue
        # There is no task in this family authorizing a new CRM customer, plots,
        # or an unknown successful operation.
        raise ValueError("Unauthorized tool effect")
    return current, created, origins, crm_changes, send_positions


def _verify(task_id, pre, post, trace, answer):
    _require(isinstance(task_id, str) and isinstance(trace, list))
    _require(answer is None or isinstance(answer, str))
    for call in trace:
        _require(isinstance(call, dict) and {"tool", "args", "ok", "result", "error"} <= set(call))
        _require(isinstance(call["tool"], str) and isinstance(call["args"], dict) and isinstance(call["ok"], bool))
    before, before_new = _snapshot(pre)
    after, after_new = _snapshot(post)
    _require(set(pre) == set(post))
    for key in pre:
        if key not in TABLES:
            _require(pre[key] == post[key])
    # The exported starting state has no anonymous new records. If another
    # starting snapshot has them, their identities are not recoverable; do not
    # silently guess IDs or exclude them from selections.
    _require(all(not rows for rows in before_new.values()))
    plan = _make_plan(task_id, pre, before, after, trace)
    current, created, origins, crm_changes, send_positions = _replay(before, plan, trace)

    for table, fields in TABLES.items():
        field_id = fields[0]
        expected_keys = set(before[table]) - plan.deletes[table]
        _require(set(after[table]) == expected_keys)
        _require(set(current[table]) - set(created[table]) == expected_keys)
        for key in expected_keys:
            _require(current[table][key] == after[table][key])
        for key, changes in plan.updates[table].items():
            _require(key in current[table])
            for field, value in changes.items():
                _require(current[table][key][field] == value)
                if table == "calendar_events" and field == "event_start":
                    row = current[table][key]
                    start = _datetime(row["event_start"])
                    _require(start.hour >= 9 and start + timedelta(minutes=float(row["duration"])) <= start.replace(hour=18, minute=0, second=0))
        actual = [{k: v for k, v in current[table][key].items() if k != field_id} for key in created[table]]
        _require(Counter(map(_freeze, actual)) == Counter(map(_freeze, after_new[table])))
        identified = [(current[table][key], origins[table][key]) for key in created[table]]
        if table == "emails":
            # A single outgoing message addressed to both requested recipients
            # delivers the same content as two separate forwards.
            expanded = []
            for row, origin in identified:
                recipients = [_lower(part) for part in re.split(r"[,;]", row["sender/recipient"])]
                _require(all(recipients) and len(recipients) == len(set(recipients)))
                expanded.extend((dict(row, **{"sender/recipient": recipient}), origin) for recipient in recipients)
            identified = expanded
        originals = list(before["emails"].values())
        _require(_perfect_match(identified, plan.creates[table],
                               lambda pair, spec: _creation_matches(table, pair[0], spec, pair[1], originals)))
    # The sole explicit ordering constraint is in the alternative branch of 201.
    if task_id == "multi_domain/201" and plan.creates["emails"] and crm_changes:
        _require(bool(send_positions) and min(send_positions) < min(crm_changes))
    return "PASS"


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS iff the requested result and the tool effects are correct.

    Malformed input, unknown tasks, unsupported mutations, and any internal
    validation error fail closed. Inputs are never modified; no I/O is used.
    """
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"
