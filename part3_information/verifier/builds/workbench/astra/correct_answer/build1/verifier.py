"""Outcome verifier for the sixty supplied workplace tasks.

Only the Python standard library is used.  This module performs no I/O.
The supplied snapshots, rather than a particular tool-call recipe, determine
success.  See DECISIONS.md for the interpretation of dates and equivalences.
"""

from collections import Counter
from datetime import date, datetime, timedelta
from decimal import Decimal
from email.utils import getaddresses
import re
import unicodedata


NOW = datetime(2023, 11, 30)
TODAY = NOW.date()
ANALYTICS = {"rows": 1000, "sha256":
             "05d12c4a7d15a015d4e8e2b1d86231e09669324cb2998bc312dc7233979826eb"}
PEOPLE = dict(pair.split(":") for pair in (
    "aisha:aisha.chen akira:akira.sato amir:amir.ali anaya:anaya.patel "
    "carlos:carlos.rodriguez chenwei:chenwei.zhang dmitri:dmitri.ivanov "
    "fatima:fatima.khan jinsoo:jinsoo.kim kofi:kofi.mensah leila:leila.azizi "
    "lena:lena.schmidt luis:luis.ortiz nadia:nadia.moreau nia:nia.johnson "
    "olga:olga.petrova raj:raj.patel santiago:santiago.martinez "
    "sofia:sofia.santos yuki:yuki.tanaka").split())
PEOPLE = {k: v + "@atlas.com" for k, v in PEOPLE.items()}

SCHEMAS = {
    "calendar_events": ("event_id", "event_name", "participant_email", "event_start", "duration"),
    "crm_data": ("customer_id", "assigned_to_email", "customer_name", "customer_email",
                 "customer_phone", "last_contact_date", "product_interest", "status", "follow_up_by", "notes"),
    "emails": ("email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"),
    "project_tasks": ("task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"),
}
TASKS = {
    "calendar": "001 016 021 030 038 039 060 064 069 071 078 093".split(),
    "customer_relationship_manager": "004 008 009 019 039 042 047 052 063 071 077 078".split(),
    "email": "014 017 028 037 049 054 056 068 069 072 082 086".split(),
    "multi_domain": "020 044 051 056 071 084 089 096 109 120 121 201".split(),
    "project_management": "012 019 033 034 035 045 048 054 058 072 073 078".split(),
}
TASK_IDS = frozenset(f"{domain}/{n}" for domain, nums in TASKS.items() for n in nums)
MAIL_TOOLS = {"email.send_email", "email.reply_email", "email.forward_email"}
TRANSLATION = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"',
                            "–": "-", "—": "-", "‑": "-", "−": "-"})


def _text(value):
    if not isinstance(value, str):
        raise ValueError("Expected text")
    return " ".join(unicodedata.normalize("NFKC", value).translate(TRANSLATION).split()).casefold()


def _title(value):
    return " ".join(_text(value).replace("-", " ").split())


def _body(value):
    if not isinstance(value, str):
        raise ValueError("Expected message body")
    # The seed actually contains literal backslash-n sequences, sometimes doubled.
    value = re.sub(r"\\+r\\+n|\\+[nrt]", "\n", value)
    value = re.sub(r"(?m)^\s*>+\s?", "", value)
    return _text(value)


def _dt(value):
    if not isinstance(value, str):
        raise ValueError("Expected timestamp")
    result = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    if result.tzinfo is not None:
        if result.utcoffset() != timedelta(0):
            raise ValueError("Unspecified local timezone")
        result = result.replace(tzinfo=None)
    return result


def _day(value):
    if not isinstance(value, str):
        raise ValueError("Expected date")
    value = value.strip()
    if len(value) == 10:
        return date.fromisoformat(value)
    stamp = _dt(value)
    if stamp.time() != datetime.min.time():
        raise ValueError("Not a date")
    return stamp.date()


def _addresses(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Missing address")
    pairs = getaddresses([value.replace(";", ",")])
    addresses = tuple(sorted(address.strip().casefold() for _, address in pairs))
    if not addresses or any(not re.fullmatch(r"[^\s@,<>]+@[^\s@,<>]+", a) for a in addresses):
        raise ValueError("Invalid address")
    if len(set(addresses)) != len(addresses):
        raise ValueError("Duplicate recipient")
    return addresses


def _norm(field, value):
    if value is None:
        if field in {"customer_email", "customer_phone", "last_contact_date", "follow_up_by", "notes", "sent_datetime"}:
            return None
        raise ValueError("Missing required value")
    if field in {"assigned_to_email", "participant_email", "customer_email", "sender/recipient"}:
        return _addresses(value)
    if field in {"event_name", "task_name", "board"}:
        title = _title(value)
        if not title:
            raise ValueError("Empty name")
        return title
    if field in {"subject", "customer_name", "list_name", "status", "product_interest", "inbox/outbox"}:
        return _text(value)
    if field == "body":
        return _body(value)
    if field in {"due_date", "last_contact_date", "follow_up_by"}:
        return _day(value).isoformat()
    if field == "event_start":
        return _dt(value).isoformat()
    if field == "sent_datetime":
        # Outgoing timestamps can be generated/normalized by the simulator.
        try:
            return _dt(value).isoformat()
        except ValueError:
            return _text(value)
    if field == "duration":
        if isinstance(value, bool):
            raise ValueError("Invalid duration")
        number = Decimal(str(value))
        if not number.is_finite() or number <= 0:
            raise ValueError("Invalid duration")
        return number
    if not isinstance(value, str):
        raise ValueError("Invalid scalar")
    return value


def _rows(state, table):
    value = state[table]
    columns = SCHEMAS[table]
    if not isinstance(value, dict) or set(value) != {"columns", "seed", "new"}:
        raise ValueError("Malformed table")
    if not isinstance(value["columns"], list) or Counter(value["columns"]) != Counter(columns):
        raise ValueError("Malformed columns")
    if not isinstance(value["seed"], dict) or not isinstance(value["new"], list):
        raise ValueError("Malformed rows")
    rows, identifiers = [], set()
    for key, row in list(value["seed"].items()) + [(None, r) for r in value["new"]]:
        if row is None and key is not None:  # explicit deletion tombstone
            continue
        if not isinstance(row, dict) or not set(row).issubset(columns):
            raise ValueError("Malformed record")
        row = row.copy()
        if key is not None:
            if not isinstance(key, str) or (columns[0] in row and row[columns[0]] != key):
                raise ValueError("Inconsistent record identity")
            row[columns[0]] = key
        identifier = row.get(columns[0])
        if identifier is not None:
            if not isinstance(identifier, str) or not identifier or identifier in identifiers:
                raise ValueError("Duplicate/invalid identity")
            identifiers.add(identifier)
        if table == "emails" and key is None and _text(row.get("inbox/outbox", "")) == "outbox":
            row.setdefault("sent_datetime", None)
        if not set(columns[1:]).issubset(row):
            raise ValueError("Incomplete record")
        for field in columns[1:]:
            _norm(field, row[field])
        rows.append(row)
    return rows


def _key(table, row):
    return tuple(_norm(field, row[field]) for field in SCHEMAS[table][1:])


def _matches(row, specification):
    for field, expected in specification.items():
        actual = _norm(field, row[field])
        options = expected if isinstance(expected, frozenset) else (expected,)
        if actual not in {_norm(field, option) for option in options}:
            return False
    return True


def _remaining(table, baseline, actual):
    needed = Counter(_key(table, r) for r in baseline)
    rest = []
    for row in actual:
        key = _key(table, row)
        if needed[key]:
            needed[key] -= 1
        else:
            rest.append(row)
    if any(needed.values()):
        raise ValueError("Missing or changed required record")
    return rest


def _bijection(actual, expected, match):
    if len(actual) != len(expected):
        return False
    if not actual:
        return True
    # At most two requested objects in any supplied task; handles ties too.
    for i, item in enumerate(expected):
        if match(actual[0], item) and _bijection(actual[1:], expected[:i] + expected[i+1:], match):
            return True
    return False


def _owned(row, person, field="assigned_to_email"):
    return _addresses(row[field]) == (PEOPLE[person],)


def _is(row, field, value):
    return _norm(field, row[field]) == _norm(field, value)


def _earliest_free(events, tomorrow_only=False):
    intervals = sorted((_dt(e["event_start"]), _dt(e["event_start"]) +
                        timedelta(minutes=float(e["duration"]))) for e in events)
    # A finite set of events cannot occupy more days than its own size.
    for offset in range(1, 2 if tomorrow_only else len(events) + 3):
        start = NOW + timedelta(days=offset, hours=9)
        end = NOW + timedelta(days=offset, hours=18)
        for busy_start, busy_end in intervals:
            if busy_end <= start:
                continue
            if busy_start >= start + timedelta(minutes=30):
                break
            start = max(start, busy_end)
        if start + timedelta(minutes=30) <= end:
            return start.strftime("%Y-%m-%d %H:%M:%S")
    raise ValueError("No free slot in requested period")


def _met(events, person, days):
    return any(_owned(e, person, "participant_email") and
               NOW - timedelta(days=days) <= _dt(e["event_start"]) < NOW for e in events)


def _overdue(tasks, person):
    return any(_owned(t, person) and not _is(t, "list_name", "Completed") and
               _day(t["due_date"]) < TODAY for t in tasks)


def _latest(emails, person=None, subject=None):
    matches = [e for e in emails if _is(e, "inbox/outbox", "inbox") and
               (person is None or _owned(e, person, "sender/recipient")) and
               (subject is None or _is(e, "subject", subject))]
    if not matches:
        raise ValueError("Required email absent")
    newest = max(_dt(e["sent_datetime"]) for e in matches)
    return [e for e in matches if _dt(e["sent_datetime"]) == newest]


def _mail(kind, recipient, subject, body, sources=()):
    return {"kind": kind, "recipient": recipient, "subject": subject,
            "body": body, "sources": sources}


def _expectations(task_id, original, actual, pre):
    base = {table: [r.copy() for r in rows] for table, rows in original.items()}
    adds = {table: [] for table in SCHEMAS}
    mail = []
    events, customers, emails, tasks = (base[k] for k in SCHEMAS)
    domain, number = task_id.split("/")

    def remove(table, selected):
        selected = {id(r) for r in selected}
        base[table] = [r for r in base[table] if id(r) not in selected]

    def event(person, title, start=None, minutes=30, tomorrow_only=False):
        start = start or _earliest_free(events, tomorrow_only)
        stamp = _dt(start)
        finish = stamp + timedelta(minutes=minutes)
        if stamp.hour < 9 or finish > stamp.replace(hour=18, minute=0, second=0, microsecond=0):
            raise ValueError("Meeting outside working hours")
        fields = {"participant_email": PEOPLE[person], "event_start": start, "duration": str(minutes)}
        if title is not None:
            fields["event_name"] = title
        adds["calendar_events"].append(fields)

    def new_task(person, title, due):
        owner = PEOPLE[person] if isinstance(person, str) else person
        adds["project_tasks"].append({"task_name": title, "assigned_to_email": owner,
                                      "list_name": "Backlog", "due_date": due, "board": "Front end"})

    if domain == "calendar":
        if number in {"001", "016", "021"}:
            day = {"001": "2023-12-13", "016": "2023-12-08", "021": "2023-12-04"}[number]
            candidates = [e for e in events if _dt(e["event_start"]).date().isoformat() == day and
                          (number != "021" or _owned(e, "yuki", "participant_email"))]
            target = sorted(candidates, key=lambda e: _dt(e["event_start"]), reverse=number == "016")[0]
            if number == "001":
                remove("calendar_events", [target])
            elif number == "016":
                target["event_name"] = "feedback discussion"
            else:
                shifted = _dt(target["event_start"]) + timedelta(minutes=90)
                if (shifted.hour < 9 or shifted + timedelta(minutes=float(target["duration"])) >
                        shifted.replace(hour=18, minute=0, second=0, microsecond=0)):
                    raise ValueError("Rescheduled meeting outside working hours")
                target["event_start"] = shifted.isoformat(" ")
        elif number in {"030", "038", "039", "093"}:
            title = {"030": "Year-End Performance Assessment", "038": "Quarterly Sales Review",
                     "039": "team evaluation", "093": "Health & Wellness Expo"}[number]
            candidates = sorted([e for e in events if _is(e, "event_name", title) and
                                 _dt(e["event_start"]) >= NOW], key=lambda e: _dt(e["event_start"]))
            remove("calendar_events", candidates if number == "093" else candidates[:1])
        elif number in {"060", "064", "069"}:
            person, days = {"060": ("sofia", 3), "064": ("amir", 4), "069": ("carlos", 7)}[number]
            if not _met(events, person, days):
                event(person, None if number == "060" else "catch-up")
        elif number in {"071", "078"}:
            day = date(2023, 12, 1) if number == "071" else date(2023, 12, 5)
            selected = [e for e in events if _dt(e["event_start"]).date() == day and
                        (_dt(e["event_start"]).hour < 12 if number == "071" else
                         _dt(e["event_start"]).time() > datetime(2023, 12, 5, 15).time())]
            remove("calendar_events", selected)

    elif domain == "customer_relationship_manager":
        singles = {"004": ("Quinn Harris", "status", "Won"), "008": ("Jordan Jones", "status", "Won"),
                   "009": ("Jamie Davis", "status", "Lead"), "019": ("Jaden White", None, None),
                   "039": ("Jamie Martin", "assigned_to_email", PEOPLE["sofia"])}
        if number in singles:
            name, field, value = singles[number]
            selected = [c for c in customers if _is(c, "customer_name", name)]
            if not selected:
                raise ValueError("Missing customer")
            if field is None:
                remove("crm_data", selected)
            else:
                for c in selected:
                    c[field] = value
        elif number in {"042", "047", "052", "063"}:
            owner, product, stages, destination = {
                "042": ("nadia", "Training", {"lead"}, "lena"),
                "047": ("lena", "Services", {"lead"}, "sofia"),
                "052": ("nadia", "Consulting", {"qualified", "proposal"}, "raj"),
                "063": ("lena", "Hardware", {"qualified"}, None),
            }[number]
            selected = [c for c in customers if _owned(c, owner) and _is(c, "product_interest", product)
                        and _text(c["status"]) in stages]
            if destination is None:
                remove("crm_data", selected)
            else:
                for c in selected:
                    c["assigned_to_email"] = PEOPLE[destination]
        else:
            weeks, product = (5, "Hardware") if number == "078" else (6, "Software")
            for c in customers:
                if (_is(c, "status", "Proposal") and _is(c, "product_interest", product) and
                        c["last_contact_date"] and _day(c["last_contact_date"]) <= TODAY - timedelta(weeks=weeks)):
                    c["status"] = "Lost"

    elif domain == "email":
        if number in {"014", "017"}:
            person = "nia" if number == "014" else "nadia"
            remove("emails", [e for e in emails if _is(e, "inbox/outbox", "inbox") and
                              _owned(e, person, "sender/recipient") and
                              TODAY - timedelta(days=4) <= _dt(e["sent_datetime"]).date() <= TODAY])
        elif number == "028":
            mail.append(_mail("send", PEOPLE["dmitri"], "Update on Product Launch Analysis",
                              "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
                              "When are you free?\n\nThanks,\n\nSam"))
        elif number in {"037", "082", "086"}:
            person = {"037": "raj", "082": "chenwei", "086": "amir"}[number]
            sources = _latest(emails, person, "Update on IT Systems Update Briefing" if number == "037" else None)
            body = "Thanks for the update - I will get back to you tomorrow." if number == "037" else "Got it, thank you!"
            mail.append(_mail("reply", PEOPLE[person], sources[0]["subject"], body, sources))
        else:
            if number == "049":
                sources = [e for e in emails if _owned(e, "nia", "sender/recipient") and
                           _is(e, "inbox/outbox", "inbox") and _is(e, "subject", "Update on introductory call") and
                           date(2023, 11, 20) <= _dt(e["sent_datetime"]).date() <= date(2023, 11, 26)]
                groups, recipients = [[e] for e in sources], ["carlos"]
            else:
                subjects = {"054": "Task Update on Add animation to form submission button",
                            "056": "Task Update on Design logo for blog", "072": "Update on IT Systems Update Briefing"}
                sender = {"068": "akira", "069": "olga"}.get(number)
                groups = [_latest(emails, sender, subjects.get(number))]
                recipients = {"054": ["raj"], "056": ["yuki"], "068": ["anaya"],
                              "069": ["raj"], "072": ["dmitri", "yuki"]}[number]
            for sources in groups:
                for person in recipients:
                    mail.append(_mail("forward", PEOPLE[person], sources[0]["subject"], sources[0]["body"], sources))

    elif domain == "project_management":
        if number in {"012", "019"}:
            if number == "012":
                new_task("jinsoo", "Create wireframe for dashboard", "2023-12-04")
            else:
                new_task("yuki", "Fix bug in user authentication module", "2023-12-06")
        elif number in {"033", "034", "035", "045", "048", "054", "058"}:
            person, stage, field, value = {
                "033": ("fatima", "In Review", "list_name", "Completed"),
                "034": ("luis", "In Review", "list_name", "Completed"),
                "035": ("fatima", "In Review", "list_name", "Completed"),
                "045": ("santiago", "In Progress", "assigned_to_email", PEOPLE["leila"]),
                "048": ("chenwei", "In Progress", "assigned_to_email", PEOPLE["yuki"]),
                "054": ("jinsoo", "In Progress", "list_name", "Backlog"),
                "058": ("santiago", "In Progress", "list_name", "Backlog"),
            }[number]
            for t in tasks:
                if _owned(t, person) and _is(t, "list_name", stage):
                    t[field] = value
        else:
            person, destination = {"072": ("nia", "olga"), "073": ("anaya", "nia"), "078": ("fatima", "kofi")}[number]
            candidates = [t for t in tasks if _owned(t, person) and not _is(t, "list_name", "Completed")]
            if candidates:
                earliest = min(_day(t["due_date"]) for t in candidates)
                tied = [t for t in candidates if _day(t["due_date"]) == earliest]
                # Any one task tied for the earliest unfinished due date is acceptable.
                target = tied[0]
                for t in tied:
                    changed = dict(t, assigned_to_email=PEOPLE[destination])
                    if any(_key("project_tasks", p) == _key("project_tasks", changed) for p in actual["project_tasks"]):
                        target = t
                        break
                target["assigned_to_email"] = PEOPLE[destination]

    elif domain == "multi_domain":
        if number == "020":
            sources = [e for e in emails if _is(e, "inbox/outbox", "inbox") and
                       _is(e, "subject", "Update on Supply Chain Enhancement Workshop") and
                       _dt(e["sent_datetime"]).date() == date(2023, 10, 19)]
            senders = {_addresses(e["sender/recipient"])[0] for e in sources}
            if len(senders) != 1:
                raise ValueError("Ambiguous sender")
            person = next(p for p, address in PEOPLE.items() if address in senders)
            event(person, "Update on Supply Chain Enhancement Workshop", "2023-12-11 12:00:00", 90)
        elif number == "044":
            recent = any(_is(e, "inbox/outbox", "inbox") and _owned(e, "yuki", "sender/recipient") and
                         TODAY - timedelta(days=2) <= _dt(e["sent_datetime"]).date() <= TODAY for e in emails)
            if not recent:
                event("yuki", "Catch up with yuki", "2023-12-01 15:30:00")
        elif number in {"051", "056"}:
            person = "fatima" if number == "051" else "yuki"
            if not _met(events, person, 10):
                mail.append(_mail("send", PEOPLE[person], "Catch up soon?",
                                  "We haven't caught up in a while - can you send some availability over next week?"))
        elif number == "071":
            overdue = _overdue(tasks, "kofi")
            mail.append(_mail("send", PEOPLE["kofi"], "Overdue tasks" if overdue else "Good work this sprint",
                              "You have a few overdue tasks - can you update me on them?" if overdue else
                              "Nice work keeping on top of your tasks this sprint!"))
        elif number in {"084", "089"}:
            person = "olga" if number == "084" else "carlos"
            if _overdue(tasks, person):
                event(person, "Catch up on overdue tasks", tomorrow_only=True)
        else:
            # Raw analytics rows are not supplied: all five predicates are true
            # for this exact snapshot, as established by the correct references.
            if pre["analytics_data"] != ANALYTICS:
                raise ValueError("Unrecognized opaque analytics dataset")
            if number == "096":
                mail.append(_mail("send", PEOPLE["jinsoo"], "Update on average session duration",
                                  "I noticed average session duration was less than 41 - can you update me?"))
            elif number == "109":
                event("nadia", "Discuss engaged users", tomorrow_only=True)
            elif number in {"120", "121"}:
                counts = Counter(_addresses(t["assigned_to_email"])[0] for t in tasks
                                 if _is(t, "board", "Front end") and _is(t, "list_name", "Completed"))
                maximum = max(counts.values())
                owners = frozenset(p for p, count in counts.items() if count == maximum)
                new_task(owners, "Improve average session duration", "2023-12-08")
            elif number == "201":
                new_task("kofi", "Improve total visits", "2023-12-08")
                event("kofi", "Discuss total visits", tomorrow_only=True)
    return base, adds, mail


def _subject(value):
    return re.sub(r"^(?:(?:re|fw|fwd)\s*:\s*)+", "", _text(value))


def _message_text(actual, expected, recipient):
    actual, expected = _body(actual), _body(expected)
    if actual == expected:
        return True
    names = recipient.split("@")[0].split(".")
    greeting = rf"^(?:hi|hello|hey|dear)\s+(?:{re.escape(names[0])}|{re.escape(' '.join(names))})[,!:]?\s*"
    actual = re.sub(greeting, "", actual)
    actual = re.sub(r"\s+(?:thanks(?: again)?|thank you|best(?: regards)?|kind regards|regards|cheers|sincerely)[,!.]?\s*(?:sam[.!]?)?$", "", actual)
    return actual.strip() == expected


def _mail_match(row, wanted):
    if not _is(row, "inbox/outbox", "outbox") or _addresses(row["sender/recipient"]) != (wanted["recipient"],):
        return False
    if wanted["kind"] == "send":
        return _is(row, "subject", wanted["subject"]) and _message_text(row["body"], wanted["body"], wanted["recipient"])
    if wanted["kind"] == "forward":
        return any(_subject(row["subject"]) == _subject(source["subject"]) and
                   bool(_body(source["body"])) and _body(source["body"]) in _body(row["body"])
                   for source in wanted["sources"])
    if not any(_subject(row["subject"]) == _subject(source["subject"]) for source in wanted["sources"]):
        return False
    if _message_text(row["body"], wanted["body"], wanted["recipient"]):
        return True
    for source in wanted["sources"]:
        quoted = _body(source["body"])
        content = _body(row["body"])
        if quoted and content.endswith(quoted):
            prefix = content[:-len(quoted)].strip()
            prefix = re.split(r"\s+(?:on .{0,300}wrote:|-*\s*original message\s*-*|from:)", prefix, maxsplit=1)[0]
            if _message_text(prefix, wanted["body"], wanted["recipient"]):
                return True
    return False


def _deliveries(rows):
    deliveries = []
    for row in rows:
        if not _is(row, "inbox/outbox", "outbox"):
            raise ValueError("Unexpected incoming message")
        for recipient in _addresses(row["sender/recipient"]):
            deliveries.append(dict(row, **{"sender/recipient": recipient}))
    return deliveries


def _check_mail_trace(trace, wanted, original_emails):
    sources = {e.get("email_id"): e for e in original_emails if e.get("email_id") is not None}
    delivered = []
    for entry in trace:
        if not entry["ok"] or entry["tool"] not in MAIL_TOOLS:
            continue
        result = entry.get("result")
        if isinstance(result, str) and re.search(r"\b(?:not found|failed|invalid|error|could not|unable to)\b", result, re.I):
            continue
        args, tool = entry["args"], entry["tool"]
        if tool == "email.send_email":
            row = {"inbox/outbox": "outbox", "sender/recipient": args["recipient"],
                   "subject": args["subject"], "body": args["body"]}
            delivered.extend((r, None, None) for r in _deliveries([row]))
        else:
            source = sources[args["email_id"]]
            forward = tool == "email.forward_email"
            row = {"inbox/outbox": "outbox", "sender/recipient": args["recipient"] if forward else source["sender/recipient"],
                   "subject": source["subject"], "body": source["body"] if forward else args["body"]}
            delivered.extend((r, "forward" if forward else "reply", args["email_id"]) for r in _deliveries([row]))
    if not delivered:
        return True  # End state alone is sufficient; read tools are never mandatory.

    def match(delivery, requirement):
        row, kind, source_id = delivery
        if kind is not None and (requirement["kind"] != kind or
                                 source_id not in {s.get("email_id") for s in requirement["sources"]}):
            return False
        return _mail_match(row, requirement)
    return _bijection(delivered, wanted, match)


def _verify(task_id, pre, post, trace, answer):
    if not isinstance(task_id, str) or task_id not in TASK_IDS:
        return False
    if not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
        return False
    if answer is not None and not isinstance(answer, str):
        return False
    if set(pre) != set(post) or not set(SCHEMAS).union({"analytics_data", "directory_emails", "plots_data"}).issubset(pre):
        return False
    for entry in trace:
        if (not isinstance(entry, dict) or not {"tool", "args", "ok", "result", "error"}.issubset(entry) or
                not isinstance(entry["tool"], str) or not isinstance(entry["args"], dict) or
                type(entry["ok"]) is not bool or
                (entry["error"] is not None and not isinstance(entry["error"], str)) or
                (entry["ok"] and entry["error"] is not None)):
            return False
    for name in ("analytics_data", "directory_emails"):
        metadata = pre[name]
        if (not isinstance(metadata, dict) or set(metadata) != {"rows", "sha256"} or
                type(metadata["rows"]) is not int or metadata["rows"] < 0 or
                not isinstance(metadata["sha256"], str) or
                re.fullmatch(r"[0-9a-fA-F]{64}", metadata["sha256"]) is None):
            return False
    for name in set(pre) - set(SCHEMAS) - {"plots_data"}:
        if pre[name] != post[name]:
            return False
    old_plots, new_plots = pre["plots_data"], post["plots_data"]
    if (not isinstance(old_plots, dict) or not isinstance(new_plots, dict) or
            set(old_plots) != {"columns", "file_paths"} or set(new_plots) != set(old_plots) or
            old_plots["columns"] != new_plots["columns"] or
            not isinstance(old_plots["file_paths"], list) or not isinstance(new_plots["file_paths"], list) or
            any(not isinstance(p, str) for p in old_plots["file_paths"] + new_plots["file_paths"]) or
            Counter(old_plots["file_paths"]) - Counter(new_plots["file_paths"])):
        return False
    original = {t: _rows(pre, t) for t in SCHEMAS}
    actual = {t: _rows(post, t) for t in SCHEMAS}
    base, additions, wanted_mail = _expectations(task_id, original, actual, pre)
    for table in SCHEMAS:
        extra = _remaining(table, base[table], actual[table])
        if table == "emails":
            if not _bijection(_deliveries(extra), wanted_mail, _mail_match):
                return False
        elif not _bijection(extra, additions[table], _matches):
            return False
    return _check_mail_trace(trace, wanted_mail, original["emails"])


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS exactly when the requested workplace outcome is present.

    Malformed, unknown or unassessable episodes fail closed. Inputs are not
    modified, and no runtime resources, files, network or clock are accessed.
    """
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
