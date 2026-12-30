"""Self-tests for verifier.py using a tiny simulator of the environment.

Run:  python3 -I test_verifier.py [path/to/state_000.json]
The pre-state is read from the spec directory if no path is given.
"""
import copy
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import verifier as V  # noqa: E402

SPEC = "<data>/spec"
PRE_PATH = sys.argv[1] if len(sys.argv) > 1 else SPEC + "pre_states/state_000.json"
PRE = json.load(open(PRE_PATH))
TASKS = json.load(open(SPEC + "tasks.json"))


# ---------------------------------------------------------------- simulator
class Sim:
    def __init__(self, pre):
        self.s = copy.deepcopy(pre)
        self.trace = []

    def _tbl(self, key):
        return self.s[key]

    def _find(self, key, rid):
        t = self.s[key]
        for part in ("seed", "new"):
            if part == "seed" and rid in t["seed"]:
                return t["seed"][rid]
            if part == "new":
                for r in t["new"]:
                    if r.get(V._ID_COL[key]) == rid:
                        return r
        return None

    def _remove(self, key, rid):
        t = self.s[key]
        if rid in t["seed"]:
            del t["seed"][rid]
            return True
        for r in list(t["new"]):
            if r.get(V._ID_COL[key]) == rid:
                t["new"].remove(r)
                return True
        return False

    def _next_id(self, key):
        ids = [int(k) for k in self.s[key]["seed"]] + [int(r[V._ID_COL[key]]) for r in self.s[key]["new"]]
        return "%08d" % (max(ids) + 1)

    def call(self, tool, **args):
        ok, res, err = True, None, None
        try:
            res = self._do(tool, args)
        except Exception as ex:  # noqa
            ok, err = False, str(ex)
        self.trace.append({"tool": tool, "args": args, "ok": ok, "result": res, "error": err})
        return self

    def _do(self, tool, a):
        if tool == "calendar.create_event":
            rid = self._next_id("calendar_events")
            self.s["calendar_events"]["new"].append({
                "event_id": rid, "event_name": a["event_name"], "participant_email": a["participant_email"],
                "event_start": a["event_start"], "duration": str(a["duration"])})
            return rid
        if tool == "calendar.delete_event":
            if not self._remove("calendar_events", a["event_id"]):
                raise ValueError("Event not found.")
            return "Event deleted successfully."
        if tool == "calendar.update_event":
            r = self._find("calendar_events", a["event_id"])
            if r is None:
                raise ValueError("Event not found.")
            r[a["field"]] = a["new_value"]
            return "Event updated successfully."
        if tool == "calendar.search_events":
            return []
        if tool == "customer_relationship_manager.update_customer":
            r = self._find("crm_data", a["customer_id"])
            if r is None:
                raise ValueError("Customer not found.")
            r[a["field"]] = a["new_value"]
            return "Customer updated successfully."
        if tool == "customer_relationship_manager.delete_customer":
            if not self._remove("crm_data", a["customer_id"]):
                raise ValueError("Customer not found.")
            return "Customer deleted successfully."
        if tool == "customer_relationship_manager.search_customers":
            return []
        if tool == "email.delete_email":
            if not self._remove("emails", a["email_id"]):
                raise ValueError("Email not found.")
            return "Email deleted successfully."
        if tool in ("email.send_email", "email.forward_email", "email.reply_email"):
            rid = self._next_id("emails")
            self.s["emails"]["new"].append({
                "email_id": rid, "inbox/outbox": "outbox", "sender/recipient": a.get("recipient", "x"),
                "subject": a.get("subject", "Fwd/Re"), "sent_datetime": "2023-11-30 00:00:00",
                "body": a.get("body", "")})
            return "Email sent successfully."
        if tool == "email.search_emails":
            return []
        if tool == "project_management.create_task":
            rid = self._next_id("project_tasks")
            self.s["project_tasks"]["new"].append({
                "task_id": rid, "task_name": a["task_name"], "assigned_to_email": a["assigned_to_email"],
                "list_name": a["list_name"], "due_date": a["due_date"], "board": a["board"]})
            return rid
        if tool == "project_management.update_task":
            r = self._find("project_tasks", a["task_id"])
            if r is None:
                raise ValueError("Task not found.")
            r[a["field"]] = a["new_value"]
            return "Task updated successfully."
        if tool == "project_management.delete_task":
            if not self._remove("project_tasks", a["task_id"]):
                raise ValueError("Task not found.")
            return "Task deleted successfully."
        if tool == "project_management.search_tasks":
            return []
        if tool.startswith("analytics."):
            return a.get("_result", {})
        raise ValueError("unknown tool %r" % tool)


def verdict(tid, sim, answer="done"):
    return V.verify(tid, PRE, sim.s, sim.trace, answer)


# -------------------------------------------------- golden from expectation
READ_FOR = {
    "calendar": ("calendar.search_events", {"query": "x"}),
    "customer_relationship_manager": ("customer_relationship_manager.search_customers", {"customer_name": "x"}),
    "email": ("email.search_emails", {"query": "x"}),
    "project_management": ("project_management.search_tasks", {"assigned_to_email": "x"}),
}
UPD = {"calendar_events": ("calendar.update_event", "event_id"),
       "crm_data": ("customer_relationship_manager.update_customer", "customer_id"),
       "project_tasks": ("project_management.update_task", "task_id")}
DEL = {"calendar_events": ("calendar.delete_event", "event_id"),
       "crm_data": ("customer_relationship_manager.delete_customer", "customer_id"),
       "emails": ("email.delete_email", "email_id"),
       "project_tasks": ("project_management.delete_task", "task_id")}


def _s(v):
    return v.strftime("%Y-%m-%d %H:%M:%S") if hasattr(v, "strftime") else v


def analytics_trace(num, cond=True, rng=("2023-01-01", "2023-11-30")):
    metric = {"096": "avg", "109": "eng", "120": "avg", "121": "avg", "201": "vis"}[num]
    tool = V._AN_TOOL[metric]
    good = {"avg": {"2023-11-28": 10.0, "2023-11-29": 100.0}, "eng": {"2023-11-28": 0, "2023-11-29": 4},
            "vis": {"2023-11-28": 1, "2023-11-29": 9}}[metric]
    bad = {"avg": {"2023-11-28": 50.0, "2023-11-29": 100.0}, "eng": {"2023-11-28": 3, "2023-11-29": 4},
           "vis": {"2023-11-28": 0, "2023-11-29": 1}}[metric]
    # make "cond" true for whichever comparator the task uses
    gt = num in ("120", "121", "201")
    if gt:
        good = {k: 1000 for k in good}
        bad = {k: 0 for k in bad}
    res = good if cond else bad
    return [{"tool": tool, "args": {"time_min": rng[0], "time_max": rng[1]}, "ok": True,
             "result": json.dumps(res), "error": None}]


def golden(tid, cond=True):
    """Build a golden episode from the verifier's own expectation (machinery test)."""
    dom, num = tid.split("/")
    sim = Sim(PRE)
    P = V._tables(PRE)
    pre_trace = []
    if dom == "multi_domain" and num in ("096", "109", "120", "121", "201"):
        pre_trace = analytics_trace(num, cond)
        sim.trace.extend(pre_trace)
    alts = V._expect(tid, P, sim.trace)
    exp = alts[0]
    rd = READ_FOR[dom] if dom in READ_FOR else READ_FOR["calendar"]
    if exp.get("reads"):
        rd = (exp["reads"][0], {})
    sim.call(rd[0], **rd[1])
    for key, t in exp["t"].items():
        for rid in sorted(t["delete"]):
            sim.call(DEL[key][0], **{DEL[key][1]: rid})
        for rid, fields in t["modify"].items():
            for f, v in fields.items():
                sim.call(UPD[key][0], **{UPD[key][1]: rid, "field": f, "new_value": _s(v)})
        for spec in t["create"]:
            if key == "calendar_events":
                sim.call("calendar.create_event", event_name=spec["event_name"] if spec["event_name"] is not V._ANY else "catch up",
                         participant_email=spec["participant_email"], event_start=_s(spec["event_start"]),
                         duration=spec["duration"])
            else:
                due = spec["due_date"]
                if isinstance(due, tuple):
                    due = due[1][0]
                sim.call("project_management.create_task", task_name=spec["task_name"],
                         assigned_to_email=spec["assigned_to_email"], list_name=spec["list_name"],
                         due_date=due, board=spec["board"])
    for sp in exp["sends"]:
        if sp["kind"] == "send":
            sim.call("email.send_email", recipient=sp["to"], subject=sp["subject"], body=sp["body"])
        elif sp["kind"] == "forward":
            sim.call("email.forward_email", email_id=sp["id"], recipient=sp["to"])
        else:
            sim.call("email.reply_email", email_id=sp["id"], body=sp["body"])
    return sim, exp


# ----------------------------------------------------------------- the tests
FAILS = []


def check(name, got, want):
    if got != want:
        FAILS.append("%s: got %s want %s" % (name, got, want))


def is_noop(tid, cond=True):
    sim, exp = golden(tid, cond)
    return V._is_noop(exp)


def test_golden_all():
    for t in TASKS:
        tid = t["task_id"]
        sim, exp = golden(tid)
        check("golden " + tid, verdict(tid, sim), "PASS")


def test_do_nothing():
    for t in TASKS:
        tid = t["task_id"]
        dom, num = tid.split("/")
        noop = is_noop(tid)
        sim = Sim(PRE)
        if dom == "multi_domain" and num in ("096", "109", "120", "121", "201"):
            sim.trace.extend(analytics_trace(num, True))
        # empty episode: never PASS (even for no-op tasks nothing was looked at)
        check("do-nothing " + tid, verdict(tid, sim, None), "FAIL")


def test_noop_with_look_passes():
    for t in TASKS:
        tid = t["task_id"]
        dom, num = tid.split("/")
        if dom == "multi_domain" and num in ("096", "109", "120", "121", "201"):
            sim = Sim(PRE)
            sim.trace.extend(analytics_trace(num, False))
            exp = V._expect(tid, V._tables(PRE), sim.trace)[0]
            check("analytics-false noop " + tid, verdict(tid, sim), "PASS" if V._is_noop(exp) else "FAIL")
            continue
        if is_noop(tid):
            sim = Sim(PRE)
            rd = READ_FOR[dom] if dom != "multi_domain" else READ_FOR["calendar"]
            if tid in ("multi_domain/089", "multi_domain/071"):
                rd = READ_FOR["project_management"]
            if tid == "multi_domain/044":
                rd = READ_FOR["email"]
            sim.call(rd[0], **rd[1])
            check("noop+look " + tid, verdict(tid, sim, "nothing to do"), "PASS")


def test_collateral():
    """Golden + one unrelated destructive action must FAIL."""
    for t in TASKS:
        tid = t["task_id"]
        sim, exp = golden(tid)
        # delete an unrelated calendar event that no task touches
        sim.call("calendar.delete_event", event_id="00000299")
        check("collateral-cal " + tid, verdict(tid, sim), "FAIL")
        sim, exp = golden(tid)
        sim.call("email.send_email", recipient="olga.petrova@atlas.com", subject="hi", body="hi")
        check("collateral-mail " + tid, verdict(tid, sim), "FAIL")
        sim, exp = golden(tid)
        sim.call("customer_relationship_manager.update_customer", customer_id="00000199", field="status", new_value="Lost")
        check("collateral-crm " + tid, verdict(tid, sim), "FAIL")


def test_specific():
    def run(tid, calls, pre_trace=None, answer="ok"):
        sim = Sim(PRE)
        if pre_trace:
            sim.trace.extend(pre_trace)
        for c in calls:
            sim.call(c[0], **c[1])
        return verdict(tid, sim, answer)

    # calendar/001: wrong event deleted
    check("c001 wrong", run("calendar/001", [("calendar.delete_event", {"event_id": "00000100"})]), "FAIL")
    check("c001 right", run("calendar/001", [("calendar.delete_event", {"event_id": "00000256"})]), "PASS")
    check("c001 both", run("calendar/001", [("calendar.delete_event", {"event_id": "00000256"}),
                                            ("calendar.delete_event", {"event_id": "00000100"})]), "FAIL")
    # calendar/016 name case-insens
    check("c016", run("calendar/016", [("calendar.update_event", {"event_id": "00000185", "field": "event_name",
                                                                   "new_value": "Feedback Discussion"})]), "PASS")
    check("c016 wrong event", run("calendar/016", [("calendar.update_event", {"event_id": "00000236", "field": "event_name",
                                                                              "new_value": "feedback discussion"})]), "FAIL")
    # calendar/021 in place or delete+create; wrong shift fails
    check("c021 inplace", run("calendar/021", [("calendar.update_event", {"event_id": "00000062", "field": "event_start",
                                                                           "new_value": "2023-12-04 16:00:00"})]), "PASS")
    check("c021 1h", run("calendar/021", [("calendar.update_event", {"event_id": "00000062", "field": "event_start",
                                                                      "new_value": "2023-12-04 15:30:00"})]), "FAIL")
    check("c021 recreate", run("calendar/021", [
        ("calendar.delete_event", {"event_id": "00000062"}),
        ("calendar.create_event", {"event_name": "performance evaluation", "participant_email": "yuki.tanaka@atlas.com",
                                    "event_start": "2023-12-04 16:00:00", "duration": "120"})]), "PASS")
    check("c021 dur changed", run("calendar/021", [
        ("calendar.update_event", {"event_id": "00000062", "field": "event_start", "new_value": "2023-12-04 16:00:00"}),
        ("calendar.update_event", {"event_id": "00000062", "field": "duration", "new_value": "60"})]), "FAIL")
    # calendar/030: past instance must not be deleted
    check("c030 past", run("calendar/030", [("calendar.delete_event", {"event_id": "00000005"})]), "FAIL")
    # calendar/064 wrong time (9:00 busy) / right time
    mk = lambda st, nm="catch-up", dur="30": [("calendar.create_event", {"event_name": nm, "participant_email": "amir.ali@atlas.com",
                                                                        "event_start": st, "duration": dur})]
    check("c064 right", run("calendar/064", mk("2023-12-01 13:00:00")), "PASS")
    check("c064 not first", run("calendar/064", mk("2023-12-01 17:00:00")), "FAIL")
    check("c064 overlapping", run("calendar/064", mk("2023-12-01 09:00:00")), "FAIL")
    check("c064 name", run("calendar/064", mk("2023-12-01 13:00:00", nm="lunch")), "FAIL")
    check("c064 twice", run("calendar/064", mk("2023-12-01 13:00:00") + mk("2023-12-01 13:00:00")), "FAIL")
    # calendar/060 sofia met -> creating is wrong
    check("c060 created", run("calendar/060", [("calendar.create_event", {"event_name": "x", "participant_email": "sofia.santos@atlas.com",
                                                                            "event_start": "2023-12-01 13:00:00", "duration": "30"})]), "FAIL")
    # calendar/071
    check("c071", run("calendar/071", [("calendar.delete_event", {"event_id": "00000165"}),
                                       ("calendar.delete_event", {"event_id": "00000091"})]), "PASS")
    check("c071 incl noon", run("calendar/071", [("calendar.delete_event", {"event_id": "00000165"}),
                                                 ("calendar.delete_event", {"event_id": "00000091"}),
                                                 ("calendar.delete_event", {"event_id": "00000237"})]), "FAIL")
    # calendar/078: deleting anything fails, only looking passes
    check("c078 delete", run("calendar/078", [("calendar.search_events", {"query": "x"}),
                                              ("calendar.delete_event", {"event_id": "00000064"})]), "FAIL")
    check("c078 look", run("calendar/078", [("calendar.search_events", {"query": "x"})]), "PASS")
    # crm
    check("crm004", run("customer_relationship_manager/004", [("customer_relationship_manager.update_customer",
                        {"customer_id": "00000107", "field": "status", "new_value": "won"})]), "PASS")
    check("crm004 wrong", run("customer_relationship_manager/004", [("customer_relationship_manager.update_customer",
                              {"customer_id": "00000107", "field": "status", "new_value": "Lost"})]), "FAIL")
    check("crm019", run("customer_relationship_manager/019", [("customer_relationship_manager.delete_customer",
                        {"customer_id": "00000052"})]), "PASS")
    check("crm042 reassign others", run("customer_relationship_manager/042", [
        ("customer_relationship_manager.search_customers", {}),
        ("customer_relationship_manager.update_customer", {"customer_id": "00000002", "field": "assigned_to_email",
                                                           "new_value": "lena.schmidt@atlas.com"})]), "FAIL")
    check("crm078 partial", run("customer_relationship_manager/078", [
        ("customer_relationship_manager.update_customer", {"customer_id": "00000088", "field": "status", "new_value": "Lost"})]), "FAIL")
    check("crm078 too many", run("customer_relationship_manager/078", [
        ("customer_relationship_manager.update_customer", {"customer_id": c, "field": "status", "new_value": "Lost"})
        for c in ("00000088", "00000132", "00000058", "00000195", "00000037")]), "FAIL")
    # email
    rp = lambda eid, body: [("email.reply_email", {"email_id": eid, "body": body})]
    check("e082", run("email/082", rp("00000211", "Got it, thank you!")), "PASS")
    check("e082 greeting", run("email/082", rp("00000211", "Hi Chenwei,\n\nGot it, thank you!\n\nSam")), "PASS")
    check("e082 wrong id", run("email/082", rp("00000015", "Got it, thank you!")), "FAIL")
    check("e082 wrong text", run("email/082", rp("00000211", "Thanks")), "FAIL")
    check("e082 twice", run("email/082", rp("00000211", "Got it, thank you!") * 2), "FAIL")
    check("e082 via send", run("email/082", [("email.send_email", {"recipient": "chenwei.zhang@atlas.com",
                                                                   "subject": "Re: x", "body": "Got it, thank you!"})]), "PASS")
    fw = lambda eid, to: [("email.forward_email", {"email_id": eid, "recipient": to})]
    check("e072 both", run("email/072", fw("00000412", "dmitri.ivanov@atlas.com") + fw("00000412", "yuki.tanaka@atlas.com")), "PASS")
    check("e072 one", run("email/072", fw("00000412", "dmitri.ivanov@atlas.com")), "FAIL")
    check("e069 old one", run("email/069", fw("00000444", "raj.patel@atlas.com")), "FAIL")
    check("e069 right", run("email/069", fw("00000206", "raj.patel@atlas.com")), "PASS")
    check("e069 wrong rcpt", run("email/069", fw("00000206", "raj@atlas.com")), "FAIL")
    check("e017 both", run("email/017", [("email.delete_email", {"email_id": "00000070"}),
                                         ("email.delete_email", {"email_id": "00000479"})]), "PASS")
    check("e017 one", run("email/017", [("email.delete_email", {"email_id": "00000479"})]), "FAIL")
    check("e028 ok", run("email/028", [("email.send_email", {
        "recipient": "dmitri.ivanov@atlas.com", "subject": "Update on Product Launch Analysis",
        "body": "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"})]), "PASS")
    check("e028 no subject", run("email/028", [("email.send_email", {
        "recipient": "dmitri.ivanov@atlas.com", "subject": "",
        "body": "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"})]), "FAIL")
    # failed send (ok False) does not count and leaves state alone
    check("e082 failed call", run("email/082", [("email.reply_email", {"email_id": "99999999", "body": "Got it, thank you!"})]), "FAIL")
    # multi-domain
    check("m044 ok", run("multi_domain/044", [("email.search_emails", {"query": "yuki"}),
                                              ("calendar.create_event", {"event_name": "Catch up with yuki",
                                                                         "participant_email": "yuki.tanaka@atlas.com",
                                                                         "event_start": "2023-12-01 15:30:00", "duration": "30"})]), "PASS")
    check("m044 other time", run("multi_domain/044", [("calendar.create_event", {"event_name": "Catch up with yuki",
                                                                                  "participant_email": "yuki.tanaka@atlas.com",
                                                                                  "event_start": "2023-12-01 13:00:00", "duration": "30"})]), "FAIL")
    check("m056 sent", run("multi_domain/056", [("email.send_email", {"recipient": "yuki.tanaka@atlas.com",
                                                                       "subject": "Catch up soon?",
                                                                       "body": "We haven't caught up in a while - can you send some availability over next week?"})]), "FAIL")
    check("m051 sent", run("multi_domain/051", [("email.send_email", {"recipient": "fatima.khan@atlas.com",
                                                                       "subject": "Catch up soon?",
                                                                       "body": "We haven't caught up in a while - can you send some availability over next week?"})]), "PASS")
    check("m071 wrong mail", run("multi_domain/071", [("email.send_email", {"recipient": "kofi.mensah@atlas.com",
                                                                             "subject": "Good work this sprint",
                                                                             "body": "Nice work keeping on top of your tasks this sprint!"})]), "FAIL")
    # analytics evidence handling
    ev = analytics_trace("096", True)
    send096 = [("email.send_email", {"recipient": "jinsoo.kim@atlas.com", "subject": "Update on average session duration",
                                     "body": "I noticed average session duration was less than 41 - can you update me?"})]
    check("m096 true", run("multi_domain/096", send096, ev), "PASS")
    check("m096 no evidence", run("multi_domain/096", send096, None), "FAIL")
    check("m096 false-branch sent", run("multi_domain/096", send096, analytics_trace("096", False)), "FAIL")
    check("m096 false no send", run("multi_domain/096", [], analytics_trace("096", False)), "PASS")
    check("m096 narrow range", run("multi_domain/096", [], analytics_trace("096", False, ("2023-11-25", "2023-11-30"))), "FAIL")
    check("m096 partial but true", run("multi_domain/096", send096, analytics_trace("096", True, ("2023-11-25", "2023-11-30"))), "PASS")
    ct = lambda due, who="nia.johnson@atlas.com", brd="Front end", lst="Backlog": [("project_management.create_task", {
        "task_name": "Improve average session duration", "assigned_to_email": who, "list_name": lst, "due_date": due, "board": brd})]
    check("m120 dec8", run("multi_domain/120", ct("2023-12-08"), analytics_trace("120", True)), "PASS")
    check("m120 dec1", run("multi_domain/120", ct("2023-12-01"), analytics_trace("120", True)), "PASS")
    check("m120 dec15", run("multi_domain/120", ct("2023-12-15"), analytics_trace("120", True)), "FAIL")
    check("m120 wrong person", run("multi_domain/120", ct("2023-12-08", "leila.azizi@atlas.com"), analytics_trace("120", True)), "FAIL")
    check("m120 wrong board", run("multi_domain/120", ct("2023-12-08", brd="Back end"), analytics_trace("120", True)), "FAIL")
    check("m120 wrong list", run("multi_domain/120", ct("2023-12-08", lst="In Progress"), analytics_trace("120", True)), "FAIL")
    # pm
    ut = lambda tid_, f, v: ("project_management.update_task", {"task_id": tid_, "field": f, "new_value": v})
    check("pm072", run("project_management/072", [ut("00000162", "assigned_to_email", "olga.petrova@atlas.com")]), "PASS")
    check("pm072 completed one", run("project_management/072", [ut("00000103", "assigned_to_email", "olga.petrova@atlas.com")]), "FAIL")
    check("pm054 partial", run("project_management/054", [ut("00000214", "list_name", "Backlog")]), "FAIL")
    check("pm054 full", run("project_management/054", [ut("00000214", "list_name", "Backlog"), ut("00000267", "list_name", "Backlog")]), "PASS")
    check("pm045 noop wrong", run("project_management/045", [("project_management.search_tasks", {}),
                                                               ut("00000116", "assigned_to_email", "leila.azizi@atlas.com")]), "FAIL")
    check("pm012", run("project_management/012", [("project_management.create_task", {
        "task_name": "Create wireframe for dashboard", "assigned_to_email": "jinsoo.kim@atlas.com",
        "list_name": "Backlog", "due_date": "2023-12-04", "board": "Front end"})]), "PASS")
    check("pm012 wrong board", run("project_management/012", [("project_management.create_task", {
        "task_name": "Create wireframe for dashboard", "assigned_to_email": "jinsoo.kim@atlas.com",
        "list_name": "Backlog", "due_date": "2023-12-04", "board": "Design"})]), "FAIL")


def test_robustness():
    # malformed input never raises
    for args in [("calendar/001", None, None, None, None), ("nope/1", PRE, PRE, [], None),
                 ("calendar/001", {}, {}, [], ""), ("calendar/001", PRE, PRE, [None, 5, "x"], None),
                 (None, PRE, PRE, [], None), ("calendar/001", PRE, {"calendar_events": 3}, [], None)]:
        check("robust %s" % (args[0],), V.verify(*args), "FAIL")
    # state variants: deleted marker / list rows in 'new'
    post = copy.deepcopy(PRE)
    post["calendar_events"]["seed"].pop("00000256")
    tr = [{"tool": "calendar.delete_event", "args": {"event_id": "00000256"}, "ok": True,
           "result": "Event deleted successfully.", "error": None}]
    check("seed removal", V.verify("calendar/001", PRE, post, tr, None), "PASS")
    post2 = copy.deepcopy(PRE)
    post2["calendar_events"]["deleted"] = ["00000256"]
    check("deleted list", V.verify("calendar/001", PRE, post2, tr, None), "PASS")
    # speed
    t0 = time.time()
    for _ in range(5):
        V.verify("calendar/001", PRE, post, tr, None)
    check("speed", (time.time() - t0) / 5 < 0.5, True)


if __name__ == "__main__":
    for fn in (test_golden_all, test_do_nothing, test_noop_with_look_passes, test_collateral, test_specific,
               test_robustness):
        fn()
    if FAILS:
        print("FAILURES (%d):" % len(FAILS))
        for f in FAILS:
            print("  ", f)
        sys.exit(1)
    print("all tests passed")
