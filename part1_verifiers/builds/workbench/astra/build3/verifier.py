"""Deterministic, state-based grading for the 60 supplied workplace tasks.

No specification files are read here. Analytics snapshots contain only a digest;
their predicates are therefore established from successful analytics results.
"""

from __future__ import annotations

import ast
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from email.utils import getaddresses
import json
import math
import re
import unicodedata


NOW = datetime(2023, 11, 30)
TODAY = NOW.date()
TOMORROW = date(2023, 12, 1)
CAL, CRM, MAIL, PM = "calendar_events", "crm_data", "emails", "project_tasks"
SCHEMA = {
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
PEOPLE = {k: v + "@atlas.com" for k, v in PEOPLE.items()}
TASK_IDS = frozenset(
    ["calendar/" + x for x in "001 016 021 030 038 039 060 064 069 071 078 093".split()]
    + ["customer_relationship_manager/" + x for x in
       "004 008 009 019 039 042 047 052 063 071 077 078".split()]
    + ["email/" + x for x in "014 017 028 037 049 054 056 068 069 072 082 086".split()]
    + ["multi_domain/" + x for x in "020 044 051 056 071 084 089 096 109 120 121 201".split()]
    + ["project_management/" + x for x in "012 019 033 034 035 045 048 054 058 072 073 078".split()]
)
_TRANS = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"',
                       "–": "-", "—": "-", "‑": "-", "−": "-"})


def _text(value):
    if not isinstance(value, str):
        raise ValueError("text required")
    value = unicodedata.normalize("NFKC", value).translate(_TRANS)
    value = value.replace("\\r\\n", "\n").replace("\\n", "\n").replace("\\t", "\t")
    return " ".join(value.split()).casefold()


def _label(value):
    return " ".join(_text(value).replace("-", " ").replace("&", " and ").split())


def _dt(value):
    if not isinstance(value, str):
        raise ValueError("timestamp required")
    result = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    if result.tzinfo is not None:
        result = result.astimezone(timezone.utc).replace(tzinfo=None)
    return result


def _date(value):
    if not isinstance(value, str):
        raise ValueError("date required")
    return date.fromisoformat(value.strip())


def _number(value):
    if isinstance(value, bool):
        raise ValueError("boolean is not a number")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("finite number required")
    return result


def _addresses(value):
    if isinstance(value, str):
        value = [value.replace(";", ",")]
    if not isinstance(value, (tuple, list)) or not all(isinstance(x, str) for x in value):
        raise ValueError("email address required")
    result = [a.strip().casefold() for _, a in getaddresses(value)]
    if not result or any(not re.fullmatch(r"[^\s@,;<>]+@[^\s@,;<>]+", a) for a in result):
        raise ValueError("invalid email address")
    if len(result) != len(set(result)):
        raise ValueError("duplicate recipients")
    return frozenset(result)


def _person(value, name):
    return _addresses(value) == frozenset([PEOPLE[name]])


def _canon(field, value):
    if value is None:
        return None
    if field in ("event_start", "sent_datetime"):
        return _dt(value)
    if field in ("due_date", "last_contact_date", "follow_up_by"):
        return _date(value) if value else value
    if field == "duration":
        return _number(value)
    if field in ("participant_email", "assigned_to_email", "sender/recipient"):
        return _addresses(value)
    if field in ("event_name", "task_name", "board", "list_name", "status", "product_interest"):
        return _label(value)
    if field in ("subject", "body", "customer_name"):
        return _text(value)
    return value


def _same_row(left, right, id_field):
    # IDs on newly generated rows are deliberately immaterial.
    lk, rk = set(left) - {id_field}, set(right) - {id_field}
    return lk == rk and all(_canon(k, left[k]) == _canon(k, right[k]) for k in lk)


def _validate_table(table, domain):
    if not isinstance(table, dict) or set(table) != {"columns", "seed", "new"}:
        raise ValueError("invalid table")
    columns, seed, new = table["columns"], table["seed"], table["new"]
    if not isinstance(columns, list) or len(columns) != len(SCHEMA[domain]) or set(columns) != set(SCHEMA[domain]):
        raise ValueError("invalid columns")
    if not isinstance(seed, dict) or not isinstance(new, list) or not all(isinstance(k, str) for k in seed):
        raise ValueError("invalid records")
    id_field = SCHEMA[domain][0]
    seen = set()
    for key, row in list(seed.items()) + [(None, r) for r in new]:
        if row is None and key is not None:
            continue  # Both omitted seed keys and null tombstones mean deletion.
        required_columns = set(SCHEMA[domain]) - {id_field}
        if domain == MAIL and key is None:
            # Generated timestamps, like generated IDs, need not be serialized.
            required_columns -= {"sent_datetime"}
        if not isinstance(row, dict) or set(row) - set(columns) or not required_columns <= set(row):
            raise ValueError("missing fields")
        ident = row.get(id_field)
        if key is not None and (not isinstance(key, str) or ident != key):
            raise ValueError("inconsistent ID")
        if ident is not None:
            if not isinstance(ident, str) or not ident or ident in seen:
                raise ValueError("duplicate/invalid ID")
            seen.add(ident)
        for field, value in row.items():
            if value is not None:
                if field != "duration" and not isinstance(value, str):
                    raise ValueError("nontext field")
                canonical = _canon(field, value)
                if field in {"participant_email", "assigned_to_email"} and len(canonical) != 1:
                    raise ValueError("a single participant or assignee is required")
        required = required_columns.copy()
        if domain == CRM:
            required -= {"customer_email", "customer_phone", "last_contact_date", "follow_up_by", "notes"}
        if any(row[k] is None for k in required):
            raise ValueError("null required field")
        if any(isinstance(row[k], str) and not row[k].strip() for k in required):
            raise ValueError("empty required field")
        if domain == CAL and _number(row["duration"]) <= 0:
            raise ValueError("invalid event duration")
        if domain == MAIL and _label(row["inbox/outbox"]) not in {"inbox", "outbox"}:
            raise ValueError("invalid mailbox")
        if domain == CRM and (_label(row["status"]) not in {"lead", "qualified", "proposal", "won", "lost"}
                              or _label(row["product_interest"]) not in {"software", "hardware", "services", "consulting", "training"}):
            raise ValueError("invalid CRM category")
        if domain == PM and (_label(row["board"]) not in {"front end", "back end", "design"}
                             or _label(row["list_name"]) not in {"backlog", "in progress", "in review", "completed"}):
            raise ValueError("invalid project category")


def _rows(pre, domain):
    table = pre[domain]
    return ([(('seed', k), r) for k, r in table["seed"].items() if r is not None]
            + [(('new', i), r) for i, r in enumerate(table["new"])])


class _Plan:
    def __init__(self):
        self.edits = {}
        self.creates = {d: [] for d in SCHEMA}
        self.messages = []

    def change(self, domain, rows, **fields):
        for ref, row in rows:
            self.edits[domain, ref] = dict(row, **fields)

    def delete(self, domain, rows):
        for ref, _ in rows:
            self.edits[domain, ref] = None

    def event(self, participant, start, title, duration=30):
        self.creates[CAL].append(dict(participant_email=participant,
                                     event_start=start.isoformat(sep=" "),
                                     event_name=title, duration=duration))

    def task(self, participant, title, due):
        self.creates[PM].append(dict(assigned_to_email=participant, task_name=title,
                                    due_date=due, board="Front end", list_name="Backlog"))

    def send(self, recipient, subject, body):
        self.messages.append(dict(kind="send", recipients=_addresses(recipient), subject=subject, body=body))

    def respond(self, kind, sources, recipient=None, body=None):
        # Sources may contain tied most-recent messages, any one of which suffices.
        source_rows = [r for _, r in sources]
        if not source_rows:
            raise ValueError("missing source email")
        recipients = _addresses(recipient) if recipient else _addresses(source_rows[0]["sender/recipient"])
        self.messages.append(dict(kind=kind, recipients=recipients, sources=source_rows, body=body))


def _extreme(rows, field, latest=False):
    if not rows:
        raise ValueError("missing requested record")
    convert = _date if field == "due_date" else _dt
    target = (max if latest else min)(convert(r[field]) for _, r in rows)
    return [(ref, r) for ref, r in rows if convert(r[field]) == target]


def _inbox(pre, sender=None, subject=None):
    return [(ref, r) for ref, r in _rows(pre, MAIL)
            if _label(r["inbox/outbox"]) == "inbox"
            and (sender is None or _person(r["sender/recipient"], sender))
            and (subject is None or _text(r["subject"]) == _text(subject))]


def _latest_mail(rows):
    # Existing inbox entries on the stated day are usable even if their generated
    # timestamps are later than midnight. Also accept the strict as-of-now choice.
    present = [(k, r) for k, r in rows if _dt(r["sent_datetime"]).date() <= TODAY]
    choices = _extreme(present, "sent_datetime", True)
    arrived = [(k, r) for k, r in present if _dt(r["sent_datetime"]) <= NOW]
    if arrived:
        for entry in _extreme(arrived, "sent_datetime", True):
            if entry not in choices:
                choices.append(entry)
    return choices


def _met(pre, name, days):
    return any(_person(r["participant_email"], name)
               and NOW - timedelta(days=days) <= _dt(r["event_start"]) < NOW
               and _dt(r["event_start"]) + timedelta(minutes=_number(r["duration"])) <= NOW
               for _, r in _rows(pre, CAL))


def _overdue(pre, name):
    return any(_person(r["assigned_to_email"], name)
               and _label(r["list_name"]) != "completed" and _date(r["due_date"]) < TODAY
               for _, r in _rows(pre, PM))


def _free(pre, only_tomorrow=False):
    intervals = sorted((_dt(r["event_start"]),
                        _dt(r["event_start"]) + timedelta(minutes=_number(r["duration"])))
                       for _, r in _rows(pre, CAL))
    # The task specifies hours but does not exclude weekends.
    for offset in range(1 if only_tomorrow else 2 * len(intervals) + 14):
        day = TOMORROW + timedelta(days=offset)
        start, close = datetime.combine(day, time(9)), datetime.combine(day, time(18))
        for a, b in intervals:
            if b <= start:
                continue
            if a >= start + timedelta(minutes=30):
                break
            start = max(start, b)
        if start + timedelta(minutes=30) <= close:
            return start
    raise ValueError("no free slot in the requested period")


def _successful(call):
    if call["ok"] is not True or call["error"] is not None:
        return False
    result = call["result"]
    if isinstance(result, dict) and (result.get("success") is False or result.get("error")):
        return False
    if isinstance(result, str) and re.search(
            r"\b(error|failed|failure|not found|does not exist|invalid)\b", result, re.I):
        return False
    return True


def _decode_result(value):
    for _ in range(3):
        if not isinstance(value, str):
            return value
        if len(value) > 2_000_000:
            raise ValueError("oversized result")
        try:
            value = json.loads(value)
        except (ValueError, TypeError):
            try:
                value = ast.literal_eval(value)
            except (ValueError, SyntaxError):
                return value
    return value


def _analytics(trace, metric, since, threshold, greater):
    """Return a proven existential predicate; never infer it from an action/answer."""
    tool = {"duration": "analytics.get_average_session_duration",
            "engaged": "analytics.engaged_users_count", "visits": "analytics.total_visits_count"}[metric]
    begin, end = _date(since), TODAY
    seen, covered, aggregates = {}, set(), []
    for call in trace:
        if call["tool"] != tool or not _successful(call):
            continue
        args = call["args"]
        lo = _date(args["time_min"]) if args.get("time_min") else None
        hi = _date(args["time_max"]) if args.get("time_max") else None
        if lo and hi and lo > hi:
            raise ValueError("invalid analytic interval")
        result = _decode_result(call["result"])
        if isinstance(result, dict):
            for key in ("data", "result", "average_session_duration", "engaged_users", "total_visits"):
                if key in result and isinstance(result[key], (dict, list)):
                    result = result[key]
                    break
        daily = {}
        if isinstance(result, dict):
            for k, v in result.items():
                if isinstance(k, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", k):
                    daily[_date(k)] = None if v is None else _number(v)
            if len(daily) != len(result):
                continue
        elif isinstance(result, list):
            valid = True
            for r in result:
                if not isinstance(r, dict):
                    valid = False
                    break
                day = r.get("date", r.get("date_of_visit"))
                keys = {"duration": ("average_session_duration", "session_duration_seconds", "value"),
                        "engaged": ("engaged_users", "engaged_users_count", "value"),
                        "visits": ("total_visits", "total_visits_count", "value")}[metric]
                vals = [r[k] for k in keys if k in r]
                if day is None or len(vals) != 1:
                    valid = False
                    break
                d, v = _date(day), _number(vals[0])
                if d in daily and daily[d] != v:
                    raise ValueError("contradictory analytics")
                daily[d] = v
            if not valid:
                continue
        elif isinstance(result, (int, float, str)) and not isinstance(result, bool):
            try:
                val = _number(result)
            except (ValueError, TypeError):
                continue
            if lo is not None and hi == lo:
                daily[lo] = val
            elif metric == "duration" and lo is not None and hi is not None and begin <= lo <= hi <= end:
                aggregates.append(val)
                continue  # An aggregate cannot establish the absence of daily violations.
            else:
                continue
        else:
            continue
        if any((lo and d < lo) or (hi and d > hi) for d in daily):
            raise ValueError("analytics outside query bounds")
        if any((v is None and metric != "duration") or (v is not None and v < 0) for v in daily.values()):
            raise ValueError("invalid analytics value")
        for d, v in daily.items():
            if d in seen and seen[d] != v:
                raise ValueError("contradictory analytics")
            seen[d] = v
            if begin <= d <= end:
                covered.add(d)
        # A successful date-keyed result describes the entire requested interval;
        # absent days can mean no sessions, particularly for averages.
        if lo is not None and hi is not None:
            a, b = max(lo, begin), min(hi, end)
            if a <= b:
                covered.update(a + timedelta(days=i) for i in range((b - a).days + 1))
                if metric in {"engaged", "visits"}:
                    for i in range((b - a).days + 1):
                        d = a + timedelta(days=i)
                        if d not in daily:
                            if d in seen and seen[d] != 0:
                                raise ValueError("contradictory zero count")
                            seen[d] = 0.0
    compare = (lambda x: x > threshold) if greater else (lambda x: x < threshold)
    if any(compare(v) for d, v in seen.items() if begin <= d <= end and v is not None):
        return True
    if any(compare(v) for v in aggregates):
        return True
    if len(covered) == (end - begin).days + 1:
        return False
    raise ValueError("analytics condition not established")


def _build_plans(task_id, pre, trace):
    domain, number = task_id.split("/")
    plan = _Plan()
    if domain == "calendar":
        rows = _rows(pre, CAL)
        if number in {"001", "016", "021"}:
            day = {"001": "2023-12-13", "016": "2023-12-08", "021": "2023-12-04"}[number]
            targets = [(k, r) for k, r in rows if _dt(r["event_start"]).date() == _date(day)
                       and (number != "021" or _person(r["participant_email"], "yuki"))]
            targets = _extreme(targets, "event_start", number == "016")
            plans = []
            for target in targets:
                p = _Plan()
                if number == "001":
                    p.delete(CAL, [target])
                elif number == "016":
                    p.change(CAL, [target], event_name="feedback discussion")
                else:
                    start = _dt(target[1]["event_start"]) + timedelta(minutes=90)
                    finish = start + timedelta(minutes=_number(target[1]["duration"]))
                    if start.time() < time(9) or finish.date() != start.date() or finish.time() > time(18):
                        continue
                    p.change(CAL, [target], event_start=start.isoformat(sep=" "))
                plans.append(p)
            return plans
        if number in {"030", "038", "039", "093"}:
            title = {"030": "Year-End Performance Assessment", "038": "Quarterly Sales Review",
                     "039": "team evaluation", "093": "health & wellness expo"}[number]
            targets = [(k, r) for k, r in rows if _label(r["event_name"]) == _label(title)
                       and _dt(r["event_start"]) >= NOW]
            if number != "093":
                return [_delete_plan(CAL, [t]) for t in _extreme(targets, "event_start")]
            plan.delete(CAL, targets)
        elif number in {"060", "064", "069"}:
            who, days = {"060": ("sofia", 3), "064": ("amir", 4), "069": ("carlos", 7)}[number]
            if not _met(pre, who, days):
                plan.event(PEOPLE[who], _free(pre), None if number == "060" else "catch-up")
        elif number in {"071", "078"}:
            day = TOMORROW if number == "071" else date(2023, 12, 5)
            targets = [(k, r) for k, r in rows if _dt(r["event_start"]).date() == day
                       and (_dt(r["event_start"]).time() < time(12) if number == "071"
                            else _dt(r["event_start"]).time() >= time(15))]
            plan.delete(CAL, targets)
        return [plan]

    if domain == "customer_relationship_manager":
        rows = _rows(pre, CRM)
        names = {"004": ("Quinn Harris", "Won"), "008": ("Jordan Jones", "Won"),
                 "009": ("Jamie Davis", "Lead"), "019": ("Jaden White", None),
                 "039": ("Jamie Martin", PEOPLE["sofia"])}
        if number in names:
            name, value = names[number]
            targets = [(k, r) for k, r in rows if _text(r["customer_name"]) == _text(name)]
            if not targets:
                raise ValueError("missing customer")
            if number == "019":
                plan.delete(CRM, targets)
            else:
                plan.change(CRM, targets, **{("assigned_to_email" if number == "039" else "status"): value})
        elif number in {"042", "047", "052", "063"}:
            owner, product, statuses, assignee = {
                "042": ("nadia", "Training", {"lead"}, "lena"),
                "047": ("lena", "Services", {"lead"}, "sofia"),
                "052": ("nadia", "Consulting", {"qualified", "proposal"}, "raj"),
                "063": ("lena", "Hardware", {"qualified"}, None),
            }[number]
            targets = [(k, r) for k, r in rows if _person(r["assigned_to_email"], owner)
                       and _label(r["product_interest"]) == _label(product)
                       and _label(r["status"]) in statuses]
            if assignee:
                plan.change(CRM, targets, assigned_to_email=PEOPLE[assignee])
            else:
                plan.delete(CRM, targets)
        else:
            product, weeks = ("Hardware", 5) if number == "078" else ("Software", 6)
            cutoff = TODAY - timedelta(weeks=weeks)
            targets = [(k, r) for k, r in rows if _label(r["status"]) == "proposal"
                       and _label(r["product_interest"]) == _label(product)
                       and r["last_contact_date"] and _date(r["last_contact_date"]) <= cutoff]
            plan.change(CRM, targets, status="Lost")
        return [plan]

    if domain == "email":
        if number in {"014", "017"}:
            sender = "nia" if number == "014" else "nadia"
            targets = [(k, r) for k, r in _inbox(pre, sender)
                       if TODAY - timedelta(days=4) <= _dt(r["sent_datetime"]).date() <= TODAY]
            plan.delete(MAIL, targets)
        elif number == "028":
            plan.send(PEOPLE["dmitri"], "Update on Product Launch Analysis",
                      "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
                      "When are you free?\n\nThanks,\n\nSam")
        elif number in {"037", "082", "086"}:
            sender = {"037": "raj", "082": "chenwei", "086": "amir"}[number]
            subject = "Update on IT Systems Update Briefing" if number == "037" else None
            body = "Thanks for the update - I will get back to you tomorrow." if number == "037" else "Got it, thank you!"
            plan.respond("reply", _latest_mail(_inbox(pre, sender, subject)), body=body)
        elif number == "049":
            targets = [(k, r) for k, r in _inbox(pre, "nia", "Update on introductory call")
                       if date(2023, 11, 20) <= _dt(r["sent_datetime"]).date() <= date(2023, 11, 26)]
            for target in targets:
                plan.respond("forward", [target], PEOPLE["carlos"])
        else:
            sender, subject, recipient = {
                "054": (None, "Task Update on Add animation to form submission button", PEOPLE["raj"]),
                "056": (None, "Task Update on Design logo for blog", PEOPLE["yuki"]),
                "068": ("akira", None, PEOPLE["anaya"]),
                "069": ("olga", None, PEOPLE["raj"]),
                "072": (None, "Update on IT Systems Update Briefing", PEOPLE["dmitri"] + "," + PEOPLE["yuki"]),
            }[number]
            plan.respond("forward", _latest_mail(_inbox(pre, sender, subject)), recipient)
        return [plan]

    if domain == "project_management":
        rows = _rows(pre, PM)
        if number in {"012", "019"}:
            who, title, due = (("jinsoo", "Create wireframe for dashboard", "2023-12-04") if number == "012"
                               else ("yuki", "Fix bug in user authentication module", "2023-12-06"))
            plan.task(PEOPLE[who], title, due)
        elif number in {"033", "034", "035", "045", "048", "054", "058"}:
            who, stage, field, value = {
                "033": ("fatima", "in review", "list_name", "Completed"),
                "034": ("luis", "in review", "list_name", "Completed"),
                "035": ("fatima", "in review", "list_name", "Completed"),
                "045": ("santiago", "in progress", "assigned_to_email", PEOPLE["leila"]),
                "048": ("chenwei", "in progress", "assigned_to_email", PEOPLE["yuki"]),
                "054": ("jinsoo", "in progress", "list_name", "Backlog"),
                "058": ("santiago", "in progress", "list_name", "Backlog"),
            }[number]
            plan.change(PM, [(k, r) for k, r in rows if _person(r["assigned_to_email"], who)
                             and _label(r["list_name"]) == stage], **{field: value})
        else:
            who, to = {"072": ("nia", "olga"), "073": ("anaya", "nia"), "078": ("fatima", "kofi")}[number]
            targets = [(k, r) for k, r in rows if _person(r["assigned_to_email"], who)
                       and _label(r["list_name"]) != "completed"]
            plans = []
            for target in _extreme(targets, "due_date"):
                p = _Plan()
                p.change(PM, [target], assigned_to_email=PEOPLE[to])
                plans.append(p)
            return plans
        return [plan]

    if number == "020":
        title = "Update on Supply Chain Enhancement Workshop"
        sources = [r for _, r in _inbox(pre, subject=title) if _dt(r["sent_datetime"]).date() == date(2023, 10, 19)]
        if not sources:
            raise ValueError("missing source")
        plans = []
        for source in sources:
            p = _Plan()
            p.event(source["sender/recipient"], datetime(2023, 12, 11, 12), title, 90)
            plans.append(p)
        return plans
    if number == "044":
        recent = any(TODAY - timedelta(days=2) <= _dt(r["sent_datetime"]).date() <= TODAY
                     for _, r in _inbox(pre, "yuki"))
        if not recent:
            plan.event(PEOPLE["yuki"], datetime(2023, 12, 1, 15, 30), "Catch up with yuki")
    elif number in {"051", "056"}:
        who = "fatima" if number == "051" else "yuki"
        if not _met(pre, who, 10):
            plan.send(PEOPLE[who], "Catch up soon?",
                      "We haven't caught up in a while - can you send some availability over next week?")
    elif number == "071":
        if _overdue(pre, "kofi"):
            plan.send(PEOPLE["kofi"], "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
        else:
            plan.send(PEOPLE["kofi"], "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")
    elif number in {"084", "089"}:
        who = "olga" if number == "084" else "carlos"
        if _overdue(pre, who):
            plan.event(PEOPLE[who], _free(pre, True), "Catch up on overdue tasks")
    elif number == "096":
        if _analytics(trace, "duration", "2023-10-17", 41, False):
            plan.send(PEOPLE["jinsoo"], "Update on average session duration",
                      "I noticed average session duration was less than 41 - can you update me?")
    elif number == "109":
        if _analytics(trace, "engaged", "2023-09-10", 1, False):
            plan.event(PEOPLE["nadia"], _free(pre, True), "Discuss engaged users")
    elif number in {"120", "121"}:
        since, limit = ("2023-11-27", 19) if number == "120" else ("2023-10-03", 41)
        if _analytics(trace, "duration", since, limit, True):
            counts = Counter(next(iter(_addresses(r["assigned_to_email"]))) for _, r in _rows(pre, PM)
                             if _label(r["board"]) == "front end" and _label(r["list_name"]) == "completed")
            if not counts:
                raise ValueError("no eligible assignee")
            winners = {k for k, v in counts.items() if v == max(counts.values())}
            plan.task(winners, "Improve average session duration", {"2023-12-01", "2023-12-08"})
    elif number == "201":
        if _analytics(trace, "visits", "2023-09-18", 3, True):
            plan.task(PEOPLE["kofi"], "Improve total visits", {"2023-12-01", "2023-12-08"})
            plan.event(PEOPLE["kofi"], _free(pre, True), "Discuss total visits")
        else:
            plan.send(PEOPLE["kofi"], "New leads for you", "total visits looks good, so there are new leads for you")
            plan.change(CRM, [(k, r) for k, r in _rows(pre, CRM)
                              if _person(r["assigned_to_email"], "sofia") and _label(r["status"]) == "lead"],
                        assigned_to_email=PEOPLE["kofi"])
    return [plan]


def _delete_plan(domain, rows):
    plan = _Plan()
    plan.delete(domain, rows)
    return plan


def _strip_subject(value):
    value = _text(value)
    return re.sub(r"^(?:(?:re|fw|fwd)\s*:\s*)+", "", value)


def _body_equal(actual, expected):
    a, b = _text(actual), _text(expected)
    if a == b:
        return True
    # Conventional greetings and signatures are harmless additions to short replies.
    a = re.sub(r"^(?:hi|hello|hey|dear)\s+(?:" + "|".join(PEOPLE) + r")[,!:.]?\s+", "", a)
    a = re.sub(r"\s+(?:(?:best(?: regards)?|kind regards|regards|thanks|thank you|cheers)[,!:.]?\s+)?sam[.!]?$", "", a)
    return a == b


def _forward_body(actual, source):
    original = _text(source["body"])
    raw = actual.replace("\\n", "\n").replace("\\r", "\r")
    raw = re.sub(r"(?m)^\s*>\s?", "", raw)
    a = _text(raw)
    if a == original:
        return True
    if not original or original not in a:
        return False
    prefix, suffix = a.split(original, 1)
    if suffix.strip() and not re.fullmatch(r"\s*(?:(?:best|regards|thanks|cheers)[,!]?\s*)?sam[.!]?\s*", suffix):
        return False
    # Accept native forwarding envelopes and short conventional cover notes only.
    prefix = re.sub(r"^(?:fyi[.!:]?|please see (?:below|the forwarded (?:email|message))[.!:]?)\s*", "", prefix.strip())
    if not prefix:
        return True
    if not re.match(r"^-*\s*(?:begin\s+)?(?:forwarded|original)\s+(?:message|email)\s*:?\s*-*", prefix):
        return False
    prefix = re.sub(r"^-*\s*(?:begin\s+)?(?:forwarded|original)\s+(?:message|email)\s*:?\s*-*", "", prefix).strip()
    if not prefix:
        return True
    # Header values may contain original date formatting or display names.
    # Every header must be recognizable, and its subject/sender must match.
    parts = re.split(r"\b(from|sent|date|to|subject):\s*", prefix)
    if parts[0].strip() or len(parts) < 3:
        return False
    for key, value in zip(parts[1::2], parts[2::2]):
        value = value.strip().strip("- ")
        if key == "from" and not (_text(source["sender/recipient"]) in value):
            return False
        if key == "subject" and _strip_subject(value) != _strip_subject(source["subject"]):
            return False
        if key in {"sent", "date"} and not re.fullmatch(r"[\w\s,:/+().-]+", value):
            return False
        if key == "to" and not ("sam" in value or "@atlas.com" in value):
            return False
    return True


def _message_matches(row, spec, source_id=None, action=None):
    recipients = _addresses(row["sender/recipient"])
    if not recipients <= spec["recipients"]:
        return False
    if spec["kind"] == "send":
        return (source_id is None and _text(row["subject"]) == _text(spec["subject"])
                and _body_equal(row["body"], spec["body"]))
    if action is not None and action != spec["kind"]:
        return False
    for source in spec["sources"]:
        if source_id is not None and source.get("email_id") != source_id:
            continue
        if _strip_subject(row["subject"]) != _strip_subject(source["subject"]):
            continue
        if spec["kind"] == "reply":
            if _body_equal(row["body"], spec["body"]):
                return True
        elif _forward_body(row["body"], source):
            return True
    return False


def _deliveries_match(rows, specs, complete=True):
    required = {(i, address) for i, spec in enumerate(specs) for address in spec["recipients"]}
    possibilities = []
    for row, source_id, action in rows:
        if _label(row["inbox/outbox"]) != "outbox":
            return False
        options = []
        for i, spec in enumerate(specs):
            if _message_matches(row, spec, source_id, action):
                options.append({(i, address) for address in _addresses(row["sender/recipient"])})
        if not options:
            return False
        possibilities.append(options)
    possibilities.sort(key=len)
    if len(possibilities) > len(required):
        return False

    def match(index, used):
        if index == len(possibilities):
            return used == required if complete else True
        return any(not (option & used) and match(index + 1, used | option)
                   for option in possibilities[index])

    return match(0, set())


def _trace_messages(trace, pre):
    sources = {r.get("email_id"): r for _, r in _rows(pre, MAIL) if r.get("email_id")}
    result = []
    for call in trace:
        tool, args = call["tool"], call["args"]
        if tool not in {"email.send_email", "email.forward_email", "email.reply_email"} or not _successful(call):
            continue
        if tool == "email.send_email":
            row = {"inbox/outbox": "outbox", "sender/recipient": args["recipient"],
                   "subject": args["subject"], "body": args["body"]}
            result.append((row, None, None))
        else:
            source_id = args["email_id"]
            source = sources[source_id]
            kind = "forward" if tool == "email.forward_email" else "reply"
            row = {"inbox/outbox": "outbox", "sender/recipient": args["recipient"] if kind == "forward" else source["sender/recipient"],
                   "subject": source["subject"], "body": source["body"] if kind == "forward" else args["body"]}
            result.append((row, source_id, kind))
    return result


def _created_matches(row, spec):
    for field, expected in spec.items():
        if expected is None:  # An unspecified meeting name may be any nonempty title.
            if not isinstance(row[field], str) or not row[field].strip():
                return False
        elif isinstance(expected, set):
            if not any(_canon(field, row[field]) == _canon(field, x) for x in expected):
                return False
        elif _canon(field, row[field]) != _canon(field, expected):
            return False
    return True


def _check_plan(plan, pre, post, sent):
    for domain in SCHEMA:
        before, after = pre[domain], post[domain]
        id_field = SCHEMA[domain][0]
        for key, old in before["seed"].items():
            expected = plan.edits.get((domain, ('seed', key)), old)
            actual = after["seed"].get(key)
            if expected is None:
                if actual is not None:
                    return False
            elif actual is None or not _same_row(expected, actual, id_field):
                return False
        added = list(after["new"]) + [r for k, r in after["seed"].items()
                                      if k not in before["seed"] and r is not None]
        for index, old in enumerate(before["new"]):
            expected = plan.edits.get((domain, ('new', index)), old)
            if expected is not None:
                matched = next((i for i, r in enumerate(added) if _same_row(expected, r, id_field)), None)
                if matched is None:
                    return False
                added.pop(matched)
        if domain == MAIL:
            if not _deliveries_match([(r, None, None) for r in added], plan.messages):
                return False
        else:
            specs = plan.creates[domain]
            if len(added) != len(specs):
                return False
            for spec in specs:
                matched = next((i for i, r in enumerate(added) if _created_matches(r, spec)), None)
                if matched is None:
                    return False
                added.pop(matched)
    # Sends cannot be undone by deleting their outbox records. Successful sends in
    # the trace must also be authorized; failed calls and reversible detours don't count.
    return _deliveries_match(sent, plan.messages, complete=False)


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS exactly when the requested final database state is established."""
    try:
        if not isinstance(task_id, str) or task_id not in TASK_IDS:
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict) or set(pre) != set(post):
            return "FAIL"
        if not isinstance(trace, list) or (answer is not None and not isinstance(answer, str)):
            return "FAIL"
        for call in trace:
            if (not isinstance(call, dict) or not {"tool", "args", "ok", "result", "error"} <= set(call)
                    or not isinstance(call["tool"], str) or not isinstance(call["args"], dict)
                    or not isinstance(call["ok"], bool)):
                return "FAIL"
        for domain in SCHEMA:
            _validate_table(pre[domain], domain)
            _validate_table(post[domain], domain)
        for key in set(pre) - set(SCHEMA):
            if key == "plots_data":
                a, b = pre[key], post[key]
                if (not isinstance(a, dict) or not isinstance(b, dict) or set(a) != set(b)
                        or a.get("columns") != b.get("columns")
                        or not isinstance(a.get("file_paths"), list) or not isinstance(b.get("file_paths"), list)
                        or not all(isinstance(x, str) for x in b["file_paths"])
                        or Counter(a["file_paths"]) - Counter(b["file_paths"])):
                    return "FAIL"
            elif pre[key] != post[key]:
                return "FAIL"
        sent = _trace_messages(trace, pre)
        plans = _build_plans(task_id, pre, trace)
        return "PASS" if any(_check_plan(p, pre, post, sent) for p in plans) else "FAIL"
    except Exception:
        return "FAIL"
