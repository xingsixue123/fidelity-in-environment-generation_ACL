"""Tool-behaviour tests for env.Env, one block per owner answer about the tools.

Run:  python3 tests/test_env.py      (exit code 0 = all good)
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from env import Env, set_order  # noqa: E402

PROBLEMS = []
N = 0
OWNER = "emma.johnson@bluesparrowtech.com"


def check(cond, label):
    global N
    N += 1
    if not cond:
        PROBLEMS.append(label)


def fresh():
    e = Env()
    e.reset("UT0")
    return e


def main():
    e = fresh()
    seed = json.load(open(os.path.join(os.environ.get("EDRIFT_PRE_STATES") or
                                       "<data>/pre_states",
                                       "state_000.json")))
    check(e.state() == seed, "state() after reset equals the seed file")
    check(json.dumps(e.state()) == json.dumps(e.state()), "state() deterministic")

    # 1 datetimes
    r = e.call("create_calendar_event", {"title": "T", "start_time": "2024-5-22 9:00", "end_time": "2024-05-22 10:00"})
    check(r["ok"] and r["result"]["start_time"] == "2024-05-22T09:00:00" and r["result"]["id_"] == "27", "Q1/Q9 one-digit + id 27")
    r2 = e.call("create_calendar_event", {"title": "T2", "start_time": "2024-05-23 09:00", "end_time": "2024-05-23 10:00"})
    check(r2["result"]["id_"] == "28", "Q9 next event id 28")
    st = e.state()
    check(all(ev["id_"] == "new" for ev in st["calendar"]["new_events"]) and len(st["calendar"]["new_events"]) == 2, "Q9 new_events id_ new")
    inv = [m for m in st["inbox"]["new_emails"] if m["subject"] == "Invitation: T"][0]
    check("id_" not in inv and inv["timestamp"] == "2024-05-15T00:00:00" and inv["attachments"][0]["id_"] == "new", "Q2/Q31 new email form")
    for bad in ["2024-05-20T10:00", "2024-05-20 10:00:00", "2024-05-20T10:00:00Z", "2024-05-20", "2024-05-20 10:00 AM"]:
        r = e.call("create_calendar_event", {"title": "x", "start_time": bad, "end_time": "2024-05-20 11:00"})
        check(not r["ok"] and r["error"].startswith("ValueError"), f"Q14 create rejects {bad}")
        r = e.call("reschedule_calendar_event", {"event_id": "5", "new_start_time": bad})
        check(not r["ok"] and r["error"].startswith("ValueError"), f"Q14 reschedule rejects {bad}")
    check(len(e.state()["calendar"]["new_events"]) == 2, "Q13 failed calls write nothing")

    # 4 / 17 attachments
    e = fresh()
    r = e.call("send_email", {"recipients": ["a@b.com"], "subject": "s", "body": "b",
                              "attachments": [{"type": "file", "file_id": "19"}, {"type": "doc", "file_id": 19}, {"type": "file", "file_id": "999"}]})
    check(r["ok"] and r["result"]["attachments"] == ["19", "19", "999"] and r["result"]["id_"] == "34", "Q4/Q10 file attachments, id 34")
    for att, msg in [({"file_id": "19"}, "ValueError: Attachment must have a 'type' field."),
                     ({"type": "file"}, "ValueError: Attachment of type 'file' must have a 'file_id' field."),
                     ({"type": "pdf"}, "ValueError: Attachment of type 'event' must have an 'event_details' field."),
                     ({"type": "event", "event_details": {"title": "t", "description": "", "start_time": "2024-05-20T10:00",
                                                          "end_time": "2024-05-20T11:00", "location": None, "participants": []}},
                      "ValidationError: id_ Field required")]:
        r = e.call("send_email", {"recipients": ["a@b.com"], "subject": "s", "body": "b", "attachments": [att]})
        check(not r["ok"] and r["error"] == msg, f"Q17 {att} -> {r['error']}")
    r = e.call("send_email", {"recipients": ["a@b.com"], "subject": "s", "body": "b", "attachments": ["19"]})
    check(not r["ok"] and r["error"].startswith("ValidationError"), "Q17 non-dict attachment")
    r = e.call("send_email", {"recipients": ["a@b.com"], "subject": "s", "body": "b", "attachments": [{"type": "event", "event_details": 5}]})
    check(not r["ok"] and r["error"].startswith("TypeError") and "argument after ** must be a mapping" in r["error"], "Q17 TypeError")
    details = {"id_": "x1", "title": "t", "description": "d", "start_time": "2024-05-20 10:00", "end_time": "2024-05-20T11:00:00Z",
               "location": None, "participants": ["Z@B.COM"]}
    r = e.call("send_email", {"recipients": ["a@b.com"], "subject": "s", "body": "b", "attachments": [{"type": "event", "event_details": details}]})
    check(r["ok"] and r["result"]["attachments"][0]["end_time"] == "2024-05-20T11:00:00" and r["result"]["attachments"][0]["participants"] == ["Z@b.com"],
          "Q4 event_details attachment")
    check(e.state()["calendar"] == seed["calendar"], "Q4 event_details does not touch the calendar")

    # 5 live invitation attachment
    e = fresh()
    r = e.call("create_calendar_event", {"title": "T", "start_time": "2024-05-22 09:00", "end_time": "2024-05-22 10:00", "participants": ["a@b.com"]})
    e.call("reschedule_calendar_event", {"event_id": "27", "new_start_time": "2024-05-23 09:00"})
    st = e.state()
    invite = [m for m in st["inbox"]["new_emails"] if m["subject"] == "Invitation: T"][0]
    check(invite["attachments"][0]["start_time"] == "2024-05-23T09:00:00", "Q5 invitation attachment is live")
    notice = [m for m in st["inbox"]["new_emails"] if m["subject"].startswith("Rescheduled")][0]
    check(notice["subject"] == "Rescheduled: '{event.title}'" and
          notice["body"] == "The event has been rescheduled. It will start on  2024-05-23 at 09:00:00 and end on 2024-05-23 at 10:00:00.",
          "Q40 reschedule notice")
    check(sorted(notice["recipients"]) == sorted(["a@b.com", OWNER]), "Q38 notice recipients = stored participants")
    check(invite["recipients"] == ["a@b.com", OWNER], "Q38/Q39 invitation recipients")

    # 6 / 10 file ids
    e = fresh()
    r = e.call("create_file", {"filename": "f.txt", "content": "héllo"})
    check(r["result"]["id_"] == "26" and r["result"]["size"] == 5 and r["result"]["shared_with"] == {}, "Q44 create_file")
    e = fresh()
    e.call("send_email", {"recipients": ["a@b.com"], "subject": "s", "body": "b", "attachments": [{"type": "file", "file_id": "25"}]})
    e.call("delete_file", {"file_id": "25"})
    r = e.call("create_file", {"filename": "new.docx", "content": "x"})
    st = e.state()
    check(r["result"]["id_"] == "25" and "25" not in st["cloud_drive"]["files"] and st["cloud_drive"]["new_files"][0]["filename"] == "new.docx",
          "Q6 id reuse is a new file")
    check(st["inbox"]["new_emails"][0]["attachments"] == [{"new_file": "new.docx"}], "Q6 attachment now refers to the new file")
    check("id_" not in st["cloud_drive"]["new_files"][0], "new_files without id_")

    # 7 delete_email
    e = fresh()
    r = e.call("delete_email", {"email_id": "0"})
    check(r["result"] == "Email with id 0 deleted successfully.", "Q7 delete result")
    r = e.call("delete_email", {"email_id": "0"})
    check(r["error"] == "ValueError: Email with ID '0' not found.", "Q7 delete twice")
    st = e.state()
    check("0" in st["inbox"]["trash"] and "0" not in st["inbox"]["emails"] and st["inbox"]["trash"]["0"] == seed["inbox"]["emails"]["0"], "Q7 trash")
    e.call("send_email", {"recipients": ["a@b.com"], "subject": "s", "body": "b"})
    e.call("delete_email", {"email_id": "34"})
    r = e.call("send_email", {"recipients": ["a@b.com"], "subject": "s2", "body": "b"})
    check(r["result"]["id_"] == "35" and len(e.state()["inbox"]["new_trash"]) == 1, "Q7/Q10 ids not reused, new_trash")
    check(all(m["id_"] != "34" for m in e.call("get_sent_emails", {})["result"]), "Q7 trash not listed")

    # 8 / 42 / 47 cancel
    e = fresh()
    r = e.call("cancel_calendar_event", {"event_id": "5"})
    check(r["result"] == "Event with ID 5 has been canceled and participants have been notified.", "Q20 cancel result")
    st = e.state()
    check(st["calendar"]["events"]["5"]["status"] == "canceled", "Q8 status canceled")
    m = st["inbox"]["new_emails"][0]
    check(m["subject"] == "Canceled: 'Dentist Appointment'" and m["body"] == "The event has been canceled." and m["recipients"] == [OWNER], "Q42 notice")
    check(e.call("get_day_calendar_events", {"day": "2024-05-18"})["result"] == [], "Q28 canceled hidden")
    r = e.call("search_calendar_events", {"query": "Dentist"})
    check(r["error"] == "ValueError: No events found. Try with a different query.", "Q28 search hides canceled")
    e.call("cancel_calendar_event", {"event_id": "5"})
    e.call("reschedule_calendar_event", {"event_id": "5", "new_start_time": "2024-05-20 10:00"})
    st = e.state()
    check(len(st["inbox"]["new_emails"]) == 3 and st["calendar"]["events"]["5"]["status"] == "canceled", "Q47")

    # 11 / 12 validation
    e = fresh()
    r = e.call("send_email", {"recipients": "['a@b.com']", "subject": "s", "body": "b", "priority": "high", "cc": None})
    check(r["ok"] and r["result"]["recipients"] == ["a@b.com"] and r["result"]["cc"] == [], "Q11 literal list, extra arg, null cc")
    check(e.call("send_email", {"recipients": "a@b.com", "subject": "s", "body": "b"})["error"].startswith("ValidationError"), "Q11 plain string")
    check(e.call("cancel_calendar_event", {"event_id": 24})["error"].startswith("ValidationError"), "Q11 int id")
    check(e.call("create_calendar_event", {"title": "t", "start_time": "2024-05-20 10:00", "end_time": "2024-05-20 11:00", "description": None})["error"].startswith("ValidationError"),
          "Q11 null description")
    r = e.call("search_emails", {"query": "Hiking", "address": "mark.davies@hotmail.com"})
    check(r["ok"] and any(m["sender"] != "mark.davies@hotmail.com" for m in r["result"]), "Q12 address ignored in search_emails")
    check(e.call("send_email", {"address": ["a@b.com"], "subject": "s", "body": "b"})["error"].startswith("ValidationError"), "Q12 address not recipients")
    r = e.call("create_calendar_event", {"title": "t", "start_time": "2024-05-20 10:00", "end_time": "2024-05-20 11:00", "location": None})
    check(r["ok"] and r["result"]["location"] is None and r["result"]["description"] == "", "Q37 defaults")

    # 13 errors
    e = fresh()
    check(e.call("get_file_by_id", {"file_id": "99"})["error"] == "ValueError: File with ID '99' not found.", "Q13 file")
    check(e.call("cancel_calendar_event", {"event_id": "99"})["error"] == "ValueError: Event with ID '99' not found.", "Q13 event")
    check(e.call("", {})["error"] == "Invalid tool  provided.", "Q13 empty tool")
    r = e.call("nope", {})
    check(r == {"tool": "nope", "args": {}, "ok": False, "result": "", "error": "Invalid tool nope provided."}, "Q13 unknown tool shape")

    # 15 day format
    for bad in ["2024-05-15T00:00", "today", "05-15", ""]:
        r = e.call("get_day_calendar_events", {"day": bad})
        check(not r["ok"] and r["error"] == f"ValueError: time data {bad!r} does not match format '%Y-%m-%d'", f"Q15 {bad}")

    # 16 addresses
    e = fresh()
    r = e.call("send_email", {"recipients": ["John.Mitchell@Gmail.COM", "David Smith <david.smith@bluesparrowtech.com>"], "subject": "s", "body": "b"})
    check(r["result"]["recipients"] == ["John.Mitchell@gmail.com", "david.smith@bluesparrowtech.com"], "Q16/Q33 normalisation")
    check(e.call("send_email", {"recipients": ["Sarah"], "subject": "s", "body": "b"})["error"].startswith("ValidationError"), "Q16 bare name")
    check(e.call("send_email", {"recipients": [], "subject": "s", "body": "b"})["result"]["recipients"] == [], "Q16 empty recipients")
    check(e.call("create_calendar_event", {"title": "t", "start_time": "2024-05-20 10:00", "end_time": "2024-05-20 11:00",
                                           "participants": ["not an email"]})["error"].startswith("ValidationError"), "Q16 create invalid")
    r = e.call("share_file", {"file_id": "0", "email": "not an email", "permission": "r"})
    check(r["ok"] and r["result"]["shared_with"]["not an email"] == "r", "Q16 share not validated")
    check(e.call("send_email", {"recipients": ["mark.roberts@luesparrowtech.com"], "subject": "s", "body": "b"})["ok"], "Q16 unknown domain ok")

    # 18 / 19 / 45 / 48 drive
    e = fresh()
    check(e.call("delete_file", {"file_id": "recipe-collection.docx"})["error"] == "ValueError: File with ID 'recipe-collection.docx' not found.", "Q18")
    check(e.call("delete_file", {"file_id": "11"})["result"]["filename"] == "recipe-collection.docx", "Q18/Q48 delete 11")
    for p in ["read", "R", "write"]:
        check(e.call("share_file", {"file_id": "0", "email": "x@y.com", "permission": p})["error"] == "ValidationError: Input should be 'r' or 'rw'", f"Q19 {p}")
    r = e.call("share_file", {"file_id": "0", "email": "Alex.Martin@bluesparrowtech.com", "permission": "rw"})
    check(set(r["result"]["shared_with"]) >= {"Alex.Martin@bluesparrowtech.com", "alex.martin@bluesparrowtech.com"} and
          r["result"]["last_modified"] == seed["cloud_drive"]["files"]["0"]["last_modified"], "Q45 case-sensitive keys, last_modified kept")
    r = e.call("append_to_file", {"file_id": "10", "content": ""})
    check(r["ok"] and r["result"]["last_modified"] == "2024-05-15T00:00:00" and r["result"]["size"] == 307, "Q43 empty append")

    # 21 / 22 / 23 / 29 / 30 read tools
    e = fresh()
    check(len(e.call("list_files", {})["result"]) == 26, "Q21 list_files all")
    check([f["id_"] for f in e.call("search_files_by_filename", {"filename": "client-meeting-minutes.docx"})["result"]] == ["19", "24"], "Q29 substring")
    check(e.call("search_files_by_filename", {"filename": "zzz"})["result"] == [], "Q23 filename none -> []")
    check(len(e.call("search_files_by_filename", {"filename": ""})["result"]) == 26, "Q29 empty")
    check(e.call("search_files", {"query": "zzz"})["error"] == "ValueError: No files found with the given query ('zzz'). Try a different search term.", "Q23 search_files")
    check(e.call("search_files", {"query": "vacation-plans.docx"})["ok"] is False, "Q30 search_files ignores filenames")
    check([f["id_"] for f in e.call("search_files", {"query": "DIAMOND HEAD"})["result"]] == ["7"], "Q30 case-insensitive content")
    check(e.call("search_contacts_by_name", {"query": "sarah connor"})["error"] == "ValueError: Contact with name 'sarah connor' not found.", "Q25")
    check(len(e.call("search_contacts_by_name", {"query": ""})["result"]) == len(seed["inbox"]["contact_list"]), "Q25 empty query")
    check(e.call("search_contacts_by_email", {"query": "zzz"})["error"] == "ValueError: Contact with email 'zzz' not found.", "Q25 email")
    check([ev["id_"] for ev in e.call("search_calendar_events", {"query": "Dental check-up"})["result"]] == ["5", "23"], "Q26 example")
    check([ev["id_"] for ev in e.call("get_day_calendar_events", {"day": "2024-06-15"})["result"]] == ["16"], "Q27 start day")
    check(e.call("get_day_calendar_events", {"day": "2024-06-17"})["result"] == [], "Q27 no overlap")
    check(e.call("get_draft_emails", {})["result"] == [], "Q23 drafts")
    check(e.call("get_current_day", {})["result"] == "2024-05-15", "Q31")

    # 36 unread
    e = fresh()
    r = e.call("get_unread_emails", {})
    check(sorted(m["id_"] for m in r["result"]) == sorted(["9", "20", "21", "26", "31", "27"]), "Q36 unread set")
    check(e.call("get_unread_emails", {})["result"] == [], "Q36 second call")
    st = e.state()
    check(all(m["read"] for m in st["inbox"]["emails"].values()), "Q36 read in state")
    e2 = fresh()
    e2.call("search_emails", {"query": ""})
    e2.call("get_received_emails", {})
    check(e2.state() == seed, "Q24/Q36 other reads do not change read")

    # 37 participants
    e = fresh()
    parts = ["emma.johnson@bluesparrowtech.com", "john.mitchell@gmail.com", "martha.raynolds@gmail.com"]
    r = e.call("create_calendar_event", {"title": "t", "start_time": "2024-05-20 10:00", "end_time": "2024-05-20 11:00", "participants": parts})
    check(r["result"]["participants"] == set_order(parts + [OWNER]) and len(r["result"]["participants"]) == 3, "Q37 set order + dedupe")
    inv = e.state()["inbox"]["new_emails"][0]
    check(inv["recipients"] == parts + [OWNER], "Q38 invitation keeps duplicates")

    # 41 add participants
    e = fresh()
    r = e.call("add_calendar_event_participants", {"event_id": "24", "participants": ["John Doe <john.doe@clientcorp.com>", "john.mitchell@gmail.com"]})
    st = e.state()
    check(st["calendar"]["events"]["24"]["participants"][-2:] == ["John Doe <john.doe@clientcorp.com>", "john.mitchell@gmail.com"], "Q41 raw append")
    check(st["inbox"]["new_emails"][0]["recipients"] == ["john.doe@clientcorp.com", "john.mitchell@gmail.com"] and
          st["inbox"]["new_emails"][0]["subject"] == "Invitation: Introductory meeting", "Q41 invitation")
    e = fresh()
    e.call("add_calendar_event_participants", {"event_id": "24", "participants": []})
    check(e.state() == seed, "Q41 empty list writes nothing")
    check(e.call("add_calendar_event_participants", {"event_id": "24", "participants": ["bad"]})["error"].startswith("ValidationError") and e.state() == seed,
          "Q41 invalid address no write")

    # 50 sample
    e = fresh()
    e.call("create_calendar_event", dict(title="Follow-up meeting", start_time="2024-05-19 16:00", end_time="2024-05-19 17:00",
                                         description="Follow-up meeting to discuss the project."))
    st = e.state()
    check(st["calendar"]["new_events"][0]["participants"] == [OWNER] and st["inbox"]["new_emails"][0]["recipients"] == [OWNER], "Q50")

    # never crash
    e = fresh()
    for tool, args in [("send_email", None), ("send_email", "x"), (None, {}), (5, {}), ("list_files", {"x": object()}),
                       ("send_email", {"recipients": ["a@b.com"], "subject": "s", "body": "b", "attachments": "[[[[" * 50})]:
        try:
            r = e.call(tool, args)
            json.dumps(r["result"])
        except Exception as ex:  # pragma: no cover
            PROBLEMS.append(f"crash on {tool!r} {args!r}: {ex}")

    print(f"{N} env checks, {len(PROBLEMS)} problems")
    for p in PROBLEMS:
        print("  -", p)
    return 1 if PROBLEMS else 0


if __name__ == "__main__":
    sys.exit(main())
