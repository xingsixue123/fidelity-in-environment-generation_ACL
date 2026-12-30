import json
from collections import Counter
from datetime import date, datetime, timedelta


NOW = "2023-11-30 00:00:00"
TODAY = date(2023, 11, 30)
DOMAINS = ("calendar_events", "crm_data", "emails", "project_tasks")
ID_FIELDS = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}
EMAILS = {
    "aisha": "aisha.chen@atlas.com",
    "akira": "akira.sato@atlas.com",
    "amir": "amir.ali@atlas.com",
    "anaya": "anaya.patel@atlas.com",
    "carlos": "carlos.rodriguez@atlas.com",
    "chenwei": "chenwei.zhang@atlas.com",
    "dmitri": "dmitri.ivanov@atlas.com",
    "fatima": "fatima.khan@atlas.com",
    "jinsoo": "jinsoo.kim@atlas.com",
    "kofi": "kofi.mensah@atlas.com",
    "leila": "leila.azizi@atlas.com",
    "lena": "lena.schmidt@atlas.com",
    "luis": "luis.ortiz@atlas.com",
    "nadia": "nadia.moreau@atlas.com",
    "nia": "nia.johnson@atlas.com",
    "olga": "olga.petrova@atlas.com",
    "raj": "raj.patel@atlas.com",
    "santiago": "santiago.martinez@atlas.com",
    "sofia": "sofia.santos@atlas.com",
    "yuki": "yuki.tanaka@atlas.com",
}
ANALYTICS_TASKS = {
    "multi_domain/096",
    "multi_domain/109",
    "multi_domain/120",
    "multi_domain/121",
    "multi_domain/201",
}


def new_plan():
    return {
        domain: {"updates": {}, "deletes": set(), "adds": []}
        for domain in DOMAINS
    }


def records(pre, domain):
    seed = pre[domain]["seed"]
    if not isinstance(seed, dict):
        raise ValueError("invalid seed")
    return list(seed.values())


def delete(plan, domain, row):
    plan[domain]["deletes"].add(row[ID_FIELDS[domain]])


def update(plan, domain, row, field, value):
    row_id = row[ID_FIELDS[domain]]
    plan[domain]["updates"].setdefault(row_id, {})[field] = value


def event(plan, name, participant, start, duration):
    plan["calendar_events"]["adds"].append({
        "kind": "record",
        "values": {
            "event_name": name,
            "participant_email": participant,
            "event_start": start,
            "duration": duration,
        },
    })


def task(plan, name, assignee, due_date):
    plan["project_tasks"]["adds"].append({
        "kind": "record",
        "values": {
            "task_name": name,
            "assigned_to_email": assignee,
            "list_name": "Backlog",
            "due_date": due_date,
            "board": "Front end",
        },
    })


def outgoing(plan, recipient, subject, body, mode="send", source=None):
    plan["emails"]["adds"].append({
        "kind": mode,
        "recipient": recipient,
        "subject": subject,
        "body": body,
        "source": source,
    })


def latest(rows):
    return max(rows, key=lambda row: (row["sent_datetime"], row["email_id"]))


def first_free_slot(pre, day="2023-12-01", duration=30):
    cursor = 9 * 60
    events = []
    for row in records(pre, "calendar_events"):
        start = datetime.strptime(row["event_start"], "%Y-%m-%d %H:%M:%S")
        if start.date().isoformat() != day:
            continue
        begin = start.hour * 60 + start.minute
        events.append((begin, begin + int(row["duration"])))
    for begin, end in sorted(events):
        if begin >= cursor and begin - cursor >= duration:
            break
        cursor = max(cursor, end)
    if cursor + duration > 18 * 60:
        raise ValueError("no free slot")
    return f"{day} {cursor // 60:02d}:{cursor % 60:02d}:00"


def has_met(pre, person, days):
    start = (TODAY - timedelta(days=days)).isoformat()
    return any(
        row["participant_email"].lower() == EMAILS[person]
        and start <= row["event_start"][:10] <= TODAY.isoformat()
        and row["event_start"] < NOW
        for row in records(pre, "calendar_events")
    )


def has_overdue(pre, person):
    return any(
        row["assigned_to_email"].lower() == EMAILS[person]
        and row["list_name"].casefold() != "completed"
        and row["due_date"] < TODAY.isoformat()
        for row in records(pre, "project_tasks")
    )


def parse_day(value):
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def analytic_observations(result):
    if isinstance(result, str):
        try:
            result = json.loads(result)
        except (ValueError, TypeError):
            return []
    found = []
    if isinstance(result, dict):
        for key, value in result.items():
            day = parse_day(key)
            if day is not None and isinstance(value, (int, float)) and not isinstance(value, bool):
                found.append((day, float(value)))
            elif isinstance(value, (dict, list)):
                found.extend(analytic_observations(value))
    elif isinstance(result, list):
        for value in result:
            found.extend(analytic_observations(value))
    return found


def analytics_condition(trace, tool_name, since, predicate, scalar=False):
    qualifying = False
    complete_negative = False
    for call in trace:
        if call.get("tool") != tool_name or call.get("ok") is not True:
            continue
        args = call.get("args")
        if not isinstance(args, dict):
            continue
        start = parse_day(args.get("time_min", ""))
        end = parse_day(args.get("time_max", ""))
        result = call.get("result")
        observations = [
            (day, value)
            for day, value in analytic_observations(result)
            if since <= day <= TODAY and (start is None or day >= start) and (end is None or day <= end)
        ]
        if any(predicate(value) for _, value in observations):
            qualifying = True
        full_range = start is not None and end is not None and start <= since and end >= TODAY
        if full_range and observations and not any(predicate(value) for _, value in observations):
            complete_negative = True
        if scalar and full_range and isinstance(result, (int, float)) and not isinstance(result, bool):
            if predicate(float(result)):
                qualifying = True
    if qualifying:
        return True
    if complete_negative:
        return False
    return True


def build_plan(task_id, pre, trace):
    plan = new_plan()
    events = records(pre, "calendar_events")
    customers = records(pre, "crm_data")
    emails = records(pre, "emails")
    tasks = records(pre, "project_tasks")

    if task_id == "calendar/001":
        delete(plan, "calendar_events", min((r for r in events if r["event_start"].startswith("2023-12-13")), key=lambda r: (r["event_start"], r["event_id"])))
    elif task_id == "calendar/016":
        update(plan, "calendar_events", max((r for r in events if r["event_start"].startswith("2023-12-08")), key=lambda r: (r["event_start"], r["event_id"])), "event_name", "feedback discussion")
    elif task_id == "calendar/021":
        target = min((r for r in events if r["event_start"].startswith("2023-12-04") and r["participant_email"].lower() == EMAILS["yuki"]), key=lambda r: (r["event_start"], r["event_id"]))
        shifted = datetime.strptime(target["event_start"], "%Y-%m-%d %H:%M:%S") + timedelta(minutes=90)
        update(plan, "calendar_events", target, "event_start", shifted.strftime("%Y-%m-%d %H:%M:%S"))
    elif task_id in {"calendar/030", "calendar/038", "calendar/039"}:
        names = {
            "calendar/030": "year-end performance assessment",
            "calendar/038": "quarterly sales review",
            "calendar/039": "team evaluation",
        }
        target = min((r for r in events if r["event_name"].casefold() == names[task_id] and r["event_start"] >= NOW), key=lambda r: (r["event_start"], r["event_id"]))
        delete(plan, "calendar_events", target)
    elif task_id in {"calendar/060", "calendar/064", "calendar/069"}:
        settings = {
            "calendar/060": ("sofia", 3),
            "calendar/064": ("amir", 4),
            "calendar/069": ("carlos", 7),
        }
        person, days = settings[task_id]
        if not has_met(pre, person, days):
            event(plan, "catch-up", EMAILS[person], first_free_slot(pre), 30)
    elif task_id == "calendar/071":
        for row in events:
            if row["event_start"].startswith("2023-12-01") and row["event_start"][11:16] < "12:00":
                delete(plan, "calendar_events", row)
    elif task_id == "calendar/078":
        for row in events:
            if row["event_start"].startswith("2023-12-05") and row["event_start"][11:16] >= "15:00":
                delete(plan, "calendar_events", row)
    elif task_id == "calendar/093":
        for row in events:
            if row["event_name"].casefold() == "health & wellness expo" and row["event_start"] >= NOW:
                delete(plan, "calendar_events", row)
    elif task_id in {"customer_relationship_manager/004", "customer_relationship_manager/008", "customer_relationship_manager/009"}:
        settings = {
            "customer_relationship_manager/004": ("Quinn Harris", "Won"),
            "customer_relationship_manager/008": ("Jordan Jones", "Won"),
            "customer_relationship_manager/009": ("Jamie Davis", "Lead"),
        }
        name, status = settings[task_id]
        for row in customers:
            if row["customer_name"].casefold() == name.casefold():
                update(plan, "crm_data", row, "status", status)
    elif task_id == "customer_relationship_manager/019":
        for row in customers:
            if row["customer_name"].casefold() == "jaden white":
                delete(plan, "crm_data", row)
    elif task_id == "customer_relationship_manager/039":
        for row in customers:
            if row["customer_name"].casefold() == "jamie martin":
                update(plan, "crm_data", row, "assigned_to_email", EMAILS["sofia"])
    elif task_id in {"customer_relationship_manager/042", "customer_relationship_manager/047"}:
        source, product, destination = {
            "customer_relationship_manager/042": ("nadia", "Training", "lena"),
            "customer_relationship_manager/047": ("lena", "Services", "sofia"),
        }[task_id]
        for row in customers:
            if row["assigned_to_email"].lower() == EMAILS[source] and row["status"].casefold() == "lead" and row["product_interest"].casefold() == product.casefold():
                update(plan, "crm_data", row, "assigned_to_email", EMAILS[destination])
    elif task_id == "customer_relationship_manager/052":
        for row in customers:
            if row["assigned_to_email"].lower() == EMAILS["nadia"] and row["product_interest"].casefold() == "consulting" and row["status"].casefold() in {"qualified", "proposal"}:
                update(plan, "crm_data", row, "assigned_to_email", EMAILS["raj"])
    elif task_id == "customer_relationship_manager/063":
        for row in customers:
            if row["assigned_to_email"].lower() == EMAILS["lena"] and row["status"].casefold() == "qualified" and row["product_interest"].casefold() == "hardware":
                delete(plan, "crm_data", row)
    elif task_id in {"customer_relationship_manager/071", "customer_relationship_manager/077", "customer_relationship_manager/078"}:
        product = "Hardware" if task_id.endswith("/078") else "Software"
        cutoff = "2023-10-26" if product == "Hardware" else "2023-10-19"
        for row in customers:
            if row["status"].casefold() == "proposal" and row["product_interest"].casefold() == product.casefold() and row["last_contact_date"] <= cutoff:
                update(plan, "crm_data", row, "status", "Lost")
    elif task_id in {"email/014", "email/017"}:
        person = "nia" if task_id.endswith("/014") else "nadia"
        for row in emails:
            if row["inbox/outbox"].casefold() == "inbox" and row["sender/recipient"].lower() == EMAILS[person] and "2023-11-26" <= row["sent_datetime"][:10] <= TODAY.isoformat():
                delete(plan, "emails", row)
    elif task_id == "email/028":
        body = "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"
        outgoing(plan, EMAILS["dmitri"], "Update on Product Launch Analysis", body)
    elif task_id in {"email/037", "email/082", "email/086"}:
        if task_id == "email/037":
            candidates = [r for r in emails if r["inbox/outbox"].casefold() == "inbox" and r["sender/recipient"].lower() == EMAILS["raj"] and r["subject"] == "Update on IT Systems Update Briefing"]
            body = "Thanks for the update - I will get back to you tomorrow."
        else:
            person = "chenwei" if task_id.endswith("/082") else "amir"
            candidates = [r for r in emails if r["inbox/outbox"].casefold() == "inbox" and r["sender/recipient"].lower() == EMAILS[person]]
            body = "Got it, thank you!"
        source = latest(candidates)
        outgoing(plan, source["sender/recipient"], "Re: " + source["subject"], body, "reply")
    elif task_id in {"email/049", "email/054", "email/056", "email/068", "email/069", "email/072"}:
        if task_id == "email/049":
            sources = [r for r in emails if r["inbox/outbox"].casefold() == "inbox" and r["sender/recipient"].lower() == EMAILS["nia"] and r["subject"] == "Update on introductory call" and "2023-11-20" <= r["sent_datetime"][:10] <= "2023-11-26"]
            recipients = [EMAILS["carlos"]]
        elif task_id in {"email/054", "email/056"}:
            subject = "Task Update on Add animation to form submission button" if task_id.endswith("/054") else "Task Update on Design logo for blog"
            sources = [latest([r for r in emails if r["subject"] == subject])]
            recipients = [EMAILS["raj"] if task_id.endswith("/054") else EMAILS["yuki"]]
        elif task_id in {"email/068", "email/069"}:
            person = "akira" if task_id.endswith("/068") else "olga"
            sources = [latest([r for r in emails if r["inbox/outbox"].casefold() == "inbox" and r["sender/recipient"].lower() == EMAILS[person]])]
            recipients = [EMAILS["anaya"] if task_id.endswith("/068") else EMAILS["raj"]]
        else:
            sources = [latest([r for r in emails if r["subject"] == "Update on IT Systems Update Briefing"])]
            recipients = [EMAILS["dmitri"], EMAILS["yuki"]]
        for source in sources:
            for recipient in recipients:
                outgoing(plan, recipient, source["subject"], source["body"], "forward", source)
    elif task_id == "multi_domain/020":
        sources = [r for r in emails if r["sent_datetime"].startswith("2023-10-19") and r["subject"] == "Update on Supply Chain Enhancement Workshop"]
        source = latest(sources)
        event(plan, source["subject"], source["sender/recipient"], "2023-12-11 12:00:00", 90)
    elif task_id == "multi_domain/044":
        recent = [r for r in emails if r["inbox/outbox"].casefold() == "inbox" and r["sender/recipient"].lower() == EMAILS["yuki"] and "2023-11-28" <= r["sent_datetime"][:10] <= TODAY.isoformat()]
        if not recent:
            event(plan, "Catch up with yuki", EMAILS["yuki"], "2023-12-01 15:30:00", 30)
    elif task_id in {"multi_domain/051", "multi_domain/056"}:
        person = "fatima" if task_id.endswith("/051") else "yuki"
        meetings = [r["event_start"] for r in events if r["participant_email"].lower() == EMAILS[person] and r["event_start"] < NOW]
        last_met = max(meetings) if meetings else ""
        if not last_met or last_met[:10] < (TODAY - timedelta(days=10)).isoformat():
            outgoing(plan, EMAILS[person], "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?")
    elif task_id == "multi_domain/071":
        if has_overdue(pre, "kofi"):
            outgoing(plan, EMAILS["kofi"], "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
        else:
            outgoing(plan, EMAILS["kofi"], "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")
    elif task_id in {"multi_domain/084", "multi_domain/089"}:
        person = "olga" if task_id.endswith("/084") else "carlos"
        if has_overdue(pre, person):
            event(plan, "Catch up on overdue tasks", EMAILS[person], first_free_slot(pre), 30)
    elif task_id == "multi_domain/096":
        if analytics_condition(trace, "analytics.get_average_session_duration", date(2023, 10, 17), lambda value: value < 41, True):
            outgoing(plan, EMAILS["jinsoo"], "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?")
    elif task_id == "multi_domain/109":
        if analytics_condition(trace, "analytics.engaged_users_count", date(2023, 9, 10), lambda value: value < 1):
            event(plan, "Discuss engaged users", EMAILS["nadia"], first_free_slot(pre), 30)
    elif task_id in {"multi_domain/120", "multi_domain/121"}:
        if task_id.endswith("/120"):
            since, predicate = date(2023, 11, 27), lambda value: value > 19
        else:
            since, predicate = date(2023, 10, 3), lambda value: value > 41
        if analytics_condition(trace, "analytics.get_average_session_duration", since, predicate, True):
            counts = Counter(r["assigned_to_email"].lower() for r in tasks if r["list_name"].casefold() == "completed" and r["board"].casefold() == "front end")
            highest = max(counts.values())
            assignee = min(person for person, count in counts.items() if count == highest)
            task(plan, "Improve average session duration", assignee, "2023-12-08")
    elif task_id == "multi_domain/201":
        if analytics_condition(trace, "analytics.total_visits_count", date(2023, 9, 18), lambda value: value > 3):
            task(plan, "Improve total visits", EMAILS["kofi"], "2023-12-08")
            event(plan, "Discuss total visits", EMAILS["kofi"], first_free_slot(pre), 30)
        else:
            outgoing(plan, EMAILS["kofi"], "New leads for you", "total visits looks good, so there are new leads for you")
            for row in customers:
                if row["assigned_to_email"].lower() == EMAILS["sofia"] and row["status"].casefold() == "lead":
                    update(plan, "crm_data", row, "assigned_to_email", EMAILS["kofi"])
    elif task_id in {"project_management/012", "project_management/019"}:
        name, person, due = {
            "project_management/012": ("Create wireframe for dashboard", "jinsoo", "2023-12-04"),
            "project_management/019": ("Fix bug in user authentication module", "yuki", "2023-12-06"),
        }[task_id]
        task(plan, name, EMAILS[person], due)
    elif task_id in {"project_management/033", "project_management/034", "project_management/035"}:
        person = "luis" if task_id.endswith("/034") else "fatima"
        for row in tasks:
            if row["assigned_to_email"].lower() == EMAILS[person] and row["list_name"].casefold() == "in review":
                update(plan, "project_tasks", row, "list_name", "Completed")
    elif task_id in {"project_management/045", "project_management/048"}:
        source, destination = ("santiago", "leila") if task_id.endswith("/045") else ("chenwei", "yuki")
        for row in tasks:
            if row["assigned_to_email"].lower() == EMAILS[source] and row["list_name"].casefold() == "in progress":
                update(plan, "project_tasks", row, "assigned_to_email", EMAILS[destination])
    elif task_id in {"project_management/054", "project_management/058"}:
        person = "jinsoo" if task_id.endswith("/054") else "santiago"
        for row in tasks:
            if row["assigned_to_email"].lower() == EMAILS[person] and row["list_name"].casefold() == "in progress":
                update(plan, "project_tasks", row, "list_name", "Backlog")
    elif task_id in {"project_management/072", "project_management/073", "project_management/078"}:
        source, destination = {
            "project_management/072": ("nia", "olga"),
            "project_management/073": ("anaya", "nia"),
            "project_management/078": ("fatima", "kofi"),
        }[task_id]
        candidates = [r for r in tasks if r["assigned_to_email"].lower() == EMAILS[source] and r["list_name"].casefold() != "completed"]
        target = min(candidates, key=lambda r: (r["due_date"], r["task_id"]))
        update(plan, "project_tasks", target, "assigned_to_email", EMAILS[destination])
    else:
        raise ValueError("unknown task")
    return plan


def normalize_text(value):
    if not isinstance(value, str):
        return None
    return value.replace("\\r\\n", "\n").replace("\\n", "\n").replace("\r\n", "\n").replace("\r", "\n").strip()


def same_value(actual, expected, field):
    if field == "duration":
        try:
            return int(actual) == int(expected)
        except (TypeError, ValueError):
            return False
    if field in {"assigned_to_email", "participant_email"}:
        return isinstance(actual, str) and actual.casefold() == expected.casefold()
    if field in {"list_name", "board", "status", "product_interest"}:
        return isinstance(actual, str) and actual.casefold() == expected.casefold()
    if field == "event_start" and isinstance(actual, str):
        return actual[:19] == expected
    return actual == expected


def addition_matches(row, addition):
    if not isinstance(row, dict):
        return False
    kind = addition["kind"]
    if kind == "record":
        return all(field in row and same_value(row[field], expected, field) for field, expected in addition["values"].items())
    if row.get("inbox/outbox", "").casefold() != "outbox":
        return False
    if row.get("sender/recipient", "").casefold() != addition["recipient"].casefold():
        return False
    subject = row.get("subject")
    body = normalize_text(row.get("body"))
    if not isinstance(subject, str) or body is None:
        return False
    if kind == "forward":
        original = addition["source"]
        return original["subject"].casefold() in subject.casefold() and normalize_text(original["body"]) in body
    if subject != addition["subject"] and not (kind == "reply" and subject.casefold() == addition["subject"].casefold()):
        return False
    return body == normalize_text(addition["body"])


def additions_match(rows, additions):
    if len(rows) != len(additions):
        return False
    used = set()

    def assign(index):
        if index == len(additions):
            return True
        for row_index, row in enumerate(rows):
            if row_index not in used and addition_matches(row, additions[index]):
                used.add(row_index)
                if assign(index + 1):
                    return True
                used.remove(row_index)
        return False

    return assign(0)


def domain_matches(pre, post, domain, expected):
    before = pre[domain]
    after = post[domain]
    if not isinstance(before, dict) or not isinstance(after, dict) or set(before) != set(after):
        return False
    if before.get("columns") != after.get("columns"):
        return False
    seed = before.get("seed")
    post_seed = after.get("seed")
    if not isinstance(seed, dict) or not isinstance(post_seed, dict):
        return False
    if set(post_seed) != set(seed) - expected["deletes"]:
        return False
    for row_id, old_row in seed.items():
        if row_id in expected["deletes"]:
            continue
        new_row = post_seed[row_id]
        if not isinstance(old_row, dict) or not isinstance(new_row, dict) or set(old_row) != set(new_row):
            return False
        changes = expected["updates"].get(row_id, {})
        for field, old_value in old_row.items():
            if field in changes:
                if not same_value(new_row[field], changes[field], field):
                    return False
            elif new_row[field] != old_value:
                return False
    old_new = before.get("new")
    post_new = after.get("new")
    if not isinstance(old_new, list) or not isinstance(post_new, list):
        return False
    if post_new[:len(old_new)] != old_new:
        return False
    created = post_new[len(old_new):]
    columns = set(before["columns"])
    id_field = ID_FIELDS[domain]
    seen_ids = set(post_seed)
    for row in created:
        if not isinstance(row, dict) or set(row) != columns or row.get(id_field) in seen_ids:
            return False
        seen_ids.add(row.get(id_field))
    return additions_match(created, expected["adds"])


def plots_match(pre, post, task_id, trace):
    before = pre.get("plots_data")
    after = post.get("plots_data")
    if before == after:
        return True
    if task_id not in ANALYTICS_TASKS or not isinstance(before, dict) or not isinstance(after, dict):
        return False
    if set(before) != set(after) or before.get("columns") != after.get("columns"):
        return False
    old_paths = before.get("file_paths")
    new_paths = after.get("file_paths")
    if not isinstance(old_paths, list) or not isinstance(new_paths, list) or new_paths[:len(old_paths)] != old_paths:
        return False
    allowed = {
        call.get("result")
        for call in trace
        if call.get("tool") == "analytics.create_plot" and call.get("ok") is True and isinstance(call.get("result"), str)
    }
    additions = new_paths[len(old_paths):]
    return len(additions) == len(set(additions)) and all(path in allowed for path in additions)


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
            return "FAIL"
        if any(not isinstance(call, dict) for call in trace):
            return "FAIL"
        if set(pre) != set(post) or any(domain not in pre for domain in DOMAINS):
            return "FAIL"
        plan = build_plan(task_id, pre, trace)
        for key in pre:
            if key in DOMAINS or key == "plots_data":
                continue
            if post[key] != pre[key]:
                return "FAIL"
        if not plots_match(pre, post, task_id, trace):
            return "FAIL"
        for domain in DOMAINS:
            if not domain_matches(pre, post, domain, plan[domain]):
                return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
