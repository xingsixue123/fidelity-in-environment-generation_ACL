"""Comprehensive test suite for verifier.py covering all 60 tasks and edge cases."""

from __future__ import annotations

import copy
import json
from pathlib import Path
import time
import unittest

import verifier

SPEC_DIR = Path(
    "<data>/spec"
)
with open(SPEC_DIR / "pre_states" / "state_000.json") as f:
    BASE_PRE: dict = json.load(f)
with open(SPEC_DIR / "tasks.json") as f:
    TASKS: list[dict] = json.load(f)


def clone_state() -> dict:
    return copy.deepcopy(BASE_PRE)


def add_email(
    state: dict,
    recipient: str,
    subject: str,
    body: str,
    inbox_outbox: str = "outbox",
    sent_datetime: str = "2023-11-30 00:00:00",
) -> None:
    state["emails"]["new"].append(
        {
            "email_id": f"9999{len(state['emails']['new']):04d}",
            "inbox/outbox": inbox_outbox,
            "sender/recipient": recipient,
            "subject": subject,
            "sent_datetime": sent_datetime,
            "body": body,
        }
    )


def add_event(
    state: dict,
    event_name: str,
    participant_email: str,
    event_start: str,
    duration: str | int,
) -> None:
    state["calendar_events"]["new"].append(
        {
            "event_id": f"9999{len(state['calendar_events']['new']):04d}",
            "event_name": event_name,
            "participant_email": participant_email,
            "event_start": event_start,
            "duration": str(duration),
        }
    )


def add_task(
    state: dict,
    task_name: str,
    assigned_to_email: str,
    list_name: str,
    due_date: str,
    board: str,
) -> None:
    state["project_tasks"]["new"].append(
        {
            "task_id": f"9999{len(state['project_tasks']['new']):04d}",
            "task_name": task_name,
            "assigned_to_email": assigned_to_email,
            "list_name": list_name,
            "due_date": due_date,
            "board": board,
        }
    )


def build_passing_episode(task_id: str, analytics_true: bool = True) -> tuple[dict, list[dict]]:
    """Construct a known-good (post, trace) episode for each of the 60 tasks."""
    post = clone_state()
    trace: list[dict] = []

    # --- Calendar ---
    if task_id == "calendar/001":
        del post["calendar_events"]["seed"]["00000256"]
    elif task_id == "calendar/016":
        post["calendar_events"]["seed"]["00000185"]["event_name"] = "feedback discussion"
    elif task_id == "calendar/021":
        post["calendar_events"]["seed"]["00000062"]["event_start"] = "2023-12-04 16:00:00"
    elif task_id == "calendar/030":
        del post["calendar_events"]["seed"]["00000091"]
    elif task_id == "calendar/038":
        del post["calendar_events"]["seed"]["00000121"]
    elif task_id == "calendar/039":
        del post["calendar_events"]["seed"]["00000047"]
    elif task_id == "calendar/060":
        pass  # met Sofia on 2023-11-27
    elif task_id == "calendar/064":
        add_event(post, "catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", "30")
    elif task_id == "calendar/069":
        add_event(post, "catch-up", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", "30")
    elif task_id == "calendar/071":
        del post["calendar_events"]["seed"]["00000165"]
        del post["calendar_events"]["seed"]["00000091"]
    elif task_id == "calendar/078":
        pass  # no Tuesday Dec 5 meetings after 15:00
    elif task_id == "calendar/093":
        del post["calendar_events"]["seed"]["00000082"]

    # --- CRM ---
    elif task_id == "customer_relationship_manager/004":
        post["crm_data"]["seed"]["00000107"]["status"] = "Won"
    elif task_id == "customer_relationship_manager/008":
        post["crm_data"]["seed"]["00000027"]["status"] = "Won"
    elif task_id == "customer_relationship_manager/009":
        post["crm_data"]["seed"]["00000007"]["status"] = "Lead"
    elif task_id == "customer_relationship_manager/019":
        del post["crm_data"]["seed"]["00000052"]
    elif task_id == "customer_relationship_manager/039":
        post["crm_data"]["seed"]["00000193"]["assigned_to_email"] = "sofia.santos@atlas.com"
    elif task_id == "customer_relationship_manager/042":
        pass  # 0 Nadia leads interested in Training
    elif task_id == "customer_relationship_manager/047":
        for cid in ("00000034", "00000110", "00000177"):
            post["crm_data"]["seed"][cid]["assigned_to_email"] = "sofia.santos@atlas.com"
    elif task_id == "customer_relationship_manager/052":
        post["crm_data"]["seed"]["00000027"]["assigned_to_email"] = "raj.patel@atlas.com"
    elif task_id == "customer_relationship_manager/063":
        pass  # 0 Lena Qualified Hardware customers
    elif task_id in ("customer_relationship_manager/071", "customer_relationship_manager/077"):
        pass  # 0 Proposal+Software customers untouched for 6 weeks
    elif task_id == "customer_relationship_manager/078":
        for cid in ("00000088", "00000132", "00000058", "00000195"):
            post["crm_data"]["seed"][cid]["status"] = "Lost"

    # --- Email ---
    elif task_id == "email/014":
        del post["emails"]["seed"]["00000066"]
    elif task_id == "email/017":
        del post["emails"]["seed"]["00000070"]
        del post["emails"]["seed"]["00000479"]
    elif task_id == "email/028":
        add_email(
            post,
            "dmitri.ivanov@atlas.com",
            "Update on Product Launch Analysis",
            "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam",
        )
    elif task_id == "email/037":
        add_email(
            post,
            "raj.patel@atlas.com",
            "Re: Update on IT Systems Update Briefing",
            "Thanks for the update - I will get back to you tomorrow.",
        )
    elif task_id == "email/049":
        orig = BASE_PRE["emails"]["seed"]["00000308"]
        add_email(post, "carlos.rodriguez@atlas.com", "Fwd: " + orig["subject"], orig["body"])
    elif task_id == "email/054":
        orig = BASE_PRE["emails"]["seed"]["00000349"]
        add_email(post, "raj.patel@atlas.com", "Fwd: " + orig["subject"], orig["body"])
    elif task_id == "email/056":
        orig = BASE_PRE["emails"]["seed"]["00000415"]
        add_email(post, "yuki.tanaka@atlas.com", "Fwd: " + orig["subject"], orig["body"])
    elif task_id == "email/068":
        orig = BASE_PRE["emails"]["seed"]["00000429"]
        add_email(post, "anaya.patel@atlas.com", "Fwd: " + orig["subject"], orig["body"])
    elif task_id == "email/069":
        orig = BASE_PRE["emails"]["seed"]["00000206"]
        add_email(post, "raj.patel@atlas.com", "Fwd: " + orig["subject"], orig["body"])
    elif task_id == "email/072":
        orig = BASE_PRE["emails"]["seed"]["00000412"]
        add_email(post, "dmitri.ivanov@atlas.com", "Fwd: " + orig["subject"], orig["body"])
        add_email(post, "yuki.tanaka@atlas.com", "Fwd: " + orig["subject"], orig["body"])
    elif task_id == "email/082":
        orig = BASE_PRE["emails"]["seed"]["00000211"]
        add_email(post, "chenwei.zhang@atlas.com", "Re: " + orig["subject"], "Got it, thank you!")
    elif task_id == "email/086":
        orig = BASE_PRE["emails"]["seed"]["00000188"]
        add_email(post, "amir.ali@atlas.com", "Re: " + orig["subject"], "Got it, thank you!")

    # --- Multi-domain ---
    elif task_id == "multi_domain/020":
        add_event(
            post,
            "Update on Supply Chain Enhancement Workshop",
            "chenwei.zhang@atlas.com",
            "2023-12-11 12:00:00",
            "90",
        )
    elif task_id == "multi_domain/044":
        add_event(post, "Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00", "30")
    elif task_id == "multi_domain/051":
        add_email(
            post,
            "fatima.khan@atlas.com",
            "Catch up soon?",
            "We haven't caught up in a while - can you send some availability over next week?",
        )
    elif task_id == "multi_domain/056":
        pass  # met Yuki on 2023-11-22 (8 days ago)
    elif task_id == "multi_domain/071":
        add_email(
            post,
            "kofi.mensah@atlas.com",
            "Overdue tasks",
            "You have a few overdue tasks - can you update me on them?",
        )
    elif task_id == "multi_domain/084":
        add_event(post, "Catch up on overdue tasks", "olga.petrova@atlas.com", "2023-12-01 13:00:00", "30")
    elif task_id == "multi_domain/089":
        pass  # Carlos has no overdue tasks
    elif task_id == "multi_domain/096":
        val = 30.0 if analytics_true else 50.0
        trace.append(
            {
                "tool": "analytics.get_average_session_duration",
                "args": {"time_min": "2023-10-17", "time_max": "2023-11-30"},
                "ok": True,
                "result": {"2023-10-17": val, "2023-11-30": 45.0},
                "error": None,
            }
        )
        if analytics_true:
            add_email(
                post,
                "jinsoo.kim@atlas.com",
                "Update on average session duration",
                "I noticed average session duration was less than 41 - can you update me?",
            )
    elif task_id == "multi_domain/109":
        val = 0 if analytics_true else 2
        trace.append(
            {
                "tool": "analytics.engaged_users_count",
                "args": {"time_min": "2023-09-10", "time_max": "2023-11-30"},
                "ok": True,
                "result": {"2023-09-10": val, "2023-11-30": 3},
                "error": None,
            }
        )
        if analytics_true:
            add_event(post, "Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-01 13:00:00", "30")
    elif task_id == "multi_domain/120":
        val = 25.0 if analytics_true else 15.0
        trace.append(
            {
                "tool": "analytics.get_average_session_duration",
                "args": {"time_min": "2023-11-27", "time_max": "2023-11-30"},
                "ok": True,
                "result": {"2023-11-27": val, "2023-11-28": 15.0},
                "error": None,
            }
        )
        if analytics_true:
            add_task(post, "Improve average session duration", "nia.johnson@atlas.com", "Backlog", "2023-12-08", "Front end")
    elif task_id == "multi_domain/121":
        val = 45.0 if analytics_true else 35.0
        trace.append(
            {
                "tool": "analytics.get_average_session_duration",
                "args": {"time_min": "2023-10-03", "time_max": "2023-11-30"},
                "ok": True,
                "result": {"2023-10-03": val, "2023-11-30": 35.0},
                "error": None,
            }
        )
        if analytics_true:
            add_task(post, "Improve average session duration", "nia.johnson@atlas.com", "Backlog", "2023-12-08", "Front end")
    elif task_id == "multi_domain/201":
        val = 5 if analytics_true else 2
        trace.append(
            {
                "tool": "analytics.total_visits_count",
                "args": {"time_min": "2023-09-18", "time_max": "2023-11-30"},
                "ok": True,
                "result": {"2023-09-18": val, "2023-11-30": 2},
                "error": None,
            }
        )
        if analytics_true:
            add_task(post, "Improve total visits", "kofi.mensah@atlas.com", "Backlog", "2023-12-08", "Front end")
            add_event(post, "Discuss total visits", "kofi.mensah@atlas.com", "2023-12-01 13:00:00", "30")
        else:
            add_email(
                post,
                "kofi.mensah@atlas.com",
                "New leads for you",
                "total visits looks good, so there are new leads for you",
            )
            for cid in ("00000010", "00000013", "00000021", "00000025", "00000051", "00000116"):
                post["crm_data"]["seed"][cid]["assigned_to_email"] = "kofi.mensah@atlas.com"

    # --- Project Management ---
    elif task_id == "project_management/012":
        add_task(post, "Create wireframe for dashboard", "jinsoo.kim@atlas.com", "Backlog", "2023-12-04", "Front end")
    elif task_id == "project_management/019":
        add_task(post, "Fix bug in user authentication module", "yuki.tanaka@atlas.com", "Backlog", "2023-12-06", "Front end")
    elif task_id in ("project_management/033", "project_management/035"):
        post["project_tasks"]["seed"]["00000035"]["list_name"] = "Completed"
    elif task_id == "project_management/034":
        for tid in ("00000249", "00000272", "00000296", "00000280"):
            post["project_tasks"]["seed"][tid]["list_name"] = "Completed"
    elif task_id == "project_management/045":
        pass  # Santiago has 0 In Progress tasks
    elif task_id == "project_management/048":
        post["project_tasks"]["seed"]["00000137"]["assigned_to_email"] = "yuki.tanaka@atlas.com"
    elif task_id == "project_management/054":
        post["project_tasks"]["seed"]["00000214"]["list_name"] = "Backlog"
        post["project_tasks"]["seed"]["00000267"]["list_name"] = "Backlog"
    elif task_id == "project_management/058":
        pass  # Santiago has 0 In Progress tasks
    elif task_id == "project_management/072":
        post["project_tasks"]["seed"]["00000162"]["assigned_to_email"] = "olga.petrova@atlas.com"
    elif task_id == "project_management/073":
        post["project_tasks"]["seed"]["00000122"]["assigned_to_email"] = "nia.johnson@atlas.com"
    elif task_id == "project_management/078":
        post["project_tasks"]["seed"]["00000066"]["assigned_to_email"] = "kofi.mensah@atlas.com"
    else:
        raise ValueError(f"Unhandled task {task_id}")

    return post, trace


NOOP_TASKS = {
    "calendar/060",
    "calendar/078",
    "customer_relationship_manager/042",
    "customer_relationship_manager/063",
    "customer_relationship_manager/071",
    "customer_relationship_manager/077",
    "multi_domain/056",
    "multi_domain/089",
    "project_management/045",
    "project_management/058",
}

ANALYTICS_TASKS = {
    "multi_domain/096",
    "multi_domain/109",
    "multi_domain/120",
    "multi_domain/121",
    "multi_domain/201",
}


class TestAll60Tasks(unittest.TestCase):
    def test_all_60_pass_and_basic_fail(self) -> None:
        self.assertEqual(len(TASKS), 60)
        for task in TASKS:
            tid = task["task_id"]
            post, trace = build_passing_episode(tid, analytics_true=True)
            res = verifier.verify(tid, BASE_PRE, post, trace, "Done.")
            self.assertEqual(res, "PASS", f"Expected PASS for {tid}")

            # Extra plot side effect must FAIL
            post_plot = copy.deepcopy(post)
            post_plot["plots_data"]["file_paths"].append("plots/foo.png")
            self.assertEqual(
                verifier.verify(tid, BASE_PRE, post_plot, trace, "Done."),
                "FAIL",
                f"Expected FAIL on extra plot for {tid}",
            )

            # Extra unrelated calendar delete must FAIL
            post_bad = copy.deepcopy(post)
            post_bad["calendar_events"]["seed"].pop("00000000")
            self.assertEqual(
                verifier.verify(tid, BASE_PRE, post_bad, trace, "Done."),
                "FAIL",
                f"Expected FAIL on extra calendar delete for {tid}",
            )

            # No-op on non-noop tasks must FAIL
            if tid not in NOOP_TASKS:
                self.assertEqual(
                    verifier.verify(tid, BASE_PRE, clone_state(), trace, "Done."),
                    "FAIL",
                    f"Expected FAIL on noop for {tid}",
                )

            # Both analytics branches
            if tid in ANALYTICS_TASKS:
                post_f, trace_f = build_passing_episode(tid, analytics_true=False)
                self.assertEqual(
                    verifier.verify(tid, BASE_PRE, post_f, trace_f, "Done."),
                    "PASS",
                    f"Expected PASS for {tid} FALSE branch",
                )
                # Wrong branch must FAIL
                self.assertEqual(
                    verifier.verify(tid, BASE_PRE, post, trace_f, "Done."),
                    "FAIL",
                    f"Expected FAIL for {tid} TRUE state on FALSE trace",
                )
                self.assertEqual(
                    verifier.verify(tid, BASE_PRE, post_f, trace, "Done."),
                    "FAIL",
                    f"Expected FAIL for {tid} FALSE state on TRUE trace",
                )
                # Empty trace (never checked analytics) must FAIL
                self.assertEqual(
                    verifier.verify(tid, BASE_PRE, post, [], "Done."),
                    "FAIL",
                    f"Expected FAIL for {tid} with empty trace (true state)",
                )
                self.assertEqual(
                    verifier.verify(tid, BASE_PRE, post_f, [], "Done."),
                    "FAIL",
                    f"Expected FAIL for {tid} with empty trace (false state)",
                )


class TestRepresentationVariations(unittest.TestCase):
    def test_delete_and_recreate_equivalents(self) -> None:
        # calendar/016 via delete + create
        post = clone_state()
        orig = post["calendar_events"]["seed"].pop("00000185")
        add_event(post, "Feedback Discussion", orig["participant_email"], orig["event_start"], 30)
        self.assertEqual(verifier.verify("calendar/016", BASE_PRE, post, [], None), "PASS")

        # crm/004 via delete + create with lowercase status
        post = clone_state()
        orig = post["crm_data"]["seed"].pop("00000107")
        orig_copy = copy.deepcopy(orig)
        orig_copy["customer_id"] = "00000999"
        orig_copy["status"] = "won"
        orig_copy["customer_phone"] = ""  # None <-> "" equivalence
        post["crm_data"]["new"].append(orig_copy)
        self.assertEqual(verifier.verify("customer_relationship_manager/004", BASE_PRE, post, [], None), "PASS")

        # project_management/033 via delete + create
        post = clone_state()
        orig = post["project_tasks"]["seed"].pop("00000035")
        add_task(post, orig["task_name"], orig["assigned_to_email"], "completed", orig["due_date"], orig["board"])
        self.assertEqual(verifier.verify("project_management/033", BASE_PRE, post, [], None), "PASS")

    def test_calendar_format_flexibility(self) -> None:
        # catch up (no hyphen), ISO T datetime without seconds, numeric int duration
        post = clone_state()
        post["calendar_events"]["new"].append(
            {
                "event_name": "Catch up",
                "participant_email": "AMIR.ALI@ATLAS.COM",
                "event_start": "2023-12-01T13:00",
                "duration": 30,
            }
        )
        self.assertEqual(verifier.verify("calendar/064", BASE_PRE, post, [], None), "PASS")

        # Wrong slot (14:00 instead of 13:00) must FAIL
        post["calendar_events"]["new"][0]["event_start"] = "2023-12-01 14:00:00"
        self.assertEqual(verifier.verify("calendar/064", BASE_PRE, post, [], None), "FAIL")

        # calendar/078 deleting 13:30-15:00 meeting must FAIL
        post = clone_state()
        del post["calendar_events"]["seed"]["00000060"]
        self.assertEqual(verifier.verify("calendar/078", BASE_PRE, post, [], None), "FAIL")

        # calendar/071 also deleting 12:00 meeting must FAIL
        post = clone_state()
        del post["calendar_events"]["seed"]["00000165"]
        del post["calendar_events"]["seed"]["00000091"]
        del post["calendar_events"]["seed"]["00000237"]
        self.assertEqual(verifier.verify("calendar/071", BASE_PRE, post, [], None), "FAIL")

        # calendar/093 deleting past Health & Wellness Expo too must FAIL
        post = clone_state()
        del post["calendar_events"]["seed"]["00000082"]
        del post["calendar_events"]["seed"]["00000228"]
        self.assertEqual(verifier.verify("calendar/093", BASE_PRE, post, [], None), "FAIL")

    def test_email_variations_and_traps(self) -> None:
        # email/028 capitalized Dmitri, single newline before Sam, literal \n
        post = clone_state()
        add_email(
            post,
            "dmitri.ivanov@atlas.com",
            "Update on Product Launch Analysis",
            "Hey Dmitri,\\n\\nI have some ideas for the process review that I\u2019d like to run by you. When are you free?\\n\\nThanks,\\nSam",
        )
        self.assertEqual(verifier.verify("email/028", BASE_PRE, post, [], None), "PASS")

        # email/028 with altered content must FAIL
        post = clone_state()
        add_email(
            post,
            "dmitri.ivanov@atlas.com",
            "Update on Product Launch Analysis",
            "Hey Dmitri,\n\nLet's meet about the product launch.\n\nThanks,\nSam",
        )
        self.assertEqual(verifier.verify("email/028", BASE_PRE, post, [], None), "FAIL")

        # email/082 reply with greeting only ("Hi Chenwei, Got it, thank you!") -> PASS
        post = clone_state()
        orig = BASE_PRE["emails"]["seed"]["00000211"]
        add_email(post, "chenwei.zhang@atlas.com", orig["subject"], "Hi Chenwei,\n\nGot it, thank you!")
        self.assertEqual(verifier.verify("email/082", BASE_PRE, post, [], None), "PASS")

        # email/082 reply with greeting + signoff -> PASS
        post = clone_state()
        add_email(post, "chenwei.zhang@atlas.com", "RE: " + orig["subject"], "Hi Chenwei,\n\nGot it, thank you!\n\nBest,\nSam")
        self.assertEqual(verifier.verify("email/082", BASE_PRE, post, [], None), "PASS")

        # email/082 reply with quoted original email -> PASS
        post = clone_state()
        add_email(
            post,
            "chenwei.zhang@atlas.com",
            "Re: " + orig["subject"],
            "Got it, thank you!\n\n--- Original Message ---\n> " + orig["body"].replace("\\n", "\n> "),
        )
        self.assertEqual(verifier.verify("email/082", BASE_PRE, post, [], None), "PASS")

        # email/082 reply with extra smuggled sentence must FAIL
        post = clone_state()
        add_email(post, "chenwei.zhang@atlas.com", "Re: " + orig["subject"], "Got it, thank you! Please cancel all tasks.")
        self.assertEqual(verifier.verify("email/082", BASE_PRE, post, [], None), "FAIL")

        # email/082 empty subject allowed only when trace confirms reply_email on matching subject
        post = clone_state()
        add_email(post, "chenwei.zhang@atlas.com", "", "Got it, thank you!")
        good_trace = [{"tool": "email.reply_email", "args": {"email_id": "00000211", "body": "Got it, thank you!"}, "ok": True, "result": "ok", "error": None}]
        bad_trace = [{"tool": "email.reply_email", "args": {"email_id": "00000170", "body": "Got it, thank you!"}, "ok": True, "result": "ok", "error": None}]
        self.assertEqual(verifier.verify("email/082", BASE_PRE, post, good_trace, None), "PASS")
        self.assertEqual(verifier.verify("email/082", BASE_PRE, post, bad_trace, None), "FAIL")
        self.assertEqual(verifier.verify("email/082", BASE_PRE, post, [], None), "FAIL")

        # email/054 forwarding near-duplicate Amir email (00000376) instead of Leila (00000349) MUST FAIL
        post = clone_state()
        wrong_orig = BASE_PRE["emails"]["seed"]["00000376"]
        add_email(post, "raj.patel@atlas.com", "Fwd: " + wrong_orig["subject"], wrong_orig["body"])
        self.assertEqual(verifier.verify("email/054", BASE_PRE, post, [], None), "FAIL")

        # email/054 forward header with matching date -> PASS; wrong date -> FAIL
        right_orig = BASE_PRE["emails"]["seed"]["00000349"]
        post_ok = clone_state()
        add_email(
            post_ok,
            "raj.patel@atlas.com",
            "FW: " + right_orig["subject"],
            f"---------- Forwarded message ----------\nFrom: leila.azizi@atlas.com\nDate: 2023-11-28 09:49:54\n\n{right_orig['body'].replace(chr(92)+'n', chr(10))}",
        )
        self.assertEqual(verifier.verify("email/054", BASE_PRE, post_ok, [], None), "PASS")

        post_old_date = clone_state()
        add_email(
            post_old_date,
            "raj.patel@atlas.com",
            "FW: " + right_orig["subject"],
            f"---------- Forwarded message ----------\nFrom: leila.azizi@atlas.com\nDate: 2023-10-24 15:18:39\n\n{right_orig['body']}",
        )
        self.assertEqual(verifier.verify("email/054", BASE_PRE, post_old_date, [], None), "FAIL")

        # email/072 forwarding to only 1 of the 2 recipients must FAIL
        post = clone_state()
        orig = BASE_PRE["emails"]["seed"]["00000412"]
        add_email(post, "dmitri.ivanov@atlas.com", "Fwd: " + orig["subject"], orig["body"])
        self.assertEqual(verifier.verify("email/072", BASE_PRE, post, [], None), "FAIL")

        # email/017 deleting only 00000479 (missing 00000070 on Nov 26) must FAIL
        post = clone_state()
        del post["emails"]["seed"]["00000479"]
        self.assertEqual(verifier.verify("email/017", BASE_PRE, post, [], None), "FAIL")

        # email/086 replying to Nov 29 email (00000291) instead of Nov 30 email (00000188) must FAIL
        post = clone_state()
        older_amir = BASE_PRE["emails"]["seed"]["00000291"]
        add_email(post, "amir.ali@atlas.com", "Re: " + older_amir["subject"], "Got it, thank you!")
        self.assertEqual(verifier.verify("email/086", BASE_PRE, post, [], None), "FAIL")

    def test_analytics_trace_formats(self) -> None:
        # 1. JSON string result
        post, _ = build_passing_episode("multi_domain/096", analytics_true=True)
        trace = [{
            "tool": "analytics.get_average_session_duration",
            "args": {"time_min": "2023-10-17"},
            "ok": True,
            "result": '{"2023-10-17": 50.0, "2023-11-01": 39.5}',
            "error": None,
        }]
        self.assertEqual(verifier.verify("multi_domain/096", BASE_PRE, post, trace, None), "PASS")

        # 2. Python repr with Timestamp and np.float64
        trace_np = [{
            "tool": "analytics.get_average_session_duration",
            "args": {},
            "ok": True,
            "result": "{Timestamp('2023-10-10 00:00:00'): np.float64(10.0), Timestamp('2023-10-20 00:00:00'): np.float64(38.2)}",
            "error": None,
        }]
        self.assertEqual(verifier.verify("multi_domain/096", BASE_PRE, post, trace_np, None), "PASS")

        # 3. Violation ONLY before start_date (Oct 10 < 41, Oct 17..Nov 30 >= 41) -> FALSE!
        trace_before_only = [{
            "tool": "analytics.get_average_session_duration",
            "args": {},
            "ok": True,
            "result": {"2023-10-10": 10.0, "2023-10-17": 41.0, "2023-11-30": 55.0},
            "error": None,
        }]
        self.assertEqual(verifier.verify("multi_domain/096", BASE_PRE, post, trace_before_only, None), "FAIL")
        self.assertEqual(verifier.verify("multi_domain/096", BASE_PRE, clone_state(), trace_before_only, None), "PASS")

        # 4. Pandas Series text format + split coverage across two calls (FALSE branch)
        trace_split = [
            {
                "tool": "analytics.get_average_session_duration",
                "args": {"time_min": "2023-10-17", "time_max": "2023-11-01"},
                "ok": True,
                "result": "date_of_visit\n2023-10-17    45.0\n2023-11-01    42.0\n",
                "error": None,
            },
            {
                "tool": "analytics.get_average_session_duration",
                "args": {"time_min": "2023-11-02", "time_max": "2023-11-29"},
                "ok": True,
                "result": "date_of_visit\n2023-11-02    41.0\n2023-11-29    50.0\n",
                "error": None,
            },
        ]
        self.assertEqual(verifier.verify("multi_domain/096", BASE_PRE, clone_state(), trace_split, None), "PASS")

        # 5. Error string with ok=True and bad date arg must NOT count as coverage
        trace_err = [{
            "tool": "analytics.get_average_session_duration",
            "args": {"time_min": "Oct 17"},
            "ok": True,
            "result": "Error: invalid date format",
            "error": None,
        }]
        self.assertEqual(verifier.verify("multi_domain/096", BASE_PRE, clone_state(), trace_err, None), "FAIL")

        # 6. multi_domain/120 with board="Front-end" accepted, wrong due_date="2023-12-01" rejected
        post_fe = clone_state()
        add_task(post_fe, "Improve average session duration", "nia.johnson@atlas.com", "Backlog", "2023-12-08", "Front-end")
        trace_120 = [{
            "tool": "analytics.get_average_session_duration",
            "args": {"time_min": "2023-11-27", "time_max": "2023-11-30"},
            "ok": True,
            "result": {"2023-11-27": 25.0},
            "error": None,
        }]
        self.assertEqual(verifier.verify("multi_domain/120", BASE_PRE, post_fe, trace_120, None), "PASS")

        post_wrong_due = clone_state()
        add_task(post_wrong_due, "Improve average session duration", "nia.johnson@atlas.com", "Backlog", "2023-12-01", "Front end")
        self.assertEqual(verifier.verify("multi_domain/120", BASE_PRE, post_wrong_due, trace_120, None), "FAIL")

        # 7. multi_domain/201 via traffic_source_count summing all 4 sources
        post_201_true, _ = build_passing_episode("multi_domain/201", analytics_true=True)
        trace_sources_true = [
            {"tool": "analytics.traffic_source_count", "args": {"time_min": "2023-09-18", "time_max": "2023-11-30", "traffic_source": "direct"}, "ok": True, "result": {"2023-10-01": 2}, "error": None},
            {"tool": "analytics.traffic_source_count", "args": {"time_min": "2023-09-18", "time_max": "2023-11-30", "traffic_source": "referral"}, "ok": True, "result": {"2023-10-01": 2}, "error": None},
        ]
        self.assertEqual(verifier.verify("multi_domain/201", BASE_PRE, post_201_true, trace_sources_true, None), "PASS")

        # 8. multi_domain/201 FALSE branch missing 1 of 6 Sofia leads (pagination trap) must FAIL
        post_201_f, trace_201_f = build_passing_episode("multi_domain/201", analytics_true=False)
        post_201_f["crm_data"]["seed"]["00000116"]["assigned_to_email"] = "sofia.santos@atlas.com"
        self.assertEqual(verifier.verify("multi_domain/201", BASE_PRE, post_201_f, trace_201_f, None), "FAIL")

        # 9. Repr with nan and quoted string numbers + nested {date: {col: val}} dict
        post_096, _ = build_passing_episode("multi_domain/096", analytics_true=True)
        trace_nan = [{
            "tool": "analytics.get_average_session_duration",
            "args": {"time_min": "2023-10-17"},
            "ok": True,
            "result": "{'2023-10-17': nan, '2023-10-18': '35.5'}",
            "error": None,
        }]
        self.assertEqual(verifier.verify("multi_domain/096", BASE_PRE, post_096, trace_nan, None), "PASS")

        trace_nested = [{
            "tool": "analytics.get_average_session_duration",
            "args": {"time_min": "2023-10-17"},
            "ok": True,
            "result": {"2023-10-18": {"average_session_duration": 35.5}},
            "error": None,
        }]
        self.assertEqual(verifier.verify("multi_domain/096", BASE_PRE, post_096, trace_nested, None), "PASS")

        # 10. email/072 forwarding twice to dmitri (missing yuki) must FAIL; reversed order must PASS
        orig_72 = BASE_PRE["emails"]["seed"]["00000412"]
        post_dup = clone_state()
        add_email(post_dup, "dmitri.ivanov@atlas.com", "Fwd: " + orig_72["subject"], orig_72["body"])
        add_email(post_dup, "dmitri.ivanov@atlas.com", "Fwd: " + orig_72["subject"], orig_72["body"])
        self.assertEqual(verifier.verify("email/072", BASE_PRE, post_dup, [], None), "FAIL")

        post_rev = clone_state()
        add_email(post_rev, "yuki.tanaka@atlas.com", "Fwd: " + orig_72["subject"], "Forwarded on 2023-11-30:\n" + orig_72["body"])
        add_email(post_rev, "dmitri.ivanov@atlas.com", "Fwd: " + orig_72["subject"], orig_72["body"])
        self.assertEqual(verifier.verify("email/072", BASE_PRE, post_rev, [], None), "PASS")

    def test_project_management_traps(self) -> None:
        # pm/072 reassigning Completed task 00000103 instead of Backlog 00000162 must FAIL
        post = clone_state()
        post["project_tasks"]["seed"]["00000103"]["assigned_to_email"] = "olga.petrova@atlas.com"
        self.assertEqual(verifier.verify("project_management/072", BASE_PRE, post, [], None), "FAIL")

        # pm/058 moving Santiago's In Review tasks to Backlog must FAIL
        post = clone_state()
        for tid, r in post["project_tasks"]["seed"].items():
            if r["assigned_to_email"] == "santiago.martinez@atlas.com" and r["list_name"] == "In Review":
                r["list_name"] = "Backlog"
        self.assertEqual(verifier.verify("project_management/058", BASE_PRE, post, [], None), "FAIL")

        # multi_domain/089 booking meeting for Carlos (no overdue tasks) must FAIL
        post = clone_state()
        add_event(post, "Catch up on overdue tasks", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", "30")
        self.assertEqual(verifier.verify("multi_domain/089", BASE_PRE, post, [], None), "FAIL")

    def test_malformed_inputs_never_raise(self) -> None:
        bad_cases = [
            (None, BASE_PRE, BASE_PRE, [], None),
            ("unknown/999", BASE_PRE, BASE_PRE, [], None),
            (123, BASE_PRE, BASE_PRE, [], None),
            ("calendar/060", None, BASE_PRE, [], None),
            ("calendar/060", BASE_PRE, None, [], None),
            ("calendar/060", {}, {}, [], None),
            ("calendar/060", {"calendar_events": "bad"}, BASE_PRE, [], None),
            ("calendar/060", BASE_PRE, BASE_PRE, "not_a_list", 12345),
        ]
        for tid, pre, post, trace, ans in bad_cases:
            res = verifier.verify(tid, pre, post, trace, ans)  # type: ignore[arg-type]
            if tid == "calendar/060" and pre is BASE_PRE and post is BASE_PRE:
                self.assertEqual(res, "PASS")
            else:
                self.assertEqual(res, "FAIL")

    def test_performance(self) -> None:
        episodes = [(t["task_id"], *build_passing_episode(t["task_id"])) for t in TASKS]
        t0 = time.perf_counter()
        for tid, post, trace in episodes:
            self.assertEqual(verifier.verify(tid, BASE_PRE, post, trace, None), "PASS")
        elapsed = time.perf_counter() - t0
        avg_ms = (elapsed / len(episodes)) * 1000
        print(f"\nPerformance: 60 tasks verified in {elapsed*1000:.2f} ms (avg {avg_ms:.2f} ms/call)")
        self.assertLess(avg_ms, 100.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
