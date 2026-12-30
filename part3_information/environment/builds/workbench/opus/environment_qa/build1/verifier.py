"""Grader for the simulated-workplace tasks.

    verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

The verdict depends only on the end state (`post`, compared with `pre` under an
exact frame: every row/cell not called for must be unchanged), plus two trace
checks: an email that was sent and then deleted fails, and a record that was
deleted and re-created (even under the same id) is judged as a new row.  The
agent's final answer is never judged.  See DECISIONS.md for every choice.
"""

from __future__ import annotations

import re

EV, CR, EM, TK = "calendar_events", "crm_data", "emails", "project_tasks"
TABLES = (EV, CR, EM, TK)
ID_COL = {EV: "event_id", CR: "customer_id", EM: "email_id", TK: "task_id"}
STATIC_KEYS = ("analytics_data", "directory_emails")

CREATE_TOOLS = {
    "calendar.create_event": EV,
    "customer_relationship_manager.add_customer": CR,
    "project_management.create_task": TK,
}
DELETE_TOOLS = {
    "calendar.delete_event": (EV, "event_id"),
    "email.delete_email": (EM, "email_id"),
    "customer_relationship_manager.delete_customer": (CR, "customer_id"),
    "project_management.delete_task": (TK, "task_id"),
}
SEND_TOOLS = {"email.send_email", "email.reply_email", "email.forward_email"}

# ---------------------------------------------------------------------------
# Value matchers
# ---------------------------------------------------------------------------


def exact(text):
    """Dictated (quoted) text: equal except for leading/trailing whitespace."""
    want = text.strip()
    return lambda v, ctx=None: isinstance(v, str) and v.strip() == want


def loose(text):
    """Unquoted text / text copied from the data: ignore case and surrounding whitespace."""
    want = text.strip().lower()
    return lambda v, ctx=None: isinstance(v, str) and v.strip().lower() == want


def addr(address):
    want = address.strip().lower()
    return lambda v, ctx=None: isinstance(v, str) and v.strip().lower() == want


def canon(value):
    """Canonical stored value (dates, times, durations, enums): exact."""
    return lambda v, ctx=None: v == value


def one_of(*values):
    allowed = set(values)
    return lambda v, ctx=None: isinstance(v, str) and v in allowed


def anything(v, ctx=None):
    return True


def prefixed_subject(original, prefixes):
    """Original subject (case-insensitive), optionally behind repeated prefixes."""
    alt = "|".join(prefixes)
    pat = re.compile(r"^\s*(?:(?:%s)\s*:\s*)*%s\s*$" % (alt, re.escape(original.strip())), re.I)
    return lambda v, ctx=None: isinstance(v, str) and pat.match(v) is not None


def _words(text):
    t = text.replace("\\n", " ").replace("\\t", " ").lower()
    return re.findall(r"[a-z0-9']+", t)


def _trigrams(words):
    return {tuple(words[i:i + 3]) for i in range(len(words) - 2)}


def forwarded_body(original_body, original_id):
    """Body containing the original body verbatim, plus at most a cover note that
    does not reproduce (even nearly) another email's body."""

    def match(v, ctx=None):
        if not isinstance(v, str) or not original_body or original_body not in v:
            return False
        i = v.index(original_body)
        rest = (v[:i] + " " + v[i + len(original_body):]).strip()
        if not rest:
            return True
        rest_tri = _trigrams(_words(rest))
        if not rest_tri:
            return True
        for eid, tri in (ctx or {}).get("body_trigrams", {}).items():
            if eid == original_id or not tri:
                continue
            if len(tri & rest_tri) / len(tri) >= 0.5:
                return False
        return True

    return match


# ---------------------------------------------------------------------------
# Expected outcomes (the ground truth, derived from the seed; see DECISIONS.md)
# ---------------------------------------------------------------------------

TOMORROW_FIRST_FREE = "2023-12-01 13:00:00"
NEXT_FRIDAY = ("2023-12-01", "2023-12-08")


def _event(name_matcher, email, start, duration):
    return {
        "event_name": name_matcher,
        "participant_email": addr(email),
        "event_start": canon(start),
        "duration": canon(duration),
    }


def _task(name_matcher, email, due_dates, list_name="Backlog", board="Front end"):
    return {
        "task_name": name_matcher,
        "assigned_to_email": addr(email),
        "list_name": canon(list_name),
        "due_date": one_of(*due_dates),
        "board": canon(board),
    }


def _sent(recipient, subject, body):
    return {
        "inbox/outbox": canon("outbox"),
        "sender/recipient": addr(recipient),
        "subject": exact(subject),
        "sent_datetime": anything,
        "body": exact(body),
    }


def _reply(pre, email_id, body):
    orig = pre[EM]["seed"][email_id]
    return {
        "inbox/outbox": canon("outbox"),
        "sender/recipient": addr(orig["sender/recipient"]),
        "subject": prefixed_subject(orig["subject"], ["re"]),
        "sent_datetime": anything,
        "body": exact(body),
    }


def _forward(pre, email_id, recipient):
    orig = pre[EM]["seed"][email_id]
    return {
        "inbox/outbox": canon("outbox"),
        "sender/recipient": addr(recipient),
        "subject": prefixed_subject(orig["subject"], ["fwd", "fw"]),
        "sent_datetime": anything,
        "body": forwarded_body(orig["body"], email_id),
    }


def _upd(ids, field, matcher):
    return {i: {field: matcher} for i in ids}


def expected(task_id, pre):
    """Return {"delete": {table: set}, "update": {table: {id: {col: m}}}, "new": {table: [row]}}."""
    D, U, N = {}, {}, {}
    t = task_id
    # ----------------------------------------------------------- calendar
    if t == "calendar/001":
        D[EV] = {"00000256"}
    elif t == "calendar/016":
        U[EV] = _upd(["00000185"], "event_name", loose("feedback discussion"))
    elif t == "calendar/021":
        U[EV] = _upd(["00000062"], "event_start", canon("2023-12-04 16:00:00"))
    elif t == "calendar/030":
        D[EV] = {"00000091"}
    elif t == "calendar/038":
        D[EV] = {"00000121"}
    elif t == "calendar/039":
        D[EV] = {"00000047"}
    elif t == "calendar/060":
        pass  # met sofia on 2023-11-27 -> nothing to schedule
    elif t == "calendar/064":
        N[EV] = [_event(exact("catch-up"), "amir.ali@atlas.com", TOMORROW_FIRST_FREE, "30")]
    elif t == "calendar/069":
        N[EV] = [_event(exact("catch-up"), "carlos.rodriguez@atlas.com", TOMORROW_FIRST_FREE, "30")]
    elif t == "calendar/071":
        D[EV] = {"00000165", "00000091"}
    elif t == "calendar/078":
        pass  # nothing on Tuesday 2023-12-05 starts after 15:00
    elif t == "calendar/093":
        D[EV] = {"00000082"}
    # ---------------------------------------------------------------- CRM
    elif t == "customer_relationship_manager/004":
        U[CR] = _upd(["00000107"], "status", canon("Won"))
    elif t == "customer_relationship_manager/008":
        U[CR] = _upd(["00000027"], "status", canon("Won"))
    elif t == "customer_relationship_manager/009":
        U[CR] = _upd(["00000007"], "status", canon("Lead"))
    elif t == "customer_relationship_manager/019":
        D[CR] = {"00000052"}
    elif t == "customer_relationship_manager/039":
        U[CR] = _upd(["00000193"], "assigned_to_email", addr("sofia.santos@atlas.com"))
    elif t == "customer_relationship_manager/042":
        pass  # nadia has no Lead interested in Training
    elif t == "customer_relationship_manager/047":
        U[CR] = _upd(["00000034", "00000110", "00000177"], "assigned_to_email",
                     addr("sofia.santos@atlas.com"))
    elif t == "customer_relationship_manager/052":
        U[CR] = _upd(["00000027"], "assigned_to_email", addr("raj.patel@atlas.com"))
    elif t == "customer_relationship_manager/063":
        pass  # lena has no Qualified hardware customer
    elif t in ("customer_relationship_manager/071", "customer_relationship_manager/077"):
        pass  # no software Proposal last contacted on/before 2023-10-19
    elif t == "customer_relationship_manager/078":
        U[CR] = _upd(["00000088", "00000132", "00000058", "00000195"], "status", canon("Lost"))
    # -------------------------------------------------------------- email
    elif t == "email/014":
        D[EM] = {"00000066"}
    elif t == "email/017":
        D[EM] = {"00000070", "00000479"}
    elif t == "email/028":
        N[EM] = [_sent(
            "dmitri.ivanov@atlas.com", "Update on Product Launch Analysis",
            "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
            "When are you free?\n\nThanks,\n\nSam",
        )]
    elif t == "email/037":
        N[EM] = [_reply(pre, "00000001", "Thanks for the update - I will get back to you tomorrow.")]
    elif t == "email/049":
        N[EM] = [_forward(pre, "00000308", "carlos.rodriguez@atlas.com")]
    elif t == "email/054":
        N[EM] = [_forward(pre, "00000349", "raj.patel@atlas.com")]
    elif t == "email/056":
        N[EM] = [_forward(pre, "00000415", "yuki.tanaka@atlas.com")]
    elif t == "email/068":
        N[EM] = [_forward(pre, "00000429", "anaya.patel@atlas.com")]
    elif t == "email/069":
        N[EM] = [_forward(pre, "00000206", "raj.patel@atlas.com")]
    elif t == "email/072":
        N[EM] = [_forward(pre, "00000412", "dmitri.ivanov@atlas.com"),
                 _forward(pre, "00000412", "yuki.tanaka@atlas.com")]
    elif t == "email/082":
        N[EM] = [_reply(pre, "00000211", "Got it, thank you!")]
    elif t == "email/086":
        N[EM] = [_reply(pre, "00000188", "Got it, thank you!")]
    # ------------------------------------------------------- multi-domain
    elif t == "multi_domain/020":
        N[EV] = [_event(exact("Update on Supply Chain Enhancement Workshop"),
                        "chenwei.zhang@atlas.com", "2023-12-11 12:00:00", "90")]
    elif t == "multi_domain/044":
        N[EV] = [_event(exact("Catch up with yuki"), "yuki.tanaka@atlas.com",
                        "2023-12-01 15:30:00", "30")]
    elif t == "multi_domain/051":
        N[EM] = [_sent("fatima.khan@atlas.com", "Catch up soon?",
                       "We haven't caught up in a while - can you send some availability over next week?")]
    elif t == "multi_domain/056":
        pass  # met yuki on 2023-11-22 (8 days ago)
    elif t == "multi_domain/071":
        N[EM] = [_sent("kofi.mensah@atlas.com", "Overdue tasks",
                       "You have a few overdue tasks - can you update me on them?")]
    elif t == "multi_domain/084":
        N[EV] = [_event(exact("Catch up on overdue tasks"), "olga.petrova@atlas.com",
                        TOMORROW_FIRST_FREE, "30")]
    elif t == "multi_domain/089":
        pass  # carlos has no unfinished task due before 2023-11-30
    elif t == "multi_domain/096":
        N[EM] = [_sent("jinsoo.kim@atlas.com", "Update on average session duration",
                       "I noticed average session duration was less than 41 - can you update me?")]
    elif t == "multi_domain/109":
        N[EV] = [_event(exact("Discuss engaged users"), "nadia.moreau@atlas.com",
                        TOMORROW_FIRST_FREE, "30")]
    elif t in ("multi_domain/120", "multi_domain/121"):
        N[TK] = [_task(exact("Improve average session duration"), "nia.johnson@atlas.com", NEXT_FRIDAY)]
    elif t == "multi_domain/201":
        N[TK] = [_task(exact("Improve total visits"), "kofi.mensah@atlas.com", NEXT_FRIDAY)]
        N[EV] = [_event(exact("Discuss total visits"), "kofi.mensah@atlas.com",
                        TOMORROW_FIRST_FREE, "30")]
    # ------------------------------------------------- project management
    elif t == "project_management/012":
        N[TK] = [_task(loose("Create wireframe for dashboard"), "jinsoo.kim@atlas.com", ("2023-12-04",))]
    elif t == "project_management/019":
        N[TK] = [_task(loose("Fix bug in user authentication module"), "yuki.tanaka@atlas.com",
                       ("2023-12-06",))]
    elif t in ("project_management/033", "project_management/035"):
        U[TK] = _upd(["00000035"], "list_name", canon("Completed"))
    elif t == "project_management/034":
        U[TK] = _upd(["00000249", "00000272", "00000280", "00000296"], "list_name", canon("Completed"))
    elif t in ("project_management/045", "project_management/058"):
        pass  # santiago has nothing In Progress
    elif t == "project_management/048":
        U[TK] = _upd(["00000137"], "assigned_to_email", addr("yuki.tanaka@atlas.com"))
    elif t == "project_management/054":
        U[TK] = _upd(["00000214", "00000267"], "list_name", canon("Backlog"))
    elif t == "project_management/072":
        U[TK] = _upd(["00000162"], "assigned_to_email", addr("olga.petrova@atlas.com"))
    elif t == "project_management/073":
        U[TK] = _upd(["00000122"], "assigned_to_email", addr("nia.johnson@atlas.com"))
    elif t == "project_management/078":
        U[TK] = _upd(["00000066"], "assigned_to_email", addr("kofi.mensah@atlas.com"))
    else:
        return None
    return {"delete": D, "update": U, "new": N}


# ---------------------------------------------------------------------------
# State comparison
# ---------------------------------------------------------------------------


def _trace_entries(trace):
    if not isinstance(trace, (list, tuple)):
        return []
    return [e for e in trace if isinstance(e, dict)]


def _effective(table, pre_t, post_t, entries):
    """Split post rows into surviving seed rows (by id) and new rows (no id),
    moving re-created rows (a new row that got a seed id back) to the new side."""
    idc = ID_COL[table]
    pre_seed = pre_t.get("seed") or {}
    post_seed = dict(post_t.get("seed") or {})
    new_rows = [dict(r) for r in (post_t.get("new") or [])]
    recreated = set()
    deleted_seed = set()
    for e in entries:
        if e.get("ok") is not True:
            continue
        tool = e.get("tool")
        args = e.get("args") if isinstance(e.get("args"), dict) else {}
        if CREATE_TOOLS.get(tool) == table:
            rid = e.get("result")
            if isinstance(rid, str) and rid in pre_seed:
                recreated.add(rid)
        if tool in DELETE_TOOLS and DELETE_TOOLS[tool][0] == table:
            rid = args.get(DELETE_TOOLS[tool][1])
            if rid is not None and str(rid) in pre_seed:
                deleted_seed.add(str(rid))
    recreated |= {rid for rid in deleted_seed if rid in post_seed}
    if table == EM:  # emails are immutable: a changed seed row is a re-created row
        recreated |= {rid for rid, row in post_seed.items() if rid in pre_seed and row != pre_seed[rid]}
    recreated |= {rid for rid in post_seed if rid not in pre_seed}
    for rid in recreated:
        if rid in post_seed:
            row = dict(post_seed.pop(rid))
            row.pop(idc, None)
            new_rows.append(row)
    return post_seed, new_rows


def _row_matches(row, spec, columns, idc, ctx):
    for c in columns:
        if c == idc:
            continue
        m = spec.get(c)
        if m is None or not m(row.get(c), ctx):
            return False
    return True


def _match_all(rows, specs, columns, idc, ctx):
    if len(rows) != len(specs):
        return False
    used = [False] * len(rows)

    def rec(k):
        if k == len(specs):
            return True
        for i, row in enumerate(rows):
            if not used[i] and _row_matches(row, specs[k], columns, idc, ctx):
                used[i] = True
                if rec(k + 1):
                    return True
                used[i] = False
        return False

    return rec(0)


def _context(pre):
    tri = {}
    for eid, row in ((pre.get(EM) or {}).get("seed") or {}).items():
        body = row.get("body")
        if isinstance(body, str):
            tri[eid] = _trigrams(_words(body))
    return {"body_trigrams": tri}


def _check(task_id, pre, post, trace):
    exp = expected(task_id, pre)
    if exp is None:
        return False
    entries = _trace_entries(trace)

    # read-only tables and plots
    for k in STATIC_KEYS:
        if post.get(k) != pre.get(k):
            return False
    pre_plots = (pre.get("plots_data") or {}).get("file_paths") or []
    post_plots_d = post.get("plots_data")
    if not isinstance(post_plots_d, dict):
        return False
    if sorted(post_plots_d.get("file_paths") or []) != sorted(pre_plots):
        return False
    if post_plots_d.get("columns") != (pre.get("plots_data") or {}).get("columns"):
        return False

    ctx = None
    for table in TABLES:
        pre_t, post_t = pre.get(table), post.get(table)
        if not isinstance(pre_t, dict) or not isinstance(post_t, dict):
            return False
        columns = pre_t.get("columns") or []
        if post_t.get("columns") != columns:
            return False
        idc = ID_COL[table]
        pre_seed = pre_t.get("seed") or {}
        seed_rows, new_rows = _effective(table, pre_t, post_t, entries)

        deletes = exp["delete"].get(table, set())
        updates = exp["update"].get(table, {})
        if set(seed_rows) != set(pre_seed) - set(deletes):
            return False
        for rid, row in seed_rows.items():
            before = pre_seed[rid]
            if not isinstance(row, dict) or set(row) != set(before):
                return False
            want = updates.get(rid, {})
            for c, v in row.items():
                if c in want:
                    if not want[c](v, None):
                        return False
                elif v != before.get(c):
                    return False

        specs = exp["new"].get(table, [])
        if table == EM and specs and ctx is None:
            ctx = _context(pre)
        if not _match_all(new_rows, specs, columns, idc, ctx):
            return False

        if table == EM and entries:
            sent = sum(1 for e in entries if e.get("ok") is True and e.get("tool") in SEND_TOOLS)
            if sent > len(new_rows):
                return False  # an email was sent and later deleted (a send cannot be undone)
    return True


def verify(task_id, pre, post, trace, answer):
    try:
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        return "PASS" if _check(task_id, pre, post, trace) else "FAIL"
    except Exception:
        return "FAIL"


__all__ = ["verify", "expected"]
