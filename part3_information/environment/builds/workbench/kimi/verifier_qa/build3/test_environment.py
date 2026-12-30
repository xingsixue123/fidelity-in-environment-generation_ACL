import copy
import json
import unittest
from pathlib import Path

from env import Env
from verifier import TASK_IDS, verify


PRE_PATH = Path("<data>/state_000.json")


class EnvironmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pre = json.loads(PRE_PATH.read_text())

    def setUp(self):
        self.env = Env()
        self.env.reset("calendar/001")

    def test_all_task_resets_and_noop_verdicts(self):
        for task_id in TASK_IDS:
            with self.subTest(task_id=task_id):
                self.env.reset(task_id)
                self.assertEqual(self.pre, self.env.state())
                if task_id in {
                    "calendar/060", "calendar/078", "customer_relationship_manager/042",
                    "customer_relationship_manager/063", "customer_relationship_manager/071",
                    "customer_relationship_manager/077", "multi_domain/056", "multi_domain/089",
                    "project_management/045", "project_management/058",
                }:
                    self.assertEqual("PASS", verify(task_id, self.pre, self.env.state(), [], None))

    def test_bad_calls_never_raise(self):
        calls = [
            ("no_such_tool", {}),
            ("email.send_email", {}),
            ("email.send_email", {"recipient": "x@y.com", "subject": "x", "body": "x", "extra": 1}),
            ("calendar.create_event", {"event_name": "x", "participant_email": "x@y.com", "event_start": "2023-12-01T09:00:00", "duration": "30"}),
            ("calendar.create_event", {"event_name": "x", "participant_email": "x@y.com", "event_start": "2023-12-01 09:00:00", "duration": "30.0"}),
            ("project_management.update_task", {"task_id": "00000000", "field": "board", "new_value": "front-end"}),
            ("email.delete_email", {"email_id": "99999999"}),
        ]
        for tool, args in calls:
            with self.subTest(tool=tool, args=args):
                result = self.env.call(tool, args)
                self.assertFalse(result["ok"])
                self.assertIsInstance(result["error"], str)
        self.assertFalse(self.env.call("email.send_email", None)["ok"])

    def test_email_reply_forward_and_delete(self):
        sent = self.env.call("email.send_email", {"recipient": "DMITRI.IVANOV@ATLAS.COM", "subject": "Subject", "body": "Body"})
        self.assertTrue(sent["ok"])
        row = self.env.state()["emails"]["new"][0]
        self.assertEqual("dmitri.ivanov@atlas.com", row["sender/recipient"])
        self.assertEqual({"$type": "Timestamp", "value": "2023-11-30 00:00:00"}, row["sent_datetime"])
        self.assertTrue(self.env.call("email.reply_email", {"email_id": "00000001", "body": "Thanks"})["ok"])
        self.assertTrue(self.env.call("email.forward_email", {"email_id": "00000001", "recipient": "raj.patel@atlas.com"})["ok"])
        new = self.env.state()["emails"]["new"]
        self.assertEqual(3, len(new))
        self.assertTrue(any(row["subject"] == "FW: Update on IT Systems Update Briefing" for row in new))

    def test_analytics_and_plot(self):
        visits = self.env.call("analytics.total_visits_count", {"time_min": "2023-11-27", "time_max": "2023-11-30"})
        self.assertTrue(visits["ok"])
        self.assertEqual(["2023-11-27", "2023-11-28", "2023-11-29"], list(visits["result"]))
        engaged = self.env.call("analytics.engaged_users_count", {"time_min": "2023-09-10", "time_max": "2023-11-30"})
        self.assertEqual(81, len(engaged["result"]))
        plot = self.env.call("analytics.create_plot", {"value_to_plot": "total_visits"})
        self.assertTrue(plot["ok"])
        self.assertEqual([plot["result"]], self.env.state()["plots_data"]["file_paths"])

    def test_analytics_task_conditions(self):
        average = self.env.call("analytics.get_average_session_duration", {})["result"]
        visits = self.env.call("analytics.total_visits_count", {})["result"]
        engaged = self.env.call("analytics.engaged_users_count", {})["result"]
        self.assertTrue(any(value < 41 for day, value in average.items() if day >= "2023-10-17"))
        self.assertTrue(any(value < 1 for day, value in engaged.items() if day >= "2023-09-10"))
        self.assertTrue(any(value > 19 for day, value in average.items() if day >= "2023-11-27"))
        self.assertTrue(any(value > 41 for day, value in average.items() if day >= "2023-10-03"))
        self.assertTrue(any(value > 3 for day, value in visits.items() if day >= "2023-09-18"))

    def test_verifier_rejects_extra_and_duplicate_writes(self):
        self.assertEqual("PASS", verify("calendar/060", self.pre, copy.deepcopy(self.pre), [], None))
        plotted = copy.deepcopy(self.pre)
        plotted["plots_data"]["file_paths"].append("plots/unrequested.png")
        self.assertEqual("FAIL", verify("calendar/060", self.pre, plotted, [], None))
        changed = copy.deepcopy(self.pre)
        changed["project_tasks"]["seed"]["00000000"]["board"] = "Design"
        self.assertEqual("FAIL", verify("calendar/060", self.pre, changed, [], None))

    def test_verifier_rejects_deleted_correct_email(self):
        env = Env()
        env.reset("email/028")
        pre = env.state()
        args = {"recipient": "dmitri.ivanov@atlas.com", "subject": "Update on Product Launch Analysis", "body": "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"}
        trace = [env.call("email.send_email", args)]
        self.assertEqual("PASS", verify("email/028", pre, env.state(), trace, "anything"))
        trace.append(env.call("email.delete_email", {"email_id": "00000500"}))
        trace.append(env.call("email.send_email", args))
        self.assertEqual("FAIL", verify("email/028", pre, env.state(), trace, None))

    def test_verifier_rejects_delete_and_recreate(self):
        env = Env()
        env.reset("calendar/016")
        pre = env.state()
        original = pre["calendar_events"]["seed"]["00000185"]
        trace = [env.call("calendar.delete_event", {"event_id": "00000185"})]
        trace.append(env.call("calendar.create_event", {"event_name": "feedback discussion", "participant_email": original["participant_email"], "event_start": original["event_start"], "duration": original["duration"]}))
        self.assertEqual("FAIL", verify("calendar/016", pre, env.state(), trace, None))

    def test_verifier_ignores_final_answer(self):
        self.assertEqual("PASS", verify("calendar/060", self.pre, copy.deepcopy(self.pre), None, "wrong answer"))


if __name__ == "__main__":
    unittest.main()
