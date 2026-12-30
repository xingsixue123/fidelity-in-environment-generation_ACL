"""Verifier for the workplace tool-use evaluation environment.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Approach
--------
For every task the expected end state is derived *by rule* from the `pre` state
(e.g. "the first event on 2023-12-13", "all of Lena's Hardware customers in
Qualified"), which yields one or more acceptable expectations.  The actual `post`
state is then compared against each expectation:

* calendar / CRM / project tasks: the multiset of canonicalised records (record
  ids ignored, so delete+recreate is equivalent to an update) must equal the
  expected multiset exactly; created records may use wildcards / value sets.
* emails: the inbox must equal the expected inbox exactly; every new (outbox)
  email, expanded per recipient, must be matched one-to-one to an expected
  send / forward / reply, with no extras.
* analytics and plots are read-only / harmless and are ignored.

Analytics data is not part of the state (only a hash), so the condition of the
analytics-conditional tasks is decided from the analytics tool results present
in the trace; if the trace does not settle the condition the episode FAILs.

Every interpretation choice is documented in DECISIONS.md.
"""

import ast
import json
import re
from collections import Counter
from datetime import date, datetime, timedelta

NOW = datetime(2023, 11, 30, 0, 0, 0)
TODAY = NOW.date()
TOMORROW = TODAY + timedelta(days=1)
WORK_START_MIN = 9 * 60
WORK_END_MIN = 18 * 60

# --------------------------------------------------------------------------
# generic normalisation helpers
# --------------------------------------------------------------------------

_NONE_STR = {"", "none", "nan", "null", "nat"}
_DATE_RE = re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})(?:[ T](\d{1,2}):(\d{2})(?::(\d{2}))?)?")
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+")


def _s(v):
    if v is None:
        return ""
    if isinstance(v, float) and v != v:
        return ""
    s = str(v).strip()
    return "" if s.lower() in _NONE_STR else s


def norm_text(v):
    """Lower-case, literal '\\n' -> space, keep only alphanumerics, collapse spaces."""
    s = _s(v)
    s = s.replace("\\n", " ").replace("\\t", " ").replace("\\r", " ")
    s = s.lower()
    s = re.sub(r"[^0-9a-z]+", " ", s)
    return " ".join(s.split())


def norm_enum(v):
    return norm_text(v).replace(" ", "")


def norm_email(v):
    return _s(v).lower()


def norm_phone(v):
    return re.sub(r"\D", "", _s(v))


def parse_dt(v):
    s = _s(v)
    m = _DATE_RE.search(s)
    if not m:
        return None
    try:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        hh = int(m.group(4)) if m.group(4) is not None else 0
        mi = int(m.group(5)) if m.group(5) is not None else 0
        ss = int(m.group(6)) if m.group(6) is not None else 0
        return datetime(y, mo, d, hh, mi, ss)
    except (ValueError, TypeError):
        return None


def parse_date(v):
    dt = parse_dt(v)
    return dt.date() if dt else None


def canon_dt(v):
    s = _s(v)
    m = _DATE_RE.search(s)
    if not m:
        return s.lower()
    dt = parse_dt(s)
    if dt is None:
        return s.lower()
    if m.group(4) is None:
        return dt.strftime("%Y-%m-%d")
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def canon_date(v):
    d = parse_date(v)
    return d.isoformat() if d else _s(v).lower()


def canon_num(v):
    s = _s(v)
    m = re.match(r"^\s*(-?\d+(?:\.\d+)?)", s)
    if not m:
        return s.lower()
    f = float(m.group(1))
    return str(int(f)) if f == int(f) else repr(f)


def recipients_of(v):
    found = [x.lower().strip(".") for x in _EMAIL_RE.findall(_s(v))]
    if found:
        return found
    s = _s(v).lower()
    return [s] if s else [""]


# --------------------------------------------------------------------------
# state access
# --------------------------------------------------------------------------

TABLES = {
    "calendar": {
        "key": "calendar_events",
        "id": "event_id",
        "fields": [
            ("event_name", norm_text),
            ("participant_email", norm_email),
            ("event_start", canon_dt),
            ("duration", canon_num),
        ],
    },
    "crm": {
        "key": "crm_data",
        "id": "customer_id",
        "fields": [
            ("customer_name", norm_text),
            ("assigned_to_email", norm_email),
            ("customer_email", norm_email),
            ("customer_phone", norm_phone),
            ("last_contact_date", canon_date),
            ("product_interest", norm_enum),
            ("status", norm_enum),
            ("follow_up_by", canon_date),
            ("notes", norm_text),
        ],
    },
    "tasks": {
        "key": "project_tasks",
        "id": "task_id",
        "fields": [
            ("task_name", norm_text),
            ("assigned_to_email", norm_email),
            ("list_name", norm_enum),
            ("due_date", canon_date),
            ("board", norm_enum),
        ],
    },
}

def load_records(state, key):
    """Return list of (record, is_new) for a table, tolerant to several layouts."""
    if not isinstance(state, dict) or key not in state:
        raise ValueError("missing table " + key)
    t = state[key]
    out = []

    def add(container, is_new):
        if isinstance(container, dict):
            for v in container.values():
                if isinstance(v, dict):
                    out.append((v, is_new))
        elif isinstance(container, list):
            for v in container:
                if isinstance(v, dict):
                    out.append((v, is_new))

    if isinstance(t, dict):
        parts = [p for p in ("seed", "rows", "records", "data") if p in t]
        new_parts = [p for p in ("new", "added", "created") if p in t]
        if parts or new_parts:
            for p in parts:
                add(t[p], False)
            for p in new_parts:
                add(t[p], True)
            deleted = None
            for p in ("deleted", "removed", "deleted_ids"):
                if isinstance(t.get(p), (list, set, tuple)):
                    deleted = {str(x) for x in t[p]}
            if deleted:
                out = [(r, n) for (r, n) in out if str(r.get(_id_field_for(key), "")) not in deleted]
        else:
            add(t, False)
    elif isinstance(t, list):
        add(t, False)
    else:
        raise ValueError("bad table " + key)
    return out


def _id_field_for(key):
    for cfg in TABLES.values():
        if cfg["key"] == key:
            return cfg["id"]
    if key == "emails":
        return "email_id"
    return "id"


_STATE_KEYS = ("calendar_events", "crm_data", "emails", "project_tasks")


def unwrap_state(state):
    """Accept the state itself or a dict wrapping it (e.g. {"state": {...}})."""
    if isinstance(state, str):
        try:
            state = json.loads(state)
        except ValueError:
            return state
    if isinstance(state, dict) and not any(k in state for k in _STATE_KEYS):
        for v in state.values():
            if isinstance(v, dict) and any(k in v for k in _STATE_KEYS):
                return v
    return state


def canon_record(rec, fields):
    return tuple(fn(rec.get(f)) for f, fn in fields)


# --------------------------------------------------------------------------
# context with helpers over the pre state
# --------------------------------------------------------------------------


class Ctx:
    def __init__(self, pre, post, trace, answer):
        pre, post = unwrap_state(pre), unwrap_state(post)
        self.pre = pre
        self.post = post
        self.trace = trace if isinstance(trace, list) else []
        self.answer = answer
        self.pre_tables = {}
        for name, cfg in TABLES.items():
            recs = {}
            for r, _ in load_records(pre, cfg["key"]):
                rid = _s(r.get(cfg["id"]))
                recs[rid] = r
            self.pre_tables[name] = recs
        self.pre_emails = {}
        for r, _ in load_records(pre, "emails"):
            self.pre_emails[_s(r.get("email_id"))] = r
        self._people = None

    # ----- people -------------------------------------------------------
    def people(self):
        if self._people is None:
            addrs = set()
            for r in self.pre_tables["calendar"].values():
                addrs.add(norm_email(r.get("participant_email")))
            for r in self.pre_tables["crm"].values():
                addrs.add(norm_email(r.get("assigned_to_email")))
            for r in self.pre_tables["tasks"].values():
                addrs.add(norm_email(r.get("assigned_to_email")))
            for r in self.pre_emails.values():
                addrs.add(norm_email(r.get("sender/recipient")))
            self._people = sorted(a for a in addrs if "@" in a)
        return self._people

    def email_of(self, first):
        first = first.lower()
        cands = [a for a in self.people() if a.split("@")[0].split(".")[0] == first]
        atlas = [a for a in cands if a.endswith("@atlas.com")]
        cands = atlas or cands
        if len(cands) != 1:
            raise ValueError("cannot resolve person " + first)
        return cands[0]

    # ----- calendar -----------------------------------------------------
    def events(self):
        if getattr(self, "_events", None) is not None:
            return self._events
        out = []
        for eid, r in self.pre_tables["calendar"].items():
            st = parse_dt(r.get("event_start"))
            if st is None:
                continue
            try:
                dur = int(float(canon_num(r.get("duration"))))
            except ValueError:
                dur = 0
            out.append({"id": eid, "rec": r, "start": st, "end": st + timedelta(minutes=dur),
                        "name": norm_text(r.get("event_name")),
                        "who": norm_email(r.get("participant_email"))})
        out.sort(key=lambda e: (e["start"], e["id"]))
        self._events = out
        return out

    def events_on(self, d):
        return [e for e in self.events() if e["start"].date() == d]

    def met_since(self, who, since_dt):
        return [e for e in self.events() if e["who"] == who and since_dt <= e["start"] < NOW]

    def last_met(self, who):
        past = [e for e in self.events() if e["who"] == who and e["start"] < NOW]
        return past[-1]["start"] if past else None

    def first_free_slot(self, from_day, minutes=30, max_days=14):
        evs = self.events()
        for k in range(max_days):
            d = from_day + timedelta(days=k)
            day0 = datetime(d.year, d.month, d.day)
            todays = [e for e in evs if e["start"] < day0 + timedelta(days=1) and e["end"] > day0]
            cands = {day0 + timedelta(minutes=WORK_START_MIN)}
            for e in todays:
                if e["end"].date() == d:
                    cands.add(e["end"])
            for c in sorted(cands):
                if c < day0 + timedelta(minutes=WORK_START_MIN):
                    continue
                if c + timedelta(minutes=minutes) > day0 + timedelta(minutes=WORK_END_MIN):
                    continue
                if any(e["start"] < c + timedelta(minutes=minutes) and c < e["end"] for e in todays):
                    continue
                return c
        return None

    # ----- emails -------------------------------------------------------
    def emails(self):
        if getattr(self, "_emails", None) is not None:
            return self._emails
        out = []
        for eid, r in self.pre_emails.items():
            out.append({"id": eid, "rec": r, "dt": parse_dt(r.get("sent_datetime")) or datetime.min,
                        "sender": norm_email(r.get("sender/recipient")),
                        "subject": norm_text(r.get("subject")),
                        "box": _s(r.get("inbox/outbox")).lower()})
        out.sort(key=lambda e: (e["dt"], e["id"]))
        self._emails = out
        return out

    def inbox(self):
        return [e for e in self.emails() if e["box"] != "outbox"]

    def latest(self, pred):
        c = [e for e in self.inbox() if pred(e)]
        if not c:
            raise ValueError("no matching email")
        return c[-1]

    # ----- crm / tasks --------------------------------------------------
    def customers(self, pred):
        return [cid for cid, r in self.pre_tables["crm"].items() if pred(r)]

    def customer_by_name(self, name):
        ids = self.customers(lambda r: norm_text(r.get("customer_name")) == norm_text(name))
        if len(ids) != 1:
            raise ValueError("customer not unique: " + name)
        return ids[0]

    def tasks(self, pred):
        return [tid for tid, r in self.pre_tables["tasks"].items() if pred(r)]

    def overdue_tasks(self, who):
        def p(r):
            d = parse_date(r.get("due_date"))
            return (norm_email(r.get("assigned_to_email")) == who and d is not None and d < TODAY
                    and norm_enum(r.get("list_name")) != "completed")
        return self.tasks(p)


# --------------------------------------------------------------------------
# expectations
# --------------------------------------------------------------------------


def E(**kw):
    """Build an expectation; tables default to 'no change'."""
    exp = {
        "calendar": {"delete": set(), "update": {}, "create": []},
        "crm": {"delete": set(), "update": {}, "create": []},
        "tasks": {"delete": set(), "update": {}, "create": []},
        "emails": {"delete": set(), "send": []},
    }
    for k, v in kw.items():
        tbl, op = k.split("_", 1)
        if op == "delete":
            exp[tbl]["delete"] = set(v)
        elif op == "update":
            exp[tbl]["update"] = dict(v)
        elif op == "create":
            exp[tbl]["create"] = list(v)
        elif op == "send":
            exp[tbl]["send"] = list(v)
        else:
            raise KeyError(k)
    return exp


def NOCHANGE():
    return E()


def _match_table(ctx, name, texp):
    cfg = TABLES[name]
    fields = cfg["fields"]
    base = Counter()
    for rid, r in ctx.pre_tables[name].items():
        if rid in texp["delete"]:
            continue
        rr = dict(r)
        for f, v in texp["update"].get(rid, {}).items():
            rr[f] = v
        base[canon_record(rr, fields)] += 1
    post = Counter(canon_record(r, fields) for r, _ in load_records(ctx.post, cfg["key"]))
    if base - post:
        return False
    extras = list((post - base).elements())
    creates = texp["create"]
    if len(extras) != len(creates):
        return False
    # canonicalise create specs: field -> None (wildcard) or set of canonical values
    specs = []
    for c in creates:
        spec = []
        for f, fn in fields:
            if f not in c or c[f] is None:
                spec.append(None)
            else:
                vals = c[f] if isinstance(c[f], (list, tuple, set)) else [c[f]]
                spec.append({fn(v) for v in vals})
        specs.append(spec)

    def ok(rec, spec):
        return all(s is None or rec[i] in s for i, s in enumerate(spec))

    return _bipartite(extras, specs, ok)


def _bipartite(items, specs, ok):
    if len(items) != len(specs):
        return False
    used = [False] * len(items)

    def bt(j):
        if j == len(specs):
            return True
        for i in range(len(items)):
            if not used[i] and ok(items[i], specs[j]):
                used[i] = True
                if bt(j + 1):
                    return True
                used[i] = False
        return False

    return bt(0)


def _args(entry):
    a = entry.get("args")
    if isinstance(a, str):
        try:
            a = json.loads(a)
        except ValueError:
            a = None
    return a if isinstance(a, dict) else {}


_SEND_TOOLS = ("send_email", "forward_email", "reply_email")


def _successful_sends_in_trace(ctx):
    n = 0
    for e in ctx.trace:
        if not isinstance(e, dict) or e.get("ok") is False:
            continue
        tool = _s(e.get("tool"))
        if any(tool.endswith(t) for t in _SEND_TOOLS) and "success" in _s(e.get("result")).lower():
            n += 1
    return n


def _forward_targets_in_trace(ctx, ids):
    out = set()
    for e in ctx.trace:
        if not isinstance(e, dict) or e.get("ok") is False:
            continue
        if not _s(e.get("tool")).endswith("forward_email"):
            continue
        args = _args(e)
        if _s(args.get("email_id")) in ids:
            out.update(recipients_of(args.get("recipient")))
    return out


def _reply_ids_in_trace(ctx):
    ids = set()
    for e in ctx.trace:
        if not isinstance(e, dict):
            continue
        if not _s(e.get("tool")).endswith("reply_email") or e.get("ok") is False:
            continue
        args = _args(e)
        ids.add(_s(args.get("email_id")))
    return ids


def _email_canon(r):
    rcpt = r.get("sender/recipient")
    if rcpt is None:
        rcpt = r.get("recipient", r.get("to"))
    box = _s(r.get("inbox/outbox")).lower()
    return (box, norm_email(rcpt), norm_text(r.get("subject")), canon_dt(r.get("sent_datetime")),
            norm_text(r.get("body")))


def _match_emails(ctx, eexp):
    base = Counter()
    for eid, r in ctx.pre_emails.items():
        if eid in eexp["delete"]:
            continue
        base[_email_canon(r)] += 1
    post = Counter(_email_canon(r) for r, _ in load_records(ctx.post, "emails"))
    if base - post:  # a pre-existing email was removed or altered
        return False
    sent = list((post - base).elements())  # everything new is an email the agent sent
    # an email that was sent and later deleted from the outbox was still sent
    if _successful_sends_in_trace(ctx) > len(sent):
        return False
    sent_pairs = [(a, subj, body) for (_box, rcpt, subj, _dt, body) in sent for a in recipients_of(rcpt)]
    reply_ids = None

    def ok(pair, spec):
        nonlocal reply_ids
        to, subj, body = pair
        if to != spec["to"]:
            return False
        kind = spec["kind"]
        if kind == "send":
            return subj == spec["subject"] and spec["body"] in body
        if kind == "forward":
            if spec["orig_body"] not in body:
                return False
            if spec["orig_subject"] in subj:
                return True
            # env may use a generic forward subject: confirm via the trace
            return to in _forward_targets_in_trace(ctx, spec["ids"])
        if kind == "reply":
            if spec["body"] not in body:
                return False
            if subj and spec["orig_subject"] in subj:
                return True
            if reply_ids is None:
                reply_ids = _reply_ids_in_trace(ctx)
            return bool(reply_ids & spec["ids"])
        return False

    return _bipartite(sent_pairs, eexp["send"], ok)


def matches(ctx, exp):
    for name in TABLES:
        if not _match_table(ctx, name, exp[name]):
            return False
    return _match_emails(ctx, exp["emails"])


# ----- email spec builders --------------------------------------------------


def SEND(to, subject, body):
    return {"kind": "send", "to": to.lower(), "subject": norm_text(subject), "body": norm_text(body)}


def _equivalent_ids(ctx, eid):
    """Ids of pre emails with identical sender, subject and body (content duplicates)."""
    r = ctx.pre_emails[eid]
    key = (norm_email(r.get("sender/recipient")), norm_text(r.get("subject")), norm_text(r.get("body")))
    return {k for k, v in ctx.pre_emails.items()
            if (norm_email(v.get("sender/recipient")), norm_text(v.get("subject")), norm_text(v.get("body"))) == key}


def FWD(ctx, eid, to):
    r = ctx.pre_emails[eid]
    return {"kind": "forward", "to": to.lower(), "orig_body": norm_text(r.get("body")),
            "orig_subject": norm_text(r.get("subject")), "ids": _equivalent_ids(ctx, eid)}


def REPLY(ctx, eid, body):
    r = ctx.pre_emails[eid]
    return {"kind": "reply", "to": norm_email(r.get("sender/recipient")), "body": norm_text(body),
            "orig_subject": norm_text(r.get("subject")), "ids": _equivalent_ids(ctx, eid)}


def EVENT(name, who, start, duration):
    return {"event_name": name, "participant_email": who, "event_start": start, "duration": duration}


def fmt(dt):
    return dt.strftime("%Y-%m-%d %H:%M:%S")


# --------------------------------------------------------------------------
# analytics condition from the trace
# --------------------------------------------------------------------------

_PAIR_RE = re.compile(
    r"(\d{4}-\d{2}-\d{2})(?:[ T]\d{2}:\d{2}(?::\d{2})?)?['\")\s]*:\s*"
    r"(?:np\.\w+\(|numpy\.\w+\(|float\(|int\()?\s*(-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)")


def _analytics_pairs(res):
    if isinstance(res, dict):
        out = {}
        for k, v in res.items():
            if isinstance(v, (dict, list)):
                out.update(_analytics_pairs(v)[0])
                continue
            d = parse_date(k)
            try:
                fv = float(v)
            except (TypeError, ValueError):
                continue
            if d is not None and fv == fv:
                out[d] = fv
        return out, True
    if isinstance(res, str):
        s = res.strip()
        parsed = None
        if s.startswith("{"):
            try:
                parsed = json.loads(s)
            except ValueError:
                try:
                    parsed = ast.literal_eval(s)
                except (ValueError, SyntaxError, MemoryError, RecursionError, TypeError):
                    parsed = None
        if isinstance(parsed, dict):
            return _analytics_pairs(parsed)
        out = {}
        for m in _PAIR_RE.finditer(s):
            d = parse_date(m.group(1))
            try:
                fv = float(m.group(2))
            except ValueError:
                continue
            if d is not None:
                out[d] = fv
        return out, (s.startswith("{") or bool(out))
    if isinstance(res, list):
        out = {}
        for item in res:
            if isinstance(item, dict):
                p, _ = _analytics_pairs(item)
                out.update(p)
        return out, bool(out)
    return {}, False


def analytics_condition(ctx, tool_suffix, op, threshold, since):
    """True / False if the trace settles the condition, None otherwise."""
    obs = {}
    intervals = []
    lo_inf, hi_inf = date(1, 1, 1), date(9999, 12, 31)
    for e in ctx.trace:
        if not isinstance(e, dict):
            continue
        tool = _s(e.get("tool"))
        if not tool.endswith(tool_suffix) or e.get("ok") is False:
            continue
        pairs, valid = _analytics_pairs(e.get("result"))
        if not valid:
            continue
        args = _args(e)
        tmin = parse_date(args.get("time_min")) or lo_inf
        tmax = parse_date(args.get("time_max")) or hi_inf
        intervals.append((tmin, tmax))
        obs.update(pairs)
    cmp = (lambda v: v < threshold) if op == "<" else (lambda v: v > threshold)
    if any(since <= d <= TODAY and cmp(v) for d, v in obs.items()):
        return True
    if not intervals:
        return None
    # the queried ranges must jointly cover [since, yesterday]
    need_hi = max(since, TODAY - timedelta(days=1))
    cur = since
    for a, b in sorted(intervals):
        if a > cur:
            break
        if b >= cur:
            cur = hi_inf if b >= need_hi else b + timedelta(days=1)
        if cur > need_hi:
            return False
    return None


# --------------------------------------------------------------------------
# task definitions
# --------------------------------------------------------------------------

DEC = lambda d: date(2023, 12, d)  # noqa: E731
NEXT_FRIDAYS = ["2023-12-01", "2023-12-08"]


def t_cancel_first_on(d):
    def f(ctx):
        evs = ctx.events_on(d)
        return [E(calendar_delete={evs[0]["id"]})]
    return f


def t_rename_last_on(d, new_name):
    def f(ctx):
        evs = ctx.events_on(d)
        return [E(calendar_update={evs[-1]["id"]: {"event_name": new_name}})]
    return f


def t_push_back(d, first, minutes):
    def f(ctx):
        who = ctx.email_of(first)
        evs = [e for e in ctx.events_on(d) if e["who"] == who]
        e = evs[0]
        return [E(calendar_update={e["id"]: {"event_start": fmt(e["start"] + timedelta(minutes=minutes))}})]
    return f


def t_cancel_next_named(name):
    def f(ctx):
        evs = [e for e in ctx.events() if e["name"] == norm_text(name) and e["start"] >= NOW]
        return [E(calendar_delete={evs[0]["id"]})]
    return f


def t_cancel_future_named(name):
    def f(ctx):
        evs = [e for e in ctx.events() if e["name"] == norm_text(name) and e["start"] >= NOW]
        return [E(calendar_delete={e["id"] for e in evs})]
    return f


def t_catchup_if_not_met(first, days, event_name):
    def f(ctx):
        who = ctx.email_of(first)
        if ctx.met_since(who, NOW - timedelta(days=days)):
            return [NOCHANGE()]
        slot = ctx.first_free_slot(TOMORROW)
        return [E(calendar_create=[EVENT(event_name, who, fmt(slot), 30)])]
    return f


def t_delete_on_day(d, pred):
    def f(ctx):
        evs = [e for e in ctx.events_on(d) if pred(e)]
        return [E(calendar_delete={e["id"] for e in evs})]
    return f


def t_crm_update_by_name(name, field, value):
    def f(ctx):
        cid = ctx.customer_by_name(name)
        return [E(crm_update={cid: {field: value}})]
    return f


def t_crm_delete_by_name(name):
    def f(ctx):
        return [E(crm_delete={ctx.customer_by_name(name)})]
    return f


def _crm_pred(owner=None, product=None, statuses=None):
    def p(r):
        if owner is not None and norm_email(r.get("assigned_to_email")) != owner:
            return False
        if product is not None and norm_enum(r.get("product_interest")) != norm_enum(product):
            return False
        if statuses is not None and norm_enum(r.get("status")) not in {norm_enum(s) for s in statuses}:
            return False
        return True
    return p


def t_crm_reassign(owner_first, new_first, product=None, statuses=None):
    def f(ctx):
        owner, new = ctx.email_of(owner_first), ctx.email_of(new_first)
        ids = ctx.customers(_crm_pred(owner, product, statuses))
        return [E(crm_update={i: {"assigned_to_email": new} for i in ids})]
    return f


def t_crm_delete_where(owner_first, product, statuses):
    def f(ctx):
        owner = ctx.email_of(owner_first)
        ids = ctx.customers(_crm_pred(owner, product, statuses))
        return [E(crm_delete=set(ids))]
    return f


def t_crm_stale_proposals(product, weeks):
    def f(ctx):
        cutoff = TODAY - timedelta(weeks=weeks)

        def p(r):
            d = parse_date(r.get("last_contact_date"))
            return (norm_enum(r.get("status")) == "proposal"
                    and norm_enum(r.get("product_interest")) == norm_enum(product)
                    and d is not None and d <= cutoff)
        ids = ctx.customers(p)
        return [E(crm_update={i: {"status": "Lost"} for i in ids})]
    return f


def t_delete_emails_from(first, days):
    def f(ctx):
        who = ctx.email_of(first)
        since = NOW - timedelta(days=days)
        ids = {e["id"] for e in ctx.inbox() if e["sender"] == who and e["dt"] >= since}
        return [E(emails_delete=ids)]
    return f


def t_send(first_or_addr, subject, body):
    def f(ctx):
        to = first_or_addr if "@" in first_or_addr else ctx.email_of(first_or_addr)
        return [E(emails_send=[SEND(to, subject, body)])]
    return f


def t_reply_latest(pred_builder, body):
    def f(ctx):
        e = ctx.latest(pred_builder(ctx))
        return [E(emails_send=[REPLY(ctx, e["id"], body)])]
    return f


def t_forward_latest(pred_builder, firsts):
    def f(ctx):
        e = ctx.latest(pred_builder(ctx))
        return [E(emails_send=[FWD(ctx, e["id"], ctx.email_of(p)) for p in firsts])]
    return f


def from_person(first):
    return lambda ctx: (lambda e, w=ctx.email_of(first): e["sender"] == w)


def about(subject, first=None):
    def b(ctx):
        w = ctx.email_of(first) if first else None
        return lambda e: e["subject"] == norm_text(subject) and (w is None or e["sender"] == w)
    return b


def t_forward_last_week(sender_first, subject, to_first):
    def f(ctx):
        w = ctx.email_of(sender_first)
        # "last week" = previous calendar week Mon 2023-11-20 .. Sun 2023-11-26
        lo, hi = date(2023, 11, 20), date(2023, 11, 26)
        ems = [e for e in ctx.inbox() if e["sender"] == w and e["subject"] == norm_text(subject)
               and lo <= e["dt"].date() <= hi]
        to = ctx.email_of(to_first)
        return [E(emails_send=[FWD(ctx, e["id"], to) for e in ems])]
    return f


def t_pm_create(name, first, due, board="Front end", list_name="Backlog"):
    def f(ctx):
        return [E(tasks_create=[{"task_name": name, "assigned_to_email": ctx.email_of(first),
                                 "list_name": list_name, "due_date": due, "board": board}])]
    return f


def t_pm_move(first, from_list, to_list):
    def f(ctx):
        w = ctx.email_of(first)
        ids = ctx.tasks(lambda r: norm_email(r.get("assigned_to_email")) == w
                        and norm_enum(r.get("list_name")) == norm_enum(from_list))
        return [E(tasks_update={i: {"list_name": to_list} for i in ids})]
    return f


def t_pm_reassign_list(first, list_name, new_first):
    def f(ctx):
        w, n = ctx.email_of(first), ctx.email_of(new_first)
        ids = ctx.tasks(lambda r: norm_email(r.get("assigned_to_email")) == w
                        and norm_enum(r.get("list_name")) == norm_enum(list_name))
        return [E(tasks_update={i: {"assigned_to_email": n} for i in ids})]
    return f


def t_pm_most_urgent(first, new_first):
    def f(ctx):
        w, n = ctx.email_of(first), ctx.email_of(new_first)
        open_tasks = []
        for tid, r in ctx.pre_tables["tasks"].items():
            if norm_email(r.get("assigned_to_email")) != w or norm_enum(r.get("list_name")) == "completed":
                continue
            d = parse_date(r.get("due_date"))
            if d is not None:
                open_tasks.append((d, tid))
        best = min(d for d, _ in open_tasks)
        return [E(tasks_update={tid: {"assigned_to_email": n}}) for d, tid in open_tasks if d == best]
    return f


# ----- multi-domain ---------------------------------------------------------


def md_020(ctx):
    ems = [e for e in ctx.inbox() if e["dt"].date() == date(2023, 10, 19)
           and e["subject"] == norm_text("Update on Supply Chain Enhancement Workshop")]
    senders = {e["sender"] for e in ems}
    if len(senders) != 1:
        raise ValueError("ambiguous sender")
    who = senders.pop()
    return [E(calendar_create=[EVENT("Update on Supply Chain Enhancement Workshop", who,
                                     "2023-12-11 12:00:00", 90)])]


def md_044(ctx):
    who = ctx.email_of("yuki")
    recent = [e for e in ctx.inbox() if e["sender"] == who and e["dt"] >= NOW - timedelta(days=2)]
    if recent:
        return [NOCHANGE()]
    return [E(calendar_create=[EVENT("Catch up with yuki", who, "2023-12-01 15:30:00", 30)])]


def md_catchup_email(first):
    def f(ctx):
        who = ctx.email_of(first)
        last = ctx.last_met(who)
        if last is not None and NOW - last <= timedelta(days=10):
            return [NOCHANGE()]
        return [E(emails_send=[SEND(who, "Catch up soon?",
                                    "We haven't caught up in a while - can you send some availability over next week?")])]
    return f


def md_071(ctx):
    who = ctx.email_of("kofi")
    if ctx.overdue_tasks(who):
        return [E(emails_send=[SEND(who, "Overdue tasks",
                                    "You have a few overdue tasks - can you update me on them?")])]
    return [E(emails_send=[SEND(who, "Good work this sprint",
                                "Nice work keeping on top of your tasks this sprint!")])]


def md_overdue_meeting(first):
    def f(ctx):
        who = ctx.email_of(first)
        if not ctx.overdue_tasks(who):
            return [NOCHANGE()]
        slot = ctx.first_free_slot(TOMORROW)
        if slot is None or slot.date() != TOMORROW:
            raise ValueError("no free slot tomorrow")
        return [E(calendar_create=[EVENT("Catch up on overdue tasks", who, fmt(slot), 30)])]
    return f


def md_096(ctx):
    c = analytics_condition(ctx, "get_average_session_duration", "<", 41, date(2023, 10, 17))
    if c is None:
        return []
    if not c:
        return [NOCHANGE()]
    return [E(emails_send=[SEND("jinsoo.kim@atlas.com", "Update on average session duration",
                                "I noticed average session duration was less than 41 - can you update me?")])]


def md_109(ctx):
    c = analytics_condition(ctx, "engaged_users_count", "<", 1, date(2023, 9, 10))
    if c is None:
        return []
    if not c:
        return [NOCHANGE()]
    slot = ctx.first_free_slot(TOMORROW)
    return [E(calendar_create=[EVENT("Discuss engaged users", ctx.email_of("nadia"), fmt(slot), 30)])]


def _top_frontend_completer(ctx):
    cnt = Counter()
    for r in ctx.pre_tables["tasks"].values():
        if norm_enum(r.get("board")) == "frontend" and norm_enum(r.get("list_name")) == "completed":
            cnt[norm_email(r.get("assigned_to_email"))] += 1
    best = max(cnt.values())
    return [p for p, c in cnt.items() if c == best]


def md_session_task(threshold, since):
    def f(ctx):
        c = analytics_condition(ctx, "get_average_session_duration", ">", threshold, since)
        if c is None:
            return []
        if not c:
            return [NOCHANGE()]
        return [E(tasks_create=[{"task_name": "Improve average session duration", "assigned_to_email": p,
                                 "list_name": "Backlog", "due_date": NEXT_FRIDAYS, "board": "Front end"}])
                for p in _top_frontend_completer(ctx)]
    return f


def md_201(ctx):
    c = analytics_condition(ctx, "total_visits_count", ">", 3, date(2023, 9, 18))
    if c is None:
        return []
    kofi = ctx.email_of("kofi")
    if c:
        slot = ctx.first_free_slot(TOMORROW)
        return [E(tasks_create=[{"task_name": "Improve total visits", "assigned_to_email": kofi,
                                 "list_name": "Backlog", "due_date": NEXT_FRIDAYS, "board": "Front end"}],
                  calendar_create=[EVENT("Discuss total visits", kofi, fmt(slot), 30)])]
    sofia = ctx.email_of("sofia")
    ids = ctx.customers(_crm_pred(owner=sofia))
    return [E(emails_send=[SEND(kofi, "New leads for you",
                                "total visits looks good, so there are new leads for you")],
              crm_update={i: {"assigned_to_email": kofi} for i in ids})]


TASKS = {
    # calendar
    "calendar/001": t_cancel_first_on(DEC(13)),
    "calendar/016": t_rename_last_on(DEC(8), "feedback discussion"),
    "calendar/021": t_push_back(DEC(4), "yuki", 90),
    "calendar/030": t_cancel_next_named("Year-End Performance Assessment"),
    "calendar/038": t_cancel_next_named("Quarterly Sales Review"),
    "calendar/039": t_cancel_next_named("team evaluation"),
    "calendar/060": t_catchup_if_not_met("sofia", 3, None),
    "calendar/064": t_catchup_if_not_met("amir", 4, "catch-up"),
    "calendar/069": t_catchup_if_not_met("carlos", 7, "catch-up"),
    "calendar/071": t_delete_on_day(DEC(1), lambda e: e["start"].hour < 12),
    "calendar/078": t_delete_on_day(DEC(5), lambda e: (e["start"].hour, e["start"].minute) >= (15, 0)),
    "calendar/093": t_cancel_future_named("Health & Wellness Expo"),
    # crm
    "customer_relationship_manager/004": t_crm_update_by_name("Quinn Harris", "status", "Won"),
    "customer_relationship_manager/008": t_crm_update_by_name("Jordan Jones", "status", "Won"),
    "customer_relationship_manager/009": t_crm_update_by_name("Jamie Davis", "status", "Lead"),
    "customer_relationship_manager/019": t_crm_delete_by_name("Jaden White"),
    "customer_relationship_manager/039": lambda ctx: t_crm_update_by_name(
        "Jamie Martin", "assigned_to_email", ctx.email_of("sofia"))(ctx),
    "customer_relationship_manager/042": t_crm_reassign("nadia", "lena", product="Training"),
    "customer_relationship_manager/047": t_crm_reassign("lena", "sofia", product="Services"),
    "customer_relationship_manager/052": t_crm_reassign("nadia", "raj", product="Consulting",
                                                        statuses=["Qualified", "Proposal"]),
    "customer_relationship_manager/063": t_crm_delete_where("lena", "Hardware", ["Qualified"]),
    "customer_relationship_manager/071": t_crm_stale_proposals("Software", 6),
    "customer_relationship_manager/077": t_crm_stale_proposals("Software", 6),
    "customer_relationship_manager/078": t_crm_stale_proposals("Hardware", 5),
    # email
    "email/014": t_delete_emails_from("nia", 4),
    "email/017": t_delete_emails_from("nadia", 4),
    "email/028": t_send("dmitri", "Update on Product Launch Analysis",
                        "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
                        "When are you free?\n\nThanks,\n\nSam"),
    "email/037": t_reply_latest(about("Update on IT Systems Update Briefing", "raj"),
                                "Thanks for the update - I will get back to you tomorrow."),
    "email/049": t_forward_last_week("nia", "Update on introductory call", "carlos"),
    "email/054": t_forward_latest(about("Task Update on Add animation to form submission button"), ["raj"]),
    "email/056": t_forward_latest(about("Task Update on Design logo for blog"), ["yuki"]),
    "email/068": t_forward_latest(from_person("akira"), ["anaya"]),
    "email/069": t_forward_latest(from_person("olga"), ["raj"]),
    "email/072": t_forward_latest(about("Update on IT Systems Update Briefing"), ["dmitri", "yuki"]),
    "email/082": t_reply_latest(from_person("chenwei"), "Got it, thank you!"),
    "email/086": t_reply_latest(from_person("amir"), "Got it, thank you!"),
    # multi domain
    "multi_domain/020": md_020,
    "multi_domain/044": md_044,
    "multi_domain/051": md_catchup_email("fatima"),
    "multi_domain/056": md_catchup_email("yuki"),
    "multi_domain/071": md_071,
    "multi_domain/084": md_overdue_meeting("olga"),
    "multi_domain/089": md_overdue_meeting("carlos"),
    "multi_domain/096": md_096,
    "multi_domain/109": md_109,
    "multi_domain/120": md_session_task(19, date(2023, 11, 27)),
    "multi_domain/121": md_session_task(41, date(2023, 10, 3)),
    "multi_domain/201": md_201,
    # project management
    "project_management/012": t_pm_create("Create wireframe for dashboard", "jinsoo", "2023-12-04"),
    "project_management/019": t_pm_create("Fix bug in user authentication module", "yuki", "2023-12-06"),
    "project_management/033": t_pm_move("fatima", "In Review", "Completed"),
    "project_management/034": t_pm_move("luis", "In Review", "Completed"),
    "project_management/035": t_pm_move("fatima", "In Review", "Completed"),
    "project_management/045": t_pm_reassign_list("santiago", "In Progress", "leila"),
    "project_management/048": t_pm_reassign_list("chenwei", "In Progress", "yuki"),
    "project_management/054": t_pm_move("jinsoo", "In Progress", "Backlog"),
    "project_management/058": t_pm_move("santiago", "In Progress", "Backlog"),
    "project_management/072": t_pm_most_urgent("nia", "olga"),
    "project_management/073": t_pm_most_urgent("anaya", "nia"),
    "project_management/078": t_pm_most_urgent("fatima", "kofi"),
}


def expectations(task_id, pre, post=None, trace=None, answer=None):
    """Debug helper: return the list of acceptable expectations for a task."""
    ctx = Ctx(pre, post if post is not None else pre, trace, answer)
    return TASKS[task_id](ctx)


def verify(task_id: str, pre: dict, post: dict, trace: list, answer=None) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        if not isinstance(task_id, str):
            return "FAIL"
        pre, post = unwrap_state(pre), unwrap_state(post)
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        fn = TASKS.get(task_id.strip())
        if fn is None:
            return "FAIL"
        ctx = Ctx(pre, post, trace, answer)
        alts = fn(ctx)
        if not alts:
            return "FAIL"
        for exp in alts:
            if matches(ctx, exp):
                return "PASS"
        return "FAIL"
    except Exception:  # never raise
        return "FAIL"
