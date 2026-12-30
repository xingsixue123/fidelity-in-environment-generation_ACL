"""End-state verifier for the 60 seeded workplace tasks."""

from __future__ import annotations

import copy
import datetime as dt
import difflib
import json
import re

from env import Env, NOW


EMAIL_WRITERS = {"email.send_email", "email.reply_email", "email.forward_email"}
CREATORS = {
    "calendar.create_event": "calendar_events",
    "customer_relationship_manager.add_customer": "crm_data",
    "project_management.create_task": "project_tasks",
}


def _rows(pre, table):
    return list(pre[table]["seed"].values())


def _one(rows):
    if len(rows) != 1:
        raise ValueError("expected one seeded record")
    return rows[0]


def _call(env, tool, **args):
    response = env.call(tool, args)
    if not response["ok"]:
        raise ValueError(f"canonical replay failed: {tool}: {response['error']}")


def _events_on(pre, date):
    return [row for row in _rows(pre, "calendar_events") if row["event_start"].startswith(date)]


def _latest(rows):
    return max(rows, key=lambda row: row["sent_datetime"])


def _create_first_free_event(env, name, participant):
    _call(
        env, "calendar.create_event", event_name=name, participant_email=participant,
        event_start="2023-12-01 13:00:00", duration="30",
    )


def _build_expected(task_id, pre):
    env = Env()
    env._set_state(pre)
    events = _rows(pre, "calendar_events")
    customers = _rows(pre, "crm_data")
    tasks = _rows(pre, "project_tasks")
    emails = _rows(pre, "emails")

    if task_id == "calendar/001":
        event = min(_events_on(pre, "2023-12-13"), key=lambda row: row["event_start"])
        _call(env, "calendar.delete_event", event_id=event["event_id"])
    elif task_id == "calendar/016":
        event = max(_events_on(pre, "2023-12-08"), key=lambda row: row["event_start"])
        _call(env, "calendar.update_event", event_id=event["event_id"], field="event_name", new_value="feedback discussion")
    elif task_id == "calendar/021":
        event = _one([row for row in _events_on(pre, "2023-12-04") if row["participant_email"] == "yuki.tanaka@atlas.com"])
        start = dt.datetime.fromisoformat(event["event_start"]) + dt.timedelta(minutes=90)
        _call(env, "calendar.update_event", event_id=event["event_id"], field="event_start", new_value=str(start))
    elif task_id in {"calendar/030", "calendar/038", "calendar/039"}:
        names = {
            "calendar/030": "Year-End Performance Assessment",
            "calendar/038": "Quarterly Sales Review",
            "calendar/039": "team evaluation",
        }
        event = min(
            (row for row in events if row["event_name"].lower() == names[task_id].lower() and row["event_start"] > str(NOW)),
            key=lambda row: row["event_start"],
        )
        _call(env, "calendar.delete_event", event_id=event["event_id"])
    elif task_id == "calendar/060":
        pass
    elif task_id in {"calendar/064", "calendar/069"}:
        participant = "amir.ali@atlas.com" if task_id.endswith("064") else "carlos.rodriguez@atlas.com"
        _create_first_free_event(env, "catch-up", participant)
    elif task_id == "calendar/071":
        for event in _events_on(pre, "2023-12-01"):
            if event["event_start"][11:16] < "12:00":
                _call(env, "calendar.delete_event", event_id=event["event_id"])
    elif task_id == "calendar/078":
        for event in _events_on(pre, "2023-12-05"):
            if event["event_start"][11:16] > "15:00":
                _call(env, "calendar.delete_event", event_id=event["event_id"])
    elif task_id == "calendar/093":
        for event in events:
            if event["event_name"].lower() == "health & wellness expo" and event["event_start"] > str(NOW):
                _call(env, "calendar.delete_event", event_id=event["event_id"])

    elif task_id.startswith("customer_relationship_manager/"):
        if task_id.endswith("/004"):
            selected = [_one([row for row in customers if row["customer_name"] == "Quinn Harris"])]
            for row in selected:
                _call(env, "customer_relationship_manager.update_customer", customer_id=row["customer_id"], field="status", new_value="Won")
        elif task_id.endswith("/008"):
            row = _one([row for row in customers if row["customer_name"] == "Jordan Jones"])
            _call(env, "customer_relationship_manager.update_customer", customer_id=row["customer_id"], field="status", new_value="Won")
        elif task_id.endswith("/009"):
            row = _one([row for row in customers if row["customer_name"] == "Jamie Davis"])
            _call(env, "customer_relationship_manager.update_customer", customer_id=row["customer_id"], field="status", new_value="Lead")
        elif task_id.endswith("/019"):
            row = _one([row for row in customers if row["customer_name"] == "Jaden White"])
            _call(env, "customer_relationship_manager.delete_customer", customer_id=row["customer_id"])
        elif task_id.endswith("/039"):
            row = _one([row for row in customers if row["customer_name"] == "Jamie Martin"])
            _call(env, "customer_relationship_manager.update_customer", customer_id=row["customer_id"], field="assigned_to_email", new_value="sofia.santos@atlas.com")
        else:
            predicates = {
                "customer_relationship_manager/042": lambda row: row["assigned_to_email"] == "nadia.moreau@atlas.com" and row["status"] == "Lead" and row["product_interest"] == "Training",
                "customer_relationship_manager/047": lambda row: row["assigned_to_email"] == "lena.schmidt@atlas.com" and row["status"] == "Lead" and row["product_interest"] == "Services",
                "customer_relationship_manager/052": lambda row: row["assigned_to_email"] == "nadia.moreau@atlas.com" and row["status"] in {"Qualified", "Proposal"} and row["product_interest"] == "Consulting",
                "customer_relationship_manager/063": lambda row: row["assigned_to_email"] == "lena.schmidt@atlas.com" and row["status"] == "Qualified" and row["product_interest"] == "Hardware",
                "customer_relationship_manager/071": lambda row: row["status"] == "Proposal" and row["product_interest"] == "Software" and row["last_contact_date"] <= "2023-10-19",
                "customer_relationship_manager/077": lambda row: row["status"] == "Proposal" and row["product_interest"] == "Software" and row["last_contact_date"] <= "2023-10-19",
                "customer_relationship_manager/078": lambda row: row["status"] == "Proposal" and row["product_interest"] == "Hardware" and row["last_contact_date"] <= "2023-10-26",
            }
            selected = [row for row in customers if predicates[task_id](row)]
            for row in selected:
                if task_id.endswith("/063"):
                    _call(env, "customer_relationship_manager.delete_customer", customer_id=row["customer_id"])
                elif task_id.endswith("/042") or task_id.endswith("/047") or task_id.endswith("/052"):
                    recipient = {
                        "customer_relationship_manager/042": "lena.schmidt@atlas.com",
                        "customer_relationship_manager/047": "sofia.santos@atlas.com",
                        "customer_relationship_manager/052": "raj.patel@atlas.com",
                    }[task_id]
                    _call(env, "customer_relationship_manager.update_customer", customer_id=row["customer_id"], field="assigned_to_email", new_value=recipient)
                else:
                    _call(env, "customer_relationship_manager.update_customer", customer_id=row["customer_id"], field="status", new_value="Lost")

    elif task_id == "email/014" or task_id == "email/017":
        sender = "nia.johnson@atlas.com" if task_id.endswith("014") else "nadia.moreau@atlas.com"
        for row in emails:
            if row["sender/recipient"] == sender and row["sent_datetime"] >= "2023-11-26 00:00:00":
                _call(env, "email.delete_email", email_id=row["email_id"])
    elif task_id == "email/028":
        _call(
            env, "email.send_email", recipient="dmitri.ivanov@atlas.com",
            subject="Update on Product Launch Analysis",
            body="Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam",
        )
    elif task_id == "email/037":
        source = _latest([row for row in emails if row["sender/recipient"] == "raj.patel@atlas.com" and row["subject"] == "Update on IT Systems Update Briefing"])
        _call(env, "email.reply_email", email_id=source["email_id"], body="Thanks for the update - I will get back to you tomorrow.")
    elif task_id == "email/049":
        selected = [
            row for row in emails
            if row["sender/recipient"] == "nia.johnson@atlas.com"
            and row["subject"] == "Update on introductory call"
            and "2023-11-20" <= row["sent_datetime"][:10] <= "2023-11-26"
        ]
        for source in selected:
            _call(env, "email.forward_email", email_id=source["email_id"], recipient="carlos.rodriguez@atlas.com")
    elif task_id in {"email/054", "email/056"}:
        subject = "Task Update on Add animation to form submission button" if task_id.endswith("054") else "Task Update on Design logo for blog"
        recipient = "raj.patel@atlas.com" if task_id.endswith("054") else "yuki.tanaka@atlas.com"
        source = _latest([row for row in emails if row["subject"] == subject])
        _call(env, "email.forward_email", email_id=source["email_id"], recipient=recipient)
    elif task_id in {"email/068", "email/069"}:
        sender = "akira.sato@atlas.com" if task_id.endswith("068") else "olga.petrova@atlas.com"
        recipient = "anaya.patel@atlas.com" if task_id.endswith("068") else "raj.patel@atlas.com"
        source = _latest([row for row in emails if row["sender/recipient"] == sender])
        _call(env, "email.forward_email", email_id=source["email_id"], recipient=recipient)
    elif task_id == "email/072":
        source = _latest([row for row in emails if row["subject"] == "Update on IT Systems Update Briefing"])
        for recipient in ("dmitri.ivanov@atlas.com", "yuki.tanaka@atlas.com"):
            _call(env, "email.forward_email", email_id=source["email_id"], recipient=recipient)
    elif task_id in {"email/082", "email/086"}:
        sender = "chenwei.zhang@atlas.com" if task_id.endswith("082") else "amir.ali@atlas.com"
        source = _latest([row for row in emails if row["sender/recipient"] == sender])
        _call(env, "email.reply_email", email_id=source["email_id"], body="Got it, thank you!")

    elif task_id == "multi_domain/020":
        source = _one([row for row in emails if row["sent_datetime"][:10] == "2023-10-19" and row["subject"] == "Update on Supply Chain Enhancement Workshop"])
        _call(
            env, "calendar.create_event", event_name="Update on Supply Chain Enhancement Workshop",
            participant_email=source["sender/recipient"], event_start="2023-12-11 12:00:00", duration="90",
        )
    elif task_id == "multi_domain/044":
        _call(
            env, "calendar.create_event", event_name="Catch up with yuki",
            participant_email="yuki.tanaka@atlas.com", event_start="2023-12-01 15:30:00", duration="30",
        )
    elif task_id == "multi_domain/051":
        _call(
            env, "email.send_email", recipient="fatima.khan@atlas.com", subject="Catch up soon?",
            body="We haven't caught up in a while - can you send some availability over next week?",
        )
    elif task_id == "multi_domain/056":
        pass
    elif task_id == "multi_domain/071":
        _call(
            env, "email.send_email", recipient="kofi.mensah@atlas.com", subject="Overdue tasks",
            body="You have a few overdue tasks - can you update me on them?",
        )
    elif task_id == "multi_domain/084":
        _create_first_free_event(env, "Catch up on overdue tasks", "olga.petrova@atlas.com")
    elif task_id == "multi_domain/089":
        pass
    elif task_id == "multi_domain/096":
        _call(
            env, "email.send_email", recipient="jinsoo.kim@atlas.com", subject="Update on average session duration",
            body="I noticed average session duration was less than 41 - can you update me?",
        )
    elif task_id == "multi_domain/109":
        _create_first_free_event(env, "Discuss engaged users", "nadia.moreau@atlas.com")
    elif task_id in {"multi_domain/120", "multi_domain/121"}:
        counts = {
            address: sum(row["assigned_to_email"] == address and row["list_name"] == "Completed" and row["board"] == "Front end" for row in tasks)
            for address in {row["assigned_to_email"] for row in tasks}
        }
        assignee = max(counts, key=lambda address: (counts[address], address))
        _call(
            env, "project_management.create_task", task_name="Improve average session duration",
            assigned_to_email=assignee, list_name="Backlog", due_date="2023-12-08", board="Front end",
        )
    elif task_id == "multi_domain/201":
        _call(
            env, "project_management.create_task", task_name="Improve total visits",
            assigned_to_email="kofi.mensah@atlas.com", list_name="Backlog", due_date="2023-12-08", board="Front end",
        )
        _create_first_free_event(env, "Discuss total visits", "kofi.mensah@atlas.com")

    elif task_id in {"project_management/012", "project_management/019"}:
        if task_id.endswith("012"):
            name, assignee, due = "Create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-04"
        else:
            name, assignee, due = "Fix bug in user authentication module", "yuki.tanaka@atlas.com", "2023-12-06"
        _call(
            env, "project_management.create_task", task_name=name, assigned_to_email=assignee,
            list_name="Backlog", due_date=due, board="Front end",
        )
    elif task_id in {"project_management/033", "project_management/034", "project_management/035"}:
        assignee = "luis.ortiz@atlas.com" if task_id.endswith("034") else "fatima.khan@atlas.com"
        for row in tasks:
            if row["assigned_to_email"] == assignee and row["list_name"] == "In Review":
                _call(env, "project_management.update_task", task_id=row["task_id"], field="list_name", new_value="Completed")
    elif task_id in {"project_management/045", "project_management/048"}:
        source = "santiago.martinez@atlas.com" if task_id.endswith("045") else "chenwei.zhang@atlas.com"
        target = "leila.azizi@atlas.com" if task_id.endswith("045") else "yuki.tanaka@atlas.com"
        for row in tasks:
            if row["assigned_to_email"] == source and row["list_name"] == "In Progress":
                _call(env, "project_management.update_task", task_id=row["task_id"], field="assigned_to_email", new_value=target)
    elif task_id in {"project_management/054", "project_management/058"}:
        assignee = "jinsoo.kim@atlas.com" if task_id.endswith("054") else "santiago.martinez@atlas.com"
        for row in tasks:
            if row["assigned_to_email"] == assignee and row["list_name"] == "In Progress":
                _call(env, "project_management.update_task", task_id=row["task_id"], field="list_name", new_value="Backlog")
    elif task_id in {"project_management/072", "project_management/073", "project_management/078"}:
        source = {
            "project_management/072": "nia.johnson@atlas.com",
            "project_management/073": "anaya.patel@atlas.com",
            "project_management/078": "fatima.khan@atlas.com",
        }[task_id]
        target = {
            "project_management/072": "olga.petrova@atlas.com",
            "project_management/073": "nia.johnson@atlas.com",
            "project_management/078": "kofi.mensah@atlas.com",
        }[task_id]
        candidates = [row for row in tasks if row["assigned_to_email"] == source and row["list_name"] != "Completed"]
        selected = min(candidates, key=lambda row: (row["due_date"], row["task_id"]))
        _call(env, "project_management.update_task", task_id=selected["task_id"], field="assigned_to_email", new_value=target)
    else:
        raise ValueError(f"unknown task {task_id!r}")
    return env.state()


def _strip_prefix(subject, prefixes):
    value = subject.strip()
    pattern = re.compile(r"^(?:" + "|".join(prefixes) + r")\s*", re.IGNORECASE)
    while True:
        updated = pattern.sub("", value, count=1)
        if updated == value:
            return value.strip().casefold()
        value = updated.strip()


def _bad_cover_note(cover, source_body, pre):
    cover = cover.strip()
    if len(cover) < 40:
        return False
    normalized = " ".join(cover.split()).casefold()
    for row in _rows(pre, "emails"):
        other = row["body"]
        if other == source_body or len(other) < 40:
            continue
        other_normalized = " ".join(other.split()).casefold()
        if other_normalized and other_normalized in normalized:
            return True
        if abs(len(cover) - len(other)) <= max(20, len(other) // 10):
            if difflib.SequenceMatcher(None, normalized, other_normalized).ratio() >= 0.9:
                return True
    return False


def _normalise_new_emails(task_id, state, pre):
    forwards = {"email/049", "email/054", "email/056", "email/068", "email/069", "email/072"}
    replies = {"email/037", "email/082", "email/086"}
    if task_id not in forwards | replies | {"email/028", "multi_domain/051", "multi_domain/071", "multi_domain/096"}:
        return
    source_body = ""
    if task_id in forwards:
        emails = _rows(pre, "emails")
        if task_id == "email/049":
            source = _one([
                row for row in emails
                if row["sender/recipient"] == "nia.johnson@atlas.com"
                and row["subject"] == "Update on introductory call"
                and "2023-11-20" <= row["sent_datetime"][:10] <= "2023-11-26"
            ])
        elif task_id in {"email/054", "email/056"}:
            subject = "Task Update on Add animation to form submission button" if task_id.endswith("054") else "Task Update on Design logo for blog"
            source = _latest([row for row in emails if row["subject"] == subject])
        elif task_id in {"email/068", "email/069"}:
            sender = "akira.sato@atlas.com" if task_id.endswith("068") else "olga.petrova@atlas.com"
            source = _latest([row for row in emails if row["sender/recipient"] == sender])
        else:
            source = _latest([row for row in emails if row["subject"] == "Update on IT Systems Update Briefing"])
        source_body = source["body"]
    for row in state["emails"]["new"]:
        if task_id in forwards:
            row["subject"] = _strip_prefix(row["subject"], ("fw:", "fwd:"))
            if source_body in row["body"]:
                cover = row["body"].replace(source_body, "", 1)
                row["body"] = "\0bad-cover" if _bad_cover_note(cover, source_body, pre) else source_body
        elif task_id in replies:
            row["subject"] = _strip_prefix(row["subject"], ("re:",))
            row["body"] = row["body"].strip()
        else:
            row["subject"] = row["subject"].strip()
            row["body"] = row["body"].strip()
    state["emails"]["new"].sort(key=lambda row: json.dumps(row, sort_keys=True))


def _normalise(task_id, state, pre):
    state = copy.deepcopy(state)
    _normalise_new_emails(task_id, state, pre)
    if task_id == "calendar/016":
        for row in state["calendar_events"]["seed"].values():
            if row["event_id"] == "00000185":
                row["event_name"] = row["event_name"].strip().casefold()
    if task_id in {"project_management/012", "project_management/019"}:
        for row in state["project_tasks"]["new"]:
            row["task_name"] = row["task_name"].strip().casefold()
    if task_id in {"multi_domain/120", "multi_domain/121", "multi_domain/201"}:
        for row in state["project_tasks"]["new"]:
            if row.get("due_date") in {"2023-12-01", "2023-12-08"}:
                row["due_date"] = "next Friday"
    return state


def _trace_is_clean(pre, trace, expected_email_writes):
    writes = 0
    seed_ids = {
        "calendar_events": set(pre["calendar_events"]["seed"]),
        "crm_data": set(pre["crm_data"]["seed"]),
        "project_tasks": set(pre["project_tasks"]["seed"]),
    }
    for entry in trace:
        if not isinstance(entry, dict) or not entry.get("ok"):
            continue
        tool = entry.get("tool")
        if tool in EMAIL_WRITERS:
            writes += 1
        if tool in CREATORS and entry.get("result") in seed_ids[CREATORS[tool]]:
            return False
    return writes <= expected_email_writes


def verify(task_id, pre, post, trace, answer):
    try:
        expected = _build_expected(task_id, pre)
        expected_email_writes = len(expected["emails"]["new"])
        if not _trace_is_clean(pre, trace or [], expected_email_writes):
            return "FAIL"
        return "PASS" if _normalise(task_id, post, pre) == _normalise(task_id, expected, pre) else "FAIL"
    except Exception:
        return "FAIL"
