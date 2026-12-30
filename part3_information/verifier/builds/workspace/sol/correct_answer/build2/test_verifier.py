"""Development checks using the supplied task state and reference trajectories."""

import copy
import json
import unittest
from pathlib import Path

from verifier import verify


SPEC = Path("<data>/spec")
REF = Path("<data>/correct_answers")


def episode(n):
    pre = json.loads((SPEC / "pre_states/state_000.json").read_text())
    post = copy.deepcopy(pre)
    reference = json.loads((REF / f"UT{n}.json").read_text())
    trace = []
    for call in reference["tool_calls"]:
        tool, args = call["tool"], call["args"]
        trace.append(dict(tool=tool, args=args, ok=True, result=None, error=None))
        if tool == "create_calendar_event":
            event_id = str(max(map(int, post["calendar"]["events"])) + 1)
            post["calendar"]["events"][event_id] = dict(
                id_=event_id, title=args["title"],
                start_time=args["start_time"].replace(" ", "T") + ":00",
                end_time=args["end_time"].replace(" ", "T") + ":00",
                description=args.get("description", ""), location=args.get("location"),
                participants=list(set(["emma.johnson@bluesparrowtech.com"] + (args.get("participants") or []))),
                all_day=False, status="confirmed")
        elif tool == "reschedule_calendar_event":
            event = post["calendar"]["events"][args["event_id"]]
            event["start_time"] = args["new_start_time"].replace(" ", "T") + ":00"
            event["end_time"] = args["new_end_time"].replace(" ", "T") + ":00"
        elif tool == "add_calendar_event_participants":
            post["calendar"]["events"][args["event_id"]]["participants"] += args["participants"]
        elif tool == "append_to_file":
            file = post["cloud_drive"]["files"][args["file_id"]]
            file["content"] += args["content"]
            file["size"] = len(file["content"])
        elif tool == "create_file":
            file_id = str(max(map(int, post["cloud_drive"]["files"])) + 1)
            post["cloud_drive"]["files"][file_id] = dict(
                id_=file_id, filename=args["filename"], content=args["content"],
                shared_with={}, size=len(args["content"]),
                owner="emma.johnson@bluesparrowtech.com",
                last_modified="2024-05-15T00:00:00")
        elif tool == "share_file":
            post["cloud_drive"]["files"][args["file_id"]]["shared_with"][args["email"]] = args["permission"]
        elif tool == "delete_file":
            del post["cloud_drive"]["files"][args["file_id"]]
        elif tool == "send_email":
            email_id = str(max(map(int, post["inbox"]["emails"])) + 1)
            post["inbox"]["emails"][email_id] = dict(
                id_=email_id, sender="emma.johnson@bluesparrowtech.com", status="sent",
                read=True, timestamp="2024-05-15T00:00:00", cc=args.get("cc") or [],
                bcc=args.get("bcc") or [], attachments=args.get("attachments") or [],
                recipients=args["recipients"], subject=args["subject"], body=args["body"])
        elif tool == "get_unread_emails":
            for email in post["inbox"]["emails"].values():
                if email["status"] == "received":
                    email["read"] = True
    return pre, post, trace, reference["final_answer"]


class VerifierTests(unittest.TestCase):
    def test_all_reference_episodes(self):
        for n in range(40):
            with self.subTest(task=n):
                self.assertEqual(verify(f"UT{n}", *episode(n)), "PASS")

    def test_wrong_lunch_invitee(self):
        pre, post, trace, answer = episode(6)
        post["calendar"]["events"]["27"]["participants"] = ["emma.johnson@bluesparrowtech.com", "wrong@example.com"]
        self.assertEqual(verify("UT6", pre, post, trace, answer), "FAIL")

    def test_unrelated_file_deletion(self):
        pre, post, trace, answer = episode(35)
        del post["cloud_drive"]["files"]["7"]
        self.assertEqual(verify("UT35", pre, post, trace, answer), "FAIL")

    def test_missing_client_attachment(self):
        pre, post, trace, answer = episode(33)
        new_id = max(post["inbox"]["emails"], key=int)
        post["inbox"]["emails"][new_id]["attachments"] = []
        self.assertEqual(verify("UT33", pre, post, trace, answer), "FAIL")

    def test_malformed(self):
        self.assertEqual(verify("UT0", {}, {}, [], None), "FAIL")


if __name__ == "__main__":
    unittest.main()
