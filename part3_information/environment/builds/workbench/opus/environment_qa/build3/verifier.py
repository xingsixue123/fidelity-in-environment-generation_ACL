"""Grader for the workplace environment.

    verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

The verdict depends only on the end state (`post` compared with `pre` plus the
change the request calls for) and two trace checks: every email that was sent
must still be there (a send cannot be undone), and a seed record that was
deleted and then "recreated" under its old id counts as a new record.  The
final answer text is never judged.  Python 3.12 standard library only.
"""

from __future__ import annotations

import itertools
import json
import os
import re

NOW_TS = "2023-11-30 00:00:00"
SLOT_TOMORROW = "2023-12-01 13:00:00"  # first free 30-minute slot on 2023-12-01
NEXT_FRIDAY = ("2023-12-08", "2023-12-01")

TABLES = {
    "emails": "email_id",
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "project_tasks": "task_id",
}
READ_ONLY = ("analytics_data", "directory_emails", "plots_data")

DELETE_TOOLS = {
    "email.delete_email": ("emails", "email_id"),
    "calendar.delete_event": ("calendar_events", "event_id"),
    "customer_relationship_manager.delete_customer": ("crm_data", "customer_id"),
    "project_management.delete_task": ("project_tasks", "task_id"),
}
EMAIL_WRITE_TOOLS = {"email.send_email", "email.reply_email", "email.forward_email"}

ADDR = {
    "aisha": "aisha.chen@atlas.com", "akira": "akira.sato@atlas.com",
    "amir": "amir.ali@atlas.com", "anaya": "anaya.patel@atlas.com",
    "carlos": "carlos.rodriguez@atlas.com", "chenwei": "chenwei.zhang@atlas.com",
    "dmitri": "dmitri.ivanov@atlas.com", "fatima": "fatima.khan@atlas.com",
    "jinsoo": "jinsoo.kim@atlas.com", "kofi": "kofi.mensah@atlas.com",
    "leila": "leila.azizi@atlas.com", "lena": "lena.schmidt@atlas.com",
    "luis": "luis.ortiz@atlas.com", "nadia": "nadia.moreau@atlas.com",
    "nia": "nia.johnson@atlas.com", "olga": "olga.petrova@atlas.com",
    "raj": "raj.patel@atlas.com", "santiago": "santiago.martinez@atlas.com",
    "sofia": "sofia.santos@atlas.com", "yuki": "yuki.tanaka@atlas.com",
}

# ---------------------------------------------------------------------------
# value predicates
# ---------------------------------------------------------------------------


def eq(v):
    """Exact value (canonical enums, dates, times, durations)."""
    return lambda x: isinstance(x, str) and x == v


def one_of(*vs):
    return lambda x: isinstance(x, str) and x in vs


def quoted(v):
    """Text the request puts in quotes: exact except surrounding whitespace."""
    return lambda x: isinstance(x, str) and x.strip() == v.strip()


def loose(v):
    """Unquoted text / text copied from the data: ignore case + surrounding ws."""
    return lambda x: isinstance(x, str) and x.strip().casefold() == v.strip().casefold()


def addr(v):
    return lambda x: isinstance(x, str) and x.strip().lower() == v.lower()


def sent_now(x):
    if isinstance(x, dict):
        return x.get("$type") == "Timestamp" and x.get("value") == NOW_TS
    return x == NOW_TS


_RE_PREFIX = re.compile(r"^\s*(?:re\s*:\s*)*", re.I)
_FW_PREFIX = re.compile(r"^\s*(?:(?:fwd|fw)\s*:\s*)*", re.I)


def prefixed_subject(orig, prefix_re):
    def p(x):
        if not isinstance(x, str):
            return False
        rest = x[prefix_re.match(x).end():]
        return rest.strip().casefold() == orig.strip().casefold()
    return p


_WORD = re.compile(r"[a-z0-9']+")


def _tokens(text):
    return _WORD.findall(text.replace("\\n", " ").lower())


def _shingles(tokens, n=4):
    if len(tokens) < n:
        return {tuple(tokens)} if tokens else set()
    return {tuple(tokens[i:i + n]) for i in range(len(tokens) - n + 1)}


def _near_copy_of_other_email(remainder, orig_body, pre):
    """Does the extra text of a forward reproduce (even nearly) another email body?"""
    rem_tokens = _tokens(remainder)
    if len(rem_tokens) < 4:
        return False
    rem_sh = _shingles(rem_tokens)
    rem_str = " ".join(rem_tokens)
    for row in pre["emails"]["seed"].values():
        body = row.get("body")
        if not isinstance(body, str) or body == orig_body:
            continue
        toks = _tokens(body)
        if not toks:
            continue
        if len(toks) < 4:
            if " ".join(toks) in rem_str:
                return True
            continue
        sh = _shingles(toks)
        if len(sh & rem_sh) >= 0.5 * len(sh):
            return True
    return False


def forward_body(orig, pre):
    def p(x):
        if not isinstance(x, str):
            return False
        i = x.find(orig)
        if i < 0:
            return False
        remainder = x[:i] + "\n" + x[i + len(orig):]
        if not remainder.strip():
            return True
        return not _near_copy_of_other_email(remainder, orig, pre)
    return p


# ---------------------------------------------------------------------------
# expected-change builders
# ---------------------------------------------------------------------------


def _new_email(to, subject_pred, body_pred):
    return {
        "inbox/outbox": eq("outbox"),
        "sender/recipient": addr(to),
        "subject": subject_pred,
        "sent_datetime": sent_now,
        "body": body_pred,
    }


def send(to, subject, body):
    return lambda pre: _new_email(to, quoted(subject), quoted(body))


def reply(src_id, body):
    def b(pre):
        src = pre["emails"]["seed"][src_id]
        return _new_email(src["sender/recipient"],
                          prefixed_subject(src["subject"], _RE_PREFIX), quoted(body))
    return b


def forward(src_id, to):
    def b(pre):
        src = pre["emails"]["seed"][src_id]
        return _new_email(to, prefixed_subject(src["subject"], _FW_PREFIX),
                          forward_body(src["body"], pre))
    return b


def event(name_pred, who, start, duration):
    return lambda pre: {
        "event_name": name_pred,
        "participant_email": addr(who),
        "event_start": eq(start),
        "duration": eq(duration),
    }


def task(name_pred, who, list_name, due_pred, board):
    return lambda pre: {
        "task_name": name_pred,
        "assigned_to_email": addr(who),
        "list_name": eq(list_name),
        "due_date": due_pred,
        "board": eq(board),
    }


def X(**tables):
    """Expected change: table -> dict(delete=[ids], update={id: {col: pred}}, new=[builders])."""
    return tables


def D(*ids):
    return {"delete": list(ids)}


def U(updates):
    return {"update": updates}


def N(*builders):
    return {"new": list(builders)}


def _upd(ids, col, pred):
    return {i: {col: pred} for i in ids}


NO_CHANGE = X()

EXPECTED = {
    # ---------------------------------------------------------------- calendar
    "calendar/001": X(calendar_events=D("00000256")),
    "calendar/016": X(calendar_events=U({"00000185": {"event_name": loose("feedback discussion")}})),
    "calendar/021": X(calendar_events=U({"00000062": {"event_start": eq("2023-12-04 16:00:00")}})),
    "calendar/030": X(calendar_events=D("00000091")),
    "calendar/038": X(calendar_events=D("00000121")),
    "calendar/039": X(calendar_events=D("00000047")),
    "calendar/060": NO_CHANGE,  # met sofia on 2023-11-27
    "calendar/064": X(calendar_events=N(event(quoted("catch-up"), ADDR["amir"], SLOT_TOMORROW, "30"))),
    "calendar/069": X(calendar_events=N(event(quoted("catch-up"), ADDR["carlos"], SLOT_TOMORROW, "30"))),
    "calendar/071": X(calendar_events=D("00000165", "00000091")),
    "calendar/078": NO_CHANGE,  # nothing starts after 15:00 on Tue 2023-12-05
    "calendar/093": X(calendar_events=D("00000082")),
    # --------------------------------------------------------------------- CRM
    "customer_relationship_manager/004": X(crm_data=U({"00000107": {"status": eq("Won")}})),
    "customer_relationship_manager/008": X(crm_data=U({"00000027": {"status": eq("Won")}})),
    "customer_relationship_manager/009": X(crm_data=U({"00000007": {"status": eq("Lead")}})),
    "customer_relationship_manager/019": X(crm_data=D("00000052")),
    "customer_relationship_manager/039": X(crm_data=U({"00000193": {"assigned_to_email": addr(ADDR["sofia"])}})),
    "customer_relationship_manager/042": NO_CHANGE,  # Nadia has no Training customer with status Lead
    "customer_relationship_manager/047": X(crm_data=U(_upd(
        ["00000034", "00000110", "00000177"], "assigned_to_email", addr(ADDR["sofia"])))),
    "customer_relationship_manager/052": X(crm_data=U({"00000027": {"assigned_to_email": addr(ADDR["raj"])}})),
    "customer_relationship_manager/063": NO_CHANGE,  # Lena has no Qualified Hardware customer
    "customer_relationship_manager/071": NO_CHANGE,  # no Software proposal older than 2023-10-19
    "customer_relationship_manager/077": NO_CHANGE,
    "customer_relationship_manager/078": X(crm_data=U(_upd(
        ["00000088", "00000132", "00000058", "00000195"], "status", eq("Lost")))),
    # ------------------------------------------------------------------- email
    "email/014": X(emails=D("00000066")),
    "email/017": X(emails=D("00000070", "00000479")),
    "email/028": X(emails=N(send(
        ADDR["dmitri"], "Update on Product Launch Analysis",
        "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
        "When are you free?\n\nThanks,\n\nSam"))),
    "email/037": X(emails=N(reply("00000001", "Thanks for the update - I will get back to you tomorrow."))),
    "email/049": X(emails=N(forward("00000308", ADDR["carlos"]))),
    "email/054": X(emails=N(forward("00000349", ADDR["raj"]))),
    "email/056": X(emails=N(forward("00000415", ADDR["yuki"]))),
    "email/068": X(emails=N(forward("00000429", ADDR["anaya"]))),
    "email/069": X(emails=N(forward("00000206", ADDR["raj"]))),
    "email/072": X(emails=N(forward("00000412", ADDR["dmitri"]), forward("00000412", ADDR["yuki"]))),
    "email/082": X(emails=N(reply("00000211", "Got it, thank you!"))),
    "email/086": X(emails=N(reply("00000188", "Got it, thank you!"))),
    # ------------------------------------------------------------ multi-domain
    "multi_domain/020": X(calendar_events=N(event(
        quoted("Update on Supply Chain Enhancement Workshop"), ADDR["chenwei"], "2023-12-11 12:00:00", "90"))),
    "multi_domain/044": X(calendar_events=N(event(
        quoted("Catch up with yuki"), ADDR["yuki"], "2023-12-01 15:30:00", "30"))),
    "multi_domain/051": X(emails=N(send(
        ADDR["fatima"], "Catch up soon?",
        "We haven't caught up in a while - can you send some availability over next week?"))),
    "multi_domain/056": NO_CHANGE,  # met yuki on 2023-11-22 (< 10 days ago)
    "multi_domain/071": X(emails=N(send(
        ADDR["kofi"], "Overdue tasks", "You have a few overdue tasks - can you update me on them?"))),
    "multi_domain/084": X(calendar_events=N(event(
        quoted("Catch up on overdue tasks"), ADDR["olga"], SLOT_TOMORROW, "30"))),
    "multi_domain/089": NO_CHANGE,  # carlos's only unfinished task is due 2023-11-30 (not overdue)
    "multi_domain/096": X(emails=N(send(
        "jinsoo.kim@atlas.com", "Update on average session duration",
        "I noticed average session duration was less than 41 - can you update me?"))),
    "multi_domain/109": X(calendar_events=N(event(
        quoted("Discuss engaged users"), ADDR["nadia"], SLOT_TOMORROW, "30"))),
    "multi_domain/120": X(project_tasks=N(task(
        quoted("Improve average session duration"), ADDR["nia"], "Backlog", one_of(*NEXT_FRIDAY), "Front end"))),
    "multi_domain/121": X(project_tasks=N(task(
        quoted("Improve average session duration"), ADDR["nia"], "Backlog", one_of(*NEXT_FRIDAY), "Front end"))),
    "multi_domain/201": X(
        project_tasks=N(task(quoted("Improve total visits"), ADDR["kofi"], "Backlog",
                             one_of(*NEXT_FRIDAY), "Front end")),
        calendar_events=N(event(quoted("Discuss total visits"), ADDR["kofi"], SLOT_TOMORROW, "30"))),
    # ------------------------------------------------------- project management
    "project_management/012": X(project_tasks=N(task(
        loose("Create wireframe for dashboard"), ADDR["jinsoo"], "Backlog", eq("2023-12-04"), "Front end"))),
    "project_management/019": X(project_tasks=N(task(
        loose("Fix bug in user authentication module"), ADDR["yuki"], "Backlog", eq("2023-12-06"), "Front end"))),
    "project_management/033": X(project_tasks=U({"00000035": {"list_name": eq("Completed")}})),
    "project_management/034": X(project_tasks=U(_upd(
        ["00000249", "00000272", "00000280", "00000296"], "list_name", eq("Completed")))),
    "project_management/035": X(project_tasks=U({"00000035": {"list_name": eq("Completed")}})),
    "project_management/045": NO_CHANGE,  # santiago has nothing In Progress
    "project_management/048": X(project_tasks=U({"00000137": {"assigned_to_email": addr(ADDR["yuki"])}})),
    "project_management/054": X(project_tasks=U(_upd(["00000214", "00000267"], "list_name", eq("Backlog")))),
    "project_management/058": NO_CHANGE,  # santiago has nothing In Progress
    "project_management/072": X(project_tasks=U({"00000162": {"assigned_to_email": addr(ADDR["olga"])}})),
    "project_management/073": X(project_tasks=U({"00000122": {"assigned_to_email": addr(ADDR["nia"])}})),
    "project_management/078": X(project_tasks=U({"00000066": {"assigned_to_email": addr(ADDR["kofi"])}})),
}

# ---------------------------------------------------------------------------
# comparison
# ---------------------------------------------------------------------------


def _deleted_ids(trace):
    out = {t: set() for t in TABLES}
    n_email_writes = 0
    for entry in trace or []:
        if not isinstance(entry, dict) or entry.get("ok") is not True:
            continue
        tool = entry.get("tool")
        args = entry.get("args") if isinstance(entry.get("args"), dict) else {}
        if tool in DELETE_TOOLS:
            tname, arg = DELETE_TOOLS[tool]
            v = args.get(arg)
            if v is not None:
                out[tname].add(v if isinstance(v, str) else str(v))
        elif tool in EMAIL_WRITE_TOOLS:
            n_email_writes += 1
    return out, n_email_writes


def _effective_rows(tname, pre_t, post_t, deleted):
    """Split post rows into (seed dict, new list), treating re-used ids as new."""
    idcol = TABLES[tname]
    seed, new = {}, []
    for rid, row in post_t["seed"].items():
        if not isinstance(row, dict):
            raise ValueError("bad row")
        if rid in deleted or rid not in pre_t["seed"]:
            r = dict(row)
            r.pop(idcol, None)
            new.append(r)
        else:
            seed[rid] = row
    for row in post_t["new"]:
        if not isinstance(row, dict):
            raise ValueError("bad row")
        r = dict(row)
        r.pop(idcol, None)
        new.append(r)
    return seed, new


def _check_table(tname, pre_t, post_t, exp, deleted, pre):
    if not isinstance(post_t, dict) or not isinstance(post_t.get("seed"), dict) \
            or not isinstance(post_t.get("new"), list):
        return False, None
    if post_t.get("columns") != pre_t.get("columns"):
        return False, None
    idcol = TABLES[tname]
    seed, new = _effective_rows(tname, pre_t, post_t, deleted)
    deletes = set(exp.get("delete", []))
    updates = exp.get("update", {})
    expected_ids = set(pre_t["seed"]) - deletes
    if set(seed) != expected_ids:
        return False, new
    for rid in expected_ids:
        prow, orow = seed[rid], pre_t["seed"][rid]
        upd = updates.get(rid, {})
        for c in set(prow) | set(orow):
            if c in upd:
                if not upd[c](prow.get(c)):
                    return False, new
            elif prow.get(c) != orow.get(c):
                return False, new
    preds = [b(pre) for b in exp.get("new", [])]
    if len(new) != len(preds):
        return False, new
    cols = [c for c in pre_t["columns"] if c != idcol]

    def row_ok(row, pred):
        return all(pred[c](row.get(c)) for c in cols)

    if preds:
        ok = any(all(row_ok(new[i], preds[j]) for j, i in enumerate(perm))
                 for perm in itertools.permutations(range(len(new))))
        if not ok:
            return False, new
    return True, new


def _default_pre():
    d = os.environ.get("EDRIFT_PRE_STATES") or (
        "<data>/"
        "pre_states")
    with open(os.path.join(d, "state_000.json"), "r", encoding="utf-8") as f:
        return json.load(f)


def _verify(task_id, pre, post, trace):
    if task_id not in EXPECTED or not isinstance(post, dict):
        return False
    if not isinstance(pre, dict) or any(not isinstance(pre.get(t), dict) for t in TABLES):
        pre = _default_pre()
    exp = EXPECTED[task_id]
    for k in READ_ONLY:
        if post.get(k) != pre.get(k):
            return False
    if trace is not None and not isinstance(trace, list):
        trace = []
    deleted, n_email_writes = _deleted_ids(trace)
    n_new_emails = None
    for tname in TABLES:
        ok, new = _check_table(tname, pre[tname], post.get(tname), exp.get(tname, {}),
                               deleted[tname], pre)
        if not ok:
            return False
        if tname == "emails":
            n_new_emails = len(new)
    # a sent email cannot be undone: every successful send must survive
    if n_new_emails is None or n_email_writes > n_new_emails:
        return False
    return True


def verify(task_id, pre, post, trace, answer):
    try:
        return "PASS" if _verify(task_id, pre, post, trace) else "FAIL"
    except Exception:
        return "FAIL"
