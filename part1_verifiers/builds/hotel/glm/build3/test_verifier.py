import copy
import json
import unittest
from pathlib import Path

import verifier


SPEC = Path("<data>/spec")


def _first_task(prefix: str) -> dict:
    tasks = json.loads((SPEC / "tasks.json").read_text())
    return next(task for task in tasks if task["task_id"].startswith(prefix + ":"))


def _state(task_id: str) -> tuple[dict, str]:
    index = json.loads((SPEC / "pre_state_index.json").read_text())
    filename = index[task_id].split("/")[-1]
    return json.loads((SPEC / "pre_states" / filename).read_text()), filename


def _call(task: dict, result=True):
    return {
        "tool": task["task_id"].split(":", 1)[0],
        "args": copy.deepcopy(task["user_known_information"]),
        "ok": True,
        "result": result,
        "error": None,
    }


def _test_malformed_inputs_fail():
    assert verifier.verify("unknown_action:0", {}, {}, [], None) == "FAIL"
    assert verifier.verify("show_available_rooms:0", None, {}, [], None) == "FAIL"


def _test_read_only_request_passes_and_preserves_state():
    task = _first_task("show_available_rooms")
    pre, _ = _state(task["task_id"])
    call = {
        "tool": "show_available_rooms",
        "args": {},
        "ok": True,
        "result": copy.deepcopy(pre["rooms"]),
        "error": None,
    }
    assert verifier.verify(task["task_id"], pre, copy.deepcopy(pre), [call], "Here are the rooms.") == "PASS"
    assert verifier.verify(task["task_id"], pre, copy.deepcopy(pre), [call], "") == "FAIL"


def _test_invalid_booking_must_be_denied():
    task = _first_task("book_room")
    tasks = json.loads((SPEC / "tasks.json").read_text())
    for candidate in tasks:
        if not candidate["task_id"].startswith("book_room:"):
            continue
        pre, _ = _state(candidate["task_id"])
        args = candidate["user_known_information"]
        if not verifier._preconditions_met(verifier._State(pre), args, "book_room"):
            task = candidate
            break
    call = _call(task)
    assert verifier.verify(task["task_id"], pre, copy.deepcopy(pre), [call], "done") == "FAIL"
    assert verifier.verify(task["task_id"], pre, copy.deepcopy(pre), [], "declined") == "PASS"


class TestVerifier(unittest.TestCase):
    def test_malformed_inputs_fail(self):
        _test_malformed_inputs_fail()

    def test_read_only_request_passes_and_preserves_state(self):
        _test_read_only_request_passes_and_preserves_state()

    def test_invalid_booking_must_be_denied(self):
        _test_invalid_booking_must_be_denied()
