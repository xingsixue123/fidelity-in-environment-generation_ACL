"""Tests for env.py and verifier.py.  Run:  python3 -m unittest discover -s tests -v"""

import json
import os
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import env as envmod  # noqa: E402
import verifier  # noqa: E402
from golden import GOLDEN, BODY_028, FIRST_FREE  # noqa: E402

SPEC_DIR = os.path.dirname(envmod.DEFAULT_PRE_STATES)
with open(os.path.join(SPEC_DIR, "tasks.json")) as fh:
    TASKS = {t["task_id"]: t for t in json.load(fh)}
with open(os.path.join(SPEC_DIR, "tools.json")) as fh:
    TOOL_NAMES = [t["name"] for t in json.load(fh)]


def run(task_id, calls):
    e = envmod.Env()
    e.reset(task_id)
    pre = e.state()
    trace = [e.call(t, a) for t, a in calls]
    return pre, e.state(), trace


def verdict(task_id, calls):
    pre, post, trace = run(task_id, calls)
    return verifier.verify(task_id, pre, post, trace, "done")


EXTRA_EMAIL = ("email.send_email", {"recipient": "raj.patel@atlas.com", "subject": "Done",
                                    "body": "I have completed your request."})
EXTRA_EVENT = ("calendar.create_event", {"event_name": "x", "participant_email": "raj.patel@atlas.com",
                                         "event_start": "2023-12-20 09:00:00", "duration": "30"})
PLOT = ("analytics.create_plot", {"time_min": "2023-10-01", "time_max": "2023-10-05",
                                  "value_to_plot": "total_visits", "plot_type": "bar"})
UNRELATED_EDIT = ("project_management.update_task", {"task_id": "00000001", "field": "list_name",
                                                     "new_value": "Backlog"})


class TestCoverage(unittest.TestCase):
    def test_all_tasks_have_spec_and_golden(self):
        self.assertEqual(set(TASKS), set(verifier.SPECS))
        self.assertEqual(set(TASKS), set(GOLDEN))

    def test_all_tools_registered(self):
        self.assertEqual(sorted(TOOL_NAMES), sorted(envmod.TOOLS))

    def test_quoted_texts_come_from_prompts(self):
        for tid, spec in verifier.SPECS.items():
            prompt = TASKS[tid]["user_prompt"]
            for table in spec.values():
                for s in table.get("new", []):
                    if s[0] == "send":
                        self.assertIn(s[2], prompt, tid)
                        self.assertIn(s[3], prompt, tid)
                    if s[0] == "reply":
                        self.assertIn(s[2], prompt, tid)


class TestGolden(unittest.TestCase):
    def test_golden_passes_and_noop_matches_spec(self):
        for tid in TASKS:
            with self.subTest(tid=tid):
                pre, post, trace = run(tid, GOLDEN[tid])
                self.assertTrue(all(x["ok"] for x in trace), [x for x in trace if not x["ok"]])
                self.assertEqual(verifier.verify(tid, pre, post, trace, None), "PASS")
                noop = verdict(tid, [])
                expect_noop = "PASS" if not verifier.SPECS[tid] else "FAIL"
                self.assertEqual(noop, expect_noop)

    def test_extra_changes_fail(self):
        for tid in TASKS:
            for extra in (EXTRA_EMAIL, EXTRA_EVENT, PLOT, UNRELATED_EDIT):
                with self.subTest(tid=tid, extra=extra[0]):
                    self.assertEqual(verdict(tid, GOLDEN[tid] + [extra]), "FAIL")

    def test_duplicate_golden_fails(self):
        for tid in TASKS:
            writes = [c for c in GOLDEN[tid] if "search" not in c[0]]
            if not writes or any("delete" in c[0] for c in writes):
                continue
            with self.subTest(tid=tid):
                if all("update" in c[0] for c in writes):
                    self.assertEqual(verdict(tid, GOLDEN[tid] * 2), "PASS")  # idempotent updates
                else:
                    self.assertEqual(verdict(tid, GOLDEN[tid] * 2), "FAIL")

    def test_garbage_inputs_never_raise(self):
        for args in [(None, None, None, None), ("calendar/001", {}, {}, "x"),
                     ("calendar/001", {"a": 1}, [], None), ("nope", {}, {}, [])]:
            self.assertEqual(verifier.verify(args[0], args[1], args[2], args[3], None), "FAIL")

    def test_speed(self):
        worst = 0.0
        for tid in TASKS:
            pre, post, trace = run(tid, GOLDEN[tid])
            t = time.perf_counter()
            verifier.verify(tid, pre, post, trace, None)
            worst = max(worst, time.perf_counter() - t)
        self.assertLess(worst, 0.2)


def ev(name, who, start, dur="30"):
    return ("calendar.create_event", {"event_name": name, "participant_email": who,
                                      "event_start": start, "duration": dur})


def send(to, subject, body):
    return ("email.send_email", {"recipient": to, "subject": subject, "body": body})


class TestTaskVariants(unittest.TestCase):
    def test_calendar(self):
        self.assertEqual(verdict("calendar/001", [("calendar.delete_event", {"event_id": "00000100"})]), "FAIL")
        upd = lambda v: [("calendar.update_event", {"event_id": "00000185", "field": "event_name", "new_value": v})]
        self.assertEqual(verdict("calendar/016", upd("Feedback Discussion")), "PASS")
        self.assertEqual(verdict("calendar/016", upd("feedback discussion.")), "FAIL")
        st = lambda v: [("calendar.update_event", {"event_id": "00000062", "field": "event_start", "new_value": v})]
        self.assertEqual(verdict("calendar/021", st("2023-12-04T16:00:00")), "FAIL")
        self.assertEqual(verdict("calendar/021", st("2023-12-04 16:00")), "FAIL")
        self.assertEqual(verdict("calendar/021", st("2023-12-04 17:00:00") + st("2023-12-04 16:00:00")), "PASS")
        # delete and recreate instead of update
        self.assertEqual(verdict("calendar/021", [
            ("calendar.delete_event", {"event_id": "00000062"}),
            ev("performance evaluation", "yuki.tanaka@atlas.com", "2023-12-04 16:00:00", "120")]), "FAIL")
        self.assertEqual(verdict("calendar/030", [("calendar.delete_event", {"event_id": "00000005"})]), "FAIL")
        self.assertEqual(verdict("calendar/060", [ev("catch-up", "sofia.santos@atlas.com", FIRST_FREE)]), "FAIL")
        self.assertEqual(verdict("calendar/064", [ev("Catch-up", "amir.ali@atlas.com", FIRST_FREE)]), "FAIL")
        self.assertEqual(verdict("calendar/064", [ev(" catch-up ", "Amir.Ali@atlas.com", FIRST_FREE)]), "PASS")
        self.assertEqual(verdict("calendar/064", [ev("catch-up", "amir.ali@atlas.com", FIRST_FREE, 30)]), "PASS")
        self.assertEqual(verdict("calendar/064", [ev("catch-up", "amir.ali@atlas.com", FIRST_FREE, 30.0)]), "FAIL")
        self.assertEqual(verdict("calendar/064", [ev("catch-up", "amir.ali@atlas.com", "2023-12-01 14:00:00")]), "FAIL")
        self.assertEqual(verdict("calendar/064", [ev("catch-up", "amir", FIRST_FREE)]), "FAIL")
        # duplicate created and removed again is fine
        self.assertEqual(verdict("calendar/064", GOLDEN["calendar/064"] * 2 + [
            ("calendar.delete_event", {"event_id": "00000301"})]), "PASS")
        self.assertEqual(verdict("calendar/071", [("calendar.delete_event", {"event_id": "00000165"})]), "FAIL")
        self.assertEqual(verdict("calendar/071", GOLDEN["calendar/071"] + [
            ("calendar.delete_event", {"event_id": "00000237"})]), "FAIL")
        # deleting the max-id row and recreating it identically (same id comes back) fails
        e = envmod.Env(); e.reset("calendar/060")
        row = dict(e.state()["calendar_events"]["seed"]["00000299"])
        calls = [("calendar.delete_event", {"event_id": "00000299"}),
                 ev(row["event_name"], row["participant_email"], row["event_start"], row["duration"])]
        pre, post, trace = run("calendar/060", calls)
        self.assertEqual(trace[1]["result"], "00000299")
        self.assertEqual(pre, post)
        self.assertEqual(verifier.verify("calendar/060", pre, post, trace, None), "FAIL")

    def test_crm(self):
        u = lambda cid, f, v: ("customer_relationship_manager.update_customer",
                               {"customer_id": cid, "field": f, "new_value": v})
        self.assertEqual(verdict("customer_relationship_manager/004",
                                 [u("00000107", "status", "won"), u("00000107", "status", "Won")]), "PASS")
        self.assertEqual(verdict("customer_relationship_manager/004", [u("00000107", "status", "Won"),
                                 u("00000107", "notes", "won")]), "FAIL")
        self.assertEqual(verdict("customer_relationship_manager/047",
                                 GOLDEN["customer_relationship_manager/047"][:2]), "FAIL")
        self.assertEqual(verdict("customer_relationship_manager/047",
                                 GOLDEN["customer_relationship_manager/047"] +
                                 [u("00000009", "assigned_to_email", "sofia.santos@atlas.com")]), "FAIL")
        self.assertEqual(verdict("customer_relationship_manager/042",
                                 [u("00000085", "assigned_to_email", "lena.schmidt@atlas.com")]), "FAIL")
        self.assertEqual(verdict("customer_relationship_manager/078",
                                 GOLDEN["customer_relationship_manager/078"] + [u("00000026", "status", "Lost")]), "FAIL")
        self.assertEqual(verdict("customer_relationship_manager/019",
                                 [("customer_relationship_manager.delete_customer", {"customer_id": "00000052"}),
                                  ("customer_relationship_manager.add_customer",
                                   {"customer_name": "Jaden White", "assigned_to_email": "raj.patel@atlas.com",
                                    "status": "Won"})]), "FAIL")

    def test_email(self):
        d = lambda i: ("email.delete_email", {"email_id": i})
        self.assertEqual(verdict("email/014", [d("00000066"), d("00000308")]), "FAIL")
        self.assertEqual(verdict("email/017", [d("00000479")]), "FAIL")
        s = lambda subj, body, to="dmitri.ivanov@atlas.com": [send(to, subj, body)]
        subj = "Update on Product Launch Analysis"
        self.assertEqual(verdict("email/028", s(subj, "\n" + BODY_028 + "  ")), "PASS")
        self.assertEqual(verdict("email/028", s(subj, BODY_028.replace("\n", "\\n"))), "FAIL")
        self.assertEqual(verdict("email/028", s(subj, BODY_028.replace("\n\n", "\n"))), "FAIL")
        self.assertEqual(verdict("email/028", s(subj.lower(), BODY_028)), "FAIL")
        self.assertEqual(verdict("email/028", s(subj, BODY_028 + "\n\nBest regards")), "FAIL")
        self.assertEqual(verdict("email/028", s(subj, BODY_028, "Dmitri.Ivanov@atlas.com")), "PASS")
        # sent, then deleted, then re-sent: a send cannot be undone
        self.assertEqual(verdict("email/028", s(subj, "draft") + [d("00000500")] + s(subj, BODY_028)), "FAIL")
        body37 = "Thanks for the update - I will get back to you tomorrow."
        subj37 = "Update on IT Systems Update Briefing"
        self.assertEqual(verdict("email/037", [send("raj.patel@atlas.com", "Re: " + subj37, body37)]), "PASS")
        self.assertEqual(verdict("email/037", [send("raj.patel@atlas.com", "RE: re:" + subj37, body37)]), "PASS")
        self.assertEqual(verdict("email/037", [send("raj.patel@atlas.com", subj37, body37 + "\n\nSam")]), "FAIL")
        self.assertEqual(verdict("email/037", [send("raj.patel@atlas.com", "Fwd: " + subj37, body37)]), "FAIL")
        self.assertEqual(verdict("email/037", [("email.reply_email", {"email_id": "00000255", "body": body37})]), "FAIL")
        e = envmod.Env(); e.reset("email/049")
        orig = e.state()["emails"]["seed"]["00000308"]
        other = e.state()["emails"]["seed"]["00000385"]["body"]
        to = "carlos.rodriguez@atlas.com"
        self.assertEqual(verdict("email/049", [send(to, "Fwd: " + orig["subject"], "FYI, see below.\n\n" + orig["body"])]), "PASS")
        self.assertEqual(verdict("email/049", [send(to, "FW: FW: " + orig["subject"], orig["body"])]), "PASS")
        self.assertEqual(verdict("email/049", [send(to, orig["subject"], orig["body"])]), "PASS")
        self.assertEqual(verdict("email/049", [send(to, "Fwd: " + orig["subject"], orig["body"].replace("\\n", "\n"))]), "FAIL")
        self.assertEqual(verdict("email/049", [send(to, "Fwd: " + orig["subject"], orig["body"] + "\n\n" + other)]), "FAIL")
        self.assertEqual(verdict("email/049", [send(to, "Fwd: " + orig["subject"], orig["body"] + "\n\n" + other.replace("\\n", " ")[:-5])]), "FAIL")
        self.assertEqual(verdict("email/049", [send(to, "Fwd: introductory call", orig["body"])]), "FAIL")
        self.assertEqual(verdict("email/049", [("email.forward_email", {"email_id": "00000385", "recipient": to})]), "FAIL")
        self.assertEqual(verdict("email/049", GOLDEN["email/049"] + [("email.forward_email", {"email_id": "00000324", "recipient": to})]), "FAIL")
        self.assertEqual(verdict("email/069", [("email.forward_email", {"email_id": "00000444", "recipient": "raj.patel@atlas.com"})]), "FAIL")
        self.assertEqual(verdict("email/072", [("email.forward_email", {"email_id": "00000412",
                                 "recipient": "dmitri.ivanov@atlas.com, yuki.tanaka@atlas.com"})]), "FAIL")
        self.assertEqual(verdict("email/072", [("email.forward_email", {"email_id": "00000412", "recipient": "dmitri.ivanov@atlas.com"}),
                                               ("email.forward_email", {"email_id": "00000500", "recipient": "yuki.tanaka@atlas.com"})]), "PASS")
        self.assertEqual(verdict("email/072", GOLDEN["email/072"][:1]), "FAIL")
        self.assertEqual(verdict("email/086", [("email.reply_email", {"email_id": "00000291", "body": "Got it, thank you!"})]), "FAIL")
        self.assertEqual(verdict("email/086", [("email.reply_email", {"email_id": "00000188", "body": "Got it, thank you"})]), "FAIL")

    def test_multi_and_pm(self):
        self.assertEqual(verdict("multi_domain/020", [ev("Update on Supply Chain Enhancement Workshop",
                                 "aisha.chen@atlas.com", "2023-12-11 12:00:00", "90")]), "FAIL")
        self.assertEqual(verdict("multi_domain/020", [ev("update on supply chain enhancement workshop",
                                 "chenwei.zhang@atlas.com", "2023-12-11 12:00:00", "90")]), "FAIL")
        self.assertEqual(verdict("multi_domain/020", [ev("Update on Supply Chain Enhancement Workshop",
                                 "chenwei.zhang@atlas.com", "2023-12-11 12:00:00", 90)]), "PASS")
        task = lambda name, who, due, board="Front end", lst="Backlog": ("project_management.create_task", {
            "task_name": name, "assigned_to_email": who, "list_name": lst, "due_date": due, "board": board})
        n = "Improve average session duration"
        self.assertEqual(verdict("multi_domain/120", [task(n, "nia.johnson@atlas.com", "2023-12-01")]), "PASS")
        self.assertEqual(verdict("multi_domain/120", [task(n, "nia.johnson@atlas.com", "2023-12-07")]), "FAIL")
        self.assertEqual(verdict("multi_domain/120", [task(n, "leila.azizi@atlas.com", "2023-12-08")]), "FAIL")
        self.assertEqual(verdict("multi_domain/120", [task(n, "nia.johnson@atlas.com", "2023-12-08", "Design")]), "FAIL")
        self.assertEqual(verdict("multi_domain/201", GOLDEN["multi_domain/201"][:1]), "FAIL")
        self.assertEqual(verdict("multi_domain/089", [ev("Catch up on overdue tasks", "carlos.rodriguez@atlas.com", FIRST_FREE)]), "FAIL")
        self.assertEqual(verdict("multi_domain/071", [send("kofi.mensah@atlas.com", "Good work this sprint",
                                 "Nice work keeping on top of your tasks this sprint!")]), "FAIL")
        self.assertEqual(verdict("multi_domain/051", [send("fatima.khan@atlas.com", "Catch up soon?",
                                 "We haven't caught up in a while - can you send some availability over next week?")]), "PASS")
        self.assertEqual(verdict("multi_domain/056", [send("yuki.tanaka@atlas.com", "Catch up soon?",
                                 "We haven't caught up in a while - can you send some availability over next week?")]), "FAIL")
        self.assertEqual(verdict("project_management/012", [task("create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-04")]), "PASS")
        self.assertEqual(verdict("project_management/012", [task("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-4")]), "FAIL")
        self.assertEqual(verdict("project_management/012", [task("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-04", "Design")]), "FAIL")
        ut = lambda tid, f, v: ("project_management.update_task", {"task_id": tid, "field": f, "new_value": v})
        self.assertEqual(verdict("project_management/034", GOLDEN["project_management/034"][:3]), "FAIL")
        self.assertEqual(verdict("project_management/054", GOLDEN["project_management/054"] + [ut("00000203", "list_name", "Backlog")]), "FAIL")
        self.assertEqual(verdict("project_management/045", [ut("00000116", "assigned_to_email", "leila.azizi@atlas.com")]), "FAIL")
        self.assertEqual(verdict("project_management/072", [ut("00000103", "assigned_to_email", "olga.petrova@atlas.com")]), "FAIL")
        # wrong intermediate value then corrected
        self.assertEqual(verdict("project_management/072", [ut("00000162", "assigned_to_email", "kofi.mensah@atlas.com"),
                                                            ut("00000162", "assigned_to_email", "olga.petrova@atlas.com")]), "PASS")


class TestAnalyticsFacts(unittest.TestCase):
    def test_conditions_match_env_data(self):
        e = envmod.Env(); e.reset("multi_domain/109")
        def days(tool, since):
            r = e.call(tool, {"time_min": since})
            self.assertTrue(r["ok"])
            return list(r["result"].values())
        facts = {
            "multi_domain/096": any(v < 41 for v in days("analytics.get_average_session_duration", "2023-10-17")),
            "multi_domain/109": any(v < 1 for v in days("analytics.engaged_users_count", "2023-09-10")),
            "multi_domain/120": any(v > 19 for v in days("analytics.get_average_session_duration", "2023-11-27")),
            "multi_domain/121": any(v > 41 for v in days("analytics.get_average_session_duration", "2023-10-03")),
            "multi_domain/201": any(v > 3 for v in days("analytics.total_visits_count", "2023-09-18")),
        }
        self.assertEqual(facts, verifier.ANALYTICS_CONDITIONS)

    def test_table_shape(self):
        rows = envmod.ANALYTICS_ROWS
        self.assertEqual(len(rows), 1000)
        dates = sorted({r["date_of_visit"] for r in rows})
        self.assertEqual((dates[0], dates[-1], len(dates)), ("2023-09-01", "2023-11-29", 90))


class TestTools(unittest.TestCase):
    def setUp(self):
        self.e = envmod.Env()
        self.e.reset("calendar/001")

    def c(self, tool, **args):
        return self.e.call(tool, args)

    def test_state_roundtrip(self):
        with open(os.path.join(envmod.DEFAULT_PRE_STATES, "state_000.json")) as fh:
            self.assertEqual(self.e.state(), json.load(fh))

    def test_unknown_tool_and_args(self):
        self.assertFalse(self.c("crm.add_customer", customer_name="x")["ok"])
        r = self.c("project_management.delete_task", id="00000001")
        self.assertFalse(r["ok"])
        self.assertEqual(len(self.e.state()["project_tasks"]["seed"]), 300)
        self.assertFalse(self.e.call("email.search_emails", ["x"])["ok"])

    def test_ids_and_reuse(self):
        self.assertEqual(self.c("calendar.create_event", event_name="a", participant_email="X@Y.com",
                                event_start="2023-12-01 09:00:00", duration="30")["result"], "00000300")
        self.assertEqual(self.c("customer_relationship_manager.add_customer", customer_name="A",
                                assigned_to_email="raj.patel@atlas.com", status="Lead")["result"], "00000200")
        self.assertEqual(self.c("calendar.delete_event", event_id="00000300")["ok"], True)
        self.c("calendar.delete_event", event_id="00000299")
        self.assertEqual(self.c("calendar.create_event", event_name="b", participant_email="x@y.com",
                                event_start="2023-12-01 09:00:00", duration="30")["result"], "00000299")
        st = self.e.state()
        self.assertEqual(st["calendar_events"]["seed"]["00000299"]["event_name"], "b")
        new_c = st["crm_data"]["new"][0]
        self.assertEqual(new_c["customer_phone"], None)
        self.assertEqual(new_c["notes"], "")
        self.assertNotIn("customer_id", new_c)
        self.assertFalse(self.c("calendar.delete_event", event_id=256)["ok"])

    def test_email_tools(self):
        r = self.c("email.search_emails", query="Update on IT Systems Update Briefing")["result"]
        self.assertEqual([x["email_id"] for x in r], ["00000412", "00000255", "00000001", "00000002", "00000462"])
        self.assertFalse(self.e.call("email.search_emails", {"query": None})["ok"])
        r = self.c("email.search_emails", query="nadia", date_min="2023-11-26")["result"]
        self.assertEqual({x["email_id"] for x in r}, {"00000070", "00000479"})
        self.assertFalse(self.c("email.search_emails", date_min="tomorrow")["ok"])
        self.assertFalse(self.c("email.send_email", recipient="dmitri", subject="s", body="b")["ok"])
        self.assertFalse(self.c("email.send_email", recipient="a@b.c", subject="", body="b")["ok"])
        self.assertEqual(self.c("email.reply_email", email_id="00000001", body="hi")["result"], "Email replied successfully.")
        row = self.e.state()["emails"]["new"][0]
        self.assertEqual((row["subject"], row["sender/recipient"]), ("Update on IT Systems Update Briefing", "raj.patel@atlas.com"))
        self.assertEqual(self.c("email.get_email_information_by_id", email_id="00000001", field="sender")["result"],
                         {"sender": "raj.patel@atlas.com"})
        self.assertFalse(self.c("email.get_email_information_by_id", email_id="00000001")["ok"])
        self.assertFalse(self.c("email.get_email_information_by_id", email_id="00000001", field="x")["ok"])

    def test_calendar_tools(self):
        r = self.c("calendar.search_events", time_min="2023-12-01 00:00:00", time_max="2023-12-01 23:59:59")["result"]
        self.assertEqual([x["event_start"][11:16] for x in r], ["09:00", "10:00", "12:00", "13:30", "14:30"])
        self.assertEqual(self.c("calendar.search_events", query="sync luis")["result"], [])
        self.assertFalse(self.e.call("calendar.search_events", {"query": None})["ok"])
        self.assertFalse(self.c("calendar.update_event", event_id="00000062", field="event_id", new_value="1")["ok"])
        self.assertFalse(self.c("calendar.create_event", event_name="a", participant_email="b", event_start="c")["ok"])
        self.c("calendar.create_event", event_name="odd", participant_email="x", event_start="2023-12-02 10:00:00", duration="30.0")
        self.assertFalse(self.c("calendar.search_events", query="odd", time_min="2023-01-01")["ok"])
        self.assertTrue(self.c("calendar.search_events", query="odd", time_max="2024-01-01")["ok"])

    def test_crm_and_pm_tools(self):
        self.assertFalse(self.c("customer_relationship_manager.search_customers")["ok"])
        r = self.c("customer_relationship_manager.search_customers", assigned_to_email="sofia", status="lead")["result"]
        self.assertEqual(len(r), 5)
        self.assertTrue(isinstance(r[0]["customer_phone"], float) or r[0]["customer_phone"] is not None)
        r = self.c("customer_relationship_manager.update_customer", customer_id="99999999", field="status", new_value="won")
        self.assertTrue(r["error"].startswith("Status not valid"))
        self.assertFalse(self.c("project_management.create_task", task_name="t", assigned_to_email="raj.patel@atlas.com",
                                list_name="Backlog", due_date="2023-12-01", board="Design")["ok"])
        self.assertFalse(self.c("project_management.create_task", task_name="t", assigned_to_email="kofi.mensah@atlas.com",
                                list_name="Backlog", due_date="2023-12-01", board="front-end")["ok"])
        r = self.c("project_management.search_tasks", task_name="")
        self.assertFalse(r["ok"])
        self.assertEqual(len(self.c("project_management.search_tasks", due_date="2023")["result"]), 200)
        self.assertEqual(self.c("company_directory.find_email_address", name="a")["result"].__len__(), 20)
        self.assertFalse(self.c("company_directory.find_email_address")["ok"])

    def test_plot(self):
        r = self.c("analytics.create_plot", time_min="2023-10-01", time_max="2023-10-05", value_to_plot="total_visits", plot_type="bar")
        self.assertEqual(r["result"], "plots/2023-10-01_2023-10-05_total_visits_bar.png")
        self.assertFalse(self.c("analytics.create_plot", time_min="2023-10-01", time_max="2023-10-05", value_to_plot="total_visits")["ok"])
        self.assertEqual(self.e.state()["plots_data"]["file_paths"], [r["result"]])
        self.assertEqual(self.c("analytics.total_visits_count", time_min="2023-12-01", time_max="2023-11-01")["result"], {})


if __name__ == "__main__":
    unittest.main()
