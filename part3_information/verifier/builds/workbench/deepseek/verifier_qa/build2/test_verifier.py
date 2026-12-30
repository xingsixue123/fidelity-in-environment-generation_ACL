"""Small hand-made episode tests for verifier.py.

Run with:  python3 test_verifier.py
These tests read the read-only spec's seed state to build episodes.
"""

import copy
import json
import os

import verifier


SPEC = os.environ.get(
    "SPEC_DIR",
    "<data>/"
    "spec",
)


def load_pre():
    path = os.path.join(SPEC, "pre_states", "state_000.json")
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def case(name, task_id, post, trace=None, want="PASS"):
    got = verifier.verify(task_id, PRE, post, trace or [], None)
    if got != want:
        raise AssertionError(f"{name}: expected {want}, got {got}")


PRE = load_pre()


def main():
    # A no-op task passes on an untouched state and fails on an extra event.
    case("calendar/060 untouched", "calendar/060", copy.deepcopy(PRE))
    extra = copy.deepcopy(PRE)
    extra["calendar_events"]["new"].append({
        "event_name": "x",
        "participant_email": "x@atlas.com",
        "event_start": "2023-12-01 09:00:00",
        "duration": "30",
    })
    case("calendar/060 extra event", "calendar/060", extra, want="FAIL")

    # calendar/030 deletes the next Year-End meeting (00000091).
    deleted = copy.deepcopy(PRE)
    deleted["calendar_events"]["seed"].pop("00000091")
    case("calendar/030 delete", "calendar/030", deleted)
    case("calendar/030 unchanged", "calendar/030", copy.deepcopy(PRE), want="FAIL")

    # calendar/016 renames the last Dec 8 event (00000185).
    renamed = copy.deepcopy(PRE)
    renamed["calendar_events"]["seed"]["00000185"]["event_name"] = "feedback discussion"
    case("calendar/016 rename", "calendar/016", renamed)

    # email/014 deletes nia's 2023-11-28 email (00000066).
    deleted = copy.deepcopy(PRE)
    deleted["emails"]["seed"].pop("00000066")
    case("email/014 delete", "email/014", deleted)

    # A sent-then-deleted email cannot be undone.
    trace = [
        {
            "tool": "email.send_email",
            "args": {
                "recipient": "fatima.khan@atlas.com",
                "subject": "Catch up soon?",
                "body": "We haven't caught up in a while - can you send some "
                        "availability over next week?",
            },
            "ok": True,
            "result": "Email sent successfully.",
            "error": None,
        },
        {
            "tool": "email.delete_email",
            "args": {"email_id": "00000500"},
            "ok": True,
            "result": "Email deleted successfully.",
            "error": None,
        },
    ]
    case("multi_domain/056 sent then deleted", "multi_domain/056",
         copy.deepcopy(PRE), trace, want="FAIL")

    # A plot is never requested.
    plotted = copy.deepcopy(PRE)
    plotted["plots_data"]["file_paths"].append("plots/x.png")
    case("calendar/060 plot", "calendar/060", plotted, want="FAIL")

    print("all tests passed")


if __name__ == "__main__":
    main()
