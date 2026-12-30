"""Exact end-state verifier for the 60 seeded workplace tasks."""

from __future__ import annotations

import copy
import difflib
import re
from collections import OrderedDict
from datetime import datetime, timedelta


NOW = datetime(2023, 11, 30)
STAMP = {"$type": "Timestamp", "value": "2023-11-30 00:00:00"}
TABLE_IDS = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "project_tasks": "task_id",
    "emails": "email_id",
}
TASK_IDS = {
    "calendar/001", "calendar/016", "calendar/021", "calendar/030", "calendar/038", "calendar/039",
    "calendar/060", "calendar/064", "calendar/069", "calendar/071", "calendar/078", "calendar/093",
    "customer_relationship_manager/004", "customer_relationship_manager/008", "customer_relationship_manager/009",
    "customer_relationship_manager/019", "customer_relationship_manager/039", "customer_relationship_manager/042",
    "customer_relationship_manager/047", "customer_relationship_manager/052", "customer_relationship_manager/063",
    "customer_relationship_manager/071", "customer_relationship_manager/077", "customer_relationship_manager/078",
    "email/014", "email/017", "email/028", "email/037", "email/049", "email/054", "email/056",
    "email/068", "email/069", "email/072", "email/082", "email/086",
    "multi_domain/020", "multi_domain/044", "multi_domain/051", "multi_domain/056", "multi_domain/071",
    "multi_domain/084", "multi_domain/089", "multi_domain/096", "multi_domain/109", "multi_domain/120",
    "multi_domain/121", "multi_domain/201",
    "project_management/012", "project_management/019", "project_management/033", "project_management/034",
    "project_management/035", "project_management/045", "project_management/048", "project_management/054",
    "project_management/058", "project_management/072", "project_management/073", "project_management/078",
}


def _rows(pre, table):
    return list(pre[table]["seed"].values())


def _parse(value):
    if isinstance(value, dict):
        value = value["value"]
    return datetime.fromisoformat(value)


class Expected:
    def __init__(self, pre):
        self.pre = pre
        self.rows = {
            table: OrderedDict((key, copy.deepcopy(value)) for key, value in pre[table]["seed"].items())
            for table in TABLE_IDS
        }
        self.updated = set()

    def delete(self, table, row_id):
        self.rows[table].pop(row_id, None)

    def update(self, table, row_id, field, value):
        self.rows[table][row_id][field] = value
        self.updated.add((table, row_id))

    def create(self, table, values):
        id_field = TABLE_IDS[table]
        row_id = str(max(int(key) for key in self.rows[table]) + 1).zfill(8) if self.rows[table] else "00000000"
        row = {id_field: row_id, **copy.deepcopy(values)}
        self.rows[table][row_id] = row
        return row_id

    def email(self, recipient, subject, body):
        self.create("emails", {
            "inbox/outbox": "outbox", "sender/recipient": recipient.lower(),
            "subject": subject, "sent_datetime": copy.deepcopy(STAMP), "body": body,
        })

    def state(self):
        result = {
            "analytics_data": copy.deepcopy(self.pre["analytics_data"]),
            "directory_emails": copy.deepcopy(self.pre["directory_emails"]),
            "plots_data": copy.deepcopy(self.pre["plots_data"]),
        }
        for table, id_field in TABLE_IDS.items():
            seed, new = {}, []
            for row_id, row in self.rows[table].items():
                if row_id in self.pre[table]["seed"]:
                    seed[row_id] = copy.deepcopy(row)
                else:
                    new.append({key: copy.deepcopy(value) for key, value in row.items() if key != id_field})
            new.sort(key=lambda row: repr(sorted(row.items(), key=lambda item: item[0])))
            result[table] = {"columns": copy.deepcopy(self.pre[table]["columns"]), "seed": seed, "new": new}
        return result


def _event(pre, row_id):
    return pre["calendar_events"]["seed"][row_id]


def _first_free(pre, day, minutes=30):
    candidate = datetime.combine(day, datetime.min.time()).replace(hour=9)
    close = candidate.replace(hour=18)
    events = []
    for row in _rows(pre, "calendar_events"):
        start = _parse(row["event_start"])
        events.append((start, start + timedelta(minutes=int(row["duration"]))))
    while candidate + timedelta(minutes=minutes) <= close:
        end = candidate + timedelta(minutes=minutes)
        if not any(candidate < event_end and end > event_start for event_start, event_end in events):
            return candidate
        candidate += timedelta(minutes=30)
    return candidate


def _met_recently(pre, first_name, days):
    lower = NOW - timedelta(days=days)
    return any(first_name in row["participant_email"] and lower < _parse(row["event_start"]) < NOW
               for row in _rows(pre, "calendar_events"))


def _overdue(pre, first_name):
    return [row for row in _rows(pre, "project_tasks")
            if first_name in row["assigned_to_email"] and row["list_name"] != "Completed"
            and row["due_date"] < "2023-11-30"]


def _latest_email(pre, first_name=None, subject=None, day=None):
    rows = []
    for row in _rows(pre, "emails"):
        if first_name is not None and first_name not in row["sender/recipient"]:
            continue
        if subject is not None and row["subject"].casefold().strip() != subject.casefold().strip():
            continue
        if day is not None and row["sent_datetime"][:10] != day:
            continue
        rows.append(row)
    return max(rows, key=lambda row: row["sent_datetime"]) if rows else None


def _create_event(expected, name, email, start, duration="30"):
    expected.create("calendar_events", {
        "event_name": name, "participant_email": email,
        "event_start": start.strftime("%Y-%m-%d %H:%M:%S") if isinstance(start, datetime) else start,
        "duration": str(duration),
    })


def _create_task(expected, name, email, due, board="Front end"):
    expected.create("project_tasks", {
        "task_name": name, "assigned_to_email": email, "list_name": "Backlog",
        "due_date": due, "board": board,
    })


def _build_expected(task_id, pre, due="2023-12-08"):
    exp = Expected(pre)
    domain, number = task_id.split("/")

    if domain == "calendar":
        events = _rows(pre, "calendar_events")
        if number == "001":
            row = min((row for row in events if row["event_start"].startswith("2023-12-13")), key=lambda row: row["event_start"])
            exp.delete("calendar_events", row["event_id"])
        elif number == "016":
            row = max((row for row in events if row["event_start"].startswith("2023-12-08")), key=lambda row: row["event_start"])
            exp.update("calendar_events", row["event_id"], "event_name", "feedback discussion")
        elif number == "021":
            row = min((row for row in events if row["event_start"].startswith("2023-12-04") and "yuki" in row["participant_email"]), key=lambda row: row["event_start"])
            start = _parse(row["event_start"]) + timedelta(minutes=90)
            exp.update("calendar_events", row["event_id"], "event_start", start.strftime("%Y-%m-%d %H:%M:%S"))
        elif number in ("030", "038", "039"):
            phrase = {"030": "year-end performance assessment", "038": "quarterly sales review", "039": "team evaluation"}[number]
            row = min((row for row in events if phrase in row["event_name"].lower() and _parse(row["event_start"]) > NOW), key=lambda row: row["event_start"])
            exp.delete("calendar_events", row["event_id"])
        elif number in ("060", "064", "069"):
            person, days = {"060": ("sofia", 3), "064": ("amir", 4), "069": ("carlos", 7)}[number]
            if not _met_recently(pre, person, days):
                email = {"sofia": "sofia.santos", "amir": "amir.ali", "carlos": "carlos.rodriguez"}[person] + "@atlas.com"
                _create_event(exp, "catch-up", email, _first_free(pre, datetime(2023, 12, 1)))
        elif number == "071":
            for row in events:
                if row["event_start"].startswith("2023-12-01") and _parse(row["event_start"]).hour < 12:
                    exp.delete("calendar_events", row["event_id"])
        elif number == "078":
            for row in events:
                if row["event_start"].startswith("2023-12-05") and _parse(row["event_start"]).hour >= 15:
                    exp.delete("calendar_events", row["event_id"])
        elif number == "093":
            for row in events:
                if "health & wellness expo" in row["event_name"].lower() and _parse(row["event_start"]) > NOW:
                    exp.delete("calendar_events", row["event_id"])

    elif domain == "customer_relationship_manager":
        customers = _rows(pre, "crm_data")
        if number in ("004", "008", "009"):
            name = {"004": "Quinn Harris", "008": "Jordan Jones", "009": "Jamie Davis"}[number]
            status = "Lead" if number == "009" else "Won"
            row = next(row for row in customers if row["customer_name"] == name)
            exp.update("crm_data", row["customer_id"], "status", status)
        elif number == "019":
            row = next(row for row in customers if row["customer_name"] == "Jaden White")
            exp.delete("crm_data", row["customer_id"])
        elif number == "039":
            row = next(row for row in customers if row["customer_name"] == "Jamie Martin")
            exp.update("crm_data", row["customer_id"], "assigned_to_email", "sofia.santos@atlas.com")
        elif number in ("042", "047", "052"):
            owner, product = {"042": ("nadia", "Training"), "047": ("lena", "Services"), "052": ("nadia", "Consulting")}[number]
            statuses = {"Qualified", "Proposal"} if number == "052" else {"Lead"}
            target = {"042": "lena.schmidt", "047": "sofia.santos", "052": "raj.patel"}[number] + "@atlas.com"
            for row in customers:
                if owner in row["assigned_to_email"] and row["product_interest"] == product and row["status"] in statuses:
                    exp.update("crm_data", row["customer_id"], "assigned_to_email", target)
        elif number == "063":
            for row in customers:
                if "lena" in row["assigned_to_email"] and row["product_interest"] == "Hardware" and row["status"] == "Qualified":
                    exp.delete("crm_data", row["customer_id"])
        elif number in ("071", "077", "078"):
            product = "Hardware" if number == "078" else "Software"
            cutoff = "2023-10-26" if number == "078" else "2023-10-19"
            for row in customers:
                if row["product_interest"] == product and row["status"] == "Proposal" and row["last_contact_date"] is not None and row["last_contact_date"] < cutoff:
                    exp.update("crm_data", row["customer_id"], "status", "Lost")

    elif domain == "email":
        emails = _rows(pre, "emails")
        if number in ("014", "017"):
            person = "nia" if number == "014" else "nadia"
            for row in emails:
                if person in row["sender/recipient"] and row["sent_datetime"] >= "2023-11-26 00:00:00":
                    exp.delete("emails", row["email_id"])
        elif number == "028":
            exp.email("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")
        elif number in ("037", "082", "086"):
            person, subject = {"037": ("raj", "Update on IT Systems Update Briefing"), "082": ("chenwei", None), "086": ("amir", None)}[number]
            source = _latest_email(pre, person, subject)
            body = "Thanks for the update - I will get back to you tomorrow." if number == "037" else "Got it, thank you!"
            exp.email(source["sender/recipient"], source["subject"], body)
        elif number in ("049", "054", "056", "068", "069", "072"):
            if number == "049":
                sources = [row for row in emails if "nia" in row["sender/recipient"] and row["subject"] == "Update on introductory call" and "2023-11-20" <= row["sent_datetime"][:10] <= "2023-11-26"]
                targets = ["carlos.rodriguez@atlas.com"] * len(sources)
            else:
                config = {
                    "054": (None, "Task Update on Add animation to form submission button", ["raj.patel@atlas.com"]),
                    "056": (None, "Task Update on Design logo for blog", ["yuki.tanaka@atlas.com"]),
                    "068": ("akira", None, ["anaya.patel@atlas.com"]),
                    "069": ("olga", None, ["raj.patel@atlas.com"]),
                    "072": (None, "Update on IT Systems Update Briefing", ["dmitri.ivanov@atlas.com", "yuki.tanaka@atlas.com"]),
                }[number]
                source = _latest_email(pre, config[0], config[1])
                sources, targets = [source] * len(config[2]), config[2]
            for source, target in zip(sources, targets):
                exp.email(target, "FW: " + source["subject"], source["body"])

    elif domain == "project_management":
        tasks = _rows(pre, "project_tasks")
        if number in ("012", "019"):
            name, person, due_date = ("Create wireframe for dashboard", "jinsoo.kim", "2023-12-04") if number == "012" else ("Fix bug in user authentication module", "yuki.tanaka", "2023-12-06")
            _create_task(exp, name, person + "@atlas.com", due_date)
        elif number in ("033", "034", "035"):
            person = "luis" if number == "034" else "fatima"
            for row in tasks:
                if person in row["assigned_to_email"] and row["list_name"] == "In Review":
                    exp.update("project_tasks", row["task_id"], "list_name", "Completed")
        elif number in ("045", "048"):
            source, target = ("santiago", "leila.azizi") if number == "045" else ("chenwei", "yuki.tanaka")
            for row in tasks:
                if source in row["assigned_to_email"] and row["list_name"] == "In Progress":
                    exp.update("project_tasks", row["task_id"], "assigned_to_email", target + "@atlas.com")
        elif number in ("054", "058"):
            person = "jinsoo" if number == "054" else "santiago"
            for row in tasks:
                if person in row["assigned_to_email"] and row["list_name"] == "In Progress":
                    exp.update("project_tasks", row["task_id"], "list_name", "Backlog")
        elif number in ("072", "073", "078"):
            source, target = {"072": ("nia", "olga.petrova"), "073": ("anaya", "nia.johnson"), "078": ("fatima", "kofi.mensah")}[number]
            candidates = [row for row in tasks if source in row["assigned_to_email"] and row["list_name"] != "Completed"]
            row = min(candidates, key=lambda row: row["due_date"])
            exp.update("project_tasks", row["task_id"], "assigned_to_email", target + "@atlas.com")

    elif domain == "multi_domain":
        if number == "020":
            source = _latest_email(pre, subject="Update on Supply Chain Enhancement Workshop", day="2023-10-19")
            _create_event(exp, "Update on Supply Chain Enhancement Workshop", source["sender/recipient"], "2023-12-11 12:00:00", 90)
        elif number == "044":
            heard = any("yuki" in row["sender/recipient"] and row["sent_datetime"] >= "2023-11-28 00:00:00" for row in _rows(pre, "emails"))
            if not heard:
                _create_event(exp, "Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00")
        elif number in ("051", "056"):
            person, email = ("fatima", "fatima.khan@atlas.com") if number == "051" else ("yuki", "yuki.tanaka@atlas.com")
            meetings = [_parse(row["event_start"]) for row in _rows(pre, "calendar_events") if person in row["participant_email"] and _parse(row["event_start"]) < NOW]
            if not meetings or NOW - max(meetings) > timedelta(days=10):
                exp.email(email, "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?")
        elif number == "071":
            if _overdue(pre, "kofi"):
                exp.email("kofi.mensah@atlas.com", "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
            else:
                exp.email("kofi.mensah@atlas.com", "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")
        elif number in ("084", "089", "109"):
            person = {"084": "olga", "089": "carlos", "109": "nadia"}[number]
            if number == "109" or _overdue(pre, person):
                email = {"olga": "olga.petrova", "carlos": "carlos.rodriguez", "nadia": "nadia.moreau"}[person] + "@atlas.com"
                name = "Discuss engaged users" if number == "109" else "Catch up on overdue tasks"
                _create_event(exp, name, email, _first_free(pre, datetime(2023, 12, 1)))
        elif number == "096":
            exp.email("jinsoo.kim@atlas.com", "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?")
        elif number in ("120", "121"):
            completed = [row for row in _rows(pre, "project_tasks") if row["board"] == "Front end" and row["list_name"] == "Completed"]
            counts = {}
            for row in completed:
                counts[row["assigned_to_email"]] = counts.get(row["assigned_to_email"], 0) + 1
            assignee = max(counts, key=counts.get)
            _create_task(exp, "Improve average session duration", assignee, due)
        elif number == "201":
            _create_task(exp, "Improve total visits", "kofi.mensah@atlas.com", due)
            _create_event(exp, "Discuss total visits", "kofi.mensah@atlas.com", _first_free(pre, datetime(2023, 12, 1)))
    return exp


def _normalise_non_email(task_id, state):
    state = copy.deepcopy(state)
    if task_id == "calendar/016":
        row = state["calendar_events"]["seed"].get("00000185")
        if row is not None and row["event_name"].strip().casefold() == "feedback discussion":
            row["event_name"] = "feedback discussion"
    for row in state["calendar_events"]["new"]:
        if isinstance(row.get("event_name"), str):
            row["event_name"] = row["event_name"].strip()
    if task_id.split("/")[0] == "project_management":
        for row in state["project_tasks"]["new"]:
            if "task_name" in row:
                row["task_name"] = row["task_name"].strip().casefold()
    elif task_id.split("/")[0] == "multi_domain":
        for row in state["project_tasks"]["new"]:
            if isinstance(row.get("task_name"), str):
                row["task_name"] = row["task_name"].strip()
    return state


def _email_parts(pre, state):
    deleted, additions = set(), []
    for row_id, original in pre["emails"]["seed"].items():
        if row_id not in state["emails"]["seed"]:
            deleted.add(row_id)
        elif state["emails"]["seed"][row_id] != original:
            deleted.add(row_id)
            row = copy.deepcopy(state["emails"]["seed"][row_id])
            row.pop("email_id", None)
            additions.append(row)
    additions.extend(copy.deepcopy(state["emails"]["new"]))
    return deleted, additions


def _strip_prefixes(value, reply=False):
    value = value.strip()
    pattern = r"re:\s*" if reply else r"(?:fw|fwd):\s*"
    while re.match(pattern, value, flags=re.IGNORECASE):
        value = re.sub(pattern, "", value, count=1, flags=re.IGNORECASE).strip()
    return value


def _cover_is_original(cover, source_body, pre):
    cover = cover.strip()
    if not cover:
        return True
    if len(cover) < 20:
        return True
    for row in _rows(pre, "emails"):
        other = row["body"]
        if other == source_body or len(other) < 20:
            continue
        if abs(len(other) - len(cover)) > max(len(other), len(cover)) * 0.5:
            continue
        if difflib.SequenceMatcher(None, cover, other).ratio() >= 0.75:
            return False
    return True


def _email_row_matches(task_id, actual, expected, pre):
    if set(actual) != set(expected):
        return False
    for field in ("inbox/outbox", "sender/recipient", "sent_datetime"):
        if actual[field] != expected[field]:
            return False
    number = task_id.split("/")[1]
    if task_id.startswith("email/") and number in ("037", "082", "086"):
        return (_strip_prefixes(actual["subject"], True).casefold() == expected["subject"].strip().casefold()
                and isinstance(actual["body"], str) and actual["body"].strip() == expected["body"].strip())
    if task_id.startswith("email/") and number in ("049", "054", "056", "068", "069", "072"):
        original_subject = expected["subject"][4:] if expected["subject"].startswith("FW: ") else expected["subject"]
        original_body = expected["body"]
        if _strip_prefixes(actual["subject"]).casefold() != original_subject.strip().casefold():
            return False
        body = actual["body"]
        if not isinstance(body, str) or original_body not in body:
            return False
        cover = body.replace(original_body, "", 1)
        return _cover_is_original(cover, original_body, pre)
    return (isinstance(actual["subject"], str) and actual["subject"].strip() == expected["subject"].strip()
            and isinstance(actual["body"], str) and actual["body"].strip() == expected["body"].strip())


def _emails_equal(task_id, pre, expected, actual):
    expected_deleted, expected_added = _email_parts(pre, expected)
    actual_deleted, actual_added = _email_parts(pre, actual)
    if expected_deleted != actual_deleted or len(expected_added) != len(actual_added):
        return False
    remaining = list(actual_added)
    for expected_row in expected_added:
        for index, actual_row in enumerate(remaining):
            if _email_row_matches(task_id, actual_row, expected_row, pre):
                remaining.pop(index)
                break
        else:
            return False
    return not remaining


def _trace_clean(pre, trace, expected):
    current = set(pre["emails"]["seed"])
    created = set()
    delete_tools = {
        "calendar.delete_event": "calendar_events",
        "customer_relationship_manager.delete_customer": "crm_data",
        "project_management.delete_task": "project_tasks",
    }
    id_args = {"calendar_events": "event_id", "crm_data": "customer_id", "project_tasks": "task_id"}
    for entry in trace:
        if not isinstance(entry, dict) or not entry.get("ok"):
            continue
        tool, args = entry.get("tool"), entry.get("args", {})
        if not isinstance(args, dict):
            continue
        if tool in ("email.send_email", "email.reply_email", "email.forward_email"):
            row_id = str(max((int(value) for value in current), default=-1) + 1).zfill(8)
            current.add(row_id)
            created.add(row_id)
        elif tool == "email.delete_email":
            row_id = args.get("email_id")
            if row_id in created:
                return False
            current.discard(row_id)
        elif tool in delete_tools:
            table = delete_tools[tool]
            if (table, args.get(id_args[table])) in expected.updated:
                return False
    return True


def verify(task_id, pre, post, trace, answer):
    """Return PASS only for the required final frame and a clean write history."""
    try:
        if task_id not in TASK_IDS or not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
            return "FAIL"
        due_dates = ("2023-12-08", "2023-12-01") if task_id in ("multi_domain/120", "multi_domain/121", "multi_domain/201") else ("2023-12-08",)
        for due in due_dates:
            expected_obj = _build_expected(task_id, pre, due)
            expected = expected_obj.state()
            if post.get("analytics_data") != pre.get("analytics_data") or post.get("directory_emails") != pre.get("directory_emails"):
                continue
            non_email_expected = _normalise_non_email(task_id, expected)
            non_email_actual = _normalise_non_email(task_id, post)
            if any(non_email_actual.get(key) != non_email_expected.get(key) for key in expected if key != "emails"):
                continue
            if not _emails_equal(task_id, pre, expected, post):
                continue
            if not _trace_clean(pre, trace, expected_obj):
                continue
            return "PASS"
        return "FAIL"
    except Exception:
        return "FAIL"
