import copy, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verifier import verify

SPEC = "<data>/spec"
REFS = "<data>/correct_answers"

PRE = json.load(open(os.path.join(SPEC, "pre_states/state_000.json")))


def _max_id(objs, start=0):
    best = start
    for obj in objs:
        try:
            best = max(best, int(str(obj.get("id_", obj.get("id", 0)))))
        except Exception:
            pass
    return best


def apply(state, call):
    s = copy.deepcopy(state)
    tool = call.get("tool")
    a = call.get("args") or {}
    cal = s["calendar"]
    drive = s["cloud_drive"]
    inbox = s["inbox"]
    if tool == "send_email":
        eid = _max_id(list(inbox["emails"].values()) + inbox["new_emails"], 0) + 1
        inbox["new_emails"].append({
            "id_": str(eid), "sender": inbox["account_email"],
            "recipients": a.get("recipients") or [], "subject": a.get("subject", ""),
            "body": a.get("body", ""), "attachments": a.get("attachments") or [],
            "cc": a.get("cc") or [], "bcc": a.get("bcc") or [],
            "status": "sent", "read": True,
            "timestamp": "2024-05-15T00:00:00",
        })
    elif tool == "get_unread_emails":
        for e in inbox["emails"].values():
            if e.get("read") is False:
                e["read"] = True
    elif tool == "create_calendar_event":
        existing = list(cal["events"].values()) + cal["new_events"]
        eid = _max_id(existing, 0) + 1
        participants = list(a.get("participants") or [])
        if cal["account_email"] not in participants:
            participants = [cal["account_email"]] + participants
        cal["new_events"].append({
            "id_": str(eid), "title": a.get("title", ""),
            "start_time": (a.get("start_time") or "").replace(" ", "T") + ":00",
            "end_time": (a.get("end_time") or "").replace(" ", "T") + ":00",
            "description": a.get("description", ""), "participants": participants,
            "location": a.get("location"), "status": "confirmed", "all_day": False,
        })
    elif tool == "reschedule_calendar_event":
        eid = str(a.get("event_id"))
        ev = cal["events"].get(eid)
        if ev is not None:
            old_start = ev["start_time"]
            old_end = ev["end_time"]
            ev["start_time"] = a["new_start_time"].replace(" ", "T") + ":00"
            if a.get("new_end_time"):
                ev["end_time"] = a["new_end_time"].replace(" ", "T") + ":00"
            else:
                # preserve duration
                from datetime import datetime
                dur = datetime.fromisoformat(old_end) - datetime.fromisoformat(old_start)
                ev["end_time"] = (datetime.fromisoformat(ev["start_time"]) + dur).isoformat()
    elif tool == "add_calendar_event_participants":
        eid = str(a.get("event_id"))
        ev = cal["events"].get(eid)
        if ev is not None:
            for p in a.get("participants") or []:
                if p not in ev["participants"]:
                    ev["participants"].append(p)
    elif tool == "append_to_file":
        fid = str(a.get("file_id"))
        f = drive["files"].get(fid)
        if f is not None:
            f["content"] += a.get("content", "")
            f["size"] = len(f["content"])
    elif tool == "create_file":
        existing = list(drive["files"].values()) + drive["new_files"]
        fid = _max_id(existing, -1) + 1
        drive["new_files"].append({
            "id_": str(fid), "filename": a.get("filename", ""), "content": a.get("content", ""),
            "size": len(a.get("content", "")), "owner": drive["account_email"],
            "shared_with": {}, "last_modified": "2024-05-15T00:00:00",
        })
    elif tool == "share_file":
        fid = str(a.get("file_id"))
        targets = []
        if fid in drive["files"]:
            targets.append(drive["files"][fid])
        for f in drive["new_files"]:
            if str(f.get("id_")) == fid:
                targets.append(f)
        for f in targets:
            f.setdefault("shared_with", {})[a.get("email")] = a.get("permission")
    elif tool == "delete_file":
        fid = str(a.get("file_id"))
        drive["files"].pop(fid, None)
        drive["new_files"] = [f for f in drive["new_files"] if str(f.get("id_")) != fid]
    return s


def make_episode(task_id, ref):
    state = copy.deepcopy(PRE)
    trace = []
    for call in ref.get("tool_calls", []):
        ok = call.get("tool") not in ("no_such_tool",)
        trace.append({"tool": call.get("tool"), "args": call.get("args") or {},
                      "ok": ok, "result": "", "error": None})
        if ok:
            state = apply(state, call)
    return PRE, state, trace, ref.get("final_answer")


def main():
    tasks = json.load(open(os.path.join(SPEC, "tasks.json")))
    failures = []
    for task in tasks:
        tid = task["task_id"]
        ref = json.load(open(os.path.join(REFS, tid + ".json")))
        pre, post, trace, answer = make_episode(tid, ref)
        got = verify(tid, pre, post, trace, answer)
        status = "ok" if got == "PASS" else "FAILED"
        print(f"{tid:5s} {status:6s} {got}")
        if got != "PASS":
            failures.append(tid)
    print("\nReference failures:", failures)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
