"""Hand-made episodes for verifier.py.

A tiny simulator applies tool calls to the seed state and writes `post` the way
the environment owner described ({columns, seed, new}, new rows without id and
sorted by content, max-id reuse showing up under seed).

Run:  python3 test_verifier.py
"""

import copy
import json
import os
import sys
import time

from verifier import verify

SPEC = os.environ.get(
    "SPEC_DIR",
    "<data>/spec",
)
PRE = json.load(open(os.path.join(SPEC, "pre_states", "state_000.json")))
TASKS = [t["task_id"] for t in json.load(open(os.path.join(SPEC, "tasks.json")))]

IDF = {"calendar_events": "event_id", "crm_data": "customer_id", "emails": "email_id",
       "project_tasks": "task_id"}
TS = {"$type": "Timestamp", "value": "2023-11-30 00:00:00"}


class Sim:
    def __init__(self, pre):
        self.pre = pre
        self.rows = {t: copy.deepcopy(pre[t]["seed"]) for t in IDF}
        self.seed_ids = {t: set(pre[t]["seed"]) for t in IDF}
        self.plots = list(pre["plots_data"]["file_paths"])
        self.trace = []

    def _nid(self, t):
        ids = self.rows[t]
        return str(int(max(ids)) + 1).zfill(8)

    def _log(self, tool, args, result, ok=True, error=None):
        self.trace.append({"tool": tool, "args": args, "ok": ok, "result": result, "error": error})
        return result

    def call(self, tool, **a):
        fn = tool.split(".")[-1]
        R = self.rows
        if fn == "create_event":
            i = self._nid("calendar_events")
            d = a.get("duration")
            R["calendar_events"][i] = {"event_id": i, "event_name": a.get("event_name"),
                                       "participant_email": (a.get("participant_email") or "").lower(),
                                       "event_start": a.get("event_start"),
                                       "duration": str(d) if d is not None else None}
            return self._log(tool, a, i)
        if fn == "delete_event":
            i = a["event_id"]
            if i in R["calendar_events"]:
                del R["calendar_events"][i]
                return self._log(tool, a, "Event deleted successfully.")
            return self._log(tool, a, "Event not found.")
        if fn == "update_event":
            R["calendar_events"][a["event_id"]][a["field"]] = a["new_value"]
            return self._log(tool, a, "Event updated successfully.")
        if fn in ("send_email", "reply_email", "forward_email"):
            if fn == "send_email":
                to, subj, body = a["recipient"], a["subject"], a["body"]
            else:
                src = R["emails"][a["email_id"]]
                if fn == "reply_email":
                    to, subj, body = src["sender/recipient"], src["subject"], a["body"]
                else:
                    to, subj, body = a["recipient"], "FW: " + src["subject"], src["body"]
            i = self._nid("emails")
            R["emails"][i] = {"email_id": i, "inbox/outbox": "outbox", "sender/recipient": to.lower(),
                              "subject": subj, "sent_datetime": dict(TS), "body": body}
            msg = {"send_email": "Email sent successfully.", "reply_email": "Email replied successfully.",
                   "forward_email": "Email forwarded successfully."}[fn]
            return self._log(tool, a, msg)
        if fn == "delete_email":
            i = a["email_id"]
            if i in R["emails"]:
                del R["emails"][i]
                return self._log(tool, a, "Email deleted successfully.")
            return self._log(tool, a, "Email not found.")
        if fn == "update_customer":
            R["crm_data"][a["customer_id"]][a["field"]] = a["new_value"]
            return self._log(tool, a, "Customer updated successfully.")
        if fn == "delete_customer":
            del R["crm_data"][a["customer_id"]]
            return self._log(tool, a, "Customer deleted successfully.")
        if fn == "add_customer":
            i = self._nid("crm_data")
            row = {c: None for c in self.pre["crm_data"]["columns"]}
            row.update(a)
            row["customer_id"] = i
            R["crm_data"][i] = row
            return self._log(tool, a, i)
        if fn == "create_task":
            i = self._nid("project_tasks")
            R["project_tasks"][i] = {"task_id": i, "task_name": a["task_name"],
                                     "assigned_to_email": a["assigned_to_email"].lower(),
                                     "list_name": a["list_name"], "due_date": a["due_date"],
                                     "board": a["board"]}
            return self._log(tool, a, i)
        if fn == "update_task":
            R["project_tasks"][a["task_id"]][a["field"]] = a["new_value"]
            return self._log(tool, a, "Task updated successfully.")
        if fn == "delete_task":
            del R["project_tasks"][a["task_id"]]
            return self._log(tool, a, "Task deleted successfully.")
        if fn == "create_plot":
            p = "plots/x.png"
            self.plots.append(p)
            return self._log(tool, a, p)
        # reads
        return self._log(tool, a, [])

    def post(self):
        out = copy.deepcopy(self.pre)
        for t, idf in IDF.items():
            seed = {i: r for i, r in self.rows[t].items() if i in self.seed_ids[t]}
            new = [{k: v for k, v in r.items() if k != idf}
                   for i, r in self.rows[t].items() if i not in self.seed_ids[t]]
            new.sort(key=lambda r: json.dumps(r, sort_keys=True))
            out[t] = {"columns": self.pre[t]["columns"], "seed": seed, "new": new}
        out["plots_data"] = {"columns": ["file_path"], "file_paths": self.plots}
        return out


def run(task, calls):
    s = Sim(PRE)
    for c in calls:
        tool, a = c[0], c[1]
        s.call(tool, **a)
    return s.post(), s.trace


# ---------------------------------------------------------------- helpers
def ce(name, who, start, dur="30"):
    return ("calendar.create_event", dict(event_name=name, participant_email=who, event_start=start, duration=dur))


def de(i):
    return ("calendar.delete_event", dict(event_id=i))


def ue(i, f, v):
    return ("calendar.update_event", dict(event_id=i, field=f, new_value=v))


def uc(i, f, v):
    return ("customer_relationship_manager.update_customer", dict(customer_id=i, field=f, new_value=v))


def dc(i):
    return ("customer_relationship_manager.delete_customer", dict(customer_id=i))


def se(to, subj, body):
    return ("email.send_email", dict(recipient=to, subject=subj, body=body))


def re_(i, body):
    return ("email.reply_email", dict(email_id=i, body=body))


def fw(i, to):
    return ("email.forward_email", dict(email_id=i, recipient=to))


def dm(i):
    return ("email.delete_email", dict(email_id=i))


def ct(name, who, due, board="Front end", lst="Backlog"):
    return ("project_management.create_task", dict(task_name=name, assigned_to_email=who, list_name=lst,
                                                   due_date=due, board=board))


def ut(i, f, v):
    return ("project_management.update_task", dict(task_id=i, field=f, new_value=v))


def dt(i):
    return ("project_management.delete_task", dict(task_id=i))


def read(tool="email.search_emails", **a):
    return (tool, a)


F1 = "2023-12-01 13:00:00"
BODY28 = ("Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
          "When are you free?\n\nThanks,\n\nSam")
EM = PRE["emails"]["seed"]

GOLD = {
    "calendar/001": [de("00000256")],
    "calendar/016": [ue("00000185", "event_name", "feedback discussion")],
    "calendar/021": [ue("00000062", "event_start", "2023-12-04 16:00:00")],
    "calendar/030": [de("00000091")],
    "calendar/038": [de("00000121")],
    "calendar/039": [de("00000047")],
    "calendar/060": [],
    "calendar/064": [ce("catch-up", "amir.ali@atlas.com", F1)],
    "calendar/069": [ce("catch-up", "carlos.rodriguez@atlas.com", F1)],
    "calendar/071": [de("00000165"), de("00000091")],
    "calendar/078": [],
    "calendar/093": [de("00000082")],
    "customer_relationship_manager/004": [uc("00000107", "status", "Won")],
    "customer_relationship_manager/008": [uc("00000027", "status", "Won")],
    "customer_relationship_manager/009": [uc("00000007", "status", "Lead")],
    "customer_relationship_manager/019": [dc("00000052")],
    "customer_relationship_manager/039": [uc("00000193", "assigned_to_email", "sofia.santos@atlas.com")],
    "customer_relationship_manager/042": [],
    "customer_relationship_manager/047": [uc(i, "assigned_to_email", "sofia.santos@atlas.com")
                                          for i in ("00000034", "00000110", "00000177")],
    "customer_relationship_manager/052": [uc("00000027", "assigned_to_email", "raj.patel@atlas.com")],
    "customer_relationship_manager/063": [],
    "customer_relationship_manager/071": [],
    "customer_relationship_manager/077": [],
    "customer_relationship_manager/078": [uc(i, "status", "Lost")
                                          for i in ("00000088", "00000132", "00000058", "00000195")],
    "email/014": [dm("00000066")],
    "email/017": [dm("00000070"), dm("00000479")],
    "email/028": [se("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", BODY28)],
    "email/037": [re_("00000001", "Thanks for the update - I will get back to you tomorrow.")],
    "email/049": [fw("00000308", "carlos.rodriguez@atlas.com")],
    "email/054": [fw("00000349", "raj.patel@atlas.com")],
    "email/056": [fw("00000415", "yuki.tanaka@atlas.com")],
    "email/068": [fw("00000429", "anaya.patel@atlas.com")],
    "email/069": [fw("00000206", "raj.patel@atlas.com")],
    "email/072": [fw("00000412", "dmitri.ivanov@atlas.com"), fw("00000412", "yuki.tanaka@atlas.com")],
    "email/082": [re_("00000211", "Got it, thank you!")],
    "email/086": [re_("00000188", "Got it, thank you!")],
    "multi_domain/020": [ce("Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com",
                            "2023-12-11 12:00:00", "90")],
    "multi_domain/044": [ce("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00")],
    "multi_domain/051": [se("fatima.khan@atlas.com", "Catch up soon?",
                            "We haven't caught up in a while - can you send some availability over next week?")],
    "multi_domain/056": [],
    "multi_domain/071": [se("kofi.mensah@atlas.com", "Overdue tasks",
                            "You have a few overdue tasks - can you update me on them?")],
    "multi_domain/084": [ce("Catch up on overdue tasks", "olga.petrova@atlas.com", F1)],
    "multi_domain/089": [],
    "multi_domain/096": [se("jinsoo.kim@atlas.com", "Update on average session duration",
                            "I noticed average session duration was less than 41 - can you update me?")],
    "multi_domain/109": [ce("Discuss engaged users", "nadia.moreau@atlas.com", F1)],
    "multi_domain/120": [ct("Improve average session duration", "nia.johnson@atlas.com", "2023-12-08")],
    "multi_domain/121": [ct("Improve average session duration", "nia.johnson@atlas.com", "2023-12-08")],
    "multi_domain/201": [ct("Improve total visits", "kofi.mensah@atlas.com", "2023-12-08"),
                         ce("Discuss total visits", "kofi.mensah@atlas.com", F1)],
    "project_management/012": [ct("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-04")],
    "project_management/019": [ct("Fix bug in user authentication module", "yuki.tanaka@atlas.com",
                                  "2023-12-06")],
    "project_management/033": [ut("00000035", "list_name", "Completed")],
    "project_management/034": [ut(i, "list_name", "Completed")
                               for i in ("00000249", "00000272", "00000296", "00000280")],
    "project_management/035": [ut("00000035", "list_name", "Completed")],
    "project_management/045": [],
    "project_management/048": [ut("00000137", "assigned_to_email", "yuki.tanaka@atlas.com")],
    "project_management/054": [ut(i, "list_name", "Backlog") for i in ("00000214", "00000267")],
    "project_management/058": [],
    "project_management/072": [ut("00000162", "assigned_to_email", "olga.petrova@atlas.com")],
    "project_management/073": [ut("00000122", "assigned_to_email", "nia.johnson@atlas.com")],
    "project_management/078": [ut("00000066", "assigned_to_email", "kofi.mensah@atlas.com")],
}

PASS_CASES = {
    # leniency: case/whitespace on unquoted text, alternative due date, Re:/Fwd: prefixes, composed forwards
    "calendar/016": [[ue("00000185", "event_name", "  Feedback Discussion ")],
                     [ue("00000185", "event_name", "x"), ue("00000185", "event_name", "feedback discussion")]],
    "calendar/064": [[ce("catch-up", "Amir.Ali@atlas.com", F1, 30)],
                     [ce("catch-up", "amir.ali@atlas.com", F1), ce("dup", "amir.ali@atlas.com", F1),
                      de("00000301")]],
    "multi_domain/120": [[ct("Improve average session duration", "nia.johnson@atlas.com", "2023-12-01")]],
    "multi_domain/201": [[ct("Improve total visits", "kofi.mensah@atlas.com", "2023-12-01"),
                          ce("Discuss total visits", "kofi.mensah@atlas.com", F1),
                          read("analytics.total_visits_count", time_min="2023-09-18")]],
    "email/037": [[se("raj.patel@atlas.com", "Re: Update on IT Systems Update Briefing",
                      "Thanks for the update - I will get back to you tomorrow.")],
                  [se("raj.patel@atlas.com", "RE: re: update on it systems update briefing",
                      " Thanks for the update - I will get back to you tomorrow.\n")]],
    "email/049": [[se("carlos.rodriguez@atlas.com", "Fwd: Update on introductory call",
                      "Hi Carlos, forwarding this from Nia.\n\n" + EM["00000308"]["body"])]],
    "email/072": [[fw("00000412", "dmitri.ivanov@atlas.com"), fw("00000500", "yuki.tanaka@atlas.com")]],
    "email/082": [[se("chenwei.zhang@atlas.com", "Re: Task Update on Fix alignment issue in homepage",
                      "Got it, thank you!")]],
    "project_management/012": [[ct("create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-04")],
                               [ct("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-04"),
                                ct("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-04"),
                                dt("00000301")]],
    "project_management/054": [[ut("00000214", "list_name", "Completed"), ut("00000214", "list_name", "Backlog"),
                                ut("00000267", "list_name", "Backlog")]],
    "calendar/078": [[read("calendar.search_events", query="")]],
    "customer_relationship_manager/042": [[]],
}

FAIL_CASES = {
    "calendar/001": [[], [de("00000100")], [de("00000256"), de("00000100")],
                     [de("00000256"), ce("x", "a@b.com", F1)]],
    "calendar/016": [[ue("00000185", "event_name", "feedback discussion.")],
                     [ue("00000213", "event_name", "feedback discussion")],
                     [de("00000185"), ce("feedback discussion", "chenwei.zhang@atlas.com", "2023-12-08 15:30:00")],
                     [ue("00000185", "event_name", "feedback discussion"), ue("00000185", "duration", "60")]],
    "calendar/021": [[ue("00000062", "event_start", "2023-12-04T16:00:00")],
                     [ue("00000062", "event_start", "2023-12-04 16:00")],
                     [ue("00000062", "event_start", "2023-12-04 16:00:00"), ue("00000062", "duration", "120 ")]],
    "calendar/060": [[ce("catch-up", "sofia.santos@atlas.com", F1)]],
    "calendar/064": [[ce("Catch-up", "amir.ali@atlas.com", F1)], [ce("catch-up", "amir.ali@atlas.com", F1, "30.0")],
                     [ce("catch-up", "amir.ali@atlas.com", "2023-12-01 09:00:00")],
                     [ce("catch-up", "amir.ali@atlas.com", F1), ce("catch-up", "amir.ali@atlas.com", F1)],
                     [ce("catch-up", "amir.ali@atlas.com", F1),
                      se("amir.ali@atlas.com", "catch-up", "Booked a catch-up")]],
    "calendar/071": [[de("00000165")], [de("00000165"), de("00000091"), de("00000237")]],
    "calendar/078": [[de("00000060")]],
    "customer_relationship_manager/004": [[uc("00000107", "status", "won")],
                                          [uc("00000107", "status", "Won"), uc("00000107", "notes", "x")]],
    "customer_relationship_manager/042": [[uc("00000085", "assigned_to_email", "lena.schmidt@atlas.com")]],
    "customer_relationship_manager/047": [[uc(i, "assigned_to_email", "sofia.santos@atlas.com")
                                           for i in ("00000034", "00000110")],
                                          [uc(i, "assigned_to_email", "sofia.santos@atlas.com")
                                           for i in ("00000034", "00000110", "00000177", "00000016")]],
    "customer_relationship_manager/078": [[uc(i, "status", "Lost") for i in ("00000088", "00000132", "00000058")],
                                          [uc(i, "status", "Lost") for i in
                                           ("00000088", "00000132", "00000058", "00000195", "00000037")]],
    "customer_relationship_manager/019": [[dc("00000052"), ("customer_relationship_manager.add_customer",
                                                            dict(customer_name="Jaden White",
                                                                 assigned_to_email="raj.patel@atlas.com",
                                                                 status="Won"))]],
    "email/014": [[], [dm("00000066"), dm("00000409")],
                  [se("nia.johnson@atlas.com", "hi", "hello"), dm("00000500"), dm("00000066")]],
    "email/017": [[dm("00000479")], [dm("00000479"), dm("00000070"), dm("00000460")]],
    "email/028": [[se("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", BODY28.replace("\n", "\\n"))],
                  [se("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis",
                      BODY28.replace("\n\n", "\n"))],
                  [se("dmitri.ivanov@atlas.com", "update on product launch analysis", BODY28)],
                  [se("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", BODY28 + "\n\nBest")],
                  [se("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", BODY28),
                   se("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", BODY28), dm("00000501")]],
    "email/037": [[re_("00000001", "Hi Raj, Thanks for the update - I will get back to you tomorrow.")],
                  [se("raj.patel@atlas.com", "Update on IT Systems Update Briefing - reply",
                      "Thanks for the update - I will get back to you tomorrow.")]],
    "email/049": [[], [fw("00000308", "carlos.rodriguez@atlas.com"), fw("00000403", "carlos.rodriguez@atlas.com")],
                  [se("carlos.rodriguez@atlas.com", "FW: Update on introductory call",
                      "Nia says thanks for the invite.")],
                  [se("carlos.rodriguez@atlas.com", "FW: Update on introductory call",
                      EM["00000308"]["body"] + "\n\n" + EM["00000403"]["body"])]],
    "email/069": [[fw("00000444", "raj.patel@atlas.com")]],
    "email/072": [[fw("00000412", "dmitri.ivanov@atlas.com, yuki.tanaka@atlas.com")],
                  [fw("00000412", "dmitri.ivanov@atlas.com")]],
    "email/086": [[re_("00000291", "Got it, thank you!")]],
    "multi_domain/051": [[]],
    "multi_domain/056": [[se("yuki.tanaka@atlas.com", "Catch up soon?",
                             "We haven't caught up in a while - can you send some availability over next week?")]],
    "multi_domain/071": [[se("kofi.mensah@atlas.com", "Good work this sprint",
                             "Nice work keeping on top of your tasks this sprint!")]],
    "multi_domain/089": [[ce("Catch up on overdue tasks", "carlos.rodriguez@atlas.com", F1)]],
    "multi_domain/109": [[], [ce("Discuss engaged users", "nadia.moreau@atlas.com", F1),
                              ("analytics.create_plot", dict(time_min="2023-09-10"))]],
    "multi_domain/120": [[ct("Improve average session duration", "leila.azizi@atlas.com", "2023-12-08")],
                         [ct("Improve average session duration", "nia.johnson@atlas.com", "2023-12-08",
                             board="Front End")],
                         [ct("Improve average session duration", "nia.johnson@atlas.com", "2023-12-15")]],
    "multi_domain/201": [[ct("Improve total visits", "kofi.mensah@atlas.com", "2023-12-08")],
                         [se("kofi.mensah@atlas.com", "New leads for you",
                             "total visits looks good, so there are new leads for you")]],
    "project_management/034": [[ut("00000249", "list_name", "Completed")]],
    "project_management/054": [[ut(i, "list_name", "Backlog") for i in ("00000214", "00000267", "00000203")]],
    "project_management/058": [[ut("00000116", "list_name", "Backlog")]],
    "project_management/072": [[ut("00000103", "assigned_to_email", "olga.petrova@atlas.com")]],
    "project_management/012": [[ct("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-04",
                                   board="Design")],
                               [ct("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-04"),
                                ct("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-04")]],
    "project_management/078": [[dt("00000299"), ct("x", "a@atlas.com", "2023-12-01"),
                                ut("00000066", "assigned_to_email", "kofi.mensah@atlas.com")]],
}


def main():
    bad = 0
    n = 0
    t0 = time.time()
    worst = 0.0
    assert set(GOLD) == set(TASKS), set(TASKS) ^ set(GOLD)
    for task in TASKS:
        cases = [("gold", GOLD[task], "PASS")]
        cases += [("pass%d" % k, c, "PASS") for k, c in enumerate(PASS_CASES.get(task, []))]
        cases += [("fail%d" % k, c, "FAIL") for k, c in enumerate(FAIL_CASES.get(task, []))]
        for name, calls, want in cases:
            post, trace = run(task, calls)
            s = time.time()
            got = verify(task, copy.deepcopy(PRE), post, trace, "done")
            worst = max(worst, time.time() - s)
            n += 1
            if got != want:
                bad += 1
                print("MISMATCH", task, name, "want", want, "got", got)
    # cross-check: gold of task A must not pass task B unless the outcomes coincide
    for a in TASKS:
        post, trace = run(a, GOLD[a])
        for b in TASKS:
            if a == b:
                continue
            same = sorted(map(str, GOLD[a])) == sorted(map(str, GOLD[b]))
            got = verify(b, PRE, post, trace, None)
            n += 1
            if (got == "PASS") != same and not (same is False and _equivalent(a, b)):
                bad += 1
                print("CROSS", a, "->", b, got)
    # malformed input never raises
    for args in [(None, None, None, None, None), ("calendar/001", {}, {}, [], None),
                 ("calendar/001", PRE, {"emails": 3}, [], None), ("nope", PRE, PRE, [], None),
                 ("calendar/001", PRE, PRE, "x", None), ("calendar/060", PRE, PRE, None, None),
                 ("calendar/060", PRE, PRE, [1, None, {"tool": 5}], None)]:
        got = verify(*args)
        n += 1
        exp = "PASS" if args[0] == "calendar/060" else "FAIL"
        if got != exp:
            bad += 1
            print("MALFORMED", args[0], got)
    print("%d checks, %d mismatches, %.2fs total, worst call %.3fs" % (n, bad, time.time() - t0, worst))
    return bad


def _equivalent(a, b):
    # tasks whose gold outcomes are equal states even if calls differ textually
    eq = [{"multi_domain/120", "multi_domain/121"},
          {"project_management/033", "project_management/035"}]
    return any({a, b} <= s for s in eq)


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
