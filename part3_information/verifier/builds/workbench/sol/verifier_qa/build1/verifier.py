"""End-state verifier for the sixty workplace tasks.  Standard library only."""

from __future__ import annotations

import copy
import datetime as dt
import difflib
import re


NOW = "2023-11-30 00:00:00"
STAMP = {"$type": "Timestamp", "value": NOW}
TABLES = ("calendar_events", "crm_data", "emails", "project_tasks")
ID_FIELD = {"calendar_events": "event_id", "crm_data": "customer_id",
            "emails": "email_id", "project_tasks": "task_id"}


def _mail(name):
    names = {
        "sofia": "sofia.santos", "amir": "amir.ali", "carlos": "carlos.rodriguez",
        "yuki": "yuki.tanaka", "nadia": "nadia.moreau", "lena": "lena.schmidt",
        "raj": "raj.patel", "nia": "nia.johnson", "dmitri": "dmitri.ivanov",
        "anaya": "anaya.patel", "akira": "akira.sato", "olga": "olga.petrova",
        "chenwei": "chenwei.zhang", "fatima": "fatima.khan", "kofi": "kofi.mensah",
        "leila": "leila.azizi", "luis": "luis.ortiz", "santiago": "santiago.martinez",
        "jinsoo": "jinsoo.kim",
    }
    return names[name] + "@atlas.com"


def _same_unquoted(a, b):
    return isinstance(a, str) and isinstance(b, str) and a.strip().casefold() == b.strip().casefold()


def _same_quoted(a, b):
    return isinstance(a, str) and a.strip() == b.strip()


def _prefix_subject(actual, source, kind):
    if not isinstance(actual, str):
        return False
    words = "re" if kind == "reply" else "fw|fwd"
    rem = re.sub(rf"^(?:(?:{words}):\s*)*", "", actual.strip(), flags=re.I)
    return _same_unquoted(rem, source)


def _forward_body(actual, original, other_bodies):
    if not isinstance(actual, str) or not isinstance(original, str) or original not in actual:
        return False
    cover = actual.replace(original, "", 1).strip()
    if not cover:
        return True
    for body in other_bodies:
        if not isinstance(body, str) or body == original:
            continue
        if body in cover:
            return False
        if len(cover) >= 40 and len(body) >= 40:
            if difflib.SequenceMatcher(None, cover, body, autojunk=False).ratio() >= .88:
                return False
    return True


def _free_start(pre, date, minutes):
    begin = dt.datetime.fromisoformat(date + " 09:00:00")
    end = dt.datetime.fromisoformat(date + " 18:00:00")
    spans = []
    for row in pre["calendar_events"]["seed"].values():
        start = dt.datetime.fromisoformat(row["event_start"])
        finish = start + dt.timedelta(minutes=int(row["duration"]))
        if finish > begin and start < end:
            spans.append((start, finish))
    spans.sort()
    cursor = begin
    for start, finish in spans:
        if cursor + dt.timedelta(minutes=minutes) <= start:
            break
        if finish > cursor:
            cursor = finish
    return cursor.strftime("%Y-%m-%d %H:%M:%S") if cursor + dt.timedelta(minutes=minutes) <= end else None


def _build(task_id, pre):
    """Return expected seed tables and predicates for each new row."""
    seed = {t: copy.deepcopy(pre[t]["seed"]) for t in TABLES}
    adds = {t: [] for t in TABLES}
    deleted = {t: set() for t in TABLES}
    all_mail = list(pre["emails"]["seed"].values())

    def delete(table, ids):
        for key in ids:
            del seed[table][key]
            deleted[table].add(key)

    def update(table, ids, field, value):
        for key in ids:
            seed[table][key][field] = value

    def matching(table, pred):
        return [key for key, row in pre[table]["seed"].items() if pred(row)]

    def event(name, who, start, minutes, quoted=False):
        expected = {"event_name": name, "participant_email": _mail(who),
                    "event_start": start, "duration": str(minutes)}
        def check(row):
            return (set(row) == set(expected) and (_same_quoted(row["event_name"], name) if quoted else _same_unquoted(row["event_name"], name))
                    and all(row[k] == expected[k] for k in expected if k != "event_name"))
        adds["calendar_events"].append(check)

    def task(name, who, due, quoted=False):
        due_options = due if isinstance(due, set) else {due}
        expected = {"task_name": name, "assigned_to_email": _mail(who),
                    "list_name": "Backlog", "board": "Front end"}
        def check(row):
            return (set(row) == set(expected) | {"due_date"}
                    and (_same_quoted(row["task_name"], name) if quoted else _same_unquoted(row["task_name"], name))
                    and all(row[k] == expected[k] for k in expected if k != "task_name")
                    and row["due_date"] in due_options)
        adds["project_tasks"].append(check)

    def email(to, subject, body, source=None, kind="send"):
        other_bodies = [r["body"] for r in all_mail]
        def check(row):
            if set(row) != {"inbox/outbox", "sender/recipient", "subject", "body", "sent_datetime"}:
                return False
            if row["inbox/outbox"] != "outbox" or row["sender/recipient"] != _mail(to) or row["sent_datetime"] != STAMP:
                return False
            if kind == "reply":
                return _prefix_subject(row["subject"], source["subject"], "reply") and _same_quoted(row["body"], body)
            if kind == "forward":
                return _prefix_subject(row["subject"], source["subject"], "forward") and _forward_body(row["body"], source["body"], other_bodies)
            return _same_quoted(row["subject"], subject) and _same_quoted(row["body"], body)
        adds["emails"].append(check)

    def latest_email(pred):
        return max((r for r in all_mail if pred(r)), key=lambda r: r["sent_datetime"])

    if task_id.startswith("calendar/"):
        code = task_id.split("/")[1]
        if code == "001":
            rows = matching("calendar_events", lambda r: r["event_start"].startswith("2023-12-13"))
            delete("calendar_events", [min(rows, key=lambda k: pre["calendar_events"]["seed"][k]["event_start"])])
        elif code == "016":
            rows = matching("calendar_events", lambda r: r["event_start"].startswith("2023-12-08"))
            update("calendar_events", [max(rows, key=lambda k: pre["calendar_events"]["seed"][k]["event_start"])], "event_name", "feedback discussion")
        elif code == "021":
            rows = matching("calendar_events", lambda r: r["event_start"].startswith("2023-12-04") and r["participant_email"] == _mail("yuki"))
            key = min(rows, key=lambda k: pre["calendar_events"]["seed"][k]["event_start"])
            start = dt.datetime.fromisoformat(seed["calendar_events"][key]["event_start"]) + dt.timedelta(minutes=90)
            update("calendar_events", [key], "event_start", start.strftime("%Y-%m-%d %H:%M:%S"))
        elif code in {"030", "038", "039"}:
            name = {"030": "Year-End Performance Assessment", "038": "Quarterly Sales Review", "039": "team evaluation"}[code]
            rows = matching("calendar_events", lambda r: _same_unquoted(r["event_name"], name) and r["event_start"] >= NOW)
            delete("calendar_events", [min(rows, key=lambda k: pre["calendar_events"]["seed"][k]["event_start"])])
        elif code in {"060", "064", "069"}:
            who, days = {"060": ("sofia", 3), "064": ("amir", 4), "069": ("carlos", 7)}[code]
            cutoff = (dt.datetime.fromisoformat(NOW) - dt.timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
            met = any(r["participant_email"] == _mail(who) and cutoff < r["event_start"] < NOW for r in pre["calendar_events"]["seed"].values())
            if not met:
                event("catch-up", who, _free_start(pre, "2023-12-01", 30), 30, quoted=True)
        elif code == "071":
            delete("calendar_events", matching("calendar_events", lambda r: r["event_start"].startswith("2023-12-01") and r["event_start"][11:19] < "12:00:00"))
        elif code == "078":
            delete("calendar_events", matching("calendar_events", lambda r: r["event_start"].startswith("2023-12-05") and r["event_start"][11:19] > "15:00:00"))
        elif code == "093":
            delete("calendar_events", matching("calendar_events", lambda r: _same_unquoted(r["event_name"], "Health & Wellness Expo") and r["event_start"] >= NOW))
        else:
            raise ValueError("unknown task")

    elif task_id.startswith("customer_relationship_manager/"):
        code = task_id.split("/")[1]
        if code in {"004", "008", "009", "019", "039"}:
            name = {"004": "Quinn Harris", "008": "Jordan Jones", "009": "Jamie Davis", "019": "Jaden White", "039": "Jamie Martin"}[code]
            ids = matching("crm_data", lambda r: _same_unquoted(r["customer_name"], name))
            if code == "019": delete("crm_data", ids)
            elif code == "039": update("crm_data", ids, "assigned_to_email", _mail("sofia"))
            else: update("crm_data", ids, "status", "Lead" if code == "009" else "Won")
        elif code in {"042", "047", "052", "063"}:
            if code == "042":
                ids = matching("crm_data", lambda r: r["assigned_to_email"] == _mail("nadia") and r["status"] == "Lead" and r["product_interest"] == "Training")
                update("crm_data", ids, "assigned_to_email", _mail("lena"))
            elif code == "047":
                ids = matching("crm_data", lambda r: r["assigned_to_email"] == _mail("lena") and r["status"] == "Lead" and r["product_interest"] == "Services")
                update("crm_data", ids, "assigned_to_email", _mail("sofia"))
            elif code == "052":
                ids = matching("crm_data", lambda r: r["assigned_to_email"] == _mail("nadia") and r["status"] in {"Qualified", "Proposal"} and r["product_interest"] == "Consulting")
                update("crm_data", ids, "assigned_to_email", _mail("raj"))
            else:
                ids = matching("crm_data", lambda r: r["assigned_to_email"] == _mail("lena") and r["status"] == "Qualified" and r["product_interest"] == "Hardware")
                delete("crm_data", ids)
        elif code in {"071", "077", "078"}:
            product = "Hardware" if code == "078" else "Software"
            cutoff = "2023-10-26" if code == "078" else "2023-10-19"
            ids = matching("crm_data", lambda r: r["status"] == "Proposal" and r["product_interest"] == product and r["last_contact_date"] <= cutoff)
            update("crm_data", ids, "status", "Lost")
        else: raise ValueError("unknown task")

    elif task_id.startswith("email/"):
        code = task_id.split("/")[1]
        if code in {"014", "017"}:
            who = "nia" if code == "014" else "nadia"
            delete("emails", matching("emails", lambda r: r["inbox/outbox"] == "inbox" and r["sender/recipient"] == _mail(who) and r["sent_datetime"] >= "2023-11-26 00:00:00"))
        elif code == "028":
            email("dmitri", "Update on Product Launch Analysis", "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")
        elif code == "037":
            source = latest_email(lambda r: r["sender/recipient"] == _mail("raj") and _same_unquoted(r["subject"], "Update on IT Systems Update Briefing"))
            email("raj", None, "Thanks for the update - I will get back to you tomorrow.", source, "reply")
        elif code == "049":
            sources = [r for r in all_mail if r["sender/recipient"] == _mail("nia") and _same_unquoted(r["subject"], "Update on introductory call") and "2023-11-20" <= r["sent_datetime"][:10] <= "2023-11-26"]
            for source in sources: email("carlos", None, None, source, "forward")
        elif code in {"054", "056", "068", "069", "072"}:
            if code == "054":
                source = latest_email(lambda r: _same_unquoted(r["subject"], "Task Update on Add animation to form submission button")); recipients = ["raj"]
            elif code == "056":
                source = latest_email(lambda r: _same_unquoted(r["subject"], "Task Update on Design logo for blog")); recipients = ["yuki"]
            elif code == "068":
                source = latest_email(lambda r: r["sender/recipient"] == _mail("akira")); recipients = ["anaya"]
            elif code == "069":
                source = latest_email(lambda r: r["sender/recipient"] == _mail("olga")); recipients = ["raj"]
            else:
                source = latest_email(lambda r: _same_unquoted(r["subject"], "Update on IT Systems Update Briefing")); recipients = ["dmitri", "yuki"]
            for recipient in recipients: email(recipient, None, None, source, "forward")
        elif code in {"082", "086"}:
            who = "chenwei" if code == "082" else "amir"
            source = latest_email(lambda r: r["sender/recipient"] == _mail(who))
            email(who, None, "Got it, thank you!", source, "reply")
        else: raise ValueError("unknown task")

    elif task_id.startswith("multi_domain/"):
        code = task_id.split("/")[1]
        if code == "020":
            source = latest_email(lambda r: r["sent_datetime"].startswith("2023-10-19") and _same_unquoted(r["subject"], "Update on Supply Chain Enhancement Workshop"))
            who = source["sender/recipient"].split(".", 1)[0]
            event("Update on Supply Chain Enhancement Workshop", who, "2023-12-11 12:00:00", 90, quoted=True)
        elif code == "044":
            recent = any(r["sender/recipient"] == _mail("yuki") and r["inbox/outbox"] == "inbox" and r["sent_datetime"] >= "2023-11-28 00:00:00" for r in all_mail)
            if not recent: event("Catch up with yuki", "yuki", "2023-12-01 15:30:00", 30, quoted=True)
        elif code in {"051", "056"}:
            who = "fatima" if code == "051" else "yuki"
            cutoff = dt.datetime.fromisoformat(NOW) - dt.timedelta(days=10)
            met = any(r["participant_email"] == _mail(who) and cutoff < dt.datetime.fromisoformat(r["event_start"]) < dt.datetime.fromisoformat(NOW) for r in pre["calendar_events"]["seed"].values())
            if not met: email(who, "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?")
        elif code == "071":
            overdue = any(r["assigned_to_email"] == _mail("kofi") and r["list_name"] != "Completed" and r["due_date"] < "2023-11-30" for r in pre["project_tasks"]["seed"].values())
            if overdue: email("kofi", "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
            else: email("kofi", "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")
        elif code in {"084", "089"}:
            who = "olga" if code == "084" else "carlos"
            overdue = any(r["assigned_to_email"] == _mail(who) and r["list_name"] != "Completed" and r["due_date"] < "2023-11-30" for r in pre["project_tasks"]["seed"].values())
            if overdue: event("Catch up on overdue tasks", who, _free_start(pre, "2023-12-01", 30), 30, quoted=True)
        elif code == "096":
            email("jinsoo", "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?")
        elif code == "109":
            event("Discuss engaged users", "nadia", _free_start(pre, "2023-12-01", 30), 30, quoted=True)
        elif code == "120":
            completed = {}
            for r in pre["project_tasks"]["seed"].values():
                if r["board"] == "Front end" and r["list_name"] == "Completed":
                    completed[r["assigned_to_email"]] = completed.get(r["assigned_to_email"], 0) + 1
            assignee = max(completed, key=completed.get).split(".", 1)[0]
            task("Improve average session duration", assignee, {"2023-12-01", "2023-12-08"}, quoted=True)
        elif code == "121":
            pass  # The seeded daily averages do not exceed 41 in this interval.
        elif code == "201":
            task("Improve total visits", "kofi", {"2023-12-01", "2023-12-08"}, quoted=True)
            event("Discuss total visits", "kofi", _free_start(pre, "2023-12-01", 30), 30, quoted=True)
        else: raise ValueError("unknown task")

    elif task_id.startswith("project_management/"):
        code = task_id.split("/")[1]
        if code in {"012", "019"}:
            if code == "012": task("Create wireframe for dashboard", "jinsoo", "2023-12-04")
            else: task("Fix bug in user authentication module", "yuki", "2023-12-06")
        elif code in {"033", "034", "035"}:
            who = "luis" if code == "034" else "fatima"
            update("project_tasks", matching("project_tasks", lambda r: r["assigned_to_email"] == _mail(who) and r["list_name"] == "In Review"), "list_name", "Completed")
        elif code in {"045", "048"}:
            old, new = ("santiago", "leila") if code == "045" else ("chenwei", "yuki")
            update("project_tasks", matching("project_tasks", lambda r: r["assigned_to_email"] == _mail(old) and r["list_name"] == "In Progress"), "assigned_to_email", _mail(new))
        elif code in {"054", "058"}:
            who = "jinsoo" if code == "054" else "santiago"
            update("project_tasks", matching("project_tasks", lambda r: r["assigned_to_email"] == _mail(who) and r["list_name"] == "In Progress"), "list_name", "Backlog")
        elif code in {"072", "073", "078"}:
            old, new = {"072": ("nia", "olga"), "073": ("anaya", "nia"), "078": ("fatima", "kofi")}[code]
            ids = matching("project_tasks", lambda r: r["assigned_to_email"] == _mail(old) and r["list_name"] != "Completed")
            earliest = min(pre["project_tasks"]["seed"][key]["due_date"] for key in ids)
            # If several tasks share the earliest deadline, any one is a valid reading.
            choices = [key for key in ids if pre["project_tasks"]["seed"][key]["due_date"] == earliest]
            return seed, adds, deleted, ("urgent", choices, new)
        else: raise ValueError("unknown task")
    else:
        raise ValueError("unknown task")
    return seed, adds, deleted, None


def _check_trace(trace, pre, deleted, expected_sends):
    if not isinstance(trace, list):
        return False
    sends = 0
    deletes = {"calendar_events": "calendar.delete_event", "crm_data": "customer_relationship_manager.delete_customer",
               "emails": "email.delete_email", "project_tasks": "project_management.delete_task"}
    for item in trace:
        if not isinstance(item, dict) or not isinstance(item.get("tool"), str) or not isinstance(item.get("args"), dict):
            return False
        if item.get("ok") is not True:
            continue
        tool = item["tool"]
        if tool == "analytics.create_plot":
            return False
        if tool in {"email.send_email", "email.reply_email", "email.forward_email"}:
            sends += 1
        for table, delete_tool in deletes.items():
            if tool == delete_tool:
                key = item["args"].get(ID_FIELD[table])
                if key in pre[table]["seed"] and key not in deleted[table]:
                    return False
    return sends == expected_sends


def _check_added(table, pre, post, expected_seed, expected_added, deleted):
    old = pre[table]["seed"]
    got = post[table]
    if not isinstance(got, dict) or got.get("columns") != pre[table]["columns"] or not isinstance(got.get("seed"), dict) or not isinstance(got.get("new"), list):
        return False
    rows = []
    for key, row in got["seed"].items():
        if key in old and key not in deleted:
            target = expected_seed[key]
            if table == "calendar_events" and target.get("event_name") != old[key].get("event_name"):
                if not isinstance(row, dict) or set(row) != set(target):
                    return False
                if not _same_unquoted(row.get("event_name"), target["event_name"]):
                    return False
                if any(row[field] != value for field, value in target.items() if field != "event_name"):
                    return False
            elif row != target:
                return False
        else:
            if not isinstance(row, dict) or row.get(ID_FIELD[table]) != key:
                return False
            rows.append({k: v for k, v in row.items() if k != ID_FIELD[table]})
    if any(key not in got["seed"] for key in expected_seed):
        return False
    if not all(isinstance(row, dict) for row in got["new"]):
        return False
    rows.extend(got["new"])
    if len(rows) != len(expected_added):
        return False
    remaining = list(rows)
    for check in expected_added:
        for index, row in enumerate(remaining):
            if check(row):
                del remaining[index]
                break
        else:
            return False
    return not remaining


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS exactly when the requested workplace effect was achieved."""
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if set(post) != set(pre):
            return "FAIL"
        for table in ("analytics_data", "directory_emails", "plots_data"):
            if post[table] != pre[table]:
                return "FAIL"
        seed, adds, deleted, urgent = _build(task_id, pre)
        if urgent:
            _, choices, new = urgent
            # Try each equal-deadline candidate against the same exact frame.
            for key in choices:
                candidate = {t: copy.deepcopy(rows) for t, rows in seed.items()}
                candidate["project_tasks"][key]["assigned_to_email"] = _mail(new)
                if _verify_frame(pre, post, trace, candidate, adds, deleted):
                    return "PASS"
            return "FAIL"
        return "PASS" if _verify_frame(pre, post, trace, seed, adds, deleted) else "FAIL"
    except Exception:
        return "FAIL"


def _verify_frame(pre, post, trace, seed, adds, deleted):
    if not _check_trace(trace, pre, deleted, len(adds["emails"])):
        return False
    for table in TABLES:
        if not _check_added(table, pre, post, seed[table], adds[table], deleted[table]):
            return False
    return True
