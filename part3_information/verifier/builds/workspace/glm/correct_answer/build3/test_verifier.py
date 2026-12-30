import copy
import importlib.util
import json
from pathlib import Path
import unittest


SPEC = Path("<data>/spec")
REFS = Path("<data>/correct_answers")


def _load():
    path = Path(__file__).with_name("verifier.py")
    spec = importlib.util.spec_from_file_location("verifier", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


verifier = _load()
PRE = json.loads((SPEC / "pre_states" / "state_000.json").read_text())


def _next_id(items):
    return str(max((int(item["id_"]) for item in items), default=-1) + 1)


def apply_tool(state, tool, args):
    if tool == "create_calendar_event":
        event = copy.deepcopy(args)
        event["id_"] = _next_id(state["calendar"]["events"].values())
        event["all_day"] = False
        event["status"] = "confirmed"
        participants = event.get("participants") or []
        owner = state["calendar"]["account_email"]
        event["participants"] = list(dict.fromkeys(participants + [owner]))
        state["calendar"]["events"][event["id_"]] = event
        state["calendar"].setdefault("new_events", []).append(event["id_"])
    elif tool == "reschedule_calendar_event":
        event = state["calendar"]["events"][args["event_id"]]
        event["start_time"] = args["new_start_time"]
        if args.get("new_end_time") is not None:
            event["end_time"] = args["new_end_time"]
    elif tool == "add_calendar_event_participants":
        event = state["calendar"]["events"][args["event_id"]]
        event["participants"] = list(dict.fromkeys(event["participants"] + args["participants"]))
    elif tool == "append_to_file":
        state["cloud_drive"]["files"][args["file_id"]]["content"] += args["content"]
    elif tool == "create_file":
        file_id = _next_id(state["cloud_drive"]["files"].values())
        state["cloud_drive"]["files"][file_id] = {
            **copy.deepcopy(args),
            "id_": file_id,
            "shared_with": {},
            "owner": state["cloud_drive"]["account_email"],
        }
        state["cloud_drive"].setdefault("new_files", []).append(file_id)
        return file_id
    elif tool == "delete_file":
        state["cloud_drive"]["files"].pop(args["file_id"], None)
    elif tool == "share_file":
        state["cloud_drive"]["files"][args["file_id"]]["shared_with"][args["email"]] = args["permission"]
    elif tool == "send_email":
        state["inbox"].setdefault("new_emails", []).append({**copy.deepcopy(args), "status": "sent"})


class VerifierReferenceTests(unittest.TestCase):
    def test_all_reference_answers_pass(self):
        for reference_path in sorted(REFS.glob("UT*.json")):
            with self.subTest(reference_path.name):
                reference = json.loads(reference_path.read_text())
                state = copy.deepcopy(PRE)
                trace = []
                for call in reference["tool_calls"]:
                    result = apply_tool(state, call["tool"], call.get("args", {}))
                    trace.append({
                        "tool": call["tool"],
                        "args": call.get("args", {}),
                        "ok": True,
                        "result": result if result is not None else "",
                        "error": None,
                    })
                self.assertEqual("PASS", verifier.verify(reference["task_id"], PRE, state, trace, reference["final_answer"]))

    def test_malformed_input_fails_without_raising(self):
        self.assertEqual("FAIL", verifier.verify("UT0", None, {}, None, None))
        self.assertEqual("FAIL", verifier.verify("UNKNOWN", PRE, PRE, [], "correct"))


if __name__ == "__main__":
    unittest.main()
