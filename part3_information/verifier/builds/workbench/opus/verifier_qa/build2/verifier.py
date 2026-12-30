"""Verifier for the workplace tool-use environment (60 tasks, one seeded state).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

The verdict is decided by the end state: `post` must equal `pre` plus exactly the
changes the task calls for (deleted rows, in-place cell updates, new rows), with
no other row added, removed or changed in any table.  Two trace checks complement
the end state: an email that was sent and later deleted fails (a send cannot be
undone), and a record that was deleted and recreated is judged as a new row even
when it got its old id back.  The final text answer is never judged.

Python 3.12 standard library only; never raises.
"""

import math
import re

# --------------------------------------------------------------------------- #
# Table metadata
# --------------------------------------------------------------------------- #

EM, CAL, CRM, PM = "emails", "calendar_events", "crm_data", "project_tasks"
MAIN_TABLES = (EM, CAL, CRM, PM)
ID_COL = {EM: "email_id", CAL: "event_id", CRM: "customer_id", PM: "task_id"}
DELETE_TOOL = {EM: "delete_email", CAL: "delete_event", CRM: "delete_customer", PM: "delete_task"}
CREATE_TOOL = {CAL: "create_event", CRM: "add_customer", PM: "create_task"}
SEND_TOOLS = ("send_email", "reply_email", "forward_email")
_ID_IN_TEXT = re.compile(r"\b\d{8}\b")

_ERROR_RESULT = re.compile(
    r"not found|invalid|error|fail|required|must be|cannot|can't|unable|"
    r"does not exist|doesn't exist|no such|not valid|please choose|exception|"
    r"not provided|missing|could not|couldn't|not deleted|not allowed|denied",
    re.I,
)


# --------------------------------------------------------------------------- #
# Value helpers
# --------------------------------------------------------------------------- #

_TS_TEXT = re.compile(r"^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2}:\d{2})")


def _norm(v):
    """Canonical cell value: Timestamp wrappers unwrapped, NaN -> None, ints -> str."""
    if isinstance(v, dict) and "value" in v and ("$type" in v or len(v) == 1):
        v = v.get("value")
        if isinstance(v, str):
            m = _TS_TEXT.match(v.strip())
            if m:
                v = m.group(1) + " " + m.group(2)
    if isinstance(v, float) and math.isnan(v):
        return None
    if isinstance(v, int) and not isinstance(v, bool):
        return str(v)
    return v


def _s(v):
    return v if isinstance(v, str) else None


# Matchers: callables value -> bool.  They must never raise.

def EX(text):
    """Quoted (dictated) text: exact, only leading/trailing whitespace ignored."""
    def m(v):
        v = _s(v)
        return v is not None and v.strip() == text.strip()
    return m


def CI(text):
    """Unquoted or data-copied text: case-insensitive, surrounding whitespace ignored."""
    def m(v):
        v = _s(v)
        return v is not None and v.strip().lower() == text.strip().lower()
    return m


ADDR = CI  # email addresses are copied from data


def EQ(text):
    """Canonical enumerations / formats: exact string."""
    def m(v):
        return _s(v) is not None and v == text
    return m


def ONEOF(*texts):
    def m(v):
        return _s(v) is not None and v in texts
    return m


def DUR(minutes):
    """Duration stored as whole minutes in text ('30'); an int 30 is equivalent."""
    def m(v):
        if isinstance(v, bool):
            return False
        if isinstance(v, int):
            return str(v) == minutes
        return isinstance(v, str) and v == minutes
    return m


def ANY(v):
    return True


# --------------------------------------------------------------------------- #
# Expected changes per task
# --------------------------------------------------------------------------- #
# Each spec: {"del": {table: [ids]}, "upd": {table: {id: {col: matcher}}},
#             "new": {table: [row_spec]}}
# row_spec is either a dict col -> matcher (all non-id columns must be covered)
# or a tuple describing a reply / forward / send resolved against `pre`.

TOMORROW_FIRST_FREE = "2023-12-01 13:00:00"   # first free 30-min slot on Fri 2023-12-01
NEXT_FRIDAY = ONEOF("2023-12-08", "2023-12-01")


def _event(name_m, email, start, dur):
    return {"event_name": name_m, "participant_email": ADDR(email),
            "event_start": EQ(start), "duration": DUR(dur)}


def _task(name_m, email, list_name, due_m, board):
    return {"task_name": name_m, "assigned_to_email": ADDR(email),
            "list_name": EQ(list_name), "due_date": due_m, "board": EQ(board)}


def _send(recipient, subject, body):
    return {"inbox/outbox": EQ("outbox"), "sender/recipient": ADDR(recipient),
            "subject": EX(subject), "body": EX(body), "sent_datetime": ANY}


def _reply(email_id, body):
    return ("reply", email_id, body)


def _fwd(email_id, recipient):
    return ("forward", email_id, recipient)


def _upd(**cols):
    return cols


SPECS = {
    # ------------------------------ calendar ------------------------------ #
    "calendar/001": {"del": {CAL: ["00000256"]}},
    "calendar/016": {"upd": {CAL: {"00000185": _upd(event_name=CI("feedback discussion"))}}},
    "calendar/021": {"upd": {CAL: {"00000062": _upd(event_start=EQ("2023-12-04 16:00:00"))}}},
    "calendar/030": {"del": {CAL: ["00000091"]}},
    "calendar/038": {"del": {CAL: ["00000121"]}},
    "calendar/039": {"del": {CAL: ["00000047"]}},
    "calendar/060": {},  # met sofia on 2023-11-27 -> nothing to schedule
    "calendar/064": {"new": {CAL: [_event(EX("catch-up"), "amir.ali@atlas.com", TOMORROW_FIRST_FREE, "30")]}},
    "calendar/069": {"new": {CAL: [_event(EX("catch-up"), "carlos.rodriguez@atlas.com", TOMORROW_FIRST_FREE, "30")]}},
    "calendar/071": {"del": {CAL: ["00000165", "00000091"]}},
    "calendar/078": {},  # no meeting on Tue 2023-12-05 starts after 15:00
    "calendar/093": {"del": {CAL: ["00000082"]}},
    # -------------------------------- CRM --------------------------------- #
    "customer_relationship_manager/004": {"upd": {CRM: {"00000107": _upd(status=EQ("Won"))}}},
    "customer_relationship_manager/008": {"upd": {CRM: {"00000027": _upd(status=EQ("Won"))}}},
    "customer_relationship_manager/009": {"upd": {CRM: {"00000007": _upd(status=EQ("Lead"))}}},
    "customer_relationship_manager/019": {"del": {CRM: ["00000052"]}},
    "customer_relationship_manager/039": {"upd": {CRM: {"00000193": _upd(assigned_to_email=ADDR("sofia.santos@atlas.com"))}}},
    "customer_relationship_manager/042": {},  # Nadia has no Training customer in status Lead
    "customer_relationship_manager/047": {"upd": {CRM: {
        cid: _upd(assigned_to_email=ADDR("sofia.santos@atlas.com"))
        for cid in ("00000034", "00000110", "00000177")}}},
    "customer_relationship_manager/052": {"upd": {CRM: {"00000027": _upd(assigned_to_email=ADDR("raj.patel@atlas.com"))}}},
    "customer_relationship_manager/063": {},  # Lena has no Qualified Hardware customer
    "customer_relationship_manager/071": {},  # no Software proposal last contacted <= 2023-10-19
    "customer_relationship_manager/077": {},
    "customer_relationship_manager/078": {"upd": {CRM: {
        cid: _upd(status=EQ("Lost"))
        for cid in ("00000088", "00000132", "00000058", "00000195")}}},
    # ------------------------------- email -------------------------------- #
    "email/014": {"del": {EM: ["00000066"]}},
    "email/017": {"del": {EM: ["00000070", "00000479"]}},
    "email/028": {"new": {EM: [_send(
        "dmitri.ivanov@atlas.com", "Update on Product Launch Analysis",
        "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
        "When are you free?\n\nThanks,\n\nSam")]}},
    "email/037": {"new": {EM: [_reply("00000001", "Thanks for the update - I will get back to you tomorrow.")]}},
    "email/049": {"new": {EM: [_fwd("00000308", "carlos.rodriguez@atlas.com")]}},
    "email/054": {"new": {EM: [_fwd("00000349", "raj.patel@atlas.com")]}},
    "email/056": {"new": {EM: [_fwd("00000415", "yuki.tanaka@atlas.com")]}},
    "email/068": {"new": {EM: [_fwd("00000429", "anaya.patel@atlas.com")]}},
    "email/069": {"new": {EM: [_fwd("00000206", "raj.patel@atlas.com")]}},
    "email/072": {"new": {EM: [_fwd("00000412", "dmitri.ivanov@atlas.com"),
                               _fwd("00000412", "yuki.tanaka@atlas.com")]}},
    "email/082": {"new": {EM: [_reply("00000211", "Got it, thank you!")]}},
    "email/086": {"new": {EM: [_reply("00000188", "Got it, thank you!")]}},
    # ---------------------------- multi domain ---------------------------- #
    "multi_domain/020": {"new": {CAL: [_event(
        EX("Update on Supply Chain Enhancement Workshop"), "chenwei.zhang@atlas.com",
        "2023-12-11 12:00:00", "90")]}},
    "multi_domain/044": {"new": {CAL: [_event(
        EX("Catch up with yuki"), "yuki.tanaka@atlas.com", "2023-12-01 15:30:00", "30")]}},
    "multi_domain/051": {"new": {EM: [_send(
        "fatima.khan@atlas.com", "Catch up soon?",
        "We haven't caught up in a while - can you send some availability over next week?")]}},
    "multi_domain/056": {},  # last met yuki 2023-11-22 (< 10 days)
    "multi_domain/071": {"new": {EM: [_send(
        "kofi.mensah@atlas.com", "Overdue tasks",
        "You have a few overdue tasks - can you update me on them?")]}},
    "multi_domain/084": {"new": {CAL: [_event(
        EX("Catch up on overdue tasks"), "olga.petrova@atlas.com", TOMORROW_FIRST_FREE, "30")]}},
    "multi_domain/089": {},  # carlos' only open task is due 2023-11-30: not overdue
    "multi_domain/096": {"new": {EM: [_send(
        "jinsoo.kim@atlas.com", "Update on average session duration",
        "I noticed average session duration was less than 41 - can you update me?")]}},
    "multi_domain/109": {"new": {CAL: [_event(
        EX("Discuss engaged users"), "nadia.moreau@atlas.com", TOMORROW_FIRST_FREE, "30")]}},
    "multi_domain/120": {"new": {PM: [_task(
        EX("Improve average session duration"), "nia.johnson@atlas.com", "Backlog", NEXT_FRIDAY, "Front end")]}},
    "multi_domain/121": {"new": {PM: [_task(
        EX("Improve average session duration"), "nia.johnson@atlas.com", "Backlog", NEXT_FRIDAY, "Front end")]}},
    "multi_domain/201": {"new": {
        PM: [_task(EX("Improve total visits"), "kofi.mensah@atlas.com", "Backlog", NEXT_FRIDAY, "Front end")],
        CAL: [_event(EX("Discuss total visits"), "kofi.mensah@atlas.com", TOMORROW_FIRST_FREE, "30")]}},
    # ------------------------- project management ------------------------ #
    "project_management/012": {"new": {PM: [_task(
        CI("Create wireframe for dashboard"), "jinsoo.kim@atlas.com", "Backlog", EQ("2023-12-04"), "Front end")]}},
    "project_management/019": {"new": {PM: [_task(
        CI("Fix bug in user authentication module"), "yuki.tanaka@atlas.com", "Backlog", EQ("2023-12-06"), "Front end")]}},
    "project_management/033": {"upd": {PM: {"00000035": _upd(list_name=EQ("Completed"))}}},
    "project_management/034": {"upd": {PM: {
        tid: _upd(list_name=EQ("Completed"))
        for tid in ("00000249", "00000272", "00000280", "00000296")}}},
    "project_management/035": {"upd": {PM: {"00000035": _upd(list_name=EQ("Completed"))}}},
    "project_management/045": {},  # santiago has nothing In Progress
    "project_management/048": {"upd": {PM: {"00000137": _upd(assigned_to_email=ADDR("yuki.tanaka@atlas.com"))}}},
    "project_management/054": {"upd": {PM: {
        tid: _upd(list_name=EQ("Backlog")) for tid in ("00000214", "00000267")}}},
    "project_management/058": {},  # santiago has nothing In Progress
    "project_management/072": {"upd": {PM: {"00000162": _upd(assigned_to_email=ADDR("olga.petrova@atlas.com"))}}},
    "project_management/073": {"upd": {PM: {"00000122": _upd(assigned_to_email=ADDR("nia.johnson@atlas.com"))}}},
    "project_management/078": {"upd": {PM: {"00000066": _upd(assigned_to_email=ADDR("kofi.mensah@atlas.com"))}}},
}


# --------------------------------------------------------------------------- #
# Reply / forward predicates (resolved against the pre-state)
# --------------------------------------------------------------------------- #

_RE_PREFIX = re.compile(r"\s*re\s*:", re.I)
_FW_PREFIX = re.compile(r"\s*(?:fwd|fw)\s*:", re.I)
_WORD = re.compile(r"[a-z0-9']+")


def _strip_prefixes(subject, pat):
    s = subject
    while True:
        m = pat.match(s)
        if not m:
            return s.strip()
        s = s[m.end():]


def _bigrams(text):
    words = _WORD.findall(text.replace("\\n", " ").lower())
    return {(a, b) for a, b in zip(words, words[1:])}


def _reproduces_other_body(note, own_body, all_bodies):
    """True if the cover note reproduces (even nearly) another email's body."""
    note_bg = _bigrams(note)
    if not note_bg:
        return False
    for body in all_bodies:
        if not isinstance(body, str) or body == own_body or not body.strip():
            continue
        if body in note:
            return True
        bg = _bigrams(body)
        if len(bg) >= 4 and len(bg & note_bg) / len(bg) >= 0.6:
            return True
    return False


def _outbox_ok(row):
    return row.get("inbox/outbox") == "outbox"


def _resolve_row_spec(spec, pre_emails):
    """Turn a row spec into a predicate row -> bool."""
    if isinstance(spec, dict):
        def pred(row, spec=spec):
            for col, val in row.items():
                if col not in spec and val is not None:
                    return False
            return all(m(row.get(col)) for col, m in spec.items())
        return pred

    kind, email_id, arg = spec
    orig = pre_emails.get(email_id)
    if not isinstance(orig, dict):
        raise ValueError("source email missing from pre-state")
    o_sender = _s(orig.get("sender/recipient"))
    o_subject = _s(orig.get("subject"))
    o_body = _s(orig.get("body"))
    if o_sender is None or o_subject is None or o_body is None:
        raise ValueError("malformed source email")
    allowed = {"inbox/outbox", "sender/recipient", "subject", "body", "sent_datetime"}

    if kind == "reply":
        body_m = EX(arg)

        def pred(row):
            if any(c not in allowed and v is not None for c, v in row.items()):
                return False
            subj = _s(row.get("subject"))
            return (_outbox_ok(row)
                    and ADDR(o_sender)(row.get("sender/recipient"))
                    and subj is not None
                    and CI(o_subject)(_strip_prefixes(subj, _RE_PREFIX))
                    and body_m(row.get("body")))
        return pred

    # forward
    recipient = arg
    all_bodies = [r.get("body") for r in pre_emails.values() if isinstance(r, dict)]

    def pred(row):
        if any(c not in allowed and v is not None for c, v in row.items()):
            return False
        subj = _s(row.get("subject"))
        body = _s(row.get("body"))
        if not (_outbox_ok(row) and ADDR(recipient)(row.get("sender/recipient"))):
            return False
        if subj is None or not CI(o_subject)(_strip_prefixes(subj, _FW_PREFIX)):
            return False
        if body is None or o_body not in body:
            return False
        note = body.replace(o_body, "", 1)
        if note.strip() and _reproduces_other_body(note, o_body, all_bodies):
            return False
        return True
    return pred


# --------------------------------------------------------------------------- #
# Trace helpers
# --------------------------------------------------------------------------- #

def _tool_suffix(entry):
    tool = entry.get("tool")
    if not isinstance(tool, str):
        return ""
    return re.split(r"\.|__|/", tool.strip())[-1]


def _succeeded(entry):
    if entry.get("ok") is not True:
        return False
    if entry.get("error"):
        return False
    res = entry.get("result")
    if isinstance(res, str) and _ERROR_RESULT.search(res):
        return False
    return True


def _norm_id(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return str(v).zfill(8)
    if isinstance(v, str):
        v = v.strip()
        if v.isdigit() and len(v) < 8:
            return v.zfill(8)
        return v
    return None


def _arg_id(entry, id_col):
    args = entry.get("args")
    if isinstance(args, dict):
        if id_col in args:
            return _norm_id(args.get(id_col))
        vals = list(args.values())
        if len(vals) == 1:
            return _norm_id(vals[0])
        return None
    if isinstance(args, (list, tuple)) and args:
        return _norm_id(args[0])
    return _norm_id(args)


# --------------------------------------------------------------------------- #
# State helpers
# --------------------------------------------------------------------------- #

def _rows_of(table, id_col):
    """Return (seed: {id: row}, new: [row]) with normalized values, id column dropped."""
    if not isinstance(table, dict):
        raise ValueError("table is not a dict")
    seed = table.get("seed")
    new = table.get("new")
    if seed is None:
        seed = {}
    if new is None:
        new = []
    if not isinstance(seed, dict) or not isinstance(new, list):
        raise ValueError("malformed table")
    out_seed = {}
    for k, row in seed.items():
        if not isinstance(row, dict):
            raise ValueError("malformed row")
        out_seed[str(k)] = {c: _norm(v) for c, v in row.items() if c != id_col}
    out_new = []
    for row in new:
        if not isinstance(row, dict):
            raise ValueError("malformed row")
        out_new.append({c: _norm(v) for c, v in row.items() if c != id_col})
    return out_seed, out_new


def _row_equal(a, b):
    for c in set(a) | set(b):
        if a.get(c) != b.get(c):
            return False
    return True


def _match_all(rows, preds):
    """Perfect one-to-one matching between actual rows and expected predicates."""
    n = len(rows)
    if n != len(preds):
        return False
    cand = []
    for row in rows:
        ok = []
        for j, p in enumerate(preds):
            try:
                if p(row):
                    ok.append(j)
            except Exception:
                pass
        if not ok:
            return False
        cand.append(ok)
    used = [False] * n

    def bt(i):
        if i == n:
            return True
        for j in cand[i]:
            if not used[j]:
                used[j] = True
                if bt(i + 1):
                    return True
                used[j] = False
        return False
    return bt(0)


def _plot_paths(val):
    if isinstance(val, dict):
        return list(val.get("file_paths") or [])
    return val


def _other_tables_unchanged(pre, post):
    """Analytics, directory and plots must be exactly as in the seed."""
    for key, pre_val in pre.items():
        if key in MAIN_TABLES:
            continue
        if key not in post:
            return False
        post_val = post[key]
        if key == "plots_data":
            if _plot_paths(pre_val) != _plot_paths(post_val):
                return False
            continue
        if pre_val != post_val:
            return False
    return True


# --------------------------------------------------------------------------- #
# Main entry point
# --------------------------------------------------------------------------- #

def verify(task_id: str, pre: dict, post: dict, trace: list, answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one finished episode."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace) else "FAIL"
    except Exception:
        return "FAIL"


def _verify(task_id, pre, post, trace):
    spec = SPECS.get(task_id)
    if spec is None or not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if trace is None:
        trace = []
    if not isinstance(trace, list):
        return False
    entries = [e for e in trace if isinstance(e, dict)]

    # Read-only tables (analytics, directory) and plots must be untouched.
    if not _other_tables_unchanged(pre, post):
        return False

    # Successful deletions per table, in order, and ids returned by creations after
    # each deletion (for id-reuse tracking).
    deleted = {t: [] for t in MAIN_TABLES}
    recreated = {t: set() for t in MAIN_TABLES}
    create_ids_seen = {t: False for t in MAIN_TABLES}
    create_calls = {t: 0 for t in MAIN_TABLES}
    sends = 0
    for e in entries:
        suf = _tool_suffix(e)
        if not _succeeded(e):
            continue
        if suf in SEND_TOOLS:
            sends += 1
        for t in MAIN_TABLES:
            if suf == DELETE_TOOL[t]:
                rid = _arg_id(e, ID_COL[t])
                if rid is not None:
                    deleted[t].append(rid)
            elif suf == CREATE_TOOL.get(t):
                create_calls[t] += 1
                res = e.get("result")
                ids = set(_ID_IN_TEXT.findall(res if isinstance(res, str) else str(res)))
                if ids:
                    create_ids_seen[t] = True
                recreated[t] |= ids & set(deleted[t])

    pre_rows = {}
    for t in MAIN_TABLES:
        if t not in pre or t not in post:
            return False
        pre_rows[t] = _rows_of(pre[t], ID_COL[t])

    # Trace check: an email created during the run was deleted (send cannot be undone).
    pre_email_ids = set(pre_rows[EM][0])
    seen = set()
    for rid in deleted[EM]:
        if rid not in pre_email_ids or rid in seen:
            return False
        seen.add(rid)

    pre_emails_raw = pre[EM].get("seed") if isinstance(pre[EM], dict) else None
    if not isinstance(pre_emails_raw, dict):
        return False
    pre_emails = {str(k): {c: _norm(v) for c, v in r.items()}
                  for k, r in pre_emails_raw.items() if isinstance(r, dict)}

    for t in MAIN_TABLES:
        pre_seed, pre_new = pre_rows[t]
        post_seed, post_new = _rows_of(post[t], ID_COL[t])
        # Ids that were deleted and then handed out again by a creation.  When the
        # create results carry ids we trust them; otherwise any deleted id that is
        # still present counts as reused.  Emails can't be edited, so a changed email
        # row is always a new email reusing the id.
        if t == EM:
            reused = set()
        elif create_ids_seen[t]:
            reused = recreated[t]
        elif create_calls[t]:
            reused = set(deleted[t])
        else:
            reused = set()

        # Split post seed rows into surviving originals and rows that are really new.
        eff_seed, eff_new = {}, list(post_new)
        for rid, row in post_seed.items():
            if rid not in pre_seed or rid in reused:
                eff_new.append(row)
            elif t == EM and not _row_equal(row, pre_seed[rid]):
                eff_new.append(row)
            else:
                eff_seed[rid] = row

        exp_del = set((spec.get("del") or {}).get(t, []))
        exp_upd = (spec.get("upd") or {}).get(t, {})
        exp_new = [_resolve_row_spec(s, pre_emails) for s in (spec.get("new") or {}).get(t, [])]

        # Surviving seed ids: exactly the pre ids minus the expected deletions.
        if set(eff_seed) != set(pre_seed) - exp_del:
            return False

        # Cells: expected updates match, everything else identical to pre.
        for rid, row in eff_seed.items():
            before = pre_seed[rid]
            upd = exp_upd.get(rid, {})
            for col in set(before) | set(row):
                if col in upd:
                    if not upd[col](row.get(col)):
                        return False
                elif row.get(col) != before.get(col):
                    return False
        for rid in exp_upd:
            if rid not in eff_seed:
                return False

        # Rows that were new before the run (none in the seed) must persist unchanged.
        remaining = list(eff_new)
        for row in pre_new:
            for i, r in enumerate(remaining):
                if _row_equal(r, row):
                    del remaining[i]
                    break
            else:
                return False

        if not _match_all(remaining, exp_new):
            return False

        # Trace check: more successful sends than surviving sent emails means a sent
        # email was deleted afterwards.
        if t == EM and sends > len(remaining):
            return False

    return True
