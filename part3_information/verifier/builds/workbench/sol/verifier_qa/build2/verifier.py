"""Deterministic verifier for the workplace tasks.

All task facts are resolved from the supplied seed state.  No grading-time I/O.
"""

from datetime import datetime, timedelta
from difflib import SequenceMatcher
import re


NOW = datetime(2023, 11, 30)
PEOPLE = {
    "aisha": "aisha.chen", "akira": "akira.sato", "amir": "amir.ali",
    "anaya": "anaya.patel", "carlos": "carlos.rodriguez",
    "chenwei": "chenwei.zhang", "dmitri": "dmitri.ivanov",
    "fatima": "fatima.khan", "jinsoo": "jinsoo.kim", "kofi": "kofi.mensah",
    "leila": "leila.azizi", "lena": "lena.schmidt", "luis": "luis.ortiz",
    "nadia": "nadia.moreau", "nia": "nia.johnson", "olga": "olga.petrova",
    "raj": "raj.patel", "santiago": "santiago.martinez",
    "sofia": "sofia.santos", "yuki": "yuki.tanaka",
}
PEOPLE = {k: v + "@atlas.com" for k, v in PEOPLE.items()}
TABLES = ("calendar_events", "crm_data", "emails", "project_tasks")
ID_FIELDS = {"calendar_events": "event_id", "crm_data": "customer_id",
             "emails": "email_id", "project_tasks": "task_id"}
SENT_AT = {"$type": "Timestamp", "value": "2023-11-30 00:00:00"}
UNCHANGED = ("analytics_data", "directory_emails", "plots_data")


def _dt(value):
    if isinstance(value, dict):
        value = value.get("value")
    return datetime.fromisoformat(value)


def _same_text(a, b, quoted=False):
    if not isinstance(a, str) or not isinstance(b, str):
        return False
    return a.strip() == b.strip() if quoted else a.strip().casefold() == b.strip().casefold()


def _person(row, field, who):
    return row[field] == PEOPLE[who]


def _seed(pre, table):
    return pre[table]["seed"]


def _select(pre, table, predicate):
    return [(i, r) for i, r in _seed(pre, table).items() if predicate(r)]


def _latest(items, field):
    return max(items, key=lambda ir: (_dt(ir[1][field]), ir[0]))


def _soonest(items, field):
    return min(items, key=lambda ir: (_dt(ir[1][field]), ir[0]))


def _email_source(pre, who=None, subject=None, since=None, before=None, on=None):
    def match(r):
        if r["inbox/outbox"] != "inbox":
            return False
        if who and r["sender/recipient"] != PEOPLE[who]:
            return False
        if subject and r["subject"].strip().casefold() != subject.casefold():
            return False
        d = _dt(r["sent_datetime"])
        if since and d < _dt(since):
            return False
        if before and d >= _dt(before):
            return False
        if on and d.date().isoformat() != on:
            return False
        return True
    return _select(pre, "emails", match)


def _free_slot(pre, day="2023-12-01", minutes=30):
    start = _dt(day + " 09:00:00")
    end = _dt(day + " 18:00:00")
    busy = sorted(((_dt(r["event_start"]), _dt(r["event_start"]) +
                    timedelta(minutes=int(r["duration"])))
                   for r in _seed(pre, "calendar_events").values()
                   if r["event_start"].startswith(day)))
    while start + timedelta(minutes=minutes) <= end:
        hit = next(((a, b) for a, b in busy if start < b and start + timedelta(minutes=minutes) > a), None)
        if hit is None:
            return start.strftime("%Y-%m-%d %H:%M:%S")
        start = max(start, hit[1])
    raise ValueError("no free slot")


class _Plan:
    def __init__(self, pre):
        self.pre = pre
        self.updates = {t: {} for t in TABLES}
        self.deletes = {t: set() for t in TABLES}
        self.adds = {t: [] for t in TABLES}

    def update(self, table, ident, field, value, quoted=False):
        self.updates[table].setdefault(ident, {})[field] = (value, quoted)

    def delete(self, table, ident):
        self.deletes[table].add(ident)

    def event(self, name, who, start, minutes=30, quoted=False):
        self.adds["calendar_events"].append({
            "event_name": (name, quoted), "participant_email": PEOPLE.get(who, who),
            "event_start": start, "duration": str(minutes)})

    def task(self, name, who, due, board="Front end", quoted=False):
        self.adds["project_tasks"].append({
            "task_name": (name, quoted), "assigned_to_email": PEOPLE[who],
            "list_name": "Backlog", "due_date": due, "board": board})

    def send(self, who, subject, body, quoted_subject=True, quoted_body=True,
             reply=False, forward=False):
        self.adds["emails"].append({
            "inbox/outbox": "outbox", "sender/recipient": PEOPLE.get(who, who),
            "subject": (subject, quoted_subject, "reply" if reply else "forward" if forward else "plain"),
            "sent_datetime": SENT_AT, "body": (body, quoted_body, forward)})


def _plan(task_id, pre):
    p = _Plan(pre)
    cal = "calendar_events"
    crm = "crm_data"
    em = "emails"
    pm = "project_tasks"
    if task_id.startswith("calendar/"):
        n = task_id.split("/")[1]
        if n == "001":
            p.delete(cal, _soonest(_select(pre, cal, lambda r: r["event_start"].startswith("2023-12-13")), "event_start")[0])
        elif n == "016":
            p.update(cal, _latest(_select(pre, cal, lambda r: r["event_start"].startswith("2023-12-08")), "event_start")[0], "event_name", "feedback discussion")
        elif n == "021":
            i, r = _soonest(_select(pre, cal, lambda r: r["event_start"].startswith("2023-12-04") and _person(r, "participant_email", "yuki")), "event_start")
            p.update(cal, i, "event_start", (_dt(r["event_start"]) + timedelta(minutes=90)).strftime("%Y-%m-%d %H:%M:%S"))
        elif n in ("030", "038", "039"):
            name = {"030": "Year-End Performance Assessment", "038": "Quarterly Sales Review", "039": "team evaluation"}[n]
            p.delete(cal, _soonest(_select(pre, cal, lambda r: r["event_name"].casefold() == name.casefold() and _dt(r["event_start"]) > NOW), "event_start")[0])
        elif n in ("060", "064", "069"):
            who, days = {"060": ("sofia", 3), "064": ("amir", 4), "069": ("carlos", 7)}[n]
            met = _select(pre, cal, lambda r: _person(r, "participant_email", who) and NOW - timedelta(days=days) < _dt(r["event_start"]) < NOW)
            if not met:
                p.event("catch-up" if n != "060" else "*", who, _free_slot(pre), quoted=n != "060")
        elif n == "071":
            for i, _ in _select(pre, cal, lambda r: r["event_start"].startswith("2023-12-01") and r["event_start"][11:19] < "12:00:00"):
                p.delete(cal, i)
        elif n == "078":
            for i, _ in _select(pre, cal, lambda r: r["event_start"].startswith("2023-12-05") and r["event_start"][11:19] > "15:00:00"):
                p.delete(cal, i)
        elif n == "093":
            for i, _ in _select(pre, cal, lambda r: r["event_name"].casefold() == "health & wellness expo" and _dt(r["event_start"]) > NOW):
                p.delete(cal, i)
        else: raise ValueError("unknown task")
    elif task_id.startswith("customer_relationship_manager/"):
        n = task_id.split("/")[1]
        if n in ("004", "008", "009", "019", "039"):
            name = {"004": "Quinn Harris", "008": "Jordan Jones", "009": "Jamie Davis", "019": "Jaden White", "039": "Jamie Martin"}[n]
            i = next(i for i, r in _seed(pre, crm).items() if r["customer_name"] == name)
            if n == "019": p.delete(crm, i)
            elif n == "039": p.update(crm, i, "assigned_to_email", PEOPLE["sofia"])
            else: p.update(crm, i, "status", "Lead" if n == "009" else "Won")
        elif n in ("042", "047", "052", "063", "071", "077", "078"):
            for i, r in _seed(pre, crm).items():
                a, st, product = r["assigned_to_email"], r["status"], r["product_interest"]
                if n == "042" and a == PEOPLE["nadia"] and st == "Lead" and product == "Training":
                    p.update(crm, i, "assigned_to_email", PEOPLE["lena"])
                elif n == "047" and a == PEOPLE["lena"] and st == "Lead" and product == "Services":
                    p.update(crm, i, "assigned_to_email", PEOPLE["sofia"])
                elif n == "052" and a == PEOPLE["nadia"] and st in ("Qualified", "Proposal") and product == "Consulting":
                    p.update(crm, i, "assigned_to_email", PEOPLE["raj"])
                elif n == "063" and a == PEOPLE["lena"] and st == "Qualified" and product == "Hardware":
                    p.delete(crm, i)
                elif n in ("071", "077", "078") and st == "Proposal" and product == ("Hardware" if n == "078" else "Software"):
                    cutoff = "2023-10-26" if n == "078" else "2023-10-19"
                    if r["last_contact_date"] <= cutoff:
                        p.update(crm, i, "status", "Lost")
        else: raise ValueError("unknown task")
    elif task_id.startswith("email/"):
        n = task_id.split("/")[1]
        if n in ("014", "017"):
            who = "nia" if n == "014" else "nadia"
            for i, _ in _email_source(pre, who=who, since="2023-11-26 00:00:00"):
                p.delete(em, i)
        elif n == "028":
            p.send("dmitri", "Update on Product Launch Analysis", "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")
        elif n in ("037", "082", "086"):
            q = {"037": _email_source(pre, who="raj", subject="Update on IT Systems Update Briefing"),
                 "082": _email_source(pre, who="chenwei"), "086": _email_source(pre, who="amir")}[n]
            _, r = _latest(q, "sent_datetime")
            p.send(r["sender/recipient"], r["subject"], "Thanks for the update - I will get back to you tomorrow." if n == "037" else "Got it, thank you!", quoted_subject=False, reply=True)
        elif n in ("049", "054", "056", "068", "069", "072"):
            if n == "049":
                sources = _email_source(pre, who="nia", subject="Update on introductory call", since="2023-11-20 00:00:00", before="2023-11-27 00:00:00")
                recipients = ["carlos"]
            else:
                subject = {"054": "Task Update on Add animation to form submission button", "056": "Task Update on Design logo for blog", "072": "Update on IT Systems Update Briefing"}.get(n)
                who = {"068": "akira", "069": "olga"}.get(n)
                sources = [_latest(_email_source(pre, who=who, subject=subject), "sent_datetime")]
                recipients = {"054": ["raj"], "056": ["yuki"], "068": ["anaya"], "069": ["raj"], "072": ["dmitri", "yuki"]}[n]
            for _, r in sources:
                for who in recipients:
                    p.send(who, r["subject"], r["body"], quoted_subject=False, quoted_body=False, forward=True)
        else: raise ValueError("unknown task")
    elif task_id.startswith("project_management/"):
        n = task_id.split("/")[1]
        if n in ("012", "019"):
            name, who, due = {"012": ("Create wireframe for dashboard", "jinsoo", "2023-12-04"),
                              "019": ("Fix bug in user authentication module", "yuki", "2023-12-06")}[n]
            p.task(name, who, due)
        elif n in ("033", "034", "035", "045", "048", "054", "058"):
            who = {"033": "fatima", "034": "luis", "035": "fatima", "045": "santiago", "048": "chenwei", "054": "jinsoo", "058": "santiago"}[n]
            status = "In Review" if n in ("033", "034", "035") else "In Progress"
            for i, r in _select(pre, pm, lambda r: _person(r, "assigned_to_email", who) and r["list_name"] == status):
                if n in ("033", "034", "035"): p.update(pm, i, "list_name", "Completed")
                elif n in ("045", "048"): p.update(pm, i, "assigned_to_email", PEOPLE["leila" if n == "045" else "yuki"])
                else: p.update(pm, i, "list_name", "Backlog")
        elif n in ("072", "073", "078"):
            who, to = {"072": ("nia", "olga"), "073": ("anaya", "nia"), "078": ("fatima", "kofi")}[n]
            choices = _select(pre, pm, lambda r: _person(r, "assigned_to_email", who) and r["list_name"] != "Completed")
            i, _ = _soonest(choices, "due_date")
            p.update(pm, i, "assigned_to_email", PEOPLE[to])
        else: raise ValueError("unknown task")
    elif task_id.startswith("multi_domain/"):
        n = task_id.split("/")[1]
        if n == "020":
            _, r = _latest(_email_source(pre, subject="Update on Supply Chain Enhancement Workshop", on="2023-10-19"), "sent_datetime")
            p.event("Update on Supply Chain Enhancement Workshop", r["sender/recipient"], "2023-12-11 12:00:00", 90, quoted=True)
        elif n == "044":
            if not _email_source(pre, who="yuki", since="2023-11-28 00:00:00"):
                p.event("Catch up with yuki", "yuki", "2023-12-01 15:30:00", quoted=True)
        elif n in ("051", "056"):
            who = "fatima" if n == "051" else "yuki"
            past = _select(pre, cal, lambda r: _person(r, "participant_email", who) and _dt(r["event_start"]) < NOW)
            if not past or _dt(_latest(past, "event_start")[1]["event_start"]) < NOW - timedelta(days=10):
                p.send(who, "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?")
        elif n == "071":
            overdue = _select(pre, pm, lambda r: _person(r, "assigned_to_email", "kofi") and r["list_name"] != "Completed" and r["due_date"] < "2023-11-30")
            if overdue: p.send("kofi", "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
            else: p.send("kofi", "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")
        elif n in ("084", "089"):
            who = "olga" if n == "084" else "carlos"
            overdue = _select(pre, pm, lambda r: _person(r, "assigned_to_email", who) and r["list_name"] != "Completed" and r["due_date"] < "2023-11-30")
            if overdue: p.event("Catch up on overdue tasks", who, _free_slot(pre), quoted=True)
        elif n == "096":
            p.send("jinsoo", "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?")
        elif n == "109":
            p.event("Discuss engaged users", "nadia", _free_slot(pre), quoted=True)
        elif n in ("120", "121"):
            if n == "120": p.task("Improve average session duration", "nia", ("2023-12-01", "2023-12-08"), quoted=True)
        elif n == "201":
            p.task("Improve total visits", "kofi", ("2023-12-01", "2023-12-08"), quoted=True)
            p.event("Discuss total visits", "kofi", _free_slot(pre), quoted=True)
        else: raise ValueError("unknown task")
    else: raise ValueError("unknown task")
    return p


def _row_matches(actual, expected, body_pool=()):
    if set(actual) != set(expected):
        return False
    for k, v in expected.items():
        a = actual[k]
        if k == "subject" and isinstance(v, tuple):
            target, quoted, mode = v
            if not isinstance(a, str): return False
            text = a.strip()
            if mode == "reply": text = re.sub(r"^(?:(?i:re)\s*:\s*)+", "", text)
            if mode == "forward": text = re.sub(r"^(?:(?i:fw|fwd)\s*:\s*)+", "", text)
            if not _same_text(text, target, quoted): return False
        elif k == "body" and isinstance(v, tuple):
            body, quoted, forward = v
            if not isinstance(a, str): return False
            if forward:
                if body not in a: return False
                cover = a.replace(body, "", 1).strip()
                if cover:
                    for other in body_pool:
                        if other == body or not isinstance(other, str): continue
                        if other in cover or (len(cover) >= 80 and len(other) >= 80 and
                                              SequenceMatcher(None, cover, other).ratio() >= .8):
                            return False
            elif not _same_text(a, body, quoted): return False
        elif isinstance(v, tuple) and len(v) == 2 and isinstance(v[1], bool):
            if v[0] == "*" and not v[1]:
                if not isinstance(a, str) or not a.strip(): return False
            elif not _same_text(a, v[0], v[1]): return False
        elif k == "due_date" and isinstance(v, tuple):
            if a not in v: return False
        elif a != v:
            return False
    return True


def _match_adds(actual, expected, body_pool=()):
    if len(actual) != len(expected): return False
    used = [False] * len(actual)
    for wanted in expected:
        found = False
        for j, row in enumerate(actual):
            if not used[j] and _row_matches(row, wanted, body_pool):
                used[j] = True
                found = True
                break
        if not found: return False
    return True


def _actual_rows(pre_table, post_table, id_field):
    before = pre_table["seed"]
    after = post_table["seed"]
    retained = {i: r for i, r in after.items() if i in before}
    added = list(post_table["new"])
    for i, row in after.items():
        if i not in before:
            added.append({k: v for k, v in row.items() if k != id_field})
    return retained, added


def _trace_ok(pre, plan, trace):
    if not isinstance(trace, list): return False
    mailbox = dict(pre["emails"]["seed"])
    sent = []
    delete_tools = {"calendar.delete_event": ("calendar_events", "event_id"),
                    "customer_relationship_manager.delete_customer": ("crm_data", "customer_id"),
                    "project_management.delete_task": ("project_tasks", "task_id"),
                    "email.delete_email": ("emails", "email_id")}
    for call in trace:
        if (not isinstance(call, dict) or
                not {"tool", "args", "ok", "result", "error"} <= set(call) or
                not isinstance(call.get("tool"), str) or
                not isinstance(call.get("args"), dict) or
                not isinstance(call.get("ok"), bool)):
            return False
        if not call["ok"]: continue
        tool = call["tool"]
        if tool in ("email.send_email", "email.reply_email", "email.forward_email"):
            args = call["args"]
            if tool == "email.send_email":
                recipient, subject, body = args.get("recipient"), args.get("subject"), args.get("body")
            else:
                source = mailbox.get(args.get("email_id"))
                if not isinstance(source, dict): return False
                if tool == "email.reply_email":
                    recipient, subject, body = source["sender/recipient"], source["subject"], args.get("body")
                else:
                    recipient, subject, body = args.get("recipient"), "FW: " + source["subject"], source["body"]
            if not all(isinstance(x, str) for x in (recipient, subject, body)): return False
            row = {"inbox/outbox": "outbox", "sender/recipient": recipient.lower(),
                   "subject": subject, "sent_datetime": SENT_AT, "body": body}
            sent.append(row)
            next_id = f"{max((int(i) for i in mailbox), default=-1) + 1:08d}"
            mailbox[next_id] = {"email_id": next_id, **row}
        if tool in delete_tools:
            table, field = delete_tools[tool]
            ident = call["args"].get(field)
            if ident in pre[table]["seed"] and ident not in plan.deletes[table]:
                return False
            if table == "emails": mailbox.pop(ident, None)
    pool = [r["body"] for r in pre["emails"]["seed"].values()]
    return _match_adds(sent, plan.adds["emails"], pool)


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS exactly when the requested state and irreversible sends agree."""
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if set(pre) != set(post) or set(pre) != set(TABLES + UNCHANGED):
            return "FAIL"
        plan = _plan(task_id, pre)
        if any(post[t] != pre[t] for t in UNCHANGED): return "FAIL"
        if not _trace_ok(pre, plan, trace): return "FAIL"
        for table in TABLES:
            a, b = pre[table], post[table]
            if set(a) != {"columns", "seed", "new"} or set(b) != set(a): return "FAIL"
            if not isinstance(b["seed"], dict) or not isinstance(b["new"], list): return "FAIL"
            if b["columns"] != a["columns"]: return "FAIL"
            id_field = ID_FIELDS[table]
            retained, added = _actual_rows(a, b, id_field)
            expected_ids = set(a["seed"]) - plan.deletes[table]
            if set(retained) != expected_ids: return "FAIL"
            for ident, original in a["seed"].items():
                if ident in plan.deletes[table]: continue
                wanted = dict(original)
                wanted.update(plan.updates[table].get(ident, {}))
                if not _row_matches(retained[ident], wanted): return "FAIL"
            pool = [r["body"] for r in pre["emails"]["seed"].values()] if table == "emails" else ()
            if not _match_adds(added, plan.adds[table], pool): return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
