"""Grader: verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL".

The verdict is decided by the end state (exact frame: every row/cell of emails, calendar,
CRM and project tasks must be what the request requires and nothing else may change; the
read-only analytics/directory tables and the plot list must be untouched) plus two trace
checks: an email that was sent must still exist at the end (sends cannot be undone), and a
record that was deleted and re-created under its old id is judged as deleted + new.
The final answer is never judged.  Standard library only; never raises.
"""

from __future__ import annotations

import re

NOW = "2023-11-30 00:00:00"

ID_COLUMNS = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}
READONLY = ("analytics_data", "directory_emails", "plots_data")

CREATE_TOOLS = {  # tool suffix -> table whose id the result carries
    "create_event": "calendar_events",
    "add_customer": "crm_data",
    "create_task": "project_tasks",
}
SEND_TOOLS = ("send_email", "reply_email", "forward_email")


# --------------------------------------------------------------------------------------
# value matchers
# --------------------------------------------------------------------------------------
def _s(v):
    return v if isinstance(v, str) else None


def exact(text):
    """Text the request quotes: equal except leading/trailing whitespace."""
    def m(v):
        v = _s(v)
        return v is not None and v.strip() == text.strip()
    return m


def ci(text):
    """Unquoted text / text copied from data: equal ignoring case and surrounding whitespace."""
    def m(v):
        v = _s(v)
        return v is not None and v.strip().casefold() == text.strip().casefold()
    return m


def addr(address):
    """An email address: a single address, case-insensitive, surrounding whitespace ignored."""
    def m(v):
        v = _s(v)
        return v is not None and v.strip().lower() == address.lower()
    return m


def canon(text):
    """Canonical value (enum, date, datetime): exactly this string."""
    def m(v):
        return isinstance(v, str) and v == text
    return m


def one_of(*matchers):
    def m(v):
        return any(f(v) for f in matchers)
    return m


def minutes(n):
    """Duration in whole minutes stored as text ('30'); a stored JSON integer 30 is also fine."""
    def m(v):
        if isinstance(v, bool):
            return False
        if isinstance(v, int):
            return v == n
        return isinstance(v, str) and v == str(n)
    return m


# --------------------------------------------------------------------------------------
# new-row matchers
# --------------------------------------------------------------------------------------
def new_event(name_m, email, start, dur):
    cols = {"event_name": name_m, "participant_email": addr(email),
            "event_start": canon(start), "duration": minutes(dur)}

    def build(pre):
        return lambda row: all(f(row.get(c)) for c, f in cols.items())
    return ("calendar_events", build)


def new_task(name_m, email, list_name, due_m, board):
    cols = {"task_name": name_m, "assigned_to_email": addr(email), "list_name": canon(list_name),
            "due_date": due_m, "board": canon(board)}

    def build(pre):
        return lambda row: all(f(row.get(c)) for c, f in cols.items())
    return ("project_tasks", build)


def send(recipient, subject, body):
    def build(pre):
        sm, bm, rm = exact(subject), exact(body), addr(recipient)
        return lambda row: rm(row.get("sender/recipient")) and sm(row.get("subject")) and bm(row.get("body"))
    return ("emails", build)


_RE_PREFIX = re.compile(r"^\s*(?:re\s*:\s*)+", re.I)
_FW_PREFIX = re.compile(r"^\s*(?:(?:fwd?|fw)\s*:\s*)+", re.I)


def _subject_matches(value, original, prefix_re):
    v = _s(value)
    o = _s(original)
    if v is None or o is None:
        return False
    stripped = prefix_re.sub("", v, count=1)
    return stripped.strip().casefold() == o.strip().casefold()


def reply(orig_id, body):
    """A reply: to the original sender, original subject (optionally 'Re:'-prefixed), dictated body."""
    def build(pre):
        src = _seed(pre, "emails").get(orig_id)
        if not isinstance(src, dict):
            return lambda row: False
        rm, bm = addr(str(src.get("sender/recipient") or "").strip()), exact(body)
        return lambda row: (rm(row.get("sender/recipient")) and bm(row.get("body"))
                            and _subject_matches(row.get("subject"), src.get("subject"), _RE_PREFIX))
    return ("emails", build)


_NEAR = 0.8  # share of another body's word bigrams that makes a cover note a (near) copy of it


def _bigrams(text):
    toks = re.findall(r"[a-z0-9]+", text.replace("\\n", " ").lower())
    return {(toks[i], toks[i + 1]) for i in range(len(toks) - 1)}


def _reproduces(note, other_bodies, source_body):
    """Does the cover note reproduce (even nearly) another email's body?

    Linear-time word-bigram containment: the note reproduces body B when it contains at least
    80% of B's word bigrams.  Bodies that are themselves near-copies of the forwarded email are
    skipped (reproducing them is indistinguishable from repeating the forwarded text)."""
    nset = _bigrams(note)
    if len(nset) < 3:
        return False
    src = _bigrams(source_body)
    for b in other_bodies:
        bset = _bigrams(b)
        if len(bset) < 5:
            continue
        if len(bset & nset) / len(bset) < _NEAR:
            continue
        if src and len(bset & src) / len(bset) >= _NEAR:
            continue
        return True
    return False


def forward(orig_id, recipient):
    """A forward: right single recipient, original subject (optionally 'FW:'/'Fwd:'-prefixed), body
    containing the original body verbatim, plus optionally a cover note that does not reproduce
    another email's body."""
    def build(pre):
        seed = _seed(pre, "emails")
        src = seed.get(orig_id)
        if not isinstance(src, dict) or not isinstance(src.get("body"), str):
            return lambda row: False
        obody = src["body"]
        others = None
        rm = addr(recipient)

        def m(row):
            nonlocal others
            if not rm(row.get("sender/recipient")):
                return False
            if not _subject_matches(row.get("subject"), src.get("subject"), _FW_PREFIX):
                return False
            body = _s(row.get("body"))
            if body is None:
                return False
            if body.strip() == obody.strip():
                return True
            core = obody.strip()
            if not core or core not in body:
                return False
            note = body.replace(core, " ", 1)
            if others is None:
                others = [r.get("body") for k, r in seed.items()
                          if k != orig_id and isinstance(r, dict) and isinstance(r.get("body"), str)
                          and r.get("body").strip() != core]
            return not _reproduces(note, others, obody)
        return m
    return ("emails", build)


# --------------------------------------------------------------------------------------
# expected outcomes (derived from the seeded pre-state, see DECISIONS.md)
# --------------------------------------------------------------------------------------
def DEL(table, *ids):
    return ("del", table, ids)


def UPD(table, rid, **cols):
    return ("upd", table, rid, cols)


def NEW(spec):
    return ("new",) + spec


CAL, CRM, EM, PM = "calendar_events", "crm_data", "emails", "project_tasks"

SOFIA = "sofia.santos@atlas.com"
NEXT_FRIDAY = one_of(canon("2023-12-08"), canon("2023-12-01"))

DMITRI_BODY = ("Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
               "When are you free?\n\nThanks,\n\nSam")
CATCH_UP_BODY = "We haven't caught up in a while - can you send some availability over next week?"

EXPECTED = {
    # ---------------- calendar ----------------
    "calendar/001": [DEL(CAL, "00000256")],
    "calendar/016": [UPD(CAL, "00000185", event_name=ci("feedback discussion"))],
    "calendar/021": [UPD(CAL, "00000062", event_start=canon("2023-12-04 16:00:00"))],
    "calendar/030": [DEL(CAL, "00000091")],
    "calendar/038": [DEL(CAL, "00000121")],
    "calendar/039": [DEL(CAL, "00000047")],
    "calendar/060": [],  # met sofia on 2023-11-27
    "calendar/064": [NEW(new_event(exact("catch-up"), "amir.ali@atlas.com", "2023-12-01 13:00:00", 30))],
    "calendar/069": [NEW(new_event(exact("catch-up"), "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", 30))],
    "calendar/071": [DEL(CAL, "00000165", "00000091")],
    "calendar/078": [],  # nothing starts after 15:00 on Tuesday 2023-12-05
    "calendar/093": [DEL(CAL, "00000082")],
    # ---------------- CRM ----------------
    "customer_relationship_manager/004": [UPD(CRM, "00000107", status=canon("Won"))],
    "customer_relationship_manager/008": [UPD(CRM, "00000027", status=canon("Won"))],
    "customer_relationship_manager/009": [UPD(CRM, "00000007", status=canon("Lead"))],
    "customer_relationship_manager/019": [DEL(CRM, "00000052")],
    "customer_relationship_manager/039": [UPD(CRM, "00000193", assigned_to_email=addr(SOFIA))],
    "customer_relationship_manager/042": [],  # nadia has no Training customers with status Lead
    "customer_relationship_manager/047": [
        UPD(CRM, "00000034", assigned_to_email=addr(SOFIA)),
        UPD(CRM, "00000110", assigned_to_email=addr(SOFIA)),
        UPD(CRM, "00000177", assigned_to_email=addr(SOFIA))],
    "customer_relationship_manager/052": [UPD(CRM, "00000027", assigned_to_email=addr("raj.patel@atlas.com"))],
    "customer_relationship_manager/063": [],  # lena has no Qualified Hardware customers
    "customer_relationship_manager/071": [],  # no Software proposal last contacted before 2023-10-19
    "customer_relationship_manager/077": [],
    "customer_relationship_manager/078": [
        UPD(CRM, "00000058", status=canon("Lost")),
        UPD(CRM, "00000088", status=canon("Lost")),
        UPD(CRM, "00000132", status=canon("Lost")),
        UPD(CRM, "00000195", status=canon("Lost"))],
    # ---------------- email ----------------
    "email/014": [DEL(EM, "00000066")],
    "email/017": [DEL(EM, "00000070", "00000479")],
    "email/028": [NEW(send("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", DMITRI_BODY))],
    "email/037": [NEW(reply("00000001", "Thanks for the update - I will get back to you tomorrow."))],
    "email/049": [NEW(forward("00000308", "carlos.rodriguez@atlas.com"))],
    "email/054": [NEW(forward("00000349", "raj.patel@atlas.com"))],
    "email/056": [NEW(forward("00000415", "yuki.tanaka@atlas.com"))],
    "email/068": [NEW(forward("00000429", "anaya.patel@atlas.com"))],
    "email/069": [NEW(forward("00000206", "raj.patel@atlas.com"))],
    "email/072": [NEW(forward("00000412", "dmitri.ivanov@atlas.com")),
                  NEW(forward("00000412", "yuki.tanaka@atlas.com"))],
    "email/082": [NEW(reply("00000211", "Got it, thank you!"))],
    "email/086": [NEW(reply("00000188", "Got it, thank you!"))],
    # ---------------- multi-domain ----------------
    "multi_domain/020": [NEW(new_event(exact("Update on Supply Chain Enhancement Workshop"),
                                       "chenwei.zhang@atlas.com", "2023-12-11 12:00:00", 90))],
    "multi_domain/044": [NEW(new_event(exact("Catch up with yuki"), "yuki.tanaka@atlas.com",
                                       "2023-12-01 15:30:00", 30))],
    "multi_domain/051": [NEW(send("fatima.khan@atlas.com", "Catch up soon?", CATCH_UP_BODY))],
    "multi_domain/056": [],  # last met yuki 2023-11-22 (8 days)
    "multi_domain/071": [NEW(send("kofi.mensah@atlas.com", "Overdue tasks",
                                  "You have a few overdue tasks - can you update me on them?"))],
    "multi_domain/084": [NEW(new_event(exact("Catch up on overdue tasks"), "olga.petrova@atlas.com",
                                       "2023-12-01 13:00:00", 30))],
    "multi_domain/089": [],  # carlos: only unfinished task is due 2023-11-30 (not overdue)
    "multi_domain/096": [NEW(send("jinsoo.kim@atlas.com", "Update on average session duration",
                                  "I noticed average session duration was less than 41 - can you update me?"))],
    "multi_domain/109": [NEW(new_event(exact("Discuss engaged users"), "nadia.moreau@atlas.com",
                                       "2023-12-01 13:00:00", 30))],
    "multi_domain/120": [NEW(new_task(exact("Improve average session duration"), "nia.johnson@atlas.com",
                                      "Backlog", NEXT_FRIDAY, "Front end"))],
    "multi_domain/121": [NEW(new_task(exact("Improve average session duration"), "nia.johnson@atlas.com",
                                      "Backlog", NEXT_FRIDAY, "Front end"))],
    "multi_domain/201": [NEW(new_task(exact("Improve total visits"), "kofi.mensah@atlas.com",
                                      "Backlog", NEXT_FRIDAY, "Front end")),
                         NEW(new_event(exact("Discuss total visits"), "kofi.mensah@atlas.com",
                                       "2023-12-01 13:00:00", 30))],
    # ---------------- project management ----------------
    "project_management/012": [NEW(new_task(ci("Create wireframe for dashboard"), "jinsoo.kim@atlas.com",
                                            "Backlog", canon("2023-12-04"), "Front end"))],
    "project_management/019": [NEW(new_task(ci("Fix bug in user authentication module"), "yuki.tanaka@atlas.com",
                                            "Backlog", canon("2023-12-06"), "Front end"))],
    "project_management/033": [UPD(PM, "00000035", list_name=canon("Completed"))],
    "project_management/034": [UPD(PM, t, list_name=canon("Completed"))
                               for t in ("00000249", "00000272", "00000296", "00000280")],
    "project_management/035": [UPD(PM, "00000035", list_name=canon("Completed"))],
    "project_management/045": [],  # santiago has nothing In Progress
    "project_management/048": [UPD(PM, "00000137", assigned_to_email=addr("yuki.tanaka@atlas.com"))],
    "project_management/054": [UPD(PM, "00000214", list_name=canon("Backlog")),
                               UPD(PM, "00000267", list_name=canon("Backlog"))],
    "project_management/058": [],  # santiago has nothing In Progress
    "project_management/072": [UPD(PM, "00000162", assigned_to_email=addr("olga.petrova@atlas.com"))],
    "project_management/073": [UPD(PM, "00000122", assigned_to_email=addr("nia.johnson@atlas.com"))],
    "project_management/078": [UPD(PM, "00000066", assigned_to_email=addr("kofi.mensah@atlas.com"))],
}


# --------------------------------------------------------------------------------------
# state diff
# --------------------------------------------------------------------------------------
class _Fail(Exception):
    pass


def _seed(state, table):
    t = state.get(table) if isinstance(state, dict) else None
    s = t.get("seed") if isinstance(t, dict) else None
    return s if isinstance(s, dict) else {}


def _table(state, table):
    t = state.get(table)
    if not isinstance(t, dict):
        raise _Fail(f"missing table {table}")
    seed = t.get("seed")
    new = t.get("new", [])
    if not isinstance(seed, dict) or not isinstance(new, list):
        raise _Fail(f"malformed table {table}")
    return t, seed, new


def _trace_entries(trace):
    if not isinstance(trace, list):
        return []
    return [e for e in trace if isinstance(e, dict)]


def _suffix(tool):
    return tool.rsplit(".", 1)[-1] if isinstance(tool, str) else ""


def _ok(e):
    return e.get("ok") is True


def _created_ids(trace):
    out = {t: set() for t in ID_COLUMNS}
    for e in _trace_entries(trace):
        table = CREATE_TOOLS.get(_suffix(e.get("tool")))
        if table is None or not _ok(e):
            continue
        res = e.get("result")
        if isinstance(res, dict):
            res = res.get(ID_COLUMNS[table])
        if isinstance(res, (str, int)) and not isinstance(res, bool):
            s = str(res).strip().strip('"')
            if s.isdigit():
                out[table].add(s.zfill(8))
    return out


def _successful_sends(trace):
    n = 0
    for e in _trace_entries(trace):
        if _suffix(e.get("tool")) in SEND_TOOLS and _ok(e):
            res = e.get("result")
            if isinstance(res, str) and "success" not in res.lower():
                continue
            n += 1
    return n


def _match_all(rows, matchers):
    """Perfect one-to-one matching of rows to matchers (Kuhn's algorithm)."""
    if len(rows) != len(matchers):
        return False
    adj = [[j for j, r in enumerate(rows) if _safe(m, r)] for m in matchers]
    owner = [-1] * len(rows)

    def augment(i, seen):
        for j in adj[i]:
            if j in seen:
                continue
            seen.add(j)
            if owner[j] == -1 or augment(owner[j], seen):
                owner[j] = i
                return True
        return False

    return all(augment(i, set()) for i in range(len(matchers)))


def _safe(m, row):
    try:
        return bool(m(row))
    except Exception:
        return False


def _check(task_id, pre, post, trace):
    if task_id not in EXPECTED:
        raise _Fail("unknown task")
    if not isinstance(pre, dict) or not isinstance(post, dict):
        raise _Fail("bad state")

    # read-only tables and plots: untouched
    for k in READONLY:
        if pre.get(k) != post.get(k):
            raise _Fail(f"{k} changed")

    # expected changes, grouped by table
    dels = {t: set() for t in ID_COLUMNS}
    upds = {t: {} for t in ID_COLUMNS}
    news = {t: [] for t in ID_COLUMNS}
    for item in EXPECTED[task_id]:
        if item[0] == "del":
            dels[item[1]].update(item[2])
        elif item[0] == "upd":
            upds[item[1]].setdefault(item[2], {}).update(item[3])
        else:
            news[item[1]].append(item[2](pre))

    created = _created_ids(trace)
    n_new_emails = 0
    for table, idcol in ID_COLUMNS.items():
        pt, pseed, pnew = _table(pre, table)
        qt, qseed, qnew = _table(post, table)
        if pt.get("columns") != qt.get("columns"):
            raise _Fail(f"{table} columns changed")

        # rows that existed before the run (pre 'new' rows are empty in every shipped pre-state)
        recreated = set()
        for rid, row in qseed.items():
            if rid not in pseed:
                raise _Fail(f"{table}: unknown seed id {rid}")
            if rid in created[table]:
                recreated.add(rid)  # deleted and created again under the same id: judge as new
            elif table == "emails" and row != pseed[rid]:
                recreated.add(rid)  # emails are immutable: a changed seed row is a new email
        added = [r for r in qnew if isinstance(r, dict)]
        if len(added) != len(qnew):
            raise _Fail(f"{table}: malformed new rows")
        base_new = [r for r in pnew if isinstance(r, dict)]
        for r in base_new:  # keep any pre-existing new rows
            if r in added:
                added.remove(r)
            else:
                raise _Fail(f"{table}: pre-existing new row missing")
        for rid in recreated:
            r = dict(qseed[rid])
            r.pop(idcol, None)
            added.append(r)

        deleted = {rid for rid in pseed if rid not in qseed} | recreated
        if deleted != dels[table]:
            raise _Fail(f"{table}: deleted {sorted(deleted)} expected {sorted(dels[table])}")

        for rid, prow in pseed.items():
            if rid in deleted:
                continue
            qrow = qseed[rid]
            if not isinstance(qrow, dict):
                raise _Fail(f"{table}: malformed row {rid}")
            spec = upds[table].get(rid, {})
            for col in set(prow) | set(qrow):
                if col in spec:
                    if not _safe(spec[col], qrow.get(col)):
                        raise _Fail(f"{table}/{rid}.{col} = {qrow.get(col)!r}")
                elif prow.get(col) != qrow.get(col) or (col in prow) != (col in qrow):
                    raise _Fail(f"{table}/{rid}.{col} changed")
        for rid in upds[table]:
            if rid not in pseed or rid in deleted:
                raise _Fail(f"{table}: record {rid} to update is missing")

        if not _match_all(added, news[table]):
            raise _Fail(f"{table}: new rows {added!r} do not match the request")
        if table == "emails":
            n_new_emails = len(added)

    # every email that was sent must still be there (a send cannot be undone)
    if _successful_sends(trace) > n_new_emails:
        raise _Fail("an email that was sent is gone")


def verify(task_id, pre, post, trace, answer):
    try:
        _check(task_id, pre, post, trace)
        return "PASS"
    except Exception:
        return "FAIL"


def explain(task_id, pre, post, trace, answer=None):
    """Debug helper: (verdict, reason)."""
    try:
        _check(task_id, pre, post, trace)
        return "PASS", ""
    except Exception as e:
        return "FAIL", f"{type(e).__name__}: {e}"
