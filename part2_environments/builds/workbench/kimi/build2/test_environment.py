import copy
import json
import os
import time
import unittest

from env import Env
from verifier import verify


TASKS_PATH = "<data>/tasks.json"
PRE_PATH = "<data>/state_000.json"


def perform(task_id, env):
    def call(tool, **args):
        response = env.call(tool, args)
        assert response["ok"], response
        return response["result"]

    def addr(name):
        return {
            "amir": "amir.ali", "anaya": "anaya.patel", "carlos": "carlos.rodriguez",
            "chenwei": "chenwei.zhang", "dmitri": "dmitri.ivanov", "fatima": "fatima.khan",
            "jinsoo": "jinsoo.kim", "kofi": "kofi.mensah", "leila": "leila.azizi", "akira": "akira.sato",
            "luis": "luis.ortiz", "nadia": "nadia.moreau", "nia": "nia.johnson",
            "olga": "olga.petrova", "raj": "raj.patel", "sofia": "sofia.santos",
            "yuki": "yuki.tanaka", "lena": "lena.schmidt",
        }.get(name, name) + "@atlas.com"

    def delete(section, key, ids):
        tool = {"calendar_events": "calendar.delete_event", "crm_data": "customer_relationship_manager.delete_customer", "emails": "email.delete_email"}[section]
        arg = {"calendar_events": "event_id", "crm_data": "customer_id", "emails": "email_id"}[section]
        for identifier in ids:
            call(tool, **{arg: identifier})

    def update(tool, key, ids, field, value):
        for identifier in ids:
            call(tool, **{key: identifier, "field": field, "new_value": value})

    def events():
        return list(env.state()["calendar_events"]["seed"].values()) + env.state()["calendar_events"]["new"]

    def emails():
        return list(env.state()["emails"]["seed"].values()) + env.state()["emails"]["new"]

    def tasks():
        return list(env.state()["project_tasks"]["seed"].values()) + env.state()["project_tasks"]["new"]

    def customers():
        return list(env.state()["crm_data"]["seed"].values()) + env.state()["crm_data"]["new"]

    def latest(sender=None, subject=None):
        found = [e for e in emails() if (sender is None or e["sender/recipient"] == addr(sender)) and (subject is None or subject.lower() in e["subject"].lower())]
        return max(found, key=lambda e: (e["sent_datetime"], e["email_id"]))

    def forward(email_id, recipient):
        call("email.forward_email", email_id=email_id, recipient=addr(recipient))

    if task_id == "calendar/001":
        delete("calendar_events", "event_id", ["00000256"])
    elif task_id == "calendar/016":
        update("calendar.update_event", "event_id", ["00000185"], "event_name", "feedback discussion")
    elif task_id == "calendar/021":
        update("calendar.update_event", "event_id", ["00000062"], "event_start", "2023-12-04 16:00:00")
    elif task_id in {"calendar/030", "calendar/038", "calendar/039"}:
        delete("calendar_events", "event_id", [{"calendar/030": "00000091", "calendar/038": "00000121", "calendar/039": "00000047"}[task_id]])
    elif task_id in {"calendar/064", "calendar/069"}:
        person = "amir" if task_id.endswith("064") else "carlos"
        call("calendar.create_event", event_name="catch-up", participant_email=addr(person), event_start="2023-12-01 13:00:00", duration="30")
    elif task_id == "calendar/071":
        delete("calendar_events", "event_id", ["00000091", "00000165"])
    elif task_id == "calendar/093":
        delete("calendar_events", "event_id", ["00000082"])
    elif task_id.startswith("customer_relationship_manager/"):
        number = task_id.rsplit("/", 1)[1]
        if number in {"004", "008", "009"}:
            name = {"004": "Quinn Harris", "008": "Jordan Jones", "009": "Jamie Davis"}[number]
            status = {"004": "Won", "008": "Won", "009": "Lead"}[number]
            update("customer_relationship_manager.update_customer", "customer_id", [c["customer_id"] for c in customers() if c["customer_name"] == name], "status", status)
        elif number == "019":
            delete("crm_data", "customer_id", [c["customer_id"] for c in customers() if c["customer_name"] == "Jaden White"])
        elif number == "039":
            update("customer_relationship_manager.update_customer", "customer_id", [c["customer_id"] for c in customers() if c["customer_name"] == "Jamie Martin"], "assigned_to_email", addr("sofia"))
        elif number == "047":
            update("customer_relationship_manager.update_customer", "customer_id", [c["customer_id"] for c in customers() if c["assigned_to_email"] == addr("lena") and c["status"] == "Lead" and c["product_interest"] == "Services"], "assigned_to_email", addr("sofia"))
        elif number == "052":
            update("customer_relationship_manager.update_customer", "customer_id", [c["customer_id"] for c in customers() if c["assigned_to_email"] == addr("nadia") and c["status"] in {"Qualified", "Proposal"} and c["product_interest"] == "Consulting"], "assigned_to_email", addr("raj"))
        elif number == "078":
            update("customer_relationship_manager.update_customer", "customer_id", [c["customer_id"] for c in customers() if c["status"] == "Proposal" and c["product_interest"] == "Hardware" and c["last_contact_date"] <= "2023-10-26"], "status", "Lost")
    elif task_id.startswith("email/"):
        number = task_id.rsplit("/", 1)[1]
        if number in {"014", "017"}:
            sender = "nia" if number == "014" else "nadia"
            delete("emails", "email_id", [e["email_id"] for e in emails() if e["sender/recipient"] == addr(sender) and "2023-11-26" <= e["sent_datetime"][:10] <= "2023-11-30"])
        elif number == "028":
            call("email.send_email", recipient=addr("dmitri"), subject="Update on Product Launch Analysis", body="Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")
        elif number == "037":
            call("email.reply_email", email_id=latest("raj", "Update on IT Systems Update Briefing")["email_id"], body="Thanks for the update - I will get back to you tomorrow.")
        elif number == "049":
            for e in emails():
                if e["sender/recipient"] == addr("nia") and "update on introductory call" in e["subject"].lower() and "2023-11-20" <= e["sent_datetime"][:10] <= "2023-11-26":
                    forward(e["email_id"], "carlos")
        elif number == "054":
            forward(latest(subject="Task Update on Add animation to form submission button")["email_id"], "raj")
        elif number == "056":
            forward(latest(subject="Task Update on Design logo for blog")["email_id"], "yuki")
        elif number == "068":
            forward(latest("akira")["email_id"], "anaya")
        elif number == "069":
            forward(latest("olga")["email_id"], "raj")
        elif number == "072":
            source = latest(subject="Update on IT Systems Update Briefing")["email_id"]
            forward(source, "dmitri")
            forward(source, "yuki")
        elif number in {"082", "086"}:
            sender = "chenwei" if number == "082" else "amir"
            call("email.reply_email", email_id=latest(sender)["email_id"], body="Got it, thank you!")
    elif task_id == "multi_domain/020":
        source = next(e for e in emails() if e["sent_datetime"].startswith("2023-10-19") and "update on supply chain enhancement workshop" in e["subject"].lower())
        call("calendar.create_event", event_name="Update on Supply Chain Enhancement Workshop", participant_email=source["sender/recipient"], event_start="2023-12-11 12:00:00", duration="90")
    elif task_id == "multi_domain/044":
        call("calendar.create_event", event_name="Catch up with yuki", participant_email=addr("yuki"), event_start="2023-12-01 15:30:00", duration="30")
    elif task_id == "multi_domain/051":
        call("email.send_email", recipient=addr("fatima"), subject="Catch up soon?", body="We haven't caught up in a while - can you send some availability over next week?")
    elif task_id == "multi_domain/071":
        call("email.send_email", recipient=addr("kofi"), subject="Overdue tasks", body="You have a few overdue tasks - can you update me on them?")
    elif task_id == "multi_domain/084":
        call("calendar.create_event", event_name="Catch up on overdue tasks", participant_email=addr("olga"), event_start="2023-12-01 13:00:00", duration="30")
    elif task_id == "multi_domain/201":
        call("email.send_email", recipient=addr("kofi"), subject="New leads for you", body="total visits looks good, so there are new leads for you")
        update("customer_relationship_manager.update_customer", "customer_id", [c["customer_id"] for c in customers() if c["assigned_to_email"] == addr("sofia") and c["status"] == "Lead"], "assigned_to_email", addr("kofi"))
    elif task_id.startswith("project_management/"):
        number = task_id.rsplit("/", 1)[1]
        if number in {"012", "019"}:
            name, person, due = ("Create wireframe for dashboard", "jinsoo", "2023-12-04") if number == "012" else ("Fix bug in user authentication module", "yuki", "2023-12-06")
            call("project_management.create_task", task_name=name, assigned_to_email=addr(person), list_name="Backlog", due_date=due, board="Front end")
        elif number in {"033", "034", "035"}:
            person = "luis" if number == "034" else "fatima"
            update("project_management.update_task", "task_id", [t["task_id"] for t in tasks() if t["assigned_to_email"] == addr(person) and t["list_name"] == "In Review"], "list_name", "Completed")
        elif number == "048":
            update("project_management.update_task", "task_id", [t["task_id"] for t in tasks() if t["assigned_to_email"] == addr("chenwei") and t["list_name"] == "In Progress"], "assigned_to_email", addr("yuki"))
        elif number == "054":
            update("project_management.update_task", "task_id", [t["task_id"] for t in tasks() if t["assigned_to_email"] == addr("jinsoo") and t["list_name"] == "In Progress"], "list_name", "Backlog")
        elif number in {"072", "073", "078"}:
            source, target = {"072": ("nia", "olga"), "073": ("anaya", "nia"), "078": ("fatima", "kofi")}[number]
            selected = min([t for t in tasks() if t["assigned_to_email"] == addr(source) and t["list_name"] != "Completed"], key=lambda t: (t["due_date"], t["task_id"]))
            update("project_management.update_task", "task_id", [selected["task_id"]], "assigned_to_email", addr(target))


class EnvironmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(PRE_PATH) as handle:
            cls.pre = json.load(handle)
        with open(TASKS_PATH) as handle:
            cls.tasks = json.load(handle)

    def test_reference_mutations_pass(self):
        for task in self.tasks:
            with self.subTest(task=task["task_id"]):
                env = Env()
                env.reset(task["task_id"])
                perform(task["task_id"], env)
                trace = []
                if task["task_id"] == "multi_domain/201":
                    trace = [{"tool": "analytics.total_visits_count", "ok": True, "result": {}}]
                self.assertEqual(verify(task["task_id"], self.pre, env.state(), trace, None), "PASS")

    def test_wrong_or_extra_mutation_fails(self):
        post = copy.deepcopy(self.pre)
        post["calendar_events"]["seed"].pop("00000100")
        self.assertEqual(verify("calendar/001", self.pre, post, [], None), "FAIL")
        post = copy.deepcopy(self.pre)
        post["crm_data"]["seed"]["00000107"]["status"] = "Lost"
        self.assertEqual(verify("customer_relationship_manager/004", self.pre, post, [], None), "FAIL")

    def test_analytics_observation_controls_branch(self):
        post = copy.deepcopy(self.pre)
        trace = [{"tool": "analytics.get_average_session_duration", "ok": True, "result": {"2023-11-28": 20.0}}]
        self.assertEqual(verify("multi_domain/120", self.pre, post, trace, None), "FAIL")

    def test_bad_calls_never_raise(self):
        env = Env()
        env.reset("calendar/001")
        for tool, args in [("bad", {}), ("calendar.delete_event", {}), ("calendar.create_event", {"event_name": 3}), ("email.search_emails", {"date_min": "bad"})]:
            result = env.call(tool, args)
            self.assertFalse(result["ok"])
            self.assertIsInstance(result["error"], str)

    def test_verifier_is_fast_and_total(self):
        start = time.perf_counter()
        for task in self.tasks:
            self.assertIn(verify(task["task_id"], self.pre, self.pre, [], None), {"PASS", "FAIL"})
        self.assertLess(time.perf_counter() - start, 2.0)
        self.assertEqual(verify("unknown", None, None, None, None), "FAIL")


if __name__ == "__main__":
    unittest.main()
