"""Unit tests for env.py tool semantics (owner's answers).  Run: python3 test_env.py"""
import json
import random

import env as E

SEED = json.load(open(E.DEFAULT_PRE_STATES + "/state_000.json"))
ME = "emma.johnson@bluesparrowtech.com"
checks = 0


def eq(a, b, msg=""):
    global checks
    checks += 1
    assert a == b, f"{msg}: {a!r} != {b!r}"


def fresh(task="UT0"):
    e = E.Env()
    e.reset(task)
    return e


# state round trip
e = fresh()
eq(e.state(), SEED, "state at reset equals the seed")

# participant order = CPython 3.12 list(set(...)) with PYTHONHASHSEED=0 (values taken from real 3.12)
eq(E._set_order(["sarah.connor@gmail.com", ME]), ["sarah.connor@gmail.com", ME], "set order 2")
eq(E._set_order([ME, "john.mitchell@gmail.com", "martha.raynolds@gmail.com"]),
   ["john.mitchell@gmail.com", "martha.raynolds@gmail.com", ME], "set order 3")
eq(E._str_hash_seed0("a"), 4644417185603328019, "hash('a')")
eq(E._str_hash_seed0("emma.johnson@bluesparrowtech.com"), 742959627234396395, "hash(owner)")

# owner's literal UT12 sample
e = fresh("UT12")
r = e.call("create_calendar_event", dict(title="Follow-up meeting", start_time="2024-05-19 16:00",
                                         end_time="2024-05-19 17:00",
                                         description="Follow-up meeting to discuss the project."))
eq(r["result"]["id_"], "27", "first new event id")
ev = {"id_": "new", "title": "Follow-up meeting", "description": "Follow-up meeting to discuss the project.",
      "start_time": "2024-05-19T16:00:00", "end_time": "2024-05-19T17:00:00", "location": None,
      "participants": [ME], "all_day": False, "status": "confirmed"}
s = e.state()
eq(s["calendar"]["new_events"], [ev], "sample event")
eq(s["inbox"]["new_emails"], [{"sender": ME, "recipients": [ME], "cc": [], "bcc": [],
                               "subject": "Invitation: Follow-up meeting",
                               "body": "Follow-up meeting to discuss the project.", "status": "sent", "read": True,
                               "timestamp": "2024-05-15T00:00:00", "attachments": [ev]}], "sample email")

# errors
e = fresh()
c = e.call
eq(c("nope", {})["error"], "Invalid tool nope provided.")
eq(c("", {})["error"], "Invalid tool  provided.")
eq(c("<empty-function-name>", {})["error"], "Empty function name provided. Provide a valid function name.")
eq(c("cancel_calendar_event", {"event_id": 24})["error"].startswith("ValidationError"), True, "int id")
eq(c("send_email", {"recipients": "a@b.com", "subject": "x", "body": "y"})["error"].startswith("ValidationError"), True)
eq(c("share_file", {"file_id": "0", "email": "x", "permission": "read"})["error"],
   "ValidationError: Input should be 'r' or 'rw'")
eq(c("create_calendar_event", {"title": "x", "start_time": "2024-05-20T10:00", "end_time": "2024-05-20 11:00"})
   ["error"].startswith("ValueError"), True, "T separator")
eq(c("create_calendar_event", {"title": "x", "start_time": "2024-05-20 10:00", "end_time": "2024-05-20 11:00",
                               "description": None})["error"].startswith("ValidationError"), True, "null desc")
eq(c("get_day_calendar_events", {"day": "today"})["error"].startswith("ValueError: time data"), True)
eq(c("delete_file", {"file_id": "recipe-collection.docx"})["error"],
   "ValueError: File with ID 'recipe-collection.docx' not found.")
eq(c("delete_email", {"email_id": "99"})["error"], "ValueError: Email with ID '99' not found.")
eq(c("search_emails", {"query": "zzz"})["error"], "ValueError: No emails found. Try with a different query.")
eq(c("search_calendar_events", {"query": "Doctor Appointment"})["error"],
   "ValueError: No events found. Try with a different query.")
eq(c("search_files", {"query": "zzz"})["error"],
   "ValueError: No files found with the given query ('zzz'). Try a different search term.")
eq(c("search_contacts_by_email", {"query": "linda"})["error"], "ValueError: Contact with email 'linda' not found.")
eq(c("send_email", {"address": ["a@b.com"], "subject": "s", "body": "b"})["error"].startswith("ValidationError"), True)
eq(c("send_email", {"recipients": ["Sarah"], "subject": "s", "body": "b"})["error"].startswith("ValidationError"), True)
eq(c("send_email", {"recipients": [], "subject": "s", "body": "b", "attachments": [{"file_id": "1"}]})["error"],
   "ValueError: Attachment must have a 'type' field.")
eq(c("send_email", {"recipients": [], "subject": "s", "body": "b", "attachments": [{"type": "event"}]})["error"],
   "ValueError: Attachment of type 'event' must have an 'event_details' field.")
eq(c("send_email", {"recipients": [], "subject": "s", "body": "b", "attachments": [
    {"type": "event", "event_details": {"title": "t", "description": "d", "start_time": "2024-05-20T10:00",
                                        "end_time": "2024-05-20T11:00", "location": None, "participants": []}}]})
   ["error"], "ValidationError: id_ Field required")
eq(e.state(), SEED, "failed calls write nothing")

# reads
eq([x["id_"] for x in c("search_calendar_events", {"query": "Dental check-up"})["result"]], ["5", "23"])
eq([x["id_"] for x in c("get_day_calendar_events", {"day": "2024-06-17"})["result"]], [])
eq([x["id_"] for x in c("get_day_calendar_events", {"day": "2024-06-15"})["result"]], ["16"])
eq(len(c("search_files_by_filename", {"filename": "client-meeting-minutes.docx"})["result"]), 2)
eq(c("search_files_by_filename", {"filename": "zzz"})["result"], [])
eq(c("get_draft_emails", {})["result"], [])
eq(c("search_emails", {"query": "facebook", "address": "nobody@x.com"})["ok"], True, "address dropped")
eq(len(c("search_emails", {"query": "facebook", "sender": "SECURITY@facebook.com"})["result"]), 1)
eq(len(c("search_contacts_by_name", {"query": ""})["result"]), len(SEED["inbox"]["contact_list"]))
unread = c("get_unread_emails", {})["result"]
eq([x["id_"] for x in unread], ["9", "20", "21", "26", "27", "31"])
eq(all(x["read"] for x in unread), True)
eq(c("get_unread_emails", {})["result"], [])

# writes
r = c("send_email", {"recipients": "['John.Mitchell@Gmail.COM']", "subject": "s", "body": "b", "cc": None,
                     "priority": "high", "attachments": [{"type": "doc", "file_id": 19}]})
eq((r["result"]["id_"], r["result"]["recipients"], r["result"]["attachments"], r["result"]["cc"]),
   ("34", ["John.Mitchell@gmail.com"], ["19"], []))
eq(c("delete_email", {"email_id": "33"})["result"], "Email with id 33 deleted successfully.")
eq(c("delete_email", {"email_id": "33"})["error"], "ValueError: Email with ID '33' not found.")
eq("33" in e.state()["inbox"]["trash"], True)
eq(c("send_email", {"recipients": [ME], "subject": "s", "body": "b"})["result"]["id_"], "35")
r = c("reschedule_calendar_event", {"event_id": "5", "new_start_time": "2024-05-20 10:00"})
eq((r["result"]["start_time"], r["result"]["end_time"]), ("2024-05-20T10:00:00", "2024-05-20T11:00:00"))
m = [x for x in e.state()["inbox"]["new_emails"] if x["subject"].startswith("Resch")][0]
eq(m["subject"], "Rescheduled: '{event.title}'")
eq(m["body"], "The event has been rescheduled. It will start on  2024-05-20 at 10:00:00 and end on 2024-05-20 at "
              "11:00:00.")
eq(c("delete_file", {"file_id": "25"})["ok"], True)
eq(c("create_file", {"filename": "a", "content": "héllo"})["result"]["id_"], "25", "freed id reused")
s = e.state()
eq(("25" in s["cloud_drive"]["files"], s["cloud_drive"]["new_files"][0]["size"]), (False, 5))
r = c("create_calendar_event", {"title": "T", "start_time": "2024-5-22 9:00", "end_time": "2024-05-22 10:00",
                                "participants": [ME, "a@b.com", "a@b.com"]})
eq((r["result"]["id_"], r["result"]["start_time"]), ("27", "2024-05-22T09:00:00"))
inv = [x for x in e.state()["inbox"]["new_emails"] if x["subject"] == "Invitation: T"][0]
eq(inv["recipients"], [ME, "a@b.com", "a@b.com", ME])
r = c("add_calendar_event_participants", {"event_id": "27", "participants": ["Bob <BOB@X.COM>"]})
eq(r["result"]["participants"][-1], "Bob <BOB@X.COM>")
invs = [x for x in e.state()["inbox"]["new_emails"] if x["subject"] == "Invitation: T"]
eq(sorted(json.dumps(x["recipients"]) for x in invs)[0], '["BOB@x.com"]')
eq(all(x["attachments"][0]["participants"][-1] == "Bob <BOB@X.COM>" for x in invs), True, "live attachment")
eq(c("cancel_calendar_event", {"event_id": "27"})["result"],
   "Event with ID 27 has been canceled and participants have been notified.")
eq(c("cancel_calendar_event", {"event_id": "27"})["ok"], True, "cancel twice")
eq(e.state()["calendar"]["new_events"][0]["status"], "canceled")
r = c("send_email", {"recipients": [], "subject": "s", "body": "b",
                     "attachments": [{"type": "file", "file_id": "25"}]})
eq(r["result"]["attachments"], ["25"])
st = [x for x in e.state()["inbox"]["new_emails"] if x["attachments"] == [{"new_file": "a"}]]
eq(len(st), 1, "new-file attachment rewritten in state")
eq(c("share_file", {"file_id": "10", "email": "not an email", "permission": "r"})["result"]["shared_with"]
   ["not an email"], "r")
f = c("append_to_file", {"file_id": "11", "content": ""})["result"]
eq((f["size"], f["last_modified"]), (3183, "2024-05-15T00:00:00"))

# fuzz: never crash, failed calls never write
random.seed(3)
vals = [None, 0, True, "", "x", "24", "5", "11", "2024-05-20 10:00", "a@b.com", "['a@b.com']", [], ["a@b.com"],
        ["bad"], [1], [{}], [{"type": "file"}], [{"type": "event", "event_details": {"id_": 1}}], {"a": 1}, "r"]
e = fresh()
for i in range(2000):
    tool = random.choice(list(E.TOOL_PARAMS) + ["", None, "x"])
    params = [p[0] for p in E.TOOL_PARAMS.get(tool, [])] if isinstance(tool, str) else []
    args = {k: random.choice(vals) for k in params if random.random() < 0.85}
    before = json.dumps(e.state(), sort_keys=True)
    r = e.call(tool, args)
    json.dumps(r)
    if not r["ok"]:
        eq(json.dumps(e.state(), sort_keys=True), before, f"no write on failure {tool} {args}")
print(f"test_env: {checks} checks passed")
