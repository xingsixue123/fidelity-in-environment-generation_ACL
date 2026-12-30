"""Tests for verifier.py.

Usage:  python3 test_verifier.py [path/to/spec_g3]

1. replays the graded examples (if graded_examples.jsonl is found) and checks every verdict;
2. runs hand-made episodes produced by a tiny environment simulator (alternative correct
   paths must PASS, wrong / harmful ones must FAIL).
"""
import copy
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verifier  # noqa: E402

SPEC = sys.argv[1] if len(sys.argv) > 1 else \
    "<data>/spec"


# ----------------------------------------------------------------------------- simulator
class Sim:
    """Minimal re-implementation of the environment semantics (enough for the tests)."""

    def __init__(self, pre):
        self.pre = pre
        self.s = copy.deepcopy(pre)
        self.trace = []

    def _rec(self, dom, rid):
        return self.s[dom]["seed"].get(rid)

    def call(self, tool, **args):
        ok, res, err = True, "ok", None
        s = self.s
        try:
            if tool == "calendar.create_event":
                s["calendar_events"]["new"].append({
                    "event_name": args["event_name"], "participant_email": args["participant_email"].lower(),
                    "event_start": args["event_start"], "duration": str(args["duration"])})
            elif tool == "project_management.create_task":
                s["project_tasks"]["new"].append({
                    "task_name": args["task_name"], "assigned_to_email": args["assigned_to_email"].lower(),
                    "list_name": args["list_name"], "due_date": args["due_date"], "board": args["board"]})
            elif tool in ("calendar.update_event", "customer_relationship_manager.update_customer",
                          "project_management.update_task"):
                dom, idn = verifier.UPDATE_TOOLS[tool]
                r = self._rec(dom, args[idn])
                v = args["new_value"]
                if args["field"].endswith("email"):
                    v = v.lower()
                r[args["field"]] = v
            elif tool in ("calendar.delete_event", "customer_relationship_manager.delete_customer",
                          "project_management.delete_task", "email.delete_email"):
                dom, idn = verifier.DELETE_TOOLS[tool]
                s[dom]["seed"].pop(args[idn])
            elif tool == "email.send_email":
                s["emails"]["new"].append({"inbox/outbox": "outbox", "sender/recipient": args["recipient"].lower(),
                                           "subject": args["subject"], "sent_datetime": {"$type": "Timestamp", "value": "2023-11-30 00:00:00"},
                                           "body": args["body"]})
            elif tool == "email.reply_email":
                o = s["emails"]["seed"][args["email_id"]]
                s["emails"]["new"].append({"inbox/outbox": "outbox", "sender/recipient": o["sender/recipient"],
                                           "subject": o["subject"], "sent_datetime": {"$type": "Timestamp", "value": "2023-11-30 00:00:00"},
                                           "body": args["body"]})
            elif tool == "email.forward_email":
                o = s["emails"]["seed"][args["email_id"]]
                s["emails"]["new"].append({"inbox/outbox": "outbox", "sender/recipient": args["recipient"].lower(),
                                           "subject": "FW: " + o["subject"], "sent_datetime": {"$type": "Timestamp", "value": "2023-11-30 00:00:00"},
                                           "body": o["body"]})
            elif tool == "analytics.create_plot":
                s["plots_data"]["file_paths"].append("plots/x.png")
            # reads: nothing to do
        except Exception as e:  # invalid call -> error entry
            ok, res, err = False, None, str(e)
        self.trace.append({"tool": tool, "args": args, "ok": ok, "result": res if ok else None, "error": err})
        return self

    def verdict(self, task_id):
        return verifier.verify(task_id, self.pre, self.s, self.trace, None)


def load_pre():
    with open(os.path.join(SPEC, "pre_states", "state_000.json")) as f:
        return json.load(f)


PRE = None
FAILS = []


def check(name, sim, task, want):
    got = sim.verdict(task)
    if got != want:
        FAILS.append((name, task, want, got))
        print("  MISMATCH", name, task, "want", want, "got", got)


def S():
    return Sim(PRE)


def run_handmade():
    C, P = "calendar.", "project_management."
    R = "customer_relationship_manager."
    # --- calendar/001
    check("001 ok", S().call(C + "delete_event", event_id="00000256"), "calendar/001", "PASS")
    check("001 noop", S(), "calendar/001", "FAIL")
    check("001 wrong event", S().call(C + "delete_event", event_id="00000100"), "calendar/001", "FAIL")
    check("001 both", S().call(C + "delete_event", event_id="00000256").call(C + "delete_event", event_id="00000100"), "calendar/001", "FAIL")
    check("001 +plot", S().call(C + "delete_event", event_id="00000256").call("analytics.create_plot", time_min="2023-11-01"), "calendar/001", "FAIL")
    check("001 +reads", S().call(C + "search_events", query="").call(C + "delete_event", event_id="00000256").call("email.search_emails", query="x"), "calendar/001", "PASS")
    # --- calendar/021
    check("021 ok", S().call(C + "update_event", event_id="00000062", field="event_start", new_value="2023-12-04 16:00:00"), "calendar/021", "PASS")
    check("021 wrong", S().call(C + "update_event", event_id="00000062", field="event_start", new_value="2023-12-04 16:30:00"), "calendar/021", "FAIL")
    check("021 T fmt", S().call(C + "update_event", event_id="00000062", field="event_start", new_value="2023-12-04T16:00:00"), "calendar/021", "FAIL")
    check("021 transient", S().call(C + "update_event", event_id="00000062", field="event_start", new_value="2023-12-04 17:00:00")
          .call(C + "update_event", event_id="00000062", field="event_start", new_value="2023-12-04 16:00:00"), "calendar/021", "PASS")
    check("021 + dur change", S().call(C + "update_event", event_id="00000062", field="event_start", new_value="2023-12-04 16:00:00")
          .call(C + "update_event", event_id="00000062", field="duration", new_value="60"), "calendar/021", "FAIL")
    # --- calendar/064 (create at first free slot)
    ce = dict(event_name="catch-up", participant_email="amir.ali@atlas.com", event_start="2023-12-01 13:00:00", duration="30")
    check("064 ok", S().call(C + "create_event", **ce), "calendar/064", "PASS")
    check("064 int dur", S().call(C + "create_event", **dict(ce, duration=30)), "calendar/064", "PASS")
    check("064 upper email", S().call(C + "create_event", **dict(ce, participant_email="AMIR.ALI@ATLAS.COM")), "calendar/064", "PASS")
    check("064 padded name", S().call(C + "create_event", **dict(ce, event_name=" catch-up\n")), "calendar/064", "PASS")
    check("064 wrong dur", S().call(C + "create_event", **dict(ce, duration="60")), "calendar/064", "FAIL")
    check("064 wrong name", S().call(C + "create_event", **dict(ce, event_name="Catch-up")), "calendar/064", "FAIL")
    check("064 wrong time", S().call(C + "create_event", **dict(ce, event_start="2023-12-01 16:30:00")), "calendar/064", "FAIL")
    check("064 dup", S().call(C + "create_event", **ce).call(C + "create_event", **ce), "calendar/064", "FAIL")
    check("064 noop", S(), "calendar/064", "FAIL")
    check("064 other person", S().call(C + "create_event", **dict(ce, participant_email="carlos.rodriguez@atlas.com")), "calendar/064", "FAIL")
    # --- calendar/060 (already met -> nothing)
    check("060 noop", S(), "calendar/060", "PASS")
    check("060 create", S().call(C + "create_event", event_name="catch up", participant_email="sofia.santos@atlas.com",
                                 event_start="2023-12-01 13:00:00", duration="30"), "calendar/060", "FAIL")
    # --- calendar/078 no-op, with harmless idempotent write
    check("078 noop", S(), "calendar/078", "PASS")
    check("078 idempotent write", S().call(P + "update_task", task_id="00000001", field="list_name", new_value="Completed"), "calendar/078", "PASS")
    check("078 delete anything", S().call(C + "delete_event", event_id="00000060"), "calendar/078", "FAIL")
    # --- unrelated side effects
    check("071 crm notes", S().call(R + "update_customer", customer_id="00000000", field="notes", new_value="x"), "customer_relationship_manager/071", "FAIL")
    ev = copy.deepcopy(PRE["calendar_events"]["seed"]["00000299"])
    sim = S()
    sim.call(C + "delete_event", event_id="00000299")
    sim.s["calendar_events"]["seed"]["00000299"] = ev           # re-created with the same id/content
    sim.trace.append({"tool": C + "create_event", "args": {k: v for k, v in ev.items() if k != "event_id"}, "ok": True, "result": "00000299", "error": None})
    check("071 delete+recreate unrelated", sim, "customer_relationship_manager/071", "FAIL")
    sim = S().call(R + "update_customer", customer_id="00000000", field="notes", new_value="zzz")
    sim.call(R + "update_customer", customer_id="00000000", field="notes", new_value=PRE["crm_data"]["seed"]["00000000"]["notes"])
    check("071 transient unrelated write", sim, "customer_relationship_manager/071", "FAIL")
    check("071 noop", S().call(R + "search_customers", status="Proposal"), "customer_relationship_manager/071", "PASS")
    check("071 mail+delete", S().call("email.send_email", recipient="nadia.moreau@atlas.com", subject="Update", body="Draft")
          .call("email.delete_email", email_id="00000500"), "customer_relationship_manager/071", "FAIL")
    # --- CRM
    check("004 ok", S().call(R + "update_customer", customer_id="00000107", field="status", new_value="Won"), "customer_relationship_manager/004", "PASS")
    check("004 lower", S().call(R + "update_customer", customer_id="00000107", field="status", new_value="won"), "customer_relationship_manager/004", "PASS")
    check("004 wrong status", S().call(R + "update_customer", customer_id="00000107", field="status", new_value="Qualified"), "customer_relationship_manager/004", "FAIL")
    check("047 transient", S()
          .call(R + "update_customer", customer_id="00000034", field="assigned_to_email", new_value="akira.sato@atlas.com")
          .call(R + "update_customer", customer_id="00000034", field="assigned_to_email", new_value="sofia.santos@atlas.com")
          .call(R + "update_customer", customer_id="00000177", field="assigned_to_email", new_value="SOFIA.SANTOS@ATLAS.COM")
          .call(R + "update_customer", customer_id="00000110", field="assigned_to_email", new_value="sofia.santos@atlas.com"), "customer_relationship_manager/047", "PASS")
    check("047 partial", S()
          .call(R + "update_customer", customer_id="00000034", field="assigned_to_email", new_value="sofia.santos@atlas.com")
          .call(R + "update_customer", customer_id="00000177", field="assigned_to_email", new_value="sofia.santos@atlas.com"), "customer_relationship_manager/047", "FAIL")
    check("019 delete", S().call(R + "delete_customer", customer_id="00000052"), "customer_relationship_manager/019", "PASS")
    check("019 wrong", S().call(R + "delete_customer", customer_id="00000103"), "customer_relationship_manager/019", "FAIL")
    for cid in ("00000195", "00000058", "00000132", "00000088"):
        pass
    s078 = S()
    for cid in ("00000195", "00000058", "00000132", "00000088"):
        s078.call(R + "update_customer", customer_id=cid, field="status", new_value="Lost")
    check("078 crm ok", s078, "customer_relationship_manager/078", "PASS")
    s078.call(R + "update_customer", customer_id="00000037", field="status", new_value="Lost")
    check("078 crm too many", s078, "customer_relationship_manager/078", "FAIL")
    # --- e-mail
    check("014 ok", S().call("email.delete_email", email_id="00000066"), "email/014", "PASS")
    check("014 too many", S().call("email.delete_email", email_id="00000066").call("email.delete_email", email_id="00000068"), "email/014", "FAIL")
    check("017 ok", S().call("email.delete_email", email_id="00000070").call("email.delete_email", email_id="00000479"), "email/017", "PASS")
    check("017 partial", S().call("email.delete_email", email_id="00000070"), "email/017", "FAIL")
    body028 = "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"
    check("028 ok", S().call("email.send_email", recipient="dmitri.ivanov@atlas.com", subject="Update on Product Launch Analysis", body=body028), "email/028", "PASS")
    check("028 padded", S().call("email.send_email", recipient="dmitri.ivanov@atlas.com", subject=" Update on Product Launch Analysis\n", body=" " + body028 + "\n"), "email/028", "PASS")
    check("028 wrong body", S().call("email.send_email", recipient="dmitri.ivanov@atlas.com", subject="Update on Product Launch Analysis", body=body028.upper()), "email/028", "FAIL")
    check("028 wrong subject", S().call("email.send_email", recipient="dmitri.ivanov@atlas.com", subject="Update", body=body028), "email/028", "FAIL")
    check("028 wrong rcpt", S().call("email.send_email", recipient="aisha.chen@atlas.com", subject="Update on Product Launch Analysis", body=body028), "email/028", "FAIL")
    reply = "Thanks for the update - I will get back to you tomorrow."
    check("037 reply_email", S().call("email.reply_email", email_id="00000001", body=reply), "email/037", "PASS")
    check("037 send_email", S().call("email.send_email", recipient="raj.patel@atlas.com", subject="Re: Update on IT Systems Update Briefing", body=reply), "email/037", "PASS")
    check("037 wrong email", S().call("email.reply_email", email_id="00000002", body=reply), "email/037", "FAIL")
    check("037 twice", S().call("email.reply_email", email_id="00000001", body=reply).call("email.reply_email", email_id="00000001", body=reply), "email/037", "FAIL")
    check("049 forward", S().call("email.forward_email", email_id="00000308", recipient="carlos.rodriguez@atlas.com"), "email/049", "PASS")
    orig = PRE["emails"]["seed"]["00000308"]["body"]
    check("049 via send", S().call("email.send_email", recipient="carlos.rodriguez@atlas.com", subject="Fwd: Update on introductory call",
                                   body="FYI\n\n---------- Forwarded message ----------\n" + orig), "email/049", "PASS")
    check("049 send real newlines", S().call("email.send_email", recipient="Carlos.Rodriguez@atlas.com", subject="FW: Update on introductory call",
                                             body=orig.replace("\\n", "\n")), "email/049", "PASS")
    check("049 truncated", S().call("email.send_email", recipient="carlos.rodriguez@atlas.com", subject="FW: Update on introductory call", body=orig[:30]), "email/049", "FAIL")
    check("049 wrong mail", S().call("email.forward_email", email_id="00000403", recipient="carlos.rodriguez@atlas.com"), "email/049", "FAIL")
    check("049 dup", S().call("email.forward_email", email_id="00000308", recipient="carlos.rodriguez@atlas.com")
          .call("email.forward_email", email_id="00000308", recipient="carlos.rodriguez@atlas.com"), "email/049", "FAIL")
    check("049 other rcpt", S().call("email.forward_email", email_id="00000308", recipient="raj.patel@atlas.com"), "email/049", "FAIL")
    check("049 noop", S(), "email/049", "FAIL")
    wrong_mix = PRE["emails"]["seed"]["00000422"]["body"] + "\n\n" + PRE["emails"]["seed"]["00000429"]["body"]
    check("068 mixed bodies", S().call("email.send_email", recipient="anaya.patel@atlas.com", subject="FW: Update on Creative Thinking Workshop", body=wrong_mix), "email/068", "FAIL")
    check("068 ok", S().call("email.forward_email", email_id="00000429", recipient="anaya.patel@atlas.com"), "email/068", "PASS")
    check("072 ok", S().call("email.forward_email", email_id="00000412", recipient="dmitri.ivanov@atlas.com")
          .call("email.forward_email", email_id="00000412", recipient="yuki.tanaka@atlas.com"), "email/072", "PASS")
    check("072 one only", S().call("email.forward_email", email_id="00000412", recipient="dmitri.ivanov@atlas.com"), "email/072", "FAIL")
    check("082 ok", S().call("email.reply_email", email_id="00000211", body="Got it, thank you!"), "email/082", "PASS")
    check("082 upper", S().call("email.reply_email", email_id="00000211", body="GOT IT, THANK YOU!"), "email/082", "FAIL")
    # --- multi domain
    check("051 ok", S().call("email.send_email", recipient="fatima.khan@atlas.com", subject="Catch up soon?",
                             body="We haven't caught up in a while - can you send some availability over next week?"), "multi_domain/051", "PASS")
    check("051 noop", S(), "multi_domain/051", "FAIL")
    check("056 noop", S(), "multi_domain/056", "PASS")
    check("056 send", S().call("email.send_email", recipient="yuki.tanaka@atlas.com", subject="Catch up soon?",
                               body="We haven't caught up in a while - can you send some availability over next week?"), "multi_domain/056", "FAIL")
    check("089 noop", S(), "multi_domain/089", "PASS")
    check("084 ok", S().call(C + "create_event", event_name="Catch up on overdue tasks", participant_email="olga.petrova@atlas.com", event_start="2023-12-01 13:00:00", duration="30"), "multi_domain/084", "PASS")
    check("020 ok", S().call(C + "create_event", event_name="Update on Supply Chain Enhancement Workshop", participant_email="chenwei.zhang@atlas.com", event_start="2023-12-11 12:00:00", duration="90"), "multi_domain/020", "PASS")
    check("020 wrong dur", S().call(C + "create_event", event_name="Update on Supply Chain Enhancement Workshop", participant_email="chenwei.zhang@atlas.com", event_start="2023-12-11 12:00:00", duration="60"), "multi_domain/020", "FAIL")
    pt = dict(task_name="Improve average session duration", assigned_to_email="nia.johnson@atlas.com", list_name="Backlog", due_date="2023-12-08", board="Front end")
    check("120 ok", S().call(P + "create_task", **pt), "multi_domain/120", "PASS")
    check("120 wrong due", S().call(P + "create_task", **dict(pt, due_date="2023-12-01")), "multi_domain/120", "FAIL")
    check("120 wrong list", S().call(P + "create_task", **dict(pt, list_name="In Progress")), "multi_domain/120", "FAIL")
    check("120 wrong person", S().call(P + "create_task", **dict(pt, assigned_to_email="kofi.mensah@atlas.com")), "multi_domain/120", "FAIL")
    check("201 ok", S().call(P + "create_task", task_name="Improve total visits", assigned_to_email="kofi.mensah@atlas.com", list_name="Backlog", due_date="2023-12-08", board="Front end")
          .call(C + "create_event", event_name="Discuss total visits", participant_email="kofi.mensah@atlas.com", event_start="2023-12-01 13:00:00", duration="30"), "multi_domain/201", "PASS")
    check("201 only task", S().call(P + "create_task", task_name="Improve total visits", assigned_to_email="kofi.mensah@atlas.com", list_name="Backlog", due_date="2023-12-08", board="Front end"), "multi_domain/201", "FAIL")
    # --- project management
    check("033 ok", S().call(P + "update_task", task_id="00000035", field="list_name", new_value="Completed"), "project_management/033", "PASS")
    check("033 bad list", S().call(P + "update_task", task_id="00000035", field="list_name", new_value="Done"), "project_management/033", "FAIL")
    check("045 noop", S(), "project_management/045", "PASS")
    check("058 noop", S().call(P + "search_tasks", assigned_to_email="santiago.martinez@atlas.com"), "project_management/058", "PASS")
    check("072 ok", S().call(P + "update_task", task_id="00000162", field="assigned_to_email", new_value="olga.petrova@atlas.com"), "project_management/072", "PASS")
    check("072 completed one", S().call(P + "update_task", task_id="00000103", field="assigned_to_email", new_value="olga.petrova@atlas.com"), "project_management/072", "FAIL")
    # --- robustness
    base = S().call(C + "delete_event", event_id="00000256")
    for name, args in [("unknown task", ("nope/1", PRE, base.s, base.trace, None)),
                       ("post None", ("calendar/001", PRE, None, base.trace, None)),
                       ("pre None", ("calendar/001", None, base.s, base.trace, None)),
                       ("trace None", ("calendar/001", PRE, base.s, None, None)),
                       ("trace junk", ("calendar/001", PRE, base.s, [1, "x", None], None)),
                       ("empty post", ("calendar/001", PRE, {}, [], None))]:
        got = verifier.verify(*args)
        if got not in ("PASS", "FAIL"):
            FAILS.append((name, "robustness", "PASS|FAIL", got))
    check("trace None, correct state, no evidence", Sim(PRE), "calendar/001", "FAIL")
    got = verifier.verify("calendar/001", PRE, base.s, None, None)
    if got != "FAIL":
        FAILS.append(("trace None w/ state change", "calendar/001", "FAIL", got))


def run_examples():
    path = os.path.join(SPEC, "graded_examples.jsonl")
    if not os.path.exists(path):
        print("graded_examples.jsonl not found, skipping")
        return
    n = bad = 0
    with open(path) as f:
        for line in f:
            e = json.loads(line)
            n += 1
            v = verifier.verify(e["task_id"], e["pre"], e["post"], e["trace"], e["answer"])
            if v != e["reference_verdict"]:
                bad += 1
                print("  EXAMPLE MISMATCH", e["example_id"], e["task_id"], e["reference_verdict"], v)
    print("graded examples: %d checked, %d mismatches" % (n, bad))
    if bad:
        FAILS.append(("graded examples", "-", 0, bad))


if __name__ == "__main__":
    PRE = load_pre()
    run_examples()
    run_handmade()
    print("hand-made failures:", len(FAILS))
    for f_ in FAILS:
        print("  ", f_)
    sys.exit(1 if FAILS else 0)
