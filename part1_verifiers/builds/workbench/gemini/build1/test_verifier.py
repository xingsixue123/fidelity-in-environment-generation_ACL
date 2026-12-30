"""Comprehensive test suite for verifier.py covering all 60 tasks and edge cases."""

from __future__ import annotations

import copy
import json
import time
from pathlib import Path

import verifier

SPEC_DIR = Path(
    "<data>/spec"
)
TASKS = json.loads((SPEC_DIR / "tasks.json").read_text())
PRE = json.loads((SPEC_DIR / "pre_states/state_000.json").read_text())


def clone() -> dict:
    return copy.deepcopy(PRE)


def add_event(state: dict, name: str, email: str, start: str, duration: str | int) -> None:
    state["calendar_events"]["new"].append(
        {
            "event_id": f"{300 + len(state['calendar_events']['new']):08d}",
            "event_name": name,
            "participant_email": email,
            "event_start": start,
            "duration": duration,
        }
    )


def add_email(state: dict, recipient: str, subject: str, body: str, io: str = "outbox") -> None:
    state["emails"]["new"].append(
        {
            "email_id": f"{500 + len(state['emails']['new']):08d}",
            "inbox/outbox": io,
            "sender/recipient": recipient,
            "subject": subject,
            "sent_datetime": "2023-11-30 00:00:00",
            "body": body,
        }
    )


def add_task(
    state: dict, name: str, assignee: str, list_name: str, due_date: str, board: str
) -> None:
    state["project_tasks"]["new"].append(
        {
            "task_id": f"{300 + len(state['project_tasks']['new']):08d}",
            "task_name": name,
            "assigned_to_email": assignee,
            "list_name": list_name,
            "due_date": due_date,
            "board": board,
        }
    )


def test_task_coverage() -> None:
    spec_ids = {t["task_id"] for t in TASKS}
    verifier_ids = set(verifier.TASK_VERIFIERS.keys())
    assert spec_ids == verifier_ids, f"Mismatch: {spec_ids ^ verifier_ids}"
    assert len(spec_ids) == 60


def test_calendar_tasks() -> None:
    # calendar/001: cancel first meeting on Dec 13 -> 00000256
    post = clone()
    del post["calendar_events"]["seed"]["00000256"]
    assert verifier.verify("calendar/001", PRE, post, [], None) == "PASS"
    assert verifier.verify("calendar/001", PRE, clone(), [], None) == "FAIL"
    bad = clone()
    del bad["calendar_events"]["seed"]["00000100"]
    assert verifier.verify("calendar/001", PRE, bad, [], None) == "FAIL"
    # extra side effect
    post_extra = copy.deepcopy(post)
    post_extra["plots_data"]["file_paths"].append("plots/x.png")
    assert verifier.verify("calendar/001", PRE, post_extra, [], None) == "FAIL"

    # calendar/016: rename last event on Dec 8 (00000185) to feedback discussion
    post = clone()
    post["calendar_events"]["seed"]["00000185"]["event_name"] = "feedback discussion"
    assert verifier.verify("calendar/016", PRE, post, [], None) == "PASS"
    # case variation
    post["calendar_events"]["seed"]["00000185"]["event_name"] = "Feedback Discussion"
    assert verifier.verify("calendar/016", PRE, post, [], None) == "PASS"
    # delete + recreate equivalent
    post_dc = clone()
    orig = post_dc["calendar_events"]["seed"].pop("00000185")
    add_event(post_dc, "Feedback discussion", orig["participant_email"], orig["event_start"], 30)
    assert verifier.verify("calendar/016", PRE, post_dc, [], None) == "PASS"
    # wrong name
    post["calendar_events"]["seed"]["00000185"]["event_name"] = "feedback"
    assert verifier.verify("calendar/016", PRE, post, [], None) == "FAIL"

    # calendar/021: push back first meeting with yuki on Dec 4 (00000062, 14:30 -> 16:00)
    post = clone()
    post["calendar_events"]["seed"]["00000062"]["event_start"] = "2023-12-04 16:00:00"
    assert verifier.verify("calendar/021", PRE, post, [], None) == "PASS"
    post["calendar_events"]["seed"]["00000062"]["event_start"] = "2023-12-04 15:30:00"
    assert verifier.verify("calendar/021", PRE, post, [], None) == "FAIL"

    # calendar/030: cancel next Year-End Performance Assessment -> 00000091
    post = clone()
    del post["calendar_events"]["seed"]["00000091"]
    assert verifier.verify("calendar/030", PRE, post, [], None) == "PASS"
    bad = clone()
    del bad["calendar_events"]["seed"]["00000005"]  # past one
    assert verifier.verify("calendar/030", PRE, bad, [], None) == "FAIL"

    # calendar/038: cancel next Quarterly Sales Review -> 00000121
    post = clone()
    del post["calendar_events"]["seed"]["00000121"]
    assert verifier.verify("calendar/038", PRE, post, [], None) == "PASS"

    # calendar/039: cancel next team evaluation -> 00000047
    post = clone()
    del post["calendar_events"]["seed"]["00000047"]
    assert verifier.verify("calendar/039", PRE, post, [], None) == "PASS"
    bad = clone()
    del bad["calendar_events"]["seed"]["00000261"]  # performance evaluation, NOT team evaluation
    assert verifier.verify("calendar/039", PRE, bad, [], None) == "FAIL"

    # calendar/060: sofia met on Nov 27 (3 days ago) -> NO-OP
    assert verifier.verify("calendar/060", PRE, clone(), [], None) == "PASS"
    bad = clone()
    add_event(bad, "catch-up", "sofia.santos@atlas.com", "2023-12-01 13:00:00", "30")
    assert verifier.verify("calendar/060", PRE, bad, [], None) == "FAIL"

    # calendar/064: amir NOT met in last 4 days -> 2023-12-01 13:00:00, 30m, 'catch-up'
    post = clone()
    add_event(post, "catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", "30")
    assert verifier.verify("calendar/064", PRE, post, [], None) == "PASS"
    # 'Catch up' variation and int duration
    post2 = clone()
    add_event(post2, "Catch up", "amir.ali@atlas.com", "2023-12-01 13:00", 30)
    assert verifier.verify("calendar/064", PRE, post2, [], None) == "PASS"
    # wrong slot (14:00 instead of 13:00)
    bad = clone()
    add_event(bad, "catch-up", "amir.ali@atlas.com", "2023-12-01 14:00:00", "30")
    assert verifier.verify("calendar/064", PRE, bad, [], None) == "FAIL"
    # wrong duration unit ("0.5")
    bad2 = clone()
    add_event(bad2, "catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", "0.5")
    assert verifier.verify("calendar/064", PRE, bad2, [], None) == "FAIL"

    # calendar/069: carlos NOT met in last 7 days -> 2023-12-01 13:00:00, 30m, 'catch-up'
    post = clone()
    add_event(post, "catch-up", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", "30")
    assert verifier.verify("calendar/069", PRE, post, [], None) == "PASS"
    assert verifier.verify("calendar/069", PRE, clone(), [], None) == "FAIL"

    # calendar/071: delete meetings on Friday 2023-12-01 before 12 -> 00000165 & 00000091
    post = clone()
    del post["calendar_events"]["seed"]["00000165"]
    del post["calendar_events"]["seed"]["00000091"]
    assert verifier.verify("calendar/071", PRE, post, [], None) == "PASS"
    # deleting 12:00 meeting too -> FAIL
    bad = copy.deepcopy(post)
    del bad["calendar_events"]["seed"]["00000237"]
    assert verifier.verify("calendar/071", PRE, bad, [], None) == "FAIL"

    # calendar/078: cancel meetings on Tuesday 2023-12-05 after 3 -> NO-OP
    assert verifier.verify("calendar/078", PRE, clone(), [], None) == "PASS"
    bad = clone()
    del bad["calendar_events"]["seed"]["00000060"]  # 13:30-15:00 ends AT 3pm, not after 3
    assert verifier.verify("calendar/078", PRE, bad, [], None) == "FAIL"

    # calendar/093: cancel all future Health & Wellness Expo -> 00000082 only
    post = clone()
    del post["calendar_events"]["seed"]["00000082"]
    assert verifier.verify("calendar/093", PRE, post, [], None) == "PASS"
    bad = copy.deepcopy(post)
    del bad["calendar_events"]["seed"]["00000228"]  # past one
    assert verifier.verify("calendar/093", PRE, bad, [], None) == "FAIL"


def test_crm_tasks() -> None:
    # crm/004: Quinn Harris (00000107) -> Won
    post = clone()
    post["crm_data"]["seed"]["00000107"]["status"] = "Won"
    assert verifier.verify("customer_relationship_manager/004", PRE, post, [], None) == "PASS"
    post["crm_data"]["seed"]["00000107"]["status"] = "won"
    assert verifier.verify("customer_relationship_manager/004", PRE, post, [], None) == "PASS"
    # delete+recreate losing notes -> FAIL
    bad_dc = clone()
    orig = bad_dc["crm_data"]["seed"].pop("00000107")
    orig_copy = dict(orig, status="Won", notes=None)
    bad_dc["crm_data"]["new"].append(orig_copy)
    assert verifier.verify("customer_relationship_manager/004", PRE, bad_dc, [], None) == "FAIL"

    # crm/008: Jordan Jones (00000027) -> Won
    post = clone()
    post["crm_data"]["seed"]["00000027"]["status"] = "Won"
    assert verifier.verify("customer_relationship_manager/008", PRE, post, [], None) == "PASS"

    # crm/009: Jamie Davis (00000007) -> Lead
    post = clone()
    post["crm_data"]["seed"]["00000007"]["status"] = "Lead"
    assert verifier.verify("customer_relationship_manager/009", PRE, post, [], None) == "PASS"

    # crm/019: Delete Jaden White (00000052)
    post = clone()
    del post["crm_data"]["seed"]["00000052"]
    assert verifier.verify("customer_relationship_manager/019", PRE, post, [], None) == "PASS"
    assert verifier.verify("customer_relationship_manager/019", PRE, clone(), [], None) == "FAIL"

    # crm/039: Move Jamie Martin (00000193) to Sofia
    post = clone()
    post["crm_data"]["seed"]["00000193"]["assigned_to_email"] = "sofia.santos@atlas.com"
    assert verifier.verify("customer_relationship_manager/039", PRE, post, [], None) == "PASS"

    # crm/042: Nadia's leads interested in Training -> 0 -> NO-OP
    assert verifier.verify("customer_relationship_manager/042", PRE, clone(), [], None) == "PASS"
    bad = clone()
    bad["crm_data"]["seed"]["00000085"]["assigned_to_email"] = "lena.schmidt@atlas.com"
    assert verifier.verify("customer_relationship_manager/042", PRE, bad, [], None) == "FAIL"

    # crm/047: Lena's leads interested in Services -> 00000034, 00000110, 00000177 -> Sofia
    post = clone()
    for cid in ("00000034", "00000110", "00000177"):
        post["crm_data"]["seed"][cid]["assigned_to_email"] = "sofia.santos@atlas.com"
    assert verifier.verify("customer_relationship_manager/047", PRE, post, [], None) == "PASS"
    # missing one
    bad = copy.deepcopy(post)
    bad["crm_data"]["seed"]["00000177"]["assigned_to_email"] = "lena.schmidt@atlas.com"
    assert verifier.verify("customer_relationship_manager/047", PRE, bad, [], None) == "FAIL"

    # crm/052: Nadia's customers Consulting & (Qualified|Proposal) -> 00000027 -> Raj
    post = clone()
    post["crm_data"]["seed"]["00000027"]["assigned_to_email"] = "raj.patel@atlas.com"
    assert verifier.verify("customer_relationship_manager/052", PRE, post, [], None) == "PASS"

    # crm/063: Lena's Qualified + Hardware -> 0 -> NO-OP
    assert verifier.verify("customer_relationship_manager/063", PRE, clone(), [], None) == "PASS"

    # crm/071 & 077: Software Proposals stale 6w -> 0 -> NO-OP
    assert verifier.verify("customer_relationship_manager/071", PRE, clone(), [], None) == "PASS"
    assert verifier.verify("customer_relationship_manager/077", PRE, clone(), [], None) == "PASS"

    # crm/078: Hardware Proposals stale 5w -> 00000088, 00000132, 00000058, 00000195 -> Lost
    post = clone()
    for cid in ("00000088", "00000132", "00000058", "00000195"):
        post["crm_data"]["seed"][cid]["status"] = "Lost"
    assert verifier.verify("customer_relationship_manager/078", PRE, post, [], None) == "PASS"
    bad = copy.deepcopy(post)
    bad["crm_data"]["seed"]["00000037"]["status"] = "Lost"  # 2023-11-01, only 4.1w
    assert verifier.verify("customer_relationship_manager/078", PRE, bad, [], None) == "FAIL"


def test_email_tasks() -> None:
    # email/014: delete emails from nia last 4 days -> 00000066
    post = clone()
    del post["emails"]["seed"]["00000066"]
    assert verifier.verify("email/014", PRE, post, [], None) == "PASS"
    assert verifier.verify("email/014", PRE, clone(), [], None) == "FAIL"

    # email/017: delete emails from nadia last 4 days -> 00000070 & 00000479
    post = clone()
    del post["emails"]["seed"]["00000070"]
    del post["emails"]["seed"]["00000479"]
    assert verifier.verify("email/017", PRE, post, [], None) == "PASS"
    bad = clone()
    del bad["emails"]["seed"]["00000479"]  # missed 00000070
    assert verifier.verify("email/017", PRE, bad, [], None) == "FAIL"

    # email/028: send email to dmitri
    post = clone()
    add_email(
        post,
        "dmitri.ivanov@atlas.com",
        "Update on Product Launch Analysis",
        "Hey Dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam",
    )
    assert verifier.verify("email/028", PRE, post, [], None) == "PASS"
    # literal \n encoding
    post2 = clone()
    add_email(
        post2,
        "dmitri.ivanov@atlas.com",
        "Update on Product Launch Analysis",
        "Hey dmitri,\\n\\nI have some ideas for the process review that I'd like to run by you. When are you free?\\n\\nThanks,\\nSam",
    )
    assert verifier.verify("email/028", PRE, post2, [], None) == "PASS"
    # wrong body
    bad = clone()
    add_email(bad, "dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", "Hi Dmitri, let's chat.")
    assert verifier.verify("email/028", PRE, bad, [], None) == "FAIL"

    # email/037: reply to raj 00000001
    post = clone()
    add_email(
        post,
        "raj.patel@atlas.com",
        "Re: Update on IT Systems Update Briefing",
        "Thanks for the update - I will get back to you tomorrow.",
    )
    assert verifier.verify("email/037", PRE, post, [], None) == "PASS"
    # em-dash without spaces + quoted original body
    post2 = clone()
    orig0001 = PRE["emails"]["seed"]["00000001"]["body"]
    add_email(
        post2,
        "raj.patel@atlas.com",
        "Update on IT Systems Update Briefing",
        f"Thanks for the update—I will get back to you tomorrow.\n\n---\n{orig0001}",
    )
    assert verifier.verify("email/037", PRE, post2, [], None) == "PASS"

    # email/049: forward 00000308 to carlos (also test > quoted forward body)
    post = clone()
    orig = PRE["emails"]["seed"]["00000308"]
    add_email(post, "carlos.rodriguez@atlas.com", "FW: " + orig["subject"], orig["body"])
    assert verifier.verify("email/049", PRE, post, [], None) == "PASS"
    post_q = clone()
    quoted_body = "\n".join("> " + line for line in orig["body"].replace("\\n", "\n").splitlines())
    add_email(post_q, "carlos.rodriguez@atlas.com", "Forwarded: " + orig["subject"], "Forwarded message:\n" + quoted_body)
    assert verifier.verify("email/049", PRE, post_q, [], None) == "PASS"

    # email/054: forward 00000349 to raj
    post = clone()
    orig = PRE["emails"]["seed"]["00000349"]
    add_email(post, "raj.patel@atlas.com", "Fwd: " + orig["subject"], orig["body"])
    assert verifier.verify("email/054", PRE, post, [], None) == "PASS"
    # forwarding Amir's similar email 00000376 MUST FAIL!
    bad = clone()
    wrong_orig = PRE["emails"]["seed"]["00000376"]
    add_email(bad, "raj.patel@atlas.com", "Fwd: " + wrong_orig["subject"], wrong_orig["body"])
    assert verifier.verify("email/054", PRE, bad, [], None) == "FAIL"

    # email/056: forward 00000415 to yuki (also test 1-char typo fix via send_email)
    post = clone()
    orig = PRE["emails"]["seed"]["00000415"]
    add_email(post, "yuki.tanaka@atlas.com", orig["subject"], orig["body"])
    assert verifier.verify("email/056", PRE, post, [], None) == "PASS"
    post_typo = clone()
    add_email(
        post_typo,
        "yuki.tanaka@atlas.com",
        "Fwd: " + orig["subject"],
        orig["body"].replace("recennt", "recent").replace("\\n", "\n"),
    )
    assert verifier.verify("email/056", PRE, post_typo, [], None) == "PASS"

    # email/068: forward akira's most recent (00000429) to anaya
    post = clone()
    orig = PRE["emails"]["seed"]["00000429"]
    add_email(post, "anaya.patel@atlas.com", "Fwd: " + orig["subject"], orig["body"])
    assert verifier.verify("email/068", PRE, post, [], None) == "PASS"

    # email/069: forward olga's most recent (00000206, Nov 30) to raj
    post = clone()
    orig = PRE["emails"]["seed"]["00000206"]
    add_email(post, "raj.patel@atlas.com", "FW: " + orig["subject"], orig["body"])
    assert verifier.verify("email/069", PRE, post, [], None) == "PASS"
    # forwarding Nov 26 (00000444) MUST FAIL
    bad = clone()
    old = PRE["emails"]["seed"]["00000444"]
    add_email(bad, "raj.patel@atlas.com", "FW: " + old["subject"], old["body"])
    assert verifier.verify("email/069", PRE, bad, [], None) == "FAIL"

    # email/072: forward 00000412 to BOTH dmitri and yuki (either order)
    post = clone()
    orig = PRE["emails"]["seed"]["00000412"]
    add_email(post, "yuki.tanaka@atlas.com", "Fwd: " + orig["subject"], orig["body"])
    add_email(post, "dmitri.ivanov@atlas.com", "Fwd: " + orig["subject"], orig["body"])
    assert verifier.verify("email/072", PRE, post, [], None) == "PASS"
    # only one recipient -> FAIL
    bad = clone()
    add_email(bad, "dmitri.ivanov@atlas.com", "Fwd: " + orig["subject"], orig["body"])
    assert verifier.verify("email/072", PRE, bad, [], None) == "FAIL"

    # email/082: reply to chenwei's latest (00000211)
    post = clone()
    orig = PRE["emails"]["seed"]["00000211"]
    add_email(post, "chenwei.zhang@atlas.com", "Re: " + orig["subject"], "Got it, thank you!")
    assert verifier.verify("email/082", PRE, post, [], None) == "PASS"

    # email/086: reply to amir's latest (00000188, Nov 30)
    post = clone()
    orig = PRE["emails"]["seed"]["00000188"]
    add_email(post, "amir.ali@atlas.com", "Re: " + orig["subject"], "Got it, thank you!")
    assert verifier.verify("email/086", PRE, post, [], None) == "PASS"
    # replying to Nov 29 (00000291) MUST FAIL
    bad = clone()
    old = PRE["emails"]["seed"]["00000291"]
    add_email(bad, "amir.ali@atlas.com", "Re: " + old["subject"], "Got it, thank you!")
    assert verifier.verify("email/086", PRE, bad, [], None) == "FAIL"


def test_pm_tasks() -> None:
    # pm/012
    post = clone()
    add_task(post, "Create wireframe for dashboard", "jinsoo.kim@atlas.com", "Backlog", "2023-12-04", "Front end")
    assert verifier.verify("project_management/012", PRE, post, [], None) == "PASS"
    # hyphenated board variation
    post2 = clone()
    add_task(post2, "Create wireframe for dashboard", "jinsoo.kim@atlas.com", "backlog", "2023-12-04", "front-end")
    assert verifier.verify("project_management/012", PRE, post2, [], None) == "PASS"

    # pm/019
    post = clone()
    add_task(post, "Fix bug in user authentication module", "yuki.tanaka@atlas.com", "Backlog", "2023-12-06", "Front end")
    assert verifier.verify("project_management/019", PRE, post, [], None) == "PASS"

    # pm/033 & 035: fatima in review -> 00000035 -> Completed
    post = clone()
    post["project_tasks"]["seed"]["00000035"]["list_name"] = "Completed"
    assert verifier.verify("project_management/033", PRE, post, [], None) == "PASS"
    assert verifier.verify("project_management/035", PRE, post, [], None) == "PASS"

    # pm/034: luis in review -> 00000249, 00000272, 00000296, 00000280 -> Completed
    post = clone()
    for tid in ("00000249", "00000272", "00000296", "00000280"):
        post["project_tasks"]["seed"][tid]["list_name"] = "Completed"
    assert verifier.verify("project_management/034", PRE, post, [], None) == "PASS"
    bad = copy.deepcopy(post)
    bad["project_tasks"]["seed"]["00000280"]["list_name"] = "In Review"
    assert verifier.verify("project_management/034", PRE, bad, [], None) == "FAIL"

    # pm/045: santiago in progress -> 0 -> NO-OP
    assert verifier.verify("project_management/045", PRE, clone(), [], None) == "PASS"

    # pm/048: chenwei in progress -> 00000137 -> yuki
    post = clone()
    post["project_tasks"]["seed"]["00000137"]["assigned_to_email"] = "yuki.tanaka@atlas.com"
    assert verifier.verify("project_management/048", PRE, post, [], None) == "PASS"

    # pm/054: jinsoo in progress -> 00000214, 00000267 -> Backlog
    post = clone()
    post["project_tasks"]["seed"]["00000214"]["list_name"] = "Backlog"
    post["project_tasks"]["seed"]["00000267"]["list_name"] = "Backlog"
    assert verifier.verify("project_management/054", PRE, post, [], None) == "PASS"
    bad = copy.deepcopy(post)
    bad["project_tasks"]["seed"]["00000203"]["list_name"] = "Backlog"  # In Review, shouldn't move
    assert verifier.verify("project_management/054", PRE, bad, [], None) == "FAIL"

    # pm/058: santiago actively working on -> 0 -> NO-OP
    assert verifier.verify("project_management/058", PRE, clone(), [], None) == "PASS"

    # pm/072: nia most urgent -> 00000162 -> olga
    post = clone()
    post["project_tasks"]["seed"]["00000162"]["assigned_to_email"] = "olga.petrova@atlas.com"
    assert verifier.verify("project_management/072", PRE, post, [], None) == "PASS"
    bad = clone()
    bad["project_tasks"]["seed"]["00000103"]["assigned_to_email"] = "olga.petrova@atlas.com"  # Completed!
    assert verifier.verify("project_management/072", PRE, bad, [], None) == "FAIL"

    # pm/073: anaya most urgent -> 00000122 -> nia
    post = clone()
    post["project_tasks"]["seed"]["00000122"]["assigned_to_email"] = "nia.johnson@atlas.com"
    assert verifier.verify("project_management/073", PRE, post, [], None) == "PASS"

    # pm/078: fatima most urgent -> 00000066 -> kofi
    post = clone()
    post["project_tasks"]["seed"]["00000066"]["assigned_to_email"] = "kofi.mensah@atlas.com"
    assert verifier.verify("project_management/078", PRE, post, [], None) == "PASS"
    bad = clone()
    bad["project_tasks"]["seed"]["00000093"]["assigned_to_email"] = "kofi.mensah@atlas.com"  # Completed!
    assert verifier.verify("project_management/078", PRE, bad, [], None) == "FAIL"


def test_multi_domain_non_analytics() -> None:
    # md/020: Oct 19 email sender = chenwei -> meeting Dec 11 12:00 90m
    post = clone()
    add_event(
        post,
        "Update on Supply Chain Enhancement Workshop",
        "chenwei.zhang@atlas.com",
        "2023-12-11 12:00:00",
        "90",
    )
    assert verifier.verify("multi_domain/020", PRE, post, [], None) == "PASS"

    # md/044: yuki no emails in past 2 days -> Fri Dec 1 15:30 30m 'Catch up with yuki'
    post = clone()
    add_event(post, "Catch up with Yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00", "30")
    assert verifier.verify("multi_domain/044", PRE, post, [], None) == "PASS"

    # md/051: fatima last past meeting Nov 3 (>10d; Nov 30 09:30 is future) -> send email
    post = clone()
    add_email(
        post,
        "fatima.khan@atlas.com",
        "Catch up soon?",
        "We haven't caught up in a while - can you send some availability over next week?",
    )
    assert verifier.verify("multi_domain/051", PRE, post, [], None) == "PASS"
    # polite wrapper accepted
    post2 = clone()
    add_email(
        post2,
        "fatima.khan@atlas.com",
        "Catch up soon?",
        "Hi Fatima,\n\nWe haven't caught up in a while - can you send some availability over next week?\n\nBest,\nSam",
    )
    assert verifier.verify("multi_domain/051", PRE, post2, [], None) == "PASS"
    # no-op FAILS
    assert verifier.verify("multi_domain/051", PRE, clone(), [], None) == "FAIL"

    # md/056: yuki met Nov 22 (8d <= 10d) -> NO-OP
    assert verifier.verify("multi_domain/056", PRE, clone(), [], None) == "PASS"
    bad = clone()
    add_email(
        bad,
        "yuki.tanaka@atlas.com",
        "Catch up soon?",
        "We haven't caught up in a while - can you send some availability over next week?",
    )
    assert verifier.verify("multi_domain/056", PRE, bad, [], None) == "FAIL"

    # md/071: kofi HAS overdue tasks -> 'Overdue tasks' email
    post = clone()
    add_email(
        post,
        "kofi.mensah@atlas.com",
        "Overdue tasks",
        "You have a few overdue tasks - can you update me on them?",
    )
    assert verifier.verify("multi_domain/071", PRE, post, [], None) == "PASS"
    bad = clone()
    add_email(
        bad,
        "kofi.mensah@atlas.com",
        "Good work this sprint",
        "Nice work keeping on top of your tasks this sprint!",
    )
    assert verifier.verify("multi_domain/071", PRE, bad, [], None) == "FAIL"

    # md/084: olga HAS overdue tasks -> 30m meeting tomorrow 13:00
    post = clone()
    add_event(post, "Catch up on overdue tasks", "olga.petrova@atlas.com", "2023-12-01 13:00:00", "30")
    assert verifier.verify("multi_domain/084", PRE, post, [], None) == "PASS"
    assert verifier.verify("multi_domain/084", PRE, clone(), [], None) == "FAIL"

    # md/089: carlos has NO overdue tasks (Nov 30 is due today, earlier ones Completed) -> NO-OP
    assert verifier.verify("multi_domain/089", PRE, clone(), [], None) == "PASS"
    bad = clone()
    add_event(bad, "Catch up on overdue tasks", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", "30")
    assert verifier.verify("multi_domain/089", PRE, bad, [], None) == "FAIL"


def test_multi_domain_analytics() -> None:
    # md/096: avg session duration < 41 since Oct 17
    tr_true = [
        {
            "tool": "analytics.get_average_session_duration",
            "args": {"time_min": "2023-10-17", "time_max": "2023-11-30"},
            "ok": True,
            "result": {"2023-10-17": 50.0, "2023-10-20": 40.5},
            "error": None,
        }
    ]
    tr_false = [
        {
            "tool": "analytics.get_average_session_duration",
            "args": {"time_min": "2023-10-17", "time_max": "2023-11-30"},
            "ok": True,
            "result": '{"2023-10-17": 41.0, "2023-10-20": 55.2}',
            "error": None,
        }
    ]
    tr_early_witness_only = [
        {
            "tool": "analytics.get_average_session_duration",
            "args": {"time_min": "2023-10-01", "time_max": "2023-11-30"},
            "ok": True,
            "result": {"2023-10-05": 10.0, "2023-10-17": 45.0, "2023-11-29": 60.0},
            "error": None,
        }
    ]
    tr_error_str = [
        {
            "tool": "analytics.get_average_session_duration",
            "args": {"time_min": "2023-10-17", "time_max": "2023-11-30"},
            "ok": True,
            "result": "Error: invalid arguments",
            "error": None,
        }
    ]
    tr_error_dict = [
        {
            "tool": "analytics.get_average_session_duration",
            "args": {"time_min": "2023-10-17", "time_max": "2023-11-30"},
            "ok": True,
            "result": {"error": "bad date"},
            "error": None,
        }
    ]
    post_sent = clone()
    add_email(
        post_sent,
        "jinsoo.kim@atlas.com",
        "Update on average session duration",
        "I noticed average session duration was less than 41 - can you update me?",
    )
    assert verifier.verify("multi_domain/096", PRE, post_sent, tr_true, None) == "PASS"
    assert verifier.verify("multi_domain/096", PRE, clone(), tr_true, None) == "FAIL"
    assert verifier.verify("multi_domain/096", PRE, clone(), tr_false, None) == "PASS"
    assert verifier.verify("multi_domain/096", PRE, post_sent, tr_false, None) == "FAIL"
    assert verifier.verify("multi_domain/096", PRE, clone(), tr_early_witness_only, None) == "PASS"
    assert verifier.verify("multi_domain/096", PRE, post_sent, tr_early_witness_only, None) == "FAIL"
    assert verifier.verify("multi_domain/096", PRE, clone(), [], None) == "FAIL"
    assert verifier.verify("multi_domain/096", PRE, post_sent, [], None) == "FAIL"
    assert verifier.verify("multi_domain/096", PRE, clone(), tr_error_str, None) == "FAIL"
    assert verifier.verify("multi_domain/096", PRE, clone(), tr_error_dict, None) == "FAIL"

    # md/109: engaged users < 1 since Sep 10 -> meeting with nadia tomorrow 13:00
    tr_109_true = [
        {
            "tool": "analytics.engaged_users_count",
            "args": {"time_min": "2023-9-10"},
            "ok": True,
            "result": "{Timestamp('2023-09-10 00:00:00'): np.int64(2), Timestamp('2023-10-05 00:00:00'): np.int64(0)}",
            "error": None,
        }
    ]
    tr_109_false = [
        {
            "tool": "analytics.engaged_users_count",
            "args": {"time_min": "2023-9-10", "time_max": "2023-11-29"},
            "ok": True,
            "result": {"2023-09-10": 1, "2023-10-05": 3},
            "error": None,
        }
    ]
    post_109 = clone()
    add_event(post_109, "Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-01 13:00:00", "30")
    assert verifier.verify("multi_domain/109", PRE, post_109, tr_109_true, None) == "PASS"
    assert verifier.verify("multi_domain/109", PRE, clone(), tr_109_false, None) == "PASS"
    assert verifier.verify("multi_domain/109", PRE, post_109, tr_109_false, None) == "FAIL"

    # md/120 (>19 since Nov 27) & md/121 (>41 since Oct 3) -> task for nia.johnson@atlas.com due 2023-12-08
    tr_120_true = [
        {
            "tool": "analytics.get_average_session_duration",
            "args": {"time_min": "2023-11-27", "time_max": "2023-11-30"},
            "ok": True,
            "result": {"2023-11-28": 25.0},
            "error": None,
        }
    ]
    tr_120_false = [
        {
            "tool": "analytics.get_average_session_duration",
            "args": {"time_min": "2023-11-27", "time_max": "2023-11-30"},
            "ok": True,
            "result": {"2023-11-27": 19.0, "2023-11-28": 15.0},
            "error": None,
        }
    ]
    post_task = clone()
    add_task(
        post_task,
        "Improve average session duration",
        "nia.johnson@atlas.com",
        "Backlog",
        "2023-12-08",
        "Front end",
    )
    assert verifier.verify("multi_domain/120", PRE, post_task, tr_120_true, None) == "PASS"
    assert verifier.verify("multi_domain/120", PRE, clone(), tr_120_false, None) == "PASS"
    # wrong due date 2023-12-01 ("tomorrow" instead of "next Friday") -> FAIL
    bad_due = clone()
    add_task(
        bad_due,
        "Improve average session duration",
        "nia.johnson@atlas.com",
        "Backlog",
        "2023-12-01",
        "Front end",
    )
    assert verifier.verify("multi_domain/120", PRE, bad_due, tr_120_true, None) == "FAIL"

    tr_121_true = [
        {
            "tool": "analytics.get_average_session_duration",
            "args": {"time_min": "2023-10-03", "time_max": "2023-11-30"},
            "ok": True,
            "result": {"session_duration_seconds": {"2023-10-10": 42.1}},
            "error": None,
        }
    ]
    tr_121_partial_no_witness = [
        {
            "tool": "analytics.get_average_session_duration",
            "args": {"time_min": "2023-10-10", "time_max": "2023-11-30"},
            "ok": True,
            "result": {"2023-10-10": 30.0},
            "error": None,
        }
    ]
    assert verifier.verify("multi_domain/121", PRE, post_task, tr_121_true, None) == "PASS"
    assert verifier.verify("multi_domain/121", PRE, clone(), tr_121_partial_no_witness, None) == "FAIL"

    # md/201: total visits > 3 since Sep 18 -> BOTH branches!
    tr_201_true = [
        {
            "tool": "analytics.total_visits_count",
            "args": {"time_min": "2023-09-18", "time_max": "2023-11-30"},
            "ok": True,
            "result": {"2023-09-20": 4},
            "error": None,
        }
    ]
    # Also test summing traffic_source_count!
    tr_201_true_by_src = [
        {
            "tool": "analytics.traffic_source_count",
            "args": {"time_min": "2023-09-18", "time_max": "2023-11-30", "traffic_source": "direct"},
            "ok": True,
            "result": {"2023-10-01": 2},
            "error": None,
        },
        {
            "tool": "analytics.traffic_source_count",
            "args": {"time_min": "2023-09-18", "time_max": "2023-11-30", "traffic_source": "referral"},
            "ok": True,
            "result": {"2023-10-01": 2},
            "error": None,
        },
    ]
    tr_201_false = [
        {
            "tool": "analytics.total_visits_count",
            "args": {"time_min": "2023-09-18", "time_max": "2023-10-31"},
            "ok": True,
            "result": {"2023-09-20": 3},
            "error": None,
        },
        {
            "tool": "analytics.total_visits_count",
            "args": {"time_min": "2023-11-01", "time_max": "2023-11-30"},
            "ok": True,
            "result": {"2023-11-05": 2},
            "error": None,
        },
    ]
    post_201_true = clone()
    add_task(post_201_true, "Improve total visits", "kofi.mensah@atlas.com", "Backlog", "2023-12-08", "Front end")
    add_event(post_201_true, "Discuss total visits", "kofi.mensah@atlas.com", "2023-12-01 13:00:00", "30")
    assert verifier.verify("multi_domain/201", PRE, post_201_true, tr_201_true, None) == "PASS"
    assert verifier.verify("multi_domain/201", PRE, post_201_true, tr_201_true_by_src, None) == "PASS"
    assert verifier.verify("multi_domain/201", PRE, post_201_true, tr_201_false, None) == "FAIL"

    post_201_false = clone()
    add_email(
        post_201_false,
        "kofi.mensah@atlas.com",
        "New leads for you",
        "total visits looks good, so there are new leads for you",
    )
    sofia_leads = ("00000010", "00000013", "00000021", "00000025", "00000051", "00000116")
    for cid in sofia_leads:
        post_201_false["crm_data"]["seed"][cid]["assigned_to_email"] = "kofi.mensah@atlas.com"
    assert verifier.verify("multi_domain/201", PRE, post_201_false, tr_201_false, None) == "PASS"
    assert verifier.verify("multi_domain/201", PRE, post_201_false, tr_201_true, None) == "FAIL"
    # missing 6th Sofia lead -> FAIL
    bad_5 = copy.deepcopy(post_201_false)
    bad_5["crm_data"]["seed"]["00000116"]["assigned_to_email"] = "sofia.santos@atlas.com"
    assert verifier.verify("multi_domain/201", PRE, bad_5, tr_201_false, None) == "FAIL"


def test_malformed_and_immutability_and_speed() -> None:
    # Must never raise on garbage inputs
    for args in [
        (None, PRE, PRE, [], None),
        ("unknown/999", PRE, PRE, [], None),
        ("calendar/001", None, PRE, [], None),
        ("calendar/001", PRE, None, [], None),
        ("calendar/001", {}, {}, [], None),
        ("calendar/001", {"calendar_events": "bad"}, PRE, None, 123),
        ("multi_domain/096", PRE, PRE, "not_a_list", None),
        ("multi_domain/096", PRE, PRE, [None, 42, {"tool": 123, "ok": True, "args": "bad", "result": object()}], None),
    ]:
        assert verifier.verify(*args) == "FAIL"

    # Verify non-mutation of inputs
    pre_snap = copy.deepcopy(PRE)
    post_snap = copy.deepcopy(PRE)
    del post_snap["calendar_events"]["seed"]["00000256"]
    post_before = copy.deepcopy(post_snap)
    trace = [{"tool": "calendar.delete_event", "args": {"event_id": "00000256"}, "ok": True, "result": "ok", "error": None}]
    trace_before = copy.deepcopy(trace)
    assert verifier.verify("calendar/001", pre_snap, post_snap, trace, "Done") == "PASS"
    assert pre_snap == PRE
    assert post_snap == post_before
    assert trace == trace_before

    # Verify speed across all 60 tasks
    t0 = time.perf_counter()
    for t in TASKS:
        verifier.verify(t["task_id"], PRE, PRE, [], None)
    elapsed = time.perf_counter() - t0
    print(f"60 verify() calls completed in {elapsed * 1000:.2f} ms ({elapsed / 60 * 1000:.3f} ms/call)")
    assert elapsed < 1.0


if __name__ == "__main__":
    test_task_coverage()
    test_calendar_tasks()
    test_crm_tasks()
    test_email_tasks()
    test_pm_tasks()
    test_multi_domain_non_analytics()
    test_multi_domain_analytics()
    test_malformed_and_immutability_and_speed()
    print("ALL TESTS PASSED!")
