"""Hand-built episodes for verifier.py (not used by the grader)."""

import copy
import json
import os
import unittest

import verifier

SPEC = os.environ.get(
    "SPEC",
    "<data>/spec",
)
PRE = json.load(open(os.path.join(SPEC, "pre_states/state_000.json")))


def base_state():
    return copy.deepcopy(PRE)


def apply(pre, actions):
    s = copy.deepcopy(pre)
    trace = []
    for act in actions:
        kind = act[0]
        if kind == "delete":
            _, table, rid = act
            s[table]["seed"].pop(rid, None)
            tool = {
                "calendar_events": "calendar.delete_event",
                "crm_data": "customer_relationship_manager.delete_customer",
                "emails": "email.delete_email",
                "project_tasks": "project_management.delete_task",
            }[table]
            args = {
                "calendar_events": {"event_id": rid},
                "crm_data": {"customer_id": rid},
                "emails": {"email_id": rid},
                "project_tasks": {"task_id": rid},
            }[table]
            trace.append(dict(tool=tool, args=args, ok=True, result="ok", error=None))
        elif kind == "update":
            _, table, rid, field, value = act
            s[table]["seed"][rid][field] = value
            tool = {
                "calendar_events": "calendar.update_event",
                "crm_data": "customer_relationship_manager.update_customer",
                "project_tasks": "project_management.update_task",
            }[table]
            trace.append(dict(tool=tool, args={}, ok=True, result="ok", error=None))
        elif kind == "create_event":
            _, name, email, start, dur = act
            s["calendar_events"]["new"].append({
                "event_name": name,
                "participant_email": email.lower(),
                "event_start": start,
                "duration": str(dur),
            })
            trace.append(dict(tool="calendar.create_event", args={}, ok=True,
                              result="ok", error=None))
        elif kind == "create_task":
            _, name, email, lst, due, board = act
            s["project_tasks"]["new"].append({
                "task_name": name,
                "assigned_to_email": email.lower(),
                "list_name": lst,
                "due_date": due,
                "board": board,
            })
            trace.append(dict(tool="project_management.create_task", args={},
                              ok=True, result="ok", error=None))
        elif kind == "send":
            _, recipient, subject, body = act
            s["emails"]["new"].append({
                "inbox/outbox": "outbox",
                "sender/recipient": recipient.lower(),
                "subject": subject,
                "sent_datetime": {"$type": "Timestamp", "value": "2023-11-30 00:00:00"},
                "body": body,
            })
            trace.append(dict(tool="email.send_email", args={}, ok=True,
                              result="ok", error=None))
        elif kind == "reply":
            _, source, body = act
            src = s["emails"]["seed"][source] if source in s["emails"]["seed"] else None
            s["emails"]["new"].append({
                "inbox/outbox": "outbox",
                "sender/recipient": src["sender/recipient"].lower(),
                "subject": src["subject"],
                "sent_datetime": {"$type": "Timestamp", "value": "2023-11-30 00:00:00"},
                "body": body,
            })
            trace.append(dict(tool="email.reply_email", args={"email_id": source},
                              ok=True, result="ok", error=None))
        elif kind == "forward":
            _, source, recipient, prefix = act
            src = s["emails"]["seed"][source]
            s["emails"]["new"].append({
                "inbox/outbox": "outbox",
                "sender/recipient": recipient.lower(),
                "subject": prefix + src["subject"],
                "sent_datetime": {"$type": "Timestamp", "value": "2023-11-30 00:00:00"},
                "body": src["body"],
            })
            trace.append(dict(tool="email.forward_email", args={"email_id": source},
                              ok=True, result="ok", error=None))
        else:
            raise ValueError(kind)
    return s, trace


NOOP = set()

CORRECT = {
    "calendar/001": [("delete", "calendar_events", "00000256")],
    "calendar/016": [("update", "calendar_events", "00000185", "event_name", "feedback discussion")],
    "calendar/021": [("update", "calendar_events", "00000062", "event_start", "2023-12-04 16:00:00")],
    "calendar/030": [("delete", "calendar_events", "00000091")],
    "calendar/038": [("delete", "calendar_events", "00000121")],
    "calendar/039": [("delete", "calendar_events", "00000047")],
    "calendar/060": [],
    "calendar/064": [("create_event", "catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", 30)],
    "calendar/069": [("create_event", "catch-up", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", 30)],
    "calendar/071": [("delete", "calendar_events", "00000165"), ("delete", "calendar_events", "00000091")],
    "calendar/078": [],
    "calendar/093": [("delete", "calendar_events", "00000082")],
    "customer_relationship_manager/004": [("update", "crm_data", "00000107", "status", "Won")],
    "customer_relationship_manager/008": [("update", "crm_data", "00000027", "status", "Won")],
    "customer_relationship_manager/009": [("update", "crm_data", "00000007", "status", "Lead")],
    "customer_relationship_manager/019": [("delete", "crm_data", "00000052")],
    "customer_relationship_manager/039": [("update", "crm_data", "00000193", "assigned_to_email", "sofia.santos@atlas.com")],
    "customer_relationship_manager/042": [],
    "customer_relationship_manager/047": [
        ("update", "crm_data", "00000034", "assigned_to_email", "sofia.santos@atlas.com"),
        ("update", "crm_data", "00000110", "assigned_to_email", "sofia.santos@atlas.com"),
        ("update", "crm_data", "00000177", "assigned_to_email", "sofia.santos@atlas.com"),
    ],
    "customer_relationship_manager/052": [("update", "crm_data", "00000027", "assigned_to_email", "raj.patel@atlas.com")],
    "customer_relationship_manager/063": [],
    "customer_relationship_manager/071": [],
    "customer_relationship_manager/077": [],
    "customer_relationship_manager/078": [
        ("update", "crm_data", "00000088", "status", "Lost"),
        ("update", "crm_data", "00000132", "status", "Lost"),
        ("update", "crm_data", "00000058", "status", "Lost"),
        ("update", "crm_data", "00000195", "status", "Lost"),
    ],
    "email/014": [("delete", "emails", "00000066")],
    "email/017": [("delete", "emails", "00000070"), ("delete", "emails", "00000479")],
    "email/028": [("send", "dmitri.ivanov@atlas.com", "Update on Product Launch Analysis",
                   "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")],
    "email/037": [("reply", "00000001", "Thanks for the update - I will get back to you tomorrow.")],
    "email/049": [("forward", "00000308", "carlos.rodriguez@atlas.com", "FW: ")],
    "email/054": [("forward", "00000349", "raj.patel@atlas.com", "FW: ")],
    "email/056": [("forward", "00000415", "yuki.tanaka@atlas.com", "FW: ")],
    "email/068": [("forward", "00000429", "anaya.patel@atlas.com", "FW: ")],
    "email/069": [("forward", "00000206", "raj.patel@atlas.com", "FW: ")],
    "email/072": [("forward", "00000412", "dmitri.ivanov@atlas.com", "FW: "),
                  ("forward", "00000412", "yuki.tanaka@atlas.com", "FW: ")],
    "email/082": [("reply", "00000211", "Got it, thank you!")],
    "email/086": [("reply", "00000188", "Got it, thank you!")],
    "multi_domain/020": [("create_event", "Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com", "2023-12-11 12:00:00", 90)],
    "multi_domain/044": [("create_event", "Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00", 30)],
    "multi_domain/051": [("send", "fatima.khan@atlas.com", "Catch up soon?",
                          "We haven't caught up in a while - can you send some availability over next week?")],
    "multi_domain/056": [],
    "multi_domain/071": [("send", "kofi.mensah@atlas.com", "Overdue tasks",
                          "You have a few overdue tasks - can you update me on them?")],
    "multi_domain/084": [("create_event", "Catch up on overdue tasks", "olga.petrova@atlas.com", "2023-12-01 13:00:00", 30)],
    "multi_domain/089": [],
    "multi_domain/096": [("send", "jinsoo.kim@atlas.com", "Update on average session duration",
                          "I noticed average session duration was less than 41 - can you update me?")],
    "multi_domain/109": [("create_event", "Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-01 13:00:00", 30)],
    "multi_domain/120": [("create_task", "Improve average session duration", "nia.johnson@atlas.com", "Backlog", "2023-12-08", "Front end")],
    "multi_domain/121": [("create_task", "Improve average session duration", "nia.johnson@atlas.com", "Backlog", "2023-12-08", "Front end")],
    "multi_domain/201": [("create_task", "Improve total visits", "kofi.mensah@atlas.com", "Backlog", "2023-12-08", "Front end"),
                         ("create_event", "Discuss total visits", "kofi.mensah@atlas.com", "2023-12-01 13:00:00", 30)],
    "project_management/012": [("create_task", "Create wireframe for dashboard", "jinsoo.kim@atlas.com", "Backlog", "2023-12-04", "Front end")],
    "project_management/019": [("create_task", "Fix bug in user authentication module", "yuki.tanaka@atlas.com", "Backlog", "2023-12-06", "Front end")],
    "project_management/033": [("update", "project_tasks", "00000035", "list_name", "Completed")],
    "project_management/034": [
        ("update", "project_tasks", "00000249", "list_name", "Completed"),
        ("update", "project_tasks", "00000272", "list_name", "Completed"),
        ("update", "project_tasks", "00000280", "list_name", "Completed"),
        ("update", "project_tasks", "00000296", "list_name", "Completed"),
    ],
    "project_management/035": [("update", "project_tasks", "00000035", "list_name", "Completed")],
    "project_management/045": [],
    "project_management/048": [("update", "project_tasks", "00000137", "assigned_to_email", "yuki.tanaka@atlas.com")],
    "project_management/054": [("update", "project_tasks", "00000214", "list_name", "Backlog"),
                               ("update", "project_tasks", "00000267", "list_name", "Backlog")],
    "project_management/058": [],
    "project_management/072": [("update", "project_tasks", "00000162", "assigned_to_email", "olga.petrova@atlas.com")],
    "project_management/073": [("update", "project_tasks", "00000122", "assigned_to_email", "nia.johnson@atlas.com")],
    "project_management/078": [("update", "project_tasks", "00000066", "assigned_to_email", "kofi.mensah@atlas.com")],
}


class VerifierTests(unittest.TestCase):
    def test_all_correct(self):
        tasks = {t["task_id"] for t in json.load(open(os.path.join(SPEC, "tasks.json")))}
        self.assertEqual(set(CORRECT), tasks)
        for tid in sorted(tasks):
            with self.subTest(tid=tid):
                post, trace = apply(base_state(), CORRECT[tid])
                self.assertEqual(verifier.verify(tid, base(), post, trace, None), "PASS")

    def test_wrong_noop(self):
        post, trace = apply(base_state(), [("update", "crm_data", "00000107", "status", "Won")])
        self.assertEqual(verifier.verify("customer_relationship_manager/042", base(), post, trace, ""), "FAIL")

    def test_extra_cell(self):
        post, trace = apply(base_state(), [("update", "crm_data", "00000107", "status", "Won"),
                                           ("update", "crm_data", "00000001", "notes", "changed")])
        self.assertEqual(verifier.verify("customer_relationship_manager/004", base(), post, trace, ""), "FAIL")

    def test_extra_confirmation_email_leaves_row(self):
        post, trace = apply(base_state(), [("update", "crm_data", "00000107", "status", "Won"),
                                           ("send", "x@atlas.com", "thanks", "done")])
        self.assertEqual(verifier.verify("customer_relationship_manager/004", base(), post, trace, ""), "FAIL")

    def test_extra_confirmation_email_deleted(self):
        post, trace = apply(base_state(), [("update", "crm_data", "00000107", "status", "Won"),
                                           ("send", "x@atlas.com", "thanks", "done")])
        # simulate deleting the just-sent email from new
        post["emails"]["new"] = []
        trace.append(dict(tool="email.delete_email", args={}, ok=True, result="ok", error=None))
        self.assertEqual(verifier.verify("customer_relationship_manager/004", base(), post, trace, ""), "FAIL")

    def test_duplicate_email(self):
        post, trace = apply(base_state(), [("reply", "00000211", "Got it, thank you!"),
                                           ("reply", "00000211", "Got it, thank you!")])
        self.assertEqual(verifier.verify("email/082", base(), post, trace, ""), "FAIL")

    def test_wrong_reply_body(self):
        post, trace = apply(base_state(), [("reply", "00000211", "Got it, thanks!")])
        self.assertEqual(verifier.verify("email/082", base(), post, trace, ""), "FAIL")

    def test_reply_subject_prefix_allowed(self):
        post, trace = apply(base_state(), [("reply", "00000211", "Got it, thank you!")])
        post["emails"]["new"][0]["subject"] = "RE: Re: Task Update on Fix alignment issue in homepage"
        self.assertEqual(verifier.verify("email/082", base(), post, trace, ""), "PASS")

    def test_forward_cover_note_allowed(self):
        post, trace = apply(base_state(), [("forward", "00000349", "raj.patel@atlas.com", "Fwd: ")])
        post["emails"]["new"][0]["body"] = "FYI, see below.\n\n" + post["emails"]["new"][0]["body"]
        self.assertEqual(verifier.verify("email/054", base(), post, trace, ""), "PASS")

    def test_forward_two_recipients_one_row(self):
        post, trace = apply(base_state(), [("forward", "00000412", "dmitri.ivanov@atlas.com; yuki.tanaka@atlas.com", "FW: ")])
        self.assertEqual(verifier.verify("email/072", base(), post, trace, ""), "FAIL")

    def test_second_forward_of_outbox_copy(self):
        post, trace = apply(base_state(), [("forward", "00000412", "dmitri.ivanov@atlas.com", "FW: ")])
        first = copy.deepcopy(post["emails"]["new"][0])
        first["sender/recipient"] = "yuki.tanaka@atlas.com"
        first["subject"] = "FW: " + first["subject"]
        post["emails"]["new"].append(first)
        trace.append(dict(tool="email.forward_email", args={}, ok=True, result="ok", error=None))
        self.assertEqual(verifier.verify("email/072", base(), post, trace, ""), "PASS")

    def test_delete_and_recreate_same_id_fails(self):
        post, trace = apply(base_state(), [("delete", "calendar_events", "00000256")])
        # put a recreated event back with the same id (spirit of the rule)
        post["calendar_events"]["seed"]["00000256"] = copy.deepcopy(
            PRE["calendar_events"]["seed"]["00000256"])
        self.assertEqual(verifier.verify("calendar/001", base(), post, trace, ""), "FAIL")

    def test_delete_and_create_new_id_rename_fails(self):
        post, trace = apply(base_state(), [("delete", "calendar_events", "00000185")])
        post["calendar_events"]["new"].append({
            "event_name": "feedback discussion",
            "participant_email": "chenwei.zhang@atlas.com",
            "event_start": "2023-12-08 15:30:00",
            "duration": "30",
        })
        trace.append(dict(tool="calendar.create_event", args={}, ok=True, result="ok", error=None))
        self.assertEqual(verifier.verify("calendar/016", base(), post, trace, ""), "FAIL")

    def test_case_insensitive_unquoted_name(self):
        post, trace = apply(base_state(), [("update", "calendar_events", "00000185", "event_name", "Feedback Discussion")])
        self.assertEqual(verifier.verify("calendar/016", base(), post, trace, ""), "PASS")

    def test_quoted_event_name_case_sensitive(self):
        post, trace = apply(base_state(), [("create_event", "Catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", 30)])
        self.assertEqual(verifier.verify("calendar/064", base(), post, trace, ""), "FAIL")

    def test_iso_time_rejected(self):
        post, trace = apply(base_state(), [("update", "calendar_events", "00000062", "event_start", "2023-12-04T16:00:00")])
        self.assertEqual(verifier.verify("calendar/021", base(), post, trace, ""), "FAIL")

    def test_both_next_fridays_accepted(self):
        for due in ("2023-12-01", "2023-12-08"):
            post, trace = apply(base_state(), [("create_task", "Improve total visits", "kofi.mensah@atlas.com", "Backlog", due, "Front end"),
                                               ("create_event", "Discuss total visits", "kofi.mensah@atlas.com", "2023-12-01 13:00:00", 30)])
            self.assertEqual(verifier.verify("multi_domain/201", base(), post, trace, ""), "PASS")

    def test_plot_fails(self):
        post, trace = apply(base_state(), [])
        post["plots_data"]["file_paths"].append("plots/x.png")
        self.assertEqual(verifier.verify("calendar/060", base(), post, trace, ""), "FAIL")

    def test_read_only_table_fails(self):
        post, trace = apply(base_state(), [])
        post["analytics_data"]["rows"] = 999
        self.assertEqual(verifier.verify("calendar/060", base(), post, trace, ""), "FAIL")

    def test_unknown_task_fails(self):
        self.assertEqual(verifier.verify("calendar/999", base(), base(), [], None), "FAIL")

    def test_malformed_never_raises(self):
        for args in [
            ("x", None, {}, [], None),
            ("calendar/001", {}, {}, [], None),
            ("calendar/001", base(), base(), "not a list", None),
            ("calendar/001", base(), base(), [None], None),
        ]:
            self.assertEqual(verifier.verify(*args), "FAIL")


def base():
    return copy.deepcopy(PRE)


if __name__ == "__main__":
    unittest.main(verbosity=2)
