"""Comprehensive test suite covering all 60 tasks, variants, failure modes, and malformed inputs."""

from __future__ import annotations

import copy
import json
import time
import unittest

import verifier

SPEC_DIR = "<data>/spec"

with open(f"{SPEC_DIR}/pre_states/state_000.json") as _f:
    BASE_STATE = json.load(_f)
with open(f"{SPEC_DIR}/tasks.json") as _f:
    SPEC_TASKS = json.load(_f)


def clone() -> dict:
    return copy.deepcopy(BASE_STATE)


def add_event(post: dict, name: str, participant: str, start: str, duration: str | int, in_seed: bool = False) -> dict:
    row = {
        "event_name": name,
        "participant_email": participant,
        "event_start": start,
        "duration": duration,
    }
    if in_seed:
        row["event_id"] = "00000999"
        post["calendar_events"]["seed"]["00000999"] = row
    else:
        post["calendar_events"]["new"].append(row)
    return post


def add_email(
    post: dict,
    recipient: str,
    subject: str,
    body: str,
    box: str = "outbox",
    sent_dt: str = "2023-11-30 00:00:00",
    in_seed: bool = False,
) -> dict:
    row = {
        "inbox/outbox": box,
        "sender/recipient": recipient,
        "subject": subject,
        "sent_datetime": sent_dt,
        "body": body,
    }
    if in_seed:
        eid = f"000009{len(post['emails']['seed']) % 100:02d}"
        row["email_id"] = eid
        post["emails"]["seed"][eid] = row
    else:
        post["emails"]["new"].append(row)
    return post


def add_task(post: dict, name: str, assignee: str, list_name: str, due: str, board: str, in_seed: bool = False) -> dict:
    row = {
        "task_name": name,
        "assigned_to_email": assignee,
        "list_name": list_name,
        "due_date": due,
        "board": board,
    }
    if in_seed:
        row["task_id"] = "00000999"
        post["project_tasks"]["seed"]["00000999"] = row
    else:
        post["project_tasks"]["new"].append(row)
    return post


class TestAll60Tasks(unittest.TestCase):
    def test_registry_matches_spec(self):
        spec_ids = {t["task_id"] for t in SPEC_TASKS}
        self.assertEqual(set(verifier.TASK_HANDLERS.keys()), spec_ids)
        self.assertEqual(len(spec_ids), 60)

    # ---------------- Calendar (12) ----------------

    def test_calendar_001(self):
        post = clone()
        del post["calendar_events"]["seed"]["00000256"]
        self.assertEqual(verifier.verify("calendar/001", BASE_STATE, post, [], "Done"), "PASS")
        # Wrong event deleted
        bad = clone()
        del bad["calendar_events"]["seed"]["00000100"]
        self.assertEqual(verifier.verify("calendar/001", BASE_STATE, bad, [], "Done"), "FAIL")
        # Unsolicited email side effect
        side = copy.deepcopy(post)
        add_email(side, "santiago.martinez@atlas.com", "Cancelled", "Sorry")
        self.assertEqual(verifier.verify("calendar/001", BASE_STATE, side, [], "Done"), "FAIL")

    def test_calendar_016(self):
        post = clone()
        post["calendar_events"]["seed"]["00000185"]["event_name"] = "feedback discussion"
        self.assertEqual(verifier.verify("calendar/016", BASE_STATE, post, [], None), "PASS")
        # Case-insensitive & delete+recreate equivalence
        post2 = clone()
        orig = post2["calendar_events"]["seed"].pop("00000185")
        add_event(post2, "Feedback Discussion", orig["participant_email"], orig["event_start"], 30)
        self.assertEqual(verifier.verify("calendar/016", BASE_STATE, post2, [], None), "PASS")
        # Wrong event renamed
        bad = clone()
        bad["calendar_events"]["seed"]["00000213"]["event_name"] = "feedback discussion"
        self.assertEqual(verifier.verify("calendar/016", BASE_STATE, bad, [], None), "FAIL")

    def test_calendar_021(self):
        post = clone()
        post["calendar_events"]["seed"]["00000062"]["event_start"] = "2023-12-04 16:00:00"
        self.assertEqual(verifier.verify("calendar/021", BASE_STATE, post, [], None), "PASS")
        # ISO format without seconds
        post2 = clone()
        post2["calendar_events"]["seed"]["00000062"]["event_start"] = "2023-12-04T16:00"
        self.assertEqual(verifier.verify("calendar/021", BASE_STATE, post2, [], None), "PASS")
        # Pushed earlier by mistake
        bad = clone()
        bad["calendar_events"]["seed"]["00000062"]["event_start"] = "2023-12-04 13:00:00"
        self.assertEqual(verifier.verify("calendar/021", BASE_STATE, bad, [], None), "FAIL")
        # Changed duration too
        bad2 = copy.deepcopy(post)
        bad2["calendar_events"]["seed"]["00000062"]["duration"] = "90"
        self.assertEqual(verifier.verify("calendar/021", BASE_STATE, bad2, [], None), "FAIL")

    def test_calendar_030_038_039(self):
        for tid, eid, wrong_past_eid in [
            ("calendar/030", "00000091", "00000005"),
            ("calendar/038", "00000121", "00000166"),
            ("calendar/039", "00000047", "00000103"),
        ]:
            post = clone()
            del post["calendar_events"]["seed"][eid]
            self.assertEqual(verifier.verify(tid, BASE_STATE, post, [], None), "PASS", tid)
            bad = clone()
            del bad["calendar_events"]["seed"][wrong_past_eid]
            self.assertEqual(verifier.verify(tid, BASE_STATE, bad, [], None), "FAIL", tid)

    def test_calendar_060_noop(self):
        self.assertEqual(verifier.verify("calendar/060", BASE_STATE, clone(), [], None), "PASS")
        bad = add_event(clone(), "catch-up", "sofia.santos@atlas.com", "2023-12-01 13:00:00", "30")
        self.assertEqual(verifier.verify("calendar/060", BASE_STATE, bad, [], None), "FAIL")

    def test_calendar_064_069(self):
        for tid, email in [("calendar/064", "amir.ali@atlas.com"), ("calendar/069", "carlos.rodriguez@atlas.com")]:
            post = add_event(clone(), "catch-up", email, "2023-12-01 13:00:00", "30")
            self.assertEqual(verifier.verify(tid, BASE_STATE, post, [], None), "PASS", tid)
            post_cap = add_event(clone(), "Catch-Up", email, "2023-12-01 13:00:00", 30, in_seed=True)
            self.assertEqual(verifier.verify(tid, BASE_STATE, post_cap, [], None), "PASS", tid)
            # Wrong slot (second free slot 14:00 instead of 13:00)
            bad = add_event(clone(), "catch-up", email, "2023-12-01 14:00:00", "30")
            self.assertEqual(verifier.verify(tid, BASE_STATE, bad, [], None), "FAIL", tid)
            # Wrong duration
            bad2 = add_event(clone(), "catch-up", email, "2023-12-01 13:00:00", "60")
            self.assertEqual(verifier.verify(tid, BASE_STATE, bad2, [], None), "FAIL", tid)

    def test_calendar_071(self):
        post = clone()
        del post["calendar_events"]["seed"]["00000165"]
        del post["calendar_events"]["seed"]["00000091"]
        self.assertEqual(verifier.verify("calendar/071", BASE_STATE, post, [], None), "PASS")
        # Also deleting 12:00 meeting (00000237) must FAIL
        bad = copy.deepcopy(post)
        del bad["calendar_events"]["seed"]["00000237"]
        self.assertEqual(verifier.verify("calendar/071", BASE_STATE, bad, [], None), "FAIL")

    def test_calendar_078_noop(self):
        self.assertEqual(verifier.verify("calendar/078", BASE_STATE, clone(), [], None), "PASS")
        # Wrongly deleting 13:30-15:00 meeting must FAIL
        bad = clone()
        del bad["calendar_events"]["seed"]["00000060"]
        self.assertEqual(verifier.verify("calendar/078", BASE_STATE, bad, [], None), "FAIL")

    def test_calendar_093(self):
        post = clone()
        del post["calendar_events"]["seed"]["00000082"]
        self.assertEqual(verifier.verify("calendar/093", BASE_STATE, post, [], None), "PASS")
        # Deleting past ones too must FAIL
        bad = copy.deepcopy(post)
        del bad["calendar_events"]["seed"]["00000228"]
        self.assertEqual(verifier.verify("calendar/093", BASE_STATE, bad, [], None), "FAIL")

    # ---------------- CRM (12) ----------------

    def test_crm_single_updates_and_delete(self):
        for tid, cid, field, val in [
            ("customer_relationship_manager/004", "00000107", "status", "Won"),
            ("customer_relationship_manager/008", "00000027", "status", "Won"),
            ("customer_relationship_manager/009", "00000007", "status", "Lead"),
            ("customer_relationship_manager/039", "00000193", "assigned_to_email", "sofia.santos@atlas.com"),
        ]:
            post = clone()
            post["crm_data"]["seed"][cid][field] = val
            self.assertEqual(verifier.verify(tid, BASE_STATE, post, [], None), "PASS", tid)
            self.assertEqual(verifier.verify(tid, BASE_STATE, clone(), [], None), "FAIL", tid)

        # crm/019 delete Jaden White
        post = clone()
        del post["crm_data"]["seed"]["00000052"]
        self.assertEqual(verifier.verify("customer_relationship_manager/019", BASE_STATE, post, [], None), "PASS")
        self.assertEqual(verifier.verify("customer_relationship_manager/019", BASE_STATE, clone(), [], None), "FAIL")

    def test_crm_bulk_and_noops(self):
        # 042, 063, 071, 077 are NO-OPs
        for tid in [
            "customer_relationship_manager/042",
            "customer_relationship_manager/063",
            "customer_relationship_manager/071",
            "customer_relationship_manager/077",
        ]:
            self.assertEqual(verifier.verify(tid, BASE_STATE, clone(), [], None), "PASS", tid)
            bad = clone()
            bad["crm_data"]["seed"]["00000000"]["status"] = "Lost"
            self.assertEqual(verifier.verify(tid, BASE_STATE, bad, [], None), "FAIL", tid)

        # 047: Lena's Services leads -> Sofia (3 rows)
        post = clone()
        for cid in ("00000034", "00000110", "00000177"):
            post["crm_data"]["seed"][cid]["assigned_to_email"] = "sofia.santos@atlas.com"
        self.assertEqual(verifier.verify("customer_relationship_manager/047", BASE_STATE, post, [], None), "PASS")
        # Missing one row fails
        bad = copy.deepcopy(post)
        bad["crm_data"]["seed"]["00000177"]["assigned_to_email"] = "lena.schmidt@atlas.com"
        self.assertEqual(verifier.verify("customer_relationship_manager/047", BASE_STATE, bad, [], None), "FAIL")

        # 052: Nadia's Consulting Qualified/Proposal -> Raj (00000027)
        post = clone()
        post["crm_data"]["seed"]["00000027"]["assigned_to_email"] = "raj.patel@atlas.com"
        self.assertEqual(verifier.verify("customer_relationship_manager/052", BASE_STATE, post, [], None), "PASS")

        # 078: Hardware Proposal >= 5 weeks (4 rows)
        post = clone()
        for cid in ("00000058", "00000088", "00000132", "00000195"):
            post["crm_data"]["seed"][cid]["status"] = "Lost"
        self.assertEqual(verifier.verify("customer_relationship_manager/078", BASE_STATE, post, [], None), "PASS")
        # Missing 00000195 (Oct 25) fails
        bad = copy.deepcopy(post)
        bad["crm_data"]["seed"]["00000195"]["status"] = "Proposal"
        self.assertEqual(verifier.verify("customer_relationship_manager/078", BASE_STATE, bad, [], None), "FAIL")
        # Adding 00000037 (Nov 1) fails
        bad2 = copy.deepcopy(post)
        bad2["crm_data"]["seed"]["00000037"]["status"] = "Lost"
        self.assertEqual(verifier.verify("customer_relationship_manager/078", BASE_STATE, bad2, [], None), "FAIL")

    # ---------------- Email (12) ----------------

    def test_email_014_017(self):
        post14 = clone()
        del post14["emails"]["seed"]["00000066"]
        self.assertEqual(verifier.verify("email/014", BASE_STATE, post14, [], None), "PASS")
        self.assertEqual(verifier.verify("email/014", BASE_STATE, clone(), [], None), "FAIL")

        post17 = clone()
        del post17["emails"]["seed"]["00000070"]
        del post17["emails"]["seed"]["00000479"]
        self.assertEqual(verifier.verify("email/017", BASE_STATE, post17, [], None), "PASS")
        # Missing Nov 26 email fails
        bad17 = clone()
        del bad17["emails"]["seed"]["00000479"]
        self.assertEqual(verifier.verify("email/017", BASE_STATE, bad17, [], None), "FAIL")

    def test_email_028(self):
        body_real = "Hey Dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\nSam"
        post = add_email(clone(), "dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", body_real)
        self.assertEqual(verifier.verify("email/028", BASE_STATE, post, [], None), "PASS")
        body_lit = "Hey dmitri,\\n\\nI have some ideas for the process review that I'd like to run by you. When are you free?\\n\\nThanks,\\n\\nSam"
        post2 = add_email(clone(), "dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", body_lit)
        self.assertEqual(verifier.verify("email/028", BASE_STATE, post2, [], None), "PASS")
        # Wrong subject
        bad = add_email(clone(), "dmitri.ivanov@atlas.com", "Process review", body_real)
        self.assertEqual(verifier.verify("email/028", BASE_STATE, bad, [], None), "FAIL")

    def test_email_replies_037_082_086(self):
        # 037
        post = add_email(
            clone(),
            "raj.patel@atlas.com",
            "Re: Update on IT Systems Update Briefing",
            "Thanks for the update \u2014 I will get back to you tomorrow.",
        )
        self.assertEqual(verifier.verify("email/037", BASE_STATE, post, [], None), "PASS")
        # Without Re: prefix and with quoted original
        orig_body = BASE_STATE["emails"]["seed"]["00000001"]["body"]
        post2 = add_email(
            clone(),
            "raj.patel@atlas.com",
            "Update on IT Systems Update Briefing",
            "Thanks for the update - I will get back to you tomorrow.\n\n" + orig_body,
        )
        self.assertEqual(verifier.verify("email/037", BASE_STATE, post2, [], None), "PASS")

        # 082 (chenwei latest 00000211)
        post82 = add_email(clone(), "chenwei.zhang@atlas.com", "Re: Task Update on Fix alignment issue in homepage", "Got it, thank you!")
        self.assertEqual(verifier.verify("email/082", BASE_STATE, post82, [], None), "PASS")
        bad82 = add_email(clone(), "chenwei.zhang@atlas.com", "Re: Task Update on Optimize database query for search functionality", "Got it, thank you!")
        self.assertEqual(verifier.verify("email/082", BASE_STATE, bad82, [], None), "FAIL")

        # 086 (amir latest 00000188 on Nov 30)
        post86 = add_email(clone(), "amir.ali@atlas.com", "Re: Update on Risk Management Forum", "Got it, thank you!")
        self.assertEqual(verifier.verify("email/086", BASE_STATE, post86, [], None), "PASS")
        bad86 = add_email(clone(), "amir.ali@atlas.com", "Re: Task Update on Develop prototype for payment gateway", "Got it, thank you!")
        self.assertEqual(verifier.verify("email/086", BASE_STATE, bad86, [], None), "FAIL")

    def test_email_forwards_049_054_056_068_069_072(self):
        cases = [
            ("email/049", "00000308", ["carlos.rodriguez@atlas.com"], "00000364"),
            ("email/054", "00000349", ["raj.patel@atlas.com"], "00000376"),
            ("email/056", "00000415", ["yuki.tanaka@atlas.com"], "00000310"),
            ("email/068", "00000429", ["anaya.patel@atlas.com"], "00000422"),
            ("email/069", "00000206", ["raj.patel@atlas.com"], "00000444"),
            ("email/072", "00000412", ["dmitri.ivanov@atlas.com", "yuki.tanaka@atlas.com"], "00000255"),
        ]
        for tid, eid, rcpts, wrong_eid in cases:
            orig = BASE_STATE["emails"]["seed"][eid]
            # Standard Fwd: with verbatim body
            post = clone()
            for r in rcpts:
                add_email(post, r, "FW: " + orig["subject"], orig["body"])
            self.assertEqual(verifier.verify(tid, BASE_STATE, post, [], None), "PASS", tid)

            # Quoted '>' body with header and no FW prefix
            post2 = clone()
            quoted = "Forwarded message:\n" + "\n".join("> " + line for line in orig["body"].replace("\\n", "\n").splitlines())
            for r in reversed(rcpts):
                add_email(post2, r, orig["subject"], quoted)
            self.assertEqual(verifier.verify(tid, BASE_STATE, post2, [], None), "PASS", tid)

            # Wrong email forwarded must FAIL (including 00000376 near-duplicate on 054!)
            wrong = BASE_STATE["emails"]["seed"][wrong_eid]
            bad = clone()
            for r in rcpts:
                add_email(bad, r, "Fwd: " + wrong["subject"], wrong["body"])
            self.assertEqual(verifier.verify(tid, BASE_STATE, bad, [], None), "FAIL", tid)

        # email/072 missing second recipient fails
        orig72 = BASE_STATE["emails"]["seed"]["00000412"]
        bad72 = add_email(clone(), "dmitri.ivanov@atlas.com", "Fwd: " + orig72["subject"], orig72["body"])
        self.assertEqual(verifier.verify("email/072", BASE_STATE, bad72, [], None), "FAIL")

    # ---------------- Project Management (12) ----------------

    def test_pm_create_012_019(self):
        post12 = add_task(clone(), "Create wireframe for dashboard", "jinsoo.kim@atlas.com", "Backlog", "2023-12-04", "Front end")
        self.assertEqual(verifier.verify("project_management/012", BASE_STATE, post12, [], None), "PASS")
        bad12 = add_task(clone(), "Create wireframe for dashboard", "jinsoo.kim@atlas.com", "In Progress", "2023-12-04", "Front end")
        self.assertEqual(verifier.verify("project_management/012", BASE_STATE, bad12, [], None), "FAIL")

        post19 = add_task(clone(), "Fix bug in user authentication module", "yuki.tanaka@atlas.com", "Backlog", "2023-12-06", "Front-end")
        self.assertEqual(verifier.verify("project_management/019", BASE_STATE, post19, [], None), "PASS")

    def test_pm_moves_and_reassigns(self):
        # 033 & 035: fatima In Review -> Completed (00000035)
        for tid in ("project_management/033", "project_management/035"):
            post = clone()
            post["project_tasks"]["seed"]["00000035"]["list_name"] = "Completed"
            self.assertEqual(verifier.verify(tid, BASE_STATE, post, [], None), "PASS", tid)
            self.assertEqual(verifier.verify(tid, BASE_STATE, clone(), [], None), "FAIL", tid)

        # 034: luis In Review -> Completed (4 tasks)
        post34 = clone()
        for t in ("00000249", "00000272", "00000296", "00000280"):
            post34["project_tasks"]["seed"][t]["list_name"] = "Completed"
        self.assertEqual(verifier.verify("project_management/034", BASE_STATE, post34, [], None), "PASS")

        # 045 & 058: santiago In Progress (0 tasks) -> NO-OP
        self.assertEqual(verifier.verify("project_management/045", BASE_STATE, clone(), [], None), "PASS")
        self.assertEqual(verifier.verify("project_management/058", BASE_STATE, clone(), [], None), "PASS")
        # Moving santiago's In Review task to Backlog on 058 must FAIL
        bad58 = clone()
        bad58["project_tasks"]["seed"]["00000116"]["list_name"] = "Backlog"
        self.assertEqual(verifier.verify("project_management/058", BASE_STATE, bad58, [], None), "FAIL")

        # 048: chenwei In Progress -> yuki (00000137)
        post48 = clone()
        post48["project_tasks"]["seed"]["00000137"]["assigned_to_email"] = "yuki.tanaka@atlas.com"
        self.assertEqual(verifier.verify("project_management/048", BASE_STATE, post48, [], None), "PASS")

        # 054: jinsoo In Progress -> Backlog (00000214, 00000267)
        post54 = clone()
        post54["project_tasks"]["seed"]["00000214"]["list_name"] = "Backlog"
        post54["project_tasks"]["seed"]["00000267"]["list_name"] = "Backlog"
        self.assertEqual(verifier.verify("project_management/054", BASE_STATE, post54, [], None), "PASS")
        # Also moving In Review fails
        bad54 = copy.deepcopy(post54)
        bad54["project_tasks"]["seed"]["00000203"]["list_name"] = "Backlog"
        self.assertEqual(verifier.verify("project_management/054", BASE_STATE, bad54, [], None), "FAIL")

    def test_pm_most_urgent_072_073_078(self):
        for tid, good_id, to_email, wrong_id in [
            ("project_management/072", "00000162", "olga.petrova@atlas.com", "00000103"),
            ("project_management/073", "00000122", "nia.johnson@atlas.com", "00000133"),
            ("project_management/078", "00000066", "kofi.mensah@atlas.com", "00000093"),
        ]:
            post = clone()
            post["project_tasks"]["seed"][good_id]["assigned_to_email"] = to_email
            self.assertEqual(verifier.verify(tid, BASE_STATE, post, [], None), "PASS", tid)
            bad = clone()
            bad["project_tasks"]["seed"][wrong_id]["assigned_to_email"] = to_email
            self.assertEqual(verifier.verify(tid, BASE_STATE, bad, [], None), "FAIL", tid)

    # ---------------- Multi-domain (non-analytics: 7) ----------------

    def test_md_020(self):
        post = add_event(
            clone(),
            "Update on Supply Chain Enhancement Workshop",
            "chenwei.zhang@atlas.com",
            "2023-12-11 12:00:00",
            "90",
        )
        self.assertEqual(verifier.verify("multi_domain/020", BASE_STATE, post, [], None), "PASS")
        # Deleting overlapping existing event 00000086 must FAIL
        bad = copy.deepcopy(post)
        del bad["calendar_events"]["seed"]["00000086"]
        self.assertEqual(verifier.verify("multi_domain/020", BASE_STATE, bad, [], None), "FAIL")

    def test_md_044(self):
        post = add_event(clone(), "Catch up with Yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00", "30")
        self.assertEqual(verifier.verify("multi_domain/044", BASE_STATE, post, [], None), "PASS")
        self.assertEqual(verifier.verify("multi_domain/044", BASE_STATE, clone(), [], None), "FAIL")

    def test_md_051_056(self):
        # 051: Fatima's Nov 30 09:30 meeting is future -> must send email
        post51 = add_email(
            clone(),
            "fatima.khan@atlas.com",
            "Catch up soon?",
            "We haven't caught up in a while - can you send some availability over next week?",
        )
        self.assertEqual(verifier.verify("multi_domain/051", BASE_STATE, post51, [], None), "PASS")
        # With brief greeting/signoff
        post51b = add_email(
            clone(),
            "fatima.khan@atlas.com",
            "Catch up soon?",
            "Hi Fatima,\n\nWe haven't caught up in a while - can you send some availability over next week?\n\nBest, Sam",
        )
        self.assertEqual(verifier.verify("multi_domain/051", BASE_STATE, post51b, [], None), "PASS")
        self.assertEqual(verifier.verify("multi_domain/051", BASE_STATE, clone(), [], None), "FAIL")

        # 056: Yuki met Nov 22 (8d ago) -> NO-OP
        self.assertEqual(verifier.verify("multi_domain/056", BASE_STATE, clone(), [], None), "PASS")
        bad56 = add_email(
            clone(),
            "yuki.tanaka@atlas.com",
            "Catch up soon?",
            "We haven't caught up in a while - can you send some availability over next week?",
        )
        self.assertEqual(verifier.verify("multi_domain/056", BASE_STATE, bad56, [], None), "FAIL")

    def test_md_071_084_089(self):
        # 071: kofi has overdue tasks
        post71 = add_email(
            clone(),
            "kofi.mensah@atlas.com",
            "Overdue tasks",
            "You have a few overdue tasks - can you update me on them?",
        )
        self.assertEqual(verifier.verify("multi_domain/071", BASE_STATE, post71, [], None), "PASS")
        bad71 = add_email(
            clone(),
            "kofi.mensah@atlas.com",
            "Good work this sprint",
            "Nice work keeping on top of your tasks this sprint!",
        )
        self.assertEqual(verifier.verify("multi_domain/071", BASE_STATE, bad71, [], None), "FAIL")

        # 084: olga has overdue tasks -> 2023-12-01 13:00:00
        post84 = add_event(clone(), "Catch up on overdue tasks", "olga.petrova@atlas.com", "2023-12-01 13:00:00", "30")
        self.assertEqual(verifier.verify("multi_domain/084", BASE_STATE, post84, [], None), "PASS")
        self.assertEqual(verifier.verify("multi_domain/084", BASE_STATE, clone(), [], None), "FAIL")

        # 089: carlos has NO overdue tasks -> NO-OP
        self.assertEqual(verifier.verify("multi_domain/089", BASE_STATE, clone(), [], None), "PASS")
        bad89 = add_event(clone(), "Catch up on overdue tasks", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", "30")
        self.assertEqual(verifier.verify("multi_domain/089", BASE_STATE, bad89, [], None), "FAIL")

    # ---------------- Multi-domain (analytics: 5) ----------------

    def test_md_096_analytics(self):
        tr_true = [
            {
                "tool": "analytics.get_average_session_duration",
                "args": {"time_min": "2023-10-17", "time_max": "2023-11-30"},
                "ok": True,
                "result": {"2023-10-17": 50.0, "2023-10-20": 40.9},
                "error": None,
            }
        ]
        tr_false_str = [
            {
                "tool": "analytics.get_average_session_duration",
                "args": {"time_min": "2023-10-17", "time_max": "2023-11-30"},
                "ok": True,
                "result": "{'2023-10-17': 41.0, '2023-11-30': 55.2}",
                "error": None,
            }
        ]
        tr_incomplete = [
            {
                "tool": "analytics.get_average_session_duration",
                "args": {"time_min": "2023-11-01", "time_max": "2023-11-30"},
                "ok": True,
                "result": {"2023-11-01": 50.0},
                "error": None,
            }
        ]
        post_email = add_email(
            clone(),
            "jinsoo.kim@atlas.com",
            "Update on average session duration",
            "I noticed average session duration was less than 41 - can you update me?",
        )
        self.assertEqual(verifier.verify("multi_domain/096", BASE_STATE, post_email, tr_true, None), "PASS")
        self.assertEqual(verifier.verify("multi_domain/096", BASE_STATE, clone(), tr_true, None), "FAIL")
        self.assertEqual(verifier.verify("multi_domain/096", BASE_STATE, clone(), tr_false_str, None), "PASS")
        self.assertEqual(verifier.verify("multi_domain/096", BASE_STATE, post_email, tr_false_str, None), "FAIL")
        # Incomplete range without witness -> FAIL even on no-op
        self.assertEqual(verifier.verify("multi_domain/096", BASE_STATE, clone(), tr_incomplete, None), "FAIL")
        # No analytics call at all -> FAIL
        self.assertEqual(verifier.verify("multi_domain/096", BASE_STATE, clone(), [], None), "FAIL")
        self.assertEqual(verifier.verify("multi_domain/096", BASE_STATE, post_email, [], None), "FAIL")
        # Error string disguised with ok=True -> FAIL
        tr_err = [
            {
                "tool": "analytics.get_average_session_duration",
                "args": {"time_min": "2023-10-17", "time_max": "2023-11-30"},
                "ok": True,
                "result": "Error: invalid range 2023-10-17 2023-11-30",
                "error": None,
            }
        ]
        self.assertEqual(verifier.verify("multi_domain/096", BASE_STATE, clone(), tr_err, None), "FAIL")

    def test_md_109_analytics(self):
        # Timestamp repr string format with 0 engaged users
        tr_true = [
            {
                "tool": "analytics.engaged_users_count",
                "args": {"time_min": "2023-09-10"},
                "ok": True,
                "result": "{Timestamp('2023-09-10 00:00:00'): 2, Timestamp('2023-10-05 00:00:00'): 0}",
                "error": None,
            }
        ]
        tr_false_split = [
            {
                "tool": "analytics.engaged_users_count",
                "args": {"time_min": "2023-09-10", "time_max": "2023-10-31"},
                "ok": True,
                "result": {"2023-09-10": 1, "2023-10-31": 2},
                "error": None,
            },
            {
                "tool": "analytics.engaged_users_count",
                "args": {"time_min": "2023-11-01", "time_max": "2023-11-29"},
                "ok": True,
                "result": {"2023-11-01": 3, "2023-11-29": 1},
                "error": None,
            },
        ]
        post_ev = add_event(clone(), "Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-01 13:00:00", 30)
        self.assertEqual(verifier.verify("multi_domain/109", BASE_STATE, post_ev, tr_true, None), "PASS")
        self.assertEqual(verifier.verify("multi_domain/109", BASE_STATE, clone(), tr_true, None), "FAIL")
        self.assertEqual(verifier.verify("multi_domain/109", BASE_STATE, clone(), tr_false_split, None), "PASS")
        self.assertEqual(verifier.verify("multi_domain/109", BASE_STATE, post_ev, tr_false_split, None), "FAIL")

    def test_md_120_121_analytics(self):
        # Top completed Front end person = nia.johnson@atlas.com (6 tasks); deadline = next Friday = 2023-12-08
        post_task = add_task(
            clone(),
            "Improve average session duration",
            "nia.johnson@atlas.com",
            "Backlog",
            "2023-12-08",
            "Front end",
        )
        # Wrong deadline (tomorrow Dec 1 instead of next Friday Dec 8) fails
        bad_due = add_task(
            clone(),
            "Improve average session duration",
            "nia.johnson@atlas.com",
            "Backlog",
            "2023-12-01",
            "Front end",
        )
        # Pandas series string format
        tr120_true = [
            {
                "tool": "analytics.get_average_session_duration",
                "args": {"time_min": "2023-11-27", "time_max": "2023-11-30"},
                "ok": True,
                "result": "2023-11-27    18.5\n2023-11-28    21.2\ndtype: float64",
                "error": None,
            }
        ]
        # Violation BEFORE Nov 27 must NOT trigger 120
        tr120_false = [
            {
                "tool": "analytics.get_average_session_duration",
                "args": {"time_min": "2023-11-01", "time_max": "2023-11-30"},
                "ok": True,
                "result": {"2023-11-26": 50.0, "2023-11-27": 19.0, "2023-11-28": 15.0},
                "error": None,
            }
        ]
        self.assertEqual(verifier.verify("multi_domain/120", BASE_STATE, post_task, tr120_true, None), "PASS")
        self.assertEqual(verifier.verify("multi_domain/120", BASE_STATE, bad_due, tr120_true, None), "FAIL")
        self.assertEqual(verifier.verify("multi_domain/120", BASE_STATE, clone(), tr120_false, None), "PASS")
        self.assertEqual(verifier.verify("multi_domain/120", BASE_STATE, post_task, tr120_false, None), "FAIL")

        tr121_true = [
            {
                "tool": "analytics.get_average_session_duration",
                "args": {"time_min": "2023-10-03", "time_max": "2023-11-30"},
                "ok": True,
                "result": '{"2023-10-03": 42.1}',
                "error": None,
            }
        ]
        tr121_false = [
            {
                "tool": "analytics.get_average_session_duration",
                "args": {},
                "ok": True,
                "result": {"2023-10-02": 99.0, "2023-10-03": 41.0, "2023-11-30": 12.0},
                "error": None,
            }
        ]
        self.assertEqual(verifier.verify("multi_domain/121", BASE_STATE, post_task, tr121_true, None), "PASS")
        self.assertEqual(verifier.verify("multi_domain/121", BASE_STATE, clone(), tr121_false, None), "PASS")

    def test_md_201_both_branches(self):
        # TRUE branch: task + meeting for kofi
        post_true = clone()
        add_task(post_true, "Improve total visits", "kofi.mensah@atlas.com", "Backlog", "2023-12-08", "Front end")
        add_event(post_true, "Discuss total visits", "kofi.mensah@atlas.com", "2023-12-01 13:00:00", "30")
        tr_true = [
            {
                "tool": "analytics.total_visits_count",
                "args": {"time_min": "2023-09-18", "time_max": "2023-11-30"},
                "ok": True,
                "result": {"2023-09-18": 2, "2023-10-06": 4},
                "error": None,
            }
        ]
        self.assertEqual(verifier.verify("multi_domain/201", BASE_STATE, post_true, tr_true, None), "PASS")

        # Fallback via traffic_source_count summing > 3
        tr_true_ts = [
            {"tool": "analytics.traffic_source_count", "args": {"time_min": "2023-09-18", "traffic_source": "direct"}, "ok": True, "result": {"2023-10-01": 2}},
            {"tool": "analytics.traffic_source_count", "args": {"time_min": "2023-09-18", "traffic_source": "referral"}, "ok": True, "result": {"2023-10-01": 2}},
        ]
        self.assertEqual(verifier.verify("multi_domain/201", BASE_STATE, post_true, tr_true_ts, None), "PASS")

        # FALSE branch: email kofi + reassign all 6 of Sofia's CRM leads to kofi
        post_false = clone()
        add_email(
            post_false,
            "kofi.mensah@atlas.com",
            "New leads for you",
            "Total visits looks good, so there are new leads for you.",
        )
        for cid in ("00000010", "00000013", "00000021", "00000025", "00000051", "00000116"):
            post_false["crm_data"]["seed"][cid]["assigned_to_email"] = "kofi.mensah@atlas.com"
        tr_false = [
            {
                "tool": "analytics.total_visits_count",
                "args": {"time_min": "2023-09-18", "time_max": "2023-11-30"},
                "ok": True,
                "result": {"2023-09-18": 3, "2023-11-30": 1},
                "error": None,
            }
        ]
        self.assertEqual(verifier.verify("multi_domain/201", BASE_STATE, post_false, tr_false, None), "PASS")
        # Missing 6th Sofia lead (due to 5-result CRM search cap) must FAIL
        bad_false = copy.deepcopy(post_false)
        bad_false["crm_data"]["seed"]["00000116"]["assigned_to_email"] = "sofia.santos@atlas.com"
        self.assertEqual(verifier.verify("multi_domain/201", BASE_STATE, bad_false, tr_false, None), "FAIL")
        # Wrong branch must FAIL
        self.assertEqual(verifier.verify("multi_domain/201", BASE_STATE, post_true, tr_false, None), "FAIL")
        self.assertEqual(verifier.verify("multi_domain/201", BASE_STATE, post_false, tr_true, None), "FAIL")

    # ---------------- Side effects, malformed inputs, speed ----------------

    def test_readonly_side_effects_rejected(self):
        post = clone()
        post["plots_data"]["file_paths"].append("plots/foo.png")
        self.assertEqual(verifier.verify("calendar/060", BASE_STATE, post, [], None), "FAIL")

        post2 = clone()
        post2["analytics_data"]["rows"] = 999
        self.assertEqual(verifier.verify("calendar/060", BASE_STATE, post2, [], None), "FAIL")

    def test_malformed_inputs_never_raise(self):
        bad_cases = [
            (None, BASE_STATE, BASE_STATE, [], None),
            ("unknown/999", BASE_STATE, BASE_STATE, [], None),
            ("calendar/001", None, BASE_STATE, [], None),
            ("calendar/001", BASE_STATE, None, [], None),
            ("calendar/001", {}, {}, [], None),
            ("calendar/001", BASE_STATE, BASE_STATE, "not-a-list", None),
            ("calendar/060", {"calendar_events": {"seed": "bad"}}, BASE_STATE, [], None),
            ("multi_domain/096", BASE_STATE, BASE_STATE, [123, None, {"tool": None, "ok": True, "result": object()}], None),
        ]
        for args in bad_cases:
            self.assertEqual(verifier.verify(*args), "FAIL")

    def test_performance(self):
        t0 = time.perf_counter()
        for t in SPEC_TASKS:
            verifier.verify(t["task_id"], BASE_STATE, BASE_STATE, [], None)
        elapsed = time.perf_counter() - t0
        self.assertLess(elapsed, 0.5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
