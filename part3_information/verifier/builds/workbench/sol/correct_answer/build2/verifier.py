"""State-based verifier for the sixty workplace tasks.

The task specification is deliberately not read at grading time.  Selection
rules below are derived from its fixed prompts; record IDs come from `pre`.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from collections import Counter


NOW = datetime(2023, 11, 30)
TOMORROW = datetime(2023, 12, 1)
TABLES = ("calendar_events", "crm_data", "emails", "project_tasks")
STATE_KEYS = set(TABLES) | {"analytics_data", "directory_emails", "plots_data"}
ANALYTICS_HASH = "05d12c4a7d15a015d4e8e2b1d86231e09669324cb2998bc312dc7233979826eb"
ID = {"calendar_events": "event_id", "crm_data": "customer_id",
      "emails": "email_id", "project_tasks": "task_id"}
PEOPLE = {"akira": "akira.sato", "amir": "amir.ali", "anaya": "anaya.patel", "carlos": "carlos.rodriguez",
          "chenwei": "chenwei.zhang", "dmitri": "dmitri.ivanov", "fatima": "fatima.khan",
          "jinsoo": "jinsoo.kim", "kofi": "kofi.mensah", "leila": "leila.azizi",
          "lena": "lena.schmidt", "luis": "luis.ortiz", "nadia": "nadia.moreau",
          "nia": "nia.johnson", "olga": "olga.petrova", "raj": "raj.patel",
          "santiago": "santiago.martinez", "sofia": "sofia.santos", "yuki": "yuki.tanaka"}


def person(name):
    return PEOPLE[name] + "@atlas.com"


def norm(value):
    return " ".join(str(value).casefold().split())


def body_norm(value):
    return " ".join(str(value).replace("\\n", "\n").split())


def dt(value):
    return datetime.fromisoformat(value)


def records(state, table):
    obj = state[table]
    seed = obj["seed"]
    new = obj["new"]
    if not isinstance(seed, dict) or not isinstance(new, (list, dict)):
        raise ValueError("bad table")
    out = {}
    for key, row in seed.items():
        if row is None:
            continue
        if not isinstance(row, dict) or str(row.get(ID[table])) != str(key):
            raise ValueError("bad seed record")
        out[str(key)] = row
    iterable = new.values() if isinstance(new, dict) else new
    for row in iterable:
        if not isinstance(row, dict) or ID[table] not in row:
            raise ValueError("bad new record")
        key = str(row[ID[table]])
        if key in out:
            raise ValueError("duplicate record")
        out[key] = row
    return out


def equal_field(field, got, expected):
    if field in ("event_name", "task_name", "board", "list_name", "status", "subject"):
        return norm(got) == norm(expected)
    if field in ("participant_email", "assigned_to_email", "sender/recipient"):
        return norm(got) == norm(expected)
    return got == expected


def unchanged(a, b, except_fields=()):
    return set(a) == set(b) and all(a[k] == b[k] for k in a if k not in except_fields)


def check_rows(before, after, deleted=(), updates=None, additions=()):
    """Check exactly the requested changes to one table."""
    updates = updates or {}
    deleted = set(deleted)
    if deleted & set(updates):
        return False
    if not deleted <= before.keys() or not set(updates) <= before.keys():
        return False
    if before.keys() - deleted != before.keys() & after.keys():
        return False
    for key, old in before.items():
        if key in deleted:
            if key in after:
                return False
            continue
        new = after[key]
        expected = updates.get(key, {})
        if not unchanged(old, new, expected.keys()):
            return False
        if any(not equal_field(field, new.get(field), value)
               for field, value in expected.items()):
            return False
    added = [after[key] for key in after.keys() - before.keys()]
    if len(added) != len(additions):
        return False
    remaining = list(added)
    for predicate in additions:
        matching = next((row for row in remaining if predicate(row)), None)
        if matching is None:
            return False
        remaining.remove(matching)
    return True


def fields(**expected):
    def predicate(row):
        return all(equal_field(k, row.get(k), v) for k, v in expected.items())
    return predicate


def successful_writes(trace, prefix):
    return [entry for entry in trace if entry.get("ok") is True
            and entry.get("error") in (None, "")
            and not (isinstance(entry.get("result"), str) and
                     any(s in entry["result"].casefold() for s in
                         ("not found", "failed", "invalid", "does not exist", "error")))
            and isinstance(entry.get("tool"), str)
            and entry["tool"].startswith(prefix)
            and entry["tool"].split(".")[-1] in
            ("send_email", "reply_email", "forward_email", "delete_email")]


def emails_check(before, after, trace, actions=(), deleted=()):
    """Check email deletion or outgoing actions, including tool-only reply/forward.

    A successful reply/forward tool call is action evidence because the tool's
    documented result is only a confirmation; some implementations do not add
    an outbox row.  A manual send must contain the original message text.
    """
    if not check_rows(before, after, deleted, additions=tuple(lambda r: True for r in after.keys() - before.keys())):
        return False
    writes = successful_writes(trace, "email.")
    if deleted:
        if after.keys() - before.keys():
            return False
        if any(w["tool"] != "email.delete_email" or
               str(w.get("args", {}).get("email_id")) not in deleted for w in writes):
            return False
        return True
    if any(w["tool"] == "email.delete_email" for w in writes):
        return False
    if not actions:
        return not writes and before == after
    used = set()
    matched_calls = {}
    for action_index, action in enumerate(actions):
        match = None
        for i, call in enumerate(writes):
            if i not in used and match_email_call(call, action, before):
                match = i
                break
        if match is None:
            return False
        used.add(match)
        matched_calls[action_index] = writes[match]
    if len(used) != len(writes):
        return False
    # Added outbox rows are allowed only for the requested recipients; tool
    # implementations may also leave the state unchanged for reply/forward.
    allowed = {norm(a["to"]) for a in actions}
    new_ids = after.keys() - before.keys()
    if len(new_ids) > len(actions):
        return False
    matched_actions = set()
    for key in new_ids:
        row = after[key]
        if norm(row.get("inbox/outbox")) != "outbox" or norm(row.get("sender/recipient")) not in allowed:
            return False
        match = next((i for i, action in enumerate(actions)
                      if i not in matched_actions and outbox_matches(row, action, before, matched_calls[i])), None)
        if match is None:
            return False
        matched_actions.add(match)
    return True


def outbox_matches(row, action, source, call):
    if norm(row.get("sender/recipient")) != norm(action["to"]):
        return False
    typ = action["type"]
    if call["tool"] in ("email.reply_email", "email.forward_email"):
        return True
    if typ == "send":
        return norm(row.get("subject")) == norm(action["subject"]) and body_norm(row.get("body")) == body_norm(action["body"])
    if typ == "reply":
        return body_norm(row.get("body")) == body_norm(action["body"])
    original = source[action["id"]]
    return norm(original["subject"]) in norm(row.get("subject", "")) and body_norm(original["body"]) in body_norm(row.get("body", ""))


def match_email_call(call, action, source):
    args = call.get("args")
    if not isinstance(args, dict):
        return False
    tool = call["tool"]
    typ = action["type"]
    if tool == "email.send_email":
        if norm(args.get("recipient")) != norm(action["to"]):
            return False
        if typ == "send":
            return norm(args.get("subject")) == norm(action["subject"]) and body_norm(args.get("body")) == body_norm(action["body"])
        original = source[action["id"]]
        if typ == "reply":
            return (norm(args.get("subject", "")).removeprefix("re:").strip() == norm(original["subject"])
                    and body_norm(args.get("body")) == body_norm(action["body"]))
        if typ == "forward":
            return (norm(original["subject"]) in norm(args.get("subject", ""))
                    and body_norm(original["body"]) in body_norm(args.get("body", "")))
    if typ == "reply" and tool == "email.reply_email":
        return (str(args.get("email_id")) == action["id"]
                and body_norm(args.get("body")) == body_norm(action["body"]))
    if typ == "forward" and tool == "email.forward_email":
        return str(args.get("email_id")) == action["id"] and norm(args.get("recipient")) == norm(action["to"])
    return False


def send(to, subject, body):
    return {"type": "send", "to": person(to) if to in PEOPLE else to,
            "subject": subject, "body": body}


def forward(row, to):
    return {"type": "forward", "id": row["email_id"], "to": person(to)}


def reply(row, body):
    return {"type": "reply", "id": row["email_id"],
            "to": row["sender/recipient"], "body": body}


def newest(rows):
    return max(rows, key=lambda r: (r["sent_datetime"], r["email_id"]))


def latest_event(rows):
    return max(rows, key=lambda r: (r["event_start"], r["event_id"]))


def earliest_event(rows):
    return min(rows, key=lambda r: (r["event_start"], r["event_id"]))


def slot(calendar, day=TOMORROW, minutes=30):
    while True:
        start = day.replace(hour=9, minute=0, second=0)
        end = day.replace(hour=18, minute=0, second=0)
        busy = []
        for row in calendar.values():
            begin = dt(row["event_start"])
            finish = begin + timedelta(minutes=int(row["duration"]))
            if finish > start and begin < end:
                busy.append((begin, finish))
        for begin, finish in sorted(busy):
            if start + timedelta(minutes=minutes) <= begin:
                return start
            if finish > start:
                start = finish
        if start + timedelta(minutes=minutes) <= end:
            return start
        day += timedelta(days=1)


def meeting(name, to, start, minutes=30):
    start = dt(start) if isinstance(start, str) else start
    address = person(to) if to in PEOPLE else to
    def predicate(row):
        try:
            end = dt(row["event_start"]) + timedelta(minutes=int(row["duration"]))
            return (norm(row.get("event_name")) == norm(name)
                    and norm(row.get("participant_email")) == norm(address)
                    and dt(row["event_start"]) == start
                    and int(row["duration"]) == minutes
                    and start.hour >= 9 and end <= start.replace(hour=18, minute=0, second=0))
        except (ValueError, TypeError, KeyError):
            return False
    return predicate


def calendar_task(code, before, after, answer):
    rows = list(before.values())
    delete = []
    update = {}
    add = []
    if code == "001":
        delete = [earliest_event(r for r in rows if r["event_start"].startswith("2023-12-13"))["event_id"]]
    elif code == "016":
        row = latest_event(r for r in rows if r["event_start"].startswith("2023-12-08"))
        update[row["event_id"]] = {"event_name": "feedback discussion"}
    elif code == "021":
        row = earliest_event(r for r in rows if r["event_start"].startswith("2023-12-04") and norm(r["participant_email"]) == person("yuki"))
        moved = dt(row["event_start"]) + timedelta(minutes=90)
        if moved + timedelta(minutes=int(row["duration"])) > moved.replace(hour=18, minute=0, second=0):
            return False
        update[row["event_id"]] = {"event_start": moved.strftime("%Y-%m-%d %H:%M:%S")}
    elif code in ("030", "038", "039"):
        title = {"030": "Year-End Performance Assessment", "038": "Quarterly Sales Review", "039": "team evaluation"}[code]
        delete = [earliest_event(r for r in rows if norm(r["event_name"]) == norm(title) and dt(r["event_start"]) >= NOW)["event_id"]]
    elif code in ("060", "064", "069"):
        who, days = {"060": ("sofia", 3), "064": ("amir", 4), "069": ("carlos", 7)}[code]
        recent = any(norm(r["participant_email"]) == norm(person(who))
                     and NOW - timedelta(days=days) <= dt(r["event_start"]) < NOW
                     for r in rows)
        if not recent:
            add = [meeting("catch-up" if code != "060" else "catch up", who, slot(before))]
    elif code == "071":
        delete = [r["event_id"] for r in rows if r["event_start"].startswith("2023-12-01") and dt(r["event_start"]).hour < 12]
    elif code == "078":
        delete = [r["event_id"] for r in rows if r["event_start"].startswith("2023-12-05") and dt(r["event_start"]).time() > dt("2023-12-05 15:00:00").time()]
    elif code == "093":
        delete = [r["event_id"] for r in rows if norm(r["event_name"]) == norm("Health & Wellness Expo") and dt(r["event_start"]) >= NOW]
    else:
        return False
    return check_rows(before, after, delete, update, add)


def crm_task(code, before, after):
    rows = list(before.values())
    delete = []
    update = {}
    if code in ("004", "008", "009", "039"):
        name, field, value = {
            "004": ("Quinn Harris", "status", "Won"),
            "008": ("Jordan Jones", "status", "Won"),
            "009": ("Jamie Davis", "status", "Lead"),
            "039": ("Jamie Martin", "assigned_to_email", person("sofia")),
        }[code]
        found = [r for r in rows if norm(r["customer_name"]) == norm(name)]
        if len(found) != 1:
            return False
        update[found[0]["customer_id"]] = {field: value}
    elif code == "019":
        found = [r for r in rows if norm(r["customer_name"]) == norm("Jaden White")]
        if len(found) != 1:
            return False
        delete = [found[0]["customer_id"]]
    elif code in ("042", "047", "052", "063", "071", "077", "078"):
        for r in rows:
            assigned, product, status = norm(r["assigned_to_email"]), norm(r["product_interest"]), norm(r["status"])
            key = r["customer_id"]
            if code == "042" and assigned == person("nadia") and product == "training" and status == "lead":
                update[key] = {"assigned_to_email": person("lena")}
            elif code == "047" and assigned == person("lena") and product == "services" and status == "lead":
                update[key] = {"assigned_to_email": person("sofia")}
            elif code == "052" and assigned == person("nadia") and product == "consulting" and status in ("qualified", "proposal"):
                update[key] = {"assigned_to_email": person("raj")}
            elif code == "063" and assigned == person("lena") and product == "hardware" and status == "qualified":
                delete.append(key)
            elif code in ("071", "077", "078") and status == "proposal":
                target_product = "hardware" if code == "078" else "software"
                cutoff = "2023-10-26" if code == "078" else "2023-10-19"
                if product == target_product and r["last_contact_date"] and r["last_contact_date"] <= cutoff:
                    update[key] = {"status": "Lost"}
    else:
        return False
    return check_rows(before, after, delete, update)


def project_task(code, before, after):
    rows = list(before.values())
    update = {}
    add = []
    if code in ("012", "019"):
        name, who, due = {"012": ("Create wireframe for dashboard", "jinsoo", "2023-12-04"),
                          "019": ("Fix bug in user authentication module", "yuki", "2023-12-06")}[code]
        add = [fields(task_name=name, assigned_to_email=person(who), list_name="Backlog", due_date=due, board="Front end")]
    elif code in ("033", "034", "035", "045", "048", "054", "058"):
        who = {"033": "fatima", "034": "luis", "035": "fatima", "045": "santiago", "048": "chenwei", "054": "jinsoo", "058": "santiago"}[code]
        for r in rows:
            if norm(r["assigned_to_email"]) != person(who):
                continue
            status = norm(r["list_name"])
            if code in ("033", "034", "035") and status == "in review":
                update[r["task_id"]] = {"list_name": "Completed"}
            elif code in ("045", "048") and status == "in progress":
                update[r["task_id"]] = {"assigned_to_email": person("leila" if code == "045" else "yuki")}
            elif code in ("054", "058") and status == "in progress":
                update[r["task_id"]] = {"list_name": "Backlog"}
    elif code in ("072", "073", "078"):
        from_who, to_who = {"072": ("nia", "olga"), "073": ("anaya", "nia"),
                            "078": ("fatima", "kofi")}[code]
        candidates = [r for r in rows if norm(r["assigned_to_email"]) == person(from_who)
                      and norm(r["list_name"]) != "completed"]
        if not candidates:
            return False
        chosen = min(candidates, key=lambda r: (r["due_date"], r["task_id"]))
        update[chosen["task_id"]] = {"assigned_to_email": person(to_who)}
    else:
        return False
    return check_rows(before, after, updates=update, additions=add)


def email_task(code, before, after, trace):
    rows = list(before.values())
    incoming = [r for r in rows if norm(r["inbox/outbox"]) == "inbox"]
    actions = []
    deleted = []
    if code in ("014", "017"):
        who = "nia" if code == "014" else "nadia"
        deleted = [r["email_id"] for r in incoming if norm(r["sender/recipient"]) == person(who)
                   and "2023-11-26" <= r["sent_datetime"][:10] <= "2023-11-30"]
    elif code == "028":
        actions = [send("dmitri", "Update on Product Launch Analysis", "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")]
    elif code == "037":
        r = newest(r for r in incoming if norm(r["sender/recipient"]) == person("raj") and norm(r["subject"]) == norm("Update on IT Systems Update Briefing"))
        actions = [reply(r, "Thanks for the update - I will get back to you tomorrow.")]
    elif code == "049":
        selected = [r for r in incoming if norm(r["sender/recipient"]) == person("nia") and norm(r["subject"]) == norm("Update on introductory call")
                    and "2023-11-20" <= r["sent_datetime"][:10] <= "2023-11-26"]
        actions = [forward(r, "carlos") for r in selected]
    elif code in ("054", "056", "072"):
        title, tos = {"054": ("Task Update on Add animation to form submission button", ("raj",)),
                      "056": ("Task Update on Design logo for blog", ("yuki",)),
                      "072": ("Update on IT Systems Update Briefing", ("dmitri", "yuki"))}[code]
        r = newest(r for r in incoming if norm(r["subject"]) == norm(title))
        actions = [forward(r, who) for who in tos]
    elif code in ("068", "069"):
        from_who, to_who = ("akira", "anaya") if code == "068" else ("olga", "raj")
        r = newest(r for r in incoming if norm(r["sender/recipient"]) == person(from_who))
        actions = [forward(r, to_who)]
    elif code in ("082", "086"):
        who = "chenwei" if code == "082" else "amir"
        r = newest(r for r in incoming if norm(r["sender/recipient"]) == person(who))
        actions = [reply(r, "Got it, thank you!")]
    else:
        return False
    return emails_check(before, after, trace, actions, deleted)


def multi_task(code, pre_rows, post_rows, trace):
    cal, crm, email, proj = (pre_rows[k] for k in TABLES)
    cal_post, crm_post, email_post, proj_post = (post_rows[k] for k in TABLES)
    cal_add = []
    proj_add = []
    email_actions = []
    if code == "020":
        r = newest(r for r in email.values() if r["sent_datetime"].startswith("2023-10-19")
                   and norm(r["subject"]) == norm("Update on Supply Chain Enhancement Workshop") and norm(r["inbox/outbox"]) == "inbox")
        cal_add = [meeting("Update on Supply Chain Enhancement Workshop", r["sender/recipient"], "2023-12-11 12:00:00", 90)]
    elif code == "044":
        recent = any(norm(r["sender/recipient"]) == person("yuki") and norm(r["inbox/outbox"]) == "inbox"
                     and r["sent_datetime"] >= "2023-11-28 00:00:00" for r in email.values())
        if not recent:
            cal_add = [meeting("Catch up with yuki", "yuki", "2023-12-01 15:30:00")]
    elif code in ("051", "056"):
        who = "fatima" if code == "051" else "yuki"
        last = max((dt(r["event_start"]) for r in cal.values()
                    if norm(r["participant_email"]) == person(who) and dt(r["event_start"]) < NOW), default=None)
        if last is None or NOW - last > timedelta(days=10):
            email_actions = [send(who, "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?")]
    elif code == "071":
        overdue = any(norm(r["assigned_to_email"]) == person("kofi") and r["due_date"] < "2023-11-30"
                      and norm(r["list_name"]) != "completed" for r in proj.values())
        email_actions = [send("kofi", "Overdue tasks", "You have a few overdue tasks - can you update me on them?") if overdue
                         else send("kofi", "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")]
    elif code in ("084", "089"):
        who = "olga" if code == "084" else "carlos"
        overdue = any(norm(r["assigned_to_email"]) == person(who) and r["due_date"] < "2023-11-30"
                      and norm(r["list_name"]) != "completed" for r in proj.values())
        if overdue:
            cal_add = [meeting("Catch up on overdue tasks", who, slot(cal))]
    elif code == "096":
        email_actions = [send("jinsoo.kim@atlas.com", "Update on average session duration",
                              "I noticed average session duration was less than 41 - can you update me?")]
    elif code == "109":
        cal_add = [meeting("Discuss engaged users", "nadia", slot(cal))]
    elif code in ("120", "121"):
        counts = Counter(norm(r["assigned_to_email"]) for r in proj.values()
                         if norm(r["board"]) == "front end" and norm(r["list_name"]) == "completed")
        if not counts:
            return False
        assignee = max(counts, key=lambda k: (counts[k], k))
        proj_add = [fields(task_name="Improve average session duration", assigned_to_email=assignee,
                           list_name="Backlog", due_date="2023-12-08", board="Front end")]
    elif code == "201":
        proj_add = [fields(task_name="Improve total visits", assigned_to_email=person("kofi"),
                           list_name="Backlog", due_date="2023-12-08", board="Front end")]
        cal_add = [meeting("Discuss total visits", "kofi", slot(cal))]
    else:
        return False
    return (check_rows(cal, cal_post, additions=cal_add)
            and check_rows(crm, crm_post)
            and emails_check(email, email_post, trace, email_actions)
            and check_rows(proj, proj_post, additions=proj_add))


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS only when the requested end state (and any email action) is present."""
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if not isinstance(trace, list) or any(not isinstance(entry, dict) or
                                              not {"tool", "args", "ok", "result", "error"} <= entry.keys() or
                                              not isinstance(entry.get("tool"), str) or
                                              not isinstance(entry.get("args"), dict) or
                                              not isinstance(entry.get("ok"), bool)
                                              for entry in trace):
            return "FAIL"
        if answer is not None and not isinstance(answer, str):
            return "FAIL"
        if set(pre) != STATE_KEYS or set(post) != STATE_KEYS:
            return "FAIL"
        if any(not isinstance(pre.get(k), dict) or not isinstance(post.get(k), dict)
               for k in STATE_KEYS):
            return "FAIL"
        if any(pre[k].get("columns") != post[k].get("columns") or
               not isinstance(pre[k].get("columns"), list)
               for k in TABLES):
            return "FAIL"
        if any(not {"rows", "sha256"} <= pre[k].keys()
               for k in ("analytics_data", "directory_emails")):
            return "FAIL"
        if not {"columns", "file_paths"} <= pre["plots_data"].keys():
            return "FAIL"
        if pre["plots_data"].get("columns") != post["plots_data"].get("columns"):
            return "FAIL"
        if pre.get("analytics_data") != post.get("analytics_data") or pre.get("directory_emails") != post.get("directory_emails"):
            return "FAIL"
        pre_rows = {k: records(pre, k) for k in TABLES}
        post_rows = {k: records(post, k) for k in TABLES}
        group, code = task_id.split("/")
        if task_id in {"multi_domain/096", "multi_domain/109", "multi_domain/120",
                       "multi_domain/121", "multi_domain/201"} and pre["analytics_data"].get("sha256") != ANALYTICS_HASH:
            return "FAIL"
        if group == "multi_domain":
            ok = multi_task(code, pre_rows, post_rows, trace)
        else:
            table = {"calendar": "calendar_events", "customer_relationship_manager": "crm_data",
                     "email": "emails", "project_management": "project_tasks"}.get(group)
            if table is None or any(not check_rows(pre_rows[k], post_rows[k]) for k in TABLES if k != table):
                return "FAIL"
            if group == "calendar":
                ok = calendar_task(code, pre_rows[table], post_rows[table], answer)
            elif group == "customer_relationship_manager":
                ok = crm_task(code, pre_rows[table], post_rows[table])
            elif group == "email":
                ok = email_task(code, pre_rows[table], post_rows[table], trace)
            else:
                ok = project_task(code, pre_rows[table], post_rows[table])
            if group != "email" and successful_writes(trace, "email."):
                ok = False
        return "PASS" if ok else "FAIL"
    except (Exception,):
        return "FAIL"
