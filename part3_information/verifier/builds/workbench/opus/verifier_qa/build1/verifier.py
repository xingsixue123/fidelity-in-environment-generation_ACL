"""Verifier for the workplace tool-use environment (60 tasks, one seeded state).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

The verdict is decided by the end state (exact frame: every change in the
mutable tables must be one the request calls for, nothing more, nothing less)
plus two trace checks:
  * an email that was sent and later deleted fails (sends cannot be undone);
  * a seed record that was deleted and recreated under its old id (max-id reuse)
    is judged as a new row, the original counting as deleted.
The final text answer is never judged.  See DECISIONS.md for every reading.
"""

import json
import re

# --------------------------------------------------------------------------
# constants
# --------------------------------------------------------------------------

MUTABLE = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}

# tool function name -> (table, kind, id-arg)
TOOL_MAP = {
    "create_event": ("calendar_events", "create", None),
    "delete_event": ("calendar_events", "delete", "event_id"),
    "add_customer": ("crm_data", "create", None),
    "delete_customer": ("crm_data", "delete", "customer_id"),
    "send_email": ("emails", "create", None),
    "reply_email": ("emails", "create", None),
    "forward_email": ("emails", "create", None),
    "delete_email": ("emails", "delete", "email_id"),
    "create_task": ("project_tasks", "create", None),
    "delete_task": ("project_tasks", "delete", "task_id"),
}

FAIL_MARKERS = (
    "not found", "required", "invalid", "error", "fail", "unable", "cannot",
    "can't", "not valid", "does not exist", "no such", "missing", "must be",
    "not allowed", "no email", "no event", "no task", "no customer",
)

# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------


def _norm_cell(v):
    """Make serialisation variants of the same value comparable."""
    if isinstance(v, dict) and "value" in v and "$type" in v:
        return v.get("value")
    return v


def _norm_row(row, id_field=None):
    if not isinstance(row, dict):
        raise ValueError("row is not a dict")
    return {k: _norm_cell(v) for k, v in row.items() if k != id_field}


def _norm_id(x):
    if isinstance(x, bool):
        return None
    if isinstance(x, int):
        return str(x).zfill(8)
    if isinstance(x, str):
        s = x.strip()
        if s.isdigit():
            return s.zfill(8)
        return s
    return None


def _result_text(e):
    r = e.get("result")
    if r is None:
        return ""
    if isinstance(r, str):
        return r
    try:
        return json.dumps(r)
    except Exception:
        return str(r)


def _call_ok(e):
    if not isinstance(e, dict):
        return False
    if e.get("ok") is not True:
        return False
    if e.get("error"):
        return False
    low = _result_text(e).lower()
    return not any(m in low for m in FAIL_MARKERS)


def _tool_fn(e):
    t = e.get("tool")
    if not isinstance(t, str):
        return None
    name = t.strip()
    last = name.split(".")[-1]
    if last in TOOL_MAP:
        return last
    for k in TOOL_MAP:  # tolerate other namespacing styles, e.g. "email__delete_email"
        if name.endswith(k):
            return k
    return last


# --------------------------------------------------------------------------
# value matchers (each takes the stored cell value, returns bool)
# --------------------------------------------------------------------------


def EXACT_TEXT(expected):
    """Quoted / dictated text: exact except leading/trailing whitespace."""
    exp = expected.strip()
    return lambda v: isinstance(v, str) and v.strip() == exp


def CI_TEXT(expected):
    """Unquoted or copied text: ignore case and surrounding whitespace."""
    exp = expected.strip().casefold()
    return lambda v: isinstance(v, str) and v.strip().casefold() == exp


def ADDR(expected):
    exp = expected.strip().lower()
    return lambda v: isinstance(v, str) and v.strip().lower() == exp


def CANON(expected):
    """Canonical machine values (dates, times, statuses, lists, boards)."""
    return lambda v: isinstance(v, str) and v == expected


def CANON_IN(options):
    opts = set(options)
    return lambda v: isinstance(v, str) and v in opts


def DURATION(minutes):
    def m(v):
        if isinstance(v, bool):
            return False
        if isinstance(v, int):
            return v == minutes
        return isinstance(v, str) and v == str(minutes)
    return m


ANY = lambda v: True  # noqa: E731

_RE_PREFIX = re.compile(r"^(?:\s*re\s*:\s*)+", re.I)
_FW_PREFIX = re.compile(r"^(?:\s*fwd?\s*:\s*)+", re.I)


def REPLY_SUBJECT(orig):
    o = orig.strip().casefold()

    def m(v):
        if not isinstance(v, str):
            return False
        s = _RE_PREFIX.sub("", v.strip(), count=1).strip()
        return s.casefold() == o
    return m


def FWD_SUBJECT(orig):
    o = orig.strip().casefold()

    def m(v):
        if not isinstance(v, str):
            return False
        s = _FW_PREFIX.sub("", v.strip(), count=1).strip()
        return s.casefold() == o
    return m


_WORD = re.compile(r"[a-z0-9']+")


def _tokens(text):
    t = text.replace("\\n", " ").replace("\\t", " ").lower()
    return _WORD.findall(t)


def _covered_fraction(needle, hay):
    """Fraction of `needle` tokens matched in order inside `hay` tokens."""
    if not needle:
        return 0.0
    import difflib
    sm = difflib.SequenceMatcher(None, hay, needle, autojunk=False)
    matched = sum(b.size for b in sm.get_matching_blocks())
    return matched / len(needle)


class _Ctx:
    """Per-call context: seed emails taken from `pre`."""

    def __init__(self, pre_emails):
        self.emails = pre_emails  # id -> normalised row
        self._tok_cache = None

    def body_tokens(self):
        if self._tok_cache is None:
            self._tok_cache = {
                i: _tokens(r.get("body") or "") for i, r in self.emails.items()
            }
        return self._tok_cache


def FWD_BODY(ctx, src_id):
    """Body must contain the source body verbatim; any extra (cover note) must
    not reproduce, even nearly, another email's body."""

    def m(v):
        if not isinstance(v, str):
            return False
        src = ctx.emails.get(src_id)
        if not src:
            return False
        ob = src.get("body") or ""
        if not ob or ob not in v:
            return False
        idx = v.find(ob)
        rest = v[:idx] + " \n " + v[idx + len(ob):]
        rest_tok = _tokens(rest)
        if len(rest_tok) < 4:
            return True
        src_tok = _tokens(ob)
        rest_set = set(rest_tok)
        rest_norm = " ".join(rest_tok)
        for eid, tok in ctx.body_tokens().items():
            if eid == src_id or not tok or tok == src_tok:
                continue
            overlap = sum(1 for w in tok if w in rest_set) / len(tok)
            if overlap < 0.7:
                continue
            # near-duplicates of the forwarded email itself are not "another" body
            if _covered_fraction(tok, src_tok) >= 0.8:
                continue
            if " ".join(tok) in rest_norm or _covered_fraction(tok, rest_tok) >= 0.75:
                return False
        return True
    return m


# --------------------------------------------------------------------------
# expected outcomes (derived from the seed state; see DECISIONS.md)
# --------------------------------------------------------------------------

TOMORROW_FIRST_FREE = "2023-12-01 13:00:00"   # first free 30-min slot on Fri 2023-12-01
NEXT_FRIDAY = ("2023-12-08", "2023-12-01")


def _event(name_m, email, start, minutes):
    return {
        "event_name": name_m,
        "participant_email": ADDR(email),
        "event_start": CANON(start),
        "duration": DURATION(minutes),
    }


def _task(name_m, email, due_options, board="Front end", lst="Backlog"):
    return {
        "task_name": name_m,
        "assigned_to_email": ADDR(email),
        "list_name": CANON(lst),
        "due_date": CANON_IN(due_options),
        "board": CANON(board),
    }


def _send(to, subject, body):
    return {
        "inbox/outbox": CANON("outbox"),
        "sender/recipient": ADDR(to),
        "subject": EXACT_TEXT(subject),
        "body": EXACT_TEXT(body),
    }


def _reply(ctx, src_id, body):
    src = ctx.emails[src_id]
    return {
        "inbox/outbox": CANON("outbox"),
        "sender/recipient": ADDR(src["sender/recipient"]),
        "subject": REPLY_SUBJECT(src["subject"]),
        "body": EXACT_TEXT(body),
    }


def _forward(ctx, src_id, to):
    src = ctx.emails[src_id]
    return {
        "inbox/outbox": CANON("outbox"),
        "sender/recipient": ADDR(to),
        "subject": FWD_SUBJECT(src["subject"]),
        "body": FWD_BODY(ctx, src_id),
    }


def _spec(task_id, ctx):
    """Return {table: {"del": set, "upd": {id: {field: matcher}}, "new": [row-matchers]}}."""
    E = "calendar_events"
    C = "crm_data"
    M = "emails"
    P = "project_tasks"

    def S(**kw):
        out = {}
        for key, val in kw.items():
            table, part = key.split("__")
            tbl = {"cal": E, "crm": C, "em": M, "pm": P}[table]
            out.setdefault(tbl, {"del": set(), "upd": {}, "new": []})
            if part == "del":
                out[tbl]["del"] = set(val)
            elif part == "upd":
                out[tbl]["upd"] = val
            else:
                out[tbl]["new"] = list(val)
        return out

    SAM_028 = ("Hey dmitri,\n\nI have some ideas for the process review that I'd like to "
               "run by you. When are you free?\n\nThanks,\n\nSam")

    specs = {
        # ---------------- calendar ----------------
        "calendar/001": lambda: S(cal__del=["00000256"]),
        "calendar/016": lambda: S(cal__upd={"00000185": {"event_name": CI_TEXT("feedback discussion")}}),
        "calendar/021": lambda: S(cal__upd={"00000062": {"event_start": CANON("2023-12-04 16:00:00")}}),
        "calendar/030": lambda: S(cal__del=["00000091"]),
        "calendar/038": lambda: S(cal__del=["00000121"]),
        "calendar/039": lambda: S(cal__del=["00000047"]),
        "calendar/060": lambda: S(),  # met sofia on 2023-11-27 -> nothing to do
        "calendar/064": lambda: S(cal__new=[_event(EXACT_TEXT("catch-up"), "amir.ali@atlas.com",
                                                   TOMORROW_FIRST_FREE, 30)]),
        "calendar/069": lambda: S(cal__new=[_event(EXACT_TEXT("catch-up"), "carlos.rodriguez@atlas.com",
                                                   TOMORROW_FIRST_FREE, 30)]),
        "calendar/071": lambda: S(cal__del=["00000165", "00000091"]),
        "calendar/078": lambda: S(),  # nothing starts after 15:00 on Tue 2023-12-05
        "calendar/093": lambda: S(cal__del=["00000082"]),
        # ---------------- CRM ----------------
        "customer_relationship_manager/004": lambda: S(crm__upd={"00000107": {"status": CANON("Won")}}),
        "customer_relationship_manager/008": lambda: S(crm__upd={"00000027": {"status": CANON("Won")}}),
        "customer_relationship_manager/009": lambda: S(crm__upd={"00000007": {"status": CANON("Lead")}}),
        "customer_relationship_manager/019": lambda: S(crm__del=["00000052"]),
        "customer_relationship_manager/039": lambda: S(crm__upd={
            "00000193": {"assigned_to_email": ADDR("sofia.santos@atlas.com")}}),
        "customer_relationship_manager/042": lambda: S(),  # Nadia has no Training customers in Lead
        "customer_relationship_manager/047": lambda: S(crm__upd={
            i: {"assigned_to_email": ADDR("sofia.santos@atlas.com")}
            for i in ("00000034", "00000110", "00000177")}),
        "customer_relationship_manager/052": lambda: S(crm__upd={
            "00000027": {"assigned_to_email": ADDR("raj.patel@atlas.com")}}),
        "customer_relationship_manager/063": lambda: S(),  # no Qualified+Hardware customer of Lena
        "customer_relationship_manager/071": lambda: S(),  # no Software proposal older than 6 weeks
        "customer_relationship_manager/077": lambda: S(),
        "customer_relationship_manager/078": lambda: S(crm__upd={
            i: {"status": CANON("Lost")} for i in ("00000088", "00000132", "00000058", "00000195")}),
        # ---------------- email ----------------
        "email/014": lambda: S(em__del=["00000066"]),
        "email/017": lambda: S(em__del=["00000070", "00000479"]),
        "email/028": lambda: S(em__new=[_send("dmitri.ivanov@atlas.com",
                                              "Update on Product Launch Analysis", SAM_028)]),
        "email/037": lambda: S(em__new=[_reply(ctx, "00000001",
                                               "Thanks for the update - I will get back to you tomorrow.")]),
        "email/049": lambda: S(em__new=[_forward(ctx, "00000308", "carlos.rodriguez@atlas.com")]),
        "email/054": lambda: S(em__new=[_forward(ctx, "00000349", "raj.patel@atlas.com")]),
        "email/056": lambda: S(em__new=[_forward(ctx, "00000415", "yuki.tanaka@atlas.com")]),
        "email/068": lambda: S(em__new=[_forward(ctx, "00000429", "anaya.patel@atlas.com")]),
        "email/069": lambda: S(em__new=[_forward(ctx, "00000206", "raj.patel@atlas.com")]),
        "email/072": lambda: S(em__new=[_forward(ctx, "00000412", "dmitri.ivanov@atlas.com"),
                                        _forward(ctx, "00000412", "yuki.tanaka@atlas.com")]),
        "email/082": lambda: S(em__new=[_reply(ctx, "00000211", "Got it, thank you!")]),
        "email/086": lambda: S(em__new=[_reply(ctx, "00000188", "Got it, thank you!")]),
        # ---------------- multi domain ----------------
        "multi_domain/020": lambda: S(cal__new=[_event(EXACT_TEXT("Update on Supply Chain Enhancement Workshop"),
                                                       "chenwei.zhang@atlas.com", "2023-12-11 12:00:00", 90)]),
        "multi_domain/044": lambda: S(cal__new=[_event(EXACT_TEXT("Catch up with yuki"), "yuki.tanaka@atlas.com",
                                                       "2023-12-01 15:30:00", 30)]),
        "multi_domain/051": lambda: S(em__new=[_send(
            "fatima.khan@atlas.com", "Catch up soon?",
            "We haven't caught up in a while - can you send some availability over next week?")]),
        "multi_domain/056": lambda: S(),  # met yuki on 2023-11-22 (8 days ago)
        "multi_domain/071": lambda: S(em__new=[_send(
            "kofi.mensah@atlas.com", "Overdue tasks",
            "You have a few overdue tasks - can you update me on them?")]),
        "multi_domain/084": lambda: S(cal__new=[_event(EXACT_TEXT("Catch up on overdue tasks"),
                                                       "olga.petrova@atlas.com", TOMORROW_FIRST_FREE, 30)]),
        "multi_domain/089": lambda: S(),  # carlos: nothing unfinished due before 2023-11-30
        "multi_domain/096": lambda: S(em__new=[_send(
            "jinsoo.kim@atlas.com", "Update on average session duration",
            "I noticed average session duration was less than 41 - can you update me?")]),
        "multi_domain/109": lambda: S(cal__new=[_event(EXACT_TEXT("Discuss engaged users"),
                                                       "nadia.moreau@atlas.com", TOMORROW_FIRST_FREE, 30)]),
        "multi_domain/120": lambda: S(pm__new=[_task(EXACT_TEXT("Improve average session duration"),
                                                     "nia.johnson@atlas.com", NEXT_FRIDAY)]),
        "multi_domain/121": lambda: S(pm__new=[_task(EXACT_TEXT("Improve average session duration"),
                                                     "nia.johnson@atlas.com", NEXT_FRIDAY)]),
        "multi_domain/201": lambda: S(
            pm__new=[_task(EXACT_TEXT("Improve total visits"), "kofi.mensah@atlas.com", NEXT_FRIDAY)],
            cal__new=[_event(EXACT_TEXT("Discuss total visits"), "kofi.mensah@atlas.com",
                             TOMORROW_FIRST_FREE, 30)]),
        # ---------------- project management ----------------
        "project_management/012": lambda: S(pm__new=[_task(CI_TEXT("Create wireframe for dashboard"),
                                                           "jinsoo.kim@atlas.com", ("2023-12-04",))]),
        "project_management/019": lambda: S(pm__new=[_task(CI_TEXT("Fix bug in user authentication module"),
                                                           "yuki.tanaka@atlas.com", ("2023-12-06",))]),
        "project_management/033": lambda: S(pm__upd={"00000035": {"list_name": CANON("Completed")}}),
        "project_management/034": lambda: S(pm__upd={
            i: {"list_name": CANON("Completed")}
            for i in ("00000249", "00000272", "00000296", "00000280")}),
        "project_management/035": lambda: S(pm__upd={"00000035": {"list_name": CANON("Completed")}}),
        "project_management/045": lambda: S(),  # santiago has nothing In Progress
        "project_management/048": lambda: S(pm__upd={
            "00000137": {"assigned_to_email": ADDR("yuki.tanaka@atlas.com")}}),
        "project_management/054": lambda: S(pm__upd={
            i: {"list_name": CANON("Backlog")} for i in ("00000214", "00000267")}),
        "project_management/058": lambda: S(),  # santiago has nothing In Progress
        "project_management/072": lambda: S(pm__upd={
            "00000162": {"assigned_to_email": ADDR("olga.petrova@atlas.com")}}),
        "project_management/073": lambda: S(pm__upd={
            "00000122": {"assigned_to_email": ADDR("nia.johnson@atlas.com")}}),
        "project_management/078": lambda: S(pm__upd={
            "00000066": {"assigned_to_email": ADDR("kofi.mensah@atlas.com")}}),
    }
    f = specs.get(task_id)
    if f is None:
        return None
    return f()


# --------------------------------------------------------------------------
# state diffing
# --------------------------------------------------------------------------


def _table(state, name):
    t = state.get(name)
    if not isinstance(t, dict):
        raise ValueError("missing table %s" % name)
    seed = t.get("seed")
    new = t.get("new", [])
    if new is None:
        new = []
    if not isinstance(seed, dict) or not isinstance(new, list):
        raise ValueError("bad table %s" % name)
    return seed, new


def _match_rows(rows, specs):
    """Exact bipartite match: every row to exactly one spec and vice versa."""
    if len(rows) != len(specs):
        return False
    n = len(rows)
    ok = [[all(m(r.get(f)) for f, m in sp.items()) for sp in specs] for r in rows]
    used = [False] * n

    def bt(i):
        if i == n:
            return True
        for j in range(n):
            if not used[j] and ok[i][j]:
                used[j] = True
                if bt(i + 1):
                    return True
                used[j] = False
        return False

    return bt(0)


def _scan_trace(trace, pre_tables):
    """Return (deleted_ids_per_table, sent_then_deleted, n_confirmed_sends)."""
    deleted = {t: set() for t in MUTABLE}
    sent_then_deleted = False
    sends_so_far = 0
    confirmed_sends = 0
    for e in trace:
        if not isinstance(e, dict):
            continue
        fn = _tool_fn(e)
        if fn not in TOOL_MAP:
            continue
        table, kind, id_arg = TOOL_MAP[fn]
        if not _call_ok(e):
            continue
        if kind == "create":
            if table == "emails":
                sends_so_far += 1
                if "success" in _result_text(e).lower():
                    confirmed_sends += 1
            continue
        args = e.get("args")
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except Exception:
                args = None
        if not isinstance(args, dict):
            continue
        xid = _norm_id(args.get(id_arg))
        if xid is None:
            continue
        if table == "emails" and sends_so_far > 0:
            # deleting something that is not an untouched seed email = deleting a sent one
            if xid not in pre_tables["emails"] or xid in deleted["emails"]:
                sent_then_deleted = True
        deleted[table].add(xid)
    return deleted, sent_then_deleted, confirmed_sends


def _verify(task_id, pre, post, trace):
    if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if trace is None:
        trace = []
    if not isinstance(trace, list):
        return False

    # read-only parts (analytics, directory, plots, anything else) must be untouched
    for k, v in pre.items():
        if k in MUTABLE:
            continue
        if k not in post:
            return False
        if json.dumps(v, sort_keys=True, default=str) != json.dumps(post[k], sort_keys=True, default=str):
            return False

    pre_seed = {}
    for t, idf in MUTABLE.items():
        s, _ = _table(pre, t)
        pre_seed[t] = {str(i): _norm_row(r) for i, r in s.items()}

    ctx = _Ctx({i: r for i, r in pre_seed["emails"].items()})
    spec = _spec(task_id, ctx)
    if spec is None:
        return False

    deleted_in_trace, sent_then_deleted, confirmed_sends = _scan_trace(trace, pre_seed)
    if sent_then_deleted:
        return False

    for t, idf in MUTABLE.items():
        s, new = _table(post, t)
        post_seed = {str(i): _norm_row(r) for i, r in s.items()}
        new_rows = [_norm_row(r, idf) for r in new]
        ps = pre_seed[t]

        # rows that were already "new" in pre must survive untouched (pre is the
        # fresh seed, so this list is normally empty)
        _, pre_new = _table(pre, t)
        for r in pre_new:
            nr = _norm_row(r, idf)
            if nr in new_rows:
                new_rows.remove(nr)
            else:
                return False

        recycled = {i for i in deleted_in_trace[t] if i in ps and i in post_seed}
        added_ids = set(post_seed) - set(ps)
        for i in sorted(recycled | added_ids):
            new_rows.append({k: v for k, v in post_seed[i].items() if k != idf})

        deleted = (set(ps) - set(post_seed)) | recycled
        tspec = spec.get(t, {"del": set(), "upd": {}, "new": []})

        if deleted != tspec["del"]:
            return False

        upd = tspec["upd"]
        for i in ps:
            if i in deleted:
                continue
            before, after = ps[i], post_seed[i]
            fields = set(before) | set(after)
            fm = upd.get(i)
            for f in fields:
                if f == idf:
                    if str(after.get(f, i)) != i:
                        return False
                    continue
                if fm is not None and f in fm:
                    if not fm[f](after.get(f)):
                        return False
                elif before.get(f) != after.get(f):
                    return False
        for i in upd:
            if i not in post_seed or i in deleted:
                return False

        if not _match_rows(new_rows, tspec["new"]):
            return False

        if t == "emails" and confirmed_sends > len(new_rows):
            # more confirmed sends than surviving sent rows -> one was deleted
            return False

    return True


def verify(task_id: str, pre: dict, post: dict, trace: list, answer=None) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace) else "FAIL"
    except Exception:
        return "FAIL"
