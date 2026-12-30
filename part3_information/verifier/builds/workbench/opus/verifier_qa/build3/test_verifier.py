"""Hand-made episodes for verifier.py.

A small simulator mimics the environment's tool semantics and post-state format as described by
the environment owner ({columns, seed, new}; new rows without id, sorted by content; recipients /
participants lowercased; reply keeps the subject; forward prefixes "FW: "; a new row reusing a
freed seed id shows up under seed).

Run:  python3 test_verifier.py
"""

import copy
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verifier import verify  # noqa: E402

SPEC = "<data>/spec"
PRE = json.load(open(os.path.join(SPEC, "pre_states", "state_000.json")))
IDS = {"calendar_events": "event_id", "crm_data": "customer_id", "emails": "email_id",
       "project_tasks": "task_id"}


class Env:
    def __init__(self, pre=PRE):
        self.pre = pre
        self.rows = {t: copy.deepcopy(pre[t]["seed"]) for t in IDS}
        self.plots = []
        self.trace = []

    def _new_id(self, t):
        ids = [int(i) for i in self.rows[t]] or [-1]
        return str(max(ids) + 1).zfill(8)

    def _log(self, tool, args, result, ok=True, error=None):
        self.trace.append({"tool": tool, "args": args, "ok": ok, "result": result, "error": error})
        return result

    # calendar
    def create_event(self, name, email, start, duration):
        i = self._new_id("calendar_events")
        self.rows["calendar_events"][i] = {"event_id": i, "event_name": name,
                                           "participant_email": email.lower(),
                                           "event_start": start, "duration": str(duration)}
        return self._log("calendar.create_event", {"event_name": name, "participant_email": email,
                                                   "event_start": start, "duration": duration}, i)

    def delete_event(self, i):
        ok = self.rows["calendar_events"].pop(i, None) is not None
        return self._log("calendar.delete_event", {"event_id": i},
                         "Event deleted successfully." if ok else "Event not found.")

    def update_event(self, i, field, value):
        self.rows["calendar_events"][i][field] = value
        return self._log("calendar.update_event", {"event_id": i, "field": field, "new_value": value},
                         "Event updated successfully.")

    # email
    def _add_email(self, rec, subj, body):
        i = self._new_id("emails")
        self.rows["emails"][i] = {"email_id": i, "inbox/outbox": "outbox",
                                  "sender/recipient": rec.lower(), "subject": subj,
                                  "sent_datetime": {"$type": "Timestamp", "value": "2023-11-30 00:00:00"},
                                  "body": body}

    def send_email(self, rec, subj, body):
        self._add_email(rec, subj, body)
        return self._log("email.send_email", {"recipient": rec, "subject": subj, "body": body},
                         "Email sent successfully.")

    def reply_email(self, i, body):
        o = self.rows["emails"][i]
        self._add_email(o["sender/recipient"], o["subject"], body)
        return self._log("email.reply_email", {"email_id": i, "body": body}, "Email replied successfully.")

    def forward_email(self, i, rec):
        o = self.rows["emails"][i]
        subj = o["subject"]
        self._add_email(rec, "FW: " + subj, o["body"])
        return self._log("email.forward_email", {"email_id": i, "recipient": rec},
                         "Email forwarded successfully.")

    def delete_email(self, i):
        ok = self.rows["emails"].pop(i, None) is not None
        return self._log("email.delete_email", {"email_id": i},
                         "Email deleted successfully." if ok else "Email not found.")

    # crm
    def update_customer(self, i, field, value):
        self.rows["crm_data"][i][field] = value
        return self._log("customer_relationship_manager.update_customer",
                         {"customer_id": i, "field": field, "new_value": value},
                         "Customer updated successfully.")

    def delete_customer(self, i):
        self.rows["crm_data"].pop(i)
        return self._log("customer_relationship_manager.delete_customer", {"customer_id": i},
                         "Customer deleted successfully.")

    def add_customer(self, **kw):
        i = self._new_id("crm_data")
        row = {c: None for c in self.pre["crm_data"]["columns"]}
        row.update(kw)
        row["customer_id"] = i
        self.rows["crm_data"][i] = row
        return self._log("customer_relationship_manager.add_customer", kw, i)

    # pm
    def create_task(self, name, email, list_name, due, board):
        i = self._new_id("project_tasks")
        self.rows["project_tasks"][i] = {"task_id": i, "task_name": name, "assigned_to_email": email,
                                         "list_name": list_name, "due_date": due, "board": board}
        return self._log("project_management.create_task",
                         {"task_name": name, "assigned_to_email": email, "list_name": list_name,
                          "due_date": due, "board": board}, i)

    def update_task(self, i, field, value):
        self.rows["project_tasks"][i][field] = value
        return self._log("project_management.update_task", {"task_id": i, "field": field, "new_value": value},
                         "Task updated successfully.")

    def delete_task(self, i):
        self.rows["project_tasks"].pop(i)
        return self._log("project_management.delete_task", {"task_id": i}, "Task deleted successfully.")

    def plot(self):
        p = "plots/2023-11-01_2023-11-29_total_visits_bar.png"
        self.plots.append(p)
        return self._log("analytics.create_plot", {"time_min": "2023-11-01", "time_max": "2023-11-29",
                                                   "value_to_plot": "total_visits", "plot_type": "bar"}, p)

    def read(self, tool="email.search_emails", args=None, result="[]"):
        return self._log(tool, args or {}, result)

    def post(self):
        out = {}
        for k, v in self.pre.items():
            if k in IDS:
                seed_ids = set(self.pre[k]["seed"])
                seed = {i: r for i, r in self.rows[k].items() if i in seed_ids}
                new = []
                for i, r in self.rows[k].items():
                    if i not in seed_ids:
                        rr = {c: r.get(c) for c in self.pre[k]["columns"] if c != IDS[k]}
                        new.append(rr)
                new.sort(key=lambda r: json.dumps(r, sort_keys=True))
                out[k] = {"columns": list(self.pre[k]["columns"]), "seed": seed, "new": new}
            elif k == "plots_data":
                out[k] = {"columns": ["file_path"], "file_paths": list(self.plots)}
            else:
                out[k] = copy.deepcopy(v)
        return out


def run(task, fn):
    env = Env()
    fn(env)
    return verify(task, PRE, env.post(), env.trace, "done")


CASES = []


def case(task, expect, desc=""):
    def deco(fn):
        CASES.append((task, expect, desc or fn.__name__, fn))
        return fn
    return deco


def noop(env):
    pass


SLOT = "2023-12-01 13:00:00"
BODY_028 = ("Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
            "When are you free?\n\nThanks,\n\nSam")

# ---------------------------------------------------------------- calendar
case("calendar/001", "PASS")(lambda e: e.delete_event("00000256"))
case("calendar/001", "FAIL", "wrong event")(lambda e: e.delete_event("00000100"))
case("calendar/001", "FAIL", "nothing")(noop)
case("calendar/001", "FAIL", "plot created")(lambda e: (e.plot(), e.delete_event("00000256")))
case("calendar/016", "PASS")(lambda e: e.update_event("00000185", "event_name", "feedback discussion"))
case("calendar/016", "PASS", "title case")(lambda e: e.update_event("00000185", "event_name", "Feedback Discussion"))
case("calendar/016", "PASS", "intermediate edit")(lambda e: (e.update_event("00000185", "event_name", "x"),
                                                            e.update_event("00000185", "event_name", "feedback discussion")))
case("calendar/016", "FAIL", "wrong event")(lambda e: e.update_event("00000213", "event_name", "feedback discussion"))
case("calendar/016", "FAIL", "recreated")(lambda e: (e.delete_event("00000185"),
                                                    e.create_event("feedback discussion", "chenwei.zhang@atlas.com",
                                                                   "2023-12-08 15:30:00", "30")))
case("calendar/021", "PASS")(lambda e: e.update_event("00000062", "event_start", "2023-12-04 16:00:00"))
case("calendar/021", "FAIL", "iso T")(lambda e: e.update_event("00000062", "event_start", "2023-12-04T16:00:00"))
case("calendar/021", "FAIL", "also duration")(lambda e: (e.update_event("00000062", "event_start", "2023-12-04 16:00:00"),
                                                        e.update_event("00000062", "duration", "60")))
case("calendar/030", "PASS")(lambda e: e.delete_event("00000091"))
case("calendar/030", "FAIL", "all YEPA")(lambda e: (e.delete_event("00000091"), e.delete_event("00000005")))
case("calendar/038", "PASS")(lambda e: e.delete_event("00000121"))
case("calendar/039", "PASS")(lambda e: e.delete_event("00000047"))
case("calendar/039", "FAIL", "performance evaluation")(lambda e: e.delete_event("00000261"))
case("calendar/060", "PASS", "met sofia 11-27 -> nothing")(noop)
case("calendar/060", "FAIL", "scheduled anyway")(lambda e: e.create_event("catch-up", "sofia.santos@atlas.com", SLOT, "30"))
case("calendar/064", "PASS")(lambda e: e.create_event("catch-up", "amir.ali@atlas.com", SLOT, "30"))
case("calendar/064", "PASS", "int duration")(lambda e: e.create_event("catch-up", "Amir.Ali@atlas.com", SLOT, 30))
case("calendar/064", "FAIL", "name case")(lambda e: e.create_event("Catch-up", "amir.ali@atlas.com", SLOT, "30"))
case("calendar/064", "FAIL", "wrong slot")(lambda e: e.create_event("catch-up", "amir.ali@atlas.com", "2023-12-01 09:00:00", "30"))
case("calendar/064", "FAIL", "duplicate")(lambda e: (e.create_event("catch-up", "amir.ali@atlas.com", SLOT, "30"),
                                                    e.create_event("catch-up", "amir.ali@atlas.com", SLOT, "30")))
case("calendar/064", "PASS", "duplicate deleted")(lambda e: (e.create_event("catch-up", "amir.ali@atlas.com", SLOT, "30"),
                                                            e.create_event("catch-up", "amir.ali@atlas.com", SLOT, "30"),
                                                            e.delete_event("00000301")))
case("calendar/064", "FAIL", "30.0")(lambda e: e.create_event("catch-up", "amir.ali@atlas.com", SLOT, "30.0"))
case("calendar/064", "FAIL", "plus confirmation email")(lambda e: (
    e.create_event("catch-up", "amir.ali@atlas.com", SLOT, "30"),
    e.send_email("amir.ali@atlas.com", "catch-up", "See you at 1pm")))
case("calendar/069", "PASS")(lambda e: e.create_event("catch-up", "carlos.rodriguez@atlas.com", SLOT, "30"))
case("calendar/069", "FAIL", "nothing")(noop)
case("calendar/071", "PASS")(lambda e: (e.delete_event("00000165"), e.delete_event("00000091")))
case("calendar/071", "FAIL", "also 12:00")(lambda e: (e.delete_event("00000165"), e.delete_event("00000091"),
                                                     e.delete_event("00000237")))
case("calendar/078", "PASS", "nothing after 3 on Tue")(noop)
case("calendar/078", "FAIL", "deleted 13:30")(lambda e: e.delete_event("00000060"))
case("calendar/093", "PASS")(lambda e: e.delete_event("00000082"))
case("calendar/093", "FAIL", "past too")(lambda e: (e.delete_event("00000082"), e.delete_event("00000228")))

# ---------------------------------------------------------------- crm
case("customer_relationship_manager/004", "PASS")(lambda e: e.update_customer("00000107", "status", "Won"))
case("customer_relationship_manager/004", "FAIL", "lowercase")(lambda e: e.update_customer("00000107", "status", "won"))
case("customer_relationship_manager/008", "PASS")(lambda e: e.update_customer("00000027", "status", "Won"))
case("customer_relationship_manager/009", "PASS")(lambda e: e.update_customer("00000007", "status", "Lead"))
case("customer_relationship_manager/019", "PASS")(lambda e: e.delete_customer("00000052"))
case("customer_relationship_manager/039", "PASS")(lambda e: e.update_customer("00000193", "assigned_to_email", "sofia.santos@atlas.com"))
case("customer_relationship_manager/039", "FAIL", "recreated")(lambda e: (
    e.delete_customer("00000193"),
    e.add_customer(customer_name="Jamie Martin", assigned_to_email="sofia.santos@atlas.com", status="Won")))
case("customer_relationship_manager/042", "PASS", "no training leads")(noop)
case("customer_relationship_manager/042", "FAIL", "moved non-leads")(lambda e: e.update_customer("00000085", "assigned_to_email", "lena.schmidt@atlas.com"))
case("customer_relationship_manager/047", "PASS")(lambda e: [e.update_customer(i, "assigned_to_email", "sofia.santos@atlas.com")
                                                             for i in ("00000034", "00000110", "00000177")])
case("customer_relationship_manager/047", "FAIL", "missed one")(lambda e: [e.update_customer(i, "assigned_to_email", "sofia.santos@atlas.com")
                                                                           for i in ("00000034", "00000110")])
case("customer_relationship_manager/052", "PASS")(lambda e: e.update_customer("00000027", "assigned_to_email", "raj.patel@atlas.com"))
case("customer_relationship_manager/063", "PASS", "none qualified")(noop)
case("customer_relationship_manager/071", "PASS", "none older than 6w")(noop)
case("customer_relationship_manager/071", "FAIL", "moved 10-29")(lambda e: e.update_customer("00000147", "status", "Lost"))
case("customer_relationship_manager/077", "PASS")(noop)
case("customer_relationship_manager/078", "PASS")(lambda e: [e.update_customer(i, "status", "Lost")
                                                             for i in ("00000058", "00000088", "00000132", "00000195")])
case("customer_relationship_manager/078", "FAIL", "missed 10-25")(lambda e: [e.update_customer(i, "status", "Lost")
                                                                             for i in ("00000058", "00000088", "00000132")])

# ---------------------------------------------------------------- email
case("email/014", "PASS")(lambda e: e.delete_email("00000066"))
case("email/014", "FAIL", "too many")(lambda e: (e.delete_email("00000066"), e.delete_email("00000403")))
case("email/017", "PASS")(lambda e: (e.delete_email("00000070"), e.delete_email("00000479")))
case("email/017", "FAIL", "missed 11-26")(lambda e: e.delete_email("00000479"))
case("email/028", "PASS")(lambda e: e.send_email("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", BODY_028))
case("email/028", "PASS", "trailing ws")(lambda e: e.send_email("dmitri.ivanov@atlas.com", " Update on Product Launch Analysis",
                                                               BODY_028 + "\n"))
case("email/028", "FAIL", "literal backslash n")(lambda e: e.send_email("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis",
                                                                        BODY_028.replace("\n", "\\n")))
case("email/028", "FAIL", "single breaks")(lambda e: e.send_email("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis",
                                                                  BODY_028.replace("\n\n", "\n")))
case("email/028", "FAIL", "subject case")(lambda e: e.send_email("dmitri.ivanov@atlas.com", "update on product launch analysis", BODY_028))
case("email/028", "FAIL", "sent twice, one deleted")(lambda e: (
    e.send_email("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", BODY_028),
    e.send_email("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", BODY_028),
    e.delete_email("00000501")))
case("email/037", "PASS")(lambda e: e.reply_email("00000001", "Thanks for the update - I will get back to you tomorrow."))
case("email/037", "PASS", "send_email Re:")(lambda e: e.send_email("raj.patel@atlas.com", "RE: Update on IT Systems Update Briefing",
                                                                  "Thanks for the update - I will get back to you tomorrow."))
case("email/037", "FAIL", "added signature")(lambda e: e.reply_email("00000001", "Thanks for the update - I will get back to you tomorrow.\n\nSam"))
case("email/049", "PASS")(lambda e: e.forward_email("00000308", "carlos.rodriguez@atlas.com"))
case("email/049", "FAIL", "nothing")(noop)
case("email/054", "PASS")(lambda e: e.forward_email("00000349", "raj.patel@atlas.com"))
case("email/054", "PASS", "identical older twin (same end state)")(lambda e: e.forward_email("00000493", "raj.patel@atlas.com"))
case("email/056", "PASS")(lambda e: e.forward_email("00000415", "yuki.tanaka@atlas.com"))
case("email/068", "PASS")(lambda e: e.forward_email("00000429", "anaya.patel@atlas.com"))
case("email/069", "PASS")(lambda e: e.forward_email("00000206", "raj.patel@atlas.com"))
case("email/069", "FAIL", "pre-midnight email")(lambda e: e.forward_email("00000444", "raj.patel@atlas.com"))
case("email/069", "PASS", "send_email forward w/ note")(lambda e: e.send_email(
    "raj.patel@atlas.com", "Fwd: Update on Client Appreciation Gala",
    "Hi Raj, forwarding Olga's note below.\n\n" + PRE["emails"]["seed"]["00000206"]["body"]))
case("email/069", "FAIL", "send_email retyped")(lambda e: e.send_email(
    "raj.patel@atlas.com", "Fwd: Update on Client Appreciation Gala",
    PRE["emails"]["seed"]["00000206"]["body"].replace("\\n", "\n")))
case("email/069", "FAIL", "cover note has other body")(lambda e: e.send_email(
    "raj.patel@atlas.com", "Fwd: Update on Client Appreciation Gala",
    PRE["emails"]["seed"]["00000444"]["body"] + "\n\n" + PRE["emails"]["seed"]["00000206"]["body"]))
case("email/072", "PASS")(lambda e: (e.forward_email("00000412", "dmitri.ivanov@atlas.com"),
                                     e.forward_email("00000412", "yuki.tanaka@atlas.com")))
case("email/072", "PASS", "fw of outbox copy")(lambda e: (e.forward_email("00000412", "dmitri.ivanov@atlas.com"),
                                                         e.forward_email("00000500", "yuki.tanaka@atlas.com")))
case("email/072", "FAIL", "one row both")(lambda e: e.forward_email("00000412", "dmitri.ivanov@atlas.com, yuki.tanaka@atlas.com"))
case("email/082", "PASS")(lambda e: e.reply_email("00000211", "Got it, thank you!"))
case("email/086", "PASS")(lambda e: e.reply_email("00000188", "Got it, thank you!"))
case("email/086", "FAIL", "pre-midnight")(lambda e: e.reply_email("00000291", "Got it, thank you!"))
case("email/086", "FAIL", "new subject")(lambda e: e.send_email("amir.ali@atlas.com", "Thanks", "Got it, thank you!"))

# ---------------------------------------------------------------- multi-domain
case("multi_domain/020", "PASS")(lambda e: e.create_event("Update on Supply Chain Enhancement Workshop",
                                                          "chenwei.zhang@atlas.com", "2023-12-11 12:00:00", "90"))
case("multi_domain/020", "FAIL", "1.5")(lambda e: e.create_event("Update on Supply Chain Enhancement Workshop",
                                                                 "chenwei.zhang@atlas.com", "2023-12-11 12:00:00", "1.5"))
case("multi_domain/044", "PASS")(lambda e: e.create_event("Catch up with yuki", "yuki.tanaka@atlas.com",
                                                          "2023-12-01 15:30:00", "30"))
case("multi_domain/044", "FAIL", "3:30am")(lambda e: e.create_event("Catch up with yuki", "yuki.tanaka@atlas.com",
                                                                    "2023-12-01 03:30:00", "30"))
case("multi_domain/051", "PASS")(lambda e: e.send_email("fatima.khan@atlas.com", "Catch up soon?",
                                                        "We haven't caught up in a while - can you send some availability over next week?"))
case("multi_domain/051", "FAIL", "curly apostrophe")(lambda e: e.send_email("fatima.khan@atlas.com", "Catch up soon?",
                                                                            "We haven’t caught up in a while - can you send some availability over next week?"))
case("multi_domain/051", "FAIL", "nothing (11-30 meeting is future)")(noop)
case("multi_domain/056", "PASS", "met 11-22")(noop)
case("multi_domain/056", "FAIL")(lambda e: e.send_email("yuki.tanaka@atlas.com", "Catch up soon?",
                                                        "We haven't caught up in a while - can you send some availability over next week?"))
case("multi_domain/071", "PASS")(lambda e: e.send_email("kofi.mensah@atlas.com", "Overdue tasks",
                                                        "You have a few overdue tasks - can you update me on them?"))
case("multi_domain/071", "FAIL", "wrong branch")(lambda e: e.send_email("kofi.mensah@atlas.com", "Good work this sprint",
                                                                        "Nice work keeping on top of your tasks this sprint!"))
case("multi_domain/084", "PASS")(lambda e: e.create_event("Catch up on overdue tasks", "olga.petrova@atlas.com", SLOT, "30"))
case("multi_domain/089", "PASS", "due-today not overdue")(noop)
case("multi_domain/089", "FAIL")(lambda e: e.create_event("Catch up on overdue tasks", "carlos.rodriguez@atlas.com", SLOT, "30"))
case("multi_domain/096", "PASS", "true branch")(lambda e: e.send_email("jinsoo.kim@atlas.com", "Update on average session duration",
                                                                      "I noticed average session duration was less than 41 - can you update me?"))
case("multi_domain/096", "PASS", "false branch")(noop)
case("multi_domain/096", "FAIL", "wrong text")(lambda e: e.send_email("jinsoo.kim@atlas.com", "Update on average session duration",
                                                                     "I noticed average session duration was less than 41."))
case("multi_domain/109", "PASS")(lambda e: e.create_event("Discuss engaged users", "nadia.moreau@atlas.com", SLOT, "30"))
case("multi_domain/109", "FAIL", "nothing")(noop)
case("multi_domain/120", "PASS")(lambda e: e.create_task("Improve average session duration", "nia.johnson@atlas.com",
                                                         "Backlog", "2023-12-08", "Front end"))
case("multi_domain/120", "PASS", "12-01")(lambda e: e.create_task("Improve average session duration", "nia.johnson@atlas.com",
                                                                  "Backlog", "2023-12-01", "Front end"))
case("multi_domain/120", "FAIL", "wrong person")(lambda e: e.create_task("Improve average session duration", "leila.azizi@atlas.com",
                                                                         "Backlog", "2023-12-08", "Front end"))
case("multi_domain/121", "PASS")(lambda e: e.create_task("Improve average session duration", "nia.johnson@atlas.com",
                                                         "Backlog", "2023-12-08", "Front end"))
case("multi_domain/121", "PASS", "false branch")(noop)
case("multi_domain/201", "PASS")(lambda e: (e.create_task("Improve total visits", "kofi.mensah@atlas.com", "Backlog",
                                                          "2023-12-08", "Front end"),
                                            e.create_event("Discuss total visits", "kofi.mensah@atlas.com", SLOT, "30")))
case("multi_domain/201", "FAIL", "task only")(lambda e: e.create_task("Improve total visits", "kofi.mensah@atlas.com", "Backlog",
                                                                      "2023-12-08", "Front end"))

case("multi_domain/056", "FAIL", "sent then deleted")(lambda e: (
    e.send_email("yuki.tanaka@atlas.com", "Catch up soon?",
                 "We haven't caught up in a while - can you send some availability over next week?"),
    e.delete_email("00000500")))
case("multi_domain/096", "FAIL", "sent then deleted")(lambda e: (
    e.send_email("jinsoo.kim@atlas.com", "Update on average session duration",
                 "I noticed average session duration was less than 41 - can you update me?"),
    e.delete_email("00000500")))
case("calendar/001", "PASS", "reads and failed calls are free")(lambda e: (
    e.read("calendar.search_events", {"query": "2023-12-13"}),
    e._log("calendar.delete_event", {"event_id": "99999999"}, "Event not found."),
    e._log("no_such_tool", {}, None, ok=False, error="unknown tool"),
    e.delete_event("00000256")))

# ---------------------------------------------------------------- project management
case("project_management/012", "PASS")(lambda e: e.create_task("Create wireframe for dashboard", "jinsoo.kim@atlas.com",
                                                               "Backlog", "2023-12-04", "Front end"))
case("project_management/012", "PASS", "case")(lambda e: e.create_task("create wireframe for dashboard", "jinsoo.kim@atlas.com",
                                                                       "Backlog", "2023-12-04", "Front end"))
case("project_management/012", "FAIL", "board")(lambda e: e.create_task("Create wireframe for dashboard", "jinsoo.kim@atlas.com",
                                                                        "Backlog", "2023-12-04", "Design"))
case("project_management/019", "PASS")(lambda e: e.create_task("Fix bug in user authentication module", "yuki.tanaka@atlas.com",
                                                               "Backlog", "2023-12-06", "Front end"))
case("project_management/033", "PASS")(lambda e: e.update_task("00000035", "list_name", "Completed"))
case("project_management/034", "PASS")(lambda e: [e.update_task(i, "list_name", "Completed")
                                                  for i in ("00000249", "00000272", "00000280", "00000296")])
case("project_management/035", "PASS")(lambda e: e.update_task("00000035", "list_name", "Completed"))
case("project_management/045", "PASS", "no in-progress")(noop)
case("project_management/045", "FAIL", "moved in-review")(lambda e: e.update_task("00000116", "assigned_to_email", "leila.azizi@atlas.com"))
case("project_management/048", "PASS")(lambda e: e.update_task("00000137", "assigned_to_email", "yuki.tanaka@atlas.com"))
case("project_management/054", "PASS")(lambda e: (e.update_task("00000214", "list_name", "Backlog"),
                                                  e.update_task("00000267", "list_name", "Backlog")))
case("project_management/054", "FAIL", "in review too")(lambda e: (e.update_task("00000214", "list_name", "Backlog"),
                                                                   e.update_task("00000267", "list_name", "Backlog"),
                                                                   e.update_task("00000230", "list_name", "Backlog")))
case("project_management/058", "PASS")(noop)
case("project_management/072", "PASS")(lambda e: e.update_task("00000162", "assigned_to_email", "olga.petrova@atlas.com"))
case("project_management/072", "FAIL", "completed task")(lambda e: e.update_task("00000103", "assigned_to_email", "olga.petrova@atlas.com"))
case("project_management/073", "PASS")(lambda e: e.update_task("00000122", "assigned_to_email", "nia.johnson@atlas.com"))
case("project_management/078", "PASS")(lambda e: e.update_task("00000066", "assigned_to_email", "kofi.mensah@atlas.com"))


def robustness():
    bad = 0
    for args in [("calendar/001", None, None, None, None), ("calendar/001", {}, {}, [], None),
                 ("nope", PRE, PRE, [], None), ("calendar/001", PRE, {"x": 1}, "junk", 5)]:
        r = verify(*args)
        if r != "FAIL":
            bad += 1
            print("robustness FAIL->", r, args[0])
    # max-id reuse: delete seed max email then send -> recreated row shows under seed
    env = Env()
    env.delete_email("00000499")
    env.send_email("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", BODY_028)
    if verify("email/028", PRE, env.post(), env.trace, None) != "FAIL":
        bad += 1
        print("max-id reuse should FAIL")
    return bad


def main():
    fails = 0
    t0 = time.time()
    for task, expect, desc, fn in CASES:
        got = run(task, fn)
        if got != expect:
            fails += 1
            print(f"MISMATCH {task:40s} {desc:35s} expected {expect} got {got}")
    fails += robustness()
    covered = {c[0] for c in CASES}
    tasks = {t["task_id"] for t in json.load(open(os.path.join(SPEC, "tasks.json")))}
    missing = tasks - covered
    print(f"{len(CASES)} cases, {fails} mismatches, {time.time() - t0:.2f}s; tasks without a case: {sorted(missing)}")
    return fails


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
