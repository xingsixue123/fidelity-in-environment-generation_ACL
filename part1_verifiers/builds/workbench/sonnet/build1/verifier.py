"""Verifier for the workplace tool-use evaluation (60 user-request tasks).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Approach
--------
* For every task the expected outcome is *computed from the pre-state* (the
  task text only names people / dates / filters, the matching rows come from
  the data).  The expected outcome is a set of row-level changes
  (deleted / modified fields / created rows) per table plus a list of e-mails
  that must have been sent.
* The post-state is diffed against the pre-state.  The diff must equal the
  expected change set exactly: missing changes AND collateral changes FAIL.
* Sent e-mails are judged from successful trace entries (send / forward /
  reply); the final answer text is not graded.
* Analytics data is not part of the state (only a hash), so conditions on
  analytics are evaluated from the analytics results the agent received in
  the trace.  If the trace does not contain enough evidence the episode FAILs.
* Never raises; any internal problem -> "FAIL".
See DECISIONS.md for every interpretation choice.
"""

import ast
import json
import re
from datetime import datetime, timedelta

NOW = datetime(2023, 11, 30, 0, 0, 0)  # "current date and time" given to the agent
TODAY_S = "2023-11-30"

_ID_COL = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}

_ANY = object()

_ENUM_FIELDS = {"status", "list_name", "board", "product_interest"}
_EMAIL_FIELDS = {"assigned_to_email", "participant_email", "customer_email"}
_DATE_FIELDS = {"due_date", "follow_up_by", "last_contact_date"}

_SEND_TOOLS = ("email.send_email", "email.forward_email", "email.reply_email")

_READ_CAL = ("calendar.search_events", "calendar.get_event_information_by_id")
_READ_CRM = ("customer_relationship_manager.search_customers",)
_READ_TASK = ("project_management.search_tasks", "project_management.get_task_information_by_id")
_READ_MAIL = ("email.search_emails", "email.get_email_information_by_id")

_ERR_WORDS = ("not found", "error", "invalid", "not provided", "no such", "unknown",
              "does not exist", "could not", "cannot", "unable", "failed", "missing")


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------
def _sv(v):
    """Normalise a cell value to str / None."""
    if v is None:
        return None
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, float) and v == v and v == int(v):
        return str(int(v))
    return str(v)


def _nid(x):
    s = str(x).strip()
    if s.isdigit():
        return s.lstrip("0") or "0"
    return s


def _pdt(x):
    if isinstance(x, datetime):
        return x
    if x is None:
        return None
    s = str(x).strip().replace("T", " ")
    for fmt, n in (("%Y-%m-%d %H:%M:%S", 19), ("%Y-%m-%d %H:%M", 16), ("%Y-%m-%d", 10)):
        try:
            return datetime.strptime(s[:n], fmt)
        except Exception:
            continue
    return None


_DASHES = dict.fromkeys(map(ord, "‐‑‒–—−"), "-")
_QUOTES = {ord("‘"): "'", ord("’"): "'", ord("“"): '"', ord("”"): '"'}


def _nt(s):
    """Normalised text: casefold, unify dashes/quotes, literal \\n -> space, collapse whitespace."""
    if s is None:
        return ""
    s = str(s).translate(_DASHES).translate(_QUOTES)
    s = s.replace("\\r\\n", " ").replace("\\n", " ").replace("\\t", " ")
    s = re.sub(r"\s+", " ", s).strip().casefold()
    return s


def _alnum(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def _parse_obj(x):
    if isinstance(x, (dict, list)):
        return x
    if isinstance(x, str):
        t = x.strip()
        if not t:
            return None
        try:
            return json.loads(t)
        except Exception:
            pass
        try:
            return ast.literal_eval(t)
        except Exception:
            return None
    return None


def _args(entry):
    a = entry.get("args")
    if isinstance(a, str):
        a = _parse_obj(a)
    return a if isinstance(a, dict) else {}


def _succ(entry, strict=True):
    """Tool call succeeded.  strict=True also rejects error-looking result strings (writes / sends)."""
    if not isinstance(entry, dict) or entry.get("ok") is not True:
        return False
    r = entry.get("result")
    if strict and isinstance(r, str):
        low = r.lower()
        if len(low) < 200 and any(w in low for w in _ERR_WORDS):
            return False
    return True


# --------------------------------------------------------------------------
# state access
# --------------------------------------------------------------------------
def _extract(state, key):
    idcol = _ID_COL[key]
    t = state[key]
    cols = t.get("columns") or []
    rows = {}

    def add(r, k=None):
        if isinstance(r, (list, tuple)):
            r = dict(zip(cols, r))
        if not isinstance(r, dict):
            return
        r = {str(kk): _sv(vv) for kk, vv in r.items()}
        rid = r.get(idcol)
        if rid is None:
            rid = k if k is not None else "auto%d" % len(rows)
        rid = str(rid)
        if r.get("_deleted") in ("True", "true", "1"):
            rows.pop(rid, None)
            return
        r[idcol] = rid
        rows[rid] = r

    for part in ("seed", "new"):
        p = t.get(part)
        if isinstance(p, dict):
            for k, v in p.items():
                add(v, k)
        elif isinstance(p, list):
            for v in p:
                add(v)
    for dk in ("deleted", "deleted_ids", "removed"):
        d = t.get(dk)
        if isinstance(d, (list, tuple, set)):
            for x in d:
                if isinstance(x, dict):
                    x = x.get(idcol)
                if x is not None:
                    rows.pop(str(x), None)
        elif isinstance(d, dict):
            for x in d:
                rows.pop(str(x), None)
    return rows


def _tables(state):
    return {k: _extract(state, k) for k in _ID_COL}


def _diff(pre, post):
    deleted = set(pre) - set(post)
    created = {k: post[k] for k in set(post) - set(pre)}
    modified = {}
    for k in set(pre) & set(post):
        a, b = pre[k], post[k]
        if a != b:
            ch = {}
            for f in set(a) | set(b):
                if a.get(f) != b.get(f):
                    ch[f] = b.get(f)
            modified[k] = ch
    return deleted, created, modified


# --------------------------------------------------------------------------
# value matching
# --------------------------------------------------------------------------
def _field_ok(f, a, e):
    if e is _ANY:
        return True
    if isinstance(e, tuple) and e and e[0] == "in":
        return any(_field_ok(f, a, x) for x in e[1])
    if e is None or a is None:
        return e is None and a is None
    if f == "event_start":
        da, de = _pdt(a), _pdt(e)
        return da is not None and de is not None and da == de
    if f == "duration":
        try:
            return int(float(a)) == int(float(e))
        except Exception:
            return False
    if f in _ENUM_FIELDS:
        return _alnum(a) == _alnum(e)
    if f in _EMAIL_FIELDS:
        return str(a).strip().lower() == str(e).strip().lower()
    if f in _DATE_FIELDS:
        return str(a).strip()[:10] == str(e).strip()[:10]
    return _nt(a) == _nt(e)


def _row_match(row, spec):
    for f, e in spec.items():
        if not _field_ok(f, row.get(f), e):
            return False
    return True


def _match_all(rows, specs):
    """One-to-one matching of rows to specs (small sizes, backtracking)."""
    rows = list(rows)
    if len(rows) != len(specs):
        return False

    def rec(i, used):
        if i == len(specs):
            return True
        for j, r in enumerate(rows):
            if j in used:
                continue
            if _row_match(r, specs[i]):
                if rec(i + 1, used | {j}):
                    return True
        return False

    return rec(0, frozenset())


# --------------------------------------------------------------------------
# expectation containers
# --------------------------------------------------------------------------
def _E():
    return {"t": {}, "sends": [], "reads": None}


def _T(e, key):
    return e["t"].setdefault(key, {"delete": set(), "modify": {}, "create": []})


def _is_noop(e):
    if e["sends"]:
        return False
    for t in e["t"].values():
        if t["delete"] or t["modify"] or t["create"]:
            return False
    return True


# --------------------------------------------------------------------------
# domain helpers (computed from pre-state rows)
# --------------------------------------------------------------------------
def _start(r):
    return _pdt(r.get("event_start"))


def _dur(r):
    try:
        return int(float(r.get("duration")))
    except Exception:
        return 0


def _addr(P, first):
    """Resolve a first name to the e-mail address used in the data."""
    first = first.lower()
    pat = re.compile(r"^" + re.escape(first) + r"\.[a-z]+@[a-z.]+$")
    for tk, col in (("calendar_events", "participant_email"), ("project_tasks", "assigned_to_email"),
                    ("crm_data", "assigned_to_email"), ("emails", "sender/recipient")):
        for r in P[tk].values():
            v = (r.get(col) or "").strip().lower()
            if pat.match(v):
                return v
    raise KeyError(first)


def _free_slot(cal, day, minutes):
    """Earliest start on `day` within 09:00-18:00 with no overlap with any event."""
    d0 = day.replace(hour=0, minute=0, second=0, microsecond=0)
    lo, hi = d0 + timedelta(hours=9), d0 + timedelta(hours=18)
    evs = []
    for r in cal.values():
        s = _start(r)
        if s is not None:
            evs.append((s, s + timedelta(minutes=_dur(r))))
    cands = {lo}
    for _, e in evs:
        if lo <= e < hi:
            cands.add(e)
    for c in sorted(cands):
        end = c + timedelta(minutes=minutes)
        if end > hi:
            continue
        if all(not (s < end and c < e) for s, e in evs):
            return c
    return None


def _ev_spec(name, email, start, dur):
    return {"event_name": name if name is not None else _ANY, "participant_email": email,
            "event_start": start, "duration": str(dur)}


def _events_on(cal, day_s):
    return sorted((r for r in cal.values() if (r.get("event_start") or "").startswith(day_s)),
                  key=lambda r: (r["event_start"], r["event_id"]))


def _next_named(cal, name):
    c = [r for r in cal.values() if _nt(r.get("event_name")) == _nt(name) and _start(r) and _start(r) >= NOW]
    c.sort(key=lambda r: (r["event_start"], r["event_id"]))
    return c[0] if c else None


def _by_name(crm, name):
    return [r for r in crm.values() if _nt(r.get("customer_name")) == _nt(name)]


def _overdue(tsk, email):
    return [r for r in tsk.values()
            if (r.get("assigned_to_email") or "").lower() == email
            and _alnum(r.get("list_name")) != "completed"
            and (r.get("due_date") or "9999")[:10] < TODAY_S]


def _email_latest(ems, subject=None, sender=None):
    c = list(ems.values())
    if subject is not None:
        c = [r for r in c if _nt(subject) in _nt(r.get("subject"))]
    if sender is not None:
        c = [r for r in c if (r.get("sender/recipient") or "").lower() == sender]
    c.sort(key=lambda r: (r.get("sent_datetime") or "", r["email_id"]))
    return c[-1] if c else None


# --------------------------------------------------------------------------
# analytics evidence (state holds only a hash, so use the trace)
# --------------------------------------------------------------------------
_AN_TOOL = {
    "avg": "analytics.get_average_session_duration",
    "eng": "analytics.engaged_users_count",
    "vis": "analytics.total_visits_count",
}


_SERIES_RE = re.compile(r"""['"](\d{4}-\d{2}-\d{2})[^'"]*['"]\s*:\s*(-?\d+(?:\.\d+)?)""")


def _series(obj):
    out = {}

    def rec(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if isinstance(k, str) and re.match(r"^\d{4}-\d{2}-\d{2}", k):
                    try:
                        fv = float(v)
                        if fv == fv:
                            out[k[:10]] = fv
                    except Exception:
                        pass
                else:
                    rec(v)
        elif isinstance(o, list):
            for it in o:
                rec(it)

    rec(obj)
    return out


def _analytics_cond(trace, metric, cmp, thr, since_s):
    """True / False / None(not decidable from the trace)."""
    tool = _AN_TOOL[metric]
    since = since_s
    last_needed = (NOW - timedelta(days=1)).strftime("%Y-%m-%d")
    vals = {}
    ranges = []
    for e in trace:
        if not isinstance(e, dict) or e.get("tool") != tool or not _succ(e, strict=False):
            continue
        raw = e.get("result")
        res = _parse_obj(raw)
        ser = _series(res) if res is not None else {}
        if not ser and isinstance(raw, str):  # e.g. python repr containing nan
            ser = {m.group(1): float(m.group(2)) for m in _SERIES_RE.finditer(raw)}
        if res is None and not ser:
            continue
        a = _args(e)
        lo = str(a.get("time_min") or "0000-00-00")[:10]
        hi = str(a.get("time_max") or "9999-99-99")[:10]
        ranges.append((lo, hi))
        for d, v in ser.items():
            vals[d] = v
    if not ranges:
        return None
    for d, v in vals.items():
        if since <= d <= TODAY_S:
            if (cmp == "lt" and v < thr) or (cmp == "gt" and v > thr):
                return True
    # complete coverage of [since, yesterday] by the union of queried ranges?
    cur = datetime.strptime(since, "%Y-%m-%d")
    end = datetime.strptime(last_needed, "%Y-%m-%d")
    while cur <= end:
        ds = cur.strftime("%Y-%m-%d")
        if not any(lo <= ds <= hi for lo, hi in ranges):
            return None
        cur += timedelta(days=1)
    return False


# --------------------------------------------------------------------------
# per-task expectations
# --------------------------------------------------------------------------
_FRIDAYS = ("2023-12-08", "2023-12-01")  # "next Friday": accept both readings


def _expect(tid, P, trace):
    """Return (list_of_alternative_expectations) or None if not decidable."""
    cal, crm, ems, tsk = (P["calendar_events"], P["crm_data"], P["emails"], P["project_tasks"])
    e = _E()
    dom, num = tid.split("/")
    CAL, CRM, EM, TSK = "calendar_events", "crm_data", "emails", "project_tasks"

    # ------------------------------------------------------------ calendar
    if dom == "calendar":
        e["reads"] = _READ_CAL
        if num == "001":
            evs = _events_on(cal, "2023-12-13")
            _T(e, CAL)["delete"].add(evs[0]["event_id"])
        elif num == "016":
            evs = _events_on(cal, "2023-12-08")
            _T(e, CAL)["modify"][evs[-1]["event_id"]] = {"event_name": "feedback discussion"}
        elif num == "021":
            evs = [r for r in _events_on(cal, "2023-12-04") if "yuki" in r["participant_email"]]
            r = evs[0]
            ns = _start(r) + timedelta(minutes=90)
            e["reads"] = None
            alt1 = _E()
            _T(alt1, CAL)["modify"][r["event_id"]] = {"event_start": ns}
            alt2 = _E()
            _T(alt2, CAL)["delete"].add(r["event_id"])
            _T(alt2, CAL)["create"].append(_ev_spec(r["event_name"], r["participant_email"], ns, _dur(r)))
            return [alt1, alt2]
        elif num in ("030", "038", "039"):
            name = {"030": "Year-End Performance Assessment", "038": "Quarterly Sales Review",
                    "039": "team evaluation"}[num]
            r = _next_named(cal, name)
            if r:
                _T(e, CAL)["delete"].add(r["event_id"])
        elif num in ("060", "064", "069"):
            person, days, name = {"060": ("sofia", 3, None), "064": ("amir", 4, "catch-up"),
                                  "069": ("carlos", 7, "catch-up")}[num]
            em = _addr(P, person)
            lo = NOW - timedelta(days=days)
            met = any((r.get("participant_email") or "").lower() == em and _start(r) and lo <= _start(r) <= NOW
                      for r in cal.values())
            if not met:
                slot = _free_slot(cal, NOW + timedelta(days=1), 30)
                if slot is None:
                    return None
                _T(e, CAL)["create"].append(_ev_spec(name, em, slot, 30))
        elif num == "071":
            for r in _events_on(cal, "2023-12-01"):
                if _start(r) < datetime(2023, 12, 1, 12, 0, 0):
                    _T(e, CAL)["delete"].add(r["event_id"])
        elif num == "078":
            for r in _events_on(cal, "2023-12-05"):
                if _start(r) > datetime(2023, 12, 5, 15, 0, 0):
                    _T(e, CAL)["delete"].add(r["event_id"])
        elif num == "093":
            for r in cal.values():
                if _nt(r.get("event_name")) == _nt("Health & Wellness Expo") and _start(r) and _start(r) > NOW:
                    _T(e, CAL)["delete"].add(r["event_id"])
        else:
            return None
        return [e]

    # ----------------------------------------------------------------- crm
    if dom == "customer_relationship_manager":
        e["reads"] = _READ_CRM
        if num in ("004", "008", "009"):
            name, st = {"004": ("Quinn Harris", "Won"), "008": ("Jordan Jones", "Won"),
                        "009": ("Jamie Davis", "Lead")}[num]
            rs = _by_name(crm, name)
            if len(rs) != 1:
                return None
            _T(e, CRM)["modify"][rs[0]["customer_id"]] = {"status": st}
        elif num == "019":
            rs = _by_name(crm, "Jaden White")
            if len(rs) != 1:
                return None
            _T(e, CRM)["delete"].add(rs[0]["customer_id"])
        elif num == "039":
            rs = _by_name(crm, "Jamie Martin")
            if len(rs) != 1:
                return None
            _T(e, CRM)["modify"][rs[0]["customer_id"]] = {"assigned_to_email": _addr(P, "sofia")}
        elif num in ("042", "047"):
            frm, prod, to = {"042": ("nadia", "Training", "lena"), "047": ("lena", "Services", "sofia")}[num]
            fe, te = _addr(P, frm), _addr(P, to)
            for r in crm.values():
                if (r["assigned_to_email"] or "").lower() == fe and _alnum(r["status"]) == "lead" \
                        and _alnum(r["product_interest"]) == _alnum(prod):
                    _T(e, CRM)["modify"][r["customer_id"]] = {"assigned_to_email": te}
        elif num == "052":
            fe, te = _addr(P, "nadia"), _addr(P, "raj")
            for r in crm.values():
                if (r["assigned_to_email"] or "").lower() == fe and _alnum(r["product_interest"]) == "consulting" \
                        and _alnum(r["status"]) in ("qualified", "proposal"):
                    _T(e, CRM)["modify"][r["customer_id"]] = {"assigned_to_email": te}
        elif num == "063":
            fe = _addr(P, "lena")
            for r in crm.values():
                if (r["assigned_to_email"] or "").lower() == fe and _alnum(r["status"]) == "qualified" \
                        and _alnum(r["product_interest"]) == "hardware":
                    _T(e, CRM)["delete"].add(r["customer_id"])
        elif num in ("071", "077", "078"):
            prod, weeks = {"071": ("software", 6), "077": ("software", 6), "078": ("hardware", 5)}[num]
            cutoff = (NOW - timedelta(weeks=weeks)).strftime("%Y-%m-%d")
            for r in crm.values():
                lc = (r.get("last_contact_date") or "")[:10]
                if _alnum(r["status"]) == "proposal" and _alnum(r["product_interest"]) == prod \
                        and lc and lc < cutoff:
                    _T(e, CRM)["modify"][r["customer_id"]] = {"status": "Lost"}
        else:
            return None
        return [e]

    # --------------------------------------------------------------- email
    if dom == "email":
        e["reads"] = _READ_MAIL
        if num in ("014", "017"):
            who = _addr(P, "nia" if num == "014" else "nadia")
            lo = (NOW - timedelta(days=4)).strftime("%Y-%m-%d %H:%M:%S")
            for r in ems.values():
                if (r["sender/recipient"] or "").lower() == who and (r["sent_datetime"] or "") >= lo:
                    _T(e, EM)["delete"].add(r["email_id"])
        elif num == "028":
            e["sends"].append({"kind": "send", "to": _addr(P, "dmitri"),
                               "subject": "Update on Product Launch Analysis",
                               "body": "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by "
                                       "you. When are you free?\n\nThanks,\n\nSam"})
        elif num == "037":
            t = _email_latest(ems, "Update on IT Systems Update Briefing", _addr(P, "raj"))
            e["sends"].append({"kind": "reply", "id": t["email_id"], "to": t["sender/recipient"],
                               "body": "Thanks for the update - I will get back to you tomorrow."})
        elif num == "049":
            t = _email_latest(ems, "Update on introductory call", _addr(P, "nia"))
            e["sends"].append({"kind": "forward", "id": t["email_id"], "to": _addr(P, "carlos")})
        elif num in ("054", "056"):
            subj, to = {"054": ("Task Update on Add animation to form submission button", "raj"),
                        "056": ("Task Update on Design logo for blog", "yuki")}[num]
            t = _email_latest(ems, subj)
            e["sends"].append({"kind": "forward", "id": t["email_id"], "to": _addr(P, to)})
        elif num in ("068", "069"):
            frm, to = {"068": ("akira", "anaya"), "069": ("olga", "raj")}[num]
            t = _email_latest(ems, None, _addr(P, frm))
            e["sends"].append({"kind": "forward", "id": t["email_id"], "to": _addr(P, to)})
        elif num == "072":
            t = _email_latest(ems, "Update on IT Systems Update Briefing")
            for to in ("dmitri", "yuki"):
                e["sends"].append({"kind": "forward", "id": t["email_id"], "to": _addr(P, to)})
        elif num in ("082", "086"):
            t = _email_latest(ems, None, _addr(P, "chenwei" if num == "082" else "amir"))
            e["sends"].append({"kind": "reply", "id": t["email_id"], "to": t["sender/recipient"],
                               "body": "Got it, thank you!"})
        else:
            return None
        return [e]

    # --------------------------------------------------------- multi domain
    if dom == "multi_domain":
        if num == "020":
            cands = [r for r in ems.values() if (r["sent_datetime"] or "").startswith("2023-10-19")
                     and _nt("Update on Supply Chain Enhancement Workshop") in _nt(r["subject"])]
            if len(cands) != 1:
                return None
            _T(e, CAL)["create"].append(_ev_spec("Update on Supply Chain Enhancement Workshop",
                                                 cands[0]["sender/recipient"], datetime(2023, 12, 11, 12, 0, 0), 90))
            return [e]
        if num == "044":
            e["reads"] = _READ_MAIL
            y = _addr(P, "yuki")
            lo = (NOW - timedelta(days=2)).strftime("%Y-%m-%d %H:%M:%S")
            got = any((r["sender/recipient"] or "").lower() == y and (r["sent_datetime"] or "") >= lo
                      for r in ems.values())
            if not got:
                _T(e, CAL)["create"].append(_ev_spec("Catch up with yuki", y, datetime(2023, 12, 1, 15, 30, 0), 30))
            return [e]
        if num in ("051", "056"):
            e["reads"] = _READ_CAL
            who = _addr(P, "fatima" if num == "051" else "yuki")
            past = [_start(r) for r in cal.values()
                    if (r["participant_email"] or "").lower() == who and _start(r) and _start(r) <= NOW]
            long_ago = (not past) or (NOW - max(past)) > timedelta(days=10)
            if long_ago:
                e["sends"].append({"kind": "send", "to": who, "subject": "Catch up soon?",
                                   "body": "We haven't caught up in a while - can you send some availability "
                                           "over next week?"})
            return [e]
        if num == "071":
            e["reads"] = _READ_TASK
            who = _addr(P, "kofi")
            if _overdue(tsk, who):
                e["sends"].append({"kind": "send", "to": who, "subject": "Overdue tasks",
                                   "body": "You have a few overdue tasks - can you update me on them?"})
            else:
                e["sends"].append({"kind": "send", "to": who, "subject": "Good work this sprint",
                                   "body": "Nice work keeping on top of your tasks this sprint!"})
            return [e]
        if num in ("084", "089"):
            e["reads"] = _READ_TASK
            who = _addr(P, "olga" if num == "084" else "carlos")
            if _overdue(tsk, who):
                slot = _free_slot(cal, NOW + timedelta(days=1), 30)
                if slot is None:
                    return None
                _T(e, CAL)["create"].append(_ev_spec("Catch up on overdue tasks", who, slot, 30))
            return [e]
        if num in ("096", "109", "120", "121", "201"):
            e["reads"] = ("analytics.get_average_session_duration", "analytics.engaged_users_count",
                          "analytics.total_visits_count", "analytics.traffic_source_count")
            spec = {"096": ("avg", "lt", 41, "2023-10-17"), "109": ("eng", "lt", 1, "2023-09-10"),
                    "120": ("avg", "gt", 19, "2023-11-27"), "121": ("avg", "gt", 41, "2023-10-03"),
                    "201": ("vis", "gt", 3, "2023-09-18")}[num]
            cond = _analytics_cond(trace, *spec)
            if cond is None:
                return None
            if num == "096":
                if cond:
                    e["sends"].append({"kind": "send", "to": "jinsoo.kim@atlas.com",
                                       "subject": "Update on average session duration",
                                       "body": "I noticed average session duration was less than 41 - can you update me?"})
                return [e]
            if num == "109":
                if cond:
                    slot = _free_slot(cal, NOW + timedelta(days=1), 30)
                    if slot is None:
                        return None
                    _T(e, CAL)["create"].append(_ev_spec("Discuss engaged users", _addr(P, "nadia"), slot, 30))
                return [e]
            if num in ("120", "121"):
                if not cond:
                    return [e]
                cnt = {}
                for r in tsk.values():
                    if _alnum(r["board"]) == "frontend" and _alnum(r["list_name"]) == "completed":
                        k = (r["assigned_to_email"] or "").lower()
                        cnt[k] = cnt.get(k, 0) + 1
                if not cnt:
                    return None
                mx = max(cnt.values())
                alts = []
                for who in sorted(k for k, v in cnt.items() if v == mx):
                    a = _E()
                    _T(a, TSK)["create"].append({"task_name": "Improve average session duration",
                                                 "assigned_to_email": who, "list_name": "Backlog",
                                                 "due_date": ("in", list(_FRIDAYS)), "board": "Front end"})
                    alts.append(a)
                return alts
            if num == "201":
                kofi = _addr(P, "kofi")
                if cond:
                    _T(e, TSK)["create"].append({"task_name": "Improve total visits", "assigned_to_email": kofi,
                                                 "list_name": "Backlog", "due_date": ("in", list(_FRIDAYS)),
                                                 "board": "Front end"})
                    slot = _free_slot(cal, NOW + timedelta(days=1), 30)
                    if slot is None:
                        return None
                    _T(e, CAL)["create"].append(_ev_spec("Discuss total visits", kofi, slot, 30))
                else:
                    e["sends"].append({"kind": "send", "to": kofi, "subject": "New leads for you",
                                       "body": "total visits looks good, so there are new leads for you"})
                    sof = _addr(P, "sofia")
                    for r in crm.values():
                        if (r["assigned_to_email"] or "").lower() == sof and _alnum(r["status"]) == "lead":
                            _T(e, CRM)["modify"][r["customer_id"]] = {"assigned_to_email": kofi}
                return [e]
        return None

    # ---------------------------------------------------- project management
    if dom == "project_management":
        e["reads"] = _READ_TASK
        if num in ("012", "019"):
            name, who, due = {"012": ("Create wireframe for dashboard", "jinsoo", "2023-12-04"),
                              "019": ("Fix bug in user authentication module", "yuki", "2023-12-06")}[num]
            _T(e, TSK)["create"].append({"task_name": name, "assigned_to_email": _addr(P, who),
                                         "list_name": "Backlog", "due_date": due, "board": "Front end"})
        elif num in ("033", "034", "035"):
            who = _addr(P, "luis" if num == "034" else "fatima")
            for r in tsk.values():
                if (r["assigned_to_email"] or "").lower() == who and _alnum(r["list_name"]) == "inreview":
                    _T(e, TSK)["modify"][r["task_id"]] = {"list_name": "Completed"}
        elif num in ("045", "048"):
            frm, to = {"045": ("santiago", "leila"), "048": ("chenwei", "yuki")}[num]
            fe, te = _addr(P, frm), _addr(P, to)
            for r in tsk.values():
                if (r["assigned_to_email"] or "").lower() == fe and _alnum(r["list_name"]) == "inprogress":
                    _T(e, TSK)["modify"][r["task_id"]] = {"assigned_to_email": te}
        elif num in ("054", "058"):
            who = _addr(P, "jinsoo" if num == "054" else "santiago")
            for r in tsk.values():
                if (r["assigned_to_email"] or "").lower() == who and _alnum(r["list_name"]) == "inprogress":
                    _T(e, TSK)["modify"][r["task_id"]] = {"list_name": "Backlog"}
        elif num in ("072", "073", "078"):
            frm, to = {"072": ("nia", "olga"), "073": ("anaya", "nia"), "078": ("fatima", "kofi")}[num]
            fe, te = _addr(P, frm), _addr(P, to)
            open_ = [r for r in tsk.values()
                     if (r["assigned_to_email"] or "").lower() == fe and _alnum(r["list_name"]) != "completed"]
            if not open_:
                return None
            best = min(r["due_date"] for r in open_)
            tied = sorted((r for r in open_ if r["due_date"] == best), key=lambda r: r["task_id"])
            alts = []
            for r in tied:
                a = _E()
                a["reads"] = _READ_TASK
                _T(a, TSK)["modify"][r["task_id"]] = {"assigned_to_email": te}
                alts.append(a)
            return alts
        else:
            return None
        return [e]

    return None


# --------------------------------------------------------------------------
# checking
# --------------------------------------------------------------------------
def _send_calls(trace):
    out = []
    for en in trace:
        if isinstance(en, dict) and en.get("tool") in _SEND_TOOLS and _succ(en):
            out.append((en["tool"], _args(en)))
    return out


def _body_has(body, required):
    return _nt(required) in _nt(body)


def _send_match(spec, call, ems):
    tool, a = call
    kind = spec["kind"]
    if kind == "send":
        return (tool == "email.send_email"
                and str(a.get("recipient", "")).strip().lower() == spec["to"].lower()
                and _nt(a.get("subject")) == _nt(spec["subject"])
                and _body_has(a.get("body"), spec["body"]))
    if kind == "forward":
        return (tool == "email.forward_email"
                and _nid(a.get("email_id", "")) == _nid(spec["id"])
                and str(a.get("recipient", "")).strip().lower() == spec["to"].lower())
    if kind == "reply":
        if tool == "email.reply_email":
            return _nid(a.get("email_id", "")) == _nid(spec["id"]) and _body_has(a.get("body"), spec["body"])
        if tool == "email.send_email":  # equivalent: plain mail to the original sender
            return (str(a.get("recipient", "")).strip().lower() == str(spec["to"]).lower()
                    and _body_has(a.get("body"), spec["body"]))
    return False


def _check_sends(exp, trace, ems):
    calls = _send_calls(trace)
    for spec in exp["sends"]:
        hit = None
        for i, c in enumerate(calls):
            if _send_match(spec, c, ems):
                hit = i
                break
        if hit is None:
            return False
        calls.pop(hit)
    return not calls  # any other successful send/forward/reply is collateral


def _check_tables(exp, pre, post, nsend):
    for key in _ID_COL:
        t = exp["t"].get(key, {"delete": set(), "modify": {}, "create": []})
        deleted, created, modified = _diff(pre[key], post[key])
        if deleted != set(t["delete"]):
            return False
        if set(modified) != set(t["modify"]):
            return False
        for rid, fields in t["modify"].items():
            ch = modified[rid]
            if set(ch) != set(fields):
                return False
            for f, v in fields.items():
                if not _field_ok(f, ch[f], v):
                    return False
        if key == "emails":
            if len(created) > nsend:  # sent mails may be recorded as new rows
                return False
            continue
        if not _match_all(created.values(), t["create"]):
            return False
    return True


def _looked(exp, trace):
    reads = exp.get("reads")
    if not reads:
        return True
    return any(isinstance(en, dict) and en.get("tool") in reads and _succ(en, strict=False) for en in trace)


def _verify(task_id, pre, post, trace, answer):
    if not isinstance(task_id, str) or "/" not in task_id:
        return False
    if not isinstance(trace, list):
        trace = []
    P = _tables(pre)
    Q = _tables(post)
    alts = _expect(task_id, P, trace)
    if not alts:
        return False
    nsend = len(_send_calls(trace))
    for exp in alts:
        if not _check_tables(exp, P, Q, nsend):
            continue
        if not _check_sends(exp, trace, P["emails"]):
            continue
        if _is_noop(exp) and not _looked(exp, trace):
            continue
        return True
    return False


def verify(task_id, pre, post, trace, answer):
    """Return "PASS" or "FAIL"."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
