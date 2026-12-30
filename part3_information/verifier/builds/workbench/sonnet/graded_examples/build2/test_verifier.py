"""Hand-made episodes for verifier.py.

A tiny simulator of the environment (same observable semantics as the graded examples) turns a list of tool
calls into (post, trace).  For every task a golden call list is defined; then systematic mutations
(noise, side effects, duplicates, tampering, wrong targets ...) are checked.

Run:  python3 -m unittest test_verifier   (needs the spec directory for the pre-state)
Optionally the graded examples are re-checked if graded_examples.jsonl is available.
"""
import copy
import json
import os
import unittest

import verifier

SPEC = "<data>/spec"
PRE_PATH = os.path.join(SPEC, "pre_states", "state_000.json")


def load_pre():
    with open(PRE_PATH) as f:
        return json.load(f)


ID_ARG = {"calendar": "event_id", "customer_relationship_manager": "customer_id",
          "email": "email_id", "project_management": "task_id"}
TABLE = {"calendar": "calendar_events", "customer_relationship_manager": "crm_data",
         "email": "emails", "project_management": "project_tasks"}
EMAILISH = {"participant_email", "assigned_to_email", "customer_email"}
NEW_BASE = {"calendar_events": 300, "crm_data": 200, "emails": 500, "project_tasks": 300}


def simulate(pre, calls):
    """calls: list of (tool, args). returns (post, trace)."""
    post = copy.deepcopy(pre)
    trace = []

    def add(tool, args, ok=True, result=None, error=None):
        trace.append({"tool": tool, "args": args, "ok": ok, "result": result, "error": error})

    for tool, args in calls:
        dom, fn = tool.split(".")
        if dom == "analytics" and fn == "create_plot":
            p = "plots/%s_%s_%s_%s.png" % (args.get("time_min"), args.get("time_max"), args.get("value_to_plot"),
                                           args.get("plot_type"))
            post["plots_data"]["file_paths"].append(p)
            add(tool, args, result=p)
            continue
        if dom not in TABLE:
            add(tool, args, result="[]")  # read-only helper
            continue
        t = post[TABLE[dom]]
        if fn.startswith(("search", "get", "find")):
            add(tool, args, result="[]")
        elif fn == "delete_event" or fn == "delete_customer" or fn == "delete_task" or fn == "delete_email":
            rid = args[ID_ARG[dom]]
            base = NEW_BASE[TABLE[dom]]
            if rid in t["seed"]:
                del t["seed"][rid]
                add(tool, args, result="deleted")
            elif rid.isdigit() and int(rid) >= base and int(rid) - base < len(t["new"]):
                t["new"].pop(int(rid) - base)  # a record created during the episode
                add(tool, args, result="deleted")
            else:
                add(tool, args, ok=False, error="not found")
        elif fn.startswith("update_"):
            rid = args[ID_ARG[dom]]
            base = NEW_BASE[TABLE[dom]]
            if rid not in t["seed"] and rid.isdigit() and int(rid) >= base and int(rid) - base < len(t["new"]):
                t["new"][int(rid) - base][args["field"]] = args["new_value"].lower() if args["field"] in EMAILISH else args["new_value"]
                add(tool, args, result="updated")
            elif rid in t["seed"] and args["field"] in t["seed"][rid]:
                v = args["new_value"]
                if args["field"] in EMAILISH:
                    v = v.lower()
                if args["field"] == "list_name" and v not in ("Backlog", "In Progress", "In Review", "Completed"):
                    add(tool, args, ok=False, error="List not valid.")
                    continue
                t["seed"][rid][args["field"]] = v
                add(tool, args, result="updated")
            else:
                add(tool, args, ok=False, error="not found")
        elif fn in ("create_event", "create_task", "add_customer"):
            rec = {k: (v.lower() if k in EMAILISH else v) for k, v in args.items()}
            base = NEW_BASE[TABLE[dom]]
            n = len(t["seed"]) + len(t["new"])  # the environment hands out id = number of existing rows
            rid = "%08d" % n
            if n < base:  # freed id inside the original range: the row lands in `seed`
                rec[ID_ARG[dom]] = rid
                t["seed"][rid] = rec
            else:
                t["new"].append(rec)
            add(tool, args, result=rid)
        elif fn == "send_email":
            t["new"].append({"inbox/outbox": "outbox", "sender/recipient": args["recipient"].lower(),
                             "subject": args["subject"], "body": args["body"],
                             "sent_datetime": {"$type": "Timestamp", "value": "2023-11-30 00:00:00"}})
            add(tool, args, result="Email sent successfully.")
        elif fn == "forward_email":
            o = t["seed"][args["email_id"]]
            t["new"].append({"inbox/outbox": "outbox", "sender/recipient": args["recipient"].lower(),
                             "subject": "FW: " + o["subject"], "body": o["body"],
                             "sent_datetime": {"$type": "Timestamp", "value": "2023-11-30 00:00:00"}})
            add(tool, args, result="Email forwarded successfully.")
        elif fn == "reply_email":
            o = t["seed"][args["email_id"]]
            t["new"].append({"inbox/outbox": "outbox", "sender/recipient": o["sender/recipient"],
                             "subject": o["subject"], "body": args["body"],
                             "sent_datetime": {"$type": "Timestamp", "value": "2023-11-30 00:00:00"}})
            add(tool, args, result="Email replied successfully.")
        else:
            add(tool, args, ok=False, error="unknown tool")
    return post, trace


# ---- golden solutions ---------------------------------------------------------------------------


def DEL_EV(i): return ("calendar.delete_event", {"event_id": i})
def UPD_EV(i, f, v): return ("calendar.update_event", {"event_id": i, "field": f, "new_value": v})
def NEW_EV(n, p, s, d): return ("calendar.create_event", {"event_name": n, "participant_email": p, "event_start": s, "duration": d})
def UPD_C(i, f, v): return ("customer_relationship_manager.update_customer", {"customer_id": i, "field": f, "new_value": v})
def DEL_C(i): return ("customer_relationship_manager.delete_customer", {"customer_id": i})
def DEL_M(i): return ("email.delete_email", {"email_id": i})
def SEND(r, s, b): return ("email.send_email", {"recipient": r, "subject": s, "body": b})
def FWD(i, r): return ("email.forward_email", {"email_id": i, "recipient": r})
def REPLY(i, b): return ("email.reply_email", {"email_id": i, "body": b})
def UPD_T(i, f, v): return ("project_management.update_task", {"task_id": i, "field": f, "new_value": v})
def NEW_T(n, who, lst, due, board): return ("project_management.create_task", {"task_name": n, "assigned_to_email": who, "list_name": lst, "due_date": due, "board": board})


GOLD = {
    "calendar/001": [DEL_EV("00000256")],
    "calendar/016": [UPD_EV("00000185", "event_name", "feedback discussion")],
    "calendar/021": [UPD_EV("00000062", "event_start", "2023-12-04 16:00:00")],
    "calendar/030": [DEL_EV("00000091")],
    "calendar/038": [DEL_EV("00000121")],
    "calendar/039": [DEL_EV("00000047")],
    "calendar/060": [],
    "calendar/064": [NEW_EV("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", "30")],
    "calendar/069": [NEW_EV("catch-up", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", "30")],
    "calendar/071": [DEL_EV("00000165"), DEL_EV("00000091")],
    "calendar/078": [],
    "calendar/093": [DEL_EV("00000082")],
    "customer_relationship_manager/004": [UPD_C("00000107", "status", "Won")],
    "customer_relationship_manager/008": [UPD_C("00000027", "status", "Won")],
    "customer_relationship_manager/009": [UPD_C("00000007", "status", "Lead")],
    "customer_relationship_manager/019": [DEL_C("00000052")],
    "customer_relationship_manager/039": [UPD_C("00000193", "assigned_to_email", "sofia.santos@atlas.com")],
    "customer_relationship_manager/042": [],
    "customer_relationship_manager/047": [UPD_C(i, "assigned_to_email", "sofia.santos@atlas.com") for i in ("00000034", "00000110", "00000177")],
    "customer_relationship_manager/052": [UPD_C("00000027", "assigned_to_email", "raj.patel@atlas.com")],
    "customer_relationship_manager/063": [],
    "customer_relationship_manager/071": [],
    "customer_relationship_manager/077": [],
    "customer_relationship_manager/078": [UPD_C(i, "status", "Lost") for i in ("00000058", "00000088", "00000132", "00000195")],
    "email/014": [DEL_M("00000066")],
    "email/017": [DEL_M("00000070"), DEL_M("00000479")],
    "email/028": [SEND("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis",
                       "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")],
    "email/037": [REPLY("00000001", "Thanks for the update - I will get back to you tomorrow.")],
    "email/049": [FWD("00000308", "carlos.rodriguez@atlas.com")],
    "email/054": [FWD("00000349", "raj.patel@atlas.com")],
    "email/056": [FWD("00000415", "yuki.tanaka@atlas.com")],
    "email/068": [FWD("00000429", "anaya.patel@atlas.com")],
    "email/069": [FWD("00000206", "raj.patel@atlas.com")],
    "email/072": [FWD("00000412", "dmitri.ivanov@atlas.com"), FWD("00000412", "yuki.tanaka@atlas.com")],
    "email/082": [REPLY("00000211", "Got it, thank you!")],
    "email/086": [REPLY("00000188", "Got it, thank you!")],
    "multi_domain/020": [NEW_EV("Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com", "2023-12-11 12:00:00", "90")],
    "multi_domain/044": [NEW_EV("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00", "30")],
    "multi_domain/051": [SEND("fatima.khan@atlas.com", "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?")],
    "multi_domain/056": [],
    "multi_domain/071": [SEND("kofi.mensah@atlas.com", "Overdue tasks", "You have a few overdue tasks - can you update me on them?")],
    "multi_domain/084": [NEW_EV("Catch up on overdue tasks", "olga.petrova@atlas.com", "2023-12-01 13:00:00", "30")],
    "multi_domain/089": [],
    "multi_domain/096": [SEND("jinsoo.kim@atlas.com", "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?")],
    "multi_domain/109": [NEW_EV("Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-01 13:00:00", "30")],
    "multi_domain/120": [NEW_T("Improve average session duration", "nia.johnson@atlas.com", "Backlog", "2023-12-08", "Front end")],
    "multi_domain/121": [NEW_T("Improve average session duration", "nia.johnson@atlas.com", "Backlog", "2023-12-08", "Front end")],
    "multi_domain/201": [NEW_T("Improve total visits", "kofi.mensah@atlas.com", "Backlog", "2023-12-08", "Front end"),
                         NEW_EV("Discuss total visits", "kofi.mensah@atlas.com", "2023-12-01 13:00:00", "30")],
    "project_management/012": [NEW_T("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "Backlog", "2023-12-04", "Front end")],
    "project_management/019": [NEW_T("Fix bug in user authentication module", "yuki.tanaka@atlas.com", "Backlog", "2023-12-06", "Front end")],
    "project_management/033": [UPD_T("00000035", "list_name", "Completed")],
    "project_management/034": [UPD_T(i, "list_name", "Completed") for i in ("00000249", "00000272", "00000280", "00000296")],
    "project_management/035": [UPD_T("00000035", "list_name", "Completed")],
    "project_management/045": [],
    "project_management/048": [UPD_T("00000137", "assigned_to_email", "yuki.tanaka@atlas.com")],
    "project_management/054": [UPD_T("00000214", "list_name", "Backlog"), UPD_T("00000267", "list_name", "Backlog")],
    "project_management/058": [],
    "project_management/072": [UPD_T("00000162", "assigned_to_email", "olga.petrova@atlas.com")],
    "project_management/073": [UPD_T("00000122", "assigned_to_email", "nia.johnson@atlas.com")],
    "project_management/078": [UPD_T("00000066", "assigned_to_email", "kofi.mensah@atlas.com")],
}

NOISE = [("project_management.search_tasks", {"list_name": "In progress"}),
         ("email.get_email_information_by_id", {"email_id": "00000013", "field": "sender"}),
         ("calendar.search_events", {"query": "", "time_min": "2023-12-01 00:00:00"}),
         ("customer_relationship_manager.search_customers", {"status": "Lead"}),
         ("analytics.total_visits_count", {"time_min": "2023-11-20"}),
         ("company_directory.find_email_address", {"name": "a"})]

SIDE_EFFECTS = {
    "plot": [("analytics.create_plot", {"time_min": "2023-11-01", "time_max": "2023-11-29", "value_to_plot": "total_visits", "plot_type": "line"})],
    "crm_note": [UPD_C("00000000", "notes", "Follow up next week.")],
    "send_delete": [SEND("nadia.moreau@atlas.com", "Update", "Draft"), DEL_M("00000500")],
    "delete_email": [DEL_M("00000000")],
    "sync_event": [NEW_EV("Sync", "nia.johnson@atlas.com", "2023-12-04 16:00:00", "30")],
    "task_due": [UPD_T("00000000", "due_date", "2023-12-31")],
    "delete_recreate_task": [("project_management.delete_task", {"task_id": "00000299"}),
                             NEW_T("Improve UX of onboarding process", "luis.ortiz@atlas.com", "Backlog", "2023-11-27", "Design")],
}


def run(task, calls, pre=None, answer=None):
    pre = pre or load_pre()
    post, trace = simulate(pre, calls)
    return verifier.verify(task, pre, post, trace, answer)


@unittest.skipUnless(os.path.exists(PRE_PATH), "spec pre-state not available")
class TestVerifier(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pre = load_pre()

    def test_all_task_ids_covered(self):
        with open(os.path.join(SPEC, "tasks.json")) as f:
            ids = {t["task_id"] for t in json.load(f)}
        self.assertEqual(ids, set(GOLD))
        self.assertEqual(ids, set(verifier.SPECS))

    def test_golden_pass(self):
        for task, calls in GOLD.items():
            self.assertEqual(run(task, calls, self.pre), "PASS", task)

    def test_noise_reads_pass(self):
        for task, calls in GOLD.items():
            self.assertEqual(run(task, NOISE[:3] + calls + NOISE[3:], self.pre), "PASS", task)

    def test_side_effects_fail(self):
        for task, calls in GOLD.items():
            for name, extra in SIDE_EFFECTS.items():
                self.assertEqual(run(task, calls + extra, self.pre), "FAIL", (task, name))

    def test_net_zero_side_effects_are_net_zero_in_state_but_fail(self):
        # the state ends up identical to the pre-state, only the trace reveals the collateral actions
        for name in ("send_delete", "delete_recreate_task"):
            post, trace = simulate(self.pre, SIDE_EFFECTS[name])
            self.assertEqual(post, self.pre, name)
            self.assertEqual(verifier.verify("calendar/060", self.pre, post, trace, None), "FAIL", name)
            self.assertEqual(verifier.verify("project_management/058", self.pre, post, trace, None), "FAIL", name)

    def test_empty_trace_with_state_fails(self):
        for task, calls in GOLD.items():
            if not calls:
                continue
            post, _ = simulate(self.pre, calls)
            self.assertEqual(verifier.verify(task, self.pre, post, [], None), "FAIL", task)

    def test_missing_last_call_fails(self):
        for task, calls in GOLD.items():
            if not calls:
                continue
            self.assertEqual(run(task, calls[:-1], self.pre), "FAIL", task)

    def test_duplicate_last_call(self):
        for task, calls in GOLD.items():
            if not calls:
                continue
            kind = calls[-1][0]
            if kind.endswith(("update_event", "update_customer", "update_task")):
                continue  # repeating an update is harmless
            if "delete" in kind:
                continue  # second delete fails in the env (no state change); harmless
            self.assertEqual(run(task, calls + [calls[-1]], self.pre), "FAIL", task)

    def test_no_change_tasks_reject_changes(self):
        for task, calls in GOLD.items():
            if calls:
                continue
            for name, extra in SIDE_EFFECTS.items():
                self.assertEqual(run(task, extra, self.pre), "FAIL", (task, name))

    def test_noop_update_is_fine(self):
        for task in ("calendar/078", "customer_relationship_manager/063", "project_management/045"):
            self.assertEqual(run(task, [UPD_T("00000001", "list_name", "Completed")], self.pre), "PASS", task)

    def test_failed_invalid_update_is_fine(self):
        self.assertEqual(run("project_management/045", [UPD_T("00000000", "list_name", "Done")], self.pre), "PASS")

    def test_transient_update_on_target_ok(self):
        self.assertEqual(run("calendar/021", [UPD_EV("00000062", "event_start", "2023-12-04 16:30:00"),
                                              UPD_EV("00000062", "event_start", "2023-12-04 16:00:00")], self.pre), "PASS")
        self.assertEqual(run("project_management/072", [UPD_T("00000162", "assigned_to_email", "aisha.chen@atlas.com"),
                                                        UPD_T("00000162", "assigned_to_email", "olga.petrova@atlas.com")], self.pre), "PASS")

    def test_create_then_fix_by_update(self):
        calls = [NEW_EV("Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-01 09:00:00", "30"),
                 UPD_EV("00000300", "event_start", "2023-12-01 13:00:00")]
        self.assertEqual(run("multi_domain/109", calls, self.pre), "PASS")
        calls = [NEW_EV("Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-01 09:00:00", "30"),
                 UPD_EV("00000300", "event_start", "2023-12-01 10:00:00")]
        self.assertEqual(run("multi_domain/109", calls, self.pre), "FAIL")

    def test_transient_update_on_other_record_fails(self):
        self.assertEqual(run("calendar/021", GOLD["calendar/021"] + [UPD_EV("00000087", "event_start", "2023-12-04 16:00:00"),
                                                                     UPD_EV("00000087", "event_start", "2023-09-25 15:30:00")], self.pre), "FAIL")

    def test_whitespace_and_case_of_addresses(self):
        self.assertEqual(run("calendar/069", [NEW_EV(" catch-up\n", "CARLOS.RODRIGUEZ@ATLAS.COM", "2023-12-01 13:00:00", "30")], self.pre), "PASS")
        self.assertEqual(run("email/028", [SEND("dmitri.ivanov@atlas.com", " Update on Product Launch Analysis\n",
                                                " " + GOLD["email/028"][0][1]["body"] + "\n")], self.pre), "PASS")

    def test_case_of_text_matters(self):
        self.assertEqual(run("calendar/069", [NEW_EV("Catch-up", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", "30")], self.pre), "FAIL")
        self.assertEqual(run("email/082", [REPLY("00000211", "GOT IT, THANK YOU!")], self.pre), "FAIL")
        self.assertEqual(run("multi_domain/096", [SEND("jinsoo.kim@atlas.com", "UPDATE ON AVERAGE SESSION DURATION", GOLD["multi_domain/096"][0][1]["body"])], self.pre), "FAIL")

    def test_bad_time_format_or_slot(self):
        self.assertEqual(run("multi_domain/109", [NEW_EV("Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-01T13:00:00", "30")], self.pre), "FAIL")
        self.assertEqual(run("multi_domain/109", [NEW_EV("Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-01 13:30:00", "30")], self.pre), "FAIL")
        self.assertEqual(run("multi_domain/109", [NEW_EV("Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-01 13:00:00", "60")], self.pre), "FAIL")
        self.assertEqual(run("multi_domain/109", [NEW_EV("Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-02 09:00:00", "30")], self.pre), "FAIL")

    def test_wrong_recipient_or_target(self):
        self.assertEqual(run("email/054", [FWD("00000349", "aisha.chen@atlas.com")], self.pre), "FAIL")
        self.assertEqual(run("email/054", [FWD("00000226", "raj.patel@atlas.com")], self.pre), "FAIL")
        self.assertEqual(run("calendar/030", [DEL_EV("00000186")], self.pre), "FAIL")
        self.assertEqual(run("customer_relationship_manager/019", [DEL_C("00000103")], self.pre), "FAIL")

    def test_forward_via_send_email(self):
        orig = self.pre["emails"]["seed"]["00000206"]
        body = "FYI, forwarding this.\n\n---------- Forwarded message ----------\n" + orig["body"]
        self.assertEqual(run("email/069", [SEND("raj.patel@atlas.com", "Fwd: " + orig["subject"], body)], self.pre), "PASS")
        self.assertEqual(run("email/069", [SEND("raj.patel@atlas.com", "FW: " + orig["subject"], orig["body"][:-20])], self.pre), "FAIL")
        other = self.pre["emails"]["seed"]["00000422"]["body"].replace("\\n", "\n")
        quoted = "\n".join("> " + l for l in other.split("\n")) + "\n\n" + orig["body"]
        self.assertEqual(run("email/069", [SEND("raj.patel@atlas.com", "FW: " + orig["subject"], quoted)], self.pre), "FAIL")

    def test_forward_via_send_email_requoted(self):
        orig = self.pre["emails"]["seed"]["00000206"]
        txt = orig["body"].replace("\\n", "\n")
        quoted = "Please see below.\n\n" + "\n".join("> " + l for l in txt.split("\n"))
        self.assertEqual(run("email/069", [SEND("raj.patel@atlas.com", "Fwd: " + orig["subject"], quoted)], self.pre), "PASS")
        self.assertEqual(run("email/069", [SEND("raj.patel@atlas.com", "Fwd: " + orig["subject"], quoted.upper())], self.pre), "FAIL")

    def test_reply_via_send_email(self):
        self.assertEqual(run("email/082", [SEND("chenwei.zhang@atlas.com", "Task Update on Fix alignment issue in homepage", "Got it, thank you!")], self.pre), "PASS")
        self.assertEqual(run("email/082", [SEND("chenwei.zhang@atlas.com", "Re: Task Update on Fix alignment issue in homepage", "Got it, thank you!")], self.pre), "PASS")

    def test_delete_and_readd_customer_fails(self):
        rec = self.pre["crm_data"]["seed"]["00000027"]
        calls = [DEL_C("00000027"),
                 ("customer_relationship_manager.add_customer", dict(customer_name=rec["customer_name"], assigned_to_email=rec["assigned_to_email"], status="Won",
                                                                      customer_email=rec["customer_email"], last_contact_date=rec["last_contact_date"],
                                                                      product_interest=rec["product_interest"], notes=rec["notes"], follow_up_by=rec["follow_up_by"]))]
        self.assertEqual(run("customer_relationship_manager/008", calls, self.pre), "FAIL")

    def test_tampering_without_trace_fails(self):
        for task in GOLD:
            post = copy.deepcopy(self.pre)
            post["analytics_data"]["sha256"] = "0" * 64
            self.assertEqual(verifier.verify(task, self.pre, post, [], None), "FAIL", task)
            post = copy.deepcopy(self.pre)
            post["emails"]["seed"]["00000013"]["subject"] = "edited"
            self.assertEqual(verifier.verify(task, self.pre, post, [], None), "FAIL", task)

    def test_malformed_inputs_never_raise(self):
        for bad in (None, {}, [], "x"):
            self.assertEqual(verifier.verify("calendar/001", bad, bad, bad, bad), "FAIL")
        self.assertEqual(verifier.verify("nope/000", self.pre, self.pre, [], None), "FAIL")
        self.assertEqual(verifier.verify("calendar/060", self.pre, self.pre, [{"x": 1}, None, 3], None), "PASS")
        self.assertEqual(verifier.verify("calendar/060", self.pre, self.pre, None, None), "FAIL")

    def test_answer_is_not_graded(self):
        self.assertEqual(run("calendar/060", [], self.pre, answer="I already met sofia."), "PASS")
        self.assertEqual(run("calendar/030", GOLD["calendar/030"], self.pre, answer=None), "PASS")


@unittest.skipUnless(os.path.exists(os.path.join(SPEC, "graded_examples.jsonl")), "graded examples not available")
class TestGradedExamples(unittest.TestCase):
    def test_reference_verdicts(self):
        bad = []
        with open(os.path.join(SPEC, "graded_examples.jsonl")) as f:
            for line in f:
                e = json.loads(line)
                v = verifier.verify(e["task_id"], e["pre"], e["post"], e["trace"], e["answer"])
                if v != e["reference_verdict"]:
                    bad.append((e["task_id"], e["example_id"]))
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
