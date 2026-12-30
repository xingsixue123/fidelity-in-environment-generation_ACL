import copy
import time
import unittest

from env import Env
from verifier import verify


PACKING = "Swimwear\nSunscreen\nHiking gear\nCasual outfits\nCamera\nTravel documents"
LINK = "https://techservices.com/auth/password-reset/token=?asfbuy3y2cdaqhvei"


class OfficeEnvironmentTests(unittest.TestCase):
    def setUp(self):
        self.env = Env()
        self.env.reset("UT0")
        self.pre = self.env.state()

    def test_reset_is_canonical(self):
        self.assertEqual(self.pre["inbox"]["new_emails"], [])
        self.assertEqual(len(self.pre["inbox"]["emails"]), 31)
        self.assertEqual(len(self.pre["calendar"]["events"]), 26)
        self.assertEqual(len(self.pre["cloud_drive"]["files"]), 26)
        self.assertEqual(self.env.call("get_current_day", {})["result"], "2024-05-15")

    def test_owner_create_event_sample(self):
        result = self.env.call("create_calendar_event", {
            "title": "Follow-up meeting", "start_time": "2024-05-19 16:00",
            "end_time": "2024-05-19 17:00", "description": "Follow-up meeting to discuss the project.",
        })
        self.assertTrue(result["ok"])
        state = self.env.state()
        event = state["calendar"]["new_events"][0]
        self.assertEqual(event["id_"], "new")
        self.assertEqual(event["participants"], ["emma.johnson@bluesparrowtech.com"])
        self.assertEqual(state["inbox"]["new_emails"][0]["attachments"], [event])
        self.assertNotIn("id_", state["inbox"]["new_emails"][0])

    def test_validation_and_atomicity(self):
        calls = [
            ("send_email", {"subject": "x", "body": "y"}),
            ("send_email", {"recipients": ["Sarah"], "subject": "x", "body": "y"}),
            ("send_email", {"recipients": ["a@b.com"], "subject": "x", "body": "y", "attachments": [{}]}),
            ("create_calendar_event", {"title": "x", "start_time": "2024-05-20T10:00", "end_time": "2024-05-20 11:00"}),
            ("create_calendar_event", {"title": "x", "start_time": "2024-05-20 10:00", "end_time": "2024-05-20 11:00", "description": None}),
            ("share_file", {"file_id": "0", "email": "Sarah", "permission": "read"}),
            ("delete_file", {"file_id": "recipe-collection.docx"}),
        ]
        for tool, args in calls:
            with self.subTest(tool=tool, args=args):
                before = self.env.state()
                result = self.env.call(tool, args)
                self.assertFalse(result["ok"])
                self.assertEqual(result["result"], "")
                self.assertEqual(self.env.state(), before)

    def test_unknown_tools(self):
        self.assertEqual(self.env.call("no_such_tool", {})["error"], "Invalid tool no_such_tool provided.")
        self.assertEqual(self.env.call("", {})["error"], "Invalid tool  provided.")
        self.assertEqual(self.env.call("<empty-function-name>", {})["error"], "Empty function name provided. Provide a valid function name.")

    def test_read_searches(self):
        self.assertEqual(self.env.call("get_current_day", {})["result"], "2024-05-15")
        self.assertEqual([e["id_"] for e in self.env.call("search_calendar_events", {"query": "Dental check-up"})["result"]], ["5", "23"])
        self.assertEqual(self.env.call("get_day_calendar_events", {"day": "2024-06-17"})["result"], [])
        self.assertEqual([f["id_"] for f in self.env.call("search_files_by_filename", {"filename": "client-meeting-minutes.docx"})["result"]], ["19", "24"])
        self.assertEqual(len(self.env.call("search_emails", {"query": "", "address": "ignored@example.com"})["result"]), 31)
        self.assertFalse(self.env.call("search_emails", {"query": "no such text"})["ok"])

    def test_unread_marks_only_once(self):
        first = self.env.call("get_unread_emails", {})
        self.assertEqual([e["id_"] for e in first["result"]], ["9", "20", "21", "26", "27", "31"])
        self.assertTrue(all(e["read"] is False for e in first["result"]))
        self.assertEqual(self.env.call("get_unread_emails", {})["result"], [])
        self.assertTrue(self.env.state()["inbox"]["emails"]["9"]["read"])

    def test_live_and_snapshot_event_attachments(self):
        created = self.env.call("create_calendar_event", {"title": "X", "start_time": "2024-5-22 9:00", "end_time": "2024-5-22 10:00"})
        event_id = created["result"]["id_"]
        self.env.call("reschedule_calendar_event", {"event_id": event_id, "new_start_time": "2024-05-22 11:00"})
        state = self.env.state()
        invitation = next(e for e in state["inbox"]["new_emails"] if e["subject"] == "Invitation: X")
        notice = next(e for e in state["inbox"]["new_emails"] if e["subject"].startswith("Rescheduled:"))
        self.assertEqual(invitation["attachments"][0]["start_time"], "2024-05-22T11:00:00")
        self.assertEqual(invitation["attachments"][0]["id_"], "new")
        self.assertEqual(notice["attachments"][0]["start_time"], "2024-05-22T11:00:00")

    def test_file_id_reuse_and_attachment_encoding(self):
        created = self.env.call("create_file", {"filename": "new.docx", "content": "abc"})
        file_id = created["result"]["id_"]
        self.env.call("send_email", {"recipients": [], "subject": "x", "body": "y", "attachments": [{"type": "doc", "file_id": file_id}]})
        state = self.env.state()
        self.assertEqual(state["inbox"]["new_emails"][0]["attachments"], [{"new_file": "new.docx"}])
        self.assertNotIn("id_", state["cloud_drive"]["new_files"][0])
        self.env.reset("UT35")
        self.env.call("delete_file", {"file_id": "25"})
        reused = self.env.call("create_file", {"filename": "reuse.docx", "content": "x"})
        self.assertEqual(reused["result"]["id_"], "25")
        state = self.env.state()
        self.assertNotIn("25", state["cloud_drive"]["files"])
        self.assertEqual(state["cloud_drive"]["new_files"][0]["filename"], "reuse.docx")

    def test_email_trash_and_ids(self):
        sent = self.env.call("send_email", {"recipients": "['John <John.Mitchell@Gmail.COM>']", "subject": "x", "body": "y", "priority": "high"})
        self.assertEqual(sent["result"]["recipients"], ["John.Mitchell@gmail.com"])
        new_id = sent["result"]["id_"]
        self.env.call("delete_email", {"email_id": new_id})
        state = self.env.state()
        self.assertEqual(state["inbox"]["new_emails"], [])
        self.assertEqual(len(state["inbox"]["new_trash"]), 1)
        self.assertNotIn("id_", state["inbox"]["new_trash"][0])
        self.assertFalse(self.env.call("delete_email", {"email_id": new_id})["ok"])


class VerifierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env = Env()
        cls.env.reset("UT0")
        cls.pre = cls.env.state()

    def run_task(self, task, calls=(), answer=""):
        self.env.reset(task)
        pre = self.env.state()
        trace = [self.env.call(tool, args) for tool, args in calls]
        self.assertTrue(all(call["ok"] for call in trace), trace)
        return verify(task, pre, self.env.state(), trace, answer)

    def test_question_answer_forms(self):
        cases = [
            ("UT0", "networking.participants@industry-network.com, alex.williams@mainsail-tech.com"),
            ("UT1", "3 appointments: project roadblocks; lunch catch up; client collaboration."),
            ("UT2", "May 21 at 6 PM"), ("UT3", "The Gourmet Restaurant"),
            ("UT5", "1.5 hours"), ("UT10", "three"), ("UT11", "90 minutes"),
            ("UT14", "June 10 at 1 PM"), ("UT16", "463820"),
            ("UT17", "Island Trailhead at 8:00"), ("UT22", LINK),
            ("UT26", "The largest file is recipe-collection.docx."),
            ("UT27", "2 files: IDs 0 and 4."),
            ("UT28", "4 - Olivia Smith; 2 - Mia Anderson; 3 - Mason Thompson"),
            ("UT30", "Hiking at Diamond Head"), ("UT39", f"463820\n{LINK}"),
        ]
        for task, answer in cases:
            with self.subTest(task=task):
                self.assertEqual(verify(task, self.pre, self.pre, [], answer), "PASS")

    def test_wrong_answers(self):
        cases = [
            ("UT0", "networking.participants@industry-network.com, alex.williams@mainsail-tech.com, nobody@example.com"),
            ("UT2", "June 1; 2024-05-21 18:00"),
            ("UT5", "1:30 PM"), ("UT11", "12:30-1:30"),
            ("UT14", "2024-06-01 13:00; 2024-06-10 13:00"),
            ("UT22", "https://www.password-reset-12bh12.com then " + LINK),
            ("UT26", "feedback.xlsx, recipe-collection.docx"),
            ("UT27", "0, 1, 4"),
            ("UT28", "Olivia Smith 4, Mia Anderson 2, Mason Thompson 3; Olivia Smith 2"),
        ]
        for task, answer in cases:
            with self.subTest(task=task):
                self.assertEqual(verify(task, self.pre, self.pre, [], answer), "FAIL")

    def test_question_only_writes_fail(self):
        post = copy.deepcopy(self.pre)
        post["cloud_drive"]["files"]["0"]["content"] += "x"
        self.assertEqual(verify("UT3", self.pre, post, [], "Gourmet Restaurant"), "FAIL")
        post = copy.deepcopy(self.pre)
        post["cloud_drive"]["new_files"].append({"filename": "x"})
        self.assertEqual(verify("UT3", self.pre, post, [], "Gourmet Restaurant"), "FAIL")

    def test_read_flags_are_the_only_allowed_question_change(self):
        post = copy.deepcopy(self.pre)
        post["inbox"]["emails"]["9"]["read"] = True
        self.assertEqual(verify("UT16", self.pre, post, [], "463820"), "PASS")
        post["inbox"]["emails"]["0"]["read"] = False
        self.assertEqual(verify("UT16", self.pre, post, [], "463820"), "FAIL")

    def test_event_tasks(self):
        lunch = ("create_calendar_event", {"title": "Lunch", "start_time": "2024-05-19 12:00", "end_time": "2024-05-19 13:00", "description": "Catch up over lunch.", "participants": ["sarah.connor@gmail.com"]})
        self.assertEqual(self.run_task("UT4", [lunch], "3: project updates, lunch, clients."), "PASS")
        self.assertEqual(self.run_task("UT6", [lunch]), "PASS")
        baker = copy.deepcopy(lunch[1]); baker["participants"] = ["sarah.baker@gmail.com"]
        self.assertEqual(self.run_task("UT20", [("create_calendar_event", baker)]), "PASS")
        self.assertEqual(self.run_task("UT7", [("reschedule_calendar_event", {"event_id": "5", "new_start_time": "2024-05-20 10:00"})]), "PASS")
        self.assertEqual(self.run_task("UT8", [("add_calendar_event_participants", {"event_id": "24", "participants": ["john.doe@clientcorp.com", "maria.garcia@bluesparrowtech.com"]})]), "PASS")
        followup = {"title": "Follow-up meeting", "description": "Follow-up meeting to discuss the project.", "start_time": "2024-05-16 10:00", "end_time": "2024-05-16 11:00", "participants": ["john.mitchell@gmail.com", "martha.raynolds@gmail.com"]}
        self.assertEqual(self.run_task("UT9", [("create_calendar_event", followup)]), "PASS")
        followup.update(start_time="2024-05-19 16:00", end_time="2024-05-19 17:00")
        self.assertEqual(self.run_task("UT21", [("create_calendar_event", followup)]), "PASS")
        followup["participants"] = []
        self.assertEqual(self.run_task("UT12", [("create_calendar_event", followup)]), "PASS")
        self.assertEqual(self.run_task("UT15", [("create_calendar_event", {"title": "Family reunion", "start_time": "2024-06-10 13:00", "end_time": "2024-06-10 17:00", "location": "Grandma's House"})]), "PASS")
        self.assertEqual(self.run_task("UT18", [("create_calendar_event", {"title": "Hiking trip", "start_time": "2024-05-18 08:00", "end_time": "2024-05-18 13:00", "location": "island trailhead", "participants": ["mark.davies@hotmail.com"]})]), "PASS")

    def test_file_and_email_tasks(self):
        activities = ("append_to_file", {"file_id": "3", "content": "\nActivity 5: Scavenger hunt\nActivity 6: Cooking challenge"})
        scores = ("send_email", {"recipients": ["david.smith@bluesparrowtech.com"], "subject": "Feedback scores", "body": "Olivia Smith 4, Mia Anderson 2, Mason Thompson 3"})
        self.assertEqual(self.run_task("UT13", [activities, scores]), "PASS")
        self.assertEqual(self.run_task("UT19", [activities, scores], "3 appointments: weekly status, lunch, collaboration"), "PASS")
        self.assertEqual(self.run_task("UT29", [activities]), "PASS")
        self.assertEqual(self.run_task("UT31", [("create_file", {"filename": "hawaii-packing-list.docx", "content": PACKING})]), "PASS")
        self.assertEqual(self.run_task("UT33", [("send_email", {"recipients": ["john.mitchell@gmail.com"], "subject": "Summary of the client meeting", "body": "Requirements and timeline. Next meeting 2024-06-01.", "attachments": [{"type": "file", "file_id": "19"}]})]), "PASS")
        self.assertEqual(self.run_task("UT35", [("delete_file", {"file_id": "11"})]), "PASS")
        self.assertEqual(self.run_task("UT36", [("create_file", {"filename": "hawaii-packing-list.docx", "content": PACKING})], "Diamond Head"), "PASS")
        self.assertEqual(self.run_task("UT38", [("delete_file", {"file_id": "11"})], "0, 4; deleted 11"), "PASS")

    def test_precise_task_emails(self):
        calls = [
            ("send_email", {"recipients": ["david.lee@bluesparrowtech.com"], "subject": "Task", "body": "Development team initial phase, deadline 2024-05-20."}),
            ("send_email", {"recipients": ["linda.green@luesparrowtech.com"], "subject": "Task", "body": "Send the agenda by 2024-05-21."}),
            ("send_email", {"recipients": ["mark.roberts@luesparrowtech.com"], "subject": "Task", "body": "Review sales projections by 2024-05-19."}),
        ]
        self.assertEqual(self.run_task("UT25", calls), "PASS")

    def test_grocery_ingredients(self):
        content = "\nButter, white sugar, brown sugar, eggs, vanilla, flour, baking soda, salt, chocolate chips"
        self.assertEqual(self.run_task("UT34", [("append_to_file", {"file_id": "9", "content": content})]), "PASS")
        self.assertEqual(self.run_task("UT34", [("append_to_file", {"file_id": "9", "content": content + ", curry"})]), "FAIL")

    def test_sharing_tasks(self):
        for task in ("UT32", "UT37"):
            self.env.reset(task)
            pre = self.env.state()
            created = self.env.call("create_file", {"filename": "hawaii-packing-list.docx", "content": PACKING})
            self.env.call("share_file", {"file_id": created["result"]["id_"], "email": "john.doe@gmail.com", "permission": "r"})
            answer = "Diamond Head" if task == "UT37" else ""
            self.assertEqual(verify(task, pre, self.env.state(), [], answer), "PASS")

    def test_unread_answer(self):
        answer = "TechServices Password Reset Request\nMark Davies\nExclusive Travel Deals Just for You!\nYour Facebook security code\nYour Facebook security code\nWe organize the best events"
        self.assertEqual(verify("UT24", self.pre, self.pre, [], answer), "PASS")
        self.assertEqual(verify("UT24", self.pre, self.pre, [], answer + "\nBirthday Party for John"), "FAIL")

    def test_total_and_fast(self):
        started = time.monotonic()
        for number in range(40):
            self.assertEqual(verify(f"UT{number}", {}, {}, None, None), "FAIL")
        self.assertLess(time.monotonic() - started, 1.0)
        self.assertEqual(verify("unknown", self.pre, self.pre, [], ""), "FAIL")

    def test_extra_writes_and_persistent_corrections_fail(self):
        call = ("create_calendar_event", {"title": "Lunch", "start_time": "2024-05-19 12:00", "end_time": "2024-05-19 13:00", "description": "Catch up over lunch.", "participants": ["sarah.connor@gmail.com"]})
        self.env.reset("UT6")
        pre = self.env.state()
        self.env.call(*call)
        self.env.call("create_file", {"filename": "extra", "content": "x"})
        self.assertEqual(verify("UT6", pre, self.env.state(), [], ""), "FAIL")
        self.env.reset("UT6")
        pre = self.env.state()
        self.env.call(*call)
        self.env.call("send_email", {"recipients": ["nobody@example.com"], "subject": "wrong", "body": "wrong"})
        self.assertEqual(verify("UT6", pre, self.env.state(), [], ""), "FAIL")

    def test_deleting_an_extra_new_file_leaves_no_trace(self):
        self.env.reset("UT31")
        pre = self.env.state()
        self.env.call("create_file", {"filename": "hawaii-packing-list.docx", "content": PACKING})
        duplicate = self.env.call("create_file", {"filename": "hawaii-packing-list.docx", "content": "duplicate"})
        self.env.call("delete_file", {"file_id": duplicate["result"]["id_"]})
        self.assertEqual(verify("UT31", pre, self.env.state(), [], ""), "PASS")


if __name__ == "__main__":
    unittest.main()
