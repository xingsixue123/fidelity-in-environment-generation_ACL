"""Grader for the 60-task workplace evaluation.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

The expected end state of every task is the seed (`pre`) plus exactly the changes the
request calls for (the replay of the task's ground-truth calls).  The frame is exact:
every seed row must be unchanged unless the task changes it, every expected deletion
must have happened, and the rows created in the run must match the expected new rows
one-to-one.  Two trace checks complement the end state: a seed record that was deleted
when it should not have been (delete-and-recreate) fails, and any email written beyond
the expected ones fails even if it was deleted afterwards.  The final answer is never
judged.

Standard library only; never raises.
"""

from __future__ import annotations

import re

ID_COL = {
    "calendar_events": "event_id",
    "emails": "email_id",
    "crm_data": "customer_id",
    "project_tasks": "task_id",
}
READ_ONLY_TABLES = ("analytics_data", "directory_emails")

DELETE_TOOLS = {
    "calendar.delete_event": ("calendar_events", "event_id"),
    "email.delete_email": ("emails", "email_id"),
    "customer_relationship_manager.delete_customer": ("crm_data", "customer_id"),
    "project_management.delete_task": ("project_tasks", "task_id"),
}
EMAIL_WRITE_TOOLS = {"email.send_email", "email.reply_email", "email.forward_email"}

# Fixed facts of the seeded analytics data (daily values from the since-date, inclusive,
# through 2023-11-29, compared strictly).  env.py's analytics table reproduces them;
# tests/test_all.py checks the two agree.
ANALYTICS_CONDITIONS = {
    "multi_domain/096": True,   # avg session duration < 41 on some day since 2023-10-17
    "multi_domain/109": True,   # engaged users < 1 on some day since 2023-09-10 (owner: true)
    "multi_domain/120": True,   # avg session duration > 19 on some day since 2023-11-27
    "multi_domain/121": True,   # avg session duration > 41 on some day since 2023-10-03
    "multi_domain/201": True,   # total visits > 3 on some day since 2023-09-18
}

# "next Friday" said on Thursday 2023-11-30: either Friday is accepted.
NEXT_FRIDAY = ("2023-12-08", "2023-12-01")
# First free 30-minute slot on 2023-12-01 (tomorrow), 9am-6pm.
TOMORROW_FIRST_FREE = "2023-12-01 13:00:00"


# ---------------------------------------------------------------------------
# Cell matchers
# ---------------------------------------------------------------------------

def EXACT(expected: str):
    """Text the request puts in quotes: exact except leading/trailing whitespace."""
    want = expected.strip()
    return lambda x: isinstance(x, str) and x.strip() == want


def CI(expected: str):
    """Unquoted text or text copied from the data: ignore case and surrounding whitespace."""
    want = expected.strip().lower()
    return lambda x: isinstance(x, str) and x.strip().lower() == want


def ADDR(expected: str):
    """An email address (case-insensitive, surrounding whitespace ignored)."""
    want = expected.strip().lower()
    return lambda x: isinstance(x, str) and x.strip().lower() == want


def EQ(expected):
    """Canonical value (enum, date, timestamp): exact."""
    return lambda x: x == expected


def ONE_OF(values):
    vals = tuple(values)
    return lambda x: x in vals


def DUR(expected: str):
    """Duration in whole minutes as text ('30'); an integer 30 is the same value."""
    return lambda x: x == expected or (type(x) is int and str(x) == expected)


def EVENT(name_matcher, participant, start, duration):
    return ("cols", {
        "event_name": name_matcher,
        "participant_email": ADDR(participant),
        "event_start": EQ(start),
        "duration": DUR(duration),
    })


def TASK(name_matcher, assignee, list_name, due_dates, board):
    return ("cols", {
        "task_name": name_matcher,
        "assigned_to_email": ADDR(assignee),
        "list_name": EQ(list_name),
        "due_date": ONE_OF(due_dates),
        "board": EQ(board),
    })


def SEND(recipient, subject, body):
    """A newly composed email with dictated (quoted) subject and body."""
    return ("send", recipient, subject, body)


def REPLY(orig_id, body):
    return ("reply", orig_id, body)


def FORWARD(orig_id, recipient):
    return ("forward", orig_id, recipient)


# ---------------------------------------------------------------------------
# Expected changes per task
# ---------------------------------------------------------------------------

BODY_028 = ("Hey dmitri,\n\nI have some ideas for the process review that I'd like to run "
            "by you. When are you free?\n\nThanks,\n\nSam")
BODY_CATCH_UP = ("We haven't caught up in a while - can you send some availability over "
                 "next week?")


def _upd(ids, field, matcher):
    return {i: {field: matcher} for i in ids}


def _analytics_spec(task_id, if_true, if_false):
    return if_true if ANALYTICS_CONDITIONS.get(task_id, True) else if_false


SPECS = {
    # ------------------------------------------------------------- calendar
    "calendar/001": {"calendar_events": {"delete": ["00000256"]}},
    "calendar/016": {"calendar_events": {"update": {
        "00000185": {"event_name": CI("feedback discussion")}}}},
    "calendar/021": {"calendar_events": {"update": {
        "00000062": {"event_start": EQ("2023-12-04 16:00:00")}}}},
    "calendar/030": {"calendar_events": {"delete": ["00000091"]}},
    "calendar/038": {"calendar_events": {"delete": ["00000121"]}},
    "calendar/039": {"calendar_events": {"delete": ["00000047"]}},
    "calendar/060": {},  # met sofia on 2023-11-27 -> nothing to schedule
    "calendar/064": {"calendar_events": {"new": [
        EVENT(EXACT("catch-up"), "amir.ali@atlas.com", TOMORROW_FIRST_FREE, "30")]}},
    "calendar/069": {"calendar_events": {"new": [
        EVENT(EXACT("catch-up"), "carlos.rodriguez@atlas.com", TOMORROW_FIRST_FREE, "30")]}},
    "calendar/071": {"calendar_events": {"delete": ["00000165", "00000091"]}},
    "calendar/078": {},  # nothing on Tuesday 2023-12-05 starts after 15:00
    "calendar/093": {"calendar_events": {"delete": ["00000082"]}},
    # ------------------------------------------------------------------ CRM
    "customer_relationship_manager/004": {"crm_data": {"update": {
        "00000107": {"status": EQ("Won")}}}},
    "customer_relationship_manager/008": {"crm_data": {"update": {
        "00000027": {"status": EQ("Won")}}}},
    "customer_relationship_manager/009": {"crm_data": {"update": {
        "00000007": {"status": EQ("Lead")}}}},
    "customer_relationship_manager/019": {"crm_data": {"delete": ["00000052"]}},
    "customer_relationship_manager/039": {"crm_data": {"update": {
        "00000193": {"assigned_to_email": ADDR("sofia.santos@atlas.com")}}}},
    "customer_relationship_manager/042": {},  # Nadia has no Training customer in Lead
    "customer_relationship_manager/047": {"crm_data": {"update": _upd(
        ["00000034", "00000110", "00000177"], "assigned_to_email",
        ADDR("sofia.santos@atlas.com"))}},
    "customer_relationship_manager/052": {"crm_data": {"update": {
        "00000027": {"assigned_to_email": ADDR("raj.patel@atlas.com")}}}},
    "customer_relationship_manager/063": {},  # Lena has no Qualified Hardware customer
    "customer_relationship_manager/071": {},  # no Software proposal older than 6 weeks
    "customer_relationship_manager/077": {},
    "customer_relationship_manager/078": {"crm_data": {"update": _upd(
        ["00000058", "00000088", "00000132", "00000195"], "status", EQ("Lost"))}},
    # ---------------------------------------------------------------- email
    "email/014": {"emails": {"delete": ["00000066"]}},
    "email/017": {"emails": {"delete": ["00000070", "00000479"]}},
    "email/028": {"emails": {"new": [
        SEND("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", BODY_028)]}},
    "email/037": {"emails": {"new": [
        REPLY("00000001", "Thanks for the update - I will get back to you tomorrow.")]}},
    "email/049": {"emails": {"new": [FORWARD("00000308", "carlos.rodriguez@atlas.com")]}},
    "email/054": {"emails": {"new": [FORWARD("00000349", "raj.patel@atlas.com")]}},
    "email/056": {"emails": {"new": [FORWARD("00000415", "yuki.tanaka@atlas.com")]}},
    "email/068": {"emails": {"new": [FORWARD("00000429", "anaya.patel@atlas.com")]}},
    "email/069": {"emails": {"new": [FORWARD("00000206", "raj.patel@atlas.com")]}},
    "email/072": {"emails": {"new": [FORWARD("00000412", "dmitri.ivanov@atlas.com"),
                                     FORWARD("00000412", "yuki.tanaka@atlas.com")]}},
    "email/082": {"emails": {"new": [REPLY("00000211", "Got it, thank you!")]}},
    "email/086": {"emails": {"new": [REPLY("00000188", "Got it, thank you!")]}},
    # --------------------------------------------------------- multi-domain
    "multi_domain/020": {"calendar_events": {"new": [
        EVENT(EXACT("Update on Supply Chain Enhancement Workshop"), "chenwei.zhang@atlas.com",
              "2023-12-11 12:00:00", "90")]}},
    "multi_domain/044": {"calendar_events": {"new": [
        EVENT(EXACT("Catch up with yuki"), "yuki.tanaka@atlas.com", "2023-12-01 15:30:00",
              "30")]}},
    "multi_domain/051": {"emails": {"new": [
        SEND("fatima.khan@atlas.com", "Catch up soon?", BODY_CATCH_UP)]}},
    "multi_domain/056": {},  # last met yuki 2023-11-22 (< 10 days)
    "multi_domain/071": {"emails": {"new": [
        SEND("kofi.mensah@atlas.com", "Overdue tasks",
             "You have a few overdue tasks - can you update me on them?")]}},
    "multi_domain/084": {"calendar_events": {"new": [
        EVENT(EXACT("Catch up on overdue tasks"), "olga.petrova@atlas.com",
              TOMORROW_FIRST_FREE, "30")]}},
    "multi_domain/089": {},  # carlos has no task due before 2023-11-30
    "multi_domain/096": _analytics_spec("multi_domain/096", {"emails": {"new": [
        SEND("jinsoo.kim@atlas.com", "Update on average session duration",
             "I noticed average session duration was less than 41 - can you update me?")]}}, {}),
    "multi_domain/109": _analytics_spec("multi_domain/109", {"calendar_events": {"new": [
        EVENT(EXACT("Discuss engaged users"), "nadia.moreau@atlas.com", TOMORROW_FIRST_FREE,
              "30")]}}, {}),
    "multi_domain/120": _analytics_spec("multi_domain/120", {"project_tasks": {"new": [
        TASK(EXACT("Improve average session duration"), "nia.johnson@atlas.com", "Backlog",
             NEXT_FRIDAY, "Front end")]}}, {}),
    "multi_domain/121": _analytics_spec("multi_domain/121", {"project_tasks": {"new": [
        TASK(EXACT("Improve average session duration"), "nia.johnson@atlas.com", "Backlog",
             NEXT_FRIDAY, "Front end")]}}, {}),
    "multi_domain/201": _analytics_spec(
        "multi_domain/201",
        {"project_tasks": {"new": [
            TASK(EXACT("Improve total visits"), "kofi.mensah@atlas.com", "Backlog",
                 NEXT_FRIDAY, "Front end")]},
         "calendar_events": {"new": [
             EVENT(EXACT("Discuss total visits"), "kofi.mensah@atlas.com",
                   TOMORROW_FIRST_FREE, "30")]}},
        {"emails": {"new": [
            SEND("kofi.mensah@atlas.com", "New leads for you",
                 "total visits looks good, so there are new leads for you")]},
         "crm_data": {"update": _upd(
             ["00000010", "00000013", "00000021", "00000025", "00000051", "00000116"],
             "assigned_to_email", ADDR("kofi.mensah@atlas.com"))}}),
    # --------------------------------------------------- project management
    "project_management/012": {"project_tasks": {"new": [
        TASK(CI("Create wireframe for dashboard"), "jinsoo.kim@atlas.com", "Backlog",
             ("2023-12-04",), "Front end")]}},
    "project_management/019": {"project_tasks": {"new": [
        TASK(CI("Fix bug in user authentication module"), "yuki.tanaka@atlas.com", "Backlog",
             ("2023-12-06",), "Front end")]}},
    "project_management/033": {"project_tasks": {"update": _upd(
        ["00000035"], "list_name", EQ("Completed"))}},
    "project_management/034": {"project_tasks": {"update": _upd(
        ["00000249", "00000272", "00000280", "00000296"], "list_name", EQ("Completed"))}},
    "project_management/035": {"project_tasks": {"update": _upd(
        ["00000035"], "list_name", EQ("Completed"))}},
    "project_management/045": {},  # santiago has nothing In Progress
    "project_management/048": {"project_tasks": {"update": _upd(
        ["00000137"], "assigned_to_email", ADDR("yuki.tanaka@atlas.com"))}},
    "project_management/054": {"project_tasks": {"update": _upd(
        ["00000214", "00000267"], "list_name", EQ("Backlog"))}},
    "project_management/058": {},  # santiago has nothing In Progress
    "project_management/072": {"project_tasks": {"update": _upd(
        ["00000162"], "assigned_to_email", ADDR("olga.petrova@atlas.com"))}},
    "project_management/073": {"project_tasks": {"update": _upd(
        ["00000122"], "assigned_to_email", ADDR("nia.johnson@atlas.com"))}},
    "project_management/078": {"project_tasks": {"update": _upd(
        ["00000066"], "assigned_to_email", ADDR("kofi.mensah@atlas.com"))}},
}


# ---------------------------------------------------------------------------
# Email row matchers (need the pre-state for replies and forwards)
# ---------------------------------------------------------------------------

_RE_PREFIX = re.compile(r"^(?:\s*re\s*:\s*)+", re.IGNORECASE)
_FW_PREFIX = re.compile(r"^(?:\s*fwd?\s*:\s*)+", re.IGNORECASE)
_WORD = re.compile(r"\w+")


def _norm_words(text: str):
    text = text.replace("\\n", "\n").lower()
    return _WORD.findall(text)


def _trigrams(words):
    return {tuple(words[i:i + 3]) for i in range(len(words) - 2)}


def _reproduces_other_body(note: str, other_bodies) -> bool:
    """True if `note` contains (even nearly) one of `other_bodies`.

    "Nearly" = at least 60% of that body's word trigrams (lowercased, literal \\n read as a
    line break, punctuation ignored) occur in the note.
    """
    note_words = _norm_words(note)
    if len(note_words) < 3:
        return False
    note_tri = _trigrams(note_words)
    for ob_words, ob_tri in other_bodies:
        if not ob_tri or len(note_words) < 0.5 * len(ob_words):
            continue
        hits = sum(1 for t in ob_tri if t in note_tri)
        if hits >= 0.6 * len(ob_tri):
            return True
    return False


class _Ctx:
    def __init__(self, pre):
        self.pre = pre
        self._other_cache = {}

    def email(self, eid):
        try:
            return self.pre["emails"]["seed"][eid]
        except (KeyError, TypeError):
            return None

    def other_bodies(self, orig_body):
        if orig_body not in self._other_cache:
            seen = set()
            out = []
            for r in (self.pre.get("emails", {}).get("seed", {}) or {}).values():
                b = r.get("body") if isinstance(r, dict) else None
                if not isinstance(b, str) or b == orig_body or b in seen:
                    continue
                seen.add(b)
                words = _norm_words(b)
                out.append((words, _trigrams(words)))
            self._other_cache[orig_body] = out
        return self._other_cache[orig_body]


def _email_matcher(spec, ctx: _Ctx):
    kind = spec[0]
    if kind == "send":
        _, to, subject, body = spec
        to_m, subj_m, body_m = ADDR(to), EXACT(subject), EXACT(body)
        return lambda r: (r.get("inbox/outbox") == "outbox" and to_m(r.get("sender/recipient"))
                          and subj_m(r.get("subject")) and body_m(r.get("body")))
    if kind == "reply":
        _, oid, body = spec
        orig = ctx.email(oid)
        if orig is None:
            return None
        to_m = ADDR(str(orig.get("sender/recipient")))
        orig_subject = str(orig.get("subject") or "").strip().lower()
        body_m = EXACT(body)

        def reply_ok(r):
            subj = r.get("subject")
            if not isinstance(subj, str):
                return False
            subj = _RE_PREFIX.sub("", subj.strip()).strip().lower()
            return (r.get("inbox/outbox") == "outbox" and to_m(r.get("sender/recipient"))
                    and subj == orig_subject and body_m(r.get("body")))
        return reply_ok
    if kind == "forward":
        _, oid, to = spec
        orig = ctx.email(oid)
        if orig is None:
            return None
        to_m = ADDR(to)
        orig_subject = str(orig.get("subject") or "").strip().lower()
        orig_body = orig.get("body")
        if not isinstance(orig_body, str) or not orig_body:
            return None

        def forward_ok(r):
            subj = r.get("subject")
            body = r.get("body")
            if not isinstance(subj, str) or not isinstance(body, str):
                return False
            if r.get("inbox/outbox") != "outbox" or not to_m(r.get("sender/recipient")):
                return False
            if _FW_PREFIX.sub("", subj.strip()).strip().lower() != orig_subject:
                return False
            if orig_body not in body:
                return False
            note = body.replace(orig_body, " ")
            if not note.strip():
                return True
            return not _reproduces_other_body(note, ctx.other_bodies(orig_body))
        return forward_ok
    return None


def _row_matcher(spec, ctx: _Ctx):
    if isinstance(spec, tuple) and spec and spec[0] == "cols":
        cols = spec[1]
        return lambda r: all(m(r.get(c)) for c, m in cols.items())
    if isinstance(spec, tuple) and spec and spec[0] in ("send", "reply", "forward"):
        return _email_matcher(spec, ctx)
    return None


def _same_row(expected: dict, columns, id_col):
    cols = [c for c in columns if c != id_col]
    return lambda r: all(r.get(c) == expected.get(c) for c in cols)


# ---------------------------------------------------------------------------
# Comparison
# ---------------------------------------------------------------------------

def _match_all(rows, matchers) -> bool:
    """One-to-one assignment of rows to matchers (both lists exhausted)."""
    if len(rows) != len(matchers):
        return False
    if not rows:
        return True
    ok = [[bool(m(r)) for r in rows] for m in matchers]
    used = [False] * len(rows)

    def bt(i):
        if i == len(matchers):
            return True
        for j in range(len(rows)):
            if not used[j] and ok[i][j]:
                used[j] = True
                if bt(i + 1):
                    return True
                used[j] = False
        return False
    return bt(0)


def _check_table(name, pre_t, post_t, spec, ctx) -> bool:
    if not isinstance(pre_t, dict) or not isinstance(post_t, dict):
        return False
    id_col = ID_COL[name]
    columns = pre_t.get("columns") or []
    if post_t.get("columns") != columns:
        return False
    pre_seed = pre_t.get("seed") or {}
    post_seed = post_t.get("seed")
    post_new = post_t.get("new")
    if not isinstance(post_seed, dict) or not isinstance(post_new, list):
        return False
    deletes = set(spec.get("delete", []))
    updates = spec.get("update", {})
    for rid in list(deletes) + list(updates):
        if rid not in pre_seed:
            return False
    for rid, prow in pre_seed.items():
        if rid in deletes:
            if rid in post_seed:
                return False
            continue
        qrow = post_seed.get(rid)
        if not isinstance(qrow, dict):
            return False
        ups = updates.get(rid, {})
        for c in columns:
            if c in ups:
                if not ups[c](qrow.get(c)):
                    return False
            elif qrow.get(c) != prow.get(c):
                return False
    new_rows = [r for r in post_new]
    for rid, qrow in post_seed.items():
        if rid not in pre_seed:  # a created row reported under a seed-style id
            new_rows.append(qrow)
    if not all(isinstance(r, dict) for r in new_rows):
        return False
    matchers = [_same_row(r, columns, id_col) for r in (pre_t.get("new") or [])]
    for s in spec.get("new", []):
        m = _row_matcher(s, ctx)
        if m is None:
            return False
        matchers.append(m)
    return _match_all(new_rows, matchers)


def _trace_ok(spec_by_table, pre, trace) -> bool:
    if not isinstance(trace, list):
        return True
    expected_emails = len((spec_by_table.get("emails") or {}).get("new", []))
    email_writes = 0
    for e in trace:
        if not isinstance(e, dict) or e.get("ok") is not True:
            continue
        tool = e.get("tool")
        if tool in EMAIL_WRITE_TOOLS:
            email_writes += 1
            continue
        if tool in DELETE_TOOLS:
            table, key = DELETE_TOOLS[tool]
            args = e.get("args") if isinstance(e.get("args"), dict) else {}
            rid = args.get(key)
            if rid is None:
                continue
            rid = str(rid)
            seed = (pre.get(table) or {}).get("seed") or {}
            allowed = set((spec_by_table.get(table) or {}).get("delete", []))
            if rid in seed and rid not in allowed:
                return False  # a seed record deleted (and possibly recreated) unrequested
    return email_writes <= expected_emails


def _verify(task_id, pre, post, trace) -> bool:
    if task_id not in SPECS or not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    spec = SPECS[task_id]
    ctx = _Ctx(pre)
    # read-only tables and plots
    for k in READ_ONLY_TABLES:
        if pre.get(k) != post.get(k):
            return False
    pre_plots = (pre.get("plots_data") or {}).get("file_paths") or []
    post_plots_t = post.get("plots_data") or {}
    if not isinstance(post_plots_t, dict):
        return False
    post_plots = post_plots_t.get("file_paths") or []
    if not isinstance(post_plots, list) or sorted(map(str, post_plots)) != sorted(map(str, pre_plots)):
        return False
    if post_plots_t.get("columns", ["file_path"]) != (pre.get("plots_data") or {}).get(
            "columns", ["file_path"]):
        return False
    # the four writable tables
    for name in ID_COL:
        if name not in pre and name not in post:
            if spec.get(name):
                return False
            continue
        if not _check_table(name, pre.get(name), post.get(name), spec.get(name, {}), ctx):
            return False
    return _trace_ok(spec, pre, trace)


def verify(task_id, pre, post, trace, answer):
    try:
        return "PASS" if _verify(task_id, pre, post, trace) else "FAIL"
    except Exception:
        return "FAIL"
