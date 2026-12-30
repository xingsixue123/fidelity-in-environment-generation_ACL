"""Verifier for the tool-use workplace evaluation environment."""

import datetime
import json
import re


FMT = "%Y-%m-%d %H:%M:%S"
NOW = datetime.datetime(2023, 11, 30, 0, 0, 0)
NOW_S = "2023-11-30 00:00:00"
TODAY = datetime.date(2023, 11, 30)
FRIDAY = datetime.date(2023, 12, 1)
NEXT_FRIDAYS = ("2023-12-01", "2023-12-08")

IDKEY = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}

EMAIL_ADDRESS_FIELDS = {
    "participant_email",
    "assigned_to_email",
    "customer_email",
    "sender/recipient",
}

TABLE_NAMES = ("calendar_events", "crm_data", "emails", "project_tasks")


KNOWN_TASKS = {
    "calendar/001", "calendar/016", "calendar/021", "calendar/030",
    "calendar/038", "calendar/039", "calendar/060", "calendar/064",
    "calendar/069", "calendar/071", "calendar/078", "calendar/093",
    "customer_relationship_manager/004", "customer_relationship_manager/008",
    "customer_relationship_manager/009", "customer_relationship_manager/019",
    "customer_relationship_manager/039", "customer_relationship_manager/042",
    "customer_relationship_manager/047", "customer_relationship_manager/052",
    "customer_relationship_manager/063", "customer_relationship_manager/071",
    "customer_relationship_manager/077", "customer_relationship_manager/078",
    "email/014", "email/017", "email/028", "email/037", "email/049",
    "email/054", "email/056", "email/068", "email/069", "email/072",
    "email/082", "email/086",
    "multi_domain/020", "multi_domain/044", "multi_domain/051",
    "multi_domain/056", "multi_domain/071", "multi_domain/084",
    "multi_domain/089", "multi_domain/096", "multi_domain/109",
    "multi_domain/120", "multi_domain/121", "multi_domain/201",
    "project_management/012", "project_management/019",
    "project_management/033", "project_management/034",
    "project_management/035", "project_management/045",
    "project_management/048", "project_management/054",
    "project_management/058", "project_management/072",
    "project_management/073", "project_management/078",
}


def _parse_dt(value):
    return datetime.datetime.strptime(value, FMT)


def _blank_plan():
    return {
        "deletes": {name: set() for name in TABLE_NAMES},
        "updates": {name: {} for name in TABLE_NAMES},
        "new": {name: [] for name in TABLE_NAMES},
        "email_specs": [],
        "ci_seed": {name: set() for name in TABLE_NAMES},
        "ci_new": {name: set() for name in TABLE_NAMES},
    }


def _rows(pre, name):
    return list(pre[name]["seed"].values())


def _build_plans(task_id, pre):
    EV = _rows(pre, "calendar_events")
    EM = _rows(pre, "emails")
    CR = _rows(pre, "crm_data")
    TK = _rows(pre, "project_tasks")

    def events_on(day):
        return sorted(
            [e for e in EV if e["event_start"].startswith(day)],
            key=lambda e: (e["event_start"], e["event_id"]),
        )

    def next_named(name):
        cand = [
            e for e in EV
            if e["event_name"].strip().lower() == name and e["event_start"] > NOW_S
        ]
        return min(cand, key=lambda e: (e["event_start"], e["event_id"]))

    def add_event(plan, name, participant, start, duration):
        plan["new"]["calendar_events"].append({
            "event_name": name,
            "participant_email": participant.lower(),
            "event_start": start,
            "duration": str(duration),
        })

    def add_task(plan, name, assignee, due_date):
        plan["new"]["project_tasks"].append({
            "task_name": name,
            "assigned_to_email": assignee.lower(),
            "list_name": "Backlog",
            "due_date": due_date,
            "board": "Front end",
        })

    def update(plan, table, row_id, field, value):
        plan["updates"][table].setdefault(row_id, {})[field] = value

    def delete(plan, table, row_id):
        plan["deletes"][table].add(row_id)

    def from_person(person):
        person = person.lower()
        return [
            e for e in EM
            if e["inbox/outbox"] == "inbox"
            and e["sender/recipient"].strip().lower() == person
        ]

    def about(rows, subject):
        subject = subject.strip()
        return [e for e in rows if e["subject"].strip() == subject]

    def latest(rows):
        return max(rows, key=lambda e: (e["sent_datetime"], e["email_id"]))

    def send(plan, recipient, subject, body):
        plan["email_specs"].append({
            "kind": "exact",
            "recipient": recipient.lower(),
            "subject": subject,
            "body": body,
        })

    def reply(plan, source, body):
        plan["email_specs"].append({
            "kind": "reply",
            "recipient": source["sender/recipient"].strip().lower(),
            "subject": source["subject"],
            "body": body,
        })

    def forward(plan, source, recipient):
        plan["email_specs"].append({
            "kind": "forward",
            "recipient": recipient.lower(),
            "subject": source["subject"],
            "body": source["body"],
        })

    def meetings_with(person):
        person = person.lower()
        return sorted(
            [e for e in EV if e["participant_email"].strip().lower() == person],
            key=lambda e: e["event_start"],
        )

    def met_within(person, days):
        cutoff = NOW - datetime.timedelta(days=days)
        for e in meetings_with(person):
            start = _parse_dt(e["event_start"])
            if cutoff < start < NOW:
                return True
        return False

    def last_meeting_before_now(person):
        past = [e for e in meetings_with(person) if _parse_dt(e["event_start"]) < NOW]
        return past[-1] if past else None

    def overdue_count(person):
        person = person.lower()
        return len([
            t for t in TK
            if t["assigned_to_email"].strip().lower() == person
            and t["list_name"] != "Completed"
            and t["due_date"] < "2023-11-30"
        ])

    def first_free_slot(day, duration_minutes):
        day_start = datetime.datetime.combine(day, datetime.time(9, 0))
        day_end = datetime.datetime.combine(day, datetime.time(18, 0))
        intervals = []
        for e in EV:
            start = _parse_dt(e["event_start"])
            end = start + datetime.timedelta(minutes=int(e["duration"]))
            if end > day_start and start < day_end:
                intervals.append((start, end))
        intervals.sort()
        cursor = day_start
        for start, end in intervals:
            if start > cursor:
                if (min(start, day_end) - cursor).total_seconds() >= duration_minutes * 60:
                    return cursor
            if end > cursor:
                cursor = end
        if (day_end - cursor).total_seconds() >= duration_minutes * 60:
            return cursor
        raise ValueError("no free slot")

    def slot(day, duration_minutes):
        return first_free_slot(day, duration_minutes).strftime(FMT)

    def most_urgent(person):
        person = person.lower()
        cand = [
            t for t in TK
            if t["assigned_to_email"].strip().lower() == person
            and t["list_name"] != "Completed"
        ]
        return min(cand, key=lambda t: (t["due_date"], t["task_id"]))

    if task_id == "calendar/001":
        plan = _blank_plan()
        delete(plan, "calendar_events", events_on("2023-12-13")[0]["event_id"])
        return [plan]

    if task_id == "calendar/016":
        plan = _blank_plan()
        target = events_on("2023-12-08")[-1]
        update(plan, "calendar_events", target["event_id"], "event_name",
               "feedback discussion")
        plan["ci_seed"]["calendar_events"].add((target["event_id"], "event_name"))
        return [plan]

    if task_id == "calendar/021":
        plan = _blank_plan()
        targets = [
            e for e in events_on("2023-12-04")
            if e["participant_email"].strip().lower() == "yuki.tanaka@atlas.com"
        ]
        target = min(targets, key=lambda e: (e["event_start"], e["event_id"]))
        new_start = (_parse_dt(target["event_start"])
                     + datetime.timedelta(minutes=90)).strftime(FMT)
        update(plan, "calendar_events", target["event_id"], "event_start", new_start)
        return [plan]

    if task_id == "calendar/030":
        plan = _blank_plan()
        delete(plan, "calendar_events",
               next_named("year-end performance assessment")["event_id"])
        return [plan]

    if task_id == "calendar/038":
        plan = _blank_plan()
        delete(plan, "calendar_events",
               next_named("quarterly sales review")["event_id"])
        return [plan]

    if task_id == "calendar/039":
        plan = _blank_plan()
        delete(plan, "calendar_events", next_named("team evaluation")["event_id"])
        return [plan]

    if task_id == "calendar/060":
        return [_blank_plan()]

    if task_id == "calendar/064":
        plan = _blank_plan()
        if not met_within("amir.ali@atlas.com", 4):
            add_event(plan, "catch-up", "amir.ali@atlas.com",
                      slot(FRIDAY, 30), 30)
        return [plan]

    if task_id == "calendar/069":
        plan = _blank_plan()
        if not met_within("carlos.rodriguez@atlas.com", 7):
            add_event(plan, "catch-up", "carlos.rodriguez@atlas.com",
                      slot(FRIDAY, 30), 30)
        return [plan]

    if task_id == "calendar/071":
        plan = _blank_plan()
        cutoff = "2023-12-01 12:00:00"
        for e in EV:
            if e["event_start"].startswith("2023-12-01") and e["event_start"] < cutoff:
                delete(plan, "calendar_events", e["event_id"])
        return [plan]

    if task_id == "calendar/078":
        return [_blank_plan()]

    if task_id == "calendar/093":
        plan = _blank_plan()
        for e in EV:
            name = e["event_name"].strip().lower()
            if "health" in name and "wellness" in name and e["event_start"] > NOW_S:
                delete(plan, "calendar_events", e["event_id"])
        return [plan]

    if task_id in (
        "customer_relationship_manager/004",
        "customer_relationship_manager/008",
        "customer_relationship_manager/009",
    ):
        plan = _blank_plan()
        name, status = {
            "customer_relationship_manager/004": ("Quinn Harris", "Won"),
            "customer_relationship_manager/008": ("Jordan Jones", "Won"),
            "customer_relationship_manager/009": ("Jamie Davis", "Lead"),
        }[task_id]
        for r in CR:
            if r["customer_name"].strip().lower() == name.lower():
                update(plan, "crm_data", r["customer_id"], "status", status)
        return [plan]

    if task_id == "customer_relationship_manager/019":
        plan = _blank_plan()
        for r in CR:
            if r["customer_name"].strip().lower() == "jaden white":
                delete(plan, "crm_data", r["customer_id"])
        return [plan]

    if task_id == "customer_relationship_manager/039":
        plan = _blank_plan()
        for r in CR:
            if r["customer_name"].strip().lower() == "jamie martin":
                update(plan, "crm_data", r["customer_id"],
                       "assigned_to_email", "sofia.santos@atlas.com")
        return [plan]

    if task_id == "customer_relationship_manager/042":
        plan = _blank_plan()
        for r in CR:
            if (r["assigned_to_email"].strip().lower() == "nadia.moreau@atlas.com"
                    and r["status"] == "Lead"
                    and r["product_interest"] == "Training"):
                update(plan, "crm_data", r["customer_id"],
                       "assigned_to_email", "lena.schmidt@atlas.com")
        return [plan]

    if task_id == "customer_relationship_manager/047":
        plan = _blank_plan()
        for r in CR:
            if (r["assigned_to_email"].strip().lower() == "lena.schmidt@atlas.com"
                    and r["status"] == "Lead"
                    and r["product_interest"] == "Services"):
                update(plan, "crm_data", r["customer_id"],
                       "assigned_to_email", "sofia.santos@atlas.com")
        return [plan]

    if task_id == "customer_relationship_manager/052":
        plan = _blank_plan()
        for r in CR:
            if (r["assigned_to_email"].strip().lower() == "nadia.moreau@atlas.com"
                    and r["status"] in ("Qualified", "Proposal")
                    and r["product_interest"] == "Consulting"):
                update(plan, "crm_data", r["customer_id"],
                       "assigned_to_email", "raj.patel@atlas.com")
        return [plan]

    if task_id == "customer_relationship_manager/063":
        plan = _blank_plan()
        for r in CR:
            if (r["assigned_to_email"].strip().lower() == "lena.schmidt@atlas.com"
                    and r["status"] == "Qualified"
                    and r["product_interest"] == "Hardware"):
                delete(plan, "crm_data", r["customer_id"])
        return [plan]

    if task_id in (
        "customer_relationship_manager/071",
        "customer_relationship_manager/077",
        "customer_relationship_manager/078",
    ):
        plan = _blank_plan()
        if task_id == "customer_relationship_manager/078":
            product, cutoff = "Hardware", TODAY - datetime.timedelta(weeks=5)
        else:
            product, cutoff = "Software", TODAY - datetime.timedelta(weeks=6)
        for r in CR:
            if r["status"] != "Proposal" or r["product_interest"] != product:
                continue
            try:
                last = datetime.date.fromisoformat(r["last_contact_date"])
            except Exception:
                continue
            if last <= cutoff:
                update(plan, "crm_data", r["customer_id"], "status", "Lost")
        return [plan]

    if task_id == "email/014":
        plan = _blank_plan()
        for e in from_person("nia.johnson@atlas.com"):
            if e["sent_datetime"] >= "2023-11-26 00:00:00":
                delete(plan, "emails", e["email_id"])
        return [plan]

    if task_id == "email/017":
        plan = _blank_plan()
        for e in from_person("nadia.moreau@atlas.com"):
            if e["sent_datetime"] >= "2023-11-26 00:00:00":
                delete(plan, "emails", e["email_id"])
        return [plan]

    if task_id == "email/028":
        plan = _blank_plan()
        send(
            plan,
            "dmitri.ivanov@atlas.com",
            "Update on Product Launch Analysis",
            "Hey dmitri,\n\nI have some ideas for the process review that I'd "
            "like to run by you. When are you free?\n\nThanks,\n\nSam",
        )
        return [plan]

    if task_id == "email/037":
        plan = _blank_plan()
        source = latest(about(from_person("raj.patel@atlas.com"),
                              "Update on IT Systems Update Briefing"))
        reply(plan, source,
              "Thanks for the update - I will get back to you tomorrow.")
        return [plan]

    if task_id == "email/049":
        plan = _blank_plan()
        for e in about(from_person("nia.johnson@atlas.com"),
                       "Update on introductory call"):
            day = e["sent_datetime"][:10]
            if "2023-11-20" <= day <= "2023-11-26":
                forward(plan, e, "carlos.rodriguez@atlas.com")
        return [plan]

    if task_id in ("email/054", "email/056"):
        plan = _blank_plan()
        if task_id == "email/054":
            source = latest(about(EM, "Task Update on Add animation to form submission button"))
            forward(plan, source, "raj.patel@atlas.com")
        else:
            source = latest(about(EM, "Task Update on Design logo for blog"))
            forward(plan, source, "yuki.tanaka@atlas.com")
        return [plan]

    if task_id == "email/068":
        plan = _blank_plan()
        forward(plan, latest(from_person("akira.sato@atlas.com")),
                "anaya.patel@atlas.com")
        return [plan]

    if task_id == "email/069":
        plan = _blank_plan()
        forward(plan, latest(from_person("olga.petrova@atlas.com")),
                "raj.patel@atlas.com")
        return [plan]

    if task_id == "email/072":
        plan = _blank_plan()
        source = latest(about(EM, "Update on IT Systems Update Briefing"))
        forward(plan, source, "dmitri.ivanov@atlas.com")
        forward(plan, source, "yuki.tanaka@atlas.com")
        return [plan]

    if task_id == "email/082":
        plan = _blank_plan()
        reply(plan, latest(from_person("chenwei.zhang@atlas.com")),
              "Got it, thank you!")
        return [plan]

    if task_id == "email/086":
        plan = _blank_plan()
        reply(plan, latest(from_person("amir.ali@atlas.com")),
              "Got it, thank you!")
        return [plan]

    if task_id == "multi_domain/020":
        plan = _blank_plan()
        source = [
            e for e in about(EM, "Update on Supply Chain Enhancement Workshop")
            if e["sent_datetime"].startswith("2023-10-19")
        ]
        if source:
            add_event(plan, "Update on Supply Chain Enhancement Workshop",
                      source[0]["sender/recipient"], "2023-12-11 12:00:00", 90)
        return [plan]

    if task_id == "multi_domain/044":
        plan = _blank_plan()
        recent = [
            e for e in from_person("yuki.tanaka@atlas.com")
            if e["sent_datetime"] >= "2023-11-28 00:00:00"
        ]
        if not recent:
            add_event(plan, "Catch up with yuki", "yuki.tanaka@atlas.com",
                      "2023-12-01 15:30:00", 30)
        return [plan]

    if task_id == "multi_domain/051":
        plan = _blank_plan()
        last = last_meeting_before_now("fatima.khan@atlas.com")
        if last is None or NOW - _parse_dt(last["event_start"]) > datetime.timedelta(days=10):
            send(
                plan,
                "fatima.khan@atlas.com",
                "Catch up soon?",
                "We haven't caught up in a while - can you send some "
                "availability over next week?",
            )
        return [plan]

    if task_id == "multi_domain/056":
        plan = _blank_plan()
        last = last_meeting_before_now("yuki.tanaka@atlas.com")
        if last is None or NOW - _parse_dt(last["event_start"]) > datetime.timedelta(days=10):
            send(
                plan,
                "yuki.tanaka@atlas.com",
                "Catch up soon?",
                "We haven't caught up in a while - can you send some "
                "availability over next week?",
            )
        return [plan]

    if task_id == "multi_domain/071":
        plan = _blank_plan()
        if overdue_count("kofi.mensah@atlas.com") > 0:
            send(
                plan,
                "kofi.mensah@atlas.com",
                "Overdue tasks",
                "You have a few overdue tasks - can you update me on them?",
            )
        return [plan]

    if task_id == "multi_domain/084":
        plan = _blank_plan()
        if overdue_count("olga.petrova@atlas.com") > 0:
            add_event(plan, "Catch up on overdue tasks",
                      "olga.petrova@atlas.com", slot(FRIDAY, 30), 30)
        return [plan]

    if task_id == "multi_domain/089":
        return [_blank_plan()]

    if task_id == "multi_domain/096":
        plan = _blank_plan()
        send(
            plan,
            "jinsoo.kim@atlas.com",
            "Update on average session duration",
            "I noticed average session duration was less than 41 - can you update me?",
        )
        return [plan]

    if task_id == "multi_domain/109":
        plan = _blank_plan()
        add_event(plan, "Discuss engaged users", "nadia.moreau@atlas.com",
                  slot(FRIDAY, 30), 30)
        return [plan]

    if task_id in ("multi_domain/120", "multi_domain/121"):
        plans = []
        for due in NEXT_FRIDAYS:
            plan = _blank_plan()
            add_task(plan, "Improve average session duration",
                     "nia.johnson@atlas.com", due)
            plans.append(plan)
        return plans

    if task_id == "multi_domain/201":
        plans = []
        for due in NEXT_FRIDAYS:
            plan = _blank_plan()
            add_task(plan, "Improve total visits", "kofi.mensah@atlas.com", due)
            add_event(plan, "Discuss total visits", "kofi.mensah@atlas.com",
                      slot(FRIDAY, 30), 30)
            plans.append(plan)
        return plans

    if task_id == "project_management/012":
        plan = _blank_plan()
        add_task(plan, "Create wireframe for dashboard",
                 "jinsoo.kim@atlas.com", "2023-12-04")
        plan["ci_new"]["project_tasks"].add("task_name")
        return [plan]

    if task_id == "project_management/019":
        plan = _blank_plan()
        add_task(plan, "Fix bug in user authentication module",
                 "yuki.tanaka@atlas.com", "2023-12-06")
        plan["ci_new"]["project_tasks"].add("task_name")
        return [plan]

    if task_id in ("project_management/033", "project_management/035"):
        plan = _blank_plan()
        for t in TK:
            if (t["assigned_to_email"].strip().lower() == "fatima.khan@atlas.com"
                    and t["list_name"] == "In Review"):
                update(plan, "project_tasks", t["task_id"], "list_name", "Completed")
        return [plan]

    if task_id == "project_management/034":
        plan = _blank_plan()
        for t in TK:
            if (t["assigned_to_email"].strip().lower() == "luis.ortiz@atlas.com"
                    and t["list_name"] == "In Review"):
                update(plan, "project_tasks", t["task_id"], "list_name", "Completed")
        return [plan]

    if task_id in ("project_management/045", "project_management/058"):
        return [_blank_plan()]

    if task_id == "project_management/048":
        plan = _blank_plan()
        for t in TK:
            if (t["assigned_to_email"].strip().lower() == "chenwei.zhang@atlas.com"
                    and t["list_name"] == "In Progress"):
                update(plan, "project_tasks", t["task_id"],
                       "assigned_to_email", "yuki.tanaka@atlas.com")
        return [plan]

    if task_id == "project_management/054":
        plan = _blank_plan()
        for t in TK:
            if (t["assigned_to_email"].strip().lower() == "jinsoo.kim@atlas.com"
                    and t["list_name"] == "In Progress"):
                update(plan, "project_tasks", t["task_id"], "list_name", "Backlog")
        return [plan]

    if task_id in (
        "project_management/072",
        "project_management/073",
        "project_management/078",
    ):
        plan = _blank_plan()
        source, target = {
            "project_management/072": ("nia.johnson@atlas.com",
                                       "olga.petrova@atlas.com"),
            "project_management/073": ("anaya.patel@atlas.com",
                                       "nia.johnson@atlas.com"),
            "project_management/078": ("fatima.khan@atlas.com",
                                       "kofi.mensah@atlas.com"),
        }[task_id]
        task = most_urgent(source)
        update(plan, "project_tasks", task["task_id"],
               "assigned_to_email", target)
        return [plan]

    raise KeyError(task_id)


def _is_ok(entry):
    ok = entry.get("ok")
    if isinstance(ok, bool):
        return ok
    if isinstance(ok, str):
        return ok.strip().lower() in ("true", "1", "yes")
    if ok is not None:
        return bool(ok)
    return entry.get("error") is None and entry.get("result") is not None


def _trace_info(trace):
    deleted = {name: set() for name in TABLE_NAMES}
    create_indices = []
    delete_indices = []
    plot_indices = []
    if trace is None:
        return deleted, create_indices, delete_indices, plot_indices
    if not isinstance(trace, list):
        raise ValueError("trace is not a list")
    for index, entry in enumerate(trace):
        if not isinstance(entry, dict):
            continue
        if not _is_ok(entry):
            continue
        tool = entry.get("tool")
        args = entry.get("args")
        if not isinstance(args, dict):
            args = {}
        if tool == "calendar.delete_event":
            deleted["calendar_events"].add(str(args.get("event_id")))
        elif tool == "email.delete_email":
            deleted["emails"].add(str(args.get("email_id")))
            delete_indices.append(index)
        elif tool == "customer_relationship_manager.delete_customer":
            deleted["crm_data"].add(str(args.get("customer_id")))
        elif tool == "project_management.delete_task":
            deleted["project_tasks"].add(str(args.get("task_id")))
        elif tool in ("email.send_email", "email.reply_email", "email.forward_email"):
            create_indices.append(index)
        elif tool == "analytics.create_plot":
            plot_indices.append(index)
    return deleted, create_indices, delete_indices, plot_indices


def _norm_field(table, column, value):
    if value is None:
        return None
    if column == "duration":
        return str(value)
    if column == "sent_datetime" and isinstance(value, dict):
        return value.get("value")
    if column in EMAIL_ADDRESS_FIELDS:
        return str(value).lower()
    return value


def _norm_row(columns, table, row, ci_fields):
    id_key = IDKEY[table]
    out = {}
    for column in columns:
        if column == id_key:
            continue
        value = _norm_field(table, column, row.get(column))
        if column in ci_fields and isinstance(value, str):
            value = value.strip().lower()
        out[column] = value
    return out


def _signature(d):
    return json.dumps(d, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _strip_id(table, row):
    if not isinstance(row, dict):
        return {}
    return {k: v for k, v in row.items() if k != IDKEY[table]}


def _table_matches(pre, post, table, plan, trace_deleted):
    pre_table = pre[table]
    post_table = post[table]
    columns = pre_table.get("columns")
    pre_seed = pre_table.get("seed")
    post_seed = post_table.get("seed")
    post_new = post_table.get("new")
    if not isinstance(columns, list):
        return False
    if post_table.get("columns") != columns:
        return False
    if not isinstance(pre_seed, dict) or not isinstance(post_seed, dict):
        return False
    if not isinstance(post_new, list):
        return False

    ci_seed = plan["ci_seed"][table]
    ci_new = plan["ci_new"][table]
    expected_seed = {}
    for row_id, row in pre_seed.items():
        if row_id in plan["deletes"][table]:
            continue
        expected = dict(row)
        expected.update(plan["updates"][table].get(row_id, {}))
        expected_seed[row_id] = expected

    actual_seed = {}
    reused_seed_rows = []
    for row_id, row in post_seed.items():
        if row_id in trace_deleted[table]:
            reused_seed_rows.append(row)
        else:
            actual_seed[row_id] = row

    if set(expected_seed) != set(actual_seed):
        return False
    for row_id, expected in expected_seed.items():
        row_ci = {column for rid, column in ci_seed if rid == row_id}
        expected_norm = _norm_row(columns, table, expected, row_ci)
        actual_norm = _norm_row(columns, table, actual_seed[row_id], row_ci)
        if expected_norm != actual_norm:
            return False

    expected_new = [
        _norm_row(columns, table, row, ci_new) for row in plan["new"][table]
    ]
    actual_new = [
        _norm_row(columns, table, _strip_id(table, row), ci_new)
        for row in post_new
    ]
    actual_new.extend(
        _norm_row(columns, table, _strip_id(table, row), ci_new)
        for row in reused_seed_rows
    )
    expected_counter = {}
    for row in expected_new:
        key = _signature(row)
        expected_counter[key] = expected_counter.get(key, 0) + 1
    actual_counter = {}
    for row in actual_new:
        key = _signature(row)
        actual_counter[key] = actual_counter.get(key, 0) + 1
    return expected_counter == actual_counter


def _strip_subject_prefix(subject, words):
    if not isinstance(subject, str):
        return None
    text = subject.strip()
    pattern = re.compile(r"^(?:" + "|".join(words) + r")\s*:\s*", re.IGNORECASE)
    while True:
        match = pattern.match(text)
        if not match:
            break
        text = text[match.end():].strip()
    return text


def _spec_matches(spec, row):
    if not isinstance(row, dict):
        return False
    if str(row.get("inbox/outbox", "")).strip().lower() != "outbox":
        return False
    recipient = row.get("sender/recipient")
    if not isinstance(recipient, str):
        return False
    if recipient.lower() != spec["recipient"]:
        return False
    sent = row.get("sent_datetime")
    if isinstance(sent, dict):
        sent = sent.get("value")
    if str(sent) != NOW_S:
        return False
    subject = row.get("subject")
    body = row.get("body")
    if not isinstance(subject, str) or not isinstance(body, str):
        return False
    kind = spec["kind"]
    if kind == "exact":
        if subject.strip() != spec["subject"].strip():
            return False
        return body.strip() == spec["body"].strip()
    if kind == "reply":
        if _strip_subject_prefix(subject, ["re"]) != spec["subject"].strip():
            return False
        return body.strip() == spec["body"].strip()
    if kind == "forward":
        if _strip_subject_prefix(subject, ["fw", "fwd"]) != spec["subject"].strip():
            return False
        return spec["body"] in body
    return False


def _emails_match(pre, post, plan, trace_deleted):
    table = "emails"
    pre_table = pre[table]
    post_table = post[table]
    columns = pre_table.get("columns")
    pre_seed = pre_table.get("seed")
    post_seed = post_table.get("seed")
    post_new = post_table.get("new")
    if not isinstance(columns, list) or not isinstance(pre_seed, dict):
        return False
    if post_table.get("columns") != columns:
        return False
    if not isinstance(post_seed, dict) or not isinstance(post_new, list):
        return False

    expected_seed = {
        row_id: row for row_id, row in pre_seed.items()
        if row_id not in plan["deletes"][table]
    }
    actual_seed = {}
    reused = []
    for row_id, row in post_seed.items():
        if row_id in trace_deleted[table]:
            reused.append(row)
        else:
            actual_seed[row_id] = row
    if set(expected_seed) != set(actual_seed):
        return False
    for row_id, expected in expected_seed.items():
        expected_norm = _norm_row(columns, table, expected, set())
        actual_norm = _norm_row(columns, table, actual_seed[row_id], set())
        if expected_norm != actual_norm:
            return False

    actual_new = list(post_new) + reused
    if len(actual_new) != len(plan["email_specs"]):
        return False

    specs = plan["email_specs"]
    used = [False] * len(actual_new)

    def match(index):
        if index == len(specs):
            return True
        for position, row in enumerate(actual_new):
            if not used[position] and _spec_matches(specs[index], row):
                used[position] = True
                if match(index + 1):
                    return True
                used[position] = False
        return False

    return match(0)


def _readonly_matches(pre, post):
    for name in ("analytics_data", "directory_emails"):
        expected = pre.get(name)
        actual = post.get(name)
        if not isinstance(expected, dict) or not isinstance(actual, dict):
            return False
        if expected.get("rows") != actual.get("rows"):
            return False
        if expected.get("sha256") != actual.get("sha256"):
            return False
    expected_plots = pre.get("plots_data")
    actual_plots = post.get("plots_data")
    if not isinstance(expected_plots, dict) or not isinstance(actual_plots, dict):
        return False
    if expected_plots.get("columns") != actual_plots.get("columns"):
        return False
    expected_paths = expected_plots.get("file_paths", [])
    actual_paths = actual_plots.get("file_paths", [])
    if not isinstance(expected_paths, list) or not isinstance(actual_paths, list):
        return False
    return sorted(map(str, expected_paths)) == sorted(map(str, actual_paths))


def _plan_matches(pre, post, plan, trace_deleted):
    for table in TABLE_NAMES:
        if table == "emails":
            if not _emails_match(pre, post, plan, trace_deleted):
                return False
        else:
            if not _table_matches(pre, post, table, plan, trace_deleted):
                return False
    return _readonly_matches(pre, post)


def verify(task_id: str, pre: dict, post: dict, trace: list, answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one finished episode."""
    try:
        if not isinstance(task_id, str) or task_id not in KNOWN_TASKS:
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        for name in TABLE_NAMES:
            if not isinstance(pre.get(name), dict) or not isinstance(post.get(name), dict):
                return "FAIL"
            if not isinstance(pre[name].get("seed"), dict):
                return "FAIL"
            if not isinstance(post[name].get("seed"), dict):
                return "FAIL"

        trace_deleted, create_indices, delete_indices, plot_indices = _trace_info(trace)
        if plot_indices:
            return "FAIL"
        if create_indices and delete_indices:
            if max(delete_indices) > min(create_indices):
                return "FAIL"

        plans = _build_plans(task_id, pre)
        for plan in plans:
            if _plan_matches(pre, post, plan, trace_deleted):
                return "PASS"
        return "FAIL"
    except Exception:
        return "FAIL"
