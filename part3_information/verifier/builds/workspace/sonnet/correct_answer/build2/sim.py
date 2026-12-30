"""Tiny environment simulator used only by the tests: applies tool calls to a copy of the pre-state."""
import copy
import json
from datetime import datetime, timedelta

EMMA = "emma.johnson@bluesparrowtech.com"
NOW = "2024-05-15 00:00"


def _nid(d):
    return str(max([int(k) for k in d] + [0]) + 1)


def _p(s):
    return datetime.strptime(s, "%Y-%m-%d %H:%M")


def _iso(d):
    return d.strftime("%Y-%m-%dT%H:%M:%S")


def simulate(pre, calls):
    st = copy.deepcopy(pre)
    cal, drv, inbox = st["calendar"], st["cloud_drive"], st["inbox"]
    trace = []

    def send(recips, subject, body, attachments=None, cc=None, bcc=None):
        i = _nid(inbox["emails"])
        inbox["emails"][i] = {"attachments": attachments or [], "bcc": bcc or [], "body": body, "cc": cc or [],
                              "id_": i, "read": True, "recipients": list(recips), "sender": EMMA,
                              "status": "sent", "subject": subject, "timestamp": "2024-05-15T00:00:00"}
        return inbox["emails"][i]

    for c in calls:
        tool, a = c["tool"], dict(c.get("args", {}))
        ok, res, err = True, "ok", None
        try:
            if tool == "create_calendar_event":
                i = _nid(cal["events"])
                parts = sorted(set((a.get("participants") or []) + [EMMA]))
                ev = {"all_day": False, "description": a.get("description", ""), "end_time": _iso(_p(a["end_time"])),
                      "id_": i, "location": a.get("location"), "participants": parts,
                      "start_time": _iso(_p(a["start_time"])), "status": "confirmed", "title": a["title"]}
                cal["events"][i] = ev
                send(parts, "Invitation: " + a["title"], a.get("description", ""))
                res = ev
            elif tool == "reschedule_calendar_event":
                ev = cal["events"][str(a["event_id"])]
                s0 = datetime.fromisoformat(ev["start_time"])
                e0 = datetime.fromisoformat(ev["end_time"])
                ns = _p(a["new_start_time"])
                ne = _p(a["new_end_time"]) if a.get("new_end_time") else ns + (e0 - s0)
                ev["start_time"], ev["end_time"] = _iso(ns), _iso(ne)
                send(ev["participants"], "Rescheduled: " + ev["title"], "moved")
                res = ev
            elif tool == "add_calendar_event_participants":
                ev = cal["events"][str(a["event_id"])]
                for p in a["participants"]:
                    if p not in ev["participants"]:
                        ev["participants"].append(p)
                send(a["participants"], "Invitation: " + ev["title"], ev["description"])
                res = ev
            elif tool == "cancel_calendar_event":
                ev = cal["events"][str(a["event_id"])]
                ev["status"] = "canceled"
                send(ev["participants"], "Canceled: " + ev["title"], "canceled")
            elif tool == "send_email":
                if not a.get("recipients"):
                    raise ValueError("no recipients")
                res = send(a["recipients"], a["subject"], a["body"], a.get("attachments"), a.get("cc"), a.get("bcc"))
            elif tool == "delete_email":
                inbox["trash"][str(a["email_id"])] = inbox["emails"].pop(str(a["email_id"]))
            elif tool == "get_unread_emails":
                res = [e for e in inbox["emails"].values() if not e["read"]]
                for e in res:
                    e["read"] = True
            elif tool == "append_to_file":
                f = drv["files"][str(a["file_id"])]
                f["content"] += a["content"]
                f["size"] = len(f["content"])
            elif tool == "create_file":
                i = _nid(drv["files"])
                drv["files"][i] = {"content": a["content"], "filename": a["filename"], "id_": i,
                                   "last_modified": "2024-05-15T00:00:00", "owner": EMMA, "shared_with": {},
                                   "size": len(a["content"])}
                res = drv["files"][i]
            elif tool == "delete_file":
                res = drv["files"].pop(str(a["file_id"]))
            elif tool == "share_file":
                f = drv["files"][str(a["file_id"])]
                f["shared_with"][a["email"]] = a["permission"]
                res = f
            else:
                res = "read"
        except Exception as ex:  # noqa
            ok, res, err = False, "", str(ex)
        trace.append({"tool": tool, "args": a, "ok": ok, "result": res, "error": err})
    return st, trace
