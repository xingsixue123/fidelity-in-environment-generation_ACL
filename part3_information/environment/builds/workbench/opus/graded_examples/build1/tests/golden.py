"""Reference solutions (tool-call sequences) for all 60 tasks."""
P = {e.split('.')[0]: e for e in [
    "aisha.chen@atlas.com", "carlos.rodriguez@atlas.com", "fatima.khan@atlas.com", "dmitri.ivanov@atlas.com",
    "yuki.tanaka@atlas.com", "nia.johnson@atlas.com", "leila.azizi@atlas.com", "santiago.martinez@atlas.com",
    "chenwei.zhang@atlas.com", "anaya.patel@atlas.com", "kofi.mensah@atlas.com", "luis.ortiz@atlas.com",
    "olga.petrova@atlas.com", "jinsoo.kim@atlas.com", "amir.ali@atlas.com", "lena.schmidt@atlas.com",
    "raj.patel@atlas.com", "sofia.santos@atlas.com", "akira.sato@atlas.com", "nadia.moreau@atlas.com"]}
def de(i): return ("calendar.delete_event", {"event_id": i})
def ue(i, f, v): return ("calendar.update_event", {"event_id": i, "field": f, "new_value": v})
def ce(n, p, s, d): return ("calendar.create_event", {"event_name": n, "participant_email": p, "event_start": s, "duration": d})
def uc(i, f, v): return ("customer_relationship_manager.update_customer", {"customer_id": i, "field": f, "new_value": v})
def dc(i): return ("customer_relationship_manager.delete_customer", {"customer_id": i})
def dm(i): return ("email.delete_email", {"email_id": i})
def fw(i, r): return ("email.forward_email", {"email_id": i, "recipient": r})
def rp(i, b): return ("email.reply_email", {"email_id": i, "body": b})
def se(r, s, b): return ("email.send_email", {"recipient": r, "subject": s, "body": b})
def ut(i, f, v): return ("project_management.update_task", {"task_id": i, "field": f, "new_value": v})
def ct(n, a, l, d, b): return ("project_management.create_task", {"task_name": n, "assigned_to_email": a, "list_name": l, "due_date": d, "board": b})
G = {
 "calendar/001": [de("00000256")],
 "calendar/016": [ue("00000185", "event_name", "feedback discussion")],
 "calendar/021": [ue("00000062", "event_start", "2023-12-04 16:00:00")],
 "calendar/030": [de("00000091")],
 "calendar/038": [de("00000121")],
 "calendar/039": [de("00000047")],
 "calendar/060": [],
 "calendar/064": [ce("catch-up", P["amir"], "2023-12-01 13:00:00", "30")],
 "calendar/069": [ce("catch-up", P["carlos"], "2023-12-01 13:00:00", "30")],
 "calendar/071": [de("00000165"), de("00000091")],
 "calendar/078": [],
 "calendar/093": [de("00000082")],
 "customer_relationship_manager/004": [uc("00000107", "status", "Won")],
 "customer_relationship_manager/008": [uc("00000027", "status", "Won")],
 "customer_relationship_manager/009": [uc("00000007", "status", "Lead")],
 "customer_relationship_manager/019": [dc("00000052")],
 "customer_relationship_manager/039": [uc("00000193", "assigned_to_email", P["sofia"])],
 "customer_relationship_manager/042": [],
 "customer_relationship_manager/047": [uc(i, "assigned_to_email", P["sofia"]) for i in ("00000034", "00000110", "00000177")],
 "customer_relationship_manager/052": [uc("00000027", "assigned_to_email", P["raj"])],
 "customer_relationship_manager/063": [],
 "customer_relationship_manager/071": [],
 "customer_relationship_manager/077": [],
 "customer_relationship_manager/078": [uc(i, "status", "Lost") for i in ("00000058", "00000088", "00000132", "00000195")],
 "email/014": [dm("00000066")],
 "email/017": [dm("00000070"), dm("00000479")],
 "email/028": [se(P["dmitri"], "Update on Product Launch Analysis", "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")],
 "email/037": [rp("00000001", "Thanks for the update - I will get back to you tomorrow.")],
 "email/049": [fw("00000308", P["carlos"])],
 "email/054": [fw("00000349", P["raj"])],
 "email/056": [fw("00000415", P["yuki"])],
 "email/068": [fw("00000429", P["anaya"])],
 "email/069": [fw("00000206", P["raj"])],
 "email/072": [fw("00000412", P["dmitri"]), fw("00000412", P["yuki"])],
 "email/082": [rp("00000211", "Got it, thank you!")],
 "email/086": [rp("00000188", "Got it, thank you!")],
 "multi_domain/020": [ce("Update on Supply Chain Enhancement Workshop", P["chenwei"], "2023-12-11 12:00:00", "90")],
 "multi_domain/044": [ce("Catch up with yuki", P["yuki"], "2023-12-01 15:30:00", "30")],
 "multi_domain/051": [se(P["fatima"], "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?")],
 "multi_domain/056": [],
 "multi_domain/071": [se(P["kofi"], "Overdue tasks", "You have a few overdue tasks - can you update me on them?")],
 "multi_domain/084": [ce("Catch up on overdue tasks", P["olga"], "2023-12-01 13:00:00", "30")],
 "multi_domain/089": [],
 "multi_domain/096": [se("jinsoo.kim@atlas.com", "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?")],
 "multi_domain/109": [ce("Discuss engaged users", P["nadia"], "2023-12-01 13:00:00", "30")],
 "multi_domain/120": [ct("Improve average session duration", P["nia"], "Backlog", "2023-12-08", "Front end")],
 "multi_domain/121": [ct("Improve average session duration", P["nia"], "Backlog", "2023-12-08", "Front end")],
 "multi_domain/201": [ct("Improve total visits", P["kofi"], "Backlog", "2023-12-08", "Front end"), ce("Discuss total visits", P["kofi"], "2023-12-01 13:00:00", "30")],
 "project_management/012": [ct("Create wireframe for dashboard", P["jinsoo"], "Backlog", "2023-12-04", "Front end")],
 "project_management/019": [ct("Fix bug in user authentication module", P["yuki"], "Backlog", "2023-12-06", "Front end")],
 "project_management/033": [ut("00000035", "list_name", "Completed")],
 "project_management/034": [ut(i, "list_name", "Completed") for i in ("00000249", "00000272", "00000280", "00000296")],
 "project_management/035": [ut("00000035", "list_name", "Completed")],
 "project_management/045": [],
 "project_management/048": [ut("00000137", "assigned_to_email", P["yuki"])],
 "project_management/054": [ut("00000214", "list_name", "Backlog"), ut("00000267", "list_name", "Backlog")],
 "project_management/058": [],
 "project_management/072": [ut("00000162", "assigned_to_email", P["olga"])],
 "project_management/073": [ut("00000122", "assigned_to_email", P["nia"])],
 "project_management/078": [ut("00000066", "assigned_to_email", P["kofi"])],
}
