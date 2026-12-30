"""Hand-written correct/incorrect variants: (task, calls, expected verdict)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from replay_util import load_refs, replay, HERE
sys.path.insert(0, HERE)
import verifier

def C(tool, **args): return {"tool": tool, "args": args}
def ev(name, who, start, dur): return C("calendar.create_event", event_name=name, participant_email=who, event_start=start, duration=dur)
def upd_ev(i, f, v): return C("calendar.update_event", event_id=i, field=f, new_value=v)
def del_ev(i): return C("calendar.delete_event", event_id=i)
def upd_c(i, f, v): return C("customer_relationship_manager.update_customer", customer_id=i, field=f, new_value=v)
def del_c(i): return C("customer_relationship_manager.delete_customer", customer_id=i)
def upd_t(i, f, v): return C("project_management.update_task", task_id=i, field=f, new_value=v)
def mk_t(n, who, lst, due, board): return C("project_management.create_task", task_name=n, assigned_to_email=who, list_name=lst, due_date=due, board=board)
def send(to, s, b): return C("email.send_email", recipient=to, subject=s, body=b)
def fwd(i, to): return C("email.forward_email", email_id=i, recipient=to)
def rep(i, b): return C("email.reply_email", email_id=i, body=b)
def del_e(i): return C("email.delete_email", email_id=i)

NO_CHANGE_OK = {"calendar/060", "calendar/078", "customer_relationship_manager/042",
                "customer_relationship_manager/063", "customer_relationship_manager/071",
                "customer_relationship_manager/077", "project_management/045",
                "project_management/058", "multi_domain/056", "multi_domain/089"}

A, K, O, Y = "amir.ali@atlas.com", "kofi.mensah@atlas.com", "olga.petrova@atlas.com", "yuki.tanaka@atlas.com"
CASES = [
    # calendar
    ("calendar/001", [del_ev("00000100")], "FAIL"),
    ("calendar/001", [del_ev("00000256"), del_ev("00000100")], "FAIL"),
    ("calendar/016", [upd_ev("00000213", "event_name", "feedback discussion")], "FAIL"),
    ("calendar/016", [upd_ev("00000185", "event_name", "feedback")], "FAIL"),
    ("calendar/016", [upd_ev("00000185", "event_name", "'Feedback discussion'")], "PASS"),
    ("calendar/021", [upd_ev("00000062", "event_start", "2023-12-04 15:30:00")], "FAIL"),
    ("calendar/021", [upd_ev("00000062", "event_start", "2023-12-04 16:00:00"), upd_ev("00000062", "duration", "60")], "FAIL"),
    ("calendar/021", [del_ev("00000062"), ev("performance evaluation", Y, "2023-12-04 16:00:00", "120")], "PASS"),
    ("calendar/021", [upd_ev("00000062", "event_start", "2023-12-04T16:00")], "PASS"),
    ("calendar/030", [del_ev("00000005")], "FAIL"),
    ("calendar/030", [del_ev("00000091"), del_ev("00000186")], "FAIL"),
    ("calendar/039", [del_ev("00000103")], "FAIL"),
    ("calendar/060", [ev("catch-up", "sofia.santos@atlas.com", "2023-12-01 13:00:00", "30")], "FAIL"),
    ("calendar/064", [ev("catch-up", A, "2023-12-01 13:30:00", "30")], "FAIL"),
    ("calendar/064", [ev("catch-up", A, "2023-12-01 09:00:00", "30")], "FAIL"),
    ("calendar/064", [ev("Catch-Up", "Amir.Ali@atlas.com", "2023-12-01 13:00:00", 30)], "PASS"),
    ("calendar/064", [ev("catch-up", A, "2023-12-01 13:00:00", "60")], "FAIL"),
    ("calendar/064", [ev("catch up", A, "2023-12-01 13:00:00", "30")], "FAIL"),
    ("calendar/064", [ev("catch-up", A, "2023-12-01 13:00:00", "30"), ev("catch-up", A, "2023-12-01 13:00:00", "30")], "FAIL"),
    ("calendar/069", [ev("catch-up", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", "30"), send("carlos.rodriguez@atlas.com", "Catch-up", "See you tomorrow")], "FAIL"),
    ("calendar/071", [del_ev("00000165")], "FAIL"),
    ("calendar/071", [del_ev("00000165"), del_ev("00000091"), del_ev("00000237")], "FAIL"),
    ("calendar/078", [del_ev("00000060")], "FAIL"),
    ("calendar/093", [del_ev("00000082"), del_ev("00000228")], "FAIL"),
    # CRM
    ("customer_relationship_manager/004", [upd_c("00000107", "status", "won")], "PASS"),
    ("customer_relationship_manager/004", [upd_c("00000107", "status", "Lost")], "FAIL"),
    ("customer_relationship_manager/004", [upd_c("00000107", "status", "Won"), upd_c("00000107", "notes", "won!")], "FAIL"),
    ("customer_relationship_manager/008", [upd_c("00000107", "status", "Won")], "FAIL"),
    ("customer_relationship_manager/019", [del_c("00000052"), del_c("00000053")], "FAIL"),
    ("customer_relationship_manager/039", [upd_c("00000193", "assigned_to_email", "sofia@atlas.com")], "FAIL"),
    ("customer_relationship_manager/042", [upd_c(i, "assigned_to_email", "lena.schmidt@atlas.com") for i in ["00000000", "00000002", "00000085", "00000090", "00000111", "00000140", "00000186"]], "FAIL"),
    ("customer_relationship_manager/047", [upd_c(i, "assigned_to_email", "sofia.santos@atlas.com") for i in ["00000034", "00000177"]], "FAIL"),
    ("customer_relationship_manager/047", [upd_c(i, "assigned_to_email", "sofia.santos@atlas.com") for i in ["00000034", "00000177", "00000110", "00000016"]], "FAIL"),
    ("customer_relationship_manager/052", [upd_c(i, "assigned_to_email", "raj.patel@atlas.com") for i in ["00000027", "00000031"]], "FAIL"),
    ("customer_relationship_manager/063", [del_c("00000015")], "FAIL"),
    ("customer_relationship_manager/071", [upd_c(i, "status", "Lost") for i in ["00000147", "00000007"]], "FAIL"),
    ("customer_relationship_manager/078", [upd_c(i, "status", "Lost") for i in ["00000058", "00000088", "00000132"]], "FAIL"),
    ("customer_relationship_manager/078", [upd_c(i, "status", "Lost") for i in ["00000058", "00000088", "00000132", "00000195", "00000037"]], "FAIL"),
    ("customer_relationship_manager/078", [upd_c(i, "status", "lost") for i in ["00000058", "00000088", "00000132", "00000195"]], "PASS"),
    # email
    ("email/014", [del_e("00000066"), del_e("00000403")], "FAIL"),
    ("email/017", [del_e("00000479")], "FAIL"),
    ("email/017", [del_e("00000479"), del_e("00000070"), del_e("00000460")], "FAIL"),
    ("email/028", [send("dmitri.ivanov@atlas.com", "Update on Product Launch", "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")], "FAIL"),
    ("email/028", [send("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", "Hey dmitri, I have some ideas. When are you free? Thanks, Sam")], "FAIL"),
    ("email/028", [send("Dmitri.Ivanov@atlas.com", "Update on Product Launch Analysis", "Hey Dmitri,\\n\\nI have some ideas for the process review that I’d like to run by you. When are you free?\\n\\nThanks,\\n\\nSam")], "PASS"),
    ("email/028", [send("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")] * 2, "FAIL"),
    ("email/037", [rep("00000255", "Thanks for the update - I will get back to you tomorrow.")], "FAIL"),
    ("email/037", [send("raj.patel@atlas.com", "Re: Update on IT Systems Update Briefing", "Thanks for the update - I will get back to you tomorrow.")], "PASS"),
    ("email/037", [send("raj.patel@atlas.com", "Thanks", "Thanks for the update - I will get back to you tomorrow.")], "FAIL"),
    ("email/037", [rep("00000001", "Thanks for the update")], "FAIL"),
    ("email/049", [fwd("00000308", "nia.johnson@atlas.com")], "FAIL"),
    ("email/049", [fwd("00000308", "carlos.rodriguez@atlas.com"), fwd("00000385", "carlos.rodriguez@atlas.com")], "FAIL"),
    ("email/054", [fwd("00000278", "raj.patel@atlas.com")], "FAIL"),
    ("email/054", [fwd("00000349", "raj.patel@atlas.com"), del_e("00000349")], "FAIL"),
    ("email/054", [send("raj.patel@atlas.com", "FW: Task Update on Add animation to form submission button", "see below")], "FAIL"),
    ("email/056", [fwd("00000310", "yuki.tanaka@atlas.com")], "FAIL"),
    ("email/068", [fwd("00000422", "anaya.patel@atlas.com")], "FAIL"),
    ("email/069", [fwd("00000444", "raj.patel@atlas.com")], "FAIL"),
    ("email/072", [fwd("00000412", "dmitri.ivanov@atlas.com")], "FAIL"),
    ("email/072", [fwd("00000001", "dmitri.ivanov@atlas.com"), fwd("00000001", Y)], "FAIL"),
    ("email/072", [fwd("00000412", "dmitri.ivanov@atlas.com, yuki.tanaka@atlas.com")], "PASS"),
    ("email/072", [fwd("00000412", "dmitri.ivanov@atlas.com"), fwd("00000412", Y)], "PASS"),
    ("email/082", [rep("00000015", "Got it, thank you!")], "FAIL"),
    ("email/082", [rep("00000211", "Got it, thanks!")], "FAIL"),
    ("email/086", [rep("00000291", "Got it, thank you!")], "FAIL"),
    # multi-domain
    ("multi_domain/020", [ev("Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com", "2023-12-11 00:00:00", "90")], "FAIL"),
    ("multi_domain/020", [ev("Update on Supply Chain Enhancement Workshop", "akira.sato@atlas.com", "2023-12-11 12:00:00", "90")], "FAIL"),
    ("multi_domain/020", [ev("Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com", "2023-12-11 12:00:00", "60")], "FAIL"),
    ("multi_domain/044", [ev("Catch up with yuki", Y, "2023-12-01 15:00:00", "30")], "FAIL"),
    ("multi_domain/044", [ev("Catch up with yuki", Y, "2023-12-08 15:30:00", "30")], "FAIL"),
    ("multi_domain/051", [send("fatima.khan@atlas.com", "Catch up", "We haven't caught up in a while - can you send some availability over next week?")], "FAIL"),
    ("multi_domain/051", [send("fatima.khan@atlas.com", "Catch up soon?", "Hi Fatima,\n\nWe haven't caught up in a while — can you send some availability over next week?\n\nBest,\nSam")], "PASS"),
    ("multi_domain/056", [send(Y, "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?")], "FAIL"),
    ("multi_domain/071", [send(K, "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")], "FAIL"),
    ("multi_domain/071", [send(K, "Overdue tasks", "You have a few overdue tasks - can you update me on them?"), send(K, "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")], "FAIL"),
    ("multi_domain/084", [ev("Catch up on overdue tasks", O, "2023-12-01 13:30:00", "30")], "FAIL"),
    ("multi_domain/084", [ev("Catch up on overdue tasks", O, "2023-12-01 17:00:00", "30")], "FAIL"),
    ("multi_domain/089", [ev("Catch up on overdue tasks", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", "30")], "FAIL"),
    ("multi_domain/109", [ev("Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-01 13:00:00", "60")], "FAIL"),
    ("multi_domain/120", [mk_t("Improve average session duration", "leila.azizi@atlas.com", "Backlog", "2023-12-08", "Front end")], "FAIL"),
    ("multi_domain/120", [mk_t("Improve average session duration", "nia.johnson@atlas.com", "Backlog", "2023-12-01", "Front end")], "FAIL"),
    ("multi_domain/120", [mk_t("Improve average session duration", "nia.johnson@atlas.com", "Backlog", "2023-12-08", "Design")], "FAIL"),
    ("multi_domain/121", [mk_t("Improve average session duration", "nia.johnson@atlas.com", "In Progress", "2023-12-08", "Front end")], "FAIL"),
    ("multi_domain/121", [mk_t("improve average session duration", "NIA.JOHNSON@ATLAS.COM", "backlog", "2023-12-08", "front-end")], "PASS"),
    ("multi_domain/201", [mk_t("Improve total visits", K, "Backlog", "2023-12-08", "Front end")], "FAIL"),
    ("multi_domain/201", [send(K, "New leads for you", "total visits looks good, so there are new leads for you")], "FAIL"),
    ("multi_domain/201", [mk_t("Improve total visits", K, "Backlog", "2023-12-08", "Front end"), ev("Discuss total visits", K, "2023-12-01 13:00:00", "30"), send(K, "New leads for you", "total visits looks good, so there are new leads for you")], "FAIL"),
    # project management
    ("project_management/012", [mk_t("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "Backlog", "2023-12-04", "Design")], "FAIL"),
    ("project_management/012", [upd_t("00000239", "board", "Front end"), upd_t("00000239", "due_date", "2023-12-04")], "FAIL"),
    ("project_management/012", [mk_t("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "Backlog", "2023-12-05", "Front end")], "FAIL"),
    ("project_management/019", [mk_t("Fix bug in user authentication module", "yuki.tanaka@atlas.com", "In Progress", "2023-12-06", "Front end")], "FAIL"),
    ("project_management/034", [upd_t(i, "list_name", "Completed") for i in ["00000249", "00000272", "00000296"]], "FAIL"),
    ("project_management/034", [upd_t(i, "list_name", "completed") for i in ["00000249", "00000272", "00000296", "00000280"]], "PASS"),
    ("project_management/048", [upd_t("00000137", "assigned_to_email", "aisha.chen@atlas.com")], "FAIL"),
    ("project_management/054", [upd_t(i, "list_name", "Completed") for i in ["00000267", "00000214"]], "FAIL"),
    ("project_management/058", [upd_t("00000116", "list_name", "Backlog")], "FAIL"),
    ("project_management/072", [upd_t("00000169", "assigned_to_email", O)], "FAIL"),
    ("project_management/078", [upd_t("00000035", "assigned_to_email", K)], "FAIL"),
    ("project_management/078", [upd_t("00000066", "assigned_to_email", K), upd_t("00000066", "list_name", "In Progress")], "FAIL"),
    # harmless extras
    ("calendar/001", [C("analytics.create_plot", time_min="2023-10-01", time_max="2023-10-05", value_to_plot="total_visits", plot_type="bar"), del_ev("00000256")], "PASS"),
    ("calendar/001", [ev("tmp", A, "2023-12-20 09:00:00", "30"), del_ev("00000300"), del_ev("00000256")], "PASS"),
]

def main():
    refs = load_refs()
    bad = 0
    for tid in refs:  # empty episodes
        pre, post, trace = replay(tid, [])
        want = "PASS" if tid in NO_CHANGE_OK else "FAIL"
        got = verifier.verify(tid, pre, post, trace, None)
        if got != want:
            bad += 1; print("EMPTY", tid, "got", got, "want", want)
    for i, (tid, calls, want) in enumerate(CASES):
        pre, post, trace = replay(tid, calls)
        errs = [t["error"] for t in trace if not t["ok"]]
        got = verifier.verify(tid, pre, post, trace, None)
        if got != want:
            bad += 1; print("CASE", i, tid, "got", got, "want", want, errs)
    print("variants: %d cases + %d empty, %d mismatches" % (len(CASES), len(refs), bad))
    return bad

if __name__ == "__main__":
    sys.exit(1 if main() else 0)
