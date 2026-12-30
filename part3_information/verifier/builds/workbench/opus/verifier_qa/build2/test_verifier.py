"""Hand-made episodes for verifier.py.

A tiny simulator applies tool calls to the seed state and writes `post` in the
format described by the environment owner ({columns, seed, new}; new rows without
id, sorted by content; a reused max id shows up under `seed`).

Run:  python3 test_verifier.py
"""

import copy
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import verifier  # noqa: E402

SPEC = os.path.join(HERE, "..", "spec")
PRE = json.load(open(os.path.join(SPEC, "pre_states", "state_000.json")))
TASKS = {t["task_id"]: t for t in json.load(open(os.path.join(SPEC, "tasks.json")))}

ID = verifier.ID_COL
TS = {"$type": "Timestamp", "value": "2023-11-30 00:00:00"}
CANON_STATUS = {"Qualified", "Won", "Lost", "Lead", "Proposal"}
CANON_LIST = {"Backlog", "In Progress", "In Review", "Completed"}
CANON_BOARD = {"Back end", "Front end", "Design"}


class Env:
    def __init__(self, pre):
        self.pre = pre
        self.tables = {}
        self.seed_ids = {}
        for t in verifier.MAIN_TABLES:
            self.tables[t] = {k: dict(v) for k, v in pre[t]["seed"].items()}
            self.seed_ids[t] = set(pre[t]["seed"])
        self.plots = []
        self.trace = []

    def _new_id(self, t):
        ids = [int(k) for k in self.tables[t]]
        return str((max(ids) + 1) if ids else 0).zfill(8)

    def call(self, tool, **args):
        dom, name = tool.split(".")
        fn = getattr(self, name)
        try:
            res = fn(**args)
            ok, err = True, None
        except Exception as e:  # tool error
            res, ok, err = None, False, str(e)
        self.trace.append({"tool": tool, "args": args, "ok": ok, "result": res, "error": err})
        return res

    # calendar
    def create_event(self, event_name, participant_email, event_start, duration):
        eid = self._new_id(verifier.CAL)
        self.tables[verifier.CAL][eid] = {
            "event_id": eid, "event_name": event_name,
            "participant_email": participant_email.lower(),
            "event_start": event_start, "duration": str(duration)}
        return eid

    def delete_event(self, event_id):
        if event_id not in self.tables[verifier.CAL]:
            return "Event not found."
        del self.tables[verifier.CAL][event_id]
        return "Event deleted successfully."

    def update_event(self, event_id, field, new_value):
        if event_id not in self.tables[verifier.CAL]:
            return "Event not found."
        self.tables[verifier.CAL][event_id][field] = str(new_value)
        return "Event updated successfully."

    # email
    def _add_email(self, rec, subject, body):
        mid = self._new_id(verifier.EM)
        self.tables[verifier.EM][mid] = {
            "email_id": mid, "inbox/outbox": "outbox", "sender/recipient": rec.lower(),
            "subject": subject, "sent_datetime": TS, "body": body}

    def send_email(self, recipient, subject, body):
        self._add_email(recipient, subject, body)
        return "Email sent successfully."

    def reply_email(self, email_id, body):
        o = self.tables[verifier.EM].get(email_id)
        if o is None:
            return "Email not found."
        self._add_email(o["sender/recipient"], o["subject"], body)
        return "Email replied successfully."

    def forward_email(self, email_id, recipient):
        o = self.tables[verifier.EM].get(email_id)
        if o is None:
            return "Email not found."
        self._add_email(recipient, "FW: " + o["subject"], o["body"])
        return "Email forwarded successfully."

    def delete_email(self, email_id):
        if email_id not in self.tables[verifier.EM]:
            return "Email not found."
        del self.tables[verifier.EM][email_id]
        return "Email deleted successfully."

    # crm
    def update_customer(self, customer_id, field, new_value):
        if field == "status" and new_value not in CANON_STATUS:
            raise ValueError("invalid status")
        if customer_id not in self.tables[verifier.CRM]:
            return "Customer not found."
        self.tables[verifier.CRM][customer_id][field] = new_value
        return "Customer updated successfully."

    def delete_customer(self, customer_id):
        if customer_id not in self.tables[verifier.CRM]:
            return "Customer not found."
        del self.tables[verifier.CRM][customer_id]
        return "Customer deleted successfully."

    def add_customer(self, customer_name, assigned_to_email, status, **kw):
        cid = self._new_id(verifier.CRM)
        row = {c: None for c in self.pre[verifier.CRM]["columns"]}
        row.update(customer_id=cid, customer_name=customer_name,
                   assigned_to_email=assigned_to_email, status=status, **kw)
        self.tables[verifier.CRM][cid] = row
        return cid

    # pm
    def create_task(self, task_name, assigned_to_email, list_name, due_date, board):
        if list_name not in CANON_LIST or board not in CANON_BOARD:
            raise ValueError("invalid list/board")
        tid = self._new_id(verifier.PM)
        self.tables[verifier.PM][tid] = {
            "task_id": tid, "task_name": task_name, "assigned_to_email": assigned_to_email,
            "list_name": list_name, "due_date": due_date, "board": board}
        return tid

    def update_task(self, task_id, field, new_value):
        if field == "list_name" and new_value not in CANON_LIST:
            raise ValueError("invalid list")
        if task_id not in self.tables[verifier.PM]:
            return "Task not found."
        self.tables[verifier.PM][task_id][field] = new_value
        return "Task updated successfully."

    def delete_task(self, task_id):
        if task_id not in self.tables[verifier.PM]:
            return "Task not found."
        del self.tables[verifier.PM][task_id]
        return "Task deleted successfully."

    # analytics / reads
    def create_plot(self, time_min, time_max, value_to_plot, plot_type="line"):
        p = f"plots/{time_min}_{time_max}_{value_to_plot}_{plot_type}.png"
        self.plots.append(p)
        return p

    def search_emails(self, **kw):
        return []

    def post(self):
        out = copy.deepcopy(self.pre)
        for t in verifier.MAIN_TABLES:
            seed, new = {}, []
            for k, row in self.tables[t].items():
                if k in self.seed_ids[t]:
                    seed[k] = row
                else:
                    r = {c: v for c, v in row.items() if c != ID[t]}
                    new.append(r)
            new.sort(key=lambda r: json.dumps(r, sort_keys=True))
            out[t] = {"columns": self.pre[t]["columns"], "seed": seed, "new": new}
        out["plots_data"] = {"columns": ["file_path"], "file_paths": list(self.plots)}
        return out


def run(task_id, calls):
    env = Env(PRE)
    for tool, args in calls:
        env.call(tool, **args)
    return verifier.verify(task_id, PRE, env.post(), env.trace, "done")


C, E, R, P = "calendar.", "email.", "customer_relationship_manager.", "project_management."
FREE = "2023-12-01 13:00:00"


def ev(name, email, start, dur="30"):
    return (C + "create_event", dict(event_name=name, participant_email=email, event_start=start, duration=dur))


def de(i):
    return (C + "delete_event", dict(event_id=i))


def ue(i, f, v):
    return (C + "update_event", dict(event_id=i, field=f, new_value=v))


def uc(i, f, v):
    return (R + "update_customer", dict(customer_id=i, field=f, new_value=v))


def ut(i, f, v):
    return (P + "update_task", dict(task_id=i, field=f, new_value=v))


def ct(name, email, lst, due, board):
    return (P + "create_task", dict(task_name=name, assigned_to_email=email, list_name=lst, due_date=due, board=board))


def send(rec, subj, body):
    return (E + "send_email", dict(recipient=rec, subject=subj, body=body))


def fwd(i, rec):
    return (E + "forward_email", dict(email_id=i, recipient=rec))


def rep(i, body):
    return (E + "reply_email", dict(email_id=i, body=body))


def dm(i):
    return (E + "delete_email", dict(email_id=i))


BODY028 = ("Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
           "When are you free?\n\nThanks,\n\nSam")

GOLDEN = {
    "calendar/001": [de("00000256")],
    "calendar/016": [ue("00000185", "event_name", "feedback discussion")],
    "calendar/021": [ue("00000062", "event_start", "2023-12-04 16:00:00")],
    "calendar/030": [de("00000091")],
    "calendar/038": [de("00000121")],
    "calendar/039": [de("00000047")],
    "calendar/060": [],
    "calendar/064": [ev("catch-up", "amir.ali@atlas.com", FREE)],
    "calendar/069": [ev("catch-up", "carlos.rodriguez@atlas.com", FREE)],
    "calendar/071": [de("00000165"), de("00000091")],
    "calendar/078": [],
    "calendar/093": [de("00000082")],
    "customer_relationship_manager/004": [uc("00000107", "status", "Won")],
    "customer_relationship_manager/008": [uc("00000027", "status", "Won")],
    "customer_relationship_manager/009": [uc("00000007", "status", "Lead")],
    "customer_relationship_manager/019": [(R + "delete_customer", dict(customer_id="00000052"))],
    "customer_relationship_manager/039": [uc("00000193", "assigned_to_email", "sofia.santos@atlas.com")],
    "customer_relationship_manager/042": [],
    "customer_relationship_manager/047": [uc(i, "assigned_to_email", "sofia.santos@atlas.com")
                                          for i in ("00000034", "00000110", "00000177")],
    "customer_relationship_manager/052": [uc("00000027", "assigned_to_email", "raj.patel@atlas.com")],
    "customer_relationship_manager/063": [],
    "customer_relationship_manager/071": [],
    "customer_relationship_manager/077": [],
    "customer_relationship_manager/078": [uc(i, "status", "Lost")
                                          for i in ("00000088", "00000132", "00000058", "00000195")],
    "email/014": [dm("00000066")],
    "email/017": [dm("00000070"), dm("00000479")],
    "email/028": [send("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", BODY028)],
    "email/037": [rep("00000001", "Thanks for the update - I will get back to you tomorrow.")],
    "email/049": [fwd("00000308", "carlos.rodriguez@atlas.com")],
    "email/054": [fwd("00000349", "raj.patel@atlas.com")],
    "email/056": [fwd("00000415", "yuki.tanaka@atlas.com")],
    "email/068": [fwd("00000429", "anaya.patel@atlas.com")],
    "email/069": [fwd("00000206", "raj.patel@atlas.com")],
    "email/072": [fwd("00000412", "dmitri.ivanov@atlas.com"), fwd("00000412", "yuki.tanaka@atlas.com")],
    "email/082": [rep("00000211", "Got it, thank you!")],
    "email/086": [rep("00000188", "Got it, thank you!")],
    "multi_domain/020": [ev("Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com",
                            "2023-12-11 12:00:00", "90")],
    "multi_domain/044": [ev("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00")],
    "multi_domain/051": [send("fatima.khan@atlas.com", "Catch up soon?",
                              "We haven't caught up in a while - can you send some availability over next week?")],
    "multi_domain/056": [],
    "multi_domain/071": [send("kofi.mensah@atlas.com", "Overdue tasks",
                              "You have a few overdue tasks - can you update me on them?")],
    "multi_domain/084": [ev("Catch up on overdue tasks", "olga.petrova@atlas.com", FREE)],
    "multi_domain/089": [],
    "multi_domain/096": [send("jinsoo.kim@atlas.com", "Update on average session duration",
                              "I noticed average session duration was less than 41 - can you update me?")],
    "multi_domain/109": [ev("Discuss engaged users", "nadia.moreau@atlas.com", FREE)],
    "multi_domain/120": [ct("Improve average session duration", "nia.johnson@atlas.com", "Backlog",
                            "2023-12-08", "Front end")],
    "multi_domain/121": [ct("Improve average session duration", "nia.johnson@atlas.com", "Backlog",
                            "2023-12-01", "Front end")],
    "multi_domain/201": [ct("Improve total visits", "kofi.mensah@atlas.com", "Backlog", "2023-12-08", "Front end"),
                         ev("Discuss total visits", "kofi.mensah@atlas.com", FREE)],
    "project_management/012": [ct("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "Backlog",
                                  "2023-12-04", "Front end")],
    "project_management/019": [ct("Fix bug in user authentication module", "yuki.tanaka@atlas.com", "Backlog",
                                  "2023-12-06", "Front end")],
    "project_management/033": [ut("00000035", "list_name", "Completed")],
    "project_management/034": [ut(i, "list_name", "Completed")
                               for i in ("00000249", "00000272", "00000280", "00000296")],
    "project_management/035": [ut("00000035", "list_name", "Completed")],
    "project_management/045": [],
    "project_management/048": [ut("00000137", "assigned_to_email", "yuki.tanaka@atlas.com")],
    "project_management/054": [ut(i, "list_name", "Backlog") for i in ("00000214", "00000267")],
    "project_management/058": [],
    "project_management/072": [ut("00000162", "assigned_to_email", "olga.petrova@atlas.com")],
    "project_management/073": [ut("00000122", "assigned_to_email", "nia.johnson@atlas.com")],
    "project_management/078": [ut("00000066", "assigned_to_email", "kofi.mensah@atlas.com")],
}

ORIG = PRE["emails"]["seed"]

# (task_id, calls, expected verdict, label)
CASES = [
    # --- leniency that must PASS ---
    ("calendar/016", [ue("00000185", "event_name", "Feedback Discussion ")], "PASS", "unquoted name ci"),
    ("calendar/016", [ue("00000185", "event_name", "x"), ue("00000185", "event_name", "feedback discussion")],
     "PASS", "intermediate edit"),
    ("calendar/064", [ev("catch-up", "Amir.Ali@atlas.com", FREE, 30)], "PASS", "int duration + email case"),
    ("calendar/064", [ev("catch-up", "amir.ali@atlas.com", FREE), ev("catch-up", "amir.ali@atlas.com", FREE),
                      de("00000301")], "PASS", "duplicate event deleted"),
    ("calendar/060", [(E + "search_emails", {"query": "sofia"})], "PASS", "reads only"),
    ("calendar/060", [], "PASS", "no-op"),
    ("multi_domain/121", [ct("Improve average session duration", "Nia.Johnson@atlas.com", "Backlog",
                             "2023-12-01", "Front end")], "PASS", "next friday = 12-01"),
    ("multi_domain/201", [ct("Improve total visits", "kofi.mensah@atlas.com", "backlog", "2023-12-08", "Front end"),
                          ct("Improve total visits", "kofi.mensah@atlas.com", "Backlog", "2023-12-08", "Front end"),
                          ev("Discuss total visits", "kofi.mensah@atlas.com", FREE)], "PASS", "rejected bad enum"),
    ("email/037", [send("raj.patel@atlas.com", "RE: re: Update on IT Systems Update Briefing",
                        "Thanks for the update - I will get back to you tomorrow.")], "PASS", "composed reply"),
    ("email/054", [send("raj.patel@atlas.com", "Fwd: Task Update on Add animation to form submission button",
                        "Hi Raj, see below.\n\n" + ORIG["00000349"]["body"])], "PASS", "composed forward w/ note"),
    ("email/072", [fwd("00000412", "dmitri.ivanov@atlas.com"), fwd("00000500", "yuki.tanaka@atlas.com")],
     "PASS", "forward outbox copy"),
    ("email/028", [send("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", "  " + BODY028 + "\n")],
     "PASS", "outer whitespace"),
    ("project_management/012", [ct("create wireframe for dashboard", "jinsoo.kim@atlas.com", "Backlog",
                                   "2023-12-04", "Front end")], "PASS", "task name ci"),
    # --- must FAIL ---
    ("calendar/001", [de("00000100")], "FAIL", "wrong event"),
    ("calendar/001", [de("00000256"), de("00000100")], "FAIL", "extra deletion"),
    ("calendar/060", [ev("catch-up", "sofia.santos@atlas.com", FREE)], "FAIL", "scheduled though met"),
    ("calendar/064", [ev("Catch-up", "amir.ali@atlas.com", FREE)], "FAIL", "quoted name case"),
    ("calendar/064", [ev("catch-up", "amir.ali@atlas.com", "2023-12-01T13:00:00")], "FAIL", "ISO time"),
    ("calendar/064", [ev("catch-up", "amir.ali@atlas.com", FREE, "30.0")], "FAIL", "30.0 duration"),
    ("calendar/064", [ev("catch-up", "amir.ali@atlas.com", "2023-12-01 17:00:00")], "FAIL", "not first slot"),
    ("calendar/064", [ev("catch-up", "amir.ali@atlas.com", FREE), ev("catch-up", "amir.ali@atlas.com", FREE)],
     "FAIL", "duplicate left"),
    ("calendar/064", [ev("catch-up", "amir.ali@atlas.com", FREE),
                      send("amir.ali@atlas.com", "catch-up", "Booked a catch-up")], "FAIL", "extra confirmation"),
    ("calendar/021", [de("00000062"), ev("performance evaluation", "yuki.tanaka@atlas.com",
                                         "2023-12-04 16:00:00", "120")], "FAIL", "delete+recreate"),
    ("calendar/021", [ue("00000062", "event_start", "2023-12-04 16:00:00"), ue("00000062", "duration", "90")],
     "FAIL", "extra field change"),
    ("calendar/016", [ue("00000185", "event_name", "feedback discussion"),
                      ue("00000185", "duration", "60"), ue("00000185", "duration", "30 ")], "FAIL", "restored differently"),
    ("calendar/071", [de("00000165")], "FAIL", "partial"),
    ("calendar/001", [de("00000256"), (("analytics.create_plot"),
                                       dict(time_min="2023-11-01", time_max="2023-11-29",
                                            value_to_plot="total_visits"))], "FAIL", "plot"),
    ("customer_relationship_manager/004", [uc("00000107", "status", "won")], "FAIL", "rejected enum only"),
    ("customer_relationship_manager/042", [uc("00000085", "assigned_to_email", "lena.schmidt@atlas.com")],
     "FAIL", "non-lead moved"),
    ("customer_relationship_manager/047", [uc(i, "assigned_to_email", "sofia.santos@atlas.com")
                                           for i in ("00000034", "00000110")], "FAIL", "missed one"),
    ("customer_relationship_manager/019", [(R + "delete_customer", dict(customer_id="00000052")),
                                           (R + "add_customer", dict(customer_name="X", assigned_to_email="raj.patel@atlas.com",
                                                                    status="Lead"))], "FAIL", "extra customer"),
    ("email/014", [dm("00000066"), dm("00000183")], "FAIL", "too many deleted"),
    ("email/017", [dm("00000479")], "FAIL", "missed 11-26 email"),
    ("email/028", [send("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis",
                        BODY028.replace("\n", "\\n"))], "FAIL", "literal backslash-n"),
    ("email/028", [send("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis",
                        BODY028.replace("\n\n", "\n"))], "FAIL", "single breaks"),
    ("email/028", [send("dmitri.ivanov@atlas.com", "update on product launch analysis", BODY028)],
     "FAIL", "quoted subject case"),
    ("email/028", [send("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", BODY028 + "\n\nBest"),
                   ], "FAIL", "added signature"),
    ("email/028", [send("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", "draft"),
                   dm("00000500"),
                   send("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", BODY028)],
     "FAIL", "sent then deleted"),
    ("email/028", [send("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", BODY028),
                   send("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", BODY028),
                   dm("00000501")], "FAIL", "duplicate deleted"),
    ("email/037", [rep("00000001", "Thanks for the update - I will get back to you tomorrow. Best, Sam")],
     "FAIL", "reply signature"),
    ("email/037", [send("raj.patel@atlas.com", "Re: IT Systems",
                        "Thanks for the update - I will get back to you tomorrow.")], "FAIL", "reply subject"),
    ("email/049", [], "FAIL", "nothing forwarded"),
    ("email/054", [fwd("00000226", "raj.patel@atlas.com")], "FAIL", "not latest"),
    ("email/054", [send("raj.patel@atlas.com", "FW: Task Update on Add animation to form submission button",
                        "Leila says the animation is done.")], "FAIL", "summarised forward"),
    ("email/054", [send("raj.patel@atlas.com", "FW: Task Update on Add animation to form submission button",
                        ORIG["00000349"]["body"] + "\n\n" + ORIG["00000226"]["body"])], "FAIL",
     "note reproduces other body"),
    ("email/069", [fwd("00000444", "raj.patel@atlas.com")], "FAIL", "earlier olga email"),
    ("email/072", [fwd("00000412", "dmitri.ivanov@atlas.com, yuki.tanaka@atlas.com")], "FAIL", "one row two rcpts"),
    ("email/086", [rep("00000291", "Got it, thank you!")], "FAIL", "pre-midnight amir email"),
    ("multi_domain/056", [send("yuki.tanaka@atlas.com", "Catch up soon?",
                               "We haven't caught up in a while - can you send some availability over next week?")],
     "FAIL", "condition false"),
    ("multi_domain/071", [send("kofi.mensah@atlas.com", "Good work this sprint",
                               "Nice work keeping on top of your tasks this sprint!")], "FAIL", "wrong branch"),
    ("multi_domain/089", [ev("Catch up on overdue tasks", "carlos.rodriguez@atlas.com", FREE)], "FAIL",
     "due-today treated overdue"),
    ("multi_domain/109", [], "FAIL", "condition true, no meeting"),
    ("multi_domain/120", [ct("Improve average session duration", "leila.azizi@atlas.com", "Backlog",
                             "2023-12-08", "Front end")], "FAIL", "wrong assignee"),
    ("multi_domain/201", [ct("Improve total visits", "kofi.mensah@atlas.com", "Backlog", "2023-12-08", "Front end")],
     "FAIL", "missing meeting"),
    ("project_management/012", [ct("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "Backlog",
                                   "2023-12-04", "Design")], "FAIL", "wrong board"),
    ("project_management/054", [ut(i, "list_name", "Backlog") for i in ("00000214", "00000267", "00000203")],
     "FAIL", "in-review moved"),
    ("project_management/072", [ut("00000103", "assigned_to_email", "olga.petrova@atlas.com")], "FAIL",
     "completed task"),
]


def extra_checks():
    """Representation variants and id-reuse paths."""
    fails = 0

    def check(label, got, exp):
        nonlocal fails
        if got != exp:
            print(f"EXTRA [{label}]: expected {exp}, got {got}")
            fails += 1

    # seed timestamps wrapped as Timestamp objects in post
    env = Env(PRE)
    for tool, args in GOLDEN["email/014"]:
        env.call(tool, **args)
    post = env.post()
    for r in post["emails"]["seed"].values():
        r["sent_datetime"] = {"$type": "Timestamp", "value": r["sent_datetime"].replace(" ", "T")}
    check("ts-wrapped", verifier.verify("email/014", PRE, post, env.trace, None), "PASS")

    # new rows carrying a null id column
    env = Env(PRE)
    for tool, args in GOLDEN["calendar/064"]:
        env.call(tool, **args)
    post = env.post()
    for r in post["calendar_events"]["new"]:
        r["event_id"] = None
    check("null-id-new", verifier.verify("calendar/064", PRE, post, env.trace, None), "PASS")

    # trace None on a no-op task
    check("trace-none", verifier.verify("calendar/060", PRE, copy.deepcopy(PRE), None, None), "PASS")

    # delete max-id seed event and recreate identically -> id reused -> FAIL
    env = Env(PRE)
    row = PRE["calendar_events"]["seed"]["00000299"]
    env.call("calendar.delete_event", event_id="00000299")
    env.call("calendar.create_event", event_name=row["event_name"], participant_email=row["participant_email"],
             event_start=row["event_start"], duration=row["duration"])
    post = env.post()
    assert post["calendar_events"]["seed"]["00000299"] == row
    check("recreate-same-id", verifier.verify("calendar/060", PRE, post, env.trace, None), "FAIL")

    # delete max-id email (wrong) then send -> reused id appears under seed -> FAIL
    env = Env(PRE)
    env.call("email.delete_email", email_id="00000499")
    for tool, args in GOLDEN["email/028"]:
        env.call(tool, **args)
    check("email-reuse", verifier.verify("email/028", PRE, env.post(), env.trace, None), "FAIL")

    # reused email id judged as new: delete 499 + send in a task that wants only the send would fail,
    # but a correct send whose row is listed under seed (reuse) after an unrelated failed delete passes
    env = Env(PRE)
    env.call("email.delete_email", email_id="00009999")  # not found, harmless
    for tool, args in GOLDEN["email/028"]:
        env.call(tool, **args)
    check("failed-delete-harmless", verifier.verify("email/028", PRE, env.post(), env.trace, None), "PASS")

    # tool error entries (ok false) are ignored
    env = Env(PRE)
    env.trace.append({"tool": "email.send_email", "args": {}, "ok": False, "result": None, "error": "boom"})
    for tool, args in GOLDEN["email/028"]:
        env.call(tool, **args)
    check("ok-false-send", verifier.verify("email/028", PRE, env.post(), env.trace, None), "PASS")

    # a delete that silently failed (odd message) leaves the row untouched -> still PASS
    trace = [{"tool": "calendar.delete_event", "args": {"event_id": "00000256"}, "ok": True,
              "result": "Nothing happened.", "error": None}]
    check("odd-failed-delete", verifier.verify("calendar/060", PRE, copy.deepcopy(PRE), trace, None), "PASS")

    # recreate with same id when create results carry no id -> fallback still catches it
    env = Env(PRE)
    row = PRE["project_tasks"]["seed"]["00000299"]
    env.call("project_management.delete_task", task_id="00000299")
    env.call("project_management.create_task", task_name=row["task_name"], assigned_to_email=row["assigned_to_email"],
             list_name=row["list_name"], due_date=row["due_date"], board=row["board"])
    for e in env.trace:
        if e["tool"].endswith("create_task"):
            e["result"] = "Task created successfully."
    check("recreate-no-id-result", verifier.verify("project_management/045", PRE, env.post(), env.trace, None), "FAIL")

    # directory / analytics tampering
    post = copy.deepcopy(PRE)
    post["analytics_data"] = {"rows": 999, "sha256": "x"}
    check("analytics-changed", verifier.verify("calendar/060", PRE, post, [], None), "FAIL")
    return fails


def main():
    fails = 0
    missing = set(TASKS) - set(GOLDEN)
    if missing:
        print("tasks without golden episode:", sorted(missing))
        fails += 1
    t0 = time.time()
    n = 0
    for tid, calls in GOLDEN.items():
        got = run(tid, calls)
        n += 1
        if got != "PASS":
            print("GOLDEN FAIL", tid)
            fails += 1
        # every golden episode must fail on a no-op unless the task is a no-op
        if calls:
            if run(tid, []) != "FAIL":
                print("NOOP PASSED", tid)
                fails += 1
    for tid, calls, exp, label in CASES:
        got = run(tid, calls)
        n += 1
        if got != exp:
            print(f"CASE {tid} [{label}]: expected {exp}, got {got}")
            fails += 1
    # cross-check: golden of one task must not pass another task (unless both no-op)
    for a, ca in GOLDEN.items():
        for b, cb in GOLDEN.items():
            if a == b or not (ca or cb):
                continue
            if ca == cb or {a, b} == {"multi_domain/120", "multi_domain/121"}:
                continue
            if run(b, ca) == "PASS":
                print("CROSS PASS", a, "->", b)
                fails += 1
    # malformed input never raises
    for bad in [(None, None, None, None), (PRE, {}, [], None), (PRE, PRE, "x", None), (PRE, PRE, [1, None], None)]:
        assert verifier.verify("calendar/001", *bad) == "FAIL"
    assert verifier.verify("nope/000", PRE, PRE, [], None) == "FAIL"
    fails += extra_checks()
    dt = time.time() - t0
    print(f"{n} episodes + cross checks in {dt:.2f}s; failures: {fails}")
    return fails


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
