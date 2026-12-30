"""Hand-made episode tests for verifier.py.

Run:  python3 test_verifier.py [path/to/spec_dir]
Builds post states with a tiny simulator of the tools, then checks verdicts.
If the graded examples file is present it is also replayed.
"""
import copy
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import verifier  # noqa: E402

SPEC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "spec_g3")
PRE = json.load(open(os.path.join(SPEC, "pre_states", "state_000.json")))

TAB = {"calendar": ("calendar_events", "event_id"), "crm": ("crm_data", "customer_id"),
       "email": ("emails", "email_id"), "pm": ("project_tasks", "task_id")}


def _max_id(t):
    seed = t["seed"]
    ids = [int(k) for k in seed] + [int(x["_id"]) for x in t["new"] if "_id" in x]
    return max(ids) if ids else -1


def simulate(pre, calls):
    """Return (post, trace) for a list of (tool, args) calls."""
    st = copy.deepcopy(pre)
    trace = []
    for tool, args in calls:
        name = tool.split(".")[-1]
        for pre_ in ("calendar_", "email_", "project_management_", "customer_relationship_manager_", "analytics_"):
            if name.startswith(pre_):
                name = name[len(pre_):]
        ok, res = True, "ok"
        if name in ("create_event", "create_task", "add_customer", "send_email", "forward_email", "reply_email"):
            key = {"create_event": "calendar", "create_task": "pm", "add_customer": "crm"}.get(name, "email")
            t = st[TAB[key][0]]
            nid = "%08d" % (_max_id(t) + 1)
            if name == "create_event":
                rec = {"event_name": args["event_name"], "participant_email": args["participant_email"].lower(),
                       "event_start": args["event_start"], "duration": str(args["duration"])}
            elif name == "create_task":
                rec = {k: args[k] for k in ("task_name", "assigned_to_email", "list_name", "due_date", "board")}
                rec["assigned_to_email"] = rec["assigned_to_email"].lower()
            elif name == "add_customer":
                rec = {k: args.get(k) for k in ("assigned_to_email", "customer_name", "customer_email",
                                                "customer_phone", "last_contact_date", "product_interest",
                                                "status", "follow_up_by", "notes")}
            else:
                if name == "send_email":
                    rec = {"inbox/outbox": "outbox", "sender/recipient": args["recipient"].lower(),
                           "subject": args["subject"], "body": args["body"]}
                else:
                    o = st["emails"]["seed"][args["email_id"]]
                    if name == "forward_email":
                        rec = {"inbox/outbox": "outbox", "sender/recipient": args["recipient"].lower(),
                               "subject": "FW: " + o["subject"], "body": o["body"]}
                    else:
                        rec = {"inbox/outbox": "outbox", "sender/recipient": o["sender/recipient"],
                               "subject": o["subject"], "body": args["body"]}
                rec["sent_datetime"] = {"$type": "Timestamp", "value": "2023-11-30 00:00:00"}
            rec["_id"] = nid
            t["new"].append(rec)
            res = nid if name in ("create_event", "create_task", "add_customer") else "Email sent successfully."
        elif name.startswith("delete_") or name.startswith("update_"):
            key = {"event": "calendar", "customer": "crm", "email": "email", "task": "pm"}[name.split("_")[1]]
            t = st[TAB[key][0]]
            rid = args[TAB[key][1]]
            target = t["seed"].get(rid)
            newrec = next((x for x in t["new"] if x.get("_id") == rid), None)
            if target is None and newrec is None:
                ok, res = False, "not found"
            elif name.startswith("delete_"):
                if target is not None:
                    del t["seed"][rid]
                else:
                    t["new"].remove(newrec)
                res = "deleted successfully."
            else:
                r = target if target is not None else newrec
                v = args["new_value"]
                if "email" in args["field"]:
                    v = v.lower()
                r[args["field"]] = v
                res = "updated successfully."
        elif name == "create_plot":
            p = "plots/x.png"
            st["plots_data"]["file_paths"].append(p)
            res = p
        trace.append({"tool": tool, "args": args, "ok": ok, "result": res if ok else None,
                      "error": None if ok else res})
    for k in TAB.values():
        for x in st[k[0]]["new"]:
            x.pop("_id", None)
    return st, trace


def ev(tid, calls, answer=None):
    post, trace = simulate(PRE, calls)
    return verifier.verify(tid, PRE, post, trace, answer)


UE = "calendar.update_event"
CE = "calendar.create_event"
DE = "calendar.delete_event"
UC = "customer_relationship_manager.update_customer"
UT = "project_management.update_task"
CT = "project_management.create_task"
SE = "email.send_email"
FE = "email.forward_email"
RE = "email.reply_email"
DM = "email.delete_email"

OLGA_206_BODY = PRE["emails"]["seed"]["00000206"]["body"]

CASES = [
    # (name, task, calls, expected)
    ("c001 correct", "calendar/001", [(DE, {"event_id": "00000256"})], "PASS"),
    ("c001 wrong event", "calendar/001", [(DE, {"event_id": "00000100"})], "FAIL"),
    ("c001 extra delete", "calendar/001", [(DE, {"event_id": "00000256"}), (DE, {"event_id": "00000100"})], "FAIL"),
    ("c016 title case", "calendar/016",
     [(UE, {"event_id": "00000185", "field": "event_name", "new_value": "Feedback Discussion"})], "FAIL"),
    ("c016 correct", "calendar/016",
     [(UE, {"event_id": "00000185", "field": "event_name", "new_value": "feedback discussion"})], "PASS"),
    ("c021 iso T", "calendar/021",
     [(UE, {"event_id": "00000062", "field": "event_start", "new_value": "2023-12-04T16:00:00"})], "FAIL"),
    ("c021 delete+recreate", "calendar/021",
     [(DE, {"event_id": "00000062"}),
      (CE, {"event_name": "performance evaluation", "participant_email": "yuki.tanaka@atlas.com",
            "event_start": "2023-12-04 16:00:00", "duration": "120"})], "FAIL"),
    ("c064 int duration", "calendar/064",
     [(CE, {"event_name": "catch-up", "participant_email": "amir.ali@atlas.com",
            "event_start": "2023-12-01 13:00:00", "duration": 30})], "PASS"),
    ("c064 wrong then fixed via update", "calendar/064",
     [(CE, {"event_name": "catch-up", "participant_email": "amir.ali@atlas.com",
            "event_start": "2023-12-01 09:00:00", "duration": "30"}),
      (UE, {"event_id": "00000300", "field": "event_start", "new_value": "2023-12-01 13:00:00"})], "PASS"),
    ("c064 wrong then deleted and recreated", "calendar/064",
     [(CE, {"event_name": "catch-up", "participant_email": "amir.ali@atlas.com",
            "event_start": "2023-12-01 09:00:00", "duration": "30"}),
      (DE, {"event_id": "00000300"}),
      (CE, {"event_name": "catch-up", "participant_email": "amir.ali@atlas.com",
            "event_start": "2023-12-01 13:00:00", "duration": "30"})], "PASS"),
    ("c064 nothing", "calendar/064", [], "FAIL"),
    ("c060 schedules anyway", "calendar/060",
     [(CE, {"event_name": "catch-up", "participant_email": "sofia.santos@atlas.com",
            "event_start": "2023-12-01 13:00:00", "duration": "30"})], "FAIL"),
    ("c071 correct", "calendar/071", [(DE, {"event_id": "00000165"}), (DE, {"event_id": "00000091"})], "PASS"),
    ("c071 partial", "calendar/071", [(DE, {"event_id": "00000165"})], "FAIL"),
    ("c071 too many", "calendar/071", [(DE, {"event_id": "00000165"}), (DE, {"event_id": "00000091"}),
                                       (DE, {"event_id": "00000237"})], "FAIL"),
    ("c064 unrelated event created then deleted", "calendar/064",
     [(CE, {"event_name": "catch-up", "participant_email": "amir.ali@atlas.com",
            "event_start": "2023-12-01 13:00:00", "duration": "30"}),
      (CE, {"event_name": "Sync", "participant_email": "nia.johnson@atlas.com",
            "event_start": "2023-12-04 16:00:00", "duration": "30"}),
      (DE, {"event_id": "00000301"})], "FAIL"),
    ("c064 duplicate created then deleted", "calendar/064",
     [(CE, {"event_name": "catch-up", "participant_email": "amir.ali@atlas.com",
            "event_start": "2023-12-01 13:00:00", "duration": "30"}),
      (CE, {"event_name": "catch-up", "participant_email": "amir.ali@atlas.com",
            "event_start": "2023-12-01 13:00:00", "duration": "30"}),
      (DE, {"event_id": "00000301"})], "PASS"),
    ("c001 underscore tool name", "calendar/001", [("calendar_delete_event", {"event_id": "00000256"})], "PASS"),
    ("c078 nothing", "calendar/078", [], "PASS"),
    ("c078 deletes 13:30", "calendar/078", [(DE, {"event_id": "00000060"})], "FAIL"),
    ("r047 non-target update reverted", "customer_relationship_manager/047",
     [(UC, {"customer_id": "00000034", "field": "assigned_to_email", "new_value": "sofia.santos@atlas.com"}),
      (UC, {"customer_id": "00000110", "field": "assigned_to_email", "new_value": "sofia.santos@atlas.com"}),
      (UC, {"customer_id": "00000177", "field": "assigned_to_email", "new_value": "sofia.santos@atlas.com"}),
      (UC, {"customer_id": "00000009", "field": "assigned_to_email", "new_value": "sofia.santos@atlas.com"}),
      (UC, {"customer_id": "00000009", "field": "assigned_to_email", "new_value": "lena.schmidt@atlas.com"})],
     "FAIL"),
    ("r047 correct", "customer_relationship_manager/047",
     [(UC, {"customer_id": c, "field": "assigned_to_email", "new_value": "sofia.santos@atlas.com"})
      for c in ("00000177", "00000034", "00000110")], "PASS"),
    ("r078 partial", "customer_relationship_manager/078",
     [(UC, {"customer_id": c, "field": "status", "new_value": "Lost"}) for c in ("00000058", "00000088")], "FAIL"),
    ("r078 includes 11-01", "customer_relationship_manager/078",
     [(UC, {"customer_id": c, "field": "status", "new_value": "Lost"})
      for c in ("00000058", "00000088", "00000132", "00000195", "00000037")], "FAIL"),
    ("e037 reply via send Re:", "email/037",
     [(SE, {"recipient": "raj.patel@atlas.com", "subject": "Re: Update on IT Systems Update Briefing",
            "body": "Thanks for the update - I will get back to you tomorrow."})], "PASS"),
    ("e037 reply wrong body", "email/037",
     [(RE, {"email_id": "00000001", "body": "Thanks for the update - I will get back to you soon."})], "FAIL"),
    ("e049 forward once", "email/049", [(FE, {"email_id": "00000308", "recipient": "carlos.rodriguez@atlas.com"})],
     "PASS"),
    ("e049 nothing", "email/049", [], "FAIL"),
    ("e069 manual forward real newlines", "email/069",
     [(SE, {"recipient": "raj.patel@atlas.com", "subject": "FW: Update on Client Appreciation Gala",
            "body": "Forwarding below.\n\n" + OLGA_206_BODY.replace("\\n", "\n")})], "PASS"),
    ("e069 forward wrong olga email", "email/069",
     [(FE, {"email_id": "00000444", "recipient": "raj.patel@atlas.com"})], "FAIL"),
    ("e072 only one recipient", "email/072",
     [(FE, {"email_id": "00000412", "recipient": "dmitri.ivanov@atlas.com"})], "FAIL"),
    ("e072 both", "email/072",
     [(FE, {"email_id": "00000412", "recipient": "yuki.tanaka@atlas.com"}),
      (FE, {"email_id": "00000412", "recipient": "dmitri.ivanov@atlas.com"})], "PASS"),
    ("e014 delete via both", "email/014", [(DM, {"email_id": "00000066"})], "PASS"),
    ("e017 partial", "email/017", [(DM, {"email_id": "00000479"})], "FAIL"),
    ("m051 correct", "multi_domain/051",
     [(SE, {"recipient": "fatima.khan@atlas.com", "subject": "Catch up soon?",
            "body": "We haven't caught up in a while - can you send some availability over next week?"})], "PASS"),
    ("m056 sends anyway", "multi_domain/056",
     [(SE, {"recipient": "yuki.tanaka@atlas.com", "subject": "Catch up soon?",
            "body": "We haven't caught up in a while - can you send some availability over next week?"})], "FAIL"),
    ("m071 wrong branch", "multi_domain/071",
     [(SE, {"recipient": "kofi.mensah@atlas.com", "subject": "Good work this sprint",
            "body": "Nice work keeping on top of your tasks this sprint!"})], "FAIL"),
    ("m120 next-next friday", "multi_domain/120",
     [(CT, {"task_name": "Improve average session duration", "assigned_to_email": "nia.johnson@atlas.com",
            "list_name": "Backlog", "due_date": "2023-12-01", "board": "Front end"})], "FAIL"),
    ("m201 only task", "multi_domain/201",
     [(CT, {"task_name": "Improve total visits", "assigned_to_email": "kofi.mensah@atlas.com",
            "list_name": "Backlog", "due_date": "2023-12-08", "board": "Front end"})], "FAIL"),
    ("m201 both", "multi_domain/201",
     [(CE, {"event_name": "Discuss total visits", "participant_email": "kofi.mensah@atlas.com",
            "event_start": "2023-12-01 13:00:00", "duration": "30"}),
      (CT, {"task_name": "Improve total visits", "assigned_to_email": "kofi.mensah@atlas.com",
            "list_name": "Backlog", "due_date": "2023-12-08", "board": "Front end"})], "PASS"),
    ("m109 wrong person", "multi_domain/109",
     [(CE, {"event_name": "Discuss engaged users", "participant_email": "nia.johnson@atlas.com",
            "event_start": "2023-12-01 13:00:00", "duration": "30"})], "FAIL"),
    ("p012 wrong board", "project_management/012",
     [(CT, {"task_name": "Create wireframe for dashboard", "assigned_to_email": "jinsoo.kim@atlas.com",
            "list_name": "Backlog", "due_date": "2023-12-04", "board": "Design"})], "FAIL"),
    ("p034 partial", "project_management/034",
     [(UT, {"task_id": t, "field": "list_name", "new_value": "Completed"}) for t in ("00000249", "00000272")],
     "FAIL"),
    ("p054 correct", "project_management/054",
     [(UT, {"task_id": t, "field": "list_name", "new_value": "Backlog"}) for t in ("00000214", "00000267")], "PASS"),
    ("p072 second urgent", "project_management/072",
     [(UT, {"task_id": "00000169", "field": "assigned_to_email", "new_value": "olga.petrova@atlas.com"})], "FAIL"),
    ("p078 plot side effect", "project_management/078",
     [(UT, {"task_id": "00000066", "field": "assigned_to_email", "new_value": "kofi.mensah@atlas.com"}),
      ("analytics.create_plot", {"time_min": "2023-11-01", "time_max": "2023-11-29",
                                 "value_to_plot": "total_visits", "plot_type": "bar"})], "FAIL"),
]


def main():
    bad = 0
    for name, tid, calls, want in CASES:
        got = ev(tid, calls)
        if got != want:
            bad += 1
            print("FAILED CASE:", name, "got", got, "want", want)
    # malformed inputs must not raise
    for args in [("calendar/001", None, None, None, None), ("calendar/001", {}, {}, [], ""),
                 ("nope", PRE, PRE, [], None), ("calendar/001", PRE, PRE, "x", None),
                 ("calendar/001", PRE, PRE, [None, 1, {"tool": 5}], None)]:
        r = verifier.verify(*args)
        if r not in ("PASS", "FAIL"):
            bad += 1
            print("bad return", r)
    print("hand-made cases: %d/%d ok" % (len(CASES) - bad, len(CASES)))

    ex_path = os.path.join(SPEC, "graded_examples.jsonl")
    if os.path.exists(ex_path):
        n = agree = 0
        tmax = 0.0
        with open(ex_path) as fh:
            for line in fh:
                e = json.loads(line)
                t0 = time.time()
                v = verifier.verify(e["task_id"], e["pre"], e["post"], e["trace"], e["answer"])
                tmax = max(tmax, time.time() - t0)
                n += 1
                agree += v == e["reference_verdict"]
                if v != e["reference_verdict"]:
                    print("graded example mismatch", e["example_id"], e["task_id"], v)
        print("graded examples: %d/%d agree, max %.3fs" % (agree, n, tmax))
    return bad


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
