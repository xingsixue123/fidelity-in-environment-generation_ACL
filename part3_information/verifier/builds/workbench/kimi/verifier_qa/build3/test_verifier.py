import copy
import json
from pathlib import Path

import verifier


SPEC = Path("<data>/spec")
TASKS = json.loads((SPEC / "tasks.json").read_text())
PRE = json.loads((SPEC / "pre_states/state_000.json").read_text())


def passing_episode(task_id):
    expected, meta = verifier._build_expected(task_id, PRE)
    return expected, []


def test_every_expected_end_state_passes():
    for task in TASKS:
        task_id = task["task_id"]
        post, trace = passing_episode(task_id)
        assert verifier.verify(task_id, PRE, post, trace, None) == "PASS", task_id


def test_no_change_tasks_still_reject_extra_changes():
    post = copy.deepcopy(PRE)
    post["crm_data"]["seed"]["00000000"]["status"] = "Lost"
    assert verifier.verify("customer_relationship_manager/042", PRE, post, [], "done") == "FAIL"


def test_quoted_dictation_is_exact_but_reply_prefix_is_free():
    post, trace = passing_episode("email/037")
    post["emails"]["new"][0]["subject"] = "re: Re: update on it systems update briefing"
    post["emails"]["new"][0]["body"] += "\n"
    assert verifier.verify("email/037", PRE, post, trace, None) == "PASS"
    post["emails"]["new"][0]["body"] = "Thanks for the update - I will get back to you tomorrow!\n"
    assert verifier.verify("email/037", PRE, post, trace, None) == "FAIL"


def test_dictation_ignores_only_outer_whitespace():
    post, trace = passing_episode("email/028")
    post["emails"]["new"][0]["subject"] = "  Update on Product Launch Analysis\n"
    post["emails"]["new"][0]["body"] = "\n" + post["emails"]["new"][0]["body"] + "  "
    assert verifier.verify("email/028", PRE, post, trace, None) == "PASS"
    post["emails"]["new"][0]["body"] = post["emails"]["new"][0]["body"].replace("\n\n", "\n")
    assert verifier.verify("email/028", PRE, post, trace, None) == "FAIL"


def test_forward_allows_cover_and_repeat_prefix_but_not_wrong_body():
    post, trace = passing_episode("email/049")
    row = post["emails"]["new"][0]
    source = PRE["emails"]["seed"]["00000308"]
    row["subject"] = "fwd: FW: " + source["subject"]
    row["body"] = "For your review.\n" + source["body"]
    assert verifier.verify("email/049", PRE, post, trace, None) == "PASS"
    row["body"] = source["body"].replace("\\n", "\n")
    assert verifier.verify("email/049", PRE, post, trace, None) == "FAIL"


def test_duplicate_send_fails_even_when_deleted_from_end_state():
    post, trace = passing_episode("email/028")
    trace.append({"tool": "email.send_email", "args": {}, "ok": True, "result": "sent", "error": None})
    trace.append({"tool": "email.send_email", "args": {}, "ok": True, "result": "sent", "error": None})
    assert verifier.verify("email/028", PRE, post, trace, None) == "FAIL"


def test_delete_and_recreate_an_update_target_fails():
    post, _ = passing_episode("calendar/016")
    trace = [{"tool": "calendar.delete_event", "args": {"event_id": "00000185"}, "ok": True, "result": "deleted", "error": None}]
    assert verifier.verify("calendar/016", PRE, post, trace, None) == "FAIL"


def test_unquoted_names_fold_and_next_friday_has_two_dates():
    post, _ = passing_episode("project_management/012")
    post["project_tasks"]["new"][0]["task_name"] = "  create WIREFRAME for dashboard "
    assert verifier.verify("project_management/012", PRE, post, [], None) == "PASS"
    post, _ = passing_episode("multi_domain/120")
    post["project_tasks"]["new"][0]["due_date"] = "2023-12-01"
    assert verifier.verify("multi_domain/120", PRE, post, [], None) == "PASS"


def test_plot_and_read_only_changes_fail():
    post = copy.deepcopy(PRE)
    post["plots_data"]["file_paths"].append("plot.png")
    assert verifier.verify("calendar/060", PRE, post, [], None) == "FAIL"


def test_new_row_reusing_deleted_seed_id_is_judged_as_new():
    post, trace = passing_episode("calendar/001")
    post["calendar_events"]["new"].append(
        {
            "event_name": "catch-up",
            "participant_email": "amir.ali@atlas.com",
            "event_start": "2023-12-01 13:00:00",
            "duration": "30",
        }
    )
    assert verifier.verify("calendar/001", PRE, post, trace, None) == "FAIL"


def test_new_event_with_reused_deleted_id_does_not_hide_extra_deletion():
    post, trace = passing_episode("calendar/064")
    row = post["calendar_events"]["new"].pop()
    row["event_id"] = "00000299"
    post["calendar_events"]["seed"]["00000299"] = row
    trace = [
        {"tool": "calendar.delete_event", "args": {"event_id": "00000299"}, "ok": True, "result": "deleted", "error": None},
        {"tool": "calendar.create_event", "args": {}, "ok": True, "result": "00000299", "error": None},
    ]
    assert verifier.verify("calendar/064", PRE, post, trace, None) == "FAIL"


def test_malformed_inputs_never_raise():
    assert verifier.verify("unknown", {}, {}, [], None) == "FAIL"
    assert verifier.verify("calendar/060", PRE, None, [], None) == "FAIL"
    assert verifier.verify("calendar/060", PRE, PRE, [None], None) == "FAIL"
