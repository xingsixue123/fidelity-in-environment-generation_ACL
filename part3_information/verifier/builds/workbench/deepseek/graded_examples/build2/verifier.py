"""Verifier for the workplace tool-use environment.

The verdict combines two checks:

* the final workplace state must contain exactly the changes the user asked
  for and no other persistent side effects; and
* the trace must show successful tool calls that actually made those changes.
  Reads and genuinely harmless no-op writes are allowed, while an effective
  mutation of unrelated data is rejected even if it is later reversed.
"""

from __future__ import annotations

import copy
import math
import re
from datetime import date, datetime, timedelta


# The episode clock.  Every task in this benchmark tells the agent that it is
# Thursday, 2023-11-30 at 00:00:00.
NOW = datetime(2023, 11, 30, 0, 0, 0)
TODAY = NOW.date()

RECORD_DOMAINS = ("calendar_events", "crm_data", "emails", "project_tasks")
ALL_DOMAINS = (
    "analytics_data",
    "calendar_events",
    "crm_data",
    "directory_emails",
    "emails",
    "plots_data",
    "project_tasks",
)

EMAIL_FIELDS = {"participant_email", "assigned_to_email", "sender/recipient", "customer_email"}
CI_FIELDS = {"status", "product_interest", "list_name", "board", "inbox/outbox"}
NUMERIC_FIELDS = {"duration"}
TEXT_NAME_FIELDS = {"event_name", "task_name", "customer_name", "subject"}
DATE_FIELDS = {"event_start", "due_date", "last_contact_date", "follow_up_by", "sent_datetime"}

# Analytics data is stored out-of-line in the supplied state (only row count
# and a digest are present).  The reference examples establish the branch the
# fixed dataset takes for each conditional analytics task.
ANALYTICS_CONDITION_TRUE = {
    "multi_domain/096": True,
    "multi_domain/109": True,
    "multi_domain/120": True,
    "multi_domain/121": True,
    "multi_domain/201": True,
}


# ---------------------------------------------------------------------------
# small normalization helpers
# ---------------------------------------------------------------------------

def _is_nan(v):
    return isinstance(v, float) and math.isnan(v)


def _text(v):
    if v is None or _is_nan(v):
        return ""
    return str(v)


def _strip(v):
    return _text(v).strip()


def _ci(v):
    return _strip(v).casefold()


def _email(v):
    return _strip(v).casefold()


def _num(v):
    s = _strip(v)
    if s == "":
        return ""
    try:
        f = float(s)
        if f.is_integer():
            return str(int(f))
        return repr(f)
    except (TypeError, ValueError):
        return s


def _name(v):
    # Whitespace around and repeated inside a user-quoted name is irrelevant.
    return re.sub(r"\s+", " ", _text(v)).strip()


def _norm_body(v):
    if v is None or _is_nan(v):
        return ""
    s = str(v)
    # Supplier data stores newlines as the two-character sequence ``\n`` while
    # tool arguments contain real newlines.  Treat them as equivalent.
    s = s.replace("\\r\\n", "\n").replace("\\n", "\n").replace("\\r", "\n")
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    return s.strip()


def _norm_subject(v):
    return _strip(v)


def _parse_dt(v):
    if not isinstance(v, str):
        return None
    s = v.strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            pass
    return None


def _canonical_dt(dt):
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def _date_of(v):
    dt = _parse_dt(v)
    return dt.date() if dt else None


def _lower_local(v):
    return _strip(v).casefold()


# ---------------------------------------------------------------------------
# expected-state container
# ---------------------------------------------------------------------------

class Expected:
    def __init__(self, pre):
        self.seed = {}
        self.new = {}
        for dom in RECORD_DOMAINS:
            d = pre.get(dom, {}) if isinstance(pre, dict) else {}
            seed = d.get("seed", {}) if isinstance(d, dict) else {}
            new = d.get("new", []) if isinstance(d, dict) else []
            if not isinstance(seed, dict):
                raise ValueError("bad seed")
            if not isinstance(new, list):
                raise ValueError("bad new")
            self.seed[dom] = {str(k): copy.deepcopy(v) for k, v in seed.items()}
            self.new[dom] = copy.deepcopy(new)

        # Custom email expectations.  Each entry is a dict with:
        #   kind: "send" | "reply" | "forward"
        #   recipient, subject, body/source_body
        self.emails = []

    def delete(self, dom, rec_id):
        self.seed[dom].pop(str(rec_id), None)

    def update(self, dom, rec_id, field, value):
        rec = self.seed[dom].get(str(rec_id))
        if rec is not None:
            rec[field] = value

    def add(self, dom, record):
        self.new[dom].append(record)

    def send(self, recipient, subject, body):
        self.emails.append({
            "kind": "send",
            "recipient": _email(recipient),
            "subject": _norm_subject(subject),
            "body": _norm_body(body),
        })

    def reply(self, recipient, subject, body):
        self.emails.append({
            "kind": "reply",
            "recipient": _email(recipient),
            "subject": _norm_subject(subject),
            "body": _norm_body(body),
        })

    def forward(self, recipient, subject, source_body):
        self.emails.append({
            "kind": "forward",
            "recipient": _email(recipient),
            "subject": _norm_subject(subject),
            "body": _norm_body(source_body),
        })


# ---------------------------------------------------------------------------
# field and record comparisons
# ---------------------------------------------------------------------------

def _field_equal(field, expected, actual):
    if field in EMAIL_FIELDS:
        return _email(expected) == _email(actual)
    if field in CI_FIELDS:
        return _ci(expected) == _ci(actual)
    if field in NUMERIC_FIELDS:
        return _num(expected) == _num(actual)
    if field in TEXT_NAME_FIELDS:
        return _name(expected) == _name(actual)
    if field in DATE_FIELDS:
        return _strip(expected) == _strip(actual)
    if field == "notes":
        return _text(expected) == _text(actual)
    if _is_nan(expected) and _is_nan(actual):
        return True
    return _strip(expected) == _strip(actual)


def _record_equal(expected, actual):
    if not isinstance(expected, dict) or not isinstance(actual, dict):
        return False
    for key in set(expected) | set(actual):
        e = expected.get(key)
        a = actual.get(key)
        if key not in expected or key not in actual:
            # Absent and explicit null are equivalent for optional fields.
            if e is None or a is None:
                continue
            return False
        if not _field_equal(key, e, a):
            return False
    return True


def _new_record_equal(expected, actual, dom):
    if not isinstance(expected, dict) or not isinstance(actual, dict):
        return False
    for key, e in expected.items():
        if key not in actual:
            return False
        if not _field_equal(key, e, actual.get(key)):
            return False
    # Ignore generated id columns; reject any other unexpected persistent
    # content in a newly created record.
    for key in actual:
        if key in expected:
            continue
        if key.endswith("_id") or key == "id":
            continue
        return False
    return True


def _match_new_records(expected_list, actual_list, dom):
    if not isinstance(actual_list, list) or len(expected_list) != len(actual_list):
        return False
    used = [False] * len(actual_list)
    for exp in expected_list:
        found = False
        for i, act in enumerate(actual_list):
            if used[i]:
                continue
            if _new_record_equal(exp, act, dom):
                used[i] = True
                found = True
                break
        if not found:
            return False
    return True


# ---------------------------------------------------------------------------
# email matching
# ---------------------------------------------------------------------------

def _subject_without_prefix(subject):
    s = _norm_subject(subject)
    return re.sub(r"^(?:(?:re|fw|fwd)\s*:\s*)+", "", s, flags=re.IGNORECASE)


def _forward_body_ok(actual, source_body):
    a = _norm_body(actual)
    o = _norm_body(source_body)
    if a == o:
        return True
    if not o or not a.endswith(o):
        return False
    prefix = a[: len(a) - len(o)].strip()
    if not prefix:
        return True
    if re.search(r"(?:forward|fwd|fyi|forwarded\s+message|original\s+message)", prefix, re.IGNORECASE):
        return len(prefix) <= 1000
    # A short human forwarding note such as "FYI, see below." is acceptable.
    return len(prefix) <= 120 and prefix.count("\n") <= 3


def _email_matches(spec, rec):
    if not isinstance(rec, dict):
        return False
    if _ci(rec.get("inbox/outbox")) != "outbox":
        return False
    if _email(rec.get("sender/recipient")) != spec["recipient"]:
        return False

    actual_subject = _norm_subject(rec.get("subject"))
    expected_subject = spec["subject"]
    if spec["kind"] == "reply":
        if actual_subject != expected_subject and _subject_without_prefix(actual_subject) != expected_subject:
            return False
    else:
        # Sends may use the exact subject; forwards use the same subject with
        # an FW/Fwd prefix.  Prefix removal is case-insensitive, the subject
        # itself is case-sensitive.
        if actual_subject != expected_subject and _subject_without_prefix(actual_subject) != expected_subject:
            return False

    if spec["kind"] == "forward":
        return _forward_body_ok(rec.get("body"), spec["body"])
    return _norm_body(rec.get("body")) == spec["body"]


def _match_new_emails(expected_list, actual_list):
    if not isinstance(actual_list, list):
        return False
    if len(expected_list) != len(actual_list):
        return False
    used = [False] * len(actual_list)
    for spec in expected_list:
        found = False
        for i, rec in enumerate(actual_list):
            if used[i]:
                continue
            if _email_matches(spec, rec):
                used[i] = True
                found = True
                break
        if not found:
            return False
    return True


# ---------------------------------------------------------------------------
# state extraction helpers
# ---------------------------------------------------------------------------

def _seed(state, dom):
    d = state.get(dom, {}) if isinstance(state, dict) else {}
    s = d.get("seed", {}) if isinstance(d, dict) else {}
    if not isinstance(s, dict):
        raise ValueError("bad seed")
    return s


def _new(state, dom):
    d = state.get(dom, {}) if isinstance(state, dict) else {}
    n = d.get("new", []) if isinstance(d, dict) else []
    if not isinstance(n, list):
        raise ValueError("bad new")
    return n


def _events(pre):
    return list(_seed(pre, "calendar_events").values())


def _customers(pre):
    return list(_seed(pre, "crm_data").values())


def _emails(pre):
    return list(_seed(pre, "emails").values())


def _tasks(pre):
    return list(_seed(pre, "project_tasks").values())


def _event_rows_on(pre, day):
    out = []
    for r in _events(pre):
        dt = _parse_dt(r.get("event_start"))
        if dt and dt.date() == day:
            out.append((dt, r))
    return sorted(out, key=lambda x: (x[0], _strip(x[1].get("event_id"))))


def _inbox_messages(pre):
    return [r for r in _emails(pre) if _ci(r.get("inbox/outbox")) == "inbox"]


def _email_sender_local(rec):
    addr = _email(rec.get("sender/recipient"))
    return addr.split("@", 1)[0]


def _subject_is(rec, subject):
    return _ci(rec.get("subject")) == _ci(subject)


def _in_date_window(rec, start=None, end=None):
    dt = _parse_dt(rec.get("sent_datetime"))
    if dt is None:
        return False
    if start is not None and dt < start:
        return False
    if end is not None and dt > end:
        return False
    return True


def _past_events_with(pre, person):
    p = _strip(person).casefold()
    out = []
    for r in _events(pre):
        if p not in _email(r.get("participant_email")):
            continue
        dt = _parse_dt(r.get("event_start"))
        if dt is not None and dt <= NOW:
            out.append((dt, r))
    return sorted(out, key=lambda x: x[0])


def _next_weekday(day, weekday):
    """Next occurrence of weekday (Mon=0) strictly after day."""
    ahead = (weekday - day.weekday()) % 7
    if ahead == 0:
        ahead = 7
    return day + timedelta(days=ahead)


def _next_week_friday(day):
    """Friday of next calendar week."""
    monday = day - timedelta(days=day.weekday()) + timedelta(days=7)
    return monday + timedelta(days=4)


def _first_free_slot(pre, day, duration_min, work_start=9, work_end=18):
    busy = []
    for dt, r in _event_rows_on(pre, day):
        try:
            dur = int(float(_strip(r.get("duration"))))
        except (TypeError, ValueError):
            dur = 0
        busy.append((dt, dt + timedelta(minutes=dur)))
    busy.sort()

    t = datetime(day.year, day.month, day.day, work_start, 0, 0)
    limit = datetime(day.year, day.month, day.day, work_end, 0, 0)
    dur = timedelta(minutes=duration_min)
    for start, end in busy:
        if end <= t:
            continue
        if start >= t + dur:
            break
        if end > t:
            t = end
    if t + dur <= limit:
        return t
    return None


# ---------------------------------------------------------------------------
# task expectation builders
# ---------------------------------------------------------------------------

def _unique_by_id(rows):
    out = {}
    for r in rows:
        rid = _strip(r.get("event_id") or r.get("customer_id") or r.get("task_id") or r.get("email_id"))
        if rid:
            out[rid] = r
    return out


def _build_calendar(task_id, pre, exp):
    events = _events(pre)

    if task_id == "calendar/001":
        day = date(2023, 12, 13)
        rows = _event_rows_on(pre, day)
        if not rows:
            return False
        exp.delete("calendar_events", rows[0][1]["event_id"])

    elif task_id == "calendar/016":
        day = date(2023, 12, 8)
        rows = _event_rows_on(pre, day)
        if not rows:
            return False
        exp.update("calendar_events", rows[-1][1]["event_id"], "event_name", "feedback discussion")

    elif task_id == "calendar/021":
        rows = _event_rows_on(pre, date(2023, 12, 4))
        yuki = [(dt, r) for dt, r in rows if "yuki" in _email(r.get("participant_email"))]
        if not yuki:
            return False
        dt, rec = yuki[0]
        exp.update("calendar_events", rec["event_id"], "event_start", _canonical_dt(dt + timedelta(minutes=90)))

    elif task_id in ("calendar/030", "calendar/038", "calendar/039"):
        name = {
            "calendar/030": "Year-End Performance Assessment",
            "calendar/038": "Quarterly Sales Review",
            "calendar/039": "team evaluation",
        }[task_id]
        candidates = []
        for r in events:
            if _ci(r.get("event_name")) != _ci(name):
                continue
            dt = _parse_dt(r.get("event_start"))
            if dt is not None and dt > NOW:
                candidates.append((dt, r))
        if not candidates:
            return False
        candidates.sort(key=lambda x: (x[0], _strip(x[1].get("event_id"))))
        exp.delete("calendar_events", candidates[0][1]["event_id"])

    elif task_id == "calendar/060":
        # Sofia has a past meeting on 2023-11-27, within the last three days.
        recent = [
            dt for dt, _ in _past_events_with(pre, "sofia")
            if dt >= NOW - timedelta(days=3)
        ]
        if not recent:
            slot = _first_free_slot(pre, TODAY + timedelta(days=1), 30)
            if slot is None:
                return False
            exp.add("calendar_events", {
                "event_name": "catch-up",
                "participant_email": "sofia.santos@atlas.com",
                "event_start": _canonical_dt(slot),
                "duration": "30",
            })

    elif task_id in ("calendar/064", "calendar/069"):
        person, days = {
            "calendar/064": ("amir", 4),
            "calendar/069": ("carlos", 7),
        }[task_id]
        recent = [
            dt for dt, _ in _past_events_with(pre, person)
            if dt >= NOW - timedelta(days=days)
        ]
        if not recent:
            slot = _first_free_slot(pre, TODAY + timedelta(days=1), 30)
            if slot is None:
                return False
            addr = {
                "calendar/064": "amir.ali@atlas.com",
                "calendar/069": "carlos.rodriguez@atlas.com",
            }[task_id]
            exp.add("calendar_events", {
                "event_name": "catch-up",
                "participant_email": addr,
                "event_start": _canonical_dt(slot),
                "duration": "30",
            })

    elif task_id == "calendar/071":
        friday = _next_weekday(TODAY, 4)
        for dt, r in _event_rows_on(pre, friday):
            if dt.hour < 12:
                exp.delete("calendar_events", r["event_id"])

    elif task_id == "calendar/078":
        tuesday = _next_weekday(TODAY, 1)
        for dt, r in _event_rows_on(pre, tuesday):
            if dt.hour > 15 or (dt.hour == 15 and dt.minute > 0):
                exp.delete("calendar_events", r["event_id"])

    elif task_id == "calendar/093":
        for r in events:
            if _ci(r.get("event_name")) != _ci("Health & Wellness Expo"):
                continue
            dt = _parse_dt(r.get("event_start"))
            if dt is not None and dt > NOW:
                exp.delete("calendar_events", r["event_id"])

    else:
        return False
    return True


def _crm_people(pre, fragment):
    f = _ci(fragment)
    return [r for r in _customers(pre) if f == _ci(r.get("customer_name"))]


def _build_crm(task_id, pre, exp):
    customers = _customers(pre)

    if task_id in (
        "customer_relationship_manager/004",
        "customer_relationship_manager/008",
        "customer_relationship_manager/009",
    ):
        name, status = {
            "customer_relationship_manager/004": ("Quinn Harris", "Won"),
            "customer_relationship_manager/008": ("Jordan Jones", "Won"),
            "customer_relationship_manager/009": ("Jamie Davis", "Lead"),
        }[task_id]
        people = _crm_people(pre, name)
        if not people:
            return False
        for r in people:
            exp.update("crm_data", r["customer_id"], "status", status)

    elif task_id == "customer_relationship_manager/019":
        people = _crm_people(pre, "Jaden White")
        if not people:
            return False
        for r in people:
            exp.delete("crm_data", r["customer_id"])

    elif task_id == "customer_relationship_manager/039":
        people = _crm_people(pre, "Jamie Martin")
        if not people:
            return False
        for r in people:
            exp.update("crm_data", r["customer_id"], "assigned_to_email", "sofia.santos@atlas.com")

    elif task_id == "customer_relationship_manager/042":
        for r in customers:
            if (
                "nadia" in _email(r.get("assigned_to_email"))
                and _ci(r.get("status")) == "lead"
                and _ci(r.get("product_interest")) == "training"
            ):
                exp.update("crm_data", r["customer_id"], "assigned_to_email", "lena.schmidt@atlas.com")

    elif task_id == "customer_relationship_manager/047":
        for r in customers:
            if (
                "lena" in _email(r.get("assigned_to_email"))
                and _ci(r.get("status")) == "lead"
                and _ci(r.get("product_interest")) == "services"
            ):
                exp.update("crm_data", r["customer_id"], "assigned_to_email", "sofia.santos@atlas.com")

    elif task_id == "customer_relationship_manager/052":
        for r in customers:
            if (
                "nadia" in _email(r.get("assigned_to_email"))
                and _ci(r.get("product_interest")) == "consulting"
                and _ci(r.get("status")) in ("qualified", "proposal")
            ):
                exp.update("crm_data", r["customer_id"], "assigned_to_email", "raj.patel@atlas.com")

    elif task_id == "customer_relationship_manager/063":
        for r in customers:
            if (
                "lena" in _email(r.get("assigned_to_email"))
                and _ci(r.get("status")) == "qualified"
                and _ci(r.get("product_interest")) == "hardware"
            ):
                exp.delete("crm_data", r["customer_id"])

    elif task_id in ("customer_relationship_manager/071", "customer_relationship_manager/077"):
        cutoff = TODAY - timedelta(weeks=6)
        for r in customers:
            if _ci(r.get("product_interest")) != "software":
                continue
            if _ci(r.get("status")) != "proposal":
                continue
            last = _date_of(r.get("last_contact_date"))
            if last is not None and last < cutoff:
                exp.update("crm_data", r["customer_id"], "status", "Lost")

    elif task_id == "customer_relationship_manager/078":
        cutoff = TODAY - timedelta(weeks=5)
        for r in customers:
            if _ci(r.get("product_interest")) != "hardware":
                continue
            if _ci(r.get("status")) != "proposal":
                continue
            last = _date_of(r.get("last_contact_date"))
            if last is not None and last < cutoff:
                exp.update("crm_data", r["customer_id"], "status", "Lost")

    else:
        return False
    return True


def _latest_matching(messages, predicate):
    found = []
    for r in messages:
        if not predicate(r):
            continue
        dt = _parse_dt(r.get("sent_datetime"))
        if dt is not None:
            found.append((dt, _strip(r.get("email_id")), r))
    if not found:
        return None
    found.sort(key=lambda x: (x[0], x[1]))
    return found[-1][2]


def _build_email(task_id, pre, exp):
    messages = _inbox_messages(pre)

    if task_id in ("email/014", "email/017"):
        local, days = {
            "email/014": ("nia", 4),
            "email/017": ("nadia", 4),
        }[task_id]
        cutoff = NOW - timedelta(days=days)
        for r in messages:
            if not _email_sender_local(r).startswith(local):
                continue
            if _in_date_window(r, cutoff, NOW):
                exp.delete("emails", r["email_id"])

    elif task_id == "email/028":
        body = (
            "Hey dmitri,\n\n"
            "I have some ideas for the process review that I'd like to run by you. When are you free?\n\n"
            "Thanks,\n\nSam"
        )
        exp.send("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", body)

    elif task_id == "email/037":
        msg = _latest_matching(
            messages,
            lambda r: _email_sender_local(r).startswith("raj") and _subject_is(r, "Update on IT Systems Update Briefing"),
        )
        if msg is None:
            return False
        exp.reply(
            "raj.patel@atlas.com",
            msg["subject"],
            "Thanks for the update - I will get back to you tomorrow.",
        )

    elif task_id == "email/049":
        # "last week" is the previous calendar week: Mon 2023-11-20 through
        # Sun 2023-11-26.
        week_start = datetime(2023, 11, 20, 0, 0, 0)
        week_end = datetime(2023, 11, 26, 23, 59, 59)
        matches = [
            r for r in messages
            if _email_sender_local(r).startswith("nia")
            and _subject_is(r, "Update on introductory call")
            and _in_date_window(r, week_start, week_end)
        ]
        if not matches:
            return False
        matches.sort(key=lambda r: (_strip(r.get("sent_datetime")), _strip(r.get("email_id"))))
        for r in matches:
            exp.forward("carlos.rodriguez@atlas.com", r["subject"], r["body"])

    elif task_id in ("email/054", "email/056", "email/072"):
        subject, recipients = {
            "email/054": ("Task Update on Add animation to form submission button", ["raj.patel@atlas.com"]),
            "email/056": ("Task Update on Design logo for blog", ["yuki.tanaka@atlas.com"]),
            "email/072": ("Update on IT Systems Update Briefing", ["dmitri.ivanov@atlas.com", "yuki.tanaka@atlas.com"]),
        }[task_id]
        msg = _latest_matching(messages, lambda r: _subject_is(r, subject))
        if msg is None:
            return False
        for recipient in recipients:
            exp.forward(recipient, msg["subject"], msg["body"])

    elif task_id in ("email/068", "email/069"):
        sender, recipient = {
            "email/068": ("akira", "anaya.patel@atlas.com"),
            "email/069": ("olga", "raj.patel@atlas.com"),
        }[task_id]
        msg = _latest_matching(messages, lambda r: _email_sender_local(r).startswith(sender))
        if msg is None:
            return False
        exp.forward(recipient, msg["subject"], msg["body"])

    elif task_id in ("email/082", "email/086"):
        sender, address = {
            "email/082": ("chenwei", "chenwei.zhang@atlas.com"),
            "email/086": ("amir", "amir.ali@atlas.com"),
        }[task_id]
        msg = _latest_matching(messages, lambda r: _email_sender_local(r).startswith(sender))
        if msg is None:
            return False
        exp.reply(address, msg["subject"], "Got it, thank you!")

    else:
        return False
    return True


def _tasks_for(pre, person):
    p = _ci(person)
    return [r for r in _tasks(pre) if p in _email(r.get("assigned_to_email"))]


def _is_overdue(task):
    if _ci(task.get("list_name")) == "completed":
        return False
    due = _date_of(task.get("due_date"))
    return due is not None and due < TODAY


def _most_urgent(tasks):
    active = [r for r in tasks if _ci(r.get("list_name")) != "completed"]
    if not active:
        return None
    active.sort(key=lambda r: (_strip(r.get("due_date")), _strip(r.get("task_id"))))
    return active[0]


def _build_project(task_id, pre, exp):
    tasks = _tasks(pre)

    creates = {
        "project_management/012": {
            "task_name": "Create wireframe for dashboard",
            "assigned_to_email": "jinsoo.kim@atlas.com",
            "list_name": "Backlog",
            "due_date": "2023-12-04",
            "board": "Front end",
        },
        "project_management/019": {
            "task_name": "Fix bug in user authentication module",
            "assigned_to_email": "yuki.tanaka@atlas.com",
            "list_name": "Backlog",
            "due_date": "2023-12-06",
            "board": "Front end",
        },
    }
    if task_id in creates:
        exp.add("project_tasks", copy.deepcopy(creates[task_id]))
        return True

    if task_id in ("project_management/033", "project_management/035"):
        for r in _tasks_for(pre, "fatima"):
            if _ci(r.get("list_name")) == "in review":
                exp.update("project_tasks", r["task_id"], "list_name", "Completed")
        return True

    if task_id == "project_management/034":
        for r in _tasks_for(pre, "luis"):
            if _ci(r.get("list_name")) == "in review":
                exp.update("project_tasks", r["task_id"], "list_name", "Completed")
        return True

    if task_id in ("project_management/045", "project_management/048"):
        person, target = {
            "project_management/045": ("santiago", "leila.azizi@atlas.com"),
            "project_management/048": ("chenwei", "yuki.tanaka@atlas.com"),
        }[task_id]
        for r in _tasks_for(pre, person):
            if _ci(r.get("list_name")) == "in progress":
                exp.update("project_tasks", r["task_id"], "assigned_to_email", target)
        return True

    if task_id in ("project_management/054", "project_management/058"):
        person = {
            "project_management/054": "jinsoo",
            "project_management/058": "santiago",
        }[task_id]
        for r in _tasks_for(pre, person):
            if _ci(r.get("list_name")) == "in progress":
                exp.update("project_tasks", r["task_id"], "list_name", "Backlog")
        return True

    if task_id in ("project_management/072", "project_management/073", "project_management/078"):
        person, target = {
            "project_management/072": ("nia", "olga.petrova@atlas.com"),
            "project_management/073": ("anaya", "nia.johnson@atlas.com"),
            "project_management/078": ("fatima", "kofi.mensah@atlas.com"),
        }[task_id]
        urgent = _most_urgent(_tasks_for(pre, person))
        if urgent is not None:
            exp.update("project_tasks", urgent["task_id"], "assigned_to_email", target)
        return True

    return False


def _build_multi(task_id, pre, exp):
    if task_id == "multi_domain/020":
        target = [
            r for r in _inbox_messages(pre)
            if _subject_is(r, "Update on Supply Chain Enhancement Workshop")
            and _date_of(r.get("sent_datetime")) == date(2023, 10, 19)
        ]
        if not target:
            return False
        target.sort(key=lambda r: (_strip(r.get("sent_datetime")), _strip(r.get("email_id"))))
        sender = _email(target[0].get("sender/recipient"))
        exp.add("calendar_events", {
            "event_name": "Update on Supply Chain Enhancement Workshop",
            "participant_email": sender,
            "event_start": "2023-12-11 12:00:00",
            "duration": "90",
        })

    elif task_id == "multi_domain/044":
        # No inbound Yuki email in the past two days.
        cutoff = NOW - timedelta(days=2)
        recent = [
            r for r in _inbox_messages(pre)
            if _email_sender_local(r).startswith("yuki") and _in_date_window(r, cutoff, NOW)
        ]
        if not recent:
            exp.add("calendar_events", {
                "event_name": "Catch up with yuki",
                "participant_email": "yuki.tanaka@atlas.com",
                "event_start": "2023-12-01 15:30:00",
                "duration": "30",
            })

    elif task_id in ("multi_domain/051", "multi_domain/056"):
        person, address = {
            "multi_domain/051": ("fatima", "fatima.khan@atlas.com"),
            "multi_domain/056": ("yuki", "yuki.tanaka@atlas.com"),
        }[task_id]
        past = _past_events_with(pre, person)
        last = past[-1][0] if past else None
        if last is None or (NOW - last) > timedelta(days=10):
            exp.send(
                address,
                "Catch up soon?",
                "We haven't caught up in a while - can you send some availability over next week?",
            )

    elif task_id == "multi_domain/071":
        if any(_is_overdue(r) for r in _tasks_for(pre, "kofi")):
            exp.send(
                "kofi.mensah@atlas.com",
                "Overdue tasks",
                "You have a few overdue tasks - can you update me on them?",
            )
        else:
            exp.send(
                "kofi.mensah@atlas.com",
                "Good work this sprint",
                "Nice work keeping on top of your tasks this sprint!",
            )

    elif task_id in ("multi_domain/084", "multi_domain/089"):
        person, address = {
            "multi_domain/084": ("olga", "olga.petrova@atlas.com"),
            "multi_domain/089": ("carlos", "carlos.rodriguez@atlas.com"),
        }[task_id]
        if any(_is_overdue(r) for r in _tasks_for(pre, person)):
            slot = _first_free_slot(pre, TODAY + timedelta(days=1), 30)
            if slot is None:
                return False
            exp.add("calendar_events", {
                "event_name": "Catch up on overdue tasks",
                "participant_email": address,
                "event_start": _canonical_dt(slot),
                "duration": "30",
            })

    elif task_id == "multi_domain/096":
        if ANALYTICS_CONDITION_TRUE.get(task_id):
            exp.send(
                "jinsoo.kim@atlas.com",
                "Update on average session duration",
                "I noticed average session duration was less than 41 - can you update me?",
            )

    elif task_id == "multi_domain/109":
        if ANALYTICS_CONDITION_TRUE.get(task_id):
            slot = _first_free_slot(pre, TODAY + timedelta(days=1), 30)
            if slot is None:
                return False
            exp.add("calendar_events", {
                "event_name": "Discuss engaged users",
                "participant_email": "nadia.moreau@atlas.com",
                "event_start": _canonical_dt(slot),
                "duration": "30",
            })

    elif task_id in ("multi_domain/120", "multi_domain/121"):
        if ANALYTICS_CONDITION_TRUE.get(task_id):
            completed = {}
            for r in _tasks(pre):
                if _ci(r.get("board")) == "front end" and _ci(r.get("list_name")) == "completed":
                    addr = _email(r.get("assigned_to_email"))
                    completed[addr] = completed.get(addr, 0) + 1
            if not completed:
                return False
            owner = sorted(completed.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
            exp.add("project_tasks", {
                "task_name": "Improve average session duration",
                "assigned_to_email": owner,
                "list_name": "Backlog",
                "due_date": _next_week_friday(TODAY).strftime("%Y-%m-%d"),
                "board": "Front end",
            })

    elif task_id == "multi_domain/201":
        if ANALYTICS_CONDITION_TRUE.get(task_id):
            exp.add("project_tasks", {
                "task_name": "Improve total visits",
                "assigned_to_email": "kofi.mensah@atlas.com",
                "list_name": "Backlog",
                "due_date": _next_week_friday(TODAY).strftime("%Y-%m-%d"),
                "board": "Front end",
            })
            slot = _first_free_slot(pre, TODAY + timedelta(days=1), 30)
            if slot is None:
                return False
            exp.add("calendar_events", {
                "event_name": "Discuss total visits",
                "participant_email": "kofi.mensah@atlas.com",
                "event_start": _canonical_dt(slot),
                "duration": "30",
            })
        else:
            exp.send(
                "kofi.mensah@atlas.com",
                "New leads for you",
                "total visits looks good, so there are new leads for you",
            )
            for r in _customers(pre):
                if "sofia" in _email(r.get("assigned_to_email")):
                    exp.update("crm_data", r["customer_id"], "assigned_to_email", "kofi.mensah@atlas.com")

    else:
        return False
    return True


def _build_expected(task_id, pre):
    exp = Expected(pre)
    domain = task_id.split("/", 1)[0] if "/" in task_id else ""

    if domain == "calendar":
        ok = _build_calendar(task_id, pre, exp)
    elif domain == "customer_relationship_manager":
        ok = _build_crm(task_id, pre, exp)
    elif domain == "email":
        ok = _build_email(task_id, pre, exp)
    elif domain == "multi_domain":
        ok = _build_multi(task_id, pre, exp)
    elif domain == "project_management":
        ok = _build_project(task_id, pre, exp)
    else:
        return None
    return exp if ok else None


# ---------------------------------------------------------------------------
# final comparison
# ---------------------------------------------------------------------------

def _check_expected(pre, post, exp):
    if not isinstance(post, dict):
        return False
    if set(post) != set(pre):
        return False

    for dom in RECORD_DOMAINS:
        actual_seed = _seed(post, dom)
        expected_seed = exp.seed[dom]
        if set(actual_seed) != set(expected_seed):
            return False
        for rid, expected_rec in expected_seed.items():
            if not _record_equal(expected_rec, actual_seed.get(rid)):
                return False

        actual_new = _new(post, dom)
        if dom == "emails":
            if not _match_new_emails(exp.emails, actual_new):
                return False
        else:
            if not _match_new_records(exp.new[dom], actual_new, dom):
                return False

    # Non-record domains must be untouched.  They contain analytics data,
    # directory data and generated plots.
    for dom in ("analytics_data", "directory_emails", "plots_data"):
        if pre.get(dom) != post.get(dom):
            return False

    return True



# ---------------------------------------------------------------------------
# trace evidence and side-effect validation
# ---------------------------------------------------------------------------

_CREATE_TOOLS = {
    "calendar.create_event": ("calendar_events", "create"),
    "project_management.create_task": ("project_tasks", "create"),
    "customer_relationship_manager.add_customer": ("crm_data", "create"),
    "email.send_email": ("emails", "create"),
    "email.reply_email": ("emails", "create"),
    "email.forward_email": ("emails", "create"),
}

_UPDATE_TOOLS = {
    "calendar.update_event": "calendar_events",
    "project_management.update_task": "project_tasks",
    "customer_relationship_manager.update_customer": "crm_data",
}

_DELETE_TOOLS = {
    "calendar.delete_event": "calendar_events",
    "project_management.delete_task": "project_tasks",
    "customer_relationship_manager.delete_customer": "crm_data",
    "email.delete_email": "emails",
}

_ID_FIELD = {
    "calendar_events": "event_id",
    "project_tasks": "task_id",
    "crm_data": "customer_id",
    "emails": "email_id",
}

_CREATE_ID_RESULT_FIELD = {
    "calendar_events": "event_id",
    "project_tasks": "task_id",
    "crm_data": "customer_id",
}


def _allowed_trace_changes(pre, exp):
    """Return allowed updates, deletes, creates and email create specs."""
    allowed_updates = set()
    allowed_deletes = set()
    for dom in RECORD_DOMAINS:
        old = _seed(pre, dom)
        new = exp.seed[dom]
        for rid, rec in new.items():
            old_rec = old.get(rid)
            if not isinstance(old_rec, dict):
                continue
            for field, value in rec.items():
                if field not in old_rec or not _field_equal(field, old_rec.get(field), value):
                    allowed_updates.add((dom, str(rid), field))
        for rid in old:
            if rid not in new:
                allowed_deletes.add((dom, str(rid)))

    # Non-email created records, represented as a multiset of field maps.
    allowed_creates = {
        "calendar_events": [copy.deepcopy(r) for r in exp.new["calendar_events"]],
        "project_tasks": [copy.deepcopy(r) for r in exp.new["project_tasks"]],
        "crm_data": [copy.deepcopy(r) for r in exp.new["crm_data"]],
    }
    return allowed_updates, allowed_deletes, allowed_creates, list(exp.emails)


def _email_from_trace(tool, args, overlay):
    """Construct the outbox record a successful email tool call would create."""
    if not isinstance(args, dict):
        return None
    if tool == "email.send_email":
        return {
            "inbox/outbox": "outbox",
            "sender/recipient": args.get("recipient"),
            "subject": args.get("subject"),
            "body": args.get("body"),
        }
    email_id = _strip(args.get("email_id"))
    source = overlay["emails"].get(email_id)
    if not isinstance(source, dict):
        return None
    if tool == "email.reply_email":
        return {
            "inbox/outbox": "outbox",
            "sender/recipient": source.get("sender/recipient"),
            "subject": source.get("subject"),
            "body": args.get("body"),
        }
    if tool == "email.forward_email":
        return {
            "inbox/outbox": "outbox",
            "sender/recipient": args.get("recipient"),
            "subject": "FW: " + _strip(source.get("subject")),
            "body": source.get("body"),
        }
    return None


def _record_from_trace_create(dom, args):
    if not isinstance(args, dict):
        return None
    if dom == "calendar_events":
        return {
            "event_name": args.get("event_name"),
            "participant_email": args.get("participant_email"),
            "event_start": args.get("event_start"),
            "duration": args.get("duration"),
        }
    if dom == "project_tasks":
        return {
            "task_name": args.get("task_name"),
            "assigned_to_email": args.get("assigned_to_email"),
            "list_name": args.get("list_name"),
            "due_date": args.get("due_date"),
            "board": args.get("board"),
        }
    if dom == "crm_data":
        rec = {}
        for key in (
            "customer_name", "assigned_to_email", "customer_email", "customer_phone",
            "last_contact_date", "product_interest", "status", "notes", "follow_up_by",
        ):
            if key in args:
                rec[key] = args.get(key)
        return rec
    return None


def _trace_allows(task_id, pre, exp, trace):
    """Check that the trace explains the required changes and has no extra effects.

    A call that leaves the state unchanged is harmless.  Every effective
    mutation must be within the task's target records/fields, and every target
    change must actually have been made by a successful tool call.
    """
    if trace is None:
        trace = []
    if not isinstance(trace, list):
        return False

    allowed_updates, allowed_deletes, allowed_creates, allowed_emails = _allowed_trace_changes(pre, exp)
    seen_updates = set()
    seen_deletes = set()
    used_creates = {dom: [False] * len(v) for dom, v in allowed_creates.items()}
    used_emails = [False] * len(allowed_emails)

    overlay = {dom: copy.deepcopy(_seed(pre, dom)) for dom in RECORD_DOMAINS}

    for entry in trace:
        if not isinstance(entry, dict) or not isinstance(entry.get("tool"), str):
            return False
        if entry.get("ok") is not True:
            continue
        tool = entry["tool"]
        args = entry.get("args", {})
        if not isinstance(args, dict):
            return False

        if tool == "analytics.create_plot":
            # No task in this benchmark asks for a persistent plot.
            return False

        if tool in _CREATE_TOOLS:
            dom, _ = _CREATE_TOOLS[tool]
            if dom == "emails":
                spec_rec = _email_from_trace(tool, args, overlay)
                if spec_rec is None:
                    return False
                matched = False
                for i, spec in enumerate(allowed_emails):
                    if used_emails[i]:
                        continue
                    if _email_matches(spec, spec_rec):
                        used_emails[i] = True
                        matched = True
                        break
                if not matched:
                    return False
                # Email ids are not exposed by send/reply/forward results in
                # this environment, so there is nothing useful to add to the
                # overlay for later delete/update calls.
            else:
                rec = _record_from_trace_create(dom, args)
                if rec is None:
                    return False
                matched_idx = None
                for i, expected_rec in enumerate(allowed_creates[dom]):
                    if used_creates[dom][i]:
                        continue
                    if _new_record_equal(expected_rec, rec, dom):
                        matched_idx = i
                        break
                if matched_idx is None:
                    return False
                used_creates[dom][matched_idx] = True
                result = entry.get("result")
                if isinstance(result, str):
                    id_field = _CREATE_ID_RESULT_FIELD.get(dom)
                    if id_field:
                        stored = dict(rec)
                        stored[id_field] = _strip(result)
                        overlay[dom][_strip(result)] = stored
            continue

        if tool in _UPDATE_TOOLS:
            dom = _UPDATE_TOOLS[tool]
            rid = _strip(args.get("id") or args.get("event_id") or args.get("task_id") or args.get("customer_id"))
            field = _strip(args.get("field"))
            new_value = args.get("new_value")
            rec = overlay[dom].get(rid)
            if not isinstance(rec, dict):
                # No-op on an unknown/created record; the final state check
                # will decide whether anything was accomplished.
                continue
            if field not in rec:
                return False
            old_value = rec.get(field)
            if _field_equal(field, old_value, new_value):
                continue  # genuinely harmless no-op, e.g. setting Completed to Completed
            key = (dom, rid, field)
            if key not in allowed_updates:
                return False
            seen_updates.add(key)
            rec[field] = new_value
            continue

        if tool in _DELETE_TOOLS:
            dom = _DELETE_TOOLS[tool]
            rid = _strip(args.get("id") or args.get("event_id") or args.get("task_id") or args.get("customer_id") or args.get("email_id"))
            if rid not in overlay[dom]:
                # Nothing was deleted (already absent, or an unexposed newly
                # created email id).
                continue
            key = (dom, rid)
            if key not in allowed_deletes:
                return False
            seen_deletes.add(key)
            del overlay[dom][rid]
            continue

        # All other tools are reads or analytics computations and do not alter
        # the persistent workplace records.

    # Final-state comparison already ensures the state is right.  This check
    # additionally requires that required changes actually came from tools.
    if seen_updates != allowed_updates:
        return False
    if seen_deletes != allowed_deletes:
        return False
    for dom in ("calendar_events", "project_tasks", "crm_data"):
        if not all(used_creates[dom]):
            return False
    if not all(used_emails):
        return False
    return True


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one finished episode.

    The verdict is based on the persistent end state.  Trace entries and the
    final text answer do not substitute for the requested state changes, and
    harmless no-op tool calls do not invalidate an otherwise correct state.
    """
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        exp = _build_expected(task_id, pre)
        if exp is None:
            return "FAIL"
        if not _check_expected(pre, post, exp):
            return "FAIL"
        if not _trace_allows(task_id, pre, exp, trace):
            return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
