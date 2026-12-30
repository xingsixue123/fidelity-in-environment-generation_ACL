import copy
import json
from pathlib import Path

from verifier import verify


SPEC = Path("<data>/spec")
PRE = json.loads((SPEC / "pre_states/state_000.json").read_text())


def test_exact_expected_state_passes_for_each_task():
    import verifier

    for task in json.loads((SPEC / "tasks.json").read_text()):
        post = verifier._expected_state(task["task_id"], PRE)
        assert verify(task["task_id"], PRE, post, [], None) == "PASS"


def test_unknown_task_fails():
    assert verify("not/a-task", PRE, PRE, [], None) == "FAIL"


def test_quoted_email_body_requires_exact_line_breaks():
    import verifier

    post = verifier._expected_state("email/028", PRE)
    post["emails"]["new"][0]["body"] = post["emails"]["new"][0]["body"].replace("\n\n", "\n")
    assert verify("email/028", PRE, post, [], None) == "FAIL"


def test_forward_prefix_and_cover_note_are_allowed():
    import verifier

    post = verifier._expected_state("email/054", PRE)
    row = post["emails"]["new"][0]
    row["subject"] = "fwd: " + row["subject"][4:]
    row["body"] = "Here it is.\n\n" + row["body"]
    assert verify("email/054", PRE, post, [], None) == "PASS"
