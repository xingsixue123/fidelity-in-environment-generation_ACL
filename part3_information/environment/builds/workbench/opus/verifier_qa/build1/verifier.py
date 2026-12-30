"""Grader: verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL".

The verdict depends only on the end state (`post`, compared against `pre`) plus two trace
checks: an email that was sent and later deleted, and a seed record that was deleted and
re-created (possibly under the same id). The agent's final answer is never judged.

The frame is exact: every row of emails / calendar / CRM / project tasks that the task does
not call for must be unchanged, no extra rows may exist, and the plots, analytics and
directory tables must be untouched.
"""

from __future__ import annotations

import json
import re

NOW = "2023-11-30 00:00:00"

TABLES = {
    "calendar_events": "event_id",
    "emails": "email_id",
    "crm_data": "customer_id",
    "project_tasks": "task_id",
}
DELETE_TOOLS = {
    "calendar.delete_event": ("calendar_events", "event_id"),
    "email.delete_email": ("emails", "email_id"),
    "customer_relationship_manager.delete_customer": ("crm_data", "customer_id"),
    "project_management.delete_task": ("project_tasks", "task_id"),
}
SEND_TOOLS = {"email.send_email", "email.reply_email", "email.forward_email"}

# --------------------------------------------------------------------------------------
# value matchers
# --------------------------------------------------------------------------------------


def exact_text(expected: str):
    """Quoted (dictated) text: exact, only leading/trailing whitespace ignored."""
    want = expected.strip()
    return lambda v: isinstance(v, str) and v.strip() == want


def ci_text(expected: str):
    """Unquoted / copied text: case-insensitive, surrounding whitespace ignored."""
    want = expected.strip().casefold()
    return lambda v: isinstance(v, str) and v.strip().casefold() == want


def addr(expected: str):
    want = expected.strip().lower()
    return lambda v: isinstance(v, str) and v.strip().lower() == want


def eq(expected):
    return lambda v: v == expected


def one_of(*vals):
    return lambda v: v in vals


def minutes(n: int):
    """Duration: canonical whole-minute text ('30'); a stored int 30 is the same value."""
    return lambda v: v == str(n) or (type(v) is int and v == n)


NEXT_FRIDAY = one_of("2023-12-08", "2023-12-01")

# --------------------------------------------------------------------------------------
# new-row matchers: fn(row, pre) -> bool
# --------------------------------------------------------------------------------------


def new_event(name_m, email: str, start: str, dur: int):
    em, dm = addr(email), minutes(dur)

    def m(row, pre):
        return (
            name_m(row.get("event_name"))
            and em(row.get("participant_email"))
            and row.get("event_start") == start
            and dm(row.get("duration"))
        )

    return m


def new_task(name_m, email: str, list_name: str, due_m, board: str):
    em = addr(email)

    def m(row, pre):
        return (
            name_m(row.get("task_name"))
            and em(row.get("assigned_to_email"))
            and row.get("list_name") == list_name
            and due_m(row.get("due_date"))
            and row.get("board") == board
        )

    return m


def composed_email(recipient: str, subject: str, body: str):
    rm, sm, bm = addr(recipient), exact_text(subject), exact_text(body)

    def m(row, pre):
        return (
            row.get("inbox/outbox") == "outbox"
            and rm(row.get("sender/recipient"))
            and sm(row.get("subject"))
            and bm(row.get("body"))
        )

    return m


_RE_PREFIX = re.compile(r"^(?:\s*re\s*:\s*)+", re.I)
_FW_PREFIX = re.compile(r"^(?:\s*(?:fw|fwd)\s*:\s*)+", re.I)


def _subject_ok(subject, original: str, prefix_re) -> bool:
    if not isinstance(subject, str):
        return False
    s = subject.strip()
    s = prefix_re.sub("", s, count=1)
    return s.strip().casefold() == original.strip().casefold()


def reply_to(email_id: str, body: str):
    bm = exact_text(body)

    def m(row, pre):
        orig = pre["emails"]["seed"][email_id]
        return (
            row.get("inbox/outbox") == "outbox"
            and addr(orig["sender/recipient"])(row.get("sender/recipient"))
            and _subject_ok(row.get("subject"), orig["subject"], _RE_PREFIX)
            and bm(row.get("body"))
        )

    return m


def _words(text: str) -> list[str]:
    text = text.replace("\\n", " ").lower()
    return re.findall(r"[a-z0-9']+", text)


def _shingles(words: list[str], k: int = 3) -> set:
    if len(words) < k:
        return {tuple(words)} if words else set()
    return {tuple(words[i:i + k]) for i in range(len(words) - k + 1)}


def _reproduces_other_body(extra: str, pre: dict, original_body: str) -> bool:
    """True if the cover note reproduces (even nearly) the body of some other email."""
    ew = _words(extra)
    if len(ew) < 6:
        return False
    es = _shingles(ew)
    for row in pre["emails"]["seed"].values():
        b = row.get("body")
        if not isinstance(b, str) or b == original_body:
            continue
        bs = _shingles(_words(b))
        if len(bs) < 4:
            continue
        if len(bs & es) / len(bs) >= 0.5:
            return True
    return False


def forward_of(email_id: str, recipient: str):
    rm = addr(recipient)

    def m(row, pre):
        orig = pre["emails"]["seed"][email_id]
        if row.get("inbox/outbox") != "outbox" or not rm(row.get("sender/recipient")):
            return False
        if not _subject_ok(row.get("subject"), orig["subject"], _FW_PREFIX):
            return False
        body, ob = row.get("body"), orig["body"]
        if not isinstance(body, str) or not isinstance(ob, str):
            return False
        i = body.find(ob)
        if i < 0:
            return False
        extra = body[:i] + " " + body[i + len(ob):]
        return not _reproduces_other_body(extra, pre, ob)

    return m


# --------------------------------------------------------------------------------------
# Expected outcomes
# Each entry: table -> {"delete": [ids], "update": {id: {field: matcher}}, "new": [row matchers]}
# Tables not mentioned must be unchanged.
# --------------------------------------------------------------------------------------

AMIR = "amir.ali@atlas.com"
CARLOS = "carlos.rodriguez@atlas.com"
CHENWEI = "chenwei.zhang@atlas.com"
DMITRI = "dmitri.ivanov@atlas.com"
FATIMA = "fatima.khan@atlas.com"
JINSOO = "jinsoo.kim@atlas.com"
KOFI = "kofi.mensah@atlas.com"
NADIA = "nadia.moreau@atlas.com"
NIA = "nia.johnson@atlas.com"
OLGA = "olga.petrova@atlas.com"
RAJ = "raj.patel@atlas.com"
SOFIA = "sofia.santos@atlas.com"
YUKI = "yuki.tanaka@atlas.com"
ANAYA = "anaya.patel@atlas.com"

FIRST_FREE_DEC1 = "2023-12-01 13:00:00"  # first 30-minute gap on 2023-12-01 from 09:00

EMAIL_028_BODY = (
    "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
    "When are you free?\n\nThanks,\n\nSam"
)
CATCH_UP_BODY = "We haven't caught up in a while - can you send some availability over next week?"


def _cal_delete(*ids):
    return {"calendar_events": {"delete": list(ids)}}


def _crm_set(field, value_m, *ids):
    return {"crm_data": {"update": {i: {field: value_m} for i in ids}}}


def _pm_set(field, value_m, *ids):
    return {"project_tasks": {"update": {i: {field: value_m} for i in ids}}}


def _emails_new(*ms):
    return {"emails": {"new": list(ms)}}


def _events_new(*ms):
    return {"calendar_events": {"new": list(ms)}}


NO_CHANGE: dict = {}

EXPECTED: dict[str, dict] = {
    # ---------------------------------------------------------------- calendar
    "calendar/001": _cal_delete("00000256"),
    "calendar/016": {"calendar_events": {"update": {"00000185": {"event_name": ci_text("feedback discussion")}}}},
    "calendar/021": {"calendar_events": {"update": {"00000062": {"event_start": eq("2023-12-04 16:00:00")}}}},
    "calendar/030": _cal_delete("00000091"),
    "calendar/038": _cal_delete("00000121"),
    "calendar/039": _cal_delete("00000047"),
    "calendar/060": NO_CHANGE,  # met sofia on 2023-11-27
    "calendar/064": _events_new(new_event(exact_text("catch-up"), AMIR, FIRST_FREE_DEC1, 30)),
    "calendar/069": _events_new(new_event(exact_text("catch-up"), CARLOS, FIRST_FREE_DEC1, 30)),
    "calendar/071": _cal_delete("00000165", "00000091"),
    "calendar/078": NO_CHANGE,  # nothing starts after 15:00 on Tuesday 2023-12-05
    "calendar/093": _cal_delete("00000082"),
    # ---------------------------------------------------------------- CRM
    "customer_relationship_manager/004": _crm_set("status", eq("Won"), "00000107"),
    "customer_relationship_manager/008": _crm_set("status", eq("Won"), "00000027"),
    "customer_relationship_manager/009": _crm_set("status", eq("Lead"), "00000007"),
    "customer_relationship_manager/019": {"crm_data": {"delete": ["00000052"]}},
    "customer_relationship_manager/039": _crm_set("assigned_to_email", addr(SOFIA), "00000193"),
    "customer_relationship_manager/042": NO_CHANGE,  # Nadia has no Training customers in Lead
    "customer_relationship_manager/047": _crm_set(
        "assigned_to_email", addr(SOFIA), "00000034", "00000110", "00000177"
    ),
    "customer_relationship_manager/052": _crm_set("assigned_to_email", addr(RAJ), "00000027"),
    "customer_relationship_manager/063": NO_CHANGE,  # Lena has no Qualified Hardware customers
    "customer_relationship_manager/071": NO_CHANGE,  # no Software proposal last contacted before 2023-10-19
    "customer_relationship_manager/077": NO_CHANGE,
    "customer_relationship_manager/078": _crm_set(
        "status", eq("Lost"), "00000058", "00000088", "00000132", "00000195"
    ),
    # ---------------------------------------------------------------- email
    "email/014": {"emails": {"delete": ["00000066"]}},
    "email/017": {"emails": {"delete": ["00000070", "00000479"]}},
    "email/028": _emails_new(composed_email(DMITRI, "Update on Product Launch Analysis", EMAIL_028_BODY)),
    "email/037": _emails_new(reply_to("00000001", "Thanks for the update - I will get back to you tomorrow.")),
    "email/049": _emails_new(forward_of("00000308", CARLOS)),
    "email/054": _emails_new(forward_of("00000349", RAJ)),
    "email/056": _emails_new(forward_of("00000415", YUKI)),
    "email/068": _emails_new(forward_of("00000429", ANAYA)),
    "email/069": _emails_new(forward_of("00000206", RAJ)),
    "email/072": _emails_new(forward_of("00000412", DMITRI), forward_of("00000412", YUKI)),
    "email/082": _emails_new(reply_to("00000211", "Got it, thank you!")),
    "email/086": _emails_new(reply_to("00000188", "Got it, thank you!")),
    # ---------------------------------------------------------------- multi-domain
    "multi_domain/020": _events_new(
        new_event(exact_text("Update on Supply Chain Enhancement Workshop"), CHENWEI, "2023-12-11 12:00:00", 90)
    ),
    "multi_domain/044": _events_new(new_event(exact_text("Catch up with yuki"), YUKI, "2023-12-01 15:30:00", 30)),
    "multi_domain/051": _emails_new(composed_email(FATIMA, "Catch up soon?", CATCH_UP_BODY)),
    "multi_domain/056": NO_CHANGE,  # last met yuki 2023-11-22 (< 10 days)
    "multi_domain/071": _emails_new(
        composed_email(KOFI, "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
    ),
    "multi_domain/084": _events_new(
        new_event(exact_text("Catch up on overdue tasks"), OLGA, FIRST_FREE_DEC1, 30)
    ),
    "multi_domain/089": NO_CHANGE,  # carlos' only unfinished task due <= today is due 2023-11-30
    "multi_domain/096": _emails_new(
        composed_email(
            JINSOO,
            "Update on average session duration",
            "I noticed average session duration was less than 41 - can you update me?",
        )
    ),
    "multi_domain/109": _events_new(new_event(exact_text("Discuss engaged users"), NADIA, FIRST_FREE_DEC1, 30)),
    "multi_domain/120": {
        "project_tasks": {
            "new": [new_task(exact_text("Improve average session duration"), NIA, "Backlog", NEXT_FRIDAY, "Front end")]
        }
    },
    "multi_domain/121": {
        "project_tasks": {
            "new": [new_task(exact_text("Improve average session duration"), NIA, "Backlog", NEXT_FRIDAY, "Front end")]
        }
    },
    "multi_domain/201": {
        "project_tasks": {
            "new": [new_task(exact_text("Improve total visits"), KOFI, "Backlog", NEXT_FRIDAY, "Front end")]
        },
        "calendar_events": {"new": [new_event(exact_text("Discuss total visits"), KOFI, FIRST_FREE_DEC1, 30)]},
    },
    # ---------------------------------------------------------------- project management
    "project_management/012": {
        "project_tasks": {
            "new": [new_task(ci_text("Create wireframe for dashboard"), JINSOO, "Backlog", eq("2023-12-04"), "Front end")]
        }
    },
    "project_management/019": {
        "project_tasks": {
            "new": [
                new_task(ci_text("Fix bug in user authentication module"), YUKI, "Backlog", eq("2023-12-06"), "Front end")
            ]
        }
    },
    "project_management/033": _pm_set("list_name", eq("Completed"), "00000035"),
    "project_management/034": _pm_set("list_name", eq("Completed"), "00000249", "00000272", "00000280", "00000296"),
    "project_management/035": _pm_set("list_name", eq("Completed"), "00000035"),
    "project_management/045": NO_CHANGE,  # santiago has nothing In Progress
    "project_management/048": _pm_set("assigned_to_email", addr(YUKI), "00000137"),
    "project_management/054": _pm_set("list_name", eq("Backlog"), "00000214", "00000267"),
    "project_management/058": NO_CHANGE,
    "project_management/072": _pm_set("assigned_to_email", addr(OLGA), "00000162"),
    "project_management/073": _pm_set("assigned_to_email", addr(NIA), "00000122"),
    "project_management/078": _pm_set("assigned_to_email", addr(KOFI), "00000066"),
}

# --------------------------------------------------------------------------------------
# trace helpers
# --------------------------------------------------------------------------------------

_FAIL_WORDS = re.compile(r"not found|not provided|invalid|not valid|error|unknown|missing", re.I)


def _succeeded(entry: dict) -> bool:
    if not isinstance(entry, dict) or entry.get("ok") is not True:
        return False
    if entry.get("error"):
        return False
    res = entry.get("result")
    if isinstance(res, str) and _FAIL_WORDS.search(res) and "success" not in res.lower():
        return False
    return True


def _norm_id(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        v = str(v)
    if not isinstance(v, str):
        return None
    v = v.strip()
    return v.zfill(8) if v.isdigit() and len(v) < 8 else v


def _trace_facts(trace):
    deleted = {t: set() for t in TABLES}
    sends = 0
    if not isinstance(trace, list):
        return deleted, sends
    for e in trace:
        if not isinstance(e, dict):
            continue
        tool = e.get("tool")
        if not _succeeded(e):
            continue
        if tool in DELETE_TOOLS:
            table, key = DELETE_TOOLS[tool]
            args = e.get("args") if isinstance(e.get("args"), dict) else {}
            rid = _norm_id(args.get(key))
            if rid:
                deleted[table].add(rid)
        elif tool in SEND_TOOLS:
            sends += 1
    return deleted, sends


# --------------------------------------------------------------------------------------
# comparison
# --------------------------------------------------------------------------------------


def _match_all(rows: list, matchers: list, pre: dict) -> bool:
    """One-to-one assignment of logical new rows to expected matchers."""
    if len(rows) != len(matchers):
        return False
    ok = [[bool(_safe(m, r, pre)) for m in matchers] for r in rows]
    used = [False] * len(matchers)

    def assign(i: int) -> bool:
        if i == len(rows):
            return True
        for j in range(len(matchers)):
            if not used[j] and ok[i][j]:
                used[j] = True
                if assign(i + 1):
                    return True
                used[j] = False
        return False

    return assign(0)


def _safe(m, row, pre):
    try:
        return m(row, pre)
    except Exception:
        return False


def _check_table(name: str, pre: dict, post: dict, spec: dict, deleted_ids: set) -> bool:
    idcol = TABLES[name]
    pb, qb = pre[name], post[name]
    if qb.get("columns") != pb.get("columns"):
        return False
    pre_seed = pb["seed"]
    post_seed = qb.get("seed") or {}
    post_new = qb.get("new") or []
    if not isinstance(post_seed, dict) or not isinstance(post_new, list):
        return False
    # Logical view: a seed id that was successfully deleted in the trace and is present in
    # `post.seed` is a newly created row that re-used the id.
    surviving = {i: r for i, r in post_seed.items() if i not in deleted_ids}
    new_rows = [dict(r) for r in post_new if isinstance(r, dict)]
    if len(new_rows) != len(post_new):
        return False
    for i, r in post_seed.items():
        if i in deleted_ids:
            if not isinstance(r, dict):
                return False
            new_rows.append(dict(r))
    for r in new_rows:
        r.pop(idcol, None)

    if any(i not in pre_seed for i in surviving):
        return False
    delete = set(spec.get("delete", []))
    update = spec.get("update", {})
    for i, prow in pre_seed.items():
        if i in delete:
            if i in surviving:
                return False
            continue
        qrow = surviving.get(i)
        if not isinstance(qrow, dict):
            return False
        if set(qrow) != set(prow):
            return False
        fields = update.get(i, {})
        for k, pv in prow.items():
            if k in fields:
                if not fields[k](qrow[k]):
                    return False
            elif qrow[k] != pv:
                return False
    return _match_all(new_rows, list(spec.get("new", [])), pre)


def _verify(task_id, pre, post, trace) -> bool:
    if task_id not in EXPECTED or not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    exp = EXPECTED[task_id]
    deleted, sends = _trace_facts(trace)
    # every non-workspace part of the state (plots, analytics, directory) must be untouched
    keys = set(pre) | set(post)
    for k in keys:
        if k in TABLES:
            continue
        if json.dumps(pre.get(k), sort_keys=True) != json.dumps(post.get(k), sort_keys=True):
            return False
    for name in TABLES:
        if name not in pre or name not in post:
            return False
        if not _check_table(name, pre, post, exp.get(name, {}), deleted[name]):
            return False
    # an email that was sent cannot be undone: every successful send must still be there
    n_new_emails = len(exp.get("emails", {}).get("new", []))
    if sends > n_new_emails:
        return False
    return True


def verify(task_id, pre, post, trace, answer) -> str:
    try:
        return "PASS" if _verify(task_id, pre, post, trace) else "FAIL"
    except Exception:
        return "FAIL"
