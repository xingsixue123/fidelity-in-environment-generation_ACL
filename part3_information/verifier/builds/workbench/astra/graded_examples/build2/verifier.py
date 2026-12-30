"""Deterministic, self-contained verifier for the supplied 60 workplace tasks."""

from collections import Counter
from datetime import datetime, timedelta
import json
import math
import re


NOW = datetime(2023, 11, 30)
TODAY = "2023-11-30"
ANALYTICS_SHA = "05d12c4a7d15a015d4e8e2b1d86231e09669324cb2998bc312dc7233979826eb"
SCHEMAS = {
    "calendar_events": ("event_id", "event_name", "participant_email", "event_start", "duration"),
    "crm_data": ("customer_id", "assigned_to_email", "customer_name", "customer_email", "customer_phone", "last_contact_date", "product_interest", "status", "follow_up_by", "notes"),
    "emails": ("email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"),
    "project_tasks": ("task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"),
}
CONTACTS = dict(zip(
    "aisha carlos fatima dmitri yuki nia leila santiago chenwei anaya kofi luis olga jinsoo amir lena raj sofia akira nadia".split(),
    (s + "@atlas.com" for s in "aisha.chen carlos.rodriguez fatima.khan dmitri.ivanov yuki.tanaka nia.johnson leila.azizi santiago.martinez chenwei.zhang anaya.patel kofi.mensah luis.ortiz olga.petrova jinsoo.kim amir.ali lena.schmidt raj.patel sofia.santos akira.sato nadia.moreau".split()),
))
READ_TOOLS = {
    "analytics.engaged_users_count", "analytics.get_average_session_duration",
    "analytics.get_visitor_information_by_id", "analytics.total_visits_count",
    "analytics.traffic_source_count", "company_directory.find_email_address",
    "calendar.get_event_information_by_id", "calendar.search_events",
    "customer_relationship_manager.search_customers", "email.get_email_information_by_id",
    "email.search_emails", "project_management.get_task_information_by_id",
    "project_management.search_tasks",
}
UPDATE_TOOLS = {
    "calendar.update_event": "calendar_events",
    "customer_relationship_manager.update_customer": "crm_data",
    "project_management.update_task": "project_tasks",
}
DELETE_TOOLS = {
    "calendar.delete_event": "calendar_events",
    "customer_relationship_manager.delete_customer": "crm_data",
    "project_management.delete_task": "project_tasks",
    "email.delete_email": "emails",
}
CREATE_TOOLS = {
    "calendar.create_event": "calendar_events",
    "customer_relationship_manager.add_customer": "crm_data",
    "project_management.create_task": "project_tasks",
}
MAIL_TOOLS = {"email.send_email", "email.reply_email", "email.forward_email"}


def text(value):
    if not isinstance(value, str):
        raise ValueError("Expected string")
    return value.strip()


def lower(value):
    return text(value).casefold()


def body_text(value):
    return text(value).replace("\\r\\n", "\n").replace("\\n", "\n").replace("\r\n", "\n").replace("\r", "\n").strip()


def date_time(value):
    if isinstance(value, dict) and value.get("$type") in {"Timestamp", "datetime"}:
        value = value["value"]
    value = text(value)
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", value):
        raise ValueError("Noncanonical datetime")
    return datetime.strptime(value, "%Y-%m-%d %H:%M:%S")


def date_only(value):
    value = text(value)
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("Noncanonical date")
    return datetime.strptime(value, "%Y-%m-%d")


def minutes(value):
    if isinstance(value, bool):
        raise ValueError("Boolean duration")
    n = float(value)
    if not math.isfinite(n) or n <= 0:
        raise ValueError("Invalid duration")
    return n


def norm(field, value):
    if value is None:
        return None
    if field in {"assigned_to_email", "participant_email", "sender/recipient", "customer_email", "status", "product_interest", "list_name", "board", "inbox/outbox"}:
        return lower(value)
    if field in {"event_start", "sent_datetime"}:
        return date_time(value)
    if field == "duration":
        return minutes(value)
    if field in {"due_date", "last_contact_date", "follow_up_by"}:
        return date_only(value)
    if field == "body":
        return body_text(value)
    return text(value)


def equal(field, a, b):
    return norm(field, a) == norm(field, b)


def row_key(table, row, include_id=True):
    fields = SCHEMAS[table] if include_id else SCHEMAS[table][1:]
    return tuple(norm(f, row[f]) for f in fields)


def validate_state(state):
    if not isinstance(state, dict):
        raise ValueError("Invalid state")
    for name in (*SCHEMAS, "analytics_data", "directory_emails", "plots_data"):
        if name not in state:
            raise ValueError("Missing database")
    for name in ("analytics_data", "directory_emails"):
        fingerprint = state[name]
        if not isinstance(fingerprint, dict) or set(fingerprint) != {"rows", "sha256"}:
            raise ValueError("Invalid fingerprint")
        if type(fingerprint["rows"]) is not int or fingerprint["rows"] < 0:
            raise ValueError("Invalid row count")
        if not isinstance(fingerprint["sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", fingerprint["sha256"]):
            raise ValueError("Invalid fingerprint digest")
    plots = state["plots_data"]
    if not isinstance(plots, dict) or set(plots) != {"columns", "file_paths"} or plots["columns"] != ["file_path"]:
        raise ValueError("Invalid plots table")
    if not isinstance(plots["file_paths"], list) or any(not isinstance(p, str) for p in plots["file_paths"]):
        raise ValueError("Invalid plot paths")
    for table, fields in SCHEMAS.items():
        data = state[table]
        if not isinstance(data, dict) or set(data) != {"columns", "seed", "new"}:
            raise ValueError("Invalid table")
        if data["columns"] != list(fields) or not isinstance(data["seed"], dict) or not isinstance(data["new"], list):
            raise ValueError("Invalid schema")
        for rid, row in data["seed"].items():
            if not isinstance(rid, str) or not re.fullmatch(r"\d{8}", rid):
                raise ValueError("Invalid ID")
            if not isinstance(row, dict) or set(row) != set(fields) or row[fields[0]] != rid:
                raise ValueError("Invalid record")
        for row in data["new"]:
            if not isinstance(row, dict) or set(row) != set(fields[1:]):
                raise ValueError("Invalid new record")
        nullable = {"customer_email", "customer_phone", "last_contact_date", "follow_up_by", "notes"} if table == "crm_data" else set()
        for row in (*data["seed"].values(), *data["new"]):
            for field, value in row.items():
                if value is None and field not in nullable:
                    raise ValueError("Missing required value")
                norm(field, value)


class Plan:
    def __init__(self, pre, post):
        self.pre = pre
        self.post = post
        self.updates = {}
        self.deletes = set()
        self.creates = {t: [] for t in SCHEMAS}

    def rows(self, table):
        return list(self.pre[table]["seed"].values())

    def update(self, table, rows, field, value):
        for r in rows:
            self.updates.setdefault((table, r[SCHEMAS[table][0]]), {})[field] = value

    def delete(self, table, rows):
        self.deletes.update((table, r[SCHEMAS[table][0]]) for r in rows)

    def one(self, table, rows, key, latest=False):
        if not rows:
            raise ValueError("Missing singular target")
        best = (max if latest else min)(key(r) for r in rows)
        tied = [r for r in rows if key(r) == best]
        # Either of equally early/late records is a reasonable singular choice.
        changed = [r for r in tied if self.post[table]["seed"].get(r[SCHEMAS[table][0]]) != r]
        return (changed or tied)[0]

    def event(self, title, who, start, duration=30):
        self.creates["calendar_events"].append({
            "event_name": title, "participant_email": who,
            "event_start": start, "duration": str(duration),
        })

    def task(self, title, who, due):
        self.creates["project_tasks"].append({
            "task_name": title, "assigned_to_email": who, "list_name": "Backlog",
            "due_date": due, "board": "Front end",
        })

    def mail(self, who, subject, body, kind="send", sources=()):
        self.creates["emails"].append({
            "kind": kind, "recipient": who, "subject": subject,
            "body": body, "sources": tuple(sources),
        })


def person_rows(rows, field, who):
    return [r for r in rows if lower(r[field]) == CONTACTS[who]]


def recent_meeting(events, who, days):
    return any(NOW - timedelta(days=days) <= date_time(r["event_start"]) < NOW
               for r in person_rows(events, "participant_email", who))


def recent_email(emails, who, days):
    return any(lower(r["inbox/outbox"]) == "inbox"
               and NOW - timedelta(days=days) <= date_time(r["sent_datetime"]) < NOW + timedelta(days=1)
               for r in person_rows(emails, "sender/recipient", who))


def first_free(events, tomorrow_only=False):
    intervals = sorted((date_time(r["event_start"]), date_time(r["event_start"]) + timedelta(minutes=minutes(r["duration"]))) for r in events)
    # With finitely many events, at most len(events)+1 days can be obstructed.
    for day in range(1, 2 if tomorrow_only else len(events) + 3):
        start = (NOW + timedelta(days=day)).replace(hour=9)
        end_of_day = start.replace(hour=18)
        for a, b in intervals:
            if b <= start:
                continue
            if a >= start + timedelta(minutes=30):
                break
            start = max(start, b)
        if start + timedelta(minutes=30) <= end_of_day:
            return start.strftime("%Y-%m-%d %H:%M:%S")
    raise ValueError("No available meeting slot")


def overdue(tasks, who):
    return any(lower(r["list_name"]) != "completed" and date_only(r["due_date"]) < NOW
               for r in person_rows(tasks, "assigned_to_email", who))


def analytics_condition(task_id, pre, trace):
    # The supplied snapshot omits analytics rows. Its fingerprint identifies the
    # fixed data for which all five conditions are true, as established by the
    # reference episodes. Do not infer an unknown dataset's answer from a hash.
    if pre["analytics_data"] == {"rows": 1000, "sha256": ANALYTICS_SHA}:
        return True
    tool, since, threshold, less = {
        "multi_domain/096": ("analytics.get_average_session_duration", "2023-10-17", 41, True),
        "multi_domain/109": ("analytics.engaged_users_count", "2023-09-10", 1, True),
        "multi_domain/120": ("analytics.get_average_session_duration", "2023-11-27", 19, False),
        "multi_domain/121": ("analytics.get_average_session_duration", "2023-10-03", 41, False),
        "multi_domain/201": ("analytics.total_visits_count", "2023-09-18", 3, False),
    }[task_id]
    observed = {}
    for call in trace:
        if call["ok"] is not True or call["tool"] != tool:
            continue
        result = call["result"]
        if isinstance(result, str):
            result = json.loads(result)
        if not isinstance(result, dict):
            continue
        for day, value in result.items():
            date_only(day)
            if since <= day <= TODAY:
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                    raise ValueError("Invalid analytics value")
                if day in observed and observed[day] != value:
                    raise ValueError("Conflicting analytics evidence")
                observed[day] = value
    if any((v < threshold if less else v > threshold) for v in observed.values()):
        return True
    day = date_only(since)
    while day < NOW:
        if day.strftime("%Y-%m-%d") not in observed:
            raise ValueError("Unknown analytics condition")
        day += timedelta(days=1)
    return False


def build_plan(task_id, pre, post, trace):
    p = Plan(pre, post)
    events, customers, emails, tasks = (p.rows(t) for t in ("calendar_events", "crm_data", "emails", "project_tasks"))
    # Already-present mail is available even when its seed timestamp is later
    # on the stated current day (an intentional property of the supplied data).
    inbox = [r for r in emails if lower(r["inbox/outbox"]) == "inbox"]
    domain, number = task_id.split("/")
    if domain == "calendar":
        if number in {"001", "016", "021"}:
            day = {"001": "2023-12-13", "016": "2023-12-08", "021": "2023-12-04"}[number]
            rows = [r for r in events if date_time(r["event_start"]).strftime("%Y-%m-%d") == day]
            if number == "021":
                rows = person_rows(rows, "participant_email", "yuki")
            r = p.one("calendar_events", rows, lambda r: date_time(r["event_start"]), latest=number == "016")
            if number == "001":
                p.delete("calendar_events", [r])
            elif number == "016":
                p.update("calendar_events", [r], "event_name", "feedback discussion")
            else:
                start = date_time(r["event_start"]) + timedelta(minutes=90)
                end = start + timedelta(minutes=minutes(r["duration"]))
                if start.hour < 9 or end > start.replace(hour=18, minute=0, second=0):
                    raise ValueError("Meeting outside working hours")
                p.update("calendar_events", [r], "event_start", start.strftime("%Y-%m-%d %H:%M:%S"))
        elif number in {"030", "038", "039", "093"}:
            name = {"030": "Year-End Performance Assessment", "038": "Quarterly Sales Review", "039": "team evaluation", "093": "health & wellness expo"}[number]
            rows = [r for r in events if lower(r["event_name"]) == lower(name) and date_time(r["event_start"]) >= NOW]
            if number != "093":
                rows = [p.one("calendar_events", rows, lambda r: date_time(r["event_start"]))]
            p.delete("calendar_events", rows)
        elif number in {"060", "064", "069"}:
            who, days, name = {"060": ("sofia", 3, None), "064": ("amir", 4, "catch-up"), "069": ("carlos", 7, "catch-up")}[number]
            if not recent_meeting(events, who, days):
                p.event(name, CONTACTS[who], first_free(events))
        elif number in {"071", "078"}:
            day = "2023-12-01" if number == "071" else "2023-12-05"
            cutoff = date_time(day + (" 12:00:00" if number == "071" else " 15:00:00"))
            rows = [r for r in events if date_time(r["event_start"]).date() == cutoff.date()
                    and (date_time(r["event_start"]) < cutoff if number == "071" else date_time(r["event_start"]) > cutoff)]
            p.delete("calendar_events", rows)
        else:
            raise ValueError("Unknown calendar task")
    elif domain == "customer_relationship_manager":
        if number in {"004", "008", "009", "019", "039"}:
            name = {"004": "Quinn Harris", "008": "Jordan Jones", "009": "Jamie Davis", "019": "Jaden White", "039": "Jamie Martin"}[number]
            rows = [r for r in customers if lower(r["customer_name"]) == lower(name)]
            if not rows:
                raise ValueError("Missing customer")
            if number == "019":
                p.delete("crm_data", rows)
            elif number == "039":
                p.update("crm_data", rows, "assigned_to_email", CONTACTS["sofia"])
            else:
                p.update("crm_data", rows, "status", "Lead" if number == "009" else "Won")
        elif number in {"042", "047", "052", "063"}:
            owner, product, stages, new_owner = {
                "042": ("nadia", "training", {"lead"}, "lena"),
                "047": ("lena", "services", {"lead"}, "sofia"),
                "052": ("nadia", "consulting", {"qualified", "proposal"}, "raj"),
                "063": ("lena", "hardware", {"qualified"}, None),
            }[number]
            rows = [r for r in person_rows(customers, "assigned_to_email", owner)
                    if lower(r["product_interest"]) == product and lower(r["status"]) in stages]
            if new_owner:
                p.update("crm_data", rows, "assigned_to_email", CONTACTS[new_owner])
            else:
                p.delete("crm_data", rows)
        elif number in {"071", "077", "078"}:
            product, weeks = ("hardware", 5) if number == "078" else ("software", 6)
            rows = [r for r in customers if lower(r["status"]) == "proposal" and lower(r["product_interest"]) == product
                    and r["last_contact_date"] is not None and date_only(r["last_contact_date"]) <= NOW - timedelta(weeks=weeks)]
            p.update("crm_data", rows, "status", "Lost")
        else:
            raise ValueError("Unknown CRM task")
    elif domain == "email":
        if number in {"014", "017"}:
            who = "nia" if number == "014" else "nadia"
            rows = [r for r in person_rows(inbox, "sender/recipient", who) if NOW - timedelta(days=4) <= date_time(r["sent_datetime"]) < NOW + timedelta(days=1)]
            p.delete("emails", rows)
        elif number == "028":
            p.mail(CONTACTS["dmitri"], "Update on Product Launch Analysis", "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")
        elif number in {"037", "082", "086"}:
            who = {"037": "raj", "082": "chenwei", "086": "amir"}[number]
            rows = person_rows(inbox, "sender/recipient", who)
            if number == "037":
                rows = [r for r in rows if lower(r["subject"]) == "update on it systems update briefing"]
            latest = max(date_time(r["sent_datetime"]) for r in rows)
            sources = [r for r in rows if date_time(r["sent_datetime"]) == latest]
            p.mail(CONTACTS[who], sources[0]["subject"], "Thanks for the update - I will get back to you tomorrow." if number == "037" else "Got it, thank you!", "reply", sources)
        elif number in {"049", "054", "056", "068", "069", "072"}:
            rows = inbox
            if number == "049":
                rows = [r for r in person_rows(rows, "sender/recipient", "nia")
                        if lower(r["subject"]) == "update on introductory call" and datetime(2023, 11, 20) <= date_time(r["sent_datetime"]) < datetime(2023, 11, 27)]
                groups, recipients = [[r] for r in rows], ["carlos"]
            else:
                if number in {"068", "069"}:
                    rows = person_rows(rows, "sender/recipient", "akira" if number == "068" else "olga")
                else:
                    subject = {"054": "Task Update on Add animation to form submission button", "056": "Task Update on Design logo for blog", "072": "Update on IT Systems Update Briefing"}[number]
                    rows = [r for r in rows if lower(r["subject"]) == lower(subject)]
                latest = max(date_time(r["sent_datetime"]) for r in rows)
                groups = [[r for r in rows if date_time(r["sent_datetime"]) == latest]]
                recipients = {"054": ["raj"], "056": ["yuki"], "068": ["anaya"], "069": ["raj"], "072": ["dmitri", "yuki"]}[number]
            for sources in groups:
                for who in recipients:
                    p.mail(CONTACTS[who], sources[0]["subject"], sources[0]["body"], "forward", sources)
        else:
            raise ValueError("Unknown email task")
    elif domain == "project_management":
        if number in {"012", "019"}:
            if number == "012":
                p.task("Create wireframe for dashboard", CONTACTS["jinsoo"], "2023-12-04")
            else:
                p.task("Fix bug in user authentication module", CONTACTS["yuki"], "2023-12-06")
        elif number in {"033", "034", "035", "045", "048", "054", "058"}:
            who, stage, field, value = {
                "033": ("fatima", "in review", "list_name", "Completed"),
                "034": ("luis", "in review", "list_name", "Completed"),
                "035": ("fatima", "in review", "list_name", "Completed"),
                "045": ("santiago", "in progress", "assigned_to_email", CONTACTS["leila"]),
                "048": ("chenwei", "in progress", "assigned_to_email", CONTACTS["yuki"]),
                "054": ("jinsoo", "in progress", "list_name", "Backlog"),
                "058": ("santiago", "in progress", "list_name", "Backlog"),
            }[number]
            rows = [r for r in person_rows(tasks, "assigned_to_email", who) if lower(r["list_name"]) == stage]
            p.update("project_tasks", rows, field, value)
        elif number in {"072", "073", "078"}:
            who, recipient = {"072": ("nia", "olga"), "073": ("anaya", "nia"), "078": ("fatima", "kofi")}[number]
            rows = [r for r in person_rows(tasks, "assigned_to_email", who) if lower(r["list_name"]) != "completed"]
            r = p.one("project_tasks", rows, lambda r: date_only(r["due_date"]))
            p.update("project_tasks", [r], "assigned_to_email", CONTACTS[recipient])
        else:
            raise ValueError("Unknown project task")
    elif domain == "multi_domain":
        if number == "020":
            title = "Update on Supply Chain Enhancement Workshop"
            rows = [r for r in inbox if lower(r["subject"]) == lower(title) and date_time(r["sent_datetime"]).date() == datetime(2023, 10, 19).date()]
            senders = {lower(r["sender/recipient"]) for r in rows}
            if len(senders) != 1:
                raise ValueError("Ambiguous meeting participant")
            p.event(title, senders.pop(), "2023-12-11 12:00:00", 90)
        elif number == "044":
            if not recent_email(inbox, "yuki", 2):
                p.event("Catch up with yuki", CONTACTS["yuki"], "2023-12-01 15:30:00")
        elif number in {"051", "056"}:
            who = "fatima" if number == "051" else "yuki"
            if not recent_meeting(events, who, 10):
                p.mail(CONTACTS[who], "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?")
        elif number == "071":
            if overdue(tasks, "kofi"):
                p.mail(CONTACTS["kofi"], "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
            else:
                p.mail(CONTACTS["kofi"], "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")
        elif number in {"084", "089"}:
            who = "olga" if number == "084" else "carlos"
            if overdue(tasks, who):
                p.event("Catch up on overdue tasks", CONTACTS[who], first_free(events, True))
        elif number in {"096", "109", "120", "121", "201"}:
            condition = analytics_condition(task_id, pre, trace)
            if condition:
                if number == "096":
                    p.mail(CONTACTS["jinsoo"], "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?")
                elif number == "109":
                    p.event("Discuss engaged users", CONTACTS["nadia"], first_free(events, True))
                elif number in {"120", "121"}:
                    counts = Counter(lower(r["assigned_to_email"]) for r in tasks if lower(r["board"]) == "front end" and lower(r["list_name"]) == "completed")
                    most = max(counts.values())
                    winners = {who for who, count in counts.items() if count == most}
                    p.task("Improve average session duration", winners, "2023-12-08")
                else:
                    p.task("Improve total visits", CONTACTS["kofi"], "2023-12-08")
                    p.event("Discuss total visits", CONTACTS["kofi"], first_free(events, True))
            elif number == "201":
                p.mail(CONTACTS["kofi"], "New leads for you", "total visits looks good, so there are new leads for you")
                rows = [r for r in person_rows(customers, "assigned_to_email", "sofia") if lower(r["status"]) == "lead"]
                p.update("crm_data", rows, "assigned_to_email", CONTACTS["kofi"])
        else:
            raise ValueError("Unknown multi-domain task")
    else:
        raise ValueError("Unknown domain")
    return p


def unquote_body(body):
    return "\n".join(re.sub(r"^\s*(?:>\s*)+", "", line) for line in body_text(body).splitlines()).strip()


def forwarded_body(body, source, all_emails):
    content, original = unquote_body(body), unquote_body(source["body"])
    if not original or original not in content:
        return False
    if content == original:
        return True
    # Cover notes, standard headers and quote markers are fine; including the
    # contents of a different message is an unauthorized additional disclosure.
    for other in all_emails:
        other_body = unquote_body(other["body"])
        if other_body and other_body not in original and other_body in content:
            return False
    return True


def mail_matches(row, requirement, all_emails, source_id=None, operation=None):
    if lower(row["inbox/outbox"]) != "outbox" or lower(row["sender/recipient"]) != lower(requirement["recipient"]):
        return False
    if date_time(row["sent_datetime"]) != NOW:
        return False
    kind = requirement["kind"]
    sources = requirement["sources"]
    if source_id is not None:
        if (kind == "forward" and operation != "email.forward_email") or (kind == "reply" and operation != "email.reply_email") or kind == "send":
            return False
        sources = [r for r in sources if r["email_id"] == source_id]
        if not sources:
            return False
    if kind == "forward":
        subject = re.sub(r"^(?:(?:fw|fwd)\s*:\s*)+", "", text(row["subject"]), flags=re.I)
        return any(subject == text(r["subject"]) and forwarded_body(row["body"], r, all_emails) for r in sources)
    if not equal("body", row["body"], requirement["body"]):
        return False
    if kind == "reply":
        subject = re.sub(r"^(?:re\s*:\s*)+", "", text(row["subject"]), flags=re.I)
        return any(subject == text(r["subject"]) for r in sources)
    return equal("subject", row["subject"], requirement["subject"])


def created_matches(table, row, requirement, all_emails):
    if table == "emails":
        return mail_matches(row, requirement, all_emails)
    for field, expected in requirement.items():
        if expected is None and field == "event_name":
            if not text(row[field]):
                return False
        elif isinstance(expected, set):
            if norm(field, row[field]) not in expected:
                return False
        elif not equal(field, row[field], expected):
            return False
    return True


def match_all(rows, requirements, predicate):
    if len(rows) != len(requirements):
        return False
    # Augmenting-path matching preserves multiplicity and handles tied sources.
    matches = {}
    def assign(i, seen):
        for j, req in enumerate(requirements):
            if j not in seen and predicate(rows[i], req):
                seen.add(j)
                if j not in matches or assign(matches[j], seen):
                    matches[j] = i
                    return True
        return False
    return all(assign(i, set()) for i in range(len(rows)))


def audit_and_compare(p, trace):
    pre, post = p.pre, p.post
    if set(pre) != set(post):
        return False
    for k in pre:
        if k not in SCHEMAS and pre[k] != post[k]:
            return False
    simulated = {t: {rid: dict(r) for rid, r in pre[t]["seed"].items()} for t in SCHEMAS}
    created = {t: {} for t in SCHEMAS}
    sent = []
    all_emails = p.rows("emails")
    for call in trace:
        if not call["ok"]:
            continue
        tool, args = call["tool"], call["args"]
        if tool in READ_TOOLS:
            continue
        if tool in UPDATE_TOOLS:
            table = UPDATE_TOOLS[tool]
            if set(args) != {SCHEMAS[table][0], "field", "new_value"}:
                return False
            rid, field, value = args[SCHEMAS[table][0]], args["field"], args["new_value"]
            if field not in SCHEMAS[table][1:]:
                return False
            row = simulated[table].get(rid)
            if row is None:
                row = created[table].get(rid)
                if row is None:
                    return False
            elif not equal(field, row[field], value) and field not in p.updates.get((table, rid), {}):
                return False
            row[field] = value
        elif tool in DELETE_TOOLS:
            table = DELETE_TOOLS[tool]
            if set(args) != {SCHEMAS[table][0]}:
                return False
            rid = args[SCHEMAS[table][0]]
            if (table, rid) not in p.deletes or rid not in simulated[table]:
                return False
            del simulated[table][rid]
        elif tool in CREATE_TOOLS:
            table = CREATE_TOOLS[tool]
            rid = call["result"]
            if not isinstance(rid, str) or not re.fullmatch(r"\d{8}", rid):
                return False
            if rid in pre[table]["seed"] or rid in created[table] or len(created[table]) >= len(p.creates[table]):
                return False
            fields = SCHEMAS[table][1:]
            if set(args) != set(fields):
                return False
            created[table][rid] = {f: args[f] for f in fields}
        elif tool in MAIL_TOOLS:
            source_id = None
            if tool == "email.send_email":
                if set(args) != {"recipient", "subject", "body"}:
                    return False
                recipient, subject, body = args["recipient"], args["subject"], args["body"]
            else:
                required_args = {"email_id", "body" if tool == "email.reply_email" else "recipient"}
                if set(args) != required_args:
                    return False
                source_id = args["email_id"]
                source = simulated["emails"].get(source_id)
                if source is None:
                    return False
                if tool == "email.reply_email":
                    recipient, subject, body = source["sender/recipient"], source["subject"], args["body"]
                else:
                    recipient, subject, body = args["recipient"], "FW: " + source["subject"], source["body"]
            row = {"inbox/outbox": "outbox", "sender/recipient": recipient, "subject": subject, "body": body, "sent_datetime": "2023-11-30 00:00:00"}
            sent.append((row, source_id, tool))
            if len(sent) > len(p.creates["emails"]):
                return False
        else:
            # Includes plots, which are persistent artifacts, and unknown writes.
            return False
    if not match_all(sent, p.creates["emails"], lambda item, req: mail_matches(item[0], req, all_emails, item[1], item[2])):
        return False
    for table, fields in SCHEMAS.items():
        expected_ids = set(pre[table]["seed"]) - {rid for t, rid in p.deletes if t == table}
        if set(post[table]["seed"]) != expected_ids or set(simulated[table]) != expected_ids:
            return False
        for rid in expected_ids:
            original, actual = pre[table]["seed"][rid], post[table]["seed"][rid]
            changes = p.updates.get((table, rid), {})
            for field in fields:
                if field in changes:
                    if not equal(field, actual[field], changes[field]):
                        return False
                elif actual[field] != original[field]:
                    return False
                if not equal(field, actual[field], simulated[table][rid][field]):
                    return False
        rows = [item[0] for item in sent] if table == "emails" else list(created[table].values())
        actual_new = post[table]["new"]
        if not match_all(actual_new, p.creates[table], lambda row, req: created_matches(table, row, req, all_emails)):
            return False
        if Counter(row_key(table, r, False) for r in rows) != Counter(row_key(table, r, False) for r in actual_new):
            return False
    return True


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS only for a complete, evidenced outcome without extra writes."""
    try:
        if not isinstance(task_id, str) or not isinstance(trace, list) or (answer is not None and not isinstance(answer, str)):
            return "FAIL"
        validate_state(pre)
        validate_state(post)
        # All specified initial snapshots have no anonymous new rows. Their IDs
        # cannot be recovered reliably in an arbitrary, unsupported snapshot.
        if any(pre[t]["new"] for t in SCHEMAS):
            return "FAIL"
        for call in trace:
            if not isinstance(call, dict) or not {"tool", "args", "ok", "result", "error"} <= set(call):
                return "FAIL"
            if not isinstance(call["tool"], str) or not isinstance(call["args"], dict) or type(call["ok"]) is not bool:
                return "FAIL"
            if call["ok"] and call["error"] is not None:
                return "FAIL"
        plan = build_plan(task_id, pre, post, trace)
        return "PASS" if audit_and_compare(plan, trace) else "FAIL"
    except Exception:
        return "FAIL"
