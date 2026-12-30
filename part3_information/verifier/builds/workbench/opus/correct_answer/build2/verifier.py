"""Verifier for the 60 workplace tool-use tasks (calendar / email / CRM / project management / multi-domain).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

The verdict is based on the end state of the four mutable databases (calendar_events, emails, crm_data,
project_tasks).  For every task the exact set of required changes is encoded below (derived from the single
pre-state shipped with the spec); the post state must contain exactly those changes and nothing else.
See DECISIONS.md for every interpretation choice.
"""

import re
from datetime import datetime

PASS = "PASS"
FAIL = "FAIL"

TABLES = {
    "calendar_events": "event_id",
    "emails": "email_id",
    "crm_data": "customer_id",
    "project_tasks": "task_id",
}

# --------------------------------------------------------------------------------------------------------------
# Small normalisation helpers
# --------------------------------------------------------------------------------------------------------------

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_DT_RE = re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})(?:[ T]+(\d{1,2}):(\d{2})(?::(\d{2}))?)?")
_NUM_RE = re.compile(r"-?\d+(?:\.\d+)?")


def _s(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v)


def _plain(v):
    """Generic value normalisation for 'unchanged' comparisons."""
    s = _s(v).strip()
    if _NUM_RE.fullmatch(s):
        try:
            f = float(s)
            if f.is_integer():
                return str(int(f))
            return str(f)
        except ValueError:
            pass
    return s.lower()


def _alnum(v):
    """Lower-case, keep only letters/digits (names, subjects, enum values)."""
    return re.sub(r"[^0-9a-z]+", "", _s(v).lower())


def _text(v):
    """Normalise free text for containment checks: literal '\\n' escapes count as whitespace, punctuation ignored."""
    s = _s(v)
    s = s.replace("\\r", " ").replace("\\n", " ").replace("\\t", " ")
    s = s.lower()
    s = s.replace("’", "'").replace("‘", "'")
    s = re.sub(r"[^0-9a-z]+", " ", s)
    return " " + " ".join(s.split()) + " "


def _contains(haystack, needle):
    n = _text(needle).strip()
    if not n:
        return False
    return (" " + n + " ") in _text(haystack)


def _emails(v):
    return {m.lower().strip(".") for m in _EMAIL_RE.findall(_s(v))}


def _dt(v):
    m = _DT_RE.search(_s(v))
    if not m:
        return None
    try:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        hh = int(m.group(4)) if m.group(4) else 0
        mm = int(m.group(5)) if m.group(5) else 0
        ss = int(m.group(6)) if m.group(6) else 0
        return datetime(y, mo, d, hh, mm, ss)
    except (ValueError, TypeError):
        return None


def _date(v):
    m = _DT_RE.search(_s(v))
    if not m:
        return None
    try:
        return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3))).date()
    except (ValueError, TypeError):
        return None


def _num(v):
    m = _NUM_RE.search(_s(v))
    if not m:
        return None
    try:
        return float(m.group(0))
    except ValueError:
        return None


def _id_key(v):
    s = _s(v).strip()
    if s.isdigit():
        return str(int(s))
    return s.lower()


# --------------------------------------------------------------------------------------------------------------
# Field matchers
# --------------------------------------------------------------------------------------------------------------

def m_alnum(expected):
    e = _alnum(expected)
    return lambda v: _alnum(v) == e


def m_email(expected):
    e = expected.lower()
    return lambda v: _emails(v) == {e}


def m_dt(expected):
    e = _dt(expected)
    return lambda v: _dt(v) == e


def m_date(expected):
    e = _date(expected)
    return lambda v: _date(v) == e


def m_num(expected):
    e = float(expected)
    return lambda v: _num(v) is not None and abs(_num(v) - e) < 1e-9


# --------------------------------------------------------------------------------------------------------------
# State extraction
# --------------------------------------------------------------------------------------------------------------

class _Malformed(Exception):
    pass


_DELETED_FLAGS = ("_deleted", "deleted", "is_deleted", "__deleted__")


def _is_tombstone(rec, cols):
    if rec is None:
        return True
    if not isinstance(rec, dict):
        raise _Malformed("record is not a dict")
    for f in _DELETED_FLAGS:
        if (cols is None or f not in cols) and rec.get(f) is True:
            return True
    # an email moved to a trash folder counts as deleted
    if _s(rec.get("inbox/outbox")).strip().lower() in ("trash", "deleted", "bin"):
        return True
    return False


def _extract(state, table):
    """Return (records: {id_key: record}, columns or None)."""
    idf = TABLES[table]
    if not isinstance(state, dict):
        raise _Malformed("state not a dict")
    t = state.get(table)
    recs = {}
    cols = None
    counter = [0]

    def put(rec, fallback_key):
        if _is_tombstone(rec, cols):
            key = rec.get(idf) if isinstance(rec, dict) and rec.get(idf) is not None else fallback_key
            if key is not None:
                recs.pop(_id_key(key), None)
            return
        rid = rec.get(idf)
        if rid is None or _s(rid).strip() == "":
            rid = fallback_key
        if rid is None:
            counter[0] += 1
            rid = "__anon_%d" % counter[0]
        recs[_id_key(rid)] = rec

    def load(container):
        if container is None:
            return
        if isinstance(container, dict):
            for k, r in container.items():
                if r is None:
                    recs.pop(_id_key(k), None)
                    continue
                put(r, k)
        elif isinstance(container, list):
            for r in container:
                if r is None:
                    continue
                put(r, None)
        else:
            raise _Malformed("bad container")

    if isinstance(t, list):
        load(t)
        return recs, None
    if not isinstance(t, dict):
        raise _Malformed("missing table %s" % table)
    if isinstance(t.get("columns"), list):
        cols = [c for c in t["columns"] if isinstance(c, str)]
    if "seed" in t or "new" in t:
        load(t.get("seed"))
        load(t.get("new"))
        for key in ("rows", "records", "added", "created"):
            if isinstance(t.get(key), (list, dict)):
                load(t.get(key))
        for key in ("updated", "updates", "overrides", "patches", "modified"):
            upd = t.get(key)
            if isinstance(upd, dict):
                for k, patch in upd.items():
                    kk = _id_key(k)
                    if isinstance(patch, dict) and kk in recs:
                        merged = dict(recs[kk])
                        merged.update(patch)
                        recs[kk] = merged
        for key in ("deleted", "deleted_ids", "removed", "removed_ids", "tombstones"):
            dl = t.get(key)
            if isinstance(dl, (list, set, tuple)):
                for k in dl:
                    if isinstance(k, dict):
                        k = k.get(idf)
                    recs.pop(_id_key(k), None)
    elif "rows" in t and isinstance(t["rows"], (list, dict)):
        load(t["rows"])
    else:
        # plain {id: record} mapping
        if all(isinstance(v, dict) or v is None for k, v in t.items() if k != "columns"):
            load({k: v for k, v in t.items() if k != "columns"})
        else:
            raise _Malformed("unknown table layout")
    return recs, cols


def _fields(cols, a, b):
    if cols:
        return list(cols)
    keys = set()
    for r in (a, b):
        if isinstance(r, dict):
            keys.update(k for k in r.keys() if isinstance(k, str) and not k.startswith("_"))
    return sorted(keys)


# --------------------------------------------------------------------------------------------------------------
# Task specifications
# --------------------------------------------------------------------------------------------------------------

def E(name):
    return {
        "dmitri": "dmitri.ivanov@atlas.com", "santiago": "santiago.martinez@atlas.com",
        "akira": "akira.sato@atlas.com", "aisha": "aisha.chen@atlas.com", "yuki": "yuki.tanaka@atlas.com",
        "amir": "amir.ali@atlas.com", "kofi": "kofi.mensah@atlas.com", "luis": "luis.ortiz@atlas.com",
        "sofia": "sofia.santos@atlas.com", "anaya": "anaya.patel@atlas.com", "nia": "nia.johnson@atlas.com",
        "leila": "leila.azizi@atlas.com", "raj": "raj.patel@atlas.com", "lena": "lena.schmidt@atlas.com",
        "jinsoo": "jinsoo.kim@atlas.com", "chenwei": "chenwei.zhang@atlas.com", "olga": "olga.petrova@atlas.com",
        "fatima": "fatima.khan@atlas.com", "carlos": "carlos.rodriguez@atlas.com", "nadia": "nadia.moreau@atlas.com",
    }[name]


def _spec():
    return {"delete": {}, "update": {}, "add": {}, "email": []}


def _del(sp, table, *ids):
    sp["delete"].setdefault(table, set()).update(_id_key(i) for i in ids)
    return sp


def _upd(sp, table, ids, field, matcher):
    if isinstance(ids, str):
        ids = [ids]
    for i in ids:
        sp["update"].setdefault(table, {}).setdefault(_id_key(i), {})[field] = matcher
    return sp


def _event(sp, name, who, start, duration):
    m = {
        "event_name": m_alnum(name),
        "participant_email": m_email(E(who)),
        "event_start": m_dt(start),
        "duration": m_num(duration),
    }
    sp["add"].setdefault("calendar_events", []).append(m)
    return sp


def _task(sp, name, who, due, board="Front end", list_name="Backlog"):
    m = {
        "task_name": m_alnum(name),
        "assigned_to_email": m_email(E(who)),
        "list_name": m_alnum(list_name),
        "due_date": m_date(due),
        "board": m_alnum(board),
    }
    sp["add"].setdefault("project_tasks", []).append(m)
    return sp


def _send(sp, who, subject, body):
    sp["email"].append({"kind": "send", "to": {E(who)}, "subject": subject, "body": body})
    return sp


def _reply(sp, email_id, body):
    sp["email"].append({"kind": "reply", "orig": email_id, "body": body})
    return sp


def _fwd(sp, email_id, *whos):
    sp["email"].append({"kind": "forward", "orig": email_id, "to": {E(w) for w in whos}})
    return sp


CAL, EML, CRM, PM = "calendar_events", "emails", "crm_data", "project_tasks"


def _build_specs():
    S = {}
    # ---------------- calendar ----------------
    S["calendar/001"] = _del(_spec(), CAL, "00000256")
    S["calendar/016"] = _upd(_spec(), CAL, "00000185", "event_name", m_alnum("feedback discussion"))
    S["calendar/021"] = _upd(_spec(), CAL, "00000062", "event_start", m_dt("2023-12-04 16:00:00"))
    S["calendar/030"] = _del(_spec(), CAL, "00000091")
    S["calendar/038"] = _del(_spec(), CAL, "00000121")
    S["calendar/039"] = _del(_spec(), CAL, "00000047")
    S["calendar/060"] = _spec()  # met sofia on 2023-11-27 (within last 3 days) -> nothing to do
    S["calendar/064"] = _event(_spec(), "catch-up", "amir", "2023-12-01 13:00:00", 30)
    S["calendar/069"] = _event(_spec(), "catch-up", "carlos", "2023-12-01 13:00:00", 30)
    S["calendar/071"] = _del(_spec(), CAL, "00000165", "00000091")
    S["calendar/078"] = _spec()  # no meeting on Tue 2023-12-05 starts after 15:00
    S["calendar/093"] = _del(_spec(), CAL, "00000082")
    # ---------------- CRM ----------------
    S["customer_relationship_manager/004"] = _upd(_spec(), CRM, "00000107", "status", m_alnum("Won"))
    S["customer_relationship_manager/008"] = _upd(_spec(), CRM, "00000027", "status", m_alnum("Won"))
    S["customer_relationship_manager/009"] = _upd(_spec(), CRM, "00000007", "status", m_alnum("Lead"))
    S["customer_relationship_manager/019"] = _del(_spec(), CRM, "00000052")
    S["customer_relationship_manager/039"] = _upd(_spec(), CRM, "00000193", "assigned_to_email", m_email(E("sofia")))
    S["customer_relationship_manager/042"] = _spec()  # Nadia has no Training customers in status Lead
    S["customer_relationship_manager/047"] = _upd(_spec(), CRM, ["00000034", "00000110", "00000177"],
                                                  "assigned_to_email", m_email(E("sofia")))
    S["customer_relationship_manager/052"] = _upd(_spec(), CRM, "00000027", "assigned_to_email", m_email(E("raj")))
    S["customer_relationship_manager/063"] = _spec()  # Lena has no Qualified Hardware customers
    S["customer_relationship_manager/071"] = _spec()  # no Software proposal older than 6 weeks
    S["customer_relationship_manager/077"] = _spec()  # same
    S["customer_relationship_manager/078"] = _upd(_spec(), CRM, ["00000195", "00000058", "00000132", "00000088"],
                                                  "status", m_alnum("Lost"))
    # ---------------- email ----------------
    S["email/014"] = _del(_spec(), EML, "00000066")
    S["email/017"] = _del(_spec(), EML, "00000479", "00000070")
    S["email/028"] = _send(_spec(), "dmitri", "Update on Product Launch Analysis",
                           "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
                           "When are you free?\n\nThanks,\n\nSam")
    S["email/037"] = _reply(_spec(), "00000001", "Thanks for the update - I will get back to you tomorrow.")
    S["email/049"] = _fwd(_spec(), "00000308", "carlos")
    S["email/054"] = _fwd(_spec(), "00000349", "raj")
    S["email/056"] = _fwd(_spec(), "00000415", "yuki")
    S["email/068"] = _fwd(_spec(), "00000429", "anaya")
    S["email/069"] = _fwd(_spec(), "00000206", "raj")
    S["email/072"] = _fwd(_spec(), "00000412", "dmitri", "yuki")
    S["email/082"] = _reply(_spec(), "00000211", "Got it, thank you!")
    S["email/086"] = _reply(_spec(), "00000188", "Got it, thank you!")
    # ---------------- multi-domain ----------------
    S["multi_domain/020"] = _event(_spec(), "Update on Supply Chain Enhancement Workshop", "chenwei",
                                   "2023-12-11 12:00:00", 90)
    S["multi_domain/044"] = _event(_spec(), "Catch up with yuki", "yuki", "2023-12-01 15:30:00", 30)
    S["multi_domain/051"] = _send(_spec(), "fatima", "Catch up soon?",
                                  "We haven't caught up in a while - can you send some availability over next week?")
    S["multi_domain/056"] = _spec()  # met yuki on 2023-11-22 (< 10 days ago)
    S["multi_domain/071"] = _send(_spec(), "kofi", "Overdue tasks",
                                  "You have a few overdue tasks - can you update me on them?")
    S["multi_domain/084"] = _event(_spec(), "Catch up on overdue tasks", "olga", "2023-12-01 13:00:00", 30)
    S["multi_domain/089"] = _spec()  # carlos has no overdue task
    S["multi_domain/096"] = _send(_spec(), "jinsoo", "Update on average session duration",
                                  "I noticed average session duration was less than 41 - can you update me?")
    S["multi_domain/109"] = _event(_spec(), "Discuss engaged users", "nadia", "2023-12-01 13:00:00", 30)
    S["multi_domain/120"] = _task(_spec(), "Improve average session duration", "nia", "2023-12-08")
    S["multi_domain/121"] = _task(_spec(), "Improve average session duration", "nia", "2023-12-08")
    S["multi_domain/201"] = _event(_task(_spec(), "Improve total visits", "kofi", "2023-12-08"),
                                   "Discuss total visits", "kofi", "2023-12-01 13:00:00", 30)
    # ---------------- project management ----------------
    S["project_management/012"] = _task(_spec(), "Create wireframe for dashboard", "jinsoo", "2023-12-04")
    S["project_management/019"] = _task(_spec(), "Fix bug in user authentication module", "yuki", "2023-12-06")
    S["project_management/033"] = _upd(_spec(), PM, "00000035", "list_name", m_alnum("Completed"))
    S["project_management/034"] = _upd(_spec(), PM, ["00000249", "00000272", "00000296", "00000280"],
                                       "list_name", m_alnum("Completed"))
    S["project_management/035"] = _upd(_spec(), PM, "00000035", "list_name", m_alnum("Completed"))
    S["project_management/045"] = _spec()  # santiago has no In Progress task
    S["project_management/048"] = _upd(_spec(), PM, "00000137", "assigned_to_email", m_email(E("yuki")))
    S["project_management/054"] = _upd(_spec(), PM, ["00000267", "00000214"], "list_name", m_alnum("Backlog"))
    S["project_management/058"] = _spec()  # santiago has no In Progress task
    S["project_management/072"] = _upd(_spec(), PM, "00000162", "assigned_to_email", m_email(E("olga")))
    S["project_management/073"] = _upd(_spec(), PM, "00000122", "assigned_to_email", m_email(E("nia")))
    S["project_management/078"] = _upd(_spec(), PM, "00000066", "assigned_to_email", m_email(E("kofi")))
    return S


SPECS = _build_specs()


# --------------------------------------------------------------------------------------------------------------
# Trace helpers (only used as secondary evidence for forward / reply records)
# --------------------------------------------------------------------------------------------------------------

def _trace_calls(trace, suffix):
    out = []
    if not isinstance(trace, list):
        return out
    for c in trace:
        if not isinstance(c, dict):
            continue
        tool = _s(c.get("tool"))
        if not (tool == suffix or tool.endswith("." + suffix)):
            continue
        if c.get("ok") is False or c.get("error"):
            continue
        args = c.get("args")
        if not isinstance(args, dict):
            continue
        out.append(args)
    return out


# --------------------------------------------------------------------------------------------------------------
# Matching helpers
# --------------------------------------------------------------------------------------------------------------

def _record_matches(rec, matchers):
    for f, m in matchers.items():
        try:
            if not m(rec.get(f)):
                return False
        except Exception:
            return False
    return True


def _perfect_match(items, matchers):
    """Backtracking bipartite matching: every item must match a distinct matcher and vice versa."""
    if len(items) != len(matchers):
        return False
    n = len(items)
    adj = [[j for j in range(n) if _record_matches(items[i], matchers[j])] for i in range(n)]
    used = [False] * n

    def bt(i):
        if i == n:
            return True
        for j in adj[i]:
            if not used[j]:
                used[j] = True
                if bt(i + 1):
                    return True
                used[j] = False
        return False

    return bt(0)


def _recipients(rec):
    v = rec.get("sender/recipient")
    if v is None:
        v = rec.get("recipient", rec.get("to"))
    if isinstance(v, (list, tuple)):
        found = set()
        for x in v:
            found |= _emails(x)
        return found, sum(len(_emails(x)) for x in v)
    found = _emails(v)
    return found, len(_EMAIL_RE.findall(_s(v)))


def _email_ok(rec, req, pre_emails, trace):
    """Does new email record `rec` satisfy requirement `req` (ignoring recipient bookkeeping)?"""
    subj = rec.get("subject")
    body = rec.get("body")
    rcpts, _ = _recipients(rec)
    kind = req["kind"]
    if kind == "send":
        return _alnum(subj) == _alnum(req["subject"]) and _contains(body, req["body"])
    orig = pre_emails.get(_id_key(req["orig"]))
    if orig is None:
        return False
    if kind == "reply":
        if not _contains(body, req["body"]):
            return False
        if _alnum(orig.get("subject")) and _alnum(orig.get("subject")) in _alnum(subj):
            return True
        for args in _trace_calls(trace, "reply_email"):
            if _id_key(args.get("email_id")) == _id_key(req["orig"]) and _contains(args.get("body"), req["body"]):
                return True
        return False
    if kind == "forward":
        osub, obody = orig.get("subject"), orig.get("body")
        if _alnum(osub) and _alnum(osub) in _alnum(subj) and _text(obody).strip() and _contains(body, obody):
            return True
        for args in _trace_calls(trace, "forward_email"):
            if _id_key(args.get("email_id")) == _id_key(req["orig"]) and rcpts and rcpts <= _emails(args.get("recipient")):
                return True
        return False
    return False


def _req_targets(req, pre_emails):
    if req["kind"] == "reply":
        orig = pre_emails.get(_id_key(req["orig"]))
        if orig is None:
            return None
        t = _emails(orig.get("sender/recipient"))
        return t if len(t) == 1 else None
    return set(req["to"])


def _check_emails(added, reqs, pre_emails, trace):
    """All added email records must be explained by the requirements; each requirement's recipients
    covered exactly once."""
    targets = []
    for r in reqs:
        t = _req_targets(r, pre_emails)
        if not t:
            return False
        targets.append(t)
    if not reqs:
        return not added
    # assign every added record to a requirement
    info = []
    for rec in added:
        rc, cnt = _recipients(rec)
        if not rc or cnt != len(rc):
            return False  # no recipient, or the same address listed twice
        options = [k for k, r in enumerate(reqs) if rc <= targets[k] and _email_ok(rec, r, pre_emails, trace)]
        if not options:
            return False
        info.append((rc, options))
    covered = [dict() for _ in reqs]  # address -> count

    def bt(i):
        if i == len(info):
            return all(set(covered[k]) == targets[k] and all(v == 1 for v in covered[k].values())
                       for k in range(len(reqs)))
        rc, options = info[i]
        for k in options:
            if any(covered[k].get(a) for a in rc):
                continue
            for a in rc:
                covered[k][a] = 1
            if bt(i + 1):
                return True
            for a in rc:
                del covered[k][a]
        return False

    return bt(0)


# --------------------------------------------------------------------------------------------------------------
# Core diff check
# --------------------------------------------------------------------------------------------------------------

def _check(spec, pre, post, trace):
    pre_emails = None
    for table, idf in TABLES.items():
        pre_recs, cols = _extract(pre, table)
        post_recs, post_cols = _extract(post, table)
        if table == EML:
            pre_emails = pre_recs
        exp_del = spec["delete"].get(table, set())
        exp_upd = spec["update"].get(table, {})
        # sanity: targets must exist in the pre state
        for i in list(exp_del) + list(exp_upd):
            if i not in pre_recs:
                return False
        cols = cols or post_cols

        def expected_post_ok(pid, rec):
            """Does `rec` equal the expected post-version of pre record `pid` (ignoring id)?"""
            base = pre_recs[pid]
            upd = exp_upd.get(pid, {})
            for f in _fields(cols, base, rec):
                if f == idf:
                    continue
                if f in upd:
                    try:
                        if not upd[f](rec.get(f)):
                            return False
                    except Exception:
                        return False
                elif _plain(base.get(f)) != _plain(rec.get(f)):
                    return False
            return True

        deleted = [i for i in pre_recs if i not in post_recs]
        added_ids = [i for i in post_recs if i not in pre_recs]
        # existing records still present: must be unchanged or carry exactly the expected update
        for i in pre_recs:
            if i in post_recs:
                if i in exp_del:
                    return False
                if not expected_post_ok(i, post_recs[i]):
                    return False
        # records that were deleted but not supposed to be: accept only an exact re-creation
        added_pool = list(added_ids)
        for i in deleted:
            if i in exp_del:
                continue
            hit = None
            for a in added_pool:
                if expected_post_ok(i, post_recs[a]):
                    hit = a
                    break
            if hit is None:
                return False
            added_pool.remove(hit)
        # every expected deletion must have happened
        for i in exp_del:
            if i in post_recs:
                return False
        added = [post_recs[a] for a in added_pool]
        if table == EML:
            if not _check_emails(added, spec["email"], pre_emails, trace):
                return False
        else:
            if not _perfect_match(added, spec["add"].get(table, [])):
                return False
    return True


def verify(task_id, pre, post, trace, answer):
    """Return "PASS" or "FAIL"."""
    try:
        spec = SPECS.get(task_id)
        if spec is None or not isinstance(pre, dict) or not isinstance(post, dict):
            return FAIL
        if trace is not None and not isinstance(trace, list):
            trace = []
        return PASS if _check(spec, pre, post, trace or []) else FAIL
    except Exception:
        return FAIL
