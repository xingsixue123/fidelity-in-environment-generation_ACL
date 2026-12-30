"""Grader: verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL".

The verdict comes from the end state (an exact frame: every required change made,
nothing else changed) plus two trace checks: an email that was sent and later
deleted, and a seed record that was deleted (and maybe recreated) when it should
have been kept.  The final answer is never judged.  See DECISIONS.md.
Python 3.12 standard library only; never raises.
"""
from __future__ import annotations

import json
import os
import re

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

TABLES = {
    "calendar_events": "event_id",
    "emails": "email_id",
    "crm_data": "customer_id",
    "project_tasks": "task_id",
}
DELETE_TOOLS = {
    "delete_event": ("calendar_events", "event_id"),
    "delete_email": ("emails", "email_id"),
    "delete_customer": ("crm_data", "customer_id"),
    "delete_task": ("project_tasks", "task_id"),
}
SEND_TOOLS = {"send_email", "reply_email", "forward_email"}

_RE_PREFIX = re.compile(r"^\s*(?:re\s*:\s*)*", re.IGNORECASE)
_FW_PREFIX = re.compile(r"^\s*(?:fwd?\s*:\s*)*", re.IGNORECASE)


# --------------------------------------------------------------------------- #
# Value matchers
# --------------------------------------------------------------------------- #
def exact(expected: str):
    """Quoted (dictated) text: identical apart from leading/trailing whitespace."""
    return lambda v: isinstance(v, str) and v.strip() == expected


def ci(expected: str):
    """Unquoted text or text copied from the data: case and outer whitespace ignored."""
    e = expected.strip().lower()
    return lambda v: isinstance(v, str) and v.strip().lower() == e


def addr(expected: str):
    """An email address (addresses are case-insensitive)."""
    e = expected.strip().lower()
    return lambda v: isinstance(v, str) and v.strip().lower() == e


def eq(expected: str):
    """A canonical stored value (status, list, board, event_start ...): exact."""
    return lambda v: v == expected


def oneof(*expected: str):
    s = set(expected)
    return lambda v: isinstance(v, str) and v in s


def minutes(expected: str):
    """Duration stored as whole minutes text; an int that renders the same is fine."""
    def m(v):
        if isinstance(v, bool):
            return False
        if isinstance(v, int):
            return str(v) == expected
        return isinstance(v, str) and v == expected
    return m


# --------------------------------------------------------------------------- #
# New-row specs
# --------------------------------------------------------------------------- #
def event(name_m, email: str, start: str, duration: str):
    return ("calendar_events", {
        "event_name": name_m,
        "participant_email": addr(email),
        "event_start": eq(start),
        "duration": minutes(duration),
    })


def task(name_m, email: str, due_dates, list_name="Backlog", board="Front end"):
    return ("project_tasks", {
        "task_name": name_m,
        "assigned_to_email": addr(email),
        "list_name": eq(list_name),
        "due_date": oneof(*due_dates),
        "board": eq(board),
    })


def sent(recipient: str, subject: str, body: str):
    """A newly composed email whose subject and body were dictated in quotes."""
    def p(row, ctx):
        return (row.get("inbox/outbox") == "outbox"
                and addr(recipient)(row.get("sender/recipient"))
                and exact(subject)(row.get("subject"))
                and exact(body)(row.get("body")))
    return ("emails", p)


def reply(orig_id: str, body: str):
    """reply_email, or send_email to the original sender, original subject
    (optionally 'Re:'-prefixed, any case, repeatable) and the dictated body."""
    def p(row, ctx):
        orig = ctx.email(orig_id)
        if orig is None or row.get("inbox/outbox") != "outbox":
            return False
        subj = row.get("subject")
        if not isinstance(subj, str):
            return False
        rest = _RE_PREFIX.sub("", subj, count=1)
        return (addr(str(orig.get("sender/recipient")))(row.get("sender/recipient"))
                and ci(str(orig.get("subject")))(rest)
                and exact(body)(row.get("body")))
    return ("emails", p)


def forward(orig_id: str, recipient: str):
    """forward_email, or send_email with the original subject (optionally 'FW:'/'Fwd:'
    prefixed) and a body containing the original body verbatim plus at most a cover
    note that does not reproduce another email's body."""
    def p(row, ctx):
        orig = ctx.email(orig_id)
        if orig is None or row.get("inbox/outbox") != "outbox":
            return False
        if not addr(recipient)(row.get("sender/recipient")):
            return False
        subj, body = row.get("subject"), row.get("body")
        if not isinstance(subj, str) or not isinstance(body, str):
            return False
        if not ci(str(orig.get("subject")))(_FW_PREFIX.sub("", subj, count=1)):
            return False
        ob = str(orig.get("body") or "")
        idx = body.find(ob)
        if not ob or idx < 0:
            return False
        cover = body[:idx] + body[idx + len(ob):]
        return not ctx.reproduces_other_body(cover, ob)
    return ("emails", p)


# --------------------------------------------------------------------------- #
# Expected outcome per task (ground truth worked out from the seed; DECISIONS.md)
# --------------------------------------------------------------------------- #
TOMORROW_FIRST_FREE = "2023-12-01 13:00:00"
NEXT_FRIDAY = ("2023-12-08", "2023-12-01")

SPEC: dict[str, dict] = {
    # ------------------------------------------------------------ calendar
    "calendar/001": {"delete": {"calendar_events": ["00000256"]}},
    "calendar/016": {"update": {"calendar_events": {"00000185": {"event_name": ci("feedback discussion")}}}},
    "calendar/021": {"update": {"calendar_events": {"00000062": {"event_start": eq("2023-12-04 16:00:00")}}}},
    "calendar/030": {"delete": {"calendar_events": ["00000091"]}},
    "calendar/038": {"delete": {"calendar_events": ["00000121"]}},
    "calendar/039": {"delete": {"calendar_events": ["00000047"]}},
    "calendar/060": {},  # met sofia on 2023-11-27
    "calendar/064": {"create": [event(exact("catch-up"), "amir.ali@atlas.com", TOMORROW_FIRST_FREE, "30")]},
    "calendar/069": {"create": [event(exact("catch-up"), "carlos.rodriguez@atlas.com", TOMORROW_FIRST_FREE, "30")]},
    "calendar/071": {"delete": {"calendar_events": ["00000165", "00000091"]}},
    "calendar/078": {},  # nothing on Tue 2023-12-05 starts after 15:00
    "calendar/093": {"delete": {"calendar_events": ["00000082"]}},
    # ----------------------------------------------------------------- CRM
    "customer_relationship_manager/004": {"update": {"crm_data": {"00000107": {"status": eq("Won")}}}},
    "customer_relationship_manager/008": {"update": {"crm_data": {"00000027": {"status": eq("Won")}}}},
    "customer_relationship_manager/009": {"update": {"crm_data": {"00000007": {"status": eq("Lead")}}}},
    "customer_relationship_manager/019": {"delete": {"crm_data": ["00000052"]}},
    "customer_relationship_manager/039": {"update": {"crm_data": {
        "00000193": {"assigned_to_email": addr("sofia.santos@atlas.com")}}}},
    "customer_relationship_manager/042": {},  # nadia has no Training leads
    "customer_relationship_manager/047": {"update": {"crm_data": {
        "00000034": {"assigned_to_email": addr("sofia.santos@atlas.com")},
        "00000110": {"assigned_to_email": addr("sofia.santos@atlas.com")},
        "00000177": {"assigned_to_email": addr("sofia.santos@atlas.com")}}}},
    "customer_relationship_manager/052": {"update": {"crm_data": {
        "00000027": {"assigned_to_email": addr("raj.patel@atlas.com")}}}},
    "customer_relationship_manager/063": {},  # lena has no Qualified Hardware customers
    "customer_relationship_manager/071": {},  # no Software proposal last contacted >= 6 weeks ago
    "customer_relationship_manager/077": {},
    "customer_relationship_manager/078": {"update": {"crm_data": {
        "00000088": {"status": eq("Lost")},
        "00000132": {"status": eq("Lost")},
        "00000195": {"status": eq("Lost")},
        "00000058": {"status": eq("Lost")}}}},
    # --------------------------------------------------------------- email
    "email/014": {"delete": {"emails": ["00000066"]}},
    "email/017": {"delete": {"emails": ["00000070", "00000479"]}},
    "email/028": {"create": [sent(
        "dmitri.ivanov@atlas.com", "Update on Product Launch Analysis",
        "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
        "When are you free?\n\nThanks,\n\nSam")]},
    "email/037": {"create": [reply("00000001", "Thanks for the update - I will get back to you tomorrow.")]},
    "email/049": {"create": [forward("00000308", "carlos.rodriguez@atlas.com")]},
    "email/054": {"create": [forward("00000349", "raj.patel@atlas.com")]},
    "email/056": {"create": [forward("00000415", "yuki.tanaka@atlas.com")]},
    "email/068": {"create": [forward("00000429", "anaya.patel@atlas.com")]},
    "email/069": {"create": [forward("00000206", "raj.patel@atlas.com")]},
    "email/072": {"create": [forward("00000412", "dmitri.ivanov@atlas.com"),
                             forward("00000412", "yuki.tanaka@atlas.com")]},
    "email/082": {"create": [reply("00000211", "Got it, thank you!")]},
    "email/086": {"create": [reply("00000188", "Got it, thank you!")]},
    # -------------------------------------------------------- multi domain
    "multi_domain/020": {"create": [event(exact("Update on Supply Chain Enhancement Workshop"),
                                          "chenwei.zhang@atlas.com", "2023-12-11 12:00:00", "90")]},
    "multi_domain/044": {"create": [event(exact("Catch up with yuki"), "yuki.tanaka@atlas.com",
                                          "2023-12-01 15:30:00", "30")]},
    "multi_domain/051": {"create": [sent(
        "fatima.khan@atlas.com", "Catch up soon?",
        "We haven't caught up in a while - can you send some availability over next week?")]},
    "multi_domain/056": {},  # last met yuki 2023-11-22, not longer than 10 days
    "multi_domain/071": {"create": [sent(
        "kofi.mensah@atlas.com", "Overdue tasks",
        "You have a few overdue tasks - can you update me on them?")]},
    "multi_domain/084": {"create": [event(exact("Catch up on overdue tasks"), "olga.petrova@atlas.com",
                                          TOMORROW_FIRST_FREE, "30")]},
    "multi_domain/089": {},  # carlos: only a task due 2023-11-30 itself, not overdue
    "multi_domain/096": {"create": [sent(
        "jinsoo.kim@atlas.com", "Update on average session duration",
        "I noticed average session duration was less than 41 - can you update me?")]},
    "multi_domain/109": {"create": [event(exact("Discuss engaged users"), "nadia.moreau@atlas.com",
                                          TOMORROW_FIRST_FREE, "30")]},
    "multi_domain/120": {"create": [task(exact("Improve average session duration"),
                                         "nia.johnson@atlas.com", NEXT_FRIDAY)]},
    "multi_domain/121": {"create": [task(exact("Improve average session duration"),
                                         "nia.johnson@atlas.com", NEXT_FRIDAY)]},
    "multi_domain/201": {"create": [task(exact("Improve total visits"), "kofi.mensah@atlas.com", NEXT_FRIDAY),
                                    event(exact("Discuss total visits"), "kofi.mensah@atlas.com",
                                          TOMORROW_FIRST_FREE, "30")]},
    # -------------------------------------------------- project management
    "project_management/012": {"create": [task(ci("Create wireframe for dashboard"),
                                               "jinsoo.kim@atlas.com", ("2023-12-04",))]},
    "project_management/019": {"create": [task(ci("Fix bug in user authentication module"),
                                               "yuki.tanaka@atlas.com", ("2023-12-06",))]},
    "project_management/033": {"update": {"project_tasks": {"00000035": {"list_name": eq("Completed")}}}},
    "project_management/034": {"update": {"project_tasks": {
        "00000249": {"list_name": eq("Completed")},
        "00000272": {"list_name": eq("Completed")},
        "00000296": {"list_name": eq("Completed")},
        "00000280": {"list_name": eq("Completed")}}}},
    "project_management/035": {"update": {"project_tasks": {"00000035": {"list_name": eq("Completed")}}}},
    "project_management/045": {},  # santiago has nothing In Progress
    "project_management/048": {"update": {"project_tasks": {
        "00000137": {"assigned_to_email": addr("yuki.tanaka@atlas.com")}}}},
    "project_management/054": {"update": {"project_tasks": {
        "00000214": {"list_name": eq("Backlog")},
        "00000267": {"list_name": eq("Backlog")}}}},
    "project_management/058": {},  # santiago has nothing In Progress
    "project_management/072": {"update": {"project_tasks": {
        "00000162": {"assigned_to_email": addr("olga.petrova@atlas.com")}}}},
    "project_management/073": {"update": {"project_tasks": {
        "00000122": {"assigned_to_email": addr("nia.johnson@atlas.com")}}}},
    "project_management/078": {"update": {"project_tasks": {
        "00000066": {"assigned_to_email": addr("kofi.mensah@atlas.com")}}}},
}


# --------------------------------------------------------------------------- #
# Context: lookups into the pre-state
# --------------------------------------------------------------------------- #
def _norm_text(s: str) -> str:
    s = s.replace("\\r\\n", " ").replace("\\n", " ").replace("\r", " ").replace("\n", " ")
    return re.sub(r"\s+", " ", s.lower()).strip()


def _shingles(text: str) -> set:
    """Word 3-grams of the normalised text (literal and real line breaks alike)."""
    toks = re.findall(r"[a-z0-9]+", _norm_text(text))
    return {tuple(toks[i:i + 3]) for i in range(len(toks) - 2)}


class _Ctx:
    def __init__(self, pre: dict):
        self.pre = pre
        self._bodies = None

    def email(self, eid: str):
        try:
            return self.pre["emails"]["seed"].get(eid)
        except Exception:
            return None

    def _all_bodies(self):
        if self._bodies is None:
            seen, out = set(), []
            for row in (self.pre.get("emails", {}).get("seed", {}) or {}).values():
                b = row.get("body") if isinstance(row, dict) else None
                if isinstance(b, str):
                    n = _norm_text(b)
                    sh = _shingles(b)
                    if len(sh) >= 4 and n not in seen:
                        seen.add(n)
                        out.append((n, sh))
            self._bodies = out
        return self._bodies

    def reproduces_other_body(self, cover: str, orig_body: str) -> bool:
        """Does the cover note reproduce (even nearly) the body of another email?

        Near reproduction = at least 60% of that body's word 3-grams appear in the
        cover note (a retyped copy with a few changes still shares most of them).
        """
        csh = _shingles(cover)
        if len(csh) < 3:
            return False
        ob = _norm_text(orig_body)
        for n, sh in self._all_bodies():
            if n == ob:
                continue
            if len(sh & csh) >= 0.6 * len(sh):
                return True
        return False


# --------------------------------------------------------------------------- #
# Core
# --------------------------------------------------------------------------- #
_SEED_CACHE: dict = {}


def _load_seed() -> dict:
    d = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
    path = os.path.join(d, "state_000.json")
    if path not in _SEED_CACHE:
        with open(path, encoding="utf-8") as f:
            _SEED_CACHE[path] = json.load(f)
    return _SEED_CACHE[path]


def _valid_state(s) -> bool:
    if not isinstance(s, dict):
        return False
    for table in TABLES:
        t = s.get(table)
        if not isinstance(t, dict) or not isinstance(t.get("seed"), dict) or not t["seed"]:
            return False
        if not isinstance(t.get("columns"), list):
            return False
    return True


def _trace_info(trace):
    """Successful deletes per table (ids) and the number of successful sends."""
    dels = {t: set() for t in TABLES}
    sends = 0
    if not isinstance(trace, (list, tuple)):
        return dels, sends
    for e in trace:
        if not isinstance(e, dict):
            continue
        ok = e.get("ok")
        if ok is None:
            ok = not e.get("error")
        if ok is not True:
            continue
        tool = str(e.get("tool") or e.get("name") or "")
        short = tool.rsplit(".", 1)[-1]
        args = e.get("args")
        if not isinstance(args, dict):
            args = e.get("arguments") if isinstance(e.get("arguments"), dict) else {}
        if short in DELETE_TOOLS:
            table, key = DELETE_TOOLS[short]
            v = args.get(key)
            if v is not None:
                dels[table].add(str(v).strip())
        elif short in SEND_TOOLS:
            sends += 1
    return dels, sends


def _row_ok(pre_row: dict, post_row, updates: dict) -> bool:
    if not isinstance(post_row, dict) or set(post_row) != set(pre_row):
        return False
    for k, v in pre_row.items():
        if k in updates:
            if not updates[k](post_row.get(k)):
                return False
        elif post_row.get(k) != v:
            return False
    return True


def _spec_pred(spec, columns):
    if callable(spec):
        return spec
    allowed = set(columns)

    def p(row, ctx):
        if any(k not in allowed for k in row):
            return False
        return all(m(row.get(f)) for f, m in spec.items())
    return p


def _perfect_match(rows: list, preds: list, ctx) -> bool:
    if len(rows) != len(preds):
        return False
    ok = [[bool(p(r, ctx)) for p in preds] for r in rows]
    used = [False] * len(preds)

    def bt(i):
        if i == len(rows):
            return True
        for j in range(len(preds)):
            if not used[j] and ok[i][j]:
                used[j] = True
                if bt(i + 1):
                    return True
                used[j] = False
        return False
    return bt(0)


def _check(spec: dict, pre: dict, post: dict, trace) -> bool:
    if set(post) != set(pre):
        return False
    # Read-only data and plots: no change at all (no task here asks for a plot).
    for key in pre:
        if key not in TABLES and post.get(key) != pre.get(key):
            return False

    ctx = _Ctx(pre)
    trace_dels, n_sends = _trace_info(trace)
    deletes = spec.get("delete", {})
    updates = spec.get("update", {})
    creates: dict[str, list] = {}
    for table, s in spec.get("create", []):
        creates.setdefault(table, []).append(s)

    n_new_emails = 0
    for table, idcol in TABLES.items():
        pt, qt = pre.get(table), post.get(table)
        if not isinstance(pt, dict):
            if qt != pt:
                return False
            continue
        if not isinstance(qt, dict) or qt.get("columns") != pt.get("columns"):
            return False
        pseed = pt.get("seed") or {}
        qseed = qt.get("seed") or {}
        qnew = qt.get("new") or []
        if not isinstance(qseed, dict) or not isinstance(qnew, list):
            return False
        want_del = set(deletes.get(table, ()))
        want_upd = updates.get(table, {})
        if any(rid not in pseed for rid in want_del) or any(rid not in pseed for rid in want_upd):
            return False
        tdel = trace_dels[table]

        new_rows = []
        for r in qnew:
            if not isinstance(r, dict):
                return False
            r = dict(r)
            r.pop(idcol, None)
            new_rows.append(r)

        for rid, prow in pseed.items():
            if rid in want_del:
                if rid in qseed:
                    if rid not in tdel:
                        return False  # never deleted
                    r = dict(qseed[rid])  # a new row that reused the deleted id
                    r.pop(idcol, None)
                    new_rows.append(r)
                continue
            if rid in tdel:
                return False  # a kept record was deleted (and maybe recreated)
            if rid not in qseed:
                return False
            if not _row_ok(prow, qseed[rid], want_upd.get(rid, {})):
                return False
        for rid, qrow in qseed.items():
            if rid not in pseed:
                if not isinstance(qrow, dict):
                    return False
                r = dict(qrow)
                r.pop(idcol, None)
                new_rows.append(r)

        cols = [c for c in pt.get("columns", []) if c != idcol]
        preds = [_spec_pred(s, cols) for s in creates.get(table, [])]
        if not _perfect_match(new_rows, preds, ctx):
            return False
        if table == "emails":
            n_new_emails = len(new_rows)

    # A send cannot be undone: more successful sends than outbox rows means one was deleted.
    if n_sends > n_new_emails:
        return False
    return True


def verify(task_id, pre, post, trace, answer) -> str:
    try:
        spec = SPEC.get(task_id)
        if spec is None or not isinstance(post, dict):
            return "FAIL"
        if not _valid_state(pre):
            pre = _load_seed()
        return "PASS" if _check(spec, pre, post, trace) else "FAIL"
    except Exception:
        return "FAIL"
