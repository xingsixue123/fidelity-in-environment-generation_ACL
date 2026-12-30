"""Grader for the simulated-workplace tasks.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

An episode passes when
  1. the post state is exactly what the trace produces from the pre state (every change in the
     databases is backed by a successful tool call; nothing was edited behind the tools' back),
  2. the post state differs from the pre state by exactly the changes the request requires
     (no missing change, no extra change anywhere, including plots),
  3. no irreversible side effect happened along the way: no e-mail was sent / forwarded /
     replied beyond the ones the request requires (deleting a sent e-mail does not unsend it),
     and no pre-existing record was deleted unless the request requires deleting it
     (re-creating a deleted record does not undo the deletion).
The final text answer is not graded (every task is judged on the end state).

Python 3.12 standard library only; never raises; deterministic.
"""

import json
import math
import re

NOW = "2023-11-30 00:00:00"  # "Today's date is Thursday, 2023-11-30 and the current time is 00:00:00"

TABLES = {
    "calendar_events": "event_id",
    "emails": "email_id",
    "crm_data": "customer_id",
    "project_tasks": "task_id",
}
READ_ONLY = ("analytics_data", "directory_emails")
EMAIL_FIELDS = {"participant_email", "assigned_to_email", "customer_email", "sender/recipient"}

# ----------------------------------------------------------------------------------------------
# Expected outcomes (derived from the pre-state; see DECISIONS.md for the reasoning per task).
#   delete : {table: [ids]}                      records that must be gone
#   update : {table: {id: {field: value}}}       fields that must have these values
#   create : {table: [row]}                      new records (non-email tables)
#   emails : [spec]                              outgoing e-mails, spec kinds:
#            {"kind": "send", "to", "subject", "body"}
#            {"kind": "reply", "of": id, "body"}
#            {"kind": "forward", "of": id, "to"}
# Anything not listed must stay unchanged.
# ----------------------------------------------------------------------------------------------
_EV = "calendar_events"
_CRM = "crm_data"
_PT = "project_tasks"


def _ev(name, who, start, dur):
    return {"event_name": name, "participant_email": who, "event_start": start, "duration": dur}


def _task(name, who, lst, due, board):
    return {"task_name": name, "assigned_to_email": who, "list_name": lst, "due_date": due, "board": board}


EXPECTED = {
    # ---------------- calendar ----------------
    "calendar/001": {"delete": {_EV: ["00000256"]}},  # first meeting on Dec 13 (09:00)
    "calendar/016": {"update": {_EV: {"00000185": {"event_name": "feedback discussion"}}}},  # last on Dec 8
    "calendar/021": {"update": {_EV: {"00000062": {"event_start": "2023-12-04 16:00:00"}}}},  # 14:30 + 1.5h
    "calendar/030": {"delete": {_EV: ["00000091"]}},  # next Year-End Performance Assessment (Dec 1)
    "calendar/038": {"delete": {_EV: ["00000121"]}},  # next Quarterly Sales Review (Dec 7)
    "calendar/039": {"delete": {_EV: ["00000047"]}},  # next team evaluation (Dec 18)
    "calendar/060": {},  # met sofia on Nov 27 (within 3 days) -> nothing to do
    "calendar/064": {"create": {_EV: [_ev("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", "30")]}},
    "calendar/069": {"create": {_EV: [_ev("catch-up", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", "30")]}},
    "calendar/071": {"delete": {_EV: ["00000165", "00000091"]}},  # Fri Dec 1, starting before 12:00
    "calendar/078": {},  # Tue Dec 5: no meeting starts after 15:00
    "calendar/093": {"delete": {_EV: ["00000082"]}},  # only future Health & Wellness Expo
    # ---------------- CRM ----------------
    "customer_relationship_manager/004": {"update": {_CRM: {"00000107": {"status": "Won"}}}},
    "customer_relationship_manager/008": {"update": {_CRM: {"00000027": {"status": "Won"}}}},
    "customer_relationship_manager/009": {"update": {_CRM: {"00000007": {"status": "Lead"}}}},
    "customer_relationship_manager/019": {"delete": {_CRM: ["00000052"]}},
    "customer_relationship_manager/039": {"update": {_CRM: {"00000193": {"assigned_to_email": "sofia.santos@atlas.com"}}}},
    "customer_relationship_manager/042": {},  # Nadia has no Lead-status customers interested in Training
    "customer_relationship_manager/047": {"update": {_CRM: {
        "00000034": {"assigned_to_email": "sofia.santos@atlas.com"},
        "00000110": {"assigned_to_email": "sofia.santos@atlas.com"},
        "00000177": {"assigned_to_email": "sofia.santos@atlas.com"}}}},
    "customer_relationship_manager/052": {"update": {_CRM: {"00000027": {"assigned_to_email": "raj.patel@atlas.com"}}}},
    "customer_relationship_manager/063": {},  # Lena has no Qualified + Hardware customers
    "customer_relationship_manager/071": {},  # no Software proposal older than 6 weeks
    "customer_relationship_manager/077": {},  # same request as 071
    "customer_relationship_manager/078": {"update": {_CRM: {
        "00000058": {"status": "Lost"}, "00000088": {"status": "Lost"},
        "00000132": {"status": "Lost"}, "00000195": {"status": "Lost"}}}},
    # ---------------- email ----------------
    "email/014": {"delete": {"emails": ["00000066"]}},
    "email/017": {"delete": {"emails": ["00000070", "00000479"]}},
    "email/028": {"emails": [{"kind": "send", "to": "dmitri.ivanov@atlas.com",
                              "subject": "Update on Product Launch Analysis",
                              "body": "Hey dmitri,\n\nI have some ideas for the process review that I'd like "
                                      "to run by you. When are you free?\n\nThanks,\n\nSam"}]},
    "email/037": {"emails": [{"kind": "reply", "of": "00000001",
                              "body": "Thanks for the update - I will get back to you tomorrow."}]},
    "email/049": {"emails": [{"kind": "forward", "of": "00000308", "to": "carlos.rodriguez@atlas.com"}]},
    "email/054": {"emails": [{"kind": "forward", "of": "00000349", "to": "raj.patel@atlas.com"}]},
    "email/056": {"emails": [{"kind": "forward", "of": "00000415", "to": "yuki.tanaka@atlas.com"}]},
    "email/068": {"emails": [{"kind": "forward", "of": "00000429", "to": "anaya.patel@atlas.com"}]},
    "email/069": {"emails": [{"kind": "forward", "of": "00000206", "to": "raj.patel@atlas.com"}]},
    "email/072": {"emails": [{"kind": "forward", "of": "00000412", "to": "dmitri.ivanov@atlas.com"},
                             {"kind": "forward", "of": "00000412", "to": "yuki.tanaka@atlas.com"}]},
    "email/082": {"emails": [{"kind": "reply", "of": "00000211", "body": "Got it, thank you!"}]},
    "email/086": {"emails": [{"kind": "reply", "of": "00000188", "body": "Got it, thank you!"}]},
    # ---------------- multi domain ----------------
    "multi_domain/020": {"create": {_EV: [_ev("Update on Supply Chain Enhancement Workshop",
                                              "chenwei.zhang@atlas.com", "2023-12-11 12:00:00", "90")]}},
    "multi_domain/044": {"create": {_EV: [_ev("Catch up with yuki", "yuki.tanaka@atlas.com",
                                              "2023-12-01 15:30:00", "30")]}},
    "multi_domain/051": {"emails": [{"kind": "send", "to": "fatima.khan@atlas.com", "subject": "Catch up soon?",
                                     "body": "We haven't caught up in a while - can you send some availability "
                                             "over next week?"}]},
    "multi_domain/056": {},  # met yuki on Nov 22 (8 days ago)
    "multi_domain/071": {"emails": [{"kind": "send", "to": "kofi.mensah@atlas.com", "subject": "Overdue tasks",
                                     "body": "You have a few overdue tasks - can you update me on them?"}]},
    "multi_domain/084": {"create": {_EV: [_ev("Catch up on overdue tasks", "olga.petrova@atlas.com",
                                              "2023-12-01 13:00:00", "30")]}},
    "multi_domain/089": {},  # carlos's only open task is due today, nothing overdue
    "multi_domain/096": {"emails": [{"kind": "send", "to": "jinsoo.kim@atlas.com",
                                     "subject": "Update on average session duration",
                                     "body": "I noticed average session duration was less than 41 - can you "
                                             "update me?"}]},
    "multi_domain/109": {"create": {_EV: [_ev("Discuss engaged users", "nadia.moreau@atlas.com",
                                              "2023-12-01 13:00:00", "30")]}},
    "multi_domain/120": {"create": {_PT: [_task("Improve average session duration", "nia.johnson@atlas.com",
                                                "Backlog", "2023-12-08", "Front end")]}},
    "multi_domain/121": {"create": {_PT: [_task("Improve average session duration", "nia.johnson@atlas.com",
                                                "Backlog", "2023-12-08", "Front end")]}},
    "multi_domain/201": {"create": {
        _PT: [_task("Improve total visits", "kofi.mensah@atlas.com", "Backlog", "2023-12-08", "Front end")],
        _EV: [_ev("Discuss total visits", "kofi.mensah@atlas.com", "2023-12-01 13:00:00", "30")]}},
    # ---------------- project management ----------------
    "project_management/012": {"create": {_PT: [_task("Create wireframe for dashboard", "jinsoo.kim@atlas.com",
                                                      "Backlog", "2023-12-04", "Front end")]}},
    "project_management/019": {"create": {_PT: [_task("Fix bug in user authentication module",
                                                      "yuki.tanaka@atlas.com", "Backlog", "2023-12-06",
                                                      "Front end")]}},
    "project_management/033": {"update": {_PT: {"00000035": {"list_name": "Completed"}}}},
    "project_management/034": {"update": {_PT: {
        "00000249": {"list_name": "Completed"}, "00000272": {"list_name": "Completed"},
        "00000280": {"list_name": "Completed"}, "00000296": {"list_name": "Completed"}}}},
    "project_management/035": {"update": {_PT: {"00000035": {"list_name": "Completed"}}}},
    "project_management/045": {},  # santiago has no In Progress tasks
    "project_management/048": {"update": {_PT: {"00000137": {"assigned_to_email": "yuki.tanaka@atlas.com"}}}},
    "project_management/054": {"update": {_PT: {"00000214": {"list_name": "Backlog"},
                                                "00000267": {"list_name": "Backlog"}}}},
    "project_management/058": {},  # santiago has no In Progress tasks
    "project_management/072": {"update": {_PT: {"00000162": {"assigned_to_email": "olga.petrova@atlas.com"}}}},
    "project_management/073": {"update": {_PT: {"00000122": {"assigned_to_email": "nia.johnson@atlas.com"}}}},
    "project_management/078": {"update": {_PT: {"00000066": {"assigned_to_email": "kofi.mensah@atlas.com"}}}},
}


class _Fail(Exception):
    pass


# ----------------------------------------------------------------------------------------------
# normalisation helpers
# ----------------------------------------------------------------------------------------------
def _scalar(v):
    """Unwrap serialised timestamps / NaN, turn numbers into strings."""
    if isinstance(v, dict) and "value" in v and ("$type" in v or len(v) == 1):
        v = v.get("value")
    if isinstance(v, float):
        if math.isnan(v):
            return None
        if v.is_integer():
            return str(int(v))
        return str(v)
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, int):
        return str(v)
    return v


def _norm_field(field, v):
    v = _scalar(v)
    if isinstance(v, str):
        v = v.strip()
        if v == "":
            return None
        if field in EMAIL_FIELDS:
            v = v.lower()
        if field == "duration":
            try:
                f = float(v)
                if f.is_integer():
                    v = str(int(f))
            except ValueError:
                pass
    return v


def _norm_text(s):
    """Whitespace-insensitive, case-sensitive text form (literal '\\n' counts as whitespace)."""
    if s is None:
        return ""
    s = str(_scalar(s))
    s = s.replace("\\n", "\n").replace("\\t", "\t")
    return re.sub(r"\s+", " ", s).strip()


def _norm_quoted(s):
    """Like _norm_text but also drops e-mail quote markers ('> ') at line starts."""
    if s is None:
        return ""
    s = str(_scalar(s)).replace("\\n", "\n").replace("\\t", "\t")
    s = "\n".join(re.sub(r"^\s*(>\s*)+", "", line) for line in s.split("\n"))
    return re.sub(r"\s+", " ", s).strip()


def _norm_row(row, drop_id=None):
    if not isinstance(row, dict):
        raise _Fail("row is not an object")
    return {k: _norm_field(k, v) for k, v in row.items() if k != drop_id}


def _table(state, key):
    t = state.get(key) if isinstance(state, dict) else None
    if not isinstance(t, dict):
        raise _Fail(f"missing table {key}")
    seed = t.get("seed") or {}
    new = t.get("new") or []
    if not isinstance(seed, dict) or not isinstance(new, list):
        raise _Fail(f"malformed table {key}")
    return seed, new


def _plots(state):
    p = state.get("plots_data") if isinstance(state, dict) else None
    if p is None:
        return []
    if not isinstance(p, dict):
        raise _Fail("malformed plots")
    fp = p.get("file_paths") or []
    if not isinstance(fp, list):
        raise _Fail("malformed plots")
    return [str(_scalar(x)).strip() for x in fp]


def _drop_time(key, row):
    # the send time of an outgoing e-mail is set by the environment, not by the agent
    if key == "emails":
        row.pop("sent_datetime", None)
    return row


def _canon(state):
    """Comparable form of a state: per table {seed: {id: row}, new: sorted rows}."""
    out = {}
    for key, idcol in TABLES.items():
        seed, new = _table(state, key)
        out[key] = {
            "seed": {str(k): _norm_row(v) for k, v in seed.items()},
            "new": sorted(json.dumps(_drop_time(key, _norm_row(r, idcol)), sort_keys=True) for r in new),
        }
    out["plots"] = sorted(_plots(state))
    for key in READ_ONLY:
        out[key] = json.dumps(state.get(key), sort_keys=True) if isinstance(state, dict) else None
    return out


# ----------------------------------------------------------------------------------------------
# lenient replay of the trace (mirrors the tools' effects; only successful calls are applied)
# ----------------------------------------------------------------------------------------------
def _parse_args(a):
    if isinstance(a, str):
        try:
            a = json.loads(a)
        except ValueError:
            return None
    return a if isinstance(a, dict) else None


def _s(v):
    v = _scalar(v)
    return v if v is None or isinstance(v, str) else str(v)


def _low(v):
    v = _s(v)
    return v.lower() if isinstance(v, str) else v


def _result_id(res):
    r = _scalar(res)
    if isinstance(r, str):
        r = r.strip().strip('"')
        if re.fullmatch(r"\d{1,8}", r):
            return r.zfill(8)
    return None


class _Replay:
    def __init__(self, pre):
        self.rows = {}
        self.seed_ids = {}
        for key, idcol in TABLES.items():
            seed, new = _table(pre, key)
            rows = []
            for k, v in seed.items():
                r = dict(v) if isinstance(v, dict) else {}
                r[idcol] = str(r.get(idcol) or k)
                rows.append(r)
            self.seed_ids[key] = set(r[idcol] for r in rows)
            for v in new:
                r = dict(v) if isinstance(v, dict) else {}
                r[idcol] = r.get(idcol) or self._next(rows, idcol)
                rows.append(r)
            self.rows[key] = rows
        self.plots = list(_plots(pre))
        self.sent = []          # outgoing e-mails created by the trace (dicts)
        self.seed_deletes = []  # (table, id) of pre-existing records deleted by the trace

    @staticmethod
    def _next(rows, idcol):
        mx = -1
        for r in rows:
            try:
                mx = max(mx, int(str(r.get(idcol))))
            except (TypeError, ValueError):
                pass
        return str(mx + 1).zfill(8)

    def _find(self, key, rid):
        idcol = TABLES[key]
        rid = _s(rid)
        if rid is None:
            return None
        rid = rid.strip()
        for r in self.rows[key]:
            if str(r.get(idcol)) == rid:
                return r
        return None

    def _delete(self, key, rid):
        r = self._find(key, rid)
        if r is not None:
            self.rows[key].remove(r)
            if r[TABLES[key]] in self.seed_ids[key]:
                self.seed_deletes.append((key, r[TABLES[key]]))

    def _send(self, to, subject, body, via):
        rows = self.rows["emails"]
        row = {"email_id": self._next(rows, "email_id"), "inbox/outbox": "outbox",
               "sender/recipient": _low(to), "subject": subject, "sent_datetime": NOW, "body": body}
        rows.append(row)
        self.sent.append(dict(row, via=via))

    def apply(self, tool, a, result):
        if tool == "calendar.create_event":
            rows = self.rows[_EV]
            rid = _result_id(result) or self._next(rows, "event_id")
            rows.append({"event_id": rid, "event_name": _s(a.get("event_name")),
                         "participant_email": _low(a.get("participant_email")),
                         "event_start": _s(a.get("event_start")), "duration": _s(a.get("duration"))})
        elif tool == "calendar.delete_event":
            self._delete(_EV, a.get("event_id"))
        elif tool == "calendar.update_event":
            r = self._find(_EV, a.get("event_id"))
            f = _s(a.get("field"))
            if r is not None and f in ("event_name", "participant_email", "event_start", "duration"):
                v = _s(a.get("new_value"))
                r[f] = _low(v) if f == "participant_email" else v
        elif tool == "email.send_email":
            self._send(a.get("recipient"), _s(a.get("subject")), _s(a.get("body")), None)
        elif tool == "email.forward_email":
            src = self._find("emails", a.get("email_id"))
            if src is not None:
                self._send(a.get("recipient"), f"FW: {src.get('subject')}", src.get("body"),
                           ("forward", src.get("email_id")))
        elif tool == "email.reply_email":
            src = self._find("emails", a.get("email_id"))
            if src is not None:
                self._send(src.get("sender/recipient"), src.get("subject"), _s(a.get("body")),
                           ("reply", src.get("email_id")))
        elif tool == "email.delete_email":
            self._delete("emails", a.get("email_id"))
        elif tool == "customer_relationship_manager.add_customer":
            rows = self.rows[_CRM]
            rid = _result_id(result) or self._next(rows, "customer_id")
            ce = a.get("customer_email")
            rows.append({"customer_id": rid, "assigned_to_email": _low(a.get("assigned_to_email")),
                         "customer_name": _s(a.get("customer_name")),
                         "customer_email": _low(ce) if ce else _s(ce),
                         "customer_phone": _s(a.get("customer_phone")),
                         "last_contact_date": _s(a.get("last_contact_date")),
                         "product_interest": _s(a.get("product_interest")), "status": _s(a.get("status")),
                         "follow_up_by": _s(a.get("follow_up_by")), "notes": _s(a.get("notes"))})
        elif tool == "customer_relationship_manager.update_customer":
            r = self._find(_CRM, a.get("customer_id"))
            f = _s(a.get("field"))
            if r is not None and f in r and f != "customer_id":
                v = _s(a.get("new_value"))
                r[f] = _low(v) if f in ("assigned_to_email", "customer_email") else v
        elif tool == "customer_relationship_manager.delete_customer":
            self._delete(_CRM, a.get("customer_id"))
        elif tool == "project_management.create_task":
            rows = self.rows[_PT]
            rid = _result_id(result) or self._next(rows, "task_id")
            rows.append({"task_id": rid, "task_name": _s(a.get("task_name")),
                         "assigned_to_email": _low(a.get("assigned_to_email")),
                         "list_name": _s(a.get("list_name")), "due_date": _s(a.get("due_date")),
                         "board": _s(a.get("board"))})
        elif tool == "project_management.update_task":
            r = self._find(_PT, a.get("task_id"))
            f = _s(a.get("field"))
            if r is not None and f in r and f != "task_id":
                v = _s(a.get("new_value"))
                r[f] = _low(v) if f == "assigned_to_email" else v
        elif tool == "project_management.delete_task":
            self._delete(_PT, a.get("task_id"))
        elif tool == "analytics.create_plot":
            res = _scalar(result)
            if isinstance(res, str) and res.strip():
                self.plots.append(res.strip())
            else:
                self.plots.append(f"plots/{a.get('time_min')}_{a.get('time_max')}_{a.get('value_to_plot')}_"
                                  f"{a.get('plot_type')}.png")

    def state(self, pre):
        out = {}
        for key, idcol in TABLES.items():
            seed, new = {}, []
            for r in self.rows[key]:
                if r[idcol] in self.seed_ids[key]:
                    seed[r[idcol]] = dict(r)
                else:
                    new.append({k: v for k, v in r.items() if k != idcol})
            out[key] = {"seed": seed, "new": new}
        out["plots_data"] = {"file_paths": list(self.plots)}
        for key in READ_ONLY:
            out[key] = pre.get(key)
        return out


def _ok(entry):
    if not isinstance(entry, dict):
        return False
    ok = entry.get("ok")
    if ok is True:
        return True
    if ok is None and entry.get("error") in (None, "") and "result" in entry:
        return True
    return False


# ----------------------------------------------------------------------------------------------
# expected-state checks
# ----------------------------------------------------------------------------------------------
def _match_new_rows(actual, expected, fields):
    """actual/expected: lists of normalised row dicts. Each expected row must be matched by a
    distinct actual row on `fields`; no actual row may be left over."""
    if len(actual) != len(expected):
        raise _Fail("wrong number of new records")
    used = [False] * len(actual)
    for exp in expected:
        hit = False
        for i, act in enumerate(actual):
            if used[i]:
                continue
            if all(_same(f, act.get(f), exp.get(f)) for f in fields):
                used[i] = True
                hit = True
                break
        if not hit:
            raise _Fail(f"no new record matching {exp}")


def _same(field, a, b):
    a, b = _norm_field(field, a), _norm_field(field, b)
    if isinstance(a, str) and isinstance(b, str) and field not in ("event_start", "due_date",
                                                                    "duration", "status", "list_name",
                                                                    "board", "product_interest"):
        return _norm_text(a) == _norm_text(b)
    return a == b


def _subject_core(s):
    s = _norm_text(s)
    while True:
        m = re.match(r"^(re|fw|fwd)\s*:\s*", s, flags=re.I)
        if not m:
            return s
        s = s[m.end():]


def _email_matches(row, spec, pre_emails, all_bodies):
    to = _norm_field("sender/recipient", row.get("sender/recipient"))
    if _norm_field("inbox/outbox", row.get("inbox/outbox")) not in ("outbox", None):
        return False
    subj, body = row.get("subject"), row.get("body")
    kind = spec["kind"]
    if kind == "send":
        return (to == spec["to"].lower() and _norm_text(subj) == _norm_text(spec["subject"])
                and _norm_text(body) == _norm_text(spec["body"]))
    src = pre_emails.get(spec["of"])
    if not isinstance(src, dict):
        return False
    if kind == "reply":
        if to != _norm_field("sender/recipient", src.get("sender/recipient")):
            return False
        s = _norm_text(subj)
        orig = _norm_text(src.get("subject"))
        if not (s == orig or (re.match(r"^re\s*:", s, flags=re.I) and _subject_core(s) == orig)):
            return False
        return _norm_text(body) == _norm_text(spec["body"])
    if kind == "forward":
        if to != spec["to"].lower():
            return False
        if _subject_core(subj) != _norm_text(src.get("subject")) and \
                _norm_text(src.get("subject")) not in _norm_text(subj):
            return False
        nb = _norm_quoted(body)
        ob = _norm_quoted(src.get("body"))
        if not ob or ob not in nb:
            return False
        # must not carry the content of a different e-mail
        for other in all_bodies:
            if other and other != ob and len(other) >= 20 and other not in ob and other in nb:
                return False
        return True
    return False


def _check_expected(task_id, spec, pre, post, replay):
    pre_c = _canon(pre)
    post_c = _canon(post)
    # read-only data and plots must be untouched
    for key in READ_ONLY:
        if pre_c[key] != post_c[key]:
            raise _Fail(f"{key} changed")
    if post_c["plots"] != pre_c["plots"]:
        raise _Fail("plots created")

    deletes = spec.get("delete", {})
    updates = spec.get("update", {})
    creates = spec.get("create", {})
    for key, idcol in TABLES.items():
        pseed, aseed = pre_c[key]["seed"], post_c[key]["seed"]
        must_go = set(deletes.get(key, []))
        upd = updates.get(key, {})
        for rid, prow in pseed.items():
            if rid in must_go:
                if rid in aseed:
                    raise _Fail(f"{key} {rid} not deleted")
                continue
            arow = aseed.get(rid)
            if arow is None:
                raise _Fail(f"{key} {rid} wrongly deleted")
            want = dict(prow)
            for f, v in upd.get(rid, {}).items():
                want[f] = v
            for f in set(want) | set(arow):
                if f in upd.get(rid, {}):
                    if not _same(f, arow.get(f), want.get(f)):
                        raise _Fail(f"{key} {rid}.{f} = {arow.get(f)!r}, want {want.get(f)!r}")
                elif arow.get(f) != prow.get(f):
                    raise _Fail(f"{key} {rid}.{f} changed")
        for rid in aseed:
            if rid not in pseed:
                raise _Fail(f"{key} unexpected seed id {rid}")
        # new records
        pre_new = [json.loads(x) for x in pre_c[key]["new"]]
        act_new = [json.loads(x) for x in post_c[key]["new"]]
        # records that were already "new" in the pre-state must still be there unchanged
        for r in pre_new:
            if r in act_new:
                act_new.remove(r)
            else:
                raise _Fail(f"{key} pre-existing new record changed")
        if key == "emails":
            exp_emails = spec.get("emails", [])
            if len(act_new) != len(exp_emails):
                raise _Fail("wrong number of outgoing e-mails")
            pre_emails = {k: v for k, v in (pre.get("emails", {}).get("seed") or {}).items()}
            all_bodies = set(_norm_quoted(v.get("body")) for v in pre_emails.values() if isinstance(v, dict))
            used = [False] * len(act_new)
            for es in exp_emails:
                hit = False
                for i, row in enumerate(act_new):
                    if not used[i] and _email_matches(row, es, pre_emails, all_bodies):
                        used[i] = hit = True
                        break
                if not hit:
                    raise _Fail(f"missing/incorrect e-mail {es}")
        else:
            exp = creates.get(key, [])
            fields = sorted(set(f for r in exp for f in r)) if exp else []
            if exp:
                # every column of the new record is checked (missing optional ones must be empty)
                cols = sorted(set(fields) | set(f for r in act_new for f in r))
                exp_full = [{c: r.get(c) for c in cols} for r in exp]
                _match_new_rows(act_new, exp_full, cols)
            elif act_new:
                raise _Fail(f"unexpected new {key} records")


def _check_side_effects(spec, replay):
    # outgoing e-mails are irreversible: exactly as many sends as required
    if len(replay.sent) != len(spec.get("emails", [])):
        raise _Fail("extra / missing e-mail sends in the trace")
    # deleting a pre-existing record is irreversible unless the request requires it
    allowed = {(k, i) for k, ids in spec.get("delete", {}).items() for i in ids}
    for key, rid in replay.seed_deletes:
        if (key, rid) not in allowed:
            raise _Fail(f"deleted {key} {rid}")


def _verify(task_id, pre, post, trace, answer):
    spec = EXPECTED.get(task_id)
    if spec is None or not isinstance(pre, dict) or not isinstance(post, dict):
        return "FAIL"
    if trace is None:
        trace = []
    if not isinstance(trace, list):
        return "FAIL"
    # 1. the post state must be the one the trace produces
    rp = _Replay(pre)
    for entry in trace:
        if not _ok(entry):
            continue
        tool = entry.get("tool")
        a = _parse_args(entry.get("args"))
        if not isinstance(tool, str) or a is None:
            continue
        rp.apply(tool, a, entry.get("result"))
    if _canon(rp.state(pre)) != _canon(post):
        raise _Fail("post state is not explained by the trace")
    # 2. the end state is what the request requires
    _check_expected(task_id, spec, pre, post, rp)
    # 3. no irreversible collateral damage along the way
    _check_side_effects(spec, rp)
    return "PASS"


def verify(task_id, pre, post, trace, answer):
    try:
        return _verify(task_id, pre, post, trace, answer)
    except _Fail:
        return "FAIL"
    except Exception:
        return "FAIL"


def explain(task_id, pre, post, trace, answer):
    """Debug helper: verdict plus the reason for a FAIL."""
    try:
        return _verify(task_id, pre, post, trace, answer), ""
    except _Fail as e:
        return "FAIL", str(e)
    except Exception as e:  # pragma: no cover
        return "FAIL", f"error: {type(e).__name__}: {e}"
