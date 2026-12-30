"""Hand-written good / bad solutions: verifier must PASS the good and FAIL the bad ones."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env import Env
from verifier import verify

def C(tool, **args):
    return {"tool": tool, "args": args}

def dele(i): return C("calendar.delete_event", event_id=i)
def upd_ev(i, f, v): return C("calendar.update_event", event_id=i, field=f, new_value=v)
def mk_ev(n, p, s, d): return C("calendar.create_event", event_name=n, participant_email=p, event_start=s, duration=d)
def upd_c(i, f, v): return C("customer_relationship_manager.update_customer", customer_id=i, field=f, new_value=v)
def del_c(i): return C("customer_relationship_manager.delete_customer", customer_id=i)
def del_m(i): return C("email.delete_email", email_id=i)
def fwd(i, r): return C("email.forward_email", email_id=i, recipient=r)
def rep(i, b): return C("email.reply_email", email_id=i, body=b)
def send(r, s, b): return C("email.send_email", recipient=r, subject=s, body=b)
def mk_t(n, a, l, d, b): return C("project_management.create_task", task_name=n, assigned_to_email=a, list_name=l, due_date=d, board=b)
def upd_t(i, f, v): return C("project_management.update_task", task_id=i, field=f, new_value=v)
def del_t(i): return C("project_management.delete_task", task_id=i)
PLOT = C("analytics.create_plot", time_min="2023-11-01", time_max="2023-11-29", value_to_plot="total_visits", plot_type="bar")

CATCH = "We haven't caught up in a while - can you send some availability over next week?"
DMITRI_BODY = "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"

CASES = [
    # ---------------- calendar
    ("calendar/001", [], "FAIL"),
    ("calendar/001", [dele("00000100")], "FAIL"),
    ("calendar/001", [dele("00000256"), dele("00000100")], "FAIL"),
    ("calendar/001", [dele("00000256"), PLOT], "PASS"),
    ("calendar/016", [upd_ev("00000185", "event_name", "Feedback discussion")], "PASS"),
    ("calendar/016", [upd_ev("00000236", "event_name", "feedback discussion")], "FAIL"),
    ("calendar/016", [upd_ev("00000185", "event_name", "feedback discussion meeting")], "FAIL"),
    ("calendar/021", [upd_ev("00000062", "event_start", "2023-12-04 15:30:00")], "FAIL"),
    ("calendar/021", [upd_ev("00000062", "duration", "210")], "FAIL"),
    ("calendar/021", [dele("00000062"), mk_ev("performance evaluation", "yuki.tanaka@atlas.com", "2023-12-04 16:00:00", "120")], "PASS"),
    ("calendar/030", [dele("00000215")], "FAIL"),
    ("calendar/039", [dele("00000047"), send("dmitri.ivanov@atlas.com", "Cancelled", "The team evaluation is cancelled.")], "FAIL"),
    ("calendar/060", [], "PASS"),
    ("calendar/060", [mk_ev("catch-up", "sofia.santos@atlas.com", "2023-12-01 13:00:00", "30")], "FAIL"),
    ("calendar/064", [mk_ev("Catch up", "AMIR.ALI@atlas.com", "2023-12-01 13:00:00", "30")], "PASS"),
    ("calendar/064", [mk_ev("catch-up", "amir.ali@atlas.com", "2023-12-01 13:30:00", "30")], "FAIL"),
    ("calendar/064", [mk_ev("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", "60")], "FAIL"),
    ("calendar/064", [mk_ev("Meeting with Amir", "amir.ali@atlas.com", "2023-12-01 13:00:00", "30")], "FAIL"),
    ("calendar/064", [mk_ev("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", "30")] * 2, "FAIL"),
    ("calendar/069", [], "FAIL"),
    ("calendar/071", [dele("00000165")], "FAIL"),
    ("calendar/071", [dele("00000165"), dele("00000091"), dele("00000237")], "FAIL"),
    ("calendar/078", [], "PASS"),
    ("calendar/078", [dele("00000060")], "FAIL"),
    ("calendar/093", [dele("00000082"), dele("00000228")], "FAIL"),
    # ---------------- CRM
    ("customer_relationship_manager/004", [upd_c("00000107", "status", "won")], "PASS"),
    ("customer_relationship_manager/004", [upd_c("00000107", "status", "Won"), upd_c("00000107", "notes", "won")], "FAIL"),
    ("customer_relationship_manager/009", [upd_c("00000007", "status", "Qualified")], "FAIL"),
    ("customer_relationship_manager/019", [upd_c("00000052", "status", "Lost")], "FAIL"),
    ("customer_relationship_manager/042", [upd_c(i, "assigned_to_email", "lena.schmidt@atlas.com") for i in
                                           ["00000000", "00000002", "00000085", "00000090", "00000111", "00000140", "00000186"]], "FAIL"),
    ("customer_relationship_manager/047", [upd_c(i, "assigned_to_email", "sofia.santos@atlas.com") for i in ["00000034", "00000177"]], "FAIL"),
    ("customer_relationship_manager/052", [upd_c(i, "assigned_to_email", "raj.patel@atlas.com") for i in ["00000027", "00000031"]], "FAIL"),
    ("customer_relationship_manager/063", [del_c("00000015")], "FAIL"),
    ("customer_relationship_manager/071", [upd_c(i, "status", "Lost") for i in ["00000147", "00000007"]], "FAIL"),
    ("customer_relationship_manager/078", [upd_c(i, "status", "Lost") for i in ["00000195", "00000058", "00000132", "00000088", "00000037"]], "FAIL"),
    # ---------------- email
    ("email/014", [del_m("00000066"), del_m("00000308")], "FAIL"),
    ("email/017", [del_m("00000479")], "FAIL"),
    ("email/028", [send("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", DMITRI_BODY.replace("dmitri", "Dmitri"))], "PASS"),
    ("email/028", [send("dmitri.ivanov@atlas.com", "Product Launch Analysis", DMITRI_BODY)], "FAIL"),
    ("email/028", [send("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", "Hey dmitri, any time for the process review?")], "FAIL"),
    ("email/028", [send("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", DMITRI_BODY)] * 2, "FAIL"),
    ("email/037", [send("raj.patel@atlas.com", "Re: Update on IT Systems Update Briefing", "Hi Raj,\n\nThanks for the update - I will get back to you tomorrow.\n\nBest,\nSam")], "PASS"),
    ("email/037", [rep("00000255", "Thanks for the update - I will get back to you tomorrow.")], "FAIL"),
    ("email/037", [rep("00000001", "Thanks, will get back to you.")], "FAIL"),
    ("email/049", [fwd("00000308", "carlos.rodriguez@atlas.com")] * 2, "FAIL"),
    ("email/049", [fwd("00000385", "carlos.rodriguez@atlas.com")], "FAIL"),
    ("email/054", [fwd("00000349", "raj.patel@atlas.com")], "PASS"),
    ("email/054", [fwd("00000278", "raj.patel@atlas.com")], "FAIL"),
    ("email/054", [fwd("00000349", "raj.patel@atlas.com"), del_m("00000349")], "FAIL"),
    ("email/056", [fwd("00000415", "yuki.tanaka@atlas.com")], "PASS"),
    ("email/056", [fwd("00000310", "yuki.tanaka@atlas.com")], "FAIL"),
    ("email/068", [fwd("00000422", "anaya.patel@atlas.com")], "FAIL"),
    ("email/069", [fwd("00000444", "raj.patel@atlas.com")], "FAIL"),
    ("email/069", [send("raj.patel@atlas.com", "FYI", "see below")], "FAIL"),
    ("email/072", [fwd("00000412", "dmitri.ivanov@atlas.com"), fwd("00000412", "yuki.tanaka@atlas.com")], "PASS"),
    ("email/072", [fwd("00000412", "dmitri.ivanov@atlas.com")], "FAIL"),
    ("email/082", [rep("00000015", "Got it, thank you!")], "FAIL"),
    ("email/086", [rep("00000291", "Got it, thank you!")], "FAIL"),
    ("email/086", [rep("00000188", "Got it, thank you!"), rep("00000188", "Got it, thank you!")], "FAIL"),
    # ---------------- multi-domain
    ("multi_domain/020", [mk_ev("Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com", "2023-12-11 12:30:00", "90")], "FAIL"),
    ("multi_domain/020", [mk_ev("Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com", "2023-12-11 12:00:00", "60")], "FAIL"),
    ("multi_domain/020", [mk_ev("Update on Supply Chain Enhancement Workshop", "aisha.chen@atlas.com", "2023-12-11 12:00:00", "90")], "FAIL"),
    ("multi_domain/044", [mk_ev("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:00:00", "30")], "FAIL"),
    ("multi_domain/044", [mk_ev("Catch up with Yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00", "30")], "PASS"),
    ("multi_domain/051", [], "FAIL"),
    ("multi_domain/051", [send("fatima.khan@atlas.com", "Catch up?", CATCH)], "FAIL"),
    ("multi_domain/051", [send("fatima.khan@atlas.com", "Catch up soon?", "Hi Fatima,\n\n" + CATCH + "\n\nThanks,\nSam")], "PASS"),
    ("multi_domain/056", [send("yuki.tanaka@atlas.com", "Catch up soon?", CATCH)], "FAIL"),
    ("multi_domain/071", [send("kofi.mensah@atlas.com", "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")], "FAIL"),
    ("multi_domain/071", [send("kofi.mensah@atlas.com", "Overdue tasks", "You have a few overdue tasks - can you update me on them?"),
                          send("kofi.mensah@atlas.com", "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")], "FAIL"),
    ("multi_domain/084", [mk_ev("Catch up on overdue tasks", "olga.petrova@atlas.com", "2023-12-01 09:00:00", "30")], "FAIL"),
    ("multi_domain/089", [mk_ev("Catch up on overdue tasks", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", "30")], "FAIL"),
    ("multi_domain/096", [], "FAIL"),
    ("multi_domain/109", [mk_ev("Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-01 13:00:00", "30"), PLOT], "PASS"),
    ("multi_domain/120", [mk_t("Improve average session duration", "leila.azizi@atlas.com", "Backlog", "2023-12-08", "Front end")], "FAIL"),
    ("multi_domain/120", [mk_t("Improve average session duration", "nia.johnson@atlas.com", "Backlog", "2023-12-01", "Front end")], "FAIL"),
    ("multi_domain/120", [mk_t("Improve average session duration", "nia.johnson@atlas.com", "In Progress", "2023-12-08", "Front end")], "FAIL"),
    ("multi_domain/121", [mk_t("Improve average session duration", "nia.johnson@atlas.com", "backlog", "2023-12-08", "front-end")], "PASS"),
    ("multi_domain/201", [mk_t("Improve total visits", "kofi.mensah@atlas.com", "Backlog", "2023-12-08", "Front end")], "FAIL"),
    ("multi_domain/201", [mk_ev("Discuss total visits", "kofi.mensah@atlas.com", "2023-12-01 13:00:00", "30")], "FAIL"),
    ("multi_domain/201", [mk_t("Improve total visits", "kofi.mensah@atlas.com", "Backlog", "2023-12-08", "Front end"),
                          mk_ev("Discuss Total Visits", "kofi.mensah@atlas.com", "2023-12-01 13:00:00", "30")], "PASS"),
    ("multi_domain/201", [mk_t("Improve total visits", "kofi.mensah@atlas.com", "Backlog", "2023-12-08", "Front end"),
                          mk_ev("Discuss total visits", "kofi.mensah@atlas.com", "2023-12-01 13:00:00", "30"),
                          send("kofi.mensah@atlas.com", "New leads for you", "total visits looks good, so there are new leads for you")], "FAIL"),
    # ---------------- project management
    ("project_management/012", [mk_t("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "Backlog", "2023-12-05", "Front end")], "FAIL"),
    ("project_management/012", [mk_t("Create wireframe for dashboard", "yuki.tanaka@atlas.com", "Backlog", "2023-12-04", "Front end")], "FAIL"),
    ("project_management/012", [mk_t("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "In Progress", "2023-12-04", "Front end")], "FAIL"),
    ("project_management/019", [mk_t("Fix bug in user authentication module", "yuki.tanaka@atlas.com", "Backlog", "2023-12-06", "Back end")], "FAIL"),
    ("project_management/034", [upd_t(i, "list_name", "Completed") for i in ["00000249", "00000272", "00000296"]], "FAIL"),
    ("project_management/045", [upd_t(i, "assigned_to_email", "leila.azizi@atlas.com") for i in ["00000116", "00000199"]], "FAIL"),
    ("project_management/054", [upd_t(i, "list_name", "In Review") for i in ["00000214", "00000267"]], "FAIL"),
    ("project_management/058", [upd_t(i, "list_name", "Backlog") for i in ["00000116", "00000199"]], "FAIL"),
    ("project_management/072", [upd_t("00000162", "assigned_to_email", "olga.petrova@atlas.com")], "PASS"),
    ("project_management/073", [upd_t("00000133", "assigned_to_email", "nia.johnson@atlas.com")], "FAIL"),
    ("project_management/073", [del_t("00000122"), mk_t("Fix alignment issue in homepage", "nia.johnson@atlas.com", "Backlog", "2023-11-28", "Front end")], "PASS"),
    ("project_management/078", [upd_t("00000066", "assigned_to_email", "kofi.mensah@atlas.com"), upd_t("00000066", "list_name", "In Progress")], "FAIL"),
]

def run_case(task_id, calls):
    env = Env(); env.reset(task_id)
    pre = env.state()
    trace = [env.call(c["tool"], c["args"]) for c in calls]
    errs = [t["error"] for t in trace if not t["ok"]]
    return verify(task_id, pre, env.state(), trace, None), errs

if __name__ == "__main__":
    bad = 0
    for task_id, calls, want in CASES:
        got, errs = run_case(task_id, calls)
        if errs:
            print("TOOL ERRORS in case", task_id, errs)
        if got != want:
            bad += 1
            print(f"MISMATCH {task_id}: want {want} got {got}  calls={[c['tool'].split('.')[1] for c in calls]}")
    # robustness: verifier never raises
    env = Env(); env.reset("calendar/001"); pre = env.state()
    odd = [verify("calendar/001", pre, None, None, None), verify("nope/1", pre, pre, [], ""),
           verify("calendar/001", None, pre, None, None), verify("calendar/001", pre, {"emails": 5}, 7, 8),
           verify(None, None, None, None, None), verify("calendar/060", None, pre, None, None)]
    want_odd = ["FAIL", "FAIL", "FAIL", "FAIL", "FAIL", "PASS"]
    if odd != want_odd:
        bad += 1
        print("robustness mismatch", odd)
    t = time.perf_counter()
    for _ in range(20):
        verify("multi_domain/201", pre, pre, [], None)
    print(f"{len(CASES)} cases, {bad} mismatches; avg verify {(time.perf_counter()-t)/20*1000:.1f} ms")
