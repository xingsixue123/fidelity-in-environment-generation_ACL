"""Tiny simulator of the workspace tools (mirrors the post-state format seen in graded_examples)."""
import copy, json
ME = "emma.johnson@bluesparrowtech.com"
NOW = "2024-05-15T00:00:00"
PRE_PATH = "../../spec_L2k3/pre_states/state_000.json"

def load_pre():
    return json.load(open(PRE_PATH))

class Env:
    def __init__(self, pre):
        self.s = copy.deepcopy(pre)
        self.trace = []
    def _log(self, tool, args, result=None):
        self.trace.append({"tool": tool, "args": args, "ok": True, "result": result, "error": None})
    def iso(self, t):
        return t.replace(" ", "T") + ":00"
    def create_event(self, title, start, end, description="", participants=None, location=None):
        parts = list(participants or [])
        if ME not in parts:
            parts.append(ME)
        ev = {"id_": "new", "title": title, "description": description, "start_time": self.iso(start),
              "end_time": self.iso(end), "location": location, "participants": parts, "all_day": False,
              "status": "confirmed"}
        self.s["calendar"]["new_events"].append(ev)
        self.s["inbox"]["new_emails"].append({"sender": ME, "recipients": list(participants or []) + [ME], "cc": [], "bcc": [],
            "subject": "Invitation: " + title, "body": description, "status": "sent", "read": True,
            "timestamp": NOW, "attachments": [copy.deepcopy(ev)]})
        self._log("create_calendar_event", {"title": title, "start_time": start, "end_time": end})
        return ev
    def cancel_new(self, ev):
        ev["status"] = "canceled"
        self.s["inbox"]["new_emails"].append({"sender": ME, "recipients": list(ev["participants"]), "cc": [], "bcc": [],
            "subject": "Canceled: '%s'" % ev["title"], "body": "The event has been canceled.", "status": "sent",
            "read": True, "timestamp": NOW, "attachments": [copy.deepcopy(ev)]})
    def cancel(self, eid):
        ev = self.s["calendar"]["events"][eid]; self.cancel_new(ev)
    def reschedule(self, eid, start, end=None):
        ev = self.s["calendar"]["events"][eid]
        from datetime import datetime
        if end is None:
            a = datetime.fromisoformat(ev["start_time"]); b = datetime.fromisoformat(ev["end_time"])
            ns = datetime.fromisoformat(self.iso(start)); end_iso = (ns + (b - a)).isoformat()
        else:
            end_iso = self.iso(end)
        ev["start_time"] = self.iso(start); ev["end_time"] = end_iso
        self.s["inbox"]["new_emails"].append({"sender": ME, "recipients": list(ev["participants"]), "cc": [], "bcc": [],
            "subject": "Rescheduled: '{event.title}'", "body": "rescheduled", "status": "sent", "read": True,
            "timestamp": NOW, "attachments": [copy.deepcopy(ev)]})
    def add_participants(self, eid, ps):
        ev = self.s["calendar"]["events"][eid]
        ev["participants"].extend(ps)
        self.s["inbox"]["new_emails"].append({"sender": ME, "recipients": list(ps), "cc": [], "bcc": [],
            "subject": "Invitation: " + ev["title"], "body": ev["description"], "status": "sent", "read": True,
            "timestamp": NOW, "attachments": [copy.deepcopy(ev)]})
    def send(self, recipients, subject, body, attachments=None, cc=None, bcc=None):
        self.s["inbox"]["new_emails"].append({"sender": ME, "recipients": list(recipients), "cc": list(cc or []),
            "bcc": list(bcc or []), "subject": subject, "body": body, "status": "sent", "read": True,
            "timestamp": NOW, "attachments": list(attachments or [])})
        self._log("send_email", {"recipients": recipients, "subject": subject, "body": body})
    def delete_email(self, eid):
        e = self.s["inbox"]["emails"].pop(eid); self.s["inbox"]["trash"][eid] = e
    def read_unread(self):
        for e in self.s["inbox"]["emails"].values():
            if e["read"] is False: e["read"] = True
        self._log("get_unread_emails", {})
    def append(self, fid, content):
        f = self.s["cloud_drive"]["files"][fid]
        f["content"] += content; f["size"] = len(f["content"]); f["last_modified"] = NOW
    def create_file(self, filename, content):
        f = {"filename": filename, "content": content, "owner": ME, "last_modified": NOW, "shared_with": {},
             "size": len(content)}
        self.s["cloud_drive"]["new_files"].append(f); return f
    def share(self, f, email, perm):
        if isinstance(f, str):
            self.s["cloud_drive"]["files"][f]["shared_with"][email] = perm
        else:
            f["shared_with"][email] = perm
    def delete_file(self, fid):
        self.s["cloud_drive"]["files"].pop(fid)
