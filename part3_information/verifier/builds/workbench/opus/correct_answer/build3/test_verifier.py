"""Hand-made episodes for verifier.py.

Run:  python3 test_verifier.py
Uses the spec pre-state and the reference solutions (paths below) and a small
simulator of the tools (WorkBench-like semantics) to build post states.
"""
import copy
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verifier as V  # noqa: E402

SPEC = "<data>/spec"
REF = "<data>/correct_answers"

PRE = json.load(open(os.path.join(SPEC, "pre_states", "state_000.json")))
TASKS = [t["task_id"] for t in json.load(open(os.path.join(SPEC, "tasks.json")))]

TBL = {"calendar": ("calendar_events", "event_id"), "crm": ("crm_data", "customer_id"),
       "email": ("emails", "email_id"), "pm": ("project_tasks", "task_id")}


# ---------------------------------------------------------------------------
# simulator
# ---------------------------------------------------------------------------
class Sim:
    """mode: 'inplace' (delete removes seed key, update edits seed row),
             'nullify' (delete sets seed[id] = None),
             'movenew' (update = remove from seed + append updated row to new),
             'flat'    (post tables serialised as plain lists of rows)."""

    def __init__(self, mode="inplace", reply_prefix="Re: ", reply_subject=None, fwd_subject=None):
        self.s = copy.deepcopy(PRE)
        self.mode = mode
        self.reply_prefix = reply_prefix
        self.reply_subject = reply_subject
        self.fwd_subject = fwd_subject

    def _tbl(self, t):
        return self.s[TBL[t][0]]

    def _all(self, t):
        tb = self._tbl(t)
        rows = [r for r in tb["seed"].values() if r is not None] + list(tb["new"])
        return rows

    def _find(self, t, rid):
        idc = TBL[t][1]
        for r in self._all(t):
            if r[idc] == rid:
                return r
        return None

    def _next_id(self, t):
        idc = TBL[t][1]
        return "%08d" % (max(int(r[idc]) for r in self._all(t)) + 1)

    def _delete(self, t, rid):
        tb = self._tbl(t)
        if rid in tb["seed"] and tb["seed"][rid] is not None:
            if self.mode == "nullify":
                tb["seed"][rid] = None
            else:
                del tb["seed"][rid]
            return True
        for i, r in enumerate(tb["new"]):
            if r[TBL[t][1]] == rid:
                del tb["new"][i]
                return True
        return False

    def _update(self, t, rid, field, value):
        r = self._find(t, rid)
        if r is None:
            return False
        if self.mode == "movenew" and rid in self._tbl(t)["seed"]:
            r2 = dict(r)
            r2[field] = value
            del self._tbl(t)["seed"][rid]
            self._tbl(t)["new"].append(r2)
        else:
            r[field] = value
        return True

    def _add(self, t, row):
        row[TBL[t][1]] = self._next_id(t)
        self._tbl(t)["new"].append(row)
        return row[TBL[t][1]]

    def call(self, tool, a):
        g = a.get
        if tool == "calendar.create_event":
            return self._add("calendar", {"event_name": g("event_name"), "participant_email": g("participant_email"),
                                          "event_start": g("event_start"), "duration": g("duration")})
        if tool == "calendar.delete_event":
            return self._delete("calendar", g("event_id"))
        if tool == "calendar.update_event":
            if not g("field"):
                return False
            return self._update("calendar", g("event_id"), g("field"), g("new_value"))
        if tool == "email.send_email":
            if not (g("recipient") and g("subject") and g("body")):
                return False
            return self._add("email", {"inbox/outbox": "outbox", "sender/recipient": g("recipient").lower(),
                                       "subject": g("subject"), "sent_datetime": "2023-11-30 00:00:00",
                                       "body": g("body")})
        if tool == "email.forward_email":
            o = self._find("email", g("email_id"))
            if o is None:
                return False
            return self.call("email.send_email", {"recipient": g("recipient"), "subject": self.fwd_subject or ("FW: " + o["subject"]),
                                                  "body": o["body"]})
        if tool == "email.reply_email":
            o = self._find("email", g("email_id"))
            if o is None:
                return False
            return self.call("email.send_email", {"recipient": o["sender/recipient"],
                                                  "subject": self.reply_subject or (self.reply_prefix + o["subject"]),
                                                  "body": g("body")})
        if tool == "email.delete_email":
            return self._delete("email", g("email_id"))
        if tool == "customer_relationship_manager.update_customer":
            if not g("field"):
                return False
            return self._update("crm", g("customer_id"), g("field"), g("new_value"))
        if tool == "customer_relationship_manager.delete_customer":
            return self._delete("crm", g("customer_id"))
        if tool == "customer_relationship_manager.add_customer":
            row = {c: g(c) for c in PRE["crm_data"]["columns"] if c != "customer_id"}
            return self._add("crm", row)
        if tool == "project_management.create_task":
            return self._add("pm", {"task_name": g("task_name"), "assigned_to_email": g("assigned_to_email"),
                                    "list_name": g("list_name"), "due_date": g("due_date"), "board": g("board")})
        if tool == "project_management.update_task":
            if not g("field"):
                return False
            return self._update("pm", g("task_id"), g("field"), g("new_value"))
        if tool == "project_management.delete_task":
            return self._delete("pm", g("task_id"))
        if tool == "analytics.create_plot":
            self.s["plots_data"]["file_paths"].append("plots/x.png")
            return "plots/x.png"
        return None  # read-only tools

    def run(self, calls):
        trace = []
        for c in calls:
            res = self.call(c["tool"], c.get("args", {}))
            trace.append({"tool": c["tool"], "args": c.get("args", {}), "ok": res is not False,
                          "result": res, "error": None if res is not False else "failed"})
        return trace

    def post(self):
        if self.mode != "flat":
            return self.s
        out = copy.deepcopy(self.s)
        for t, (k, idc) in TBL.items():
            rows = [r for r in out[k]["seed"].values() if r is not None] + out[k]["new"]
            out[k] = rows
        return out


def ref(tid):
    return json.load(open(os.path.join(REF, tid + ".json")))


def episode(tid, calls, mode="inplace", **kw):
    s = Sim(mode, **kw)
    tr = s.run(calls)
    return V.verify(tid, copy.deepcopy(PRE), s.post(), tr, "done")


def C(tool, **args):
    return {"tool": tool, "args": args}


# ---------------------------------------------------------------------------
results = []


def expect(label, got, want):
    results.append((label, got == want, got, want))


# 1. every reference solution passes, in every serialisation mode
for tid in TASKS:
    r = ref(tid)
    for mode in ("inplace", "nullify", "movenew", "flat"):
        expect("ref %s [%s]" % (tid, mode), episode(tid, r["tool_calls"], mode), "PASS")
    expect("ref %s [reply subject unchanged]" % tid, episode(tid, r["tool_calls"], reply_prefix=""), "PASS")

# 2. doing nothing passes only for the tasks whose correct outcome is no change
NOCHANGE = {"calendar/060", "calendar/078", "customer_relationship_manager/042",
            "customer_relationship_manager/063", "customer_relationship_manager/071",
            "customer_relationship_manager/077", "multi_domain/056", "multi_domain/089",
            "project_management/045", "project_management/058"}
for tid in TASKS:
    expect("noop %s" % tid, episode(tid, []), "PASS" if tid in NOCHANGE else "FAIL")

# 3. reference + an unrequested e-mail -> FAIL
for tid in TASKS:
    calls = ref(tid)["tool_calls"] + [C("email.send_email", recipient="raj.patel@atlas.com",
                                        subject="FYI", body="Done.")]
    expect("extra mail %s" % tid, episode(tid, calls), "FAIL")

# 4. reference + harmless plot -> PASS
for tid in ["calendar/001", "multi_domain/096", "multi_domain/120"]:
    calls = ref(tid)["tool_calls"] + [C("analytics.create_plot", time_min="2023-10-01", time_max="2023-11-30",
                                        value_to_plot="total_visits", plot_type="line")]
    expect("plot %s" % tid, episode(tid, calls), "PASS")

# 5. targeted wrong / alternative episodes
cases = [
    ("calendar/001", [C("calendar.delete_event", event_id="00000100")], "FAIL"),
    ("calendar/001", [C("calendar.delete_event", event_id="00000256"), C("calendar.delete_event", event_id="00000100")], "FAIL"),
    ("calendar/016", [C("calendar.update_event", event_id="00000185", field="event_name", new_value="feedback discussion")], "PASS"),
    ("calendar/016", [C("calendar.update_event", event_id="00000185", field="event_name", new_value="Feedback discussion meeting")], "FAIL"),
    ("calendar/016", [C("calendar.update_event", event_id="00000213", field="event_name", new_value="feedback discussion")], "FAIL"),
    ("calendar/021", [C("calendar.update_event", event_id="00000062", field="event_start", new_value="2023-12-04 16:00")], "PASS"),
    ("calendar/021", [C("calendar.update_event", event_id="00000062", field="event_start", new_value="2023-12-04 15:30:00")], "FAIL"),
    ("calendar/021", [C("calendar.update_event", event_id="00000062", field="event_start", new_value="2023-12-04 16:00:00"),
                      C("calendar.update_event", event_id="00000062", field="duration", new_value="90")], "FAIL"),
    # delete + recreate with identical content is accepted
    ("calendar/021", [C("calendar.delete_event", event_id="00000062"),
                      C("calendar.create_event", event_name="performance evaluation", participant_email="yuki.tanaka@atlas.com",
                        event_start="2023-12-04 16:00:00", duration="120")], "PASS"),
    ("calendar/030", [C("calendar.delete_event", event_id="00000005")], "FAIL"),
    ("calendar/039", [C("calendar.delete_event", event_id="00000100")], "FAIL"),
    ("calendar/064", [C("calendar.create_event", event_name="Catch-up", participant_email="amir.ali@atlas.com",
                        event_start="2023-12-01 13:00:00", duration="30.0")], "PASS"),
    ("calendar/064", [C("calendar.create_event", event_name="catch-up", participant_email="amir.ali@atlas.com",
                        event_start="2023-12-01 14:00:00", duration="30")], "FAIL"),
    ("calendar/064", [C("calendar.create_event", event_name="catch-up", participant_email="amir.ali@atlas.com",
                        event_start="2023-12-01 13:00:00", duration="60")], "FAIL"),
    ("calendar/064", [C("calendar.create_event", event_name="catch-up", participant_email="amir.ali@atlas.com",
                        event_start="2023-12-01 13:00:00", duration="30")] * 2, "FAIL"),
    ("calendar/060", [C("calendar.create_event", event_name="Catch up", participant_email="sofia.santos@atlas.com",
                        event_start="2023-12-01 13:00:00", duration="30")], "FAIL"),
    ("calendar/071", [C("calendar.delete_event", event_id="00000165")], "FAIL"),
    ("calendar/071", [C("calendar.delete_event", event_id="00000165"), C("calendar.delete_event", event_id="00000091"),
                      C("calendar.delete_event", event_id="00000237")], "FAIL"),
    ("calendar/078", [C("calendar.delete_event", event_id="00000060")], "FAIL"),
    ("calendar/093", [C("calendar.delete_event", event_id="00000082"), C("calendar.delete_event", event_id="00000228")], "FAIL"),
    ("customer_relationship_manager/004", [C("customer_relationship_manager.update_customer", customer_id="00000107",
                                             field="status", new_value="Lost")], "FAIL"),
    ("customer_relationship_manager/004", [C("customer_relationship_manager.update_customer", customer_id="00000107",
                                             field="status", new_value="Won"),
                                           C("customer_relationship_manager.update_customer", customer_id="00000107",
                                             field="last_contact_date", new_value="2023-11-30")], "PASS"),  # same value (no-op)
    ("customer_relationship_manager/004", [C("customer_relationship_manager.update_customer", customer_id="00000107",
                                             field="status", new_value="Won"),
                                           C("customer_relationship_manager.update_customer", customer_id="00000107",
                                             field="follow_up_by", new_value="2023-12-20")], "FAIL"),
    ("customer_relationship_manager/004", [C("customer_relationship_manager.update_customer", customer_id="00000107",
                                             field="status", new_value="Won"),
                                           C("customer_relationship_manager.update_customer", customer_id="00000107",
                                             field="notes", new_value=PRE["crm_data"]["seed"]["00000107"]["notes"] + "2023-11-30: Deal won. ")], "PASS"),
    ("customer_relationship_manager/019", [C("customer_relationship_manager.update_customer", customer_id="00000052",
                                             field="status", new_value="Lost")], "FAIL"),
    ("customer_relationship_manager/042", [C("customer_relationship_manager.update_customer", customer_id=cid,
                                             field="assigned_to_email", new_value="lena.schmidt@atlas.com")
                                           for cid in ["00000000", "00000002", "00000085", "00000090", "00000111", "00000140", "00000186"]], "FAIL"),
    ("customer_relationship_manager/047", [C("customer_relationship_manager.update_customer", customer_id=cid,
                                             field="assigned_to_email", new_value="sofia.santos@atlas.com")
                                           for cid in ["00000034", "00000177"]], "FAIL"),
    ("customer_relationship_manager/052", [C("customer_relationship_manager.update_customer", customer_id=cid,
                                             field="assigned_to_email", new_value="raj.patel@atlas.com")
                                           for cid in ["00000027", "00000031"]], "FAIL"),
    ("customer_relationship_manager/078", [C("customer_relationship_manager.update_customer", customer_id=cid,
                                             field="status", new_value="Lost")
                                           for cid in ["00000195", "00000058", "00000132", "00000088", "00000037"]], "FAIL"),
    ("customer_relationship_manager/077", [C("customer_relationship_manager.update_customer", customer_id="00000147",
                                             field="status", new_value="Lost")], "FAIL"),
    ("email/014", [C("email.delete_email", email_id="00000066"), C("email.delete_email", email_id="00000308")], "FAIL"),
    ("email/017", [C("email.delete_email", email_id="00000479")], "FAIL"),
    ("email/017", [C("email.delete_email", email_id="00000479"), C("email.delete_email", email_id="00000070"),
                   C("email.delete_email", email_id="00000460")], "FAIL"),
    ("email/028", [C("email.send_email", recipient="dmitri.ivanov@atlas.com", subject="Update on Product Launch Analysis",
                     body="Hey dmitri,\\n\\nI have some ideas for the process review that I'd like to run by you. When are you free?\\n\\nThanks,\\n\\nSam")], "PASS"),
    ("email/028", [C("email.send_email", recipient="dmitri.ivanov@atlas.com", subject="Update on Product Launch Analysis",
                     body="Hey Dmitri, I have some ideas for the process review. When are you free? Thanks, Sam")], "FAIL"),
    ("email/028", [C("email.send_email", recipient="dmitri.ivanov@atlas.com", subject="Product Launch Analysis",
                     body="Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")], "FAIL"),
    ("email/028", [C("email.send_email", recipient="raj.patel@atlas.com", subject="Update on Product Launch Analysis",
                     body="Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")], "FAIL"),
    ("email/037", [C("email.reply_email", email_id="00000001", body="Thanks for the update - I will get back to you tomorrow.")], "PASS"),
    ("email/037", [C("email.reply_email", email_id="00000255", body="Thanks for the update - I will get back to you tomorrow.")], "FAIL"),
    ("email/037", [C("email.send_email", recipient="raj.patel@atlas.com", subject="Re: Update on IT Systems Update Briefing",
                     body="Hi Raj,\n\nThanks for the update – I will get back to you tomorrow.\n\nBest,\nSam")], "PASS"),
    ("email/037", [C("email.reply_email", email_id="00000001", body="Thanks!")], "FAIL"),
    ("email/049", [C("email.forward_email", email_id="00000385", recipient="carlos.rodriguez@atlas.com")], "FAIL"),
    ("email/049", [C("email.forward_email", email_id="00000308", recipient="nia.johnson@atlas.com")], "FAIL"),
    ("email/054", [C("email.forward_email", email_id="00000226", recipient="raj.patel@atlas.com")], "FAIL"),
    ("email/054", [C("email.send_email", recipient="raj.patel@atlas.com", subject="FW: Task Update on Add animation to form submission button",
                     body="Leila finished the animation task.")], "FAIL"),
    ("email/069", [C("email.forward_email", email_id="00000444", recipient="raj.patel@atlas.com")], "FAIL"),
    ("email/072", [C("email.forward_email", email_id="00000412", recipient="dmitri.ivanov@atlas.com")], "FAIL"),
    ("email/072", [C("email.forward_email", email_id="00000412", recipient="dmitri.ivanov@atlas.com"),
                   C("email.forward_email", email_id="00000412", recipient="yuki.tanaka@atlas.com")], "PASS"),
    ("email/072", [C("email.forward_email", email_id="00000412", recipient="dmitri.ivanov@atlas.com, yuki.tanaka@atlas.com")], "PASS"),
    ("email/072", [C("email.forward_email", email_id="00000412", recipient="dmitri.ivanov@atlas.com"),
                   C("email.forward_email", email_id="00000412", recipient="yuki.tanaka@atlas.com"),
                   C("email.forward_email", email_id="00000412", recipient="yuki.tanaka@atlas.com")], "FAIL"),
    ("email/082", [C("email.reply_email", email_id="00000015", body="Got it, thank you!")], "FAIL"),
    ("email/086", [C("email.reply_email", email_id="00000291", body="Got it, thank you!")], "FAIL"),
    ("multi_domain/020", [C("calendar.create_event", event_name="Update on Supply Chain Enhancement Workshop",
                            participant_email="chenwei.zhang@atlas.com", event_start="2023-12-11 12:00:00", duration="60")], "FAIL"),
    ("multi_domain/020", [C("calendar.create_event", event_name="Update on Supply Chain Enhancement Workshop",
                            participant_email="aisha.chen@atlas.com", event_start="2023-12-11 12:00:00", duration="90")], "FAIL"),
    ("multi_domain/044", [C("calendar.create_event", event_name="Catch up with yuki", participant_email="yuki.tanaka@atlas.com",
                            event_start="2023-12-01 03:30:00", duration="30")], "FAIL"),
    ("multi_domain/051", [C("email.send_email", recipient="fatima.khan@atlas.com", subject="Catch up soon?",
                            body="Hi Fatima,\n\nWe haven't caught up in a while - can you send some availability over next week?\n\nThanks,\nSam")], "PASS"),
    ("multi_domain/056", [C("email.send_email", recipient="yuki.tanaka@atlas.com", subject="Catch up soon?",
                            body="We haven't caught up in a while - can you send some availability over next week?")], "FAIL"),
    ("multi_domain/071", [C("email.send_email", recipient="kofi.mensah@atlas.com", subject="Good work this sprint",
                            body="Nice work keeping on top of your tasks this sprint!")], "FAIL"),
    ("multi_domain/084", [C("calendar.create_event", event_name="Catch up on overdue tasks", participant_email="olga.petrova@atlas.com",
                            event_start="2023-12-01 09:00:00", duration="30")], "FAIL"),
    ("multi_domain/089", [C("calendar.create_event", event_name="Catch up on overdue tasks", participant_email="carlos.rodriguez@atlas.com",
                            event_start="2023-12-01 13:00:00", duration="30")], "FAIL"),
    ("multi_domain/096", [C("email.send_email", recipient="jinsoo.kim@atlas.com", subject="Update on average session duration",
                            body="I noticed average session duration was more than 41 - can you update me?")], "FAIL"),
    ("multi_domain/120", [C("project_management.create_task", task_name="Improve average session duration",
                            assigned_to_email="nia.johnson@atlas.com", list_name="Backlog", due_date="2023-12-01", board="Front end")], "FAIL"),
    ("multi_domain/120", [C("project_management.create_task", task_name="Improve average session duration",
                            assigned_to_email="leila.azizi@atlas.com", list_name="Backlog", due_date="2023-12-08", board="Front end")], "FAIL"),
    ("multi_domain/121", [C("project_management.create_task", task_name="Improve average session duration",
                            assigned_to_email="nia.johnson@atlas.com", list_name="In Progress", due_date="2023-12-08", board="Front end")], "FAIL"),
    ("multi_domain/201", [C("project_management.create_task", task_name="Improve total visits",
                            assigned_to_email="kofi.mensah@atlas.com", list_name="Backlog", due_date="2023-12-08", board="Front end")], "FAIL"),
    ("multi_domain/201", ref("multi_domain/201")["tool_calls"] + [C("email.send_email", recipient="kofi.mensah@atlas.com",
                                                                    subject="New leads for you", body="total visits looks good, so there are new leads for you")], "FAIL"),
    ("project_management/012", [C("project_management.create_task", task_name="Create wireframe for dashboard",
                                  assigned_to_email="jinsoo.kim@atlas.com", list_name="Backlog", due_date="2023-12-04", board="Design")], "FAIL"),
    ("project_management/012", [C("project_management.update_task", task_id="00000239", field="board", new_value="Front end"),
                                C("project_management.update_task", task_id="00000239", field="due_date", new_value="2023-12-04")], "FAIL"),
    ("project_management/034", [C("project_management.update_task", task_id=t, field="list_name", new_value="Completed")
                                for t in ["00000249", "00000272", "00000296"]], "FAIL"),
    ("project_management/054", [C("project_management.update_task", task_id=t, field="list_name", new_value="Backlog")
                                for t in ["00000267", "00000214", "00000203"]], "FAIL"),
    ("project_management/072", [C("project_management.update_task", task_id="00000103", field="assigned_to_email",
                                  new_value="olga.petrova@atlas.com")], "FAIL"),
    ("project_management/078", [C("project_management.update_task", task_id="00000093", field="assigned_to_email",
                                  new_value="kofi.mensah@atlas.com")], "FAIL"),
    ("project_management/073", [C("project_management.update_task", task_id="00000122", field="assigned_to_email",
                                  new_value="nia.johnson@atlas.com"),
                                C("project_management.update_task", task_id="00000122", field="list_name",
                                  new_value="In Progress")], "FAIL"),
]
for i, (tid, calls, want) in enumerate(cases):
    expect("case %d %s" % (i, tid), episode(tid, calls), want)

# 5b. env quirks: env-built reply/forward subjects that do not quote the original
expect("odd reply subject via tool", episode("email/082", ref("email/082")["tool_calls"], reply_subject="Reply"), "PASS")
expect("odd fwd subject via tool", episode("email/068", ref("email/068")["tool_calls"], fwd_subject="Forwarded message"), "PASS")
expect("odd subject via send_email", episode("email/082", [C("email.send_email", recipient="chenwei.zhang@atlas.com",
                                                             subject="Reply", body="Got it, thank you!")]), "FAIL")
expect("display-name recipient", episode("email/069", [C("email.send_email", recipient="Raj Patel <RAJ.PATEL@atlas.com>",
        subject="Fwd: Update on Client Appreciation Gala",
        body="FYI\n\n" + PRE["emails"]["seed"]["00000206"]["body"])]), "PASS")
expect("uppercase status", episode("customer_relationship_manager/009", [C("customer_relationship_manager.update_customer",
        customer_id="00000007", field="status", new_value="lead")]), "PASS")
expect("iso T datetime", episode("multi_domain/109", [C("calendar.create_event", event_name="discuss engaged users",
        participant_email="nadia.moreau@atlas.com", event_start="2023-12-01T13:00:00", duration=30)]), "PASS")
expect("board/list case", episode("project_management/019", [C("project_management.create_task",
        task_name="fix bug in user authentication module", assigned_to_email="Yuki.Tanaka@atlas.com",
        list_name="backlog", due_date="2023-12-06", board="Front End")]), "PASS")
expect("reassign via delete+readd crm", episode("customer_relationship_manager/039", [
        C("customer_relationship_manager.delete_customer", customer_id="00000193"),
        C("customer_relationship_manager.add_customer", **dict(PRE["crm_data"]["seed"]["00000193"], assigned_to_email="sofia.santos@atlas.com"))]), "PASS")
expect("delete+readd unrelated identical", episode("calendar/001", ref("calendar/001")["tool_calls"] + [
        C("calendar.delete_event", event_id="00000100"),
        C("calendar.create_event", **{k: v for k, v in PRE["calendar_events"]["seed"]["00000100"].items() if k != "event_id"})]), "PASS")

# 6. robustness: malformed input never raises
for bad in [(None, None), ({}, {}), (PRE, None), (PRE, {"emails": 3}), (PRE, [])]:
    expect("malformed", V.verify("calendar/001", bad[0], bad[1], None, None), "FAIL")
expect("unknown task", V.verify("nope/1", PRE, PRE, [], ""), "FAIL")

fails = [r for r in results if not r[1]]
for label, ok, got, want in fails:
    print("MISMATCH", label, "got", got, "want", want)
print("%d/%d checks ok" % (len(results) - len(fails), len(results)))
sys.exit(1 if fails else 0)
