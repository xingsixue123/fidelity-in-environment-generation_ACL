"""Reference solutions: one list of (tool, args) per task, replayed in env.Env."""

DMITRI_BODY = ("Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
               "When are you free?\n\nThanks,\n\nSam")
CATCH_UP_BODY = "We haven't caught up in a while - can you send some availability over next week?"


def ev(name, email, start, dur):
    return ("calendar.create_event", {"event_name": name, "participant_email": email,
                                      "event_start": start, "duration": dur})


def dele(eid):
    return ("calendar.delete_event", {"event_id": eid})


def upd_ev(eid, field, value):
    return ("calendar.update_event", {"event_id": eid, "field": field, "new_value": value})


def upd_c(cid, field, value):
    return ("customer_relationship_manager.update_customer", {"customer_id": cid, "field": field, "new_value": value})


def upd_t(tid, field, value):
    return ("project_management.update_task", {"task_id": tid, "field": field, "new_value": value})


def task(name, email, lst, due, board):
    return ("project_management.create_task", {"task_name": name, "assigned_to_email": email,
                                               "list_name": lst, "due_date": due, "board": board})


def fwd(eid, to):
    return ("email.forward_email", {"email_id": eid, "recipient": to})


def rep(eid, body):
    return ("email.reply_email", {"email_id": eid, "body": body})


def snd(to, subject, body):
    return ("email.send_email", {"recipient": to, "subject": subject, "body": body})


SOLUTIONS = {
    "calendar/001": [dele("00000256")],
    "calendar/016": [upd_ev("00000185", "event_name", "feedback discussion")],
    "calendar/021": [upd_ev("00000062", "event_start", "2023-12-04 16:00:00")],
    "calendar/030": [dele("00000091")],
    "calendar/038": [dele("00000121")],
    "calendar/039": [dele("00000047")],
    "calendar/060": [],
    "calendar/064": [ev("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", "30")],
    "calendar/069": [ev("catch-up", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", "30")],
    "calendar/071": [dele("00000165"), dele("00000091")],
    "calendar/078": [],
    "calendar/093": [dele("00000082")],
    "customer_relationship_manager/004": [upd_c("00000107", "status", "Won")],
    "customer_relationship_manager/008": [upd_c("00000027", "status", "Won")],
    "customer_relationship_manager/009": [upd_c("00000007", "status", "Lead")],
    "customer_relationship_manager/019": [("customer_relationship_manager.delete_customer", {"customer_id": "00000052"})],
    "customer_relationship_manager/039": [upd_c("00000193", "assigned_to_email", "sofia.santos@atlas.com")],
    "customer_relationship_manager/042": [],
    "customer_relationship_manager/047": [upd_c(c, "assigned_to_email", "sofia.santos@atlas.com")
                                          for c in ("00000034", "00000110", "00000177")],
    "customer_relationship_manager/052": [upd_c("00000027", "assigned_to_email", "raj.patel@atlas.com")],
    "customer_relationship_manager/063": [],
    "customer_relationship_manager/071": [],
    "customer_relationship_manager/077": [],
    "customer_relationship_manager/078": [upd_c(c, "status", "Lost")
                                          for c in ("00000058", "00000088", "00000132", "00000195")],
    "email/014": [("email.delete_email", {"email_id": "00000066"})],
    "email/017": [("email.delete_email", {"email_id": "00000070"}), ("email.delete_email", {"email_id": "00000479"})],
    "email/028": [snd("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", DMITRI_BODY)],
    "email/037": [rep("00000001", "Thanks for the update - I will get back to you tomorrow.")],
    "email/049": [fwd("00000308", "carlos.rodriguez@atlas.com")],
    "email/054": [fwd("00000349", "raj.patel@atlas.com")],
    "email/056": [fwd("00000415", "yuki.tanaka@atlas.com")],
    "email/068": [fwd("00000429", "anaya.patel@atlas.com")],
    "email/069": [fwd("00000206", "raj.patel@atlas.com")],
    "email/072": [fwd("00000412", "dmitri.ivanov@atlas.com"), fwd("00000412", "yuki.tanaka@atlas.com")],
    "email/082": [rep("00000211", "Got it, thank you!")],
    "email/086": [rep("00000188", "Got it, thank you!")],
    "multi_domain/020": [ev("Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com",
                            "2023-12-11 12:00:00", "90")],
    "multi_domain/044": [ev("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00", "30")],
    "multi_domain/051": [snd("fatima.khan@atlas.com", "Catch up soon?", CATCH_UP_BODY)],
    "multi_domain/056": [],
    "multi_domain/071": [snd("kofi.mensah@atlas.com", "Overdue tasks",
                             "You have a few overdue tasks - can you update me on them?")],
    "multi_domain/084": [ev("Catch up on overdue tasks", "olga.petrova@atlas.com", "2023-12-01 13:00:00", "30")],
    "multi_domain/089": [],
    "multi_domain/096": [snd("jinsoo.kim@atlas.com", "Update on average session duration",
                             "I noticed average session duration was less than 41 - can you update me?")],
    "multi_domain/109": [ev("Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-01 13:00:00", "30")],
    "multi_domain/120": [task("Improve average session duration", "nia.johnson@atlas.com", "Backlog",
                              "2023-12-08", "Front end")],
    "multi_domain/121": [task("Improve average session duration", "nia.johnson@atlas.com", "Backlog",
                              "2023-12-01", "Front end")],
    "multi_domain/201": [task("Improve total visits", "kofi.mensah@atlas.com", "Backlog", "2023-12-08", "Front end"),
                         ev("Discuss total visits", "kofi.mensah@atlas.com", "2023-12-01 13:00:00", "30")],
    "project_management/012": [task("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "Backlog",
                                    "2023-12-04", "Front end")],
    "project_management/019": [task("Fix bug in user authentication module", "yuki.tanaka@atlas.com", "Backlog",
                                    "2023-12-06", "Front end")],
    "project_management/033": [upd_t("00000035", "list_name", "Completed")],
    "project_management/034": [upd_t(t, "list_name", "Completed")
                               for t in ("00000249", "00000272", "00000296", "00000280")],
    "project_management/035": [upd_t("00000035", "list_name", "Completed")],
    "project_management/045": [],
    "project_management/048": [upd_t("00000137", "assigned_to_email", "yuki.tanaka@atlas.com")],
    "project_management/054": [upd_t("00000214", "list_name", "Backlog"), upd_t("00000267", "list_name", "Backlog")],
    "project_management/058": [],
    "project_management/072": [upd_t("00000162", "assigned_to_email", "olga.petrova@atlas.com")],
    "project_management/073": [upd_t("00000122", "assigned_to_email", "nia.johnson@atlas.com")],
    "project_management/078": [upd_t("00000066", "assigned_to_email", "kofi.mensah@atlas.com")],
}
