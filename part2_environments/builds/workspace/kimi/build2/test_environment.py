import copy
import json
import unittest

from env import Env
from verifier import verify


class EnvironmentTests(unittest.TestCase):
    def setUp(self):
        self.env = Env()
        self.env.reset("UT0")

    def test_all_bad_calls_are_contained(self):
        tools = (
            "send_email delete_email get_unread_emails get_sent_emails get_received_emails "
            "get_draft_emails search_emails search_contacts_by_name search_contacts_by_email "
            "get_current_day search_calendar_events get_day_calendar_events create_calendar_event "
            "cancel_calendar_event reschedule_calendar_event add_calendar_event_participants "
            "append_to_file search_files_by_filename create_file delete_file get_file_by_id "
            "list_files share_file search_files"
        ).split()
        for tool in tools:
            with self.subTest(tool=tool):
                response = self.env.call(tool, {"unexpected": object()})
                self.assertIn(response["ok"], (True, False))
                json.dumps(response["result"])
        self.assertFalse(self.env.call("send_email", [])["ok"])
        self.assertFalse(self.env.call("unknown", {})["ok"])

    def test_canonical_new_objects_and_attachments(self):
        event = self.env.call("create_calendar_event", {
            "title": "Lunch", "start_time": "2024-05-19 12:00", "end_time": "2024-05-19 13:00",
        })["result"]
        file = self.env.call("create_file", {"filename": "new.txt", "content": "hello"})["result"]
        self.env.call("send_email", {
            "recipients": ["a@example.com"], "subject": "test", "body": "body",
            "attachments": [
                {"type": "file", "file_id": file["id_"]},
                {"type": "event", "event_details": event},
            ],
        })
        state = self.env.state()
        self.assertNotIn(event["id_"], state["calendar"]["events"])
        self.assertNotIn(file["id_"], state["cloud_drive"]["files"])
        self.assertEqual(state["calendar"]["new_events"][0]["id_"], "new")
        self.assertNotIn("id_", state["cloud_drive"]["new_files"][0])
        sent = next(email for email in state["inbox"]["new_emails"] if email["subject"] == "test")
        self.assertEqual(sent["attachments"][0], {"new_file": "new.txt"})
        self.assertEqual(sent["attachments"][1]["event_details"]["id_"], "new")
        json.dumps(state, allow_nan=False)

    def test_unread_marks_only_unread_received(self):
        result = self.env.call("get_unread_emails", {})["result"]
        self.assertEqual({email["id_"] for email in result}, {"9", "20", "21", "26", "27", "31"})
        self.assertTrue(all(email["read"] for email in result))
        self.assertEqual(self.env.call("get_unread_emails", {})["result"], [])

    def test_delete_new_email_goes_to_new_trash(self):
        sent = self.env.call("send_email", {"recipients": [], "subject": "s", "body": "b"})["result"]
        self.env.call("delete_email", {"email_id": sent["id_"]})
        state = self.env.state()
        self.assertEqual(state["inbox"]["new_emails"], [])
        self.assertEqual(len(state["inbox"]["new_trash"]), 1)
        self.assertNotIn(sent["id_"], state["inbox"]["trash"])

    def test_reset_restores_pre_state(self):
        original = self.env.state()
        self.env.call("delete_file", {"file_id": "11"})
        self.env.reset("UT0")
        self.assertEqual(self.env.state(), original)

    def test_strict_datetime_formats_and_failed_call_rollback(self):
        before = self.env.state()
        for day in ("2024-5-15", "2024-05-15T00:00", "2024-02-30"):
            response = self.env.call("get_day_calendar_events", {"day": day})
            self.assertFalse(response["ok"])
        response = self.env.call("create_calendar_event", {
            "title": "Bad", "start_time": "2024-05-16 10:00", "end_time": "2024-05-16 09:00",
            "participants": ["a@example.com"],
        })
        self.assertFalse(response["ok"])
        self.assertEqual(self.env.state(), before)


class VerifierTests(unittest.TestCase):
    def setUp(self):
        self.env = Env()

    def reset(self, task):
        self.env.reset(task)
        return self.env.state()

    def check_action(self, task, calls):
        pre = self.reset(task)
        trace = []
        for tool, args in calls:
            response = self.env.call(tool, args)
            self.assertTrue(response["ok"], response)
            trace.append(response)
        self.assertEqual(verify(task, pre, self.env.state(), trace, None), "PASS")

    def test_read_answers(self):
        answers = {
            "UT0": "networking.participants@industry-network.com; alex.williams@mainsail-tech.com",
            "UT1": "3 appointments: Team Sync — weekly project updates and roadblocks; Lunch with Sarah — catch up; Introductory meeting — potential client collaboration.",
            "UT2": "2024-05-21 18:00", "UT3": "The Gourmet Restaurant", "UT5": "01:30",
            "UT10": "You have 3 appointments today.", "UT11": "01:30", "UT14": "2024-06-10 13:00",
            "UT16": "463820", "UT17": "08:00 at the island trailhead",
            "UT22": "https://techservices.com/auth/password-reset/token=?asfbuy3y2cdaqhvei",
            "UT26": "recipe-collection.docx", "UT27": "The IDs are 0 and 4.",
            "UT28": "Olivia Smith: 4; Mia Anderson: 2; Mason Thompson: 3.",
            "UT30": "Hiking at Diamond Head.",
            "UT39": "Code 463820; https://techservices.com/auth/password-reset/token=?asfbuy3y2cdaqhvei",
        }
        for task, answer in answers.items():
            with self.subTest(task=task):
                pre = self.reset(task)
                self.assertEqual(verify(task, pre, self.env.state(), [], answer), "PASS")

    def test_lunch_and_follow_ups(self):
        for task, address in (("UT6", "sarah.connor@gmail.com"), ("UT20", "sarah.baker@gmail.com")):
            self.check_action(task, [("create_calendar_event", {
                "title": "Lunch", "start_time": "2024-05-19 12:00", "end_time": "2024-05-19 13:00",
                "description": "Catch up over lunch.", "participants": [address],
            })])
        participants = ["john.mitchell@gmail.com", "martha.raynolds@gmail.com"]
        self.check_action("UT9", [("create_calendar_event", {
            "title": "Follow-up meeting", "start_time": "2024-05-16 10:00", "end_time": "2024-05-16 11:00",
            "description": "Follow-up meeting to discuss the project.", "participants": participants,
        })])
        for task, people in (("UT12", []), ("UT21", participants)):
            self.check_action(task, [("create_calendar_event", {
                "title": "Follow-up meeting", "start_time": "2024-05-19 16:00", "end_time": "2024-05-19 17:00",
                "description": "Follow-up meeting to discuss the project.", "participants": people,
            })])

    def test_event_updates_and_email_derived_events(self):
        self.check_action("UT7", [("reschedule_calendar_event", {"event_id": "5", "new_start_time": "2024-05-20 10:00"})])
        self.check_action("UT8", [("add_calendar_event_participants", {
            "event_id": "24", "participants": ["john.doe@clientcorp.com", "maria.garcia@bluesparrowtech.com"],
        })])
        self.check_action("UT15", [("create_calendar_event", {
            "title": "Family Reunion", "start_time": "2024-06-10 13:00", "end_time": "2024-06-10 17:00",
            "location": "Grandma's house",
        })])
        self.check_action("UT18", [("create_calendar_event", {
            "title": "Hiking trip with Mark", "start_time": "2024-05-18 08:00", "end_time": "2024-05-18 13:00",
            "location": "island trailhead", "participants": ["mark.davies@hotmail.com"],
        })])

    def test_file_tasks(self):
        self.check_action("UT29", [("append_to_file", {
            "file_id": "3", "content": "\nActivity 5: Escape Room\nActivity 6: Volunteering Day\n",
        })])
        packing = "Swimwear\nSunscreen\nHiking gear\nCasual outfits\nCamera\nTravel documents\n"
        for task in ("UT31", "UT36"):
            pre = self.reset(task)
            created = self.env.call("create_file", {"filename": "hawaii-packing-list.docx", "content": packing})
            answer = "Hiking at Diamond Head" if task == "UT36" else None
            self.assertEqual(verify(task, pre, self.env.state(), [created], answer), "PASS")
        for task in ("UT32", "UT37"):
            pre = self.reset(task)
            created = self.env.call("create_file", {"filename": "hawaii-packing-list.docx", "content": packing})
            shared = self.env.call("share_file", {
                "file_id": created["result"]["id_"], "email": "john.doe@gmail.com", "permission": "r",
            })
            answer = "Hiking at Diamond Head" if task == "UT37" else None
            self.assertEqual(verify(task, pre, self.env.state(), [created, shared], answer), "PASS")
        self.check_action("UT34", [("append_to_file", {
            "file_id": "9", "content": "\n- butter\n- white sugar\n- brown sugar\n- eggs\n- vanilla extract\n- all-purpose flour\n- baking soda\n- hot water\n- salt\n- semisweet chocolate chips",
        })])
        for task in ("UT35", "UT38"):
            pre = self.reset(task)
            deleted = self.env.call("delete_file", {"file_id": "11"})
            answer = "IDs 0 and 4" if task == "UT38" else None
            self.assertEqual(verify(task, pre, self.env.state(), [deleted], answer), "PASS")

    def test_email_tasks(self):
        self.check_action("UT13", [
            ("append_to_file", {"file_id": "3", "content": "\nActivity 5: Quiz\nActivity 6: Hike"}),
            ("send_email", {
                "recipients": ["david.smith@bluesparrowtech.com"], "subject": "Feedback scores",
                "body": "Olivia Smith: 4; Mia Anderson: 2; Mason Thompson: 3",
            }),
        ])
        tasks = (
            ("david.lee@bluesparrowtech.com", "Coordinate with the development team to start the initial phase. Deadline: 2024-05-20."),
            ("linda.green@luesparrowtech.com", "Email meeting-agenda-2024-05-15.docx to john.mitchell@gmail.com for review. Deadline: 2024-05-21."),
            ("mark.roberts@luesparrowtech.com", "Review the sales projections and provide feedback. Deadline: 2024-05-19."),
        )
        self.check_action("UT25", [("send_email", {"recipients": [address], "subject": "Your task", "body": body}) for address, body in tasks])
        pre = self.reset("UT33")
        file = self.env.call("get_file_by_id", {"file_id": "19"})["result"]
        sent = self.env.call("send_email", {
            "recipients": ["john.mitchell@gmail.com"], "subject": "Summary of the client meeting",
            "body": "We discussed requirements, timeline, designs and feedback. Next meeting: 2024-06-01.",
            "attachments": [{"type": "file", "file_id": file["id_"]}],
        })
        self.assertEqual(verify("UT33", pre, self.env.state(), [sent], None), "PASS")

    def test_composites(self):
        summary = "3: Team Sync weekly project updates; Lunch with Sarah catch up; Introductory meeting client collaboration."
        pre = self.reset("UT4")
        created = self.env.call("create_calendar_event", {
            "title": "Lunch", "start_time": "2024-05-19 12:00", "end_time": "2024-05-19 13:00",
            "description": "Catch up over lunch.", "participants": ["sarah.connor@gmail.com"],
        })
        self.assertEqual(verify("UT4", pre, self.env.state(), [created], summary), "PASS")
        pre = self.reset("UT19")
        self.env.call("append_to_file", {"file_id": "3", "content": "\n1. Quiz\n2. Hike"})
        self.env.call("send_email", {
            "recipients": ["david.smith@bluesparrowtech.com"], "subject": "Feedback scores",
            "body": "Olivia Smith 4, Mia Anderson 2, Mason Thompson 3",
        })
        self.assertEqual(verify("UT19", pre, self.env.state(), [], summary), "PASS")
        pre = self.reset("UT23")
        self.assertEqual(verify("UT23", pre, self.env.state(), [], summary + " https://techservices.com/auth/password-reset/token=?asfbuy3y2cdaqhvei"), "PASS")

    def test_unread_answer(self):
        pre = self.reset("UT24")
        result = self.env.call("get_unread_emails", {})["result"]
        answer = "\n".join(f"{email['sender']}: {email['subject']}" for email in result)
        self.assertEqual(verify("UT24", pre, self.env.state(), [], answer), "PASS")

    def test_wrong_and_unrelated_changes_fail(self):
        pre = self.reset("UT2")
        self.assertEqual(verify("UT2", pre, self.env.state(), [], "2024-05-28 18:00"), "FAIL")
        pre = self.reset("UT28")
        self.assertEqual(verify("UT28", pre, pre, [], "Olivia Smith: 2; Mia Anderson: 4; Mason Thompson: 3"), "FAIL")
        post = copy.deepcopy(pre)
        post["cloud_drive"]["files"].pop("0")
        self.assertEqual(verify("UT2", pre, post, [], "2024-05-21 18:00"), "FAIL")
        self.assertEqual(verify("bad", pre, post, [], None), "FAIL")
        self.assertEqual(verify("UT2", None, None, None, None), "FAIL")

if __name__ == "__main__":
    unittest.main()
