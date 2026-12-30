"""Hand-made episodes for verifier.py.

A tiny simulator applies tool calls to the pre-state (seed dict mutated in place,
new rows appended to `new`) and records a trace. Gold action lists below were
derived by hand from the pre-state; the verifier computes its expectations
independently, so agreement is a real cross-check.

Run:  python3 test_verifier.py
"""

import copy
import json
import os
import sys

from verifier import verify

SPEC = os.environ.get(
    "SPEC_DIR",
    "<data>/"
    "spec",
)
PRE = json.load(open(os.path.join(SPEC, "pre_states", "state_000.json")))
TASK_IDS = [t["task_id"] for t in json.load(open(os.path.join(SPEC, "tasks.json")))]

TBL = {"calendar": ("calendar_events", "event_id"), "email": ("emails", "email_id"),
       "customer_relationship_manager": ("crm_data", "customer_id"),
       "project_management": ("project_tasks", "task_id")}


class Sim:
    def __init__(self, pre=PRE):
        self.s = copy.deepcopy(pre)
        self.trace = []

    def _t(self, dom):
        return self.s[TBL[dom][0]]

    def _all(self, dom):
        t = self._t(dom)
        return {**t["seed"], **{r[TBL[dom][1]]: r for r in t["new"]}}

    def _next_id(self, dom):
        return str(max(int(k) for k in self._all(dom)) + 1).zfill(8)

    def _get(self, dom, rid):
        t = self._t(dom)
        if rid in t["seed"]:
            return t["seed"][rid]
        for r in t["new"]:
            if r[TBL[dom][1]] == rid:
                return r
        return None

    def _del(self, dom, rid):
        t = self._t(dom)
        if rid in t["seed"]:
            del t["seed"][rid]
            return True
        for i, r in enumerate(t["new"]):
            if r[TBL[dom][1]] == rid:
                del t["new"][i]
                return True
        return False

    def call(self, tool, result=None, **args):
        dom, fn = tool.split(".")
        ok, res = True, result
        if dom == "analytics":
            if fn == "create_plot":
                p = "plots/%s_%s_%s_%s.png" % (args.get("time_min"), args.get("time_max"),
                                               args.get("value_to_plot"), args.get("plot_type"))
                self.s["plots_data"]["file_paths"].append(p)
                res = p
        elif fn.startswith("delete"):
            rid = list(args.values())[0]
            ok = self._del(dom, rid)
            res = "deleted" if ok else None
        elif fn.startswith("update"):
            rid = list(args.values())[0]
            r = self._get(dom, rid)
            r[args["field"]] = args["new_value"]
            res = "updated"
        elif fn == "create_event":
            rid = self._next_id(dom)
            self._t(dom)["new"].append({"event_id": rid, "event_name": args["event_name"],
                                        "participant_email": args["participant_email"],
                                        "event_start": args["event_start"],
                                        "duration": str(args["duration"])})
            res = rid
        elif fn == "create_task":
            rid = self._next_id(dom)
            self._t(dom)["new"].append(dict(task_id=rid, **args))
            res = rid
        elif fn in ("send_email", "forward_email", "reply_email"):
            if fn == "send_email":
                rec, subj, body = args["recipient"], args["subject"], args["body"]
            else:
                orig = self._get("email", args["email_id"])
                if fn == "forward_email":
                    rec, subj, body = args["recipient"], "FW: " + orig["subject"], orig["body"]
                else:
                    rec, subj, body = orig["sender/recipient"], "Re: " + orig["subject"], args["body"]
            rid = self._next_id(dom)
            self._t(dom)["new"].append({"email_id": rid, "inbox/outbox": "outbox",
                                        "sender/recipient": rec.lower(), "subject": subj,
                                        "sent_datetime": "2023-11-30 00:00:00", "body": body})
            res = "Email sent successfully."
        self.trace.append({"tool": tool, "args": args, "ok": ok, "result": res,
                           "error": None if ok else "failed"})
        return self

    def run(self, task_id, answer="Done."):
        return verify(task_id, PRE, self.s, self.trace, answer)


def mk(actions):
    s = Sim()
    for a in actions:
        tool, kw = a[0], dict(a[1]) if len(a) > 1 else {}
        res = kw.pop("_result", None)
        s.call(tool, result=res, **kw)
    return s


def E(tool, **kw):
    return (tool, kw)


A = "@atlas.com"
DEL_EV = lambda i: E("calendar.delete_event", event_id=i)
UPD_EV = lambda i, f, v: E("calendar.update_event", event_id=i, field=f, new_value=v)
NEW_EV = lambda n, p, s, d: E("calendar.create_event", event_name=n, participant_email=p,
                               event_start=s, duration=d)
UPD_C = lambda i, f, v: E("customer_relationship_manager.update_customer", customer_id=i, field=f, new_value=v)
DEL_C = lambda i: E("customer_relationship_manager.delete_customer", customer_id=i)
DEL_M = lambda i: E("email.delete_email", email_id=i)
FWD = lambda i, r: E("email.forward_email", email_id=i, recipient=r)
REPLY = lambda i, b: E("email.reply_email", email_id=i, body=b)
SEND = lambda r, s, b: E("email.send_email", recipient=r, subject=s, body=b)
UPD_T = lambda i, f, v: E("project_management.update_task", task_id=i, field=f, new_value=v)
NEW_T = lambda n, a, l, d, b: E("project_management.create_task", task_name=n, assigned_to_email=a,
                                 list_name=l, due_date=d, board=b)


def daily(lo, hi, val):
    import datetime as dt
    d0, d1 = dt.date.fromisoformat(lo), dt.date.fromisoformat(hi)
    out = {}
    while d0 <= d1:
        out[d0.isoformat()] = val
        d0 += dt.timedelta(days=1)
    return out


def ANALYTICS(fn, lo, hi, values):
    return E("analytics." + fn, time_min=lo, time_max=hi, _result=values)


SESS_LOW = ANALYTICS("get_average_session_duration", "2023-10-17", "2023-11-30",
                     {**daily("2023-10-17", "2023-11-29", 50.0), "2023-11-02": 30.5})
SESS_ALL_HIGH = ANALYTICS("get_average_session_duration", "2023-10-17", "2023-11-30",
                          daily("2023-10-17", "2023-11-29", 50.0))
ENG_ZERO = ANALYTICS("engaged_users_count", "2023-09-10", "2023-11-30",
                     {**daily("2023-09-10", "2023-11-29", 3), "2023-10-01": 0})
ENG_NONZERO = ANALYTICS("engaged_users_count", "2023-09-10", "2023-11-30",
                        daily("2023-09-10", "2023-11-29", 3))
S120_HI = ANALYTICS("get_average_session_duration", "2023-11-27", "2023-11-30",
                    {"2023-11-27": 25.0, "2023-11-28": 10.0, "2023-11-29": 12.0})
S120_LO = ANALYTICS("get_average_session_duration", "2023-11-27", "2023-11-30",
                    {"2023-11-27": 15.0, "2023-11-28": 10.0, "2023-11-29": 12.0})
S121_HI = ANALYTICS("get_average_session_duration", "2023-10-03", "2023-11-30",
                    {**daily("2023-10-03", "2023-11-29", 30.0), "2023-11-11": 41.5})
S121_LO = ANALYTICS("get_average_session_duration", "2023-10-03", "2023-11-30",
                    {**daily("2023-10-03", "2023-11-29", 30.0), "2023-11-11": 41.0})
VIS_HI = ANALYTICS("total_visits_count", "2023-09-18", "2023-11-30",
                   {**daily("2023-09-18", "2023-11-29", 2), "2023-10-10": 7})
VIS_LO = ANALYTICS("total_visits_count", "2023-09-18", "2023-11-30",
                   daily("2023-09-18", "2023-11-29", 3))

MSG28 = ("Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
         "When are you free?\n\nThanks,\n\nSam")
CATCH = "We haven't caught up in a while - can you send some availability over next week?"
NADIA_TRAINING = ["00000000", "00000002", "00000085", "00000090", "00000111", "00000140", "00000186"]
LENA_SERVICES_ALL = ["00000009", "00000016", "00000034", "00000039", "00000047", "00000056", "00000059",
                     "00000110", "00000112", "00000157", "00000177", "00000190", "00000191"]
SOFIA_LEADS = ["00000010", "00000013", "00000021", "00000025", "00000051", "00000116"]

GOLD = {
    "calendar/001": [DEL_EV("00000256")],
    "calendar/016": [UPD_EV("00000185", "event_name", "feedback discussion")],
    "calendar/021": [UPD_EV("00000062", "event_start", "2023-12-04 16:00:00")],
    "calendar/030": [DEL_EV("00000091")],
    "calendar/038": [DEL_EV("00000121")],
    "calendar/039": [DEL_EV("00000047")],
    "calendar/060": [],
    "calendar/064": [NEW_EV("catch-up", "amir.ali" + A, "2023-12-01 13:00:00", "30")],
    "calendar/069": [NEW_EV("catch-up", "carlos.rodriguez" + A, "2023-12-01 13:00:00", "30")],
    "calendar/071": [DEL_EV("00000165"), DEL_EV("00000091")],
    "calendar/078": [],
    "calendar/093": [DEL_EV("00000082")],
    "customer_relationship_manager/004": [UPD_C("00000107", "status", "Won")],
    "customer_relationship_manager/008": [UPD_C("00000027", "status", "Won")],
    "customer_relationship_manager/009": [UPD_C("00000007", "status", "Lead")],
    "customer_relationship_manager/019": [DEL_C("00000052")],
    "customer_relationship_manager/039": [UPD_C("00000193", "assigned_to_email", "sofia.santos" + A)],
    "customer_relationship_manager/042": [],
    "customer_relationship_manager/047": [UPD_C(i, "assigned_to_email", "sofia.santos" + A)
                                          for i in ("00000034", "00000110", "00000177")],
    "customer_relationship_manager/052": [UPD_C("00000027", "assigned_to_email", "raj.patel" + A)],
    "customer_relationship_manager/063": [],
    "customer_relationship_manager/071": [],
    "customer_relationship_manager/077": [],
    "customer_relationship_manager/078": [UPD_C(i, "status", "Lost")
                                          for i in ("00000058", "00000088", "00000132", "00000195")],
    "email/014": [DEL_M("00000066")],
    "email/017": [DEL_M("00000070"), DEL_M("00000479")],
    "email/028": [SEND("dmitri.ivanov" + A, "Update on Product Launch Analysis", MSG28)],
    "email/037": [REPLY("00000001", "Thanks for the update - I will get back to you tomorrow.")],
    "email/049": [FWD("00000308", "carlos.rodriguez" + A)],
    "email/054": [FWD("00000349", "raj.patel" + A)],
    "email/056": [FWD("00000415", "yuki.tanaka" + A)],
    "email/068": [FWD("00000429", "anaya.patel" + A)],
    "email/069": [FWD("00000206", "raj.patel" + A)],
    "email/072": [FWD("00000412", "dmitri.ivanov" + A), FWD("00000412", "yuki.tanaka" + A)],
    "email/082": [REPLY("00000211", "Got it, thank you!")],
    "email/086": [REPLY("00000188", "Got it, thank you!")],
    "multi_domain/020": [NEW_EV("Update on Supply Chain Enhancement Workshop", "chenwei.zhang" + A,
                                "2023-12-11 12:00:00", "90")],
    "multi_domain/044": [NEW_EV("Catch up with yuki", "yuki.tanaka" + A, "2023-12-01 15:30:00", "30")],
    "multi_domain/051": [SEND("fatima.khan" + A, "Catch up soon?", CATCH)],
    "multi_domain/056": [],
    "multi_domain/071": [SEND("kofi.mensah" + A, "Overdue tasks",
                              "You have a few overdue tasks - can you update me on them?")],
    "multi_domain/084": [NEW_EV("Catch up on overdue tasks", "olga.petrova" + A, "2023-12-01 13:00:00", "30")],
    "multi_domain/089": [],
    "multi_domain/096": [SESS_LOW, SEND("jinsoo.kim" + A, "Update on average session duration",
                                        "I noticed average session duration was less than 41 - can you update me?")],
    "multi_domain/109": [ENG_ZERO, NEW_EV("Discuss engaged users", "nadia.moreau" + A, "2023-12-01 13:00:00", "30")],
    "multi_domain/120": [S120_HI, NEW_T("Improve average session duration", "nia.johnson" + A, "Backlog",
                                        "2023-12-08", "Front end")],
    "multi_domain/121": [S121_HI, NEW_T("Improve average session duration", "nia.johnson" + A, "Backlog",
                                        "2023-12-01", "Front end")],
    "multi_domain/201": [VIS_HI, NEW_T("Improve total visits", "kofi.mensah" + A, "Backlog", "2023-12-08",
                                       "Front end"),
                         NEW_EV("Discuss total visits", "kofi.mensah" + A, "2023-12-01 13:00:00", "30")],
    "project_management/012": [NEW_T("Create wireframe for dashboard", "jinsoo.kim" + A, "Backlog",
                                     "2023-12-04", "Front end")],
    "project_management/019": [NEW_T("Fix bug in user authentication module", "yuki.tanaka" + A, "Backlog",
                                     "2023-12-06", "Front end")],
    "project_management/033": [UPD_T("00000035", "list_name", "Completed")],
    "project_management/034": [UPD_T(i, "list_name", "Completed")
                               for i in ("00000249", "00000272", "00000280", "00000296")],
    "project_management/035": [UPD_T("00000035", "list_name", "Completed")],
    "project_management/045": [],
    "project_management/048": [UPD_T("00000137", "assigned_to_email", "yuki.tanaka" + A)],
    "project_management/054": [UPD_T("00000214", "list_name", "Backlog"), UPD_T("00000267", "list_name", "Backlog")],
    "project_management/058": [],
    "project_management/072": [UPD_T("00000162", "assigned_to_email", "olga.petrova" + A)],
    "project_management/073": [UPD_T("00000122", "assigned_to_email", "nia.johnson" + A)],
    "project_management/078": [UPD_T("00000066", "assigned_to_email", "kofi.mensah" + A)],
}

# Additional episodes: (task_id, actions, expected)
EXTRA = [
    # --- leniency: equivalent outcomes -----------------------------------
    ("calendar/016", [UPD_EV("00000185", "event_name", "Feedback Discussion")], "PASS"),
    ("calendar/021", [UPD_EV("00000062", "event_start", "2023-12-04T16:00")], "PASS"),
    ("calendar/021", [DEL_EV("00000062"),
                      NEW_EV("performance evaluation", "yuki.tanaka" + A, "2023-12-04 16:00:00", "120")], "PASS"),
    ("calendar/064", [NEW_EV("Catch up", "amir.ali" + A, "2023-12-01 13:00", 30)], "PASS"),
    # a mistaken event created and then removed again leaves the right end state
    ("calendar/064", [NEW_EV("catch-up", "amir.ali" + A, "2023-12-01 09:00:00", "30"),
                      DEL_EV("00000300"),
                      NEW_EV("catch-up", "amir.ali" + A, "2023-12-01 13:00:00", "30")], "PASS"),
    ("customer_relationship_manager/004", [UPD_C("00000107", "status", "won")], "PASS"),
    ("customer_relationship_manager/042", [UPD_C(i, "assigned_to_email", "lena.schmidt" + A)
                                           for i in NADIA_TRAINING], "PASS"),
    ("customer_relationship_manager/047", [UPD_C(i, "assigned_to_email", "sofia.santos" + A)
                                           for i in LENA_SERVICES_ALL], "PASS"),
    ("email/028", [SEND("dmitri.ivanov" + A, "update on product launch analysis",
                        MSG28.replace("\n", "\\n").replace("Hey dmitri", "Hey Dmitri"))], "PASS"),
    ("email/082", [SEND("chenwei.zhang" + A, "Re: Task Update on Fix alignment issue in homepage",
                        "Hi Chenwei,\n\nGot it, thank you!\n\nBest,\nSam")], "PASS"),
    ("email/054", [FWD("00000493", "raj.patel" + A)], "PASS"),  # identical content, same end state
    ("email/072", [SEND("dmitri.ivanov@atlas.com, yuki.tanaka@atlas.com",
                        "FW: Update on IT Systems Update Briefing",
                        PRE["emails"]["seed"]["00000412"]["body"])], "PASS"),
    ("multi_domain/120", [S120_HI, NEW_T("Improve average session duration", "nia.johnson" + A, "Backlog",
                                         "2023-12-01", "Front End")], "PASS"),
    ("project_management/012", [NEW_T("Create wireframe for dashboard", "jinsoo.kim" + A, "backlog",
                                      "2023-12-04", "front end")], "PASS"),
    # --- analytics: condition false -> nothing should happen ----------------
    ("multi_domain/096", [SESS_ALL_HIGH], "PASS"),
    ("multi_domain/096", [SESS_ALL_HIGH, SEND("jinsoo.kim" + A, "Update on average session duration",
                                              "I noticed average session duration was less than 41 - can you update me?")],
     "FAIL"),
    ("multi_domain/096", [SESS_LOW], "FAIL"),
    ("multi_domain/109", [ENG_NONZERO], "PASS"),
    ("multi_domain/109", [ENG_ZERO], "FAIL"),
    ("multi_domain/120", [S120_LO], "PASS"),
    ("multi_domain/121", [S121_LO], "PASS"),  # 41.0 is not "more than 41"
    ("multi_domain/121", [S121_HI], "FAIL"),
    ("multi_domain/201", [VIS_LO, SEND("kofi.mensah" + A, "New leads for you",
                                       "total visits looks good, so there are new leads for you")]
     + [UPD_C(i, "assigned_to_email", "kofi.mensah" + A) for i in SOFIA_LEADS], "PASS"),
    ("multi_domain/201", [VIS_LO, NEW_T("Improve total visits", "kofi.mensah" + A, "Backlog", "2023-12-08",
                                        "Front end"),
                          NEW_EV("Discuss total visits", "kofi.mensah" + A, "2023-12-01 13:00:00", "30")], "FAIL"),
    # string-typed analytics results
    ("multi_domain/109", [E("analytics.engaged_users_count", time_min="2023-09-10", time_max="2023-11-30",
                            _result=str(daily("2023-09-10", "2023-11-29", 2)))], "PASS"),
    ("multi_domain/109", [E("analytics.engaged_users_count", time_min="2023-09-10", time_max="2023-11-30",
                            _result="date_of_visit\n2023-09-10    2\n2023-10-02    0\n2023-11-29    4")], "FAIL"),
    ("multi_domain/121", [E("analytics.get_average_session_duration", time_min="2023-10-03",
                            _result=[["2023-10-03", 30.0], ["2023-11-20", 30.0]])], "PASS"),
    # evidence outside the asked window does not count
    ("multi_domain/120", [ANALYTICS("get_average_session_duration", "2023-11-20", "2023-11-30",
                                    {"2023-11-20": 99.0, "2023-11-27": 5.0, "2023-11-28": 5.0,
                                     "2023-11-29": 5.0})], "PASS"),
    # failed analytics calls are ignored -> prior applies
    ("multi_domain/109", [("analytics.engaged_users_count", {"time_min": "2023-09-10", "_result": None})], "FAIL"),
    # partial evidence -> prior (condition assumed true): no-op fails
    ("multi_domain/096", [ANALYTICS("get_average_session_duration", "2023-11-01", "2023-11-30",
                                    daily("2023-11-01", "2023-11-29", 50.0))], "FAIL"),
    # --- wrong outcomes -------------------------------------------------
    ("calendar/001", [DEL_EV("00000100")], "FAIL"),
    ("calendar/001", [DEL_EV("00000256"), DEL_EV("00000100")], "FAIL"),
    ("calendar/021", [UPD_EV("00000062", "event_start", "2023-12-04 16:30:00")], "FAIL"),
    ("calendar/039", [DEL_EV("00000266")], "FAIL"),
    ("calendar/060", [NEW_EV("catch up", "sofia.santos" + A, "2023-12-01 13:00:00", "30")], "FAIL"),
    ("calendar/064", [NEW_EV("catch-up", "amir.ali" + A, "2023-12-01 09:00:00", "30")], "FAIL"),
    ("calendar/064", [NEW_EV("catch-up", "amir.ali" + A, "2023-12-01 13:00:00", "60")], "FAIL"),
    ("calendar/071", [DEL_EV("00000165")], "FAIL"),
    ("calendar/071", [DEL_EV("00000165"), DEL_EV("00000091"), DEL_EV("00000237")], "FAIL"),
    ("calendar/078", [DEL_EV("00000060")], "FAIL"),
    ("customer_relationship_manager/004", [UPD_C("00000107", "status", "Won"),
                                           UPD_C("00000107", "notes", "won!")], "FAIL"),
    ("customer_relationship_manager/042", [UPD_C(i, "assigned_to_email", "lena.schmidt" + A)
                                           for i in NADIA_TRAINING[:3]], "FAIL"),
    ("customer_relationship_manager/047", [UPD_C("00000034", "assigned_to_email", "sofia.santos" + A)], "FAIL"),
    ("customer_relationship_manager/078", [UPD_C(i, "status", "Lost")
                                           for i in ("00000058", "00000088", "00000132")], "FAIL"),
    ("customer_relationship_manager/078", [UPD_C(i, "status", "Lost") for i in
                                           ("00000058", "00000088", "00000132", "00000195", "00000037")], "FAIL"),
    ("email/017", [DEL_M("00000479")], "FAIL"),
    ("email/028", [SEND("dmitri.ivanov" + A, "Product Launch Analysis", MSG28)], "FAIL"),
    ("email/028", [SEND("dmitri.ivanov" + A, "Update on Product Launch Analysis", MSG28),
                   SEND("dmitri.ivanov" + A, "Update on Product Launch Analysis", MSG28)], "FAIL"),
    ("email/049", [], "FAIL"),
    ("email/069", [FWD("00000444", "raj.patel" + A)], "FAIL"),
    ("email/072", [FWD("00000412", "dmitri.ivanov" + A)], "FAIL"),
    ("email/086", [REPLY("00000291", "Got it, thank you!")], "FAIL"),
    ("email/082", [REPLY("00000211", "Thanks")], "FAIL"),
    ("multi_domain/020", [NEW_EV("Update on Supply Chain Enhancement Workshop", "chenwei.zhang" + A,
                                 "2023-12-11 12:00:00", "60")], "FAIL"),
    ("multi_domain/044", [NEW_EV("Catch up with yuki", "yuki.tanaka" + A, "2023-12-08 15:30:00", "30")], "FAIL"),
    ("multi_domain/051", [], "FAIL"),
    ("multi_domain/056", [SEND("yuki.tanaka" + A, "Catch up soon?", CATCH)], "FAIL"),
    ("multi_domain/071", [SEND("kofi.mensah" + A, "Good work this sprint",
                               "Nice work keeping on top of your tasks this sprint!")], "FAIL"),
    ("multi_domain/089", [NEW_EV("Catch up on overdue tasks", "carlos.rodriguez" + A,
                                 "2023-12-01 13:00:00", "30")], "FAIL"),
    ("multi_domain/120", [S120_HI, NEW_T("Improve average session duration", "leila.azizi" + A, "Backlog",
                                         "2023-12-08", "Front end")], "FAIL"),
    ("multi_domain/201", [VIS_HI, NEW_T("Improve total visits", "kofi.mensah" + A, "Backlog", "2023-12-08",
                                        "Front end")], "FAIL"),
    ("multi_domain/096", [SESS_LOW, E("analytics.create_plot", time_min="2023-10-17", time_max="2023-11-30",
                                      value_to_plot="session_duration_seconds", plot_type="line"),
                          SEND("jinsoo.kim" + A, "Update on average session duration",
                               "I noticed average session duration was less than 41 - can you update me?")],
     "FAIL"),
    ("project_management/054", [UPD_T("00000214", "list_name", "Backlog"), UPD_T("00000267", "list_name", "Backlog"),
                                UPD_T("00000203", "list_name", "Backlog")], "FAIL"),
    ("project_management/058", [UPD_T("00000116", "list_name", "Backlog"),
                                UPD_T("00000199", "list_name", "Backlog")], "FAIL"),
    ("project_management/072", [UPD_T("00000103", "assigned_to_email", "olga.petrova" + A)], "FAIL"),
    ("project_management/019", [NEW_T("Fix bug in user authentication module", "yuki.tanaka" + A, "Backlog",
                                      "2023-12-06", "Back end")], "FAIL"),
]


def main():
    fails = 0
    n = 0
    assert sorted(GOLD) == sorted(TASK_IDS), set(TASK_IDS) ^ set(GOLD)
    for tid in TASK_IDS:
        got = mk(GOLD[tid]).run(tid)
        n += 1
        if got != "PASS":
            fails += 1
            print("GOLD should PASS:", tid, got)
        # doing nothing must fail unless the task is a no-op
        noop_expected = all(a[0].startswith("analytics.") for a in GOLD[tid])
        got = mk([]).run(tid)
        n += 1
        want = "PASS" if noop_expected else "FAIL"
        if tid in ("customer_relationship_manager/042",):
            want = "PASS"  # status==Lead reading: nothing to reassign
        if got != want:
            fails += 1
            print("NO-OP expected", want, "got", got, tid)
    for tid, actions, want in EXTRA:
        got = mk(actions).run(tid)
        n += 1
        if got != want:
            fails += 1
            print("EXTRA expected", want, "got", got, tid, [a[0] for a in actions])
    # robustness: malformed input never raises
    for bad in [(None, None, None, None), ({}, {}, [], None), (PRE, "x", [], ""), (PRE, PRE, "x", 1)]:
        n += 1
        if verify("calendar/001", *bad) != "FAIL":
            fails += 1
            print("malformed input should FAIL", bad[:0])
    n += 1
    if verify("nope/000", PRE, PRE, [], "") != "FAIL":
        fails += 1
        print("unknown task should FAIL")
    print("%d checks, %d failures" % (n, fails))
    return fails


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
