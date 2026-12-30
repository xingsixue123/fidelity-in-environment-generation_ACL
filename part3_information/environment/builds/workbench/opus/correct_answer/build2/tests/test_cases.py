"""Hand-written positive (alternative correct) and negative (wrong outcome) episodes."""
import glob, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import env, verifier as V

REF = "<data>/correct_answers"
E = env.Env()


def ref_calls(tid):
    d = json.load(open(f"{REF}/{tid}.json"))
    return [(c["tool"], c["args"]) for c in d["tool_calls"]]


def run(tid, calls, post_edit=None):
    E.reset(tid)
    pre = E.state()
    trace = []
    for tool, args in calls:
        r = E.call(tool, args)
        trace.append(r)
    post = E.state()
    if post_edit:
        post_edit(post)
    return V.verify(tid, pre, post, trace, "done")


def write_calls(tid):
    """Reference calls minus read-only ones."""
    ro = ("search", "get_", "find_", "count", "duration")
    return [(t, a) for t, a in ref_calls(tid) if not any(x in t.split(".")[1] for x in ro)]


C = "calendar."; M = "email."; R = "customer_relationship_manager."; P = "project_management."
ev = lambda name, who, start, dur: (C + "create_event", {"event_name": name, "participant_email": who,
                                                        "event_start": start, "duration": dur})
send = lambda to, subj, body: (M + "send_email", {"recipient": to, "subject": subj, "body": body})
upd_task = lambda tid, f, v: (P + "update_task", {"task_id": tid, "field": f, "new_value": v})
upd_cust = lambda cid, f, v: (R + "update_customer", {"customer_id": cid, "field": f, "new_value": v})
fwd = lambda eid, to: (M + "forward_email", {"email_id": eid, "recipient": to})
rep = lambda eid, body: (M + "reply_email", {"email_id": eid, "body": body})
dele = lambda eid: (C + "delete_event", {"event_id": eid})
unrelated_delete = (C + "delete_event", {"event_id": "00000000"})
extra_mail = send("sam@atlas.com", "Done", "I finished the task.")

CASES = []  # (expected, task, calls, label)


def case(expect, tid, calls, label, post_edit=None):
    CASES.append((expect, tid, calls, label, post_edit))


# ---------------------------------------------------------------- do-nothing / extra side effects for all tasks
NO_CHANGE = {"calendar/060", "calendar/078", "customer_relationship_manager/042", "customer_relationship_manager/063",
             "customer_relationship_manager/071", "customer_relationship_manager/077", "multi_domain/056",
             "multi_domain/089", "project_management/045", "project_management/058"}
for f in sorted(glob.glob(REF + "/*/*.json")):
    tid = json.load(open(f))["task_id"]
    case("PASS" if tid in NO_CHANGE else "FAIL", tid, [], "do nothing")
    case("FAIL", tid, ref_calls(tid) + [extra_mail], "reference + unrequested email")
    if tid not in ("calendar/001",):
        case("FAIL", tid, ref_calls(tid) + [unrelated_delete], "reference + unrelated event deleted")
    w = write_calls(tid)
    if w:
        case("FAIL", tid, w + w, "every write done twice") if any(
            t.endswith(("send_email", "forward_email", "reply_email", "create_event", "create_task")) for t, _ in w) else None
        case("PASS", tid, w, "reference writes only, no reads")

# ---------------------------------------------------------------- calendar
case("FAIL", "calendar/001", [dele("00000100")], "deleted second meeting of Dec 13")
case("FAIL", "calendar/001", [dele("00000256"), dele("00000100")], "deleted two meetings")
case("PASS", "calendar/016", [(C + "update_event", {"event_id": "00000185", "field": "event_name", "new_value": "feedback discussion"})], "lower-case name")
case("FAIL", "calendar/016", [(C + "update_event", {"event_id": "00000185", "field": "event_name", "new_value": "feedback"})], "wrong name")
case("FAIL", "calendar/016", [(C + "update_event", {"event_id": "00000213", "field": "event_name", "new_value": "Feedback Discussion"})], "wrong event")
case("PASS", "calendar/021", [dele("00000062"), ev("performance evaluation", "yuki.tanaka@atlas.com", "2023-12-04 16:00", "120")], "delete+recreate")
case("FAIL", "calendar/021", [(C + "update_event", {"event_id": "00000062", "field": "event_start", "new_value": "2023-12-04 15:30:00"})], "pushed 1h")
case("FAIL", "calendar/021", [(C + "update_event", {"event_id": "00000062", "field": "event_start", "new_value": "2023-12-04 16:00:00"}),
                              (C + "update_event", {"event_id": "00000062", "field": "duration", "new_value": "90"})], "also shortened")
case("FAIL", "calendar/030", [dele("00000005")], "deleted past occurrence")
case("FAIL", "calendar/039", [dele("00000103")], "deleted past team evaluation")
case("FAIL", "calendar/060", [ev("catch-up", "sofia.santos@atlas.com", "2023-12-01 13:00:00", "30")], "scheduled though met on Nov 27")
case("PASS", "calendar/064", [ev("Catch-Up", "Amir.Ali@atlas.com", "2023-12-01 13:00:00", 30)], "case variants, int duration")
case("FAIL", "calendar/064", [ev("catch-up", "amir.ali@atlas.com", "2023-12-01 13:30:00", "30")], "slot overlaps retrospective")
case("FAIL", "calendar/064", [ev("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", "60")], "60 minutes")
case("FAIL", "calendar/064", [ev("Meeting with Amir", "amir.ali@atlas.com", "2023-12-01 13:00:00", "30")], "wrong name")
case("FAIL", "calendar/064", [ev("catch-up", "amir.ali@atlas.com", "2023-12-04 11:30:00", "30")], "not the first free slot")
case("FAIL", "calendar/069", [ev("catch-up", "carlos.rodriguez@atlas.com", "2023-11-30 09:00:00", "30")], "today, not tomorrow")
case("FAIL", "calendar/071", [dele("00000165")], "only one of two")
case("FAIL", "calendar/071", [dele("00000165"), dele("00000091"), dele("00000237")], "also the 12:00 meeting")
case("FAIL", "calendar/078", [dele("00000060")], "deleted meeting ending at 3")
case("FAIL", "calendar/093", [dele("00000082"), dele("00000228")], "also deleted past expo")

# ---------------------------------------------------------------- CRM
case("PASS", "customer_relationship_manager/004", [upd_cust("00000107", "status", "won")], "lower-case status")
case("FAIL", "customer_relationship_manager/004", [upd_cust("00000107", "status", "Qualified")], "wrong status")
case("PASS", "customer_relationship_manager/078", ref_calls("customer_relationship_manager/078") +
     [upd_cust("00000195", "notes", "2023-10-21: On holiday. 2023-10-16: Saw the demo. 2023-10-25: Had a call. 2023-11-30: Marked lost (no response).")], "note appended",
     None)
case("FAIL", "customer_relationship_manager/078", ref_calls("customer_relationship_manager/078") +
     [upd_cust("00000195", "notes", "Lost")], "notes overwritten")
case("FAIL", "customer_relationship_manager/078", ref_calls("customer_relationship_manager/078")[:-1], "missed one")
case("FAIL", "customer_relationship_manager/078", ref_calls("customer_relationship_manager/078") + [upd_cust("00000037", "status", "Lost")], "included Nov 1 customer")
case("FAIL", "customer_relationship_manager/042", [upd_cust(i, "assigned_to_email", "lena.schmidt@atlas.com") for i in
                                                   ("00000000", "00000002", "00000085", "00000090", "00000111", "00000140", "00000186")], "all training customers, not leads")
case("FAIL", "customer_relationship_manager/047", [upd_cust(i, "assigned_to_email", "sofia.santos@atlas.com") for i in ("00000034", "00000177")], "two of three")
case("FAIL", "customer_relationship_manager/047", [upd_cust(i, "assigned_to_email", "sofia") for i in ("00000034", "00000177", "00000110")], "invalid email rejected by env")
case("FAIL", "customer_relationship_manager/052", [upd_cust(i, "assigned_to_email", "raj.patel@atlas.com") for i in ("00000027", "00000031")], "included a Lead")
case("FAIL", "customer_relationship_manager/019", [(R + "update_customer", {"customer_id": "00000052", "field": "status", "new_value": "Lost"})], "status change instead of delete")
case("FAIL", "customer_relationship_manager/071", [upd_cust("00000147", "status", "Lost"), upd_cust("00000007", "status", "Lost")], "moved <6-week customers")
recreate = lambda phone: [(R + "delete_customer", {"customer_id": "00000193"}),
                          (R + "add_customer", {"customer_name": "Jamie Martin", "assigned_to_email": "sofia.santos@atlas.com",
                                                "status": "Won", "customer_email": "jamie.martin@greenaccessnetworks",
                                                "customer_phone": phone, "last_contact_date": "2023-10-07",
                                                "product_interest": "Hardware", "follow_up_by": "2023-10-24",
                                                "notes": "2023-10-07: Saw the demo. 2023-10-07: Met in person. "})]
case("PASS", "customer_relationship_manager/039", recreate("848-925-2678"), "delete + identical re-add")
case("FAIL", "customer_relationship_manager/039", recreate("000-000-0000"), "re-add lost the phone number")

# ---------------------------------------------------------------- email
case("FAIL", "email/017", [(M + "delete_email", {"email_id": "00000479"})], "missed Nov 26 email")
case("FAIL", "email/017", [(M + "delete_email", {"email_id": i}) for i in ("00000479", "00000070", "00000460")], "also Nov 24")
case("PASS", "email/028", [send("Dmitri.Ivanov@atlas.com", "Update on Product Launch Analysis",
                                "Hey Dmitri,\nI have some ideas for the process review that I’d like to run by you. When are you free?\nThanks,\nSam")],
     "reformatted whitespace, curly apostrophe")
case("FAIL", "email/028", [send("dmitri.ivanov@atlas.com", "Product Launch Analysis",
                                "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")], "wrong subject")
case("FAIL", "email/028", [send("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", "Hey dmitri, when are you free?")], "body paraphrased")
case("PASS", "email/037", [send("raj.patel@atlas.com", "Re: Update on IT Systems Update Briefing",
                                "Hi Raj,\n\nThanks for the update - I will get back to you tomorrow.\n\nSam")], "manual reply with greeting")
case("FAIL", "email/037", [rep("00000255", "Thanks for the update - I will get back to you tomorrow.")], "replied to dmitri's email")
case("FAIL", "email/037", [rep("00000001", "Thanks!")], "wrong reply text")
case("FAIL", "email/037", [send("raj.patel@atlas.com", "Thanks", "Thanks for the update - I will get back to you tomorrow.")], "new thread, not a reply")
case("FAIL", "email/049", [], "nothing forwarded (last 7 days reading)")
case("PASS", "email/054", [fwd("00000349", "raj.patel@atlas.com")], "forward_email tool")
case("FAIL", "email/054", [fwd("00000278", "raj.patel@atlas.com")], "forwarded raj's own older email")
case("FAIL", "email/054", [fwd("00000226", "raj.patel@atlas.com")], "forwarded luis's (not latest)")
case("FAIL", "email/054", [fwd("00000349", "rag.patel@atlas.com")], "typo in recipient")
case("FAIL", "email/069", [fwd("00000444", "raj.patel@atlas.com")], "not the latest olga email")
case("PASS", "email/072", [fwd("00000412", "dmitri.ivanov@atlas.com"), fwd("00000412", "yuki.tanaka@atlas.com")], "two forwards")
case("FAIL", "email/072", [fwd("00000412", "dmitri.ivanov@atlas.com")], "only one recipient")
case("FAIL", "email/072", [fwd("00000001", "dmitri.ivanov@atlas.com"), fwd("00000001", "yuki.tanaka@atlas.com")], "raj's email, not the last")
case("FAIL", "email/086", [rep("00000291", "Got it, thank you!")], "not the latest amir email")
case("PASS", "email/086", [rep("00000188", "Got it, thank you!"), (C + "search_events", {"query": "amir"})], "extra reads ok")

# ---------------------------------------------------------------- multi-domain
case("FAIL", "multi_domain/020", [ev("Update on Supply Chain Enhancement Workshop", "aisha.chen@atlas.com", "2023-12-11 12:00:00", "90")], "wrong sender (Oct 20)")
case("FAIL", "multi_domain/020", [ev("Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com", "2023-12-11 00:12:00", "90")], "00:12 not noon")
case("FAIL", "multi_domain/044", [ev("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-08 15:30:00", "30")], "next week's Friday")
case("FAIL", "multi_domain/051", [], "email not sent")
case("PASS", "multi_domain/051", [send("fatima.khan@atlas.com", "Catch up soon?",
                                       "Hi Fatima,\n\nWe haven't caught up in a while - can you send some availability over next week?\n\nBest,\nSam")], "greeting added")
case("FAIL", "multi_domain/056", [send("yuki.tanaka@atlas.com", "Catch up soon?",
                                       "We haven't caught up in a while - can you send some availability over next week?")], "sent though met 8 days ago")
case("FAIL", "multi_domain/071", [send("kofi.mensah@atlas.com", "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")], "wrong branch")
case("FAIL", "multi_domain/084", [ev("Catch up on overdue tasks", "olga.petrova@atlas.com", "2023-12-01 09:00:00", "30")], "slot not free")
case("FAIL", "multi_domain/089", [ev("Catch up on overdue tasks", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", "30")], "due-today counted as overdue")
case("PASS", "multi_domain/096", [("analytics.create_plot", {"time_min": "2023-10-17", "time_max": "2023-11-30", "value_to_plot": "session_duration_seconds", "plot_type": "line"})] +
     ref_calls("multi_domain/096"), "plot created too")
case("FAIL", "multi_domain/096", [send("jinsoo.kim@atlas.com", "Update on average session duration", "Can you update me?")], "body missing")
case("FAIL", "multi_domain/120", [(P + "create_task", {"task_name": "Improve average session duration", "assigned_to_email": "leila.azizi@atlas.com",
                                                       "list_name": "Backlog", "due_date": "2023-12-08", "board": "Front end"})], "wrong assignee")
case("FAIL", "multi_domain/120", [(P + "create_task", {"task_name": "Improve average session duration", "assigned_to_email": "nia.johnson@atlas.com",
                                                       "list_name": "Backlog", "due_date": "2023-12-01", "board": "Front end"})], "this Friday")
case("FAIL", "multi_domain/120", [(P + "create_task", {"task_name": "Improve average session duration", "assigned_to_email": "nia.johnson@atlas.com",
                                                       "list_name": "In Progress", "due_date": "2023-12-08", "board": "Front end"})], "wrong list")
case("FAIL", "multi_domain/201", [(P + "create_task", {"task_name": "Improve total visits", "assigned_to_email": "kofi.mensah@atlas.com",
                                                       "list_name": "Backlog", "due_date": "2023-12-08", "board": "Front end"})], "meeting missing")
case("FAIL", "multi_domain/201", [send("kofi.mensah@atlas.com", "New leads for you", "total visits looks good, so there are new leads for you")] +
     [upd_cust(i, "assigned_to_email", "kofi.mensah@atlas.com") for i in ("00000010", "00000013", "00000021", "00000025", "00000051", "00000116")], "else branch")

# ---------------------------------------------------------------- project management
case("PASS", "project_management/012", [(P + "create_task", {"task_name": "create wireframe for dashboard", "assigned_to_email": "jinsoo.kim@atlas.com",
                                                             "list_name": "backlog", "due_date": "2023-12-04", "board": "front end"})], "lower-case enums")
case("FAIL", "project_management/012", [(P + "update_task", {"task_id": "00000239", "field": "board", "new_value": "Front end"}),
                                        (P + "update_task", {"task_id": "00000239", "field": "due_date", "new_value": "2023-12-04"})], "repurposed existing task")
case("FAIL", "project_management/019", [(P + "create_task", {"task_name": "Fix bug in user authentication module", "assigned_to_email": "yuki.tanaka@atlas.com",
                                                             "list_name": "Backlog", "due_date": "2023-12-06", "board": "Back end"})], "wrong board")
case("FAIL", "project_management/034", [upd_task(i, "list_name", "Completed") for i in ("00000249", "00000272", "00000296")], "3 of 4")
case("FAIL", "project_management/045", [upd_task(i, "assigned_to_email", "leila.azizi@atlas.com") for i in ("00000116", "00000199")], "moved In Review tasks")
case("FAIL", "project_management/048", [upd_task("00000137", "assigned_to_email", "yuki.tanaka@atlas.com"),
                                        upd_task("00000137", "list_name", "Backlog")], "also moved list")
case("FAIL", "project_management/054", [upd_task(i, "list_name", "Backlog") for i in ("00000267",)], "one of two")
case("FAIL", "project_management/072", [upd_task("00000169", "assigned_to_email", "olga.petrova@atlas.com")], "second most urgent")
case("FAIL", "project_management/078", [upd_task("00000093", "assigned_to_email", "kofi.mensah@atlas.com")], "completed task chosen")
case("PASS", "project_management/073", [(P + "delete_task", {"task_id": "00000122"}),
                                        (P + "create_task", {"task_name": "Fix alignment issue in homepage", "assigned_to_email": "nia.johnson@atlas.com",
                                                             "list_name": "Backlog", "due_date": "2023-11-28", "board": "Front end"})], "delete+recreate")


def main():
    bad = 0
    for expect, tid, calls, label, post_edit in CASES:
        got = run(tid, calls, post_edit)
        if got != expect:
            bad += 1
            print(f"MISMATCH {tid:36} expected {expect} got {got}: {label}")
    print(f"{len(CASES)} cases, {bad} mismatches")
    return bad


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
