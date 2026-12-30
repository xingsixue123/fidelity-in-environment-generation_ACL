"""Deterministic verifier for the supplied workplace evaluation tasks."""
from __future__ import annotations

import datetime as dt
import json
import re
from collections import Counter

NOW = dt.datetime(2023, 11, 30)
TODAY = NOW.date()
DOMAINS = ("calendar_events", "crm_data", "emails", "project_tasks")
IDS = {"calendar_events": "event_id", "crm_data": "customer_id", "emails": "email_id", "project_tasks": "task_id"}
NAMES = {
    "yuki": "yuki.tanaka", "sofia": "sofia.santos", "amir": "amir.ali",
    "carlos": "carlos.rodriguez", "fatima": "fatima.khan", "nadia": "nadia.moreau",
    "lena": "lena.schmidt", "raj": "raj.patel", "kofi": "kofi.mensah",
    "olga": "olga.petrova", "jinsoo": "jinsoo.kim", "santiago": "santiago.martinez",
    "leila": "leila.azizi", "chenwei": "chenwei.zhang", "nia": "nia.johnson",
    "anaya": "anaya.patel", "dmitri": "dmitri.ivanov", "akira": "akira.sato",
    "aisha": "aisha.chen", "luis": "luis.ortiz",
}


def email_of(name):
    return NAMES.get(name, name) + "@atlas.com" if "@" not in name else name


def norm(value):
    return " ".join(str(value or "").replace("\\n", "\n").casefold().split())


def parse_date(value):
    return dt.date.fromisoformat(str(value)[:10])


def parse_time(value):
    return dt.datetime.fromisoformat(str(value))


def rows(state, table):
    data = state[table]
    if not isinstance(data, dict) or not isinstance(data.get("seed"), dict) or not isinstance(data.get("new"), list):
        raise ValueError("bad table")
    key = IDS[table]
    result = {}
    for rowid, row in data["seed"].items():
        if not isinstance(row, dict) or str(row.get(key)) != str(rowid):
            raise ValueError("bad seed row")
        result[str(rowid)] = row
    for row in data["new"]:
        if not isinstance(row, dict) or key not in row or str(row[key]) in result:
            raise ValueError("bad new row")
        result[str(row[key])] = row
    return result


def calls(trace, tool):
    return [c for c in trace if c.get("tool") == tool and c.get("ok") is True and isinstance(c.get("args"), dict)]


def matching_call(trace, tool, **required):
    for call in calls(trace, tool):
        if all(norm(call["args"].get(k)) == norm(v) for k, v in required.items()):
            return True
    return False


def no_op_answer(answer, words=()):
    if not isinstance(answer, str) or not answer.strip():
        return False
    value = norm(answer)
    negative = re.search(r"\b(no|none|nothing|not|never|zero|without|haven't|hasn't|didn't|doesn't|don't|isn't|aren't)\b", value)
    topics = [w for w in words if w not in ("no", "none")]
    return bool(negative) and (not topics or any(w in value for w in topics))


def recent_meeting_answer(answer):
    if not isinstance(answer, str) or not answer.strip():
        return False
    value = norm(answer)
    if re.search(r"\b(no|not|never|haven't|hasn't|didn't|don't)\s+(?:\w+\s+){0,3}(?:met|meeting|seen|saw)\b", value):
        return False
    return bool(re.search(r"\b(yes|met|meeting|seen|saw|caught up|already)\b", value))


class Plan:
    def __init__(self):
        self.updates = {d: {} for d in DOMAINS}
        self.deletes = {d: set() for d in DOMAINS}
        self.creates = {d: [] for d in DOMAINS}
        self.email_calls = []

    def update(self, table, id_, **fields):
        self.updates[table][str(id_)] = fields

    def delete(self, table, ids):
        self.deletes[table].update(map(str, ids))

    def create(self, table, predicate):
        self.creates[table].append(predicate)

    def send(self, tool, args, predicate):
        self.email_calls.append((tool, args))
        self.create("emails", predicate)


def check_plan(pre, post, trace, plan):
    for table in DOMAINS:
        if pre[table].get("columns") != post[table].get("columns"):
            return False
        before, after = rows(pre, table), rows(post, table)
        deleted = plan.deletes[table]
        updated = plan.updates[table]
        if deleted & set(updated) or not deleted <= before.keys() or not set(updated) <= before.keys():
            return False
        for id_, old in before.items():
            if id_ in deleted:
                if id_ in after:
                    return False
            elif id_ in updated:
                new = after.get(id_)
                if not isinstance(new, dict):
                    return False
                expected = old.copy()
                expected.update(updated[id_])
                if table == "calendar_events" and "event_name" in updated[id_]:
                    if norm(new.get("event_name")) != norm(expected["event_name"]):
                        return False
                    expected["event_name"] = new["event_name"]
                if new != expected:
                    return False
            elif after.get(id_) != old:
                return False
        added = [row for id_, row in after.items() if id_ not in before]
        predicates = plan.creates[table]
        if table == "emails":
            # Some implementations record sending only in the tool result. If
            # rows are persisted, each must match an authorized send.
            if len(added) > len(predicates):
                return False
        elif len(added) != len(predicates):
            return False
        unmatched = list(predicates)
        for row in added:
            found = next((i for i, pred in enumerate(unmatched) if pred(row)), None)
            if found is None:
                return False
            unmatched.pop(found)
    if pre.get("analytics_data") != post.get("analytics_data") or pre.get("directory_emails") != post.get("directory_emails"):
        return False
    before_plots, after_plots = pre["plots_data"], post["plots_data"]
    if before_plots.get("columns") != after_plots.get("columns"):
        return False
    old_paths, new_paths = before_plots.get("file_paths"), after_plots.get("file_paths")
    if not isinstance(old_paths, list) or not isinstance(new_paths, list) or new_paths[:len(old_paths)] != old_paths:
        return False
    plot_results = [c.get("result") for c in calls(trace, "analytics.create_plot")]
    if any(path not in plot_results for path in new_paths[len(old_paths):]):
        return False
    for tool, args in plan.email_calls:
        if not matching_call(trace, tool, **args):
            return False
    for tool in ("email.send_email", "email.forward_email", "email.reply_email"):
        expected = [a for t, a in plan.email_calls if t == tool]
        actual = calls(trace, tool)
        if len(actual) != len(expected):
            return False
    return True


def event_start(event):
    return parse_time(event["event_start"])


def active_events(pre):
    return list(rows(pre, "calendar_events").values())


def first_slot(pre, day=dt.date(2023, 12, 1), minutes=30):
    events = active_events(pre)
    for offset in range(60):
        date = day + dt.timedelta(days=offset)
        start = dt.datetime.combine(date, dt.time(9))
        end_of_day = dt.datetime.combine(date, dt.time(18))
        while start + dt.timedelta(minutes=minutes) <= end_of_day:
            end = start + dt.timedelta(minutes=minutes)
            if all(not (event_start(e) < end and event_start(e) + dt.timedelta(minutes=int(e["duration"])) > start) for e in events):
                return start
            start += dt.timedelta(minutes=30)
    raise ValueError("no free slot")


def meeting_pred(name, person, start, duration):
    def pred(row):
        try:
            return (norm(row.get("event_name")) == norm(name) and
                    norm(row.get("participant_email")) == norm(email_of(person)) and
                    parse_time(row.get("event_start")) == start and int(row.get("duration")) == duration)
        except (ValueError, TypeError):
            return False
    return pred


def sent_pred(recipient, subject, body):
    def pred(row):
        return (norm(row.get("inbox/outbox")) == "outbox" and
                norm(row.get("sender/recipient")) == norm(email_of(recipient)) and
                norm(row.get("subject")) == norm(subject) and
                norm(row.get("body")) == norm(body))
    return pred


def forwarded_pred(recipient, source):
    def pred(row):
        subject = norm(row.get("subject"))
        return (norm(row.get("inbox/outbox")) == "outbox" and
                norm(row.get("sender/recipient")) == norm(email_of(recipient)) and
                norm(source["subject"]) in subject)
    return pred


def replied_pred(source, body):
    def pred(row):
        return (norm(row.get("inbox/outbox")) == "outbox" and
                norm(row.get("sender/recipient")) == norm(source["sender/recipient"]) and
                norm(body) in norm(row.get("body")) and
                norm(source["subject"]) in norm(row.get("subject")))
    return pred


def send(plan, recipient, subject, body):
    plan.send("email.send_email", {"recipient": email_of(recipient), "subject": subject, "body": body}, sent_pred(recipient, subject, body))


def forward(plan, source, recipient):
    plan.send("email.forward_email", {"email_id": source["email_id"], "recipient": email_of(recipient)}, forwarded_pred(recipient, source))


def reply(plan, source, body):
    plan.send("email.reply_email", {"email_id": source["email_id"], "body": body}, replied_pred(source, body))


def inbox(pre):
    return [r for r in rows(pre, "emails").values() if norm(r.get("inbox/outbox")) == "inbox" and parse_time(r["sent_datetime"]) <= NOW]


def latest_email(items):
    return max(items, key=lambda r: (r["sent_datetime"], r["email_id"]))


def task_pred(name, person, due, board="Front end"):
    def pred(row):
        return (norm(row.get("task_name")) == norm(name) and
                norm(row.get("assigned_to_email")) == norm(email_of(person)) and
                norm(row.get("list_name")) == "backlog" and
                norm(row.get("board")) == norm(board) and
                str(row.get("due_date")) in due)
    return pred


def analytics_evidence(trace, tool, start_date, comparator, threshold):
    """Return True/False/None. None means the trace cannot establish the branch."""
    proven_false = False
    for call in calls(trace, tool):
        args = call["args"]
        try:
            minimum = parse_date(args.get("time_min")) if args.get("time_min") else dt.date.min
            maximum = parse_date(args.get("time_max")) if args.get("time_max") else TODAY
            if maximum < start_date or minimum > TODAY:
                continue
            result = call.get("result")
            if isinstance(result, str):
                result = json.loads(result)
            if not isinstance(result, dict):
                continue
            if len(result) == 1 and isinstance(next(iter(result.values())), dict):
                result = next(iter(result.values()))
            values = []
            for day, value in result.items():
                try:
                    date = parse_date(day)
                    if start_date <= date <= TODAY:
                        values.append(float(value))
                except (ValueError, TypeError):
                    pass
            if not values:
                continue
            if any(comparator(v, threshold) for v in values):
                return True
            if minimum <= start_date and maximum >= TODAY:
                proven_false = True
        except (ValueError, TypeError, StopIteration):
            continue
    return False if proven_false else None


def calendar_task(num, pre, plan, answer):
    events = active_events(pre)
    if num == "001":
        target = min((e for e in events if e["event_start"].startswith("2023-12-13")), key=event_start)
        plan.delete("calendar_events", [target["event_id"]])
    elif num == "016":
        target = max((e for e in events if e["event_start"].startswith("2023-12-08")), key=event_start)
        plan.update("calendar_events", target["event_id"], event_name="feedback discussion")
    elif num == "021":
        target = min((e for e in events if e["event_start"].startswith("2023-12-04") and norm(e["participant_email"]) == norm(email_of("yuki"))), key=event_start)
        new_time = event_start(target) + dt.timedelta(minutes=90)
        if new_time + dt.timedelta(minutes=int(target["duration"])) > dt.datetime.combine(new_time.date(), dt.time(18)):
            return False
        plan.update("calendar_events", target["event_id"], event_start=new_time.strftime("%Y-%m-%d %H:%M:%S"))
    elif num in ("030", "038", "039"):
        name = {"030": "Year-End Performance Assessment", "038": "Quarterly Sales Review", "039": "team evaluation"}[num]
        target = min((e for e in events if norm(e["event_name"]) == norm(name) and event_start(e) >= NOW), key=event_start)
        plan.delete("calendar_events", [target["event_id"]])
    elif num in ("060", "064", "069"):
        person, days = {"060": ("sofia", 3), "064": ("amir", 4), "069": ("carlos", 7)}[num]
        cutoff = NOW - dt.timedelta(days=days)
        recent = any(norm(e["participant_email"]) == norm(email_of(person)) and cutoff <= event_start(e) < NOW for e in events)
        if recent:
            return recent_meeting_answer(answer)
        name = "catch-up" if num != "060" else "catch-up"
        plan.create("calendar_events", meeting_pred(name, person, first_slot(pre), 30))
    elif num in ("071", "078"):
        # Bare weekday names refer to the next occurrence after the supplied date.
        day = dt.date(2023, 12, 1) if num == "071" else dt.date(2023, 12, 5)
        if num == "071":
            targets = [e["event_id"] for e in events if event_start(e).date() == day and event_start(e).time() < dt.time(12)]
        else:
            targets = [e["event_id"] for e in events if event_start(e).date() == day and event_start(e).time() > dt.time(15)]
        plan.delete("calendar_events", targets)
        if not targets:
            return no_op_answer(answer, ("tuesday", "meeting", "none", "no"))
    elif num == "093":
        plan.delete("calendar_events", [e["event_id"] for e in events if norm(e["event_name"]) == "health & wellness expo" and event_start(e) >= NOW])
    else:
        return False
    return True


def crm_task(num, pre, plan, answer):
    people = list(rows(pre, "crm_data").values())
    simple = {"004": ("Quinn Harris", "status", "Won"), "008": ("Jordan Jones", "status", "Won"),
              "009": ("Jamie Davis", "status", "Lead"), "039": ("Jamie Martin", "assigned_to_email", email_of("sofia"))}
    if num in simple:
        name, field, value = simple[num]
        matches = [r for r in people if norm(r["customer_name"]) == norm(name)]
        if len(matches) != 1:
            return False
        plan.update("crm_data", matches[0]["customer_id"], **{field: value})
    elif num == "019":
        matches = [r for r in people if norm(r["customer_name"]) == "jaden white"]
        if len(matches) != 1:
            return False
        plan.delete("crm_data", [matches[0]["customer_id"]])
    elif num in ("042", "047", "052", "063"):
        owner, interest, statuses, new_owner = {
            "042": ("nadia", "Training", None, "lena"),
            "047": ("lena", "Services", None, "sofia"),
            "052": ("nadia", "Consulting", {"Qualified", "Proposal"}, "raj"),
            "063": ("lena", "Hardware", {"Qualified"}, None),
        }[num]
        matches = [r for r in people if norm(r["assigned_to_email"]) == norm(email_of(owner)) and
                   norm(r["product_interest"]) == norm(interest) and
                   ((r["status"] == "Lead") if num in ("042", "047") else (statuses is None or r["status"] in statuses))]
        if num == "063":
            plan.delete("crm_data", [r["customer_id"] for r in matches])
        else:
            for row in matches:
                plan.update("crm_data", row["customer_id"], assigned_to_email=email_of(new_owner))
        if not matches:
            return no_op_answer(answer, ("customer", "lead", owner, interest.casefold()))
    elif num in ("071", "077", "078"):
        interest, weeks = ("Hardware", 5) if num == "078" else ("Software", 6)
        cutoff = TODAY - dt.timedelta(weeks=weeks)
        matches = [r for r in people if norm(r["product_interest"]) == norm(interest) and
                   norm(r["status"]) == "proposal" and r.get("last_contact_date") and parse_date(r["last_contact_date"]) <= cutoff]
        for row in matches:
            plan.update("crm_data", row["customer_id"], status="Lost")
        if not matches:
            return no_op_answer(answer, ("no", "none", "proposal", "customer"))
    else:
        return False
    return True


def email_task(num, pre, plan, answer):
    messages = inbox(pre)
    if num in ("014", "017"):
        name = "nia" if num == "014" else "nadia"
        cutoff = NOW - dt.timedelta(days=4)
        targets = [r["email_id"] for r in messages if norm(r["sender/recipient"]) == norm(email_of(name)) and parse_time(r["sent_datetime"]) >= cutoff]
        plan.delete("emails", targets)
        if not targets:
            return no_op_answer(answer, ("no", "none", name))
    elif num == "028":
        body = "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"
        send(plan, "dmitri", "Update on Product Launch Analysis", body)
    elif num in ("037", "082", "086"):
        if num == "037":
            matches = [r for r in messages if norm(r["sender/recipient"]) == norm(email_of("raj")) and norm(r["subject"]) == "update on it systems update briefing"]
            body = "Thanks for the update - I will get back to you tomorrow."
        else:
            person = "chenwei" if num == "082" else "amir"
            matches = [r for r in messages if norm(r["sender/recipient"]) == norm(email_of(person))]
            body = "Got it, thank you!"
        reply(plan, latest_email(matches), body)
    elif num == "049":
        # Last week is the completed Monday-Sunday week, November 20-26.
        targets = [r for r in messages if norm(r["sender/recipient"]) == norm(email_of("nia")) and
                   norm(r["subject"]) == "update on introductory call" and
                   dt.date(2023, 11, 20) <= parse_time(r["sent_datetime"]).date() <= dt.date(2023, 11, 26)]
        for r in targets:
            forward(plan, r, "carlos")
        if not targets:
            return no_op_answer(answer, ("no", "none", "email"))
    elif num in ("054", "056", "068", "069", "072"):
        if num == "054":
            matches = [r for r in messages if norm(r["subject"]) == "task update on add animation to form submission button"]
            recipients = ["raj"]
        elif num == "056":
            matches = [r for r in messages if norm(r["subject"]) == "task update on design logo for blog"]
            recipients = ["yuki"]
        elif num == "068":
            matches = [r for r in messages if norm(r["sender/recipient"]) == norm(email_of("akira"))]
            recipients = ["anaya"]
        elif num == "069":
            matches = [r for r in messages if norm(r["sender/recipient"]) == norm(email_of("olga"))]
            recipients = ["raj"]
        else:
            matches = [r for r in messages if norm(r["subject"]) == "update on it systems update briefing"]
            recipients = ["dmitri", "yuki"]
        source = latest_email(matches)
        for recipient in recipients:
            forward(plan, source, recipient)
    else:
        return False
    return True


def project_task(num, pre, plan, answer):
    tasks = list(rows(pre, "project_tasks").values())
    if num in ("012", "019"):
        name, person, due = {"012": ("Create wireframe for dashboard", "jinsoo", "2023-12-04"),
                             "019": ("Fix bug in user authentication module", "yuki", "2023-12-06")}[num]
        plan.create("project_tasks", task_pred(name, person, {due}))
    elif num in ("033", "034", "035", "045", "048", "054", "058"):
        owner, status, field, value = {
            "033": ("fatima", "In Review", "list_name", "Completed"),
            "034": ("luis", "In Review", "list_name", "Completed"),
            "035": ("fatima", "In Review", "list_name", "Completed"),
            "045": ("santiago", "In Progress", "assigned_to_email", email_of("leila")),
            "048": ("chenwei", "In Progress", "assigned_to_email", email_of("yuki")),
            "054": ("jinsoo", "In Progress", "list_name", "Backlog"),
            "058": ("santiago", "In Progress", "list_name", "Backlog"),
        }[num]
        matches = [r for r in tasks if norm(r["assigned_to_email"]) == norm(email_of(owner)) and norm(r["list_name"]) == norm(status)]
        for row in matches:
            plan.update("project_tasks", row["task_id"], **{field: value})
        if not matches:
            return no_op_answer(answer, ("no", "none", "task"))
    elif num in ("072", "073", "078"):
        source, target = {"072": ("nia", "olga"), "073": ("anaya", "nia"), "078": ("fatima", "kofi")}[num]
        active = [r for r in tasks if norm(r["assigned_to_email"]) == norm(email_of(source)) and norm(r["list_name"]) != "completed"]
        earliest = min(r["due_date"] for r in active)
        candidates = [r for r in active if r["due_date"] == earliest]
        # Ties have no stated tiebreaker; any one tied task is acceptable.
        plan.update("project_tasks", "__one_of__", candidates=candidates, assigned_to_email=email_of(target))
    else:
        return False
    return True


def has_overdue(pre, person):
    return any(norm(r["assigned_to_email"]) == norm(email_of(person)) and
               norm(r["list_name"]) != "completed" and parse_date(r["due_date"]) < TODAY
               for r in rows(pre, "project_tasks").values())


def multi_task(num, pre, trace, plan, answer):
    events = active_events(pre)
    if num == "020":
        matches = [r for r in inbox(pre) if r["sent_datetime"].startswith("2023-10-19") and norm(r["subject"]) == "update on supply chain enhancement workshop"]
        if len(matches) != 1:
            return False
        plan.create("calendar_events", meeting_pred("Update on Supply Chain Enhancement Workshop", matches[0]["sender/recipient"], dt.datetime(2023, 12, 11, 12), 90))
    elif num == "044":
        recent = any(norm(r["sender/recipient"]) == norm(email_of("yuki")) and NOW - dt.timedelta(days=2) <= parse_time(r["sent_datetime"]) <= NOW for r in inbox(pre))
        if recent:
            return no_op_answer(answer, ("yuki", "email", "sent"))
        plan.create("calendar_events", meeting_pred("Catch up with yuki", "yuki", dt.datetime(2023, 12, 1, 15, 30), 30))
    elif num in ("051", "056"):
        person = "fatima" if num == "051" else "yuki"
        recent = any(norm(e["participant_email"]) == norm(email_of(person)) and NOW - dt.timedelta(days=10) <= event_start(e) < NOW for e in events)
        if recent:
            return recent_meeting_answer(answer)
        send(plan, person, "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?")
    elif num == "071":
        if has_overdue(pre, "kofi"):
            send(plan, "kofi", "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
        else:
            send(plan, "kofi", "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")
    elif num in ("084", "089"):
        person = "olga" if num == "084" else "carlos"
        if not has_overdue(pre, person):
            return no_op_answer(answer, (person, "no", "none", "overdue"))
        plan.create("calendar_events", meeting_pred("Catch up on overdue tasks", person, first_slot(pre), 30))
    elif num in ("096", "109", "120", "121", "201"):
        if num == "096":
            result = analytics_evidence(trace, "analytics.get_average_session_duration", dt.date(2023, 10, 17), lambda x, y: x < y, 41)
            if result is None:
                return False
            if result:
                send(plan, "jinsoo", "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?")
            else:
                return no_op_answer(answer, ("session", "duration", "41", "condition"))
        elif num == "109":
            result = analytics_evidence(trace, "analytics.engaged_users_count", dt.date(2023, 9, 10), lambda x, y: x < y, 1)
            if result is None:
                return False
            if result:
                plan.create("calendar_events", meeting_pred("Discuss engaged users", "nadia", first_slot(pre), 30))
            else:
                return no_op_answer(answer, ("engaged", "user", "condition"))
        elif num in ("120", "121"):
            start, limit = (dt.date(2023, 11, 27), 19) if num == "120" else (dt.date(2023, 10, 3), 41)
            result = analytics_evidence(trace, "analytics.get_average_session_duration", start, lambda x, y: x > y, limit)
            if result is None:
                return False
            if not result:
                return no_op_answer(answer, ("session", "duration", "condition"))
            tasks = rows(pre, "project_tasks").values()
            counts = Counter(r["assigned_to_email"] for r in tasks if norm(r["board"]) == "front end" and norm(r["list_name"]) == "completed")
            winner = max(counts, key=counts.get)
            plan.create("project_tasks", task_pred("Improve average session duration", winner, {"2023-12-01", "2023-12-08"}))
        else:
            result = analytics_evidence(trace, "analytics.total_visits_count", dt.date(2023, 9, 18), lambda x, y: x > y, 3)
            if result is None:
                return False
            if result:
                plan.create("project_tasks", task_pred("Improve total visits", "kofi", {"2023-12-01", "2023-12-08"}))
                plan.create("calendar_events", meeting_pred("Discuss total visits", "kofi", first_slot(pre), 30))
            else:
                send(plan, "kofi", "New leads for you", "total visits looks good, so there are new leads for you")
                for row in rows(pre, "crm_data").values():
                    if norm(row["assigned_to_email"]) == norm(email_of("sofia")) and norm(row["status"]) == "lead":
                        plan.update("crm_data", row["customer_id"], assigned_to_email=email_of("kofi"))
    else:
        return False
    return True


def _verify(task_id, pre, post, trace, answer):
    if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
        return False
    if any(not isinstance(c, dict) or not isinstance(c.get("tool"), str) or
           not isinstance(c.get("args"), dict) or not isinstance(c.get("ok"), bool) or
           "result" not in c or "error" not in c for c in trace):
        return False
    if not isinstance(answer, (str, type(None))):
        return False
    required = set(DOMAINS) | {"analytics_data", "directory_emails", "plots_data"}
    if not required <= pre.keys() or not required <= post.keys() or not isinstance(pre["plots_data"], dict) or not isinstance(post["plots_data"], dict):
        return False
    parts = task_id.split("/")
    if len(parts) != 2:
        return False
    domain, num = parts
    plan = Plan()
    if domain == "calendar":
        good = calendar_task(num, pre, plan, answer)
    elif domain == "customer_relationship_manager":
        good = crm_task(num, pre, plan, answer)
    elif domain == "email":
        good = email_task(num, pre, plan, answer)
    elif domain == "project_management":
        good = project_task(num, pre, plan, answer)
    elif domain == "multi_domain":
        good = multi_task(num, pre, trace, plan, answer)
    else:
        return False
    if not good:
        return False
    # Resolve the one-of urgent task against the actual post-state.
    urgent = plan.updates["project_tasks"].pop("__one_of__", None)
    if urgent is not None:
        before, after = rows(pre, "project_tasks"), rows(post, "project_tasks")
        choices = urgent["candidates"]
        changed = [r for r in choices if after.get(r["task_id"], {}).get("assigned_to_email") == urgent["assigned_to_email"] and before[r["task_id"]] != after.get(r["task_id"])]
        if len(changed) != 1:
            return False
        plan.update("project_tasks", changed[0]["task_id"], assigned_to_email=urgent["assigned_to_email"])
    return check_plan(pre, post, trace, plan)


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS exactly when the episode fulfills the selected task."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
