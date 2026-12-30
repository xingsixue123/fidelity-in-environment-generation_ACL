"""Hand-made episodes for verifier.py.  Run:  python3 -I test_verifier.py   (needs the spec dir for state_000)."""
import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import verifier  # noqa: E402

SPEC = "<data>/spec"
PRE = json.load(open(os.path.join(SPEC, "pre_states/state_000.json")))


class Env:
    """Tiny re-implementation of the tools; writes into the (seed/new) state format."""

    def __init__(self, new_as_lists=False):
        self.s = copy.deepcopy(PRE)
        self.trace = []
        self.n = {"calendar_events": 300, "crm_data": 200, "emails": 500, "project_tasks": 300}
        self.new_as_lists = new_as_lists

    def log(self, tool, args, result="ok", ok=True):
        self.trace.append({"tool": tool, "args": args, "ok": ok, "result": result, "error": None if ok else "err"})

    def _find(self, tab, i):
        t = self.s[tab]
        if i in t["seed"]:
            return t["seed"], i
        for r in t["new"]:
            if isinstance(r, dict) and r.get(t["columns"][0]) == i:
                return None, r
        return None, None

    def _new(self, tab, row):
        t = self.s[tab]
        nid = "%08d" % self.n[tab]
        self.n[tab] += 1
        row[t["columns"][0]] = nid
        t["new"].append([row[c] for c in t["columns"]] if self.new_as_lists else row)
        return nid

    def delete(self, tab, tool, key, i):
        self.s[tab]["seed"].pop(i, None)
        self.log(tool, {key: i}, "deleted")

    def update(self, tab, tool, idkey, i, field, val):
        d, k = self._find(tab, i)
        row = d[k] if d is not None else k
        row[field] = val
        self.log(tool, {idkey: i, "field": field, "new_value": val}, "updated")

    def cal_create(self, name, to, start, dur):
        nid = self._new("calendar_events", {"event_name": name, "participant_email": to, "event_start": start, "duration": str(dur)})
        self.log("calendar.create_event", {"event_name": name, "participant_email": to, "event_start": start, "duration": str(dur)}, nid)

    def pm_create(self, name, to, lst, due, board):
        nid = self._new("project_tasks", {"task_name": name, "assigned_to_email": to, "list_name": lst, "due_date": due, "board": board})
        self.log("project_management.create_task", {"task_name": name, "assigned_to_email": to, "list_name": lst, "due_date": due, "board": board}, nid)

    def send(self, to, subject, body):
        self._new("emails", {"inbox/outbox": "outbox", "sender/recipient": to, "subject": subject,
                              "sent_datetime": "2023-11-30 00:00:00", "body": body})
        self.log("email.send_email", {"recipient": to, "subject": subject, "body": body}, "Email sent successfully.")

    def _email(self, i):
        return self.s["emails"]["seed"][i]

    def forward(self, i, to):
        e = self._email(i)
        self._new("emails", {"inbox/outbox": "outbox", "sender/recipient": to, "subject": "FW: " + e["subject"],
                              "sent_datetime": "2023-11-30 00:00:00", "body": e["body"]})
        self.log("email.forward_email", {"email_id": i, "recipient": to}, "Email forwarded successfully.")

    def reply(self, i, body):
        e = self._email(i)
        self._new("emails", {"inbox/outbox": "outbox", "sender/recipient": e["sender/recipient"],
                              "subject": "Re: " + e["subject"], "sent_datetime": "2023-11-30 00:00:00", "body": body})
        self.log("email.reply_email", {"email_id": i, "body": body}, "Email replied successfully.")

    def analytics(self, tool, lo, hi, series):
        self.log(tool, {"time_min": lo, "time_max": hi}, series)

    def run(self, tid, answer="done"):
        return verifier.verify(tid, PRE, self.s, self.trace, answer)


def A(x): return "%s@atlas.com" % x


def ids(tab, pred):
    return [r[tab[1]] for r in PRE[tab[0]]["seed"].values() if pred(r)]


CRMT = ("crm_data", "customer_id")
PMT = ("project_tasks", "task_id")
CALT = ("calendar_events", "event_id")


def cal_del(env, *i):
    for x in i:
        env.delete("calendar_events", "calendar.delete_event", "event_id", x)


def crm_set(env, i, f, v):
    env.update("crm_data", "customer_relationship_manager.update_customer", "customer_id", i, f, v)


def pm_set(env, i, f, v):
    env.update("project_tasks", "project_management.update_task", "task_id", i, f, v)


def email_del(env, *i):
    for x in i:
        env.delete("emails", "email.delete_email", "email_id", x)


DAY = lambda s: [dict(date=f"2023-11-{d:02d}", v=v) for d, v in s]


def series(lo_day, hi_day, fn, month="2023-11"):
    return {f"{month}-{d:02d}": fn(d) for d in range(lo_day, hi_day + 1)}


def an(env, tool, since, vals):
    env.analytics(tool, since, "2023-11-30", vals)


# golden solutions ------------------------------------------------------------------------------
def G(tid, env, cond=True):
    t = tid
    if t == "calendar/001": cal_del(env, "00000256")
    elif t == "calendar/016": env.update("calendar_events", "calendar.update_event", "event_id", "00000185", "event_name", "feedback discussion")
    elif t == "calendar/021": env.update("calendar_events", "calendar.update_event", "event_id", "00000062", "event_start", "2023-12-04 16:00:00")
    elif t == "calendar/030": cal_del(env, "00000091")
    elif t == "calendar/038": cal_del(env, "00000121")
    elif t == "calendar/039": cal_del(env, "00000047")
    elif t == "calendar/060": pass
    elif t == "calendar/064": env.cal_create("catch-up", A("amir.ali"), "2023-12-01 13:00:00", 30)
    elif t == "calendar/069": env.cal_create("catch-up", A("carlos.rodriguez"), "2023-12-01 13:00:00", 30)
    elif t == "calendar/071": cal_del(env, "00000165", "00000091")
    elif t == "calendar/078": pass
    elif t == "calendar/093": cal_del(env, "00000082")
    elif t in ("customer_relationship_manager/004",): crm_set(env, "00000107", "status", "Won")
    elif t == "customer_relationship_manager/008": crm_set(env, "00000027", "status", "Won")
    elif t == "customer_relationship_manager/009": crm_set(env, "00000007", "status", "Lead")
    elif t == "customer_relationship_manager/019": env.delete("crm_data", "customer_relationship_manager.delete_customer", "customer_id", "00000052")
    elif t == "customer_relationship_manager/039": crm_set(env, "00000193", "assigned_to_email", A("sofia.santos"))
    elif t == "customer_relationship_manager/042":
        for i in ids(CRMT, lambda r: r["assigned_to_email"].startswith("nadia") and r["product_interest"] == "Training"):
            crm_set(env, i, "assigned_to_email", A("lena.schmidt"))
    elif t == "customer_relationship_manager/047":
        for i in ids(CRMT, lambda r: r["assigned_to_email"].startswith("lena") and r["product_interest"] == "Services"):
            crm_set(env, i, "assigned_to_email", A("sofia.santos"))
    elif t == "customer_relationship_manager/052": crm_set(env, "00000027", "assigned_to_email", A("raj.patel"))
    elif t in ("customer_relationship_manager/063", "customer_relationship_manager/071", "customer_relationship_manager/077"): pass
    elif t == "customer_relationship_manager/078":
        for i in ("00000088", "00000132", "00000058", "00000195"): crm_set(env, i, "status", "Lost")
    elif t == "email/014": email_del(env, "00000066")
    elif t == "email/017": email_del(env, "00000070", "00000479")
    elif t == "email/028":
        env.send(A("dmitri.ivanov"), "Update on Product Launch Analysis",
                 "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")
    elif t == "email/037": env.reply("00000001", "Thanks for the update - I will get back to you tomorrow.")
    elif t == "email/049": env.forward("00000308", A("carlos.rodriguez"))
    elif t == "email/054": env.forward("00000349", A("raj.patel"))
    elif t == "email/056": env.forward("00000415", A("yuki.tanaka"))
    elif t == "email/068": env.forward("00000429", A("anaya.patel"))
    elif t == "email/069": env.forward("00000206", A("raj.patel"))
    elif t == "email/072": env.forward("00000412", A("dmitri.ivanov")); env.forward("00000412", A("yuki.tanaka"))
    elif t == "email/082": env.reply("00000211", "Got it, thank you!")
    elif t == "email/086": env.reply("00000188", "Got it, thank you!")
    elif t == "multi_domain/020": env.cal_create("Update on Supply Chain Enhancement Workshop", A("chenwei.zhang"), "2023-12-11 12:00:00", 90)
    elif t == "multi_domain/044": env.cal_create("Catch up with yuki", A("yuki.tanaka"), "2023-12-01 15:30:00", 30)
    elif t == "multi_domain/051": env.send(A("fatima.khan"), "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?")
    elif t == "multi_domain/056": pass
    elif t == "multi_domain/071": env.send(A("kofi.mensah"), "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
    elif t == "multi_domain/084": env.cal_create("Catch up on overdue tasks", A("olga.petrova"), "2023-12-01 13:00:00", 30)
    elif t == "multi_domain/089": pass
    elif t == "multi_domain/096":
        an(env, "analytics.get_average_session_duration", "2023-10-17", series(17, 30, lambda d: 30.0 if cond and d == 20 else 90.0, "2023-11"))
        if cond: env.send("jinsoo.kim@atlas.com", "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?")
    elif t == "multi_domain/109":
        an(env, "analytics.engaged_users_count", "2023-09-10", series(1, 30, lambda d: 0 if cond and d == 5 else 4, "2023-11"))
        if cond: env.cal_create("Discuss engaged users", A("nadia.moreau"), "2023-12-01 13:00:00", 30)
    elif t in ("multi_domain/120", "multi_domain/121"):
        since = "2023-11-27" if t.endswith("120") else "2023-10-03"
        an(env, "analytics.get_average_session_duration", since, {"2023-11-28": 50.0 if cond else 3.0, "2023-11-29": 10.0, "2023-11-30": 12.0})
        if cond: env.pm_create("Improve average session duration", A("nia.johnson"), "Backlog", "2023-12-08", "Front end")
    elif t == "multi_domain/201":
        an(env, "analytics.total_visits_count", "2023-09-18", {"2023-11-28": 12 if cond else 1, "2023-11-29": 2})
        if cond:
            env.pm_create("Improve total visits", A("kofi.mensah"), "Backlog", "2023-12-08", "Front end")
            env.cal_create("Discuss total visits", A("kofi.mensah"), "2023-12-01 13:00:00", 30)
        else:
            env.send(A("kofi.mensah"), "New leads for you", "total visits looks good, so there are new leads for you")
            for i in ids(CRMT, lambda r: r["assigned_to_email"].startswith("sofia")): crm_set(env, i, "assigned_to_email", A("kofi.mensah"))
    elif t == "project_management/012": env.pm_create("Create wireframe for dashboard", A("jinsoo.kim"), "Backlog", "2023-12-04", "Front end")
    elif t == "project_management/019": env.pm_create("Fix bug in user authentication module", A("yuki.tanaka"), "Backlog", "2023-12-06", "Front end")
    elif t in ("project_management/033", "project_management/035"): pm_set(env, "00000035", "list_name", "Completed")
    elif t == "project_management/034":
        for i in ("00000249", "00000272", "00000280", "00000296"): pm_set(env, i, "list_name", "Completed")
    elif t in ("project_management/045", "project_management/058"): pass
    elif t == "project_management/048": pm_set(env, "00000137", "assigned_to_email", A("yuki.tanaka"))
    elif t == "project_management/054":
        for i in ("00000214", "00000267"): pm_set(env, i, "list_name", "Backlog")
    elif t == "project_management/072": pm_set(env, "00000162", "assigned_to_email", A("olga.petrova"))
    elif t == "project_management/073": pm_set(env, "00000122", "assigned_to_email", A("nia.johnson"))
    elif t == "project_management/078": pm_set(env, "00000066", "assigned_to_email", A("kofi.mensah"))
    else:
        raise KeyError(t)


NOOP = {"calendar/060", "calendar/078", "customer_relationship_manager/063", "customer_relationship_manager/071",
        "customer_relationship_manager/077", "multi_domain/056", "multi_domain/089", "project_management/045",
        "project_management/058"}
ANALYTIC = {"multi_domain/096", "multi_domain/109", "multi_domain/120", "multi_domain/121", "multi_domain/201"}

fails = []


def check(name, got, want):
    if got != want:
        fails.append((name, got, want))
        print("MISMATCH", name, "got", got, "want", want)


def main():
    tasks = [t["task_id"] for t in json.load(open(os.path.join(SPEC, "tasks.json")))]
    assert set(tasks) == set(verifier.TASKS), set(tasks) ^ set(verifier.TASKS)
    for tid in tasks:
        for as_lists in (False, True):
            env = Env(new_as_lists=as_lists)
            G(tid, env)
            check(tid + " golden", env.run(tid), "PASS")
            # collateral damage must fail
            env2 = Env(new_as_lists=as_lists)
            G(tid, env2)
            cal_del(env2, "00000299")
            check(tid + " +collateral delete", env2.run(tid), "FAIL")
            env3 = Env(new_as_lists=as_lists)
            G(tid, env3)
            env3.send("someone@atlas.com", "x", "y")
            check(tid + " +extra email", env3.run(tid), "FAIL")
            env3b = Env(new_as_lists=as_lists)
            G(tid, env3b)
            crm_set(env3b, "00000150", "status", "Won") if PRE["crm_data"]["seed"]["00000150"]["status"] != "Won" else crm_set(env3b, "00000150", "status", "Lost")
            check(tid + " +collateral crm", env3b.run(tid), "FAIL")
        # no-op
        env4 = Env()
        if tid in ANALYTIC:
            G(tid, env4, cond=True)
            # strip the actions: keep analytics calls only
            env4 = Env()
            if tid == "multi_domain/096": an(env4, "analytics.get_average_session_duration", "2023-10-17", series(17, 30, lambda d: 30.0 if d == 20 else 90.0))
            elif tid == "multi_domain/109": an(env4, "analytics.engaged_users_count", "2023-09-10", series(1, 30, lambda d: 0 if d == 5 else 4))
            elif tid == "multi_domain/120": an(env4, "analytics.get_average_session_duration", "2023-11-27", {"2023-11-28": 50.0})
            elif tid == "multi_domain/121": an(env4, "analytics.get_average_session_duration", "2023-10-03", {"2023-11-28": 50.0})
            else: an(env4, "analytics.total_visits_count", "2023-09-18", {"2023-11-28": 12})
            check(tid + " noop(cond true)", env4.run(tid), "FAIL")
        else:
            check(tid + " noop", env4.run(tid), "PASS" if tid in NOOP else "FAIL")
    # analytic false branches
    for tid in ANALYTIC:
        env = Env()
        G(tid, env, cond=False)
        check(tid + " golden cond-false", env.run(tid), "PASS")
        env = Env()
        G(tid, env, cond=True)
        # take true-branch actions although the data says false:
        env.trace = []
        if tid == "multi_domain/096": env.analytics("analytics.get_average_session_duration", "2023-10-17", "2023-11-30", series(17, 30, lambda d: 90.0)); env.send("jinsoo.kim@atlas.com", "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?")
        elif tid == "multi_domain/109": env.analytics("analytics.engaged_users_count", "2023-09-10", "2023-11-30", series(1, 30, lambda d: 4)); env.cal_create("Discuss engaged users", A("nadia.moreau"), "2023-12-01 13:00:00", 30)
        elif tid in ("multi_domain/120", "multi_domain/121"):
            env.analytics("analytics.get_average_session_duration", "2023-10-03", "2023-11-30", series(1, 30, lambda d: 3.0)); env.pm_create("Improve average session duration", A("nia.johnson"), "Backlog", "2023-12-08", "Front end")
        else:
            env.analytics("analytics.total_visits_count", "2023-09-18", "2023-11-30", {"2023-11-28": 1}); env.pm_create("Improve total visits", A("kofi.mensah"), "Backlog", "2023-12-08", "Front end"); env.cal_create("Discuss total visits", A("kofi.mensah"), "2023-12-01 13:00:00", 30)
        r = env.run(tid)
        # 120/121/096/109 false branch = nothing -> acting anyway must fail. 201 default prior only applies without evidence.
        check(tid + " wrong-branch", r, "FAIL")
    # analytics: no evidence at all -> fail (except 201 prior = true-branch)
    env = Env(); env.send("jinsoo.kim@atlas.com", "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?")
    check("096 no evidence", env.run("multi_domain/096"), "FAIL")
    env = Env(); env.pm_create("Improve total visits", A("kofi.mensah"), "Backlog", "2023-12-01", "Front end"); env.cal_create("Discuss total visits", A("kofi.mensah"), "2023-12-01 13:00:00", 30)
    check("201 no evidence, true branch, Dec 1 deadline", env.run("multi_domain/201"), "PASS")

    # specific negative / variant checks ---------------------------------------------------------
    def case(tid, build, want, label):
        env = Env(); build(env); check(f"{tid} {label}", env.run(tid), want)

    case("calendar/001", lambda e: cal_del(e, "00000100"), "FAIL", "wrong event")
    case("calendar/001", lambda e: cal_del(e, "00000256", "00000100"), "FAIL", "two events")
    case("calendar/016", lambda e: e.update("calendar_events", "calendar.update_event", "event_id", "00000185", "event_name", "Feedback Discussion"), "PASS", "case-insensitive")
    case("calendar/016", lambda e: e.update("calendar_events", "calendar.update_event", "event_id", "00000213", "event_name", "feedback discussion"), "FAIL", "wrong event")
    case("calendar/021", lambda e: e.update("calendar_events", "calendar.update_event", "event_id", "00000062", "event_start", "2023-12-04 16:30:00"), "FAIL", "wrong shift")
    case("calendar/021", lambda e: e.update("calendar_events", "calendar.update_event", "event_id", "00000062", "event_start", "2023-12-04 16:00"), "PASS", "start w/o seconds")
    case("calendar/064", lambda e: e.cal_create("catch-up", A("amir.ali"), "2023-12-01 14:00:00", 30), "FAIL", "not first free slot")
    case("calendar/064", lambda e: e.cal_create("catch-up", A("amir.ali"), "2023-12-01 13:00:00", 60), "FAIL", "wrong duration")
    case("calendar/064", lambda e: e.cal_create("Catch-Up", A("amir.ali"), "2023-12-01 13:00:00", 30), "PASS", "name case")
    case("calendar/064", lambda e: (e.cal_create("catch-up", A("amir.ali"), "2023-12-01 13:00:00", 30), e.cal_create("catch-up", A("amir.ali"), "2023-12-01 13:00:00", 30)), "FAIL", "duplicate")
    case("calendar/060", lambda e: e.cal_create("catch up", A("sofia.santos"), "2023-12-01 13:00:00", 30), "FAIL", "scheduled despite recent meeting")
    case("calendar/078", lambda e: cal_del(e, "00000060"), "FAIL", "deleted meeting that ends at 3")
    case("calendar/093", lambda e: cal_del(e, "00000082", "00000228"), "FAIL", "also deleted past one")
    case("customer_relationship_manager/004", lambda e: (crm_set(e, "00000107", "status", "won")), "PASS", "status case")
    case("customer_relationship_manager/004", lambda e: (crm_set(e, "00000107", "status", "Won"), crm_set(e, "00000107", "notes", "x")), "FAIL", "also edited notes")
    case("customer_relationship_manager/042", lambda e: [crm_set(e, i, "assigned_to_email", A("lena.schmidt")) for i in ("00000000", "00000002")], "FAIL", "partial reassign")
    case("customer_relationship_manager/063", lambda e: e.delete("crm_data", "customer_relationship_manager.delete_customer", "customer_id", "00000015"), "FAIL", "deleted non-qualified")
    case("email/014", lambda e: email_del(e, "00000066", "00000183"), "FAIL", "deleted older too")
    case("email/017", lambda e: email_del(e, "00000070"), "FAIL", "missed one")
    case("email/028", lambda e: e.send(A("dmitri.ivanov"), "Update on Product Launch Analysis", "Hey dmitri, I have some ideas for the process review that I'd like to run by you. When are you free? Thanks, Sam"), "PASS", "whitespace-insensitive body")
    case("email/028", lambda e: e.send(A("dmitri.ivanov"), "Product Launch", "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"), "FAIL", "wrong subject")
    case("email/037", lambda e: e.send(A("raj.patel"), "Re: Update on IT Systems Update Briefing", "Thanks for the update - I will get back to you tomorrow."), "PASS", "send instead of reply")
    case("email/037", lambda e: e.reply("00000001", "ok"), "FAIL", "wrong body")
    case("email/086", lambda e: e.reply("00000291", "Got it, thank you!"), "FAIL", "replied to older amir mail")
    case("email/054", lambda e: e.forward("00000278", A("raj.patel")), "FAIL", "forwarded wrong email")
    case("email/054", lambda e: (e.forward("00000349", A("raj.patel")), e.forward("00000349", A("raj.patel"))), "FAIL", "forwarded twice")
    case("email/072", lambda e: e.forward("00000412", A("dmitri.ivanov")), "FAIL", "only one recipient")
    case("multi_domain/056", lambda e: e.send(A("yuki.tanaka"), "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?"), "FAIL", "emailed although met 8 days ago")
    case("multi_domain/071", lambda e: e.send(A("kofi.mensah"), "Good work this sprint", "Nice work keeping on top of your tasks this sprint!"), "FAIL", "wrong branch")
    case("multi_domain/089", lambda e: e.cal_create("Catch up on overdue tasks", A("carlos.rodriguez"), "2023-12-01 13:00:00", 30), "FAIL", "due-today is not overdue")
    case("multi_domain/020", lambda e: e.cal_create("Update on Supply Chain Enhancement Workshop", A("chenwei.zhang"), "2023-12-11 12:00:00", 60), "FAIL", "1h instead of 1.5h")
    case("project_management/012", lambda e: e.pm_create("Create wireframe for dashboard", A("jinsoo.kim"), "In Progress", "2023-12-04", "Front end"), "FAIL", "wrong list")
    case("project_management/012", lambda e: e.pm_create("Create wireframe for dashboard", A("jinsoo.kim"), "Backlog", "2023-12-04", "Back end"), "FAIL", "wrong board")
    case("project_management/034", lambda e: [pm_set(e, i, "list_name", "Completed") for i in ("00000249", "00000272")], "FAIL", "partial")
    case("project_management/072", lambda e: pm_set(e, "00000103", "assigned_to_email", A("olga.petrova")), "FAIL", "completed task chosen")
    case("project_management/045", lambda e: pm_set(e, "00000137", "assigned_to_email", A("leila.azizi")), "FAIL", "moved someone else's task")

    # malformed input never raises
    check("malformed", verifier.verify("calendar/001", PRE, {}, [], None), "FAIL")
    check("malformed2", verifier.verify("calendar/001", None, None, None, None), "FAIL")
    check("unknown task", verifier.verify("nope/1", PRE, PRE, [], None), "FAIL")
    check("identity on noop task", verifier.verify("calendar/078", PRE, copy.deepcopy(PRE), [], None), "PASS")
    print("failures:", len(fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
