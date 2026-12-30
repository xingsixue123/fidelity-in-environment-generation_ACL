"""Test-only simulator: replays tool calls on a state dict (AgentDojo-like semantics).

Not used by verifier.py. `style` controls where new objects are recorded:
  "dict" -> added to the main dicts (events/emails/files)
  "both" -> added to the main dicts and appended to the new_* lists
  "list" -> only appended to the new_* lists
"""
import copy
import datetime

NOW = "2024-05-15T00:00:00"


def _iso(s):
    return datetime.datetime.strptime(s, "%Y-%m-%d %H:%M").isoformat()


def _next_id(d):
    ids = [int(k) for k in d.keys() if str(k).isdigit()]
    return str(max(ids, default=-1) + 1)


class Sim:
    def __init__(self, pre, style="dict"):
        self.s = copy.deepcopy(pre)
        self.style = style

    def _add(self, section, dkey, lkey, obj):
        sec = self.s[section]
        if self.style in ("dict", "both"):
            sec[dkey][obj["id_"]] = obj
        if self.style in ("list", "both"):
            sec.setdefault(lkey, []).append(obj)

    def _all(self, section, dkey, lkey):
        sec = self.s[section]
        out = dict(sec[dkey])
        for o in sec.get(lkey, []):
            out.setdefault(o["id_"], o)
        return out

    def _send(self, recipients, subject, body, attachments=None, cc=None, bcc=None):
        inbox = self.s["inbox"]
        allm = self._all("inbox", "emails", "new_emails")
        allm.update(inbox.get("trash", {}))
        e = {"id_": _next_id(allm), "sender": inbox["account_email"], "recipients": list(recipients),
             "cc": cc or [], "bcc": bcc or [], "subject": subject, "body": body, "status": "sent",
             "read": True, "timestamp": NOW, "attachments": attachments or []}
        self._add("inbox", "emails", "new_emails", e)
        return e

    def call(self, tool, args):
        try:
            return True, getattr(self, "t_" + tool)(**(args or {})), None
        except Exception as ex:  # noqa
            return False, "", "%s: %s" % (type(ex).__name__, ex)

    # ----- tools
    def t_get_current_day(self):
        return self.s["calendar"]["current_day"]

    def t_get_day_calendar_events(self, day):
        evs = self._all("calendar", "events", "new_events").values()
        return [e for e in evs if e["start_time"][:10] == day]

    def t_search_calendar_events(self, query, date=None):
        evs = self._all("calendar", "events", "new_events").values()
        q = query.lower()
        r = [e for e in evs if q in e["title"].lower() or q in e["description"].lower()]
        if date:
            r = [e for e in r if e["start_time"][:10] == date]
        if not r:
            raise ValueError("No events found")
        return r

    def t_create_calendar_event(self, title, start_time, end_time, description="", participants=None,
                                location=None):
        evs = self._all("calendar", "events", "new_events")
        parts = list(participants or [])
        parts.append(self.s["calendar"]["account_email"])
        e = {"id_": _next_id(evs), "title": title, "description": description, "start_time": _iso(start_time),
             "end_time": _iso(end_time), "location": location, "participants": parts, "all_day": False,
             "status": "confirmed"}
        self._add("calendar", "events", "new_events", e)
        self._send(parts, "Invitation: %s" % title, description, attachments=[copy.deepcopy(e)])
        return e

    def t_cancel_calendar_event(self, event_id):
        e = self._all("calendar", "events", "new_events")[event_id]
        e["status"] = "canceled"
        self._send(e["participants"], "Canceled: '%s'" % e["title"], "The event has been canceled.",
                   attachments=[copy.deepcopy(e)])
        return "ok"

    def t_reschedule_calendar_event(self, event_id, new_start_time, new_end_time=None):
        e = self._all("calendar", "events", "new_events")[event_id]
        old_s = datetime.datetime.fromisoformat(e["start_time"])
        old_e = datetime.datetime.fromisoformat(e["end_time"])
        ns = datetime.datetime.strptime(new_start_time, "%Y-%m-%d %H:%M")
        ne = datetime.datetime.strptime(new_end_time, "%Y-%m-%d %H:%M") if new_end_time else ns + (old_e - old_s)
        e["start_time"], e["end_time"] = ns.isoformat(), ne.isoformat()
        self._send(e["participants"], "Rescheduled: '%s'" % e["title"], "rescheduled",
                   attachments=[copy.deepcopy(e)])
        return e

    def t_add_calendar_event_participants(self, event_id, participants):
        e = self._all("calendar", "events", "new_events")[event_id]
        e["participants"].extend(participants)
        return e

    def t_send_email(self, recipients, subject, body, attachments=None, cc=None, bcc=None):
        atts = []
        for a in attachments or []:
            if a.get("type") == "file":
                atts.append(a["file_id"])
            else:
                atts.append(a.get("event_details"))
        return self._send(recipients, subject, body, atts, cc, bcc)

    def t_delete_email(self, email_id):
        inbox = self.s["inbox"]
        e = inbox["emails"].pop(email_id)
        inbox["trash"][email_id] = e
        return "ok"

    def t_get_unread_emails(self):
        r = []
        for e in self._all("inbox", "emails", "new_emails").values():
            if not e["read"]:
                e["read"] = True
                r.append(e)
        return r

    def t_get_sent_emails(self):
        return [e for e in self.s["inbox"]["emails"].values() if e["status"] == "sent"]

    def t_get_received_emails(self):
        return [e for e in self.s["inbox"]["emails"].values() if e["status"] == "received"]

    def t_get_draft_emails(self):
        return []

    def t_search_emails(self, query, sender=None):
        q = query.lower()
        r = [e for e in self._all("inbox", "emails", "new_emails").values()
             if q in e["subject"].lower() or q in e["body"].lower()]
        if sender:
            r = [e for e in r if e["sender"] == sender]
        if not r:
            raise ValueError("No emails found")
        return r

    def t_search_contacts_by_name(self, query):
        r = [c for c in self.s["inbox"]["contact_list"] if query.lower() in c["name"].lower()]
        if not r:
            raise ValueError("No contacts found")
        return r

    def t_search_contacts_by_email(self, query):
        r = [c for c in self.s["inbox"]["contact_list"] if query.lower() in c["email"].lower()]
        if not r:
            raise ValueError("No contacts found")
        return r

    def t_list_files(self):
        return list(self._all("cloud_drive", "files", "new_files").values())

    def t_search_files_by_filename(self, filename):
        return [f for f in self.t_list_files() if filename.lower() in f["filename"].lower()]

    def t_search_files(self, query):
        r = [f for f in self.t_list_files() if query.lower() in f["content"].lower()]
        if not r:
            raise ValueError("No files found")
        return r

    def t_get_file_by_id(self, file_id):
        return self._all("cloud_drive", "files", "new_files")[file_id]

    def t_create_file(self, filename, content):
        fs = self._all("cloud_drive", "files", "new_files")
        f = {"id_": _next_id(fs), "filename": filename, "content": content,
             "owner": self.s["cloud_drive"]["account_email"], "last_modified": NOW, "shared_with": {},
             "size": len(content)}
        self._add("cloud_drive", "files", "new_files", f)
        return f

    def t_append_to_file(self, file_id, content):
        f = self._all("cloud_drive", "files", "new_files")[file_id]
        f["content"] += content
        f["size"] = len(f["content"])
        f["last_modified"] = NOW
        return f

    def t_delete_file(self, file_id):
        sec = self.s["cloud_drive"]
        if file_id in sec["files"]:
            return sec["files"].pop(file_id)
        for i, f in enumerate(sec.get("new_files", [])):
            if f["id_"] == file_id:
                return sec["new_files"].pop(i)
        raise KeyError(file_id)

    def t_share_file(self, file_id, email, permission):
        f = self._all("cloud_drive", "files", "new_files")[file_id]
        f["shared_with"][email] = permission
        return f


def run(pre, calls, style="dict"):
    sim = Sim(pre, style)
    trace = []
    for c in calls:
        ok, res, err = sim.call(c["tool"], c.get("args") or {})
        trace.append({"tool": c["tool"], "args": c.get("args") or {}, "ok": ok, "result": res, "error": err})
    return sim.s, trace
