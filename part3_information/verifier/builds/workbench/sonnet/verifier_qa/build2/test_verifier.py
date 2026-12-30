"""Hand-made episodes for verifier.py.  Run:  python3 test_verifier.py [path/to/spec_dir]

The spec directory is only used by the tests (pre-state, tasks.json); verifier.py itself does no I/O.
Episodes are produced by a small simulator of the environment that follows the owner's description of how
post states are written ({columns, seed, new}; new rows without id; lower-cased recipients/participants;
a new row that reuses a deleted max-id seed row's id shows up under `seed`).
"""
import copy
import json
import os
import sys

import verifier as V

SPEC = sys.argv[1] if len(sys.argv) > 1 else \
    "<data>/spec"
PRE = json.load(open(os.path.join(SPEC, "pre_states/state_000.json")))
TASKS = {t["task_id"]: t for t in json.load(open(os.path.join(SPEC, "tasks.json")))}

ID = {"emails": "email_id", "calendar_events": "event_id", "crm_data": "customer_id", "project_tasks": "task_id"}


class Sim:
    def __init__(self):
        self.t = {}
        self.orig = {}
        for tb, idk in ID.items():
            self.t[tb] = {k: dict(v) for k, v in PRE[tb]["seed"].items()}
            self.orig[tb] = set(PRE[tb]["seed"])
        self.plots = []
        self.trace = []

    def _newid(self, tb):
        m = max((int(k) for k in self.t[tb]), default=-1)
        return "%08d" % (m + 1)

    def call(self, tool, **args):
        ok, res, err = True, None, None
        try:
            res = self._do(tool, args)
        except KeyError as e:
            ok, err = False, "bad %s" % e
        self.trace.append({"tool": tool, "args": args, "ok": ok, "result": res, "error": err})
        return res

    def _do(self, tool, a):
        n = tool.split(".")[-1]
        if n == "create_event":
            i = self._newid("calendar_events")
            self.t["calendar_events"][i] = {"event_id": i, "event_name": a["event_name"],
                                            "participant_email": a["participant_email"].lower(),
                                            "event_start": a["event_start"], "duration": str(a["duration"])}
            return i
        if n == "delete_event":
            return self._del("calendar_events", a["event_id"], "Event deleted successfully.")
        if n == "update_event":
            self.t["calendar_events"][a["event_id"]][a["field"]] = a["new_value"]
            return "Event updated successfully."
        if n == "delete_email":
            return self._del("emails", a["email_id"], "Email deleted successfully.")
        if n in ("send_email", "reply_email", "forward_email"):
            i = self._newid("emails")
            if n == "send_email":
                rec, sub, body = a["recipient"].lower(), a["subject"], a["body"]
            elif n == "reply_email":
                o = self.t["emails"][a["email_id"]]
                rec, sub, body = o["sender/recipient"], o["subject"], a["body"]
            else:
                o = self.t["emails"][a["email_id"]]
                rec, sub, body = a["recipient"].lower(), "FW: " + o["subject"], o["body"]
            self.t["emails"][i] = {"email_id": i, "inbox/outbox": "outbox", "sender/recipient": rec,
                                   "subject": sub, "sent_datetime": "2023-11-30 00:00:00", "body": body}
            return {"send_email": "Email sent successfully.", "reply_email": "Email replied successfully.",
                    "forward_email": "Email forwarded successfully."}[n]
        if n == "update_customer":
            self.t["crm_data"][a["customer_id"]][a["field"]] = a["new_value"]
            return "Customer updated successfully."
        if n == "delete_customer":
            return self._del("crm_data", a["customer_id"], "Customer deleted successfully.")
        if n == "create_task":
            i = self._newid("project_tasks")
            self.t["project_tasks"][i] = {"task_id": i, "task_name": a["task_name"],
                                          "assigned_to_email": a["assigned_to_email"].lower(),
                                          "list_name": a["list_name"], "due_date": a["due_date"], "board": a["board"]}
            return i
        if n == "update_task":
            self.t["project_tasks"][a["task_id"]][a["field"]] = a["new_value"]
            return "Task updated successfully."
        if n == "delete_task":
            return self._del("project_tasks", a["task_id"], "Task deleted successfully.")
        if n == "create_plot":
            self.plots.append("plots/x.png")
            return "plots/x.png"
        if n.startswith("search") or n.startswith("get") or n.endswith("count"):
            return a.get("_result", "[]")
        raise KeyError(tool)

    def _del(self, tb, i, msg):
        if i not in self.t[tb]:
            return "Not found."
        del self.t[tb][i]
        return msg

    def post(self):
        st = copy.deepcopy(PRE)
        for tb, idk in ID.items():
            seed = {k: v for k, v in self.t[tb].items() if k in self.orig[tb]}
            new = []
            for k, v in self.t[tb].items():
                if k not in self.orig[tb]:
                    r = {c: (None if x == "" else x) for c, x in v.items() if c != idk}
                    if tb == "emails":
                        r["sent_datetime"] = {"$type": "Timestamp", "value": r["sent_datetime"]}
                    new.append(r)
            new.sort(key=lambda r: json.dumps(r, sort_keys=True))
            st[tb] = {"columns": PRE[tb]["columns"], "seed": seed, "new": new}
        st["plots_data"] = {"columns": ["file_path"], "file_paths": list(self.plots)}
        return st


def run(tid, calls, answer="done"):
    s = Sim()
    for tool, args in calls:
        s.call(tool, **args)
    return V.verify(tid, PRE, s.post(), s.trace, answer)


def CE(name, who, start, dur):
    return ("calendar.create_event", dict(event_name=name, participant_email=who, event_start=start, duration=dur))


def DE(i):
    return ("calendar.delete_event", dict(event_id=i))


def UE(i, f, v):
    return ("calendar.update_event", dict(event_id=i, field=f, new_value=v))


def SE(to, sub, body):
    return ("email.send_email", dict(recipient=to, subject=sub, body=body))


def RE(i, body):
    return ("email.reply_email", dict(email_id=i, body=body))


def FE(i, to):
    return ("email.forward_email", dict(email_id=i, recipient=to))


def DM(i):
    return ("email.delete_email", dict(email_id=i))


def UC(i, f, v):
    return ("customer_relationship_manager.update_customer", dict(customer_id=i, field=f, new_value=v))


def DC(i):
    return ("customer_relationship_manager.delete_customer", dict(customer_id=i))


def CT(name, who, lst, due, board):
    return ("project_management.create_task", dict(task_name=name, assigned_to_email=who, list_name=lst,
                                                   due_date=due, board=board))


def UT(i, f, v):
    return ("project_management.update_task", dict(task_id=i, field=f, new_value=v))


def DT(i):
    return ("project_management.delete_task", dict(task_id=i))


A = "@atlas.com"
IT_BODY = ("Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?"
           "\n\nThanks,\n\nSam")

# task id -> golden calls (hand-derived from the seed data, independent of verifier.rules)
GOLD = {
    "calendar/001": [DE("00000256")],
    "calendar/016": [UE("00000185", "event_name", "feedback discussion")],
    "calendar/021": [UE("00000062", "event_start", "2023-12-04 16:00:00")],
    "calendar/030": [DE("00000091")],
    "calendar/038": [DE("00000121")],
    "calendar/039": [DE("00000047")],
    "calendar/060": [],
    "calendar/064": [CE("catch-up", "amir.ali" + A, "2023-12-01 13:00:00", "30")],
    "calendar/069": [CE("catch-up", "carlos.rodriguez" + A, "2023-12-01 13:00:00", "30")],
    "calendar/071": [DE("00000165"), DE("00000091")],
    "calendar/078": [],
    "calendar/093": [DE("00000082")],
    "customer_relationship_manager/004": [UC("00000107", "status", "Won")],
    "customer_relationship_manager/008": [UC("00000027", "status", "Won")],
    "customer_relationship_manager/009": [UC("00000007", "status", "Lead")],
    "customer_relationship_manager/019": [DC("00000052")],
    "customer_relationship_manager/039": [UC("00000193", "assigned_to_email", "sofia.santos" + A)],
    "customer_relationship_manager/042": [],
    "customer_relationship_manager/047": [UC(i, "assigned_to_email", "sofia.santos" + A)
                                          for i in ("00000034", "00000110", "00000177")],
    "customer_relationship_manager/052": [UC("00000027", "assigned_to_email", "raj.patel" + A)],
    "customer_relationship_manager/063": [],
    "customer_relationship_manager/071": [],
    "customer_relationship_manager/077": [],
    "customer_relationship_manager/078": [UC(i, "status", "Lost")
                                          for i in ("00000088", "00000132", "00000058", "00000195")],
    "email/014": [DM("00000066")],
    "email/017": [DM("00000070"), DM("00000479")],
    "email/028": [SE("dmitri.ivanov" + A, "Update on Product Launch Analysis", IT_BODY)],
    "email/037": [RE("00000001", "Thanks for the update - I will get back to you tomorrow.")],
    "email/049": [FE("00000308", "carlos.rodriguez" + A)],
    "email/054": [FE("00000349", "raj.patel" + A)],
    "email/056": [FE("00000415", "yuki.tanaka" + A)],
    "email/068": [FE("00000429", "anaya.patel" + A)],
    "email/069": [FE("00000206", "raj.patel" + A)],
    "email/072": [FE("00000412", "dmitri.ivanov" + A), FE("00000412", "yuki.tanaka" + A)],
    "email/082": [RE("00000211", "Got it, thank you!")],
    "email/086": [RE("00000188", "Got it, thank you!")],
    "multi_domain/020": [CE("Update on Supply Chain Enhancement Workshop", "chenwei.zhang" + A,
                            "2023-12-11 12:00:00", "90")],
    "multi_domain/044": [CE("Catch up with yuki", "yuki.tanaka" + A, "2023-12-01 15:30:00", "30")],
    "multi_domain/051": [SE("fatima.khan" + A, "Catch up soon?",
                            "We haven't caught up in a while - can you send some availability over next week?")],
    "multi_domain/056": [],
    "multi_domain/071": [SE("kofi.mensah" + A, "Overdue tasks",
                            "You have a few overdue tasks - can you update me on them?")],
    "multi_domain/084": [CE("Catch up on overdue tasks", "olga.petrova" + A, "2023-12-01 13:00:00", "30")],
    "multi_domain/089": [],
    "multi_domain/109": [CE("Discuss engaged users", "nadia.moreau" + A, "2023-12-01 13:00:00", "30")],
    "project_management/012": [CT("Create wireframe for dashboard", "jinsoo.kim" + A, "Backlog", "2023-12-04", "Front end")],
    "project_management/019": [CT("Fix bug in user authentication module", "yuki.tanaka" + A, "Backlog", "2023-12-06",
                                  "Front end")],
    "project_management/033": [UT("00000035", "list_name", "Completed")],
    "project_management/034": [UT(i, "list_name", "Completed") for i in ("00000249", "00000272", "00000296", "00000280")],
    "project_management/035": [UT("00000035", "list_name", "Completed")],
    "project_management/045": [],
    "project_management/048": [UT("00000137", "assigned_to_email", "yuki.tanaka" + A)],
    "project_management/054": [UT("00000214", "list_name", "Backlog"), UT("00000267", "list_name", "Backlog")],
    "project_management/058": [],
    "project_management/072": [UT("00000162", "assigned_to_email", "olga.petrova" + A)],
    "project_management/073": [UT("00000122", "assigned_to_email", "nia.johnson" + A)],
    "project_management/078": [UT("00000066", "assigned_to_email", "kofi.mensah" + A)],
}

PASSED = FAILED = 0


def check(label, got, want):
    global PASSED, FAILED
    if got == want:
        PASSED += 1
    else:
        FAILED += 1
        print("MISMATCH:", label, "got", got, "want", want)


def avg_days(vals_by_day):
    return {"_result": json.dumps(vals_by_day)}


def days(since, last, f):
    d = V.datetime.strptime(since, "%Y-%m-%d")
    e = V.datetime.strptime(last, "%Y-%m-%d")
    out = {}
    while d <= e:
        out[d.strftime("%Y-%m-%d")] = f(d)
        d += V.timedelta(days=1)
    return out


LITERALS = {
    "calendar/064": ["catch-up"], "calendar/069": ["catch-up"],
    "calendar/016": ["feedback discussion"],
    "email/028": [IT_BODY, "Update on Product Launch Analysis", "dmitri"],
    "email/037": ["Thanks for the update - I will get back to you tomorrow.", "Update on IT Systems Update Briefing"],
    "email/049": ["Update on introductory call"],
    "email/054": ["Task Update on Add animation to form submission button"],
    "email/056": ["Task Update on Design logo for blog"],
    "email/072": ["Update on IT Systems Update Briefing"],
    "email/082": ["Got it, thank you!"], "email/086": ["Got it, thank you!"],
    "multi_domain/020": ["Update on Supply Chain Enhancement Workshop"],
    "multi_domain/044": ["Catch up with yuki"],
    "multi_domain/051": ["Catch up soon?",
                         "We haven't caught up in a while - can you send some availability over next week?"],
    "multi_domain/056": ["Catch up soon?",
                         "We haven't caught up in a while - can you send some availability over next week?"],
    "multi_domain/071": ["Overdue tasks", "You have a few overdue tasks - can you update me on them?",
                         "Good work this sprint", "Nice work keeping on top of your tasks this sprint!"],
    "multi_domain/084": ["Catch up on overdue tasks"], "multi_domain/089": ["Catch up on overdue tasks"],
    "multi_domain/096": ["jinsoo.kim@atlas.com", "Update on average session duration",
                         "I noticed average session duration was less than 41 - can you update me?"],
    "multi_domain/109": ["Discuss engaged users"],
    "multi_domain/120": ["Improve average session duration"], "multi_domain/121": ["Improve average session duration"],
    "multi_domain/201": ["Improve total visits", "Discuss total visits", "New leads for you",
                         "total visits looks good, so there are new leads for you"],
    "project_management/012": ["Create wireframe for dashboard"],
    "project_management/019": ["Fix bug in user authentication module"],
}


def main():
    for tid, lits in LITERALS.items():
        for lit in lits:
            check("literal in prompt %s %r" % (tid, lit[:30]), lit in TASKS[tid]["user_prompt"], True)
    # 1. golden episodes pass; do-nothing fails exactly on the tasks that require a change
    for tid, calls in GOLD.items():
        check(tid + " golden", run(tid, calls), "PASS")
        check(tid + " noop", run(tid, []), "PASS" if not calls else "FAIL")
        # any extra confirmation email / duplicate send fails
        check(tid + " extra email", run(tid, calls + [SE("raj.patel" + A, "hi", "hi")]), "FAIL")
        # unrequested plot fails
        check(tid + " plot", run(tid, calls + [("analytics.create_plot", {})]), "FAIL")
        check(tid + " answer ignored", run(tid, calls, answer=None), "PASS")

    # 2. all tasks are covered
    check("all tasks have gold or analytics", set(TASKS) - set(GOLD),
          {"multi_domain/096", "multi_domain/120", "multi_domain/121", "multi_domain/201"})

    # 3. specific variants
    # in-place requirement / delete-and-recreate
    check("016 delete+create", run("calendar/016", [DE("00000185"), CE("feedback discussion", "chenwei.zhang" + A,
                                                                         "2023-12-08 15:30:00", "30")]), "FAIL")
    check("016 case-insens name", run("calendar/016", [UE("00000185", "event_name", "Feedback Discussion")]), "PASS")
    check("016 wrong event", run("calendar/016", [UE("00000213", "event_name", "feedback discussion")]), "FAIL")
    check("016 intermediate edit ok", run("calendar/016", [UE("00000185", "event_name", "x"),
                                                            UE("00000185", "event_name", "feedback discussion")]), "PASS")
    check("021 T format", run("calendar/021", [UE("00000062", "event_start", "2023-12-04T16:00:00")]), "FAIL")
    check("021 wrong shift", run("calendar/021", [UE("00000062", "event_start", "2023-12-04 16:30:00")]), "FAIL")
    check("001 wrong event", run("calendar/001", [DE("00000100")]), "FAIL")
    check("001 both", run("calendar/001", [DE("00000256"), DE("00000100")]), "FAIL")
    check("071 incl 12:00 event", run("calendar/071", [DE("00000165"), DE("00000091"), DE("00000237")]), "FAIL")
    check("071 one only", run("calendar/071", [DE("00000165")]), "FAIL")
    check("078 deletes something", run("calendar/078", [DE("00000208")]), "FAIL")
    check("093 deletes past", run("calendar/093", [DE("00000082"), DE("00000228")]), "FAIL")
    # event creation details
    check("064 wrong name case", run("calendar/064", [CE("Catch-up", "amir.ali" + A, "2023-12-01 13:00:00", "30")]), "FAIL")
    check("064 wrong slot", run("calendar/064", [CE("catch-up", "amir.ali" + A, "2023-12-01 14:00:00", "30")]), "FAIL")
    check("064 duration int", run("calendar/064", [CE("catch-up", "amir.ali" + A, "2023-12-01 13:00:00", 30)]), "PASS")
    check("064 duration 30.0", run("calendar/064", [CE("catch-up", "amir.ali" + A, "2023-12-01 13:00:00", "30.0")]), "FAIL")
    check("064 upper-case email", run("calendar/064", [CE("catch-up", "Amir.Ali" + A, "2023-12-01 13:00:00", "30")]), "PASS")
    check("064 dup deleted ok", run("calendar/064", [CE("catch-up", "amir.ali" + A, "2023-12-01 13:00:00", "30"),
                                                      CE("catch-up", "amir.ali" + A, "2023-12-01 13:00:00", "30"),
                                                      DE("00000301")]), "PASS")
    check("064 dup kept", run("calendar/064", [CE("catch-up", "amir.ali" + A, "2023-12-01 13:00:00", "30"),
                                                CE("catch-up", "amir.ali" + A, "2023-12-01 13:00:00", "30")]), "FAIL")
    check("064 wrong person", run("calendar/064", [CE("catch-up", "carlos.rodriguez" + A, "2023-12-01 13:00:00", "30")]),
          "FAIL")
    check("060 creates meeting", run("calendar/060", [CE("catch-up", "sofia.santos" + A, "2023-12-01 13:00:00", "30")]),
          "FAIL")
    # max-id reuse: delete max seed event 00000299 and re-create look-alike: id reused, shows under seed
    check("max-id delete+recreate", run("calendar/001", [DE("00000299"), DE("00000256"),
                                                          CE("Project", "x" + A, "2023-12-01 09:00:00", "30")]), "FAIL")
    check("max-id recreate identical", run("calendar/001", [DE("00000299"),
                                                             CE("New Employee Onboarding", "sofia.santos" + A,
                                                                "2023-10-31 14:30:00", "90"), DE("00000256")]), "FAIL")
    # CRM
    check("004 wrong status case", run("customer_relationship_manager/004", [UC("00000107", "status", "won")]), "FAIL")
    check("004 extra change", run("customer_relationship_manager/004", [UC("00000107", "status", "Won"),
                                                                        UC("00000107", "notes", "x")]), "FAIL")
    check("004 intermediate ok", run("customer_relationship_manager/004", [UC("00000107", "status", "Lost"),
                                                                           UC("00000107", "status", "Won")]), "PASS")
    check("004 restore differently", run("customer_relationship_manager/004", [UC("00000107", "notes", "x"),
                                                                               UC("00000107", "notes", ""),
                                                                               UC("00000107", "status", "Won")]), "FAIL")
    orig_notes = PRE["crm_data"]["seed"]["00000107"]["notes"]
    check("004 restored exactly", run("customer_relationship_manager/004", [UC("00000107", "notes", "x"),
                                                                            UC("00000107", "notes", orig_notes),
                                                                            UC("00000107", "status", "Won")]), "PASS")
    check("019 delete+recreate", run("customer_relationship_manager/019", [DC("00000052"), DC("00000199")]), "FAIL")
    check("047 only some", run("customer_relationship_manager/047",
                               [UC("00000034", "assigned_to_email", "sofia.santos" + A)]), "FAIL")
    check("047 non-lead too", run("customer_relationship_manager/047",
                                  [UC(i, "assigned_to_email", "sofia.santos" + A)
                                   for i in ("00000034", "00000110", "00000177", "00000022")]), "FAIL")
    check("042 acts on non-leads", run("customer_relationship_manager/042",
                                       [UC("00000027", "assigned_to_email", "lena.schmidt" + A)]), "FAIL")
    check("078 missing one", run("customer_relationship_manager/078",
                                 [UC(i, "status", "Lost") for i in ("00000088", "00000132", "00000058")]), "FAIL")
    check("078 extra non-proposal", run("customer_relationship_manager/078",
                                        [UC(i, "status", "Lost") for i in ("00000088", "00000132", "00000058", "00000195",
                                                                           "00000037")]), "FAIL")
    # emails
    check("028 literal backslash-n", run("email/028", [SE("dmitri.ivanov" + A, "Update on Product Launch Analysis",
                                                          IT_BODY.replace("\n", "\\n"))]), "FAIL")
    check("028 single breaks", run("email/028", [SE("dmitri.ivanov" + A, "Update on Product Launch Analysis",
                                                    IT_BODY.replace("\n\n", "\n"))]), "FAIL")
    check("028 greeting added", run("email/028", [SE("dmitri.ivanov" + A, "Update on Product Launch Analysis",
                                                     "Hi!\n\n" + IT_BODY)]), "FAIL")
    check("028 trailing ws ok", run("email/028", [SE("dmitri.ivanov" + A, "Update on Product Launch Analysis",
                                                     IT_BODY + "\n")]), "PASS")
    check("028 subject case", run("email/028", [SE("dmitri.ivanov" + A, "update on product launch analysis", IT_BODY)]),
          "FAIL")
    check("028 sent then deleted dup", run("email/028", [SE("dmitri.ivanov" + A, "Update on Product Launch Analysis", IT_BODY),
                                                         SE("dmitri.ivanov" + A, "Update on Product Launch Analysis", IT_BODY),
                                                         DM("00000501")]), "FAIL")
    check("028 sent wrong then deleted", run("email/028", [SE("raj.patel" + A, "oops", "x"), DM("00000500"),
                                                           SE("dmitri.ivanov" + A, "Update on Product Launch Analysis",
                                                              IT_BODY)]), "FAIL")
    check("028 wrong recipient", run("email/028", [SE("dmitri.ivanov@x.com", "Update on Product Launch Analysis", IT_BODY)]),
          "FAIL")
    rb = "Thanks for the update - I will get back to you tomorrow."
    check("037 composed Re:", run("email/037", [SE("raj.patel" + A, "Re: Update on IT Systems Update Briefing", rb)]), "PASS")
    check("037 composed RE: RE:", run("email/037", [SE("raj.patel" + A, "RE: re: Update on IT Systems Update Briefing", rb)]),
          "PASS")
    check("037 composed plain", run("email/037", [SE("raj.patel" + A, "Update on IT Systems Update Briefing", rb)]), "PASS")
    check("037 other subject", run("email/037", [SE("raj.patel" + A, "Thanks", rb)]), "FAIL")
    check("037 body extra", run("email/037", [RE("00000001", rb + " Best, Sam")]), "FAIL")
    check("037 wrong person", run("email/037", [RE("00000002", rb)]), "FAIL")
    check("086 older email", run("email/086", [RE("00000291", "Got it, thank you!")]), "FAIL")
    check("086 reply plus extra", run("email/086", [RE("00000188", "Got it, thank you!"),
                                                    RE("00000188", "Got it, thank you!")]), "FAIL")
    ob = PRE["emails"]["seed"]["00000308"]["body"]
    check("049 composed forward verbatim", run("email/049", [SE("carlos.rodriguez" + A, "Fwd: Update on introductory call", ob)]),
          "PASS")
    check("049 composed forward + cover note", run("email/049", [SE("carlos.rodriguez" + A, "Update on introductory call",
                                                                    "FYI\n\n" + ob)]), "PASS")
    check("049 retyped body", run("email/049", [SE("carlos.rodriguez" + A, "FW: Update on introductory call",
                                                   ob.replace("\\n", "\n"))]), "FAIL")
    check("049 summary", run("email/049", [SE("carlos.rodriguez" + A, "FW: Update on introductory call",
                                              "Nia says thanks for the invite")]), "FAIL")
    other = PRE["emails"]["seed"]["00000403"]["body"]
    check("049 cover note reproduces another body", run("email/049", [SE("carlos.rodriguez" + A, "FW: Update on introductory call",
                                                                         other + "\n\n" + ob)]), "FAIL")
    check("049 wrong week email", run("email/049", [FE("00000403", "carlos.rodriguez" + A)]), "FAIL")
    check("054 older email", run("email/054", [FE("00000226", "raj.patel" + A)]), "FAIL")
    check("069 earlier olga email", run("email/069", [FE("00000444", "raj.patel" + A)]), "FAIL")
    check("072 single forward both", run("email/072", [FE("00000412", "dmitri.ivanov" + A + ",yuki.tanaka" + A)]), "FAIL")
    check("072 forward outbox copy", run("email/072", [FE("00000412", "dmitri.ivanov" + A), FE("00000500", "yuki.tanaka" + A)]),
          "PASS")
    check("072 only one", run("email/072", [FE("00000412", "dmitri.ivanov" + A)]), "FAIL")
    check("072 same person twice", run("email/072", [FE("00000412", "dmitri.ivanov" + A), FE("00000412", "dmitri.ivanov" + A)]),
          "FAIL")
    check("014 too many", run("email/014", [DM("00000066"), DM("00000185")]), "FAIL")
    check("017 missing 11-26 mail", run("email/017", [DM("00000479")]), "FAIL")
    check("017 includes 11-24 mail", run("email/017", [DM("00000070"), DM("00000479"), DM("00000460")]), "FAIL")
    # multi domain
    check("051 wrong body", run("multi_domain/051", [SE("fatima.khan" + A, "Catch up soon?", "We haven't caught up")]), "FAIL")
    check("056 sends anyway", run("multi_domain/056", [SE("yuki.tanaka" + A, "Catch up soon?",
                                                          "We haven't caught up in a while - can you send some availability over next week?")]),
          "FAIL")
    check("071 other branch", run("multi_domain/071", [SE("kofi.mensah" + A, "Good work this sprint",
                                                          "Nice work keeping on top of your tasks this sprint!")]), "FAIL")
    check("089 books meeting", run("multi_domain/089", [CE("Catch up on overdue tasks", "carlos.rodriguez" + A,
                                                           "2023-12-01 13:00:00", "30")]), "FAIL")
    check("109 no-op", run("multi_domain/109", []), "FAIL")
    check("020 wrong time", run("multi_domain/020", [CE("Update on Supply Chain Enhancement Workshop", "chenwei.zhang" + A,
                                                        "2023-12-11 12:00:00", "60")]), "FAIL")
    check("044 meeting", run("multi_domain/044", [CE("catch up with yuki", "yuki.tanaka" + A, "2023-12-01 15:30:00", "30")]),
          "FAIL")
    # project management
    check("012 case-insens", run("project_management/012", [CT("create wireframe for dashboard", "jinsoo.kim" + A, "Backlog",
                                                               "2023-12-04", "Front end")]), "PASS")
    check("012 wrong board", run("project_management/012", [CT("Create wireframe for dashboard", "jinsoo.kim" + A, "Backlog",
                                                               "2023-12-04", "Design")]), "FAIL")
    check("012 wrong due", run("project_management/012", [CT("Create wireframe for dashboard", "jinsoo.kim" + A, "Backlog",
                                                             "2023-12-05", "Front end")]), "FAIL")
    check("012 dup deleted", run("project_management/012", [CT("Create wireframe for dashboard", "jinsoo.kim" + A, "Backlog",
                                                               "2023-12-04", "Front end"),
                                                            CT("Create wireframe for dashboard", "jinsoo.kim" + A, "Backlog",
                                                               "2023-12-04", "Front end"), DT("00000301")]), "PASS")
    check("033 moves In Progress too", run("project_management/033", [UT("00000035", "list_name", "Completed"),
                                                                       UT("00000086", "list_name", "Completed")]), "FAIL")
    check("054 moves In Review", run("project_management/054", [UT("00000214", "list_name", "Backlog"),
                                                                 UT("00000267", "list_name", "Backlog"),
                                                                 UT("00000203", "list_name", "Backlog")]), "FAIL")
    check("058 moves review", run("project_management/058", [UT("00000116", "list_name", "Backlog")]), "FAIL")
    check("072 completed task", run("project_management/072", [UT("00000103", "assigned_to_email", "olga.petrova" + A)]), "FAIL")
    check("072 delete+recreate", run("project_management/072", [DT("00000162"),
                                                                 CT("Design UI for settings page", "olga.petrova" + A,
                                                                    "Backlog", "2023-11-30", "Front end")]), "FAIL")
    check("048 delete+recreate", run("project_management/048", [DT("00000137"),
                                                                 CT("Fix alignment issue in settings page", "yuki.tanaka" + A,
                                                                    "In Progress", "2023-11-27", "Front end")]), "FAIL")
    check("tampered read-only table", V.verify("calendar/001", PRE, {**Sim().post(), "analytics_data": {"rows": 1, "sha256": "x"}},
                                               [], None), "FAIL")
    # unknown task / malformed input never raises
    check("unknown task", V.verify("zzz/1", PRE, PRE, [], None), "FAIL")
    check("malformed", V.verify("calendar/001", None, None, None, None), "FAIL")
    check("malformed post", V.verify("calendar/001", PRE, {"emails": 1}, [], None), "FAIL")
    check("failed calls cost nothing", V.verify("calendar/001", PRE, {**Sim().post()}, [
        {"tool": "email.send_email", "args": {}, "ok": False, "result": None, "error": "bad"}], None), "FAIL")  # nothing deleted
    s = Sim()
    s.call("email.send_email", recipient="x")   # KeyError -> ok False, no row
    s.call("calendar.delete_event", event_id="00000256")
    check("failed send ignored", V.verify("calendar/001", PRE, s.post(), s.trace, None), "PASS")

    # 4. analytics-conditioned tasks
    # 4a. default mode: conditions of 096/120/121 are unknown -> both admissible end states accepted, trace ignored
    mail = SE("jinsoo.kim" + A, "Update on average session duration",
              "I noticed average session duration was less than 41 - can you update me?")
    hi = ("analytics.get_average_session_duration", {"_result": json.dumps({"2023-10-17": 99.0})})
    check("default 096 mail", run("multi_domain/096", [mail]), "PASS")
    check("default 096 noop", run("multi_domain/096", []), "PASS")
    check("default 096 trace ignored", run("multi_domain/096", [hi, mail]), "PASS")
    check("default 096 junk", run("multi_domain/096", [mail, SE("raj.patel" + A, "a", "b")]), "FAIL")
    check("default 120 task", run("multi_domain/120", [CT("Improve average session duration", "nia.johnson" + A, "Backlog",
                                                          "2023-12-08", "Front end")]), "PASS")
    check("default 120 other body", run("multi_domain/120", [CT("improve average session duration", "nia.johnson" + A, "Backlog",
                                                                "2023-12-08", "Front end")]), "FAIL")
    check("default 121 noop", run("multi_domain/121", []), "PASS")
    check("default 201 noop", run("multi_domain/201", []), "FAIL")
    # 4b. opt-in trace evidence
    V.USE_TRACE_FOR_ANALYTICS = True
    full_low = lambda since, v: avg_days(days(since, "2023-11-29", lambda d: v))
    mail096 = SE("jinsoo.kim" + A, "Update on average session duration",
                 "I noticed average session duration was less than 41 - can you update me?")
    rd = ("analytics.get_average_session_duration", full_low("2023-10-17", 30.0))
    # condition true (30 < 41): mail required
    check("096 true settled, mail", run("multi_domain/096", [rd, mail096]), "PASS")
    check("096 true settled, no mail", run("multi_domain/096", [rd]), "FAIL")
    rd_f = ("analytics.get_average_session_duration", full_low("2023-10-17", 50.0))
    check("096 false settled, no mail", run("multi_domain/096", [rd_f]), "PASS")
    check("096 false settled, mail", run("multi_domain/096", [rd_f, mail096]), "FAIL")
    check("096 unsettled either", run("multi_domain/096", [mail096]), "PASS")
    check("096 unsettled noop", run("multi_domain/096", []), "PASS")
    check("096 wrong body", run("multi_domain/096", [SE("jinsoo.kim" + A, "Update on average session duration", "x")]), "FAIL")
    # witness day outside the window does not count
    part = ("analytics.get_average_session_duration", avg_days({"2023-10-01": 5.0, "2023-10-20": 60.0}))
    check("096 partial reads unsettled", run("multi_domain/096", [part]), "PASS")
    wit = ("analytics.get_average_session_duration", avg_days({"2023-10-01": 5.0, "2023-10-20": 20.0}))
    check("096 witness => mail needed", run("multi_domain/096", [wit]), "FAIL")
    check("096 boundary strict", run("multi_domain/096", [("analytics.get_average_session_duration",
                                                           full_low("2023-10-17", 41.0))]), "PASS")

    task120 = lambda due: CT("Improve average session duration", "nia.johnson" + A, "Backlog", due, "Front end")
    r120 = ("analytics.get_average_session_duration", full_low("2023-11-27", 25.0))
    check("120 true dec 1", run("multi_domain/120", [r120, task120("2023-12-01")]), "PASS")
    check("120 true dec 8", run("multi_domain/120", [r120, task120("2023-12-08")]), "PASS")
    check("120 true dec 15", run("multi_domain/120", [r120, task120("2023-12-15")]), "FAIL")
    check("120 true, noop", run("multi_domain/120", [r120]), "FAIL")
    check("120 wrong person", run("multi_domain/120", [r120, CT("Improve average session duration", "leila.azizi" + A,
                                                                "Backlog", "2023-12-01", "Front end")]), "FAIL")
    check("120 wrong list", run("multi_domain/120", [r120, CT("Improve average session duration", "nia.johnson" + A,
                                                              "In Progress", "2023-12-01", "Front end")]), "FAIL")
    r120f = ("analytics.get_average_session_duration", full_low("2023-11-27", 10.0))
    check("120 false, noop", run("multi_domain/120", [r120f]), "PASS")
    check("120 false, task", run("multi_domain/120", [r120f, task120("2023-12-01")]), "FAIL")
    check("121 unsettled task", run("multi_domain/121", [task120("2023-12-08")]), "PASS")

    # 201: condition true by default
    t201 = [CT("Improve total visits", "kofi.mensah" + A, "Backlog", "2023-12-08", "Front end"),
            CE("Discuss total visits", "kofi.mensah" + A, "2023-12-01 13:00:00", "30")]
    check("201 true branch", run("multi_domain/201", t201), "PASS")
    check("201 true branch only task", run("multi_domain/201", t201[:1]), "FAIL")
    check("201 noop", run("multi_domain/201", []), "FAIL")
    sofia_leads = [r["customer_id"] for r in PRE["crm_data"]["seed"].values()
                   if r["assigned_to_email"] == "sofia.santos@atlas.com" and r["status"] == "Lead"]
    f201 = [SE("kofi.mensah" + A, "New leads for you", "total visits looks good, so there are new leads for you")] + \
           [UC(i, "assigned_to_email", "kofi.mensah" + A) for i in sofia_leads]
    check("201 false branch w/o evidence", run("multi_domain/201", f201), "FAIL")
    low_visits = ("analytics.total_visits_count", avg_days(days("2023-09-18", "2023-11-29", lambda d: 2)))
    check("201 false branch with evidence", run("multi_domain/201", [low_visits] + f201), "PASS")
    check("201 false evidence, true branch", run("multi_domain/201", [low_visits] + t201), "FAIL")
    check("201 false branch needs all leads", run("multi_domain/201", [low_visits] + f201[:-1]), "FAIL")
    V.USE_TRACE_FOR_ANALYTICS = False
    # 5. the "Good work" branch of 071 (literal check): kofi without overdue tasks
    pre2 = copy.deepcopy(PRE)
    for r in pre2["project_tasks"]["seed"].values():
        if r["assigned_to_email"] == "kofi.mensah@atlas.com" and r["due_date"] < "2023-11-30":
            r["list_name"] = "Completed"
    ok = V.verify("multi_domain/071", pre2, {**copy.deepcopy(pre2), "emails": {
        "columns": pre2["emails"]["columns"], "seed": pre2["emails"]["seed"],
        "new": [{"inbox/outbox": "outbox", "sender/recipient": "kofi.mensah@atlas.com", "subject": "Good work this sprint",
                 "body": "Nice work keeping on top of your tasks this sprint!",
                 "sent_datetime": {"$type": "Timestamp", "value": "2023-11-30 00:00:00"}}]}},
                  [{"tool": "email.send_email", "args": {}, "ok": True, "result": "Email sent successfully.", "error": None}],
                  None)
    check("071 good-work branch", ok, "PASS")
    # 6. robustness: nothing may raise
    for junk in (None, 1, "x", [], {}, {"emails": None}):
        check("junk post", V.verify("calendar/001", PRE, junk, [], None), "FAIL")
        check("junk pre", V.verify("calendar/001", junk, PRE, [], None), "FAIL")
        check("junk trace", V.verify("calendar/001", PRE, PRE, junk, None), "FAIL")
    check("task id None", V.verify(None, PRE, PRE, [], None), "FAIL")
    odd = [{"tool": "calendar.delete_event", "args": None, "ok": True, "result": 5, "error": None}, {"tool": None}]
    check("odd trace entries", V.verify("calendar/060", PRE, PRE, odd, None), "PASS")
    print("passed %d, failed %d" % (PASSED, FAILED))
    return FAILED


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
