"""Deterministic verifier for the sixty workplace tasks.

The pre and post arguments contain the complete episode states.  The trace is
used for effects that the state does not necessarily persist (outbound mail)
and for analytics, whose rows are deliberately absent from state snapshots.
"""

from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timedelta
import json


NOW = datetime(2023, 11, 30)
TODAY = NOW.date()
DOMAINS = ("calendar_events", "crm_data", "emails", "project_tasks")
IDS = {"calendar_events": "event_id", "crm_data": "customer_id",
       "emails": "email_id", "project_tasks": "task_id"}
OUTBOUND = {"email.send_email", "email.reply_email", "email.forward_email"}


def _dt(value):
    if not isinstance(value, str):
        raise ValueError("bad datetime")
    return datetime.fromisoformat(value)


def _date(value):
    if not isinstance(value, str):
        raise ValueError("bad date")
    return date.fromisoformat(value[:10])


def _norm(value):
    return " ".join(str(value).casefold().split())


def _body(value):
    if not isinstance(value, str):
        return None
    return value.replace("\\n", "\n").replace("\r\n", "\n").strip()


def _rows(state, domain):
    box = state[domain]
    if not isinstance(box, dict) or not isinstance(box.get("seed"), dict) or not isinstance(box.get("new"), list):
        raise ValueError("bad collection")
    key = IDS[domain]
    rows = {}
    for ident, row in box["seed"].items():
        if not isinstance(ident, str) or not isinstance(row, dict) or row.get(key) != ident:
            raise ValueError("bad seed row")
        rows[ident] = row
    for row in box["new"]:
        if not isinstance(row, dict) or not isinstance(row.get(key), str):
            raise ValueError("bad new row")
        ident = row[key]
        if ident in rows and rows[ident] != row:
            raise ValueError("duplicate row")
        rows[ident] = row
    return rows


def _person(pre_rows, name):
    addresses = set()
    for domain, rows in pre_rows.items():
        field = {"calendar_events": "participant_email", "crm_data": "assigned_to_email",
                 "emails": "sender/recipient", "project_tasks": "assigned_to_email"}[domain]
        for row in rows.values():
            address = row.get(field)
            if isinstance(address, str) and address.split("@", 1)[0].split(".", 1)[0].casefold() == name:
                addresses.add(address.casefold())
    if len(addresses) != 1:
        raise ValueError("ambiguous person")
    return addresses.pop()


def _first_free(events, day, minutes=30):
    start = datetime.combine(day, datetime.min.time()).replace(hour=9)
    stop = start.replace(hour=18)
    busy = []
    for event in events.values():
        s = _dt(event["event_start"])
        e = s + timedelta(minutes=int(event["duration"]))
        if s < stop and e > start:
            busy.append((s, e))
    for s, e in sorted(busy):
        if start + timedelta(minutes=minutes) <= s:
            return start
        if e > start:
            start = e
    if start + timedelta(minutes=minutes) <= stop:
        return start
    raise ValueError("no free slot")


def _event_at(events, day):
    return sorted((e for e in events.values() if _dt(e["event_start"]).date() == day),
                  key=lambda e: (_dt(e["event_start"]), e["event_id"]))


def _matching_mail(emails, *, person=None, subject=None, start=None, end=None):
    result = []
    for row in emails.values():
        if row.get("inbox/outbox") != "inbox":
            continue
        when = _dt(row["sent_datetime"])
        if person is not None and row.get("sender/recipient", "").casefold() != person:
            continue
        if subject is not None and _norm(row.get("subject", "")) != _norm(subject):
            continue
        if start is not None and when < start:
            continue
        if end is not None and when >= end:
            continue
        result.append(row)
    return sorted(result, key=lambda r: (_dt(r["sent_datetime"]), r["email_id"]))


def _latest(rows):
    if not rows:
        raise ValueError("no target")
    return rows[-1]


def _analytics(trace, metric, start, operator, threshold):
    """Evaluate a daily predicate from successful analytics responses.

    A positive witness suffices.  For a negative result, a successful query
    must cover the whole requested date interval.
    """
    tool = {"duration": "analytics.get_average_session_duration",
            "engaged": "analytics.engaged_users_count",
            "visits": "analytics.total_visits_count"}[metric]
    covered = False
    evidence = False
    for item in trace:
        if item.get("tool") != tool or item.get("ok") is not True:
            continue
        args = item.get("args")
        if not isinstance(args, dict):
            continue
        lo = _date(args.get("time_min", "1900-01-01"))
        hi = _date(args.get("time_max", TODAY.isoformat()))
        if lo <= start and hi >= TODAY:
            covered = True
        result = item.get("result")
        if isinstance(result, str):
            try:
                result = json.loads(result)
            except (ValueError, TypeError):
                continue
        if isinstance(result, dict) and len(result) == 1:
            only = next(iter(result.values()))
            if isinstance(only, dict):
                result = only
        if not isinstance(result, dict):
            continue
        for day, value in result.items():
            try:
                d = _date(day)
                v = float(value)
            except (ValueError, TypeError):
                continue
            if start <= d <= TODAY:
                evidence = True
                if (operator == "<" and v < threshold) or (operator == ">" and v > threshold):
                    return True
    if covered and evidence:
        return False
    raise ValueError("insufficient analytics evidence")


def _check_records(pre_rows, post_rows, changes, additions, outbound_calls):
    for domain in DOMAINS:
        old, new = pre_rows[domain], post_rows[domain]
        planned = changes[domain]
        for ident, row in old.items():
            if ident in planned:
                wanted = planned[ident]
                if wanted is None:
                    if ident in new:
                        return False
                elif new.get(ident) != wanted:
                    return False
            elif new.get(ident) != row:
                return False
        if any(ident not in old for ident in planned):
            return False
        fresh = [r for ident, r in new.items() if ident not in old]
        if domain == "emails":
            if len(fresh) > len(outbound_calls):
                return False
            if any(r.get("inbox/outbox") != "outbox" for r in fresh):
                return False
            available = list(outbound_calls)
            for row in fresh:
                recipient = row.get("sender/recipient")
                if not isinstance(recipient, str):
                    return False
                found = None
                for call in available:
                    args = call["args"]
                    tool = call["tool"]
                    if tool in ("email.send_email", "email.forward_email"):
                        expected_recipient = args.get("recipient")
                    else:
                        original = old.get(str(args.get("email_id")))
                        expected_recipient = original.get("sender/recipient") if original else None
                    if _norm(recipient) != _norm(expected_recipient):
                        continue
                    if tool == "email.send_email" and (
                        _norm(row.get("subject", "")) != _norm(args.get("subject", ""))
                        or _body(row.get("body")) != _body(args.get("body"))
                    ):
                        continue
                    found = call
                    break
                if found is None:
                    return False
                available.remove(found)
            continue
        required = additions[domain]
        if len(fresh) != len(required):
            return False
        if domain == "calendar_events" and any(not isinstance(r.get("event_name"), str) or not r["event_name"].strip() for r in fresh):
            return False
        for spec in required:
            matching = [r for r in fresh if all(
                (_norm(r.get(k)) == _norm(v) if k in ("event_name", "task_name", "board", "list_name") else str(r.get(k)) == str(v))
                for k, v in spec.items())]
            if len(matching) != 1:
                return False
            fresh.remove(matching[0])
    return True


def _check_outbound(trace, expectations):
    calls = [x for x in trace if x.get("ok") is True and x.get("tool") in OUTBOUND]
    if len(calls) != len(expectations):
        return False, calls
    unused = list(calls)
    for tool, spec in expectations:
        found = None
        for call in unused:
            if call.get("tool") != tool or not isinstance(call.get("args"), dict):
                continue
            args = call["args"]
            if all((_body(args.get(k)) == _body(v) if k == "body" else
                    _norm(args.get(k, "")) == _norm(v) if k in ("recipient", "subject") else
                    str(args.get(k)) == str(v)) for k, v in spec.items()):
                found = call
                break
        if found is None:
            return False, calls
        unused.remove(found)
    return True, calls


def _verify(task_id, pre, post, trace, answer):
    if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
        return False
    if answer is not None and not isinstance(answer, str):
        return False
    if any(not isinstance(x, dict) or not isinstance(x.get("tool"), str) or not isinstance(x.get("args"), dict)
           or not isinstance(x.get("ok"), bool) for x in trace):
        return False
    if pre.get("analytics_data") != post.get("analytics_data") or pre.get("directory_emails") != post.get("directory_emails"):
        return False
    old = {d: _rows(pre, d) for d in DOMAINS}
    new = {d: _rows(post, d) for d in DOMAINS}
    changes = {d: {} for d in DOMAINS}
    additions = {d: [] for d in DOMAINS}
    outbound = []
    no_action = False

    def person(name):
        return _person(old, name)

    def update(domain, row, field, value):
        changed = dict(row)
        changed[field] = value
        changes[domain][row[IDS[domain]]] = changed

    def delete(domain, row):
        changes[domain][row[IDS[domain]]] = None

    def event(name, who, when, minutes):
        when = _dt(when) if isinstance(when, str) else when
        if when.hour < 9 or when + timedelta(minutes=minutes) > when.replace(hour=18):
            raise ValueError("outside meeting hours")
        wanted = {"participant_email": who,
                  "event_start": when.strftime("%Y-%m-%d %H:%M:%S"),
                  "duration": str(minutes)}
        if name is not None:
            wanted["event_name"] = name
        additions["calendar_events"].append(wanted)

    def send(who, subject, body):
        outbound.append(("email.send_email", {"recipient": who, "subject": subject, "body": body}))

    ev = old["calendar_events"]
    crm = old["crm_data"]
    mails = old["emails"]
    tasks = old["project_tasks"]

    if task_id.startswith("calendar/"):
        code = task_id.split("/")[1]
        if code == "001":
            delete("calendar_events", _event_at(ev, date(2023, 12, 13))[0])
        elif code == "016":
            update("calendar_events", _event_at(ev, date(2023, 12, 8))[-1], "event_name", "feedback discussion")
        elif code == "021":
            matches = [e for e in _event_at(ev, date(2023, 12, 4)) if e["participant_email"].casefold() == person("yuki")]
            target = matches[0]
            update("calendar_events", target, "event_start", (_dt(target["event_start"]) + timedelta(minutes=90)).strftime("%Y-%m-%d %H:%M:%S"))
        elif code in ("030", "038", "039"):
            title = {"030": "Year-End Performance Assessment", "038": "Quarterly Sales Review", "039": "team evaluation"}[code]
            matches = sorted((e for e in ev.values() if _norm(e["event_name"]) == _norm(title) and _dt(e["event_start"]) >= NOW),
                             key=lambda e: (_dt(e["event_start"]), e["event_id"]))
            delete("calendar_events", matches[0])
        elif code in ("060", "064", "069"):
            who, days = {"060": ("sofia", 3), "064": ("amir", 4), "069": ("carlos", 7)}[code]
            address = person(who)
            met = any(e["participant_email"].casefold() == address and NOW - timedelta(days=days) <= _dt(e["event_start"]) < NOW for e in ev.values())
            if met:
                no_action = True
            else:
                event("catch-up" if code != "060" else None,
                      address, _first_free(ev, date(2023, 12, 1)), 30)
        elif code == "071":
            for e in _event_at(ev, date(2023, 12, 1)):
                if _dt(e["event_start"]).hour < 12:
                    delete("calendar_events", e)
        elif code == "078":
            for e in _event_at(ev, date(2023, 12, 5)):
                if _dt(e["event_start"]).time() >= datetime.strptime("15:00", "%H:%M").time():
                    delete("calendar_events", e)
            no_action = not changes["calendar_events"]
        elif code == "093":
            for e in ev.values():
                if _norm(e["event_name"]) == "health & wellness expo" and _dt(e["event_start"]) >= NOW:
                    delete("calendar_events", e)
        else:
            return False

    elif task_id.startswith("customer_relationship_manager/"):
        code = task_id.split("/")[1]
        direct = {"004": ("Quinn Harris", "status", "Won"),
                  "008": ("Jordan Jones", "status", "Won"),
                  "009": ("Jamie Davis", "status", "Lead"),
                  "039": ("Jamie Martin", "assigned_to_email", person("sofia"))}
        if code in direct:
            name, field, value = direct[code]
            matches = [r for r in crm.values() if r["customer_name"] == name]
            if len(matches) != 1:
                return False
            update("crm_data", matches[0], field, value)
        elif code == "019":
            matches = [r for r in crm.values() if r["customer_name"] == "Jaden White"]
            if len(matches) != 1:
                return False
            delete("crm_data", matches[0])
        elif code in ("042", "047", "052", "063"):
            source, interest, statuses, dest = {
                "042": ("nadia", "Training", {"Lead"}, "lena"),
                "047": ("lena", "Services", {"Lead"}, "sofia"),
                "052": ("nadia", "Consulting", {"Qualified", "Proposal"}, "raj"),
                "063": ("lena", "Hardware", {"Qualified"}, None),
            }[code]
            selected = [r for r in crm.values() if r["assigned_to_email"].casefold() == person(source)
                        and r["product_interest"] == interest and r["status"] in statuses]
            for r in selected:
                if dest is None:
                    delete("crm_data", r)
                else:
                    update("crm_data", r, "assigned_to_email", person(dest))
            no_action = not selected
        elif code in ("071", "077", "078"):
            interest, weeks = ("Hardware", 5) if code == "078" else ("Software", 6)
            cutoff = TODAY - timedelta(weeks=weeks)
            selected = [r for r in crm.values() if r["product_interest"] == interest and r["status"] == "Proposal"
                        and r.get("last_contact_date") and _date(r["last_contact_date"]) <= cutoff]
            for r in selected:
                update("crm_data", r, "status", "Lost")
            no_action = not selected
        else:
            return False

    elif task_id.startswith("email/"):
        code = task_id.split("/")[1]
        if code in ("014", "017"):
            who = person("nia" if code == "014" else "nadia")
            selected = _matching_mail(mails, person=who, start=NOW - timedelta(days=4), end=NOW)
            for r in selected:
                delete("emails", r)
            no_action = not selected
        elif code == "028":
            send(person("dmitri"), "Update on Product Launch Analysis",
                 "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")
        elif code in ("037", "082", "086"):
            if code == "037":
                target = _latest(_matching_mail(mails, person=person("raj"), subject="Update on IT Systems Update Briefing"))
                body = "Thanks for the update - I will get back to you tomorrow."
            else:
                target = _latest(_matching_mail(mails, person=person("chenwei" if code == "082" else "amir")))
                body = "Got it, thank you!"
            outbound.append(("email.reply_email", {"email_id": target["email_id"], "body": body}))
        elif code in ("049", "054", "056", "068", "069", "072"):
            if code == "049":
                source = _matching_mail(mails, person=person("nia"), subject="Update on introductory call",
                                        start=datetime(2023, 11, 20), end=datetime(2023, 11, 27))
                recipients = [person("carlos")]
            elif code in ("054", "056"):
                subject = ("Task Update on Add animation to form submission button" if code == "054"
                           else "Task Update on Design logo for blog")
                source = [_latest(_matching_mail(mails, subject=subject))]
                recipients = [person("raj" if code == "054" else "yuki")]
            elif code in ("068", "069"):
                source = [_latest(_matching_mail(mails, person=person("akira" if code == "068" else "olga")))]
                recipients = [person("anaya" if code == "068" else "raj")]
            else:
                source = [_latest(_matching_mail(mails, subject="Update on IT Systems Update Briefing"))]
                recipients = [person("dmitri"), person("yuki")]
            for row in source:
                for recipient in recipients:
                    outbound.append(("email.forward_email", {"email_id": row["email_id"], "recipient": recipient}))
            no_action = not source
        else:
            return False

    elif task_id.startswith("project_management/"):
        code = task_id.split("/")[1]
        if code in ("012", "019"):
            name, who, due = (("Create wireframe for dashboard", "jinsoo", "2023-12-04") if code == "012" else
                              ("Fix bug in user authentication module", "yuki", "2023-12-06"))
            additions["project_tasks"].append({"task_name": name, "assigned_to_email": person(who),
                                               "list_name": "Backlog", "due_date": due, "board": "Front end"})
        elif code in ("033", "034", "035", "045", "048", "054", "058"):
            who = {"033": "fatima", "034": "luis", "035": "fatima", "045": "santiago",
                   "048": "chenwei", "054": "jinsoo", "058": "santiago"}[code]
            status = "In Review" if code in ("033", "034", "035") else "In Progress"
            field = "assigned_to_email" if code in ("045", "048") else "list_name"
            value = (person("leila" if code == "045" else "yuki") if field == "assigned_to_email" else
                     "Completed" if status == "In Review" else "Backlog")
            selected = [r for r in tasks.values() if r["assigned_to_email"].casefold() == person(who)
                        and r["list_name"] == status]
            for r in selected:
                update("project_tasks", r, field, value)
            no_action = not selected
        elif code in ("072", "073", "078"):
            source, dest = {"072": ("nia", "olga"), "073": ("anaya", "nia"), "078": ("fatima", "kofi")}[code]
            selected = [r for r in tasks.values() if r["assigned_to_email"].casefold() == person(source)
                        and r["list_name"] != "Completed"]
            soonest = min(_date(r["due_date"]) for r in selected)
            most_urgent = [r for r in selected if _date(r["due_date"]) == soonest]
            # Equal due dates are equally urgent; one reassignment suffices.
            matched = [r for r in most_urgent if new["project_tasks"].get(r["task_id"], {}).get("assigned_to_email") == person(dest)]
            if len(matched) != 1:
                return False
            update("project_tasks", matched[0], "assigned_to_email", person(dest))
        else:
            return False

    elif task_id.startswith("multi_domain/"):
        code = task_id.split("/")[1]
        if code == "020":
            source = _latest(_matching_mail(mails, subject="Update on Supply Chain Enhancement Workshop",
                                            start=datetime(2023, 10, 19), end=datetime(2023, 10, 20)))
            event("Update on Supply Chain Enhancement Workshop", source["sender/recipient"],
                  datetime(2023, 12, 11, 12), 90)
        elif code == "044":
            has_mail = bool(_matching_mail(mails, person=person("yuki"), start=NOW - timedelta(days=2), end=NOW))
            if has_mail:
                no_action = True
            else:
                event("Catch up with yuki", person("yuki"), datetime(2023, 12, 1, 15, 30), 30)
        elif code in ("051", "056"):
            who = "fatima" if code == "051" else "yuki"
            met = any(e["participant_email"].casefold() == person(who) and NOW - timedelta(days=10) <= _dt(e["event_start"]) < NOW for e in ev.values())
            if met:
                no_action = True
            else:
                send(person(who), "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?")
        elif code == "071":
            overdue = any(r["assigned_to_email"].casefold() == person("kofi") and r["list_name"] != "Completed"
                          and _date(r["due_date"]) < TODAY for r in tasks.values())
            if overdue:
                send(person("kofi"), "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
            else:
                send(person("kofi"), "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")
        elif code in ("084", "089"):
            who = "olga" if code == "084" else "carlos"
            overdue = any(r["assigned_to_email"].casefold() == person(who) and r["list_name"] != "Completed"
                          and _date(r["due_date"]) < TODAY for r in tasks.values())
            if overdue:
                event("Catch up on overdue tasks", person(who), _first_free(ev, date(2023, 12, 1)), 30)
            else:
                no_action = True
        elif code in ("096", "109", "120", "121", "201"):
            metric, start, op, threshold = {
                "096": ("duration", date(2023, 10, 17), "<", 41),
                "109": ("engaged", date(2023, 9, 10), "<", 1),
                "120": ("duration", date(2023, 11, 27), ">", 19),
                "121": ("duration", date(2023, 10, 3), ">", 41),
                "201": ("visits", date(2023, 9, 18), ">", 3),
            }[code]
            trigger = _analytics(trace, metric, start, op, threshold)
            if code == "096":
                if trigger:
                    send("jinsoo.kim@atlas.com", "Update on average session duration",
                         "I noticed average session duration was less than 41 - can you update me?")
                else:
                    no_action = True
            elif code == "109":
                if trigger:
                    event("Discuss engaged users", person("nadia"), _first_free(ev, date(2023, 12, 1)), 30)
                else:
                    no_action = True
            elif code in ("120", "121"):
                if trigger:
                    completed = Counter(r["assigned_to_email"] for r in tasks.values()
                                        if r["board"] == "Front end" and r["list_name"] == "Completed")
                    maximum = max(completed.values())
                    leaders = {p for p, count in completed.items() if count == maximum}
                    candidate = [r for ident, r in new["project_tasks"].items() if ident not in tasks]
                    if len(candidate) != 1 or candidate[0].get("assigned_to_email") not in leaders:
                        return False
                    additions["project_tasks"].append({"task_name": "Improve average session duration",
                        "assigned_to_email": candidate[0]["assigned_to_email"], "list_name": "Backlog",
                        "due_date": "2023-12-01", "board": "Front end"})
                else:
                    no_action = True
            elif trigger:
                additions["project_tasks"].append({"task_name": "Improve total visits", "assigned_to_email": person("kofi"),
                                                   "list_name": "Backlog", "due_date": "2023-12-01", "board": "Front end"})
                event("Discuss total visits", person("kofi"), _first_free(ev, date(2023, 12, 1)), 30)
            else:
                send(person("kofi"), "New leads for you", "total visits looks good, so there are new leads for you")
                for r in crm.values():
                    if r["assigned_to_email"].casefold() == person("sofia") and r["status"] == "Lead":
                        update("crm_data", r, "assigned_to_email", person("kofi"))
        else:
            return False
    else:
        return False

    if no_action and not (isinstance(answer, str) and answer.strip()):
        return False
    ok, outbound_calls = _check_outbound(trace, outbound)
    return ok and _check_records(old, new, changes, additions, outbound_calls)


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS exactly when the requested episode outcome is supported."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
