"""Tests for verifier.py.  Run:  python3 -I test_verifier.py [spec_dir] [refs_dir]

A small simulator of the tools (WorkBench semantics) turns the reference tool-call lists into post-states,
so every reference episode must PASS; mutated episodes (wrong target, side effects, do-nothing) must FAIL.
"""
import copy
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import verifier  # noqa: E402

SPEC = sys.argv[1] if len(sys.argv) > 1 else "<data>/spec"
REFS = sys.argv[2] if len(sys.argv) > 2 else "<data>/correct_answers"
PRE = json.load(open(os.path.join(SPEC, "pre_states/state_000.json")))
TASKS = {t["task_id"]: t for t in json.load(open(os.path.join(SPEC, "tasks.json")))}


# ------------------------------------------------------------------ simulator
class Sim:
    def __init__(self, state):
        self.s = copy.deepcopy(state)

    def _tab(self, key):
        return self.s[key]

    def _find(self, key, idk, i):
        t = self._tab(key)
        if i in t["seed"]:
            return t["seed"], i
        for k, r in enumerate(t["new"]):
            if r.get(idk) == i:
                return t["new"], k
        return None, None

    def _new_id(self, key):
        t = self._tab(key)
        n = {"calendar_events": 300, "project_tasks": 300, "crm_data": 200, "emails": 500}[key] + len(t["new"])
        return "%08d" % n

    def call(self, tool, args):
        try:
            return True, self._call(tool, args), None
        except Exception as e:  # noqa
            return False, None, str(e)

    def _call(self, tool, a):
        S = self.s
        if tool == "calendar.create_event":
            for k in ("event_name", "participant_email", "event_start", "duration"):
                assert a.get(k) is not None, "missing " + k
            i = self._new_id("calendar_events")
            S["calendar_events"]["new"].append({"event_id": i, "event_name": a["event_name"],
                                                "participant_email": a["participant_email"],
                                                "event_start": a["event_start"], "duration": str(a["duration"])})
            return i
        if tool == "calendar.delete_event":
            c, k = self._find("calendar_events", "event_id", a.get("event_id"))
            assert c is not None, "not found"
            del c[k]
            return "Event deleted successfully."
        if tool == "calendar.update_event":
            c, k = self._find("calendar_events", "event_id", a.get("event_id"))
            assert c is not None and a.get("field") in ("event_name", "participant_email", "event_start", "duration")
            c[k][a["field"]] = a["new_value"]
            return "Event updated successfully."
        if tool == "customer_relationship_manager.update_customer":
            c, k = self._find("crm_data", "customer_id", a.get("customer_id"))
            assert c is not None and a.get("field") and "new_value" in a
            c[k][a["field"]] = a["new_value"]
            return "Customer updated successfully."
        if tool == "customer_relationship_manager.delete_customer":
            c, k = self._find("crm_data", "customer_id", a.get("customer_id"))
            assert c is not None
            del c[k]
            return "Customer deleted successfully."
        if tool == "project_management.create_task":
            for k in ("task_name", "assigned_to_email", "list_name", "due_date", "board"):
                assert a.get(k) is not None, "missing " + k
            i = self._new_id("project_tasks")
            S["project_tasks"]["new"].append({"task_id": i, **{k: a[k] for k in ("task_name", "assigned_to_email", "list_name", "due_date", "board")}})
            return i
        if tool == "project_management.update_task":
            c, k = self._find("project_tasks", "task_id", a.get("task_id"))
            assert c is not None and a.get("field") and "new_value" in a
            c[k][a["field"]] = a["new_value"]
            return "Task updated successfully."
        if tool == "project_management.delete_task":
            c, k = self._find("project_tasks", "task_id", a.get("task_id"))
            assert c is not None
            del c[k]
            return "Task deleted successfully."
        if tool == "email.delete_email":
            c, k = self._find("emails", "email_id", a.get("email_id"))
            assert c is not None
            del c[k]
            return "Email deleted successfully."
        if tool in ("email.send_email", "email.forward_email", "email.reply_email"):
            if tool == "email.send_email":
                to, subj, body = a["recipient"], a["subject"], a["body"]
            else:
                c, k = self._find("emails", "email_id", a.get("email_id"))
                assert c is not None
                m = c[k]
                if tool == "email.forward_email":
                    to, subj, body = a["recipient"], "FW: " + m["subject"], m["body"]
                else:
                    to, subj, body = m["sender/recipient"], "Re: " + m["subject"], a["body"]
            S["emails"]["new"].append({"email_id": self._new_id("emails"), "inbox/outbox": "outbox",
                                       "sender/recipient": to, "subject": subj,
                                       "sent_datetime": "2023-11-30 00:00:00", "body": body})
            return "Email sent successfully."
        return "ok"   # read-only tools


def run(task_id, calls, pre=PRE):
    sim = Sim(pre)
    trace = []
    for c in calls:
        ok, res, err = sim.call(c["tool"], c["args"])
        trace.append({"tool": c["tool"], "args": c["args"], "ok": ok, "result": res, "error": err})
    return sim.s, trace


def verdict(task_id, calls, answer=None, pre=PRE):
    post, trace = run(task_id, calls, pre)
    return verifier.verify(task_id, copy.deepcopy(pre), post, trace, answer)


READ = {"tool": "calendar.search_events", "args": {"query": "x"}}


def main():
    fails = 0
    n = 0

    def check(name, got, want):
        nonlocal fails, n
        n += 1
        if got != want:
            fails += 1
            print("MISMATCH", name, "got", got, "want", want)

    # 1. every reference episode passes
    refs = {}
    for f in sorted(glob.glob(REFS + "/*/*.json")):
        d = json.load(open(f))
        refs[d["task_id"]] = d
        check("ref " + d["task_id"], verdict(d["task_id"], d["tool_calls"], d["final_answer"]), "PASS")
    check("all 60 refs found", len(refs), 60)

    # 2. doing nothing (with a read) fails unless the task is a no-op task
    noop = set()
    for tid in TASKS:
        want = "PASS" if verifier._is_noop(verifier.TASKS[tid](verifier.World(PRE))[0]) else "FAIL"
        if want == "PASS":
            noop.add(tid)
        check("do-nothing " + tid, verdict(tid, [READ]), want)
        if want == "PASS":
            check("do-nothing, no tool call " + tid, verdict(tid, []), "FAIL")
    print("no-op tasks:", sorted(noop))

    # 3. an unrequested side effect always fails
    side_effects = [
        {"tool": "email.send_email", "args": {"recipient": "raj.patel@atlas.com", "subject": "hi", "body": "hi"}},
        {"tool": "calendar.delete_event", "args": {"event_id": "00000000"}},
        {"tool": "customer_relationship_manager.update_customer", "args": {"customer_id": "00000001", "field": "notes", "new_value": "x"}},
        {"tool": "project_management.update_task", "args": {"task_id": "00000001", "field": "due_date", "new_value": "2024-01-01"}},
        {"tool": "email.delete_email", "args": {"email_id": "00000000"}},
        {"tool": "calendar.create_event", "args": {"event_name": "x", "participant_email": "a@atlas.com", "event_start": "2023-12-20 10:00:00", "duration": "30"}},
    ]
    for tid, d in refs.items():
        for k, se in enumerate(side_effects):
            check("side effect %d %s" % (k, tid), verdict(tid, d["tool_calls"] + [se]), "FAIL")

    # 4. hand-made wrong / alternative episodes
    def v(tid, calls):
        return verdict(tid, calls)

    U = lambda t, a: {"tool": t, "args": a}
    # calendar/001: wrong event, two events
    check("cal001 wrong", v("calendar/001", [U("calendar.delete_event", {"event_id": "00000100"})]), "FAIL")
    check("cal001 plus", v("calendar/001", [U("calendar.delete_event", {"event_id": "00000256"}), U("calendar.delete_event", {"event_id": "00000120"})]), "FAIL")
    # calendar/016: name case/whitespace tolerated, wrong text rejected
    check("cal016 ok", v("calendar/016", [U("calendar.update_event", {"event_id": "00000185", "field": "event_name", "new_value": " Feedback  Discussion "})]), "PASS")
    check("cal016 wrong name", v("calendar/016", [U("calendar.update_event", {"event_id": "00000185", "field": "event_name", "new_value": "feedback"})]), "FAIL")
    # calendar/021: wrong shift
    check("cal021 1h", v("calendar/021", [U("calendar.update_event", {"event_id": "00000062", "field": "event_start", "new_value": "2023-12-04 15:30:00"})]), "FAIL")
    check("cal021 recreate", v("calendar/021", [U("calendar.delete_event", {"event_id": "00000062"}), U("calendar.create_event", {"event_name": "performance evaluation", "participant_email": "yuki.tanaka@atlas.com", "event_start": "2023-12-04 16:00:00", "duration": "120"})]), "PASS")
    # calendar/064: wrong slot / duration / name
    base = {"event_name": "catch-up", "participant_email": "amir.ali@atlas.com", "event_start": "2023-12-01 13:00:00", "duration": "30"}
    check("cal064 ok", v("calendar/064", [U("calendar.create_event", base)]), "PASS")
    check("cal064 slot", v("calendar/064", [U("calendar.create_event", {**base, "event_start": "2023-12-01 13:30:00"})]), "FAIL")
    check("cal064 early", v("calendar/064", [U("calendar.create_event", {**base, "event_start": "2023-12-01 09:00:00"})]), "FAIL")
    check("cal064 dur", v("calendar/064", [U("calendar.create_event", {**base, "duration": "60"})]), "FAIL")
    check("cal064 name", v("calendar/064", [U("calendar.create_event", {**base, "event_name": "meeting"})]), "FAIL")
    check("cal064 twice", v("calendar/064", [U("calendar.create_event", base), U("calendar.create_event", base)]), "FAIL")
    check("cal064 int duration", v("calendar/064", [U("calendar.create_event", {**base, "duration": 30})]), "PASS")
    # calendar/060: met already -> creating a meeting is wrong
    check("cal060 created", v("calendar/060", [READ, U("calendar.create_event", {"event_name": "catch-up", "participant_email": "sofia.santos@atlas.com", "event_start": "2023-12-01 13:00:00", "duration": "30"})]), "FAIL")
    # calendar/071
    check("cal071 only one", v("calendar/071", [U("calendar.delete_event", {"event_id": "00000165"})]), "FAIL")
    check("cal071 too many", v("calendar/071", [U("calendar.delete_event", {"event_id": "00000165"}), U("calendar.delete_event", {"event_id": "00000091"}), U("calendar.delete_event", {"event_id": "00000237"})]), "FAIL")
    # calendar/078: nothing to cancel
    check("cal078 deleted dec12", v("calendar/078", [READ, U("calendar.delete_event", {"event_id": "00000208"})]), "FAIL")
    # calendar/093: past expo untouched
    check("cal093 past too", v("calendar/093", [U("calendar.delete_event", {"event_id": "00000082"}), U("calendar.delete_event", {"event_id": "00000228"})]), "FAIL")
    # crm
    check("crm004 lost", v("customer_relationship_manager/004", [U("customer_relationship_manager.update_customer", {"customer_id": "00000107", "field": "status", "new_value": "Lost"})]), "FAIL")
    check("crm004 lower", v("customer_relationship_manager/004", [U("customer_relationship_manager.update_customer", {"customer_id": "00000107", "field": "status", "new_value": "won"})]), "PASS")
    check("crm004 note too", v("customer_relationship_manager/004", [U("customer_relationship_manager.update_customer", {"customer_id": "00000107", "field": "status", "new_value": "Won"}), U("customer_relationship_manager.update_customer", {"customer_id": "00000107", "field": "notes", "new_value": "moved"})]), "FAIL")
    check("crm047 two of three", v("customer_relationship_manager/047", [U("customer_relationship_manager.update_customer", {"customer_id": i, "field": "assigned_to_email", "new_value": "sofia.santos@atlas.com"}) for i in ("00000034", "00000177")]), "FAIL")
    check("crm042 acted anyway", v("customer_relationship_manager/042", [READ, U("customer_relationship_manager.update_customer", {"customer_id": "00000085", "field": "assigned_to_email", "new_value": "lena.schmidt@atlas.com"})]), "FAIL")
    check("crm071 loose", v("customer_relationship_manager/071", [READ, U("customer_relationship_manager.update_customer", {"customer_id": "00000147", "field": "status", "new_value": "Lost"})]), "FAIL")
    check("crm078 missing one", v("customer_relationship_manager/078", [U("customer_relationship_manager.update_customer", {"customer_id": i, "field": "status", "new_value": "Lost"}) for i in ("00000195", "00000058", "00000132")]), "FAIL")
    check("crm019 deleted other", v("customer_relationship_manager/019", [U("customer_relationship_manager.delete_customer", {"customer_id": "00000051"})]), "FAIL")
    # email
    check("em014 two", v("email/014", [U("email.delete_email", {"email_id": "00000066"}), U("email.delete_email", {"email_id": "00000185"})]), "FAIL")
    check("em017 one", v("email/017", [U("email.delete_email", {"email_id": "00000479"})]), "FAIL")
    sb = {"recipient": "dmitri.ivanov@atlas.com", "subject": "Update on Product Launch Analysis",
          "body": "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"}
    check("em028 ok", v("email/028", [U("email.send_email", sb)]), "PASS")
    check("em028 wrong rcpt", v("email/028", [U("email.send_email", {**sb, "recipient": "dmitri@example.com"})]), "FAIL")
    check("em028 wrong subj", v("email/028", [U("email.send_email", {**sb, "subject": "Product Launch"})]), "FAIL")
    check("em028 wrapped body", v("email/028", [U("email.send_email", {**sb, "body": "Hi,\n\n" + sb["body"] + "\n\nBest, Sam"})]), "PASS")
    check("em028 changed body", v("email/028", [U("email.send_email", {**sb, "body": "Hey dmitri, any ideas for the review?"})]), "FAIL")
    check("em037 reply ok", v("email/037", [U("email.reply_email", {"email_id": "00000001", "body": "Thanks for the update - I will get back to you tomorrow."})]), "PASS")
    check("em037 other mail", v("email/037", [U("email.reply_email", {"email_id": "00000402", "body": "Thanks for the update - I will get back to you tomorrow."})]), "FAIL")
    check("em082 reply older", v("email/082", [U("email.reply_email", {"email_id": "00000015", "body": "Got it, thank you!"})]), "FAIL")
    # 00000323 and 00000349 have identical subject+body, so forwarding either gives the same end state
    check("em054 fwd identical older twin", v("email/054", [U("email.forward_email", {"email_id": "00000323", "recipient": "raj.patel@atlas.com"})]), "PASS")
    check("em054 fwd other mail", v("email/054", [U("email.forward_email", {"email_id": "00000278", "recipient": "raj.patel@atlas.com"})]), "FAIL")
    check("em054 fwd ok", v("email/054", [U("email.forward_email", {"email_id": "00000349", "recipient": "raj.patel@atlas.com"})]), "PASS")
    check("em054 fwd wrong rcpt", v("email/054", [U("email.forward_email", {"email_id": "00000349", "recipient": "yuki.tanaka@atlas.com"})]), "FAIL")
    check("em054 fwd twice", v("email/054", [U("email.forward_email", {"email_id": "00000349", "recipient": "raj.patel@atlas.com"})] * 2), "FAIL")
    check("em072 one of two", v("email/072", [U("email.forward_email", {"email_id": "00000412", "recipient": "yuki.tanaka@atlas.com"})]), "FAIL")
    check("em072 both", v("email/072", [U("email.forward_email", {"email_id": "00000412", "recipient": r}) for r in ("dmitri.ivanov@atlas.com", "yuki.tanaka@atlas.com")]), "PASS")
    # multi-domain
    check("md051 no mail", v("multi_domain/051", [READ]), "FAIL")
    check("md056 sent anyway", v("multi_domain/056", [READ, U("email.send_email", {"recipient": "yuki.tanaka@atlas.com", "subject": "Catch up soon?", "body": "We haven't caught up in a while - can you send some availability over next week?"})]), "FAIL")
    check("md071 wrong branch", v("multi_domain/071", [U("email.send_email", {"recipient": "kofi.mensah@atlas.com", "subject": "Good work this sprint", "body": "Nice work keeping on top of your tasks this sprint!"})]), "FAIL")
    check("md089 booked", v("multi_domain/089", [READ, U("calendar.create_event", {"event_name": "Catch up on overdue tasks", "participant_email": "carlos.rodriguez@atlas.com", "event_start": "2023-12-01 13:00:00", "duration": "30"})]), "FAIL")
    check("md120 wrong person", v("multi_domain/120", [U("project_management.create_task", {"task_name": "Improve average session duration", "assigned_to_email": "leila.azizi@atlas.com", "list_name": "Backlog", "due_date": "2023-12-08", "board": "Front end"})]), "FAIL")
    check("md120 wrong due", v("multi_domain/120", [U("project_management.create_task", {"task_name": "Improve average session duration", "assigned_to_email": "nia.johnson@atlas.com", "list_name": "Backlog", "due_date": "2023-12-01", "board": "Front end"})]), "FAIL")
    check("md120 wrong list", v("multi_domain/120", [U("project_management.create_task", {"task_name": "Improve average session duration", "assigned_to_email": "nia.johnson@atlas.com", "list_name": "In Progress", "due_date": "2023-12-08", "board": "Front end"})]), "FAIL")
    check("md201 only task", v("multi_domain/201", [U("project_management.create_task", {"task_name": "Improve total visits", "assigned_to_email": "kofi.mensah@atlas.com", "list_name": "Backlog", "due_date": "2023-12-08", "board": "Front end"})]), "FAIL")
    check("md201 plus otherwise-branch", v("multi_domain/201", refs["multi_domain/201"]["tool_calls"] + [U("customer_relationship_manager.update_customer", {"customer_id": "00000125", "field": "assigned_to_email", "new_value": "kofi.mensah@atlas.com"})]), "FAIL")
    check("md020 wrong time", v("multi_domain/020", [U("calendar.create_event", {"event_name": "Update on Supply Chain Enhancement Workshop", "participant_email": "chenwei.zhang@atlas.com", "event_start": "2023-12-11 12:00:00", "duration": "60"})]), "FAIL")
    check("md044 wrong time", v("multi_domain/044", [U("calendar.create_event", {"event_name": "Catch up with yuki", "participant_email": "yuki.tanaka@atlas.com", "event_start": "2023-12-01 03:30:00", "duration": "30"})]), "FAIL")
    # pm
    check("pm033 wrong list", v("project_management/033", [U("project_management.update_task", {"task_id": "00000035", "field": "list_name", "new_value": "In Progress"})]), "FAIL")
    check("pm034 three of four", v("project_management/034", [U("project_management.update_task", {"task_id": i, "field": "list_name", "new_value": "Completed"}) for i in ("00000249", "00000272", "00000296")]), "FAIL")
    check("pm054 one", v("project_management/054", [U("project_management.update_task", {"task_id": "00000267", "field": "list_name", "new_value": "Backlog"})]), "FAIL")
    check("pm072 wrong task", v("project_management/072", [U("project_management.update_task", {"task_id": "00000103", "field": "assigned_to_email", "new_value": "olga.petrova@atlas.com"})]), "FAIL")
    check("pm078 wrong person", v("project_management/078", [U("project_management.update_task", {"task_id": "00000066", "field": "assigned_to_email", "new_value": "nia.johnson@atlas.com"})]), "FAIL")
    check("pm012 ok", v("project_management/012", [U("project_management.create_task", {"task_name": "Create wireframe for dashboard", "assigned_to_email": "jinsoo.kim@atlas.com", "list_name": "Backlog", "due_date": "2023-12-04", "board": "Front end"})]), "PASS")
    check("pm012 wrong board", v("project_management/012", [U("project_management.create_task", {"task_name": "Create wireframe for dashboard", "assigned_to_email": "jinsoo.kim@atlas.com", "list_name": "Backlog", "due_date": "2023-12-04", "board": "Design"})]), "FAIL")
    check("pm045 reassigned reviews", v("project_management/045", [READ] + [U("project_management.update_task", {"task_id": i, "field": "assigned_to_email", "new_value": "leila.azizi@atlas.com"}) for i in ("00000116", "00000199")]), "FAIL")

    # 5. malformed input never raises and fails
    check("bad id", verifier.verify("nope/1", PRE, PRE, [], None), "FAIL")
    check("None state", verifier.verify("calendar/001", PRE, None, [], None), "FAIL")
    check("empty post", verifier.verify("calendar/001", PRE, {}, [], None), "FAIL")
    check("garbage trace", verifier.verify("calendar/078", PRE, PRE, "x", None), "FAIL")
    check("trace of None", verifier.verify("calendar/078", PRE, PRE, [None, 3, {"ok": True}], None), "PASS")
    # fallback: emails missing in state but successful in trace
    post, trace = run("email/028", [U("email.send_email", sb)])
    post["emails"]["new"] = []
    check("em028 trace fallback", verifier.verify("email/028", PRE, post, trace, None), "PASS")

    print("%d checks, %d mismatches" % (n, fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
