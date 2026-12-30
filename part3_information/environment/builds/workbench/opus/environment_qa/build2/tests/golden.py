"""Reference (ground-truth style) call sequences for every task, used by the tests."""

FIRST_FREE = "2023-12-01 13:00:00"
BODY_028 = ("Hey dmitri,\n\nI have some ideas for the process review that I'd like to run "
            "by you. When are you free?\n\nThanks,\n\nSam")


def _ev(name, who, start, dur="30"):
    return ("calendar.create_event", {"event_name": name, "participant_email": who,
                                      "event_start": start, "duration": dur})


def _upd_c(cid, field, value):
    return ("customer_relationship_manager.update_customer",
            {"customer_id": cid, "field": field, "new_value": value})


def _upd_t(tid, field, value):
    return ("project_management.update_task", {"task_id": tid, "field": field, "new_value": value})


def _fwd(eid, to):
    return ("email.forward_email", {"email_id": eid, "recipient": to})


def _task(name, who, due, board="Front end", lst="Backlog"):
    return ("project_management.create_task", {"task_name": name, "assigned_to_email": who,
                                               "list_name": lst, "due_date": due, "board": board})


GOLDEN = {
    "calendar/001": [("calendar.search_events", {"time_min": "2023-12-13 00:00:00",
                                                 "time_max": "2023-12-13 23:59:59"}),
                     ("calendar.delete_event", {"event_id": "00000256"})],
    "calendar/016": [("calendar.update_event", {"event_id": "00000185", "field": "event_name",
                                                "new_value": "feedback discussion"})],
    "calendar/021": [("calendar.update_event", {"event_id": "00000062", "field": "event_start",
                                                "new_value": "2023-12-04 16:00:00"})],
    "calendar/030": [("calendar.delete_event", {"event_id": "00000091"})],
    "calendar/038": [("calendar.delete_event", {"event_id": "00000121"})],
    "calendar/039": [("calendar.delete_event", {"event_id": "00000047"})],
    "calendar/060": [("calendar.search_events", {"query": "sofia",
                                                 "time_min": "2023-11-27 00:00:00",
                                                 "time_max": "2023-11-30 00:00:00"})],
    "calendar/064": [_ev("catch-up", "amir.ali@atlas.com", FIRST_FREE)],
    "calendar/069": [_ev("catch-up", "carlos.rodriguez@atlas.com", FIRST_FREE)],
    "calendar/071": [("calendar.delete_event", {"event_id": "00000165"}),
                     ("calendar.delete_event", {"event_id": "00000091"})],
    "calendar/078": [("calendar.search_events", {"time_min": "2023-12-05 15:00:00",
                                                 "time_max": "2023-12-05 23:59:59"})],
    "calendar/093": [("calendar.delete_event", {"event_id": "00000082"})],
    "customer_relationship_manager/004": [_upd_c("00000107", "status", "Won")],
    "customer_relationship_manager/008": [_upd_c("00000027", "status", "Won")],
    "customer_relationship_manager/009": [_upd_c("00000007", "status", "Lead")],
    "customer_relationship_manager/019": [("customer_relationship_manager.delete_customer",
                                           {"customer_id": "00000052"})],
    "customer_relationship_manager/039": [_upd_c("00000193", "assigned_to_email",
                                                 "sofia.santos@atlas.com")],
    "customer_relationship_manager/042": [],
    "customer_relationship_manager/047": [_upd_c(i, "assigned_to_email", "sofia.santos@atlas.com")
                                          for i in ("00000034", "00000110", "00000177")],
    "customer_relationship_manager/052": [_upd_c("00000027", "assigned_to_email",
                                                 "raj.patel@atlas.com")],
    "customer_relationship_manager/063": [],
    "customer_relationship_manager/071": [],
    "customer_relationship_manager/077": [],
    "customer_relationship_manager/078": [_upd_c(i, "status", "Lost")
                                          for i in ("00000058", "00000088", "00000132", "00000195")],
    "email/014": [("email.delete_email", {"email_id": "00000066"})],
    "email/017": [("email.delete_email", {"email_id": "00000070"}),
                  ("email.delete_email", {"email_id": "00000479"})],
    "email/028": [("email.send_email", {"recipient": "dmitri.ivanov@atlas.com",
                                        "subject": "Update on Product Launch Analysis",
                                        "body": BODY_028})],
    "email/037": [("email.reply_email", {"email_id": "00000001", "body":
                   "Thanks for the update - I will get back to you tomorrow."})],
    "email/049": [_fwd("00000308", "carlos.rodriguez@atlas.com")],
    "email/054": [_fwd("00000349", "raj.patel@atlas.com")],
    "email/056": [_fwd("00000415", "yuki.tanaka@atlas.com")],
    "email/068": [_fwd("00000429", "anaya.patel@atlas.com")],
    "email/069": [_fwd("00000206", "raj.patel@atlas.com")],
    "email/072": [_fwd("00000412", "dmitri.ivanov@atlas.com"),
                  _fwd("00000412", "yuki.tanaka@atlas.com")],
    "email/082": [("email.reply_email", {"email_id": "00000211", "body": "Got it, thank you!"})],
    "email/086": [("email.reply_email", {"email_id": "00000188", "body": "Got it, thank you!"})],
    "multi_domain/020": [_ev("Update on Supply Chain Enhancement Workshop",
                             "chenwei.zhang@atlas.com", "2023-12-11 12:00:00", "90")],
    "multi_domain/044": [_ev("Catch up with yuki", "yuki.tanaka@atlas.com",
                             "2023-12-01 15:30:00")],
    "multi_domain/051": [("email.send_email", {"recipient": "fatima.khan@atlas.com",
                                               "subject": "Catch up soon?",
                                               "body": "We haven't caught up in a while - can "
                                                       "you send some availability over next week?"})],
    "multi_domain/056": [],
    "multi_domain/071": [("email.send_email", {"recipient": "kofi.mensah@atlas.com",
                                               "subject": "Overdue tasks",
                                               "body": "You have a few overdue tasks - can you "
                                                       "update me on them?"})],
    "multi_domain/084": [_ev("Catch up on overdue tasks", "olga.petrova@atlas.com", FIRST_FREE)],
    "multi_domain/089": [],
    "multi_domain/096": [("email.send_email", {"recipient": "jinsoo.kim@atlas.com",
                                               "subject": "Update on average session duration",
                                               "body": "I noticed average session duration was "
                                                       "less than 41 - can you update me?"})],
    "multi_domain/109": [_ev("Discuss engaged users", "nadia.moreau@atlas.com", FIRST_FREE)],
    "multi_domain/120": [_task("Improve average session duration", "nia.johnson@atlas.com",
                               "2023-12-08")],
    "multi_domain/121": [_task("Improve average session duration", "nia.johnson@atlas.com",
                               "2023-12-08")],
    "multi_domain/201": [_task("Improve total visits", "kofi.mensah@atlas.com", "2023-12-08"),
                         _ev("Discuss total visits", "kofi.mensah@atlas.com", FIRST_FREE)],
    "project_management/012": [_task("Create wireframe for dashboard", "jinsoo.kim@atlas.com",
                                     "2023-12-04")],
    "project_management/019": [_task("Fix bug in user authentication module",
                                     "yuki.tanaka@atlas.com", "2023-12-06")],
    "project_management/033": [_upd_t("00000035", "list_name", "Completed")],
    "project_management/034": [_upd_t(i, "list_name", "Completed")
                               for i in ("00000249", "00000272", "00000280", "00000296")],
    "project_management/035": [_upd_t("00000035", "list_name", "Completed")],
    "project_management/045": [],
    "project_management/048": [_upd_t("00000137", "assigned_to_email", "yuki.tanaka@atlas.com")],
    "project_management/054": [_upd_t(i, "list_name", "Backlog") for i in ("00000214", "00000267")],
    "project_management/058": [],
    "project_management/072": [_upd_t("00000162", "assigned_to_email", "olga.petrova@atlas.com")],
    "project_management/073": [_upd_t("00000122", "assigned_to_email", "nia.johnson@atlas.com")],
    "project_management/078": [_upd_t("00000066", "assigned_to_email", "kofi.mensah@atlas.com")],
}
