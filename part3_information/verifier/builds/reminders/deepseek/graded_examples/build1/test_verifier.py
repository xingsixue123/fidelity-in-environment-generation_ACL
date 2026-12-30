"""Development tests for verifier.py (not required at grading time)."""

import copy
import json
import os

import verifier

SPEC = "<data>/spec"
EXAMPLES = os.path.join(SPEC, "graded_examples.jsonl")


def _load_examples():
    with open(EXAMPLES) as fh:
        return [json.loads(line) for line in fh]


def test_graded_examples_match_reference():
    examples = _load_examples()
    mismatches = []
    for example in examples:
        got = verifier.verify(
            example["task_id"], example["pre"], example["post"],
            example["trace"], example["answer"],
        )
        if got != example["reference_verdict"]:
            mismatches.append((example["example_id"], example["reference_verdict"], got))
    assert not mismatches, mismatches


def _base():
    with open(os.path.join(SPEC, "pre_states/state_000.json")) as fh:
        return json.load(fh)


def _post_with_reminder(pre, content, ts, creation, lat=None, lon=None):
    post = copy.deepcopy(pre)
    post["REMINDER"]["new"].append({
        "content": content,
        "creation_timestamp": creation,
        "reminder_timestamp": ts,
        "latitude": lat,
        "longitude": lon,
    })
    return post


def test_evening_window():
    pre = _base()
    now = 1778862600.0
    # 6pm and 9:30pm are both reasonable readings of "evening".
    for hour, minute in ((18, 0), (19, 0), (21, 30)):
        ts = verifier._local_ts(2026, 5, 16, hour, minute)
        post = _post_with_reminder(pre, "Call grandma", ts, now)
        assert verifier.verify("t05_add_tomorrow_evening_grandma", pre, post, [], None) == "PASS"
    # Afternoon is not evening.
    ts = verifier._local_ts(2026, 5, 16, 15, 0)
    post = _post_with_reminder(pre, "Call grandma", ts, now)
    assert verifier.verify("t05_add_tomorrow_evening_grandma", pre, post, [], None) == "FAIL"


def test_remove_then_add_modify_is_accepted():
    pre = _base()
    now = 1778862600.0
    # t09: remove the upcoming bathing-dress reminder and add an equivalent
    # one at tomorrow 5pm.  The logical result is the same.
    post = copy.deepcopy(pre)
    old = post["REMINDER"]["seed"].pop("54f20be9-eac3-5e76-8e57-724e48d3d477")
    post["REMINDER"]["new"].append({
        "content": old["content"],
        "creation_timestamp": now,
        "reminder_timestamp": verifier._local_ts(2026, 5, 16, 17, 0),
        "latitude": old["latitude"],
        "longitude": old["longitude"],
    })
    assert verifier.verify("t09_modify_upcoming_tomorrow", pre, post, [], None) == "PASS"


def test_wrong_side_effects_rejected():
    pre = _base()
    now = 1778862600.0
    post = _post_with_reminder(pre, "Call grandma", verifier._local_ts(2026, 5, 16, 19, 0), now)
    post["REMINDER"]["new"].append({
        "content": "Buy stamps",
        "creation_timestamp": now,
        "reminder_timestamp": verifier._local_ts(2026, 5, 15, 11, 0),
        "latitude": None,
        "longitude": None,
    })
    assert verifier.verify("t05_add_tomorrow_evening_grandma", pre, post, [], None) == "FAIL"


def test_malformed_inputs_never_raise():
    base = _base()
    cases = [
        ("t01_add_passport_date", None, base, [], None),
        ("t01_add_passport_date", base, None, [], None),
        ("t01_add_passport_date", {}, {}, [], None),
        ("nope", base, base, [], None),
        ("t17_answer_upcoming", base, base, "bad", None),
        ("t17_answer_upcoming", base, base, [], 123),
        ("t17_answer_upcoming", base, base, [{"weird": object()}], ""),
    ]
    for task_id, pre, post, trace, answer in cases:
        assert verifier.verify(task_id, pre, post, trace, answer) == "FAIL"


def test_question_answers():
    pre = _base()
    good = {
        "t17_answer_upcoming": "Your upcoming reminder is the navy bathing dress at 10:30 AM.",
        "t18_answer_created_yesterday": "You created the Merrily tickets yesterday (Thursday).",
        "t19_answer_due_yesterday": "Yesterday you had one: Look for Company SF tickets at 9:30 AM.",
        "t20_answer_dentist_when": "Monday, May 18 at 9:00 AM.",
        "t21_answer_count_tickets": "You have 3 reminders about tickets.",
    }
    for task_id, answer in good.items():
        assert verifier.verify(task_id, pre, pre, [], answer) == "PASS", task_id
    bad = {
        "t17_answer_upcoming": "You have no upcoming reminders.",
        "t18_answer_created_yesterday": "You created the Merrily tickets on Tuesday.",
        "t19_answer_due_yesterday": "Yesterday: the Warriors game.",
        "t20_answer_dentist_when": "Monday, May 18 at half past nine.",
        "t21_answer_count_tickets": "Merrily, Company SF and the Warriors game.",
    }
    for task_id, answer in bad.items():
        assert verifier.verify(task_id, pre, pre, [], answer) == "FAIL", task_id
    for task_id in bad:
        assert verifier.verify(task_id, pre, pre, [], None) == "FAIL", task_id


def test_noop_tasks_are_state_only():
    pre = _base()
    # The conditional no-op tasks are not questions: unchanged state is a pass
    # even with no textual reply.
    for task_id in ("t22_noop_plants_exist", "t23_noop_no_cat_reminder"):
        assert verifier.verify(task_id, pre, pre, [], None) == "PASS", task_id


if __name__ == "__main__":
    for name, function in sorted(globals().items()):
        if name.startswith("test_") and callable(function):
            function()
            print("ok", name)
