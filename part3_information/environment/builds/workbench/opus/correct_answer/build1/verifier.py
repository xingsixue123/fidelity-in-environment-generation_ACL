"""Outcome verifier for the simulated-workplace tasks.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Grading is on the end state of the workplace databases (every task's pass_means says so):
the expected end state is recomputed from `pre` for the task (so it adapts to drifted
pre-states), and `post` must equal it, compared by row content (row IDs are ignored, so an
event that was deleted and re-created with the right content is as good as an in-place
update).  Newly created rows (events, tasks, sent e-mails) are matched against flexible
predicates (case-insensitive names/addresses, whitespace-insensitive bodies, forwarding via
send_email accepted, ...).  Any change not required by the request makes the episode FAIL.
`trace` and `answer` are not needed for grading and are ignored.
"""
import importlib.util
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

DEFAULT_NOW = "2023-11-30 00:00:00"

TABLE_ID = {
    "calendar_events": "event_id",
    "emails": "email_id",
    "crm_data": "customer_id",
    "project_tasks": "task_id",
}
CONTENT_FIELDS = {
    "calendar_events": ["event_name", "participant_email", "event_start", "duration"],
    "emails": ["inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"],
    "crm_data": ["assigned_to_email", "customer_name", "customer_email", "customer_phone",
                 "last_contact_date", "product_interest", "status", "follow_up_by", "notes"],
    "project_tasks": ["task_name", "assigned_to_email", "list_name", "due_date", "board"],
}
DATETIME_FIELDS = {"event_start", "sent_datetime"}
DATE_FIELDS = {"due_date", "last_contact_date", "follow_up_by"}
FALLBACK_DIRECTORY = [
    "aisha.chen@atlas.com", "akira.sato@atlas.com", "amir.ali@atlas.com",
    "anaya.patel@atlas.com", "carlos.rodriguez@atlas.com", "chenwei.zhang@atlas.com",
    "dmitri.ivanov@atlas.com", "fatima.khan@atlas.com", "jinsoo.kim@atlas.com",
    "kofi.mensah@atlas.com", "leila.azizi@atlas.com", "lena.schmidt@atlas.com",
    "luis.ortiz@atlas.com", "nadia.moreau@atlas.com", "nia.johnson@atlas.com",
    "olga.petrova@atlas.com", "raj.patel@atlas.com", "santiago.martinez@atlas.com",
    "sofia.santos@atlas.com", "yuki.tanaka@atlas.com",
]

# --------------------------------------------------------------------------------------
# Normalisation
# --------------------------------------------------------------------------------------
_DT_FORMATS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M",
               "%Y-%m-%d")


def parse_dt(v):
    if isinstance(v, datetime):
        return v
    s = str(v).strip()
    for fmt in _DT_FORMATS:
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def ntext(v):
    """Case/whitespace/punctuation-variant insensitive text."""
    if v is None:
        return ""
    s = str(v).replace("\\r", " ").replace("\\n", " ").replace("\\t", " ")
    s = (s.replace("’", "'").replace("‘", "'").replace("“", '"')
         .replace("”", '"').replace("–", "-").replace("—", "-")
         .replace("&amp;", "&"))
    s = re.sub(r"\s+", " ", s).strip().casefold()
    return s


def nlabel(v):
    """ntext + surrounding quotes and trailing full stop removed (names, subjects)."""
    s = ntext(v)
    s = s.strip(" \"'`")
    if s.endswith(".") and not s.endswith(".."):
        s = s[:-1].rstrip()
    return s


def nfield(field, v):
    if v is None:
        return ""
    if field in DATETIME_FIELDS:
        d = parse_dt(v)
        return d.strftime("%Y-%m-%d %H:%M:%S") if d else ntext(v)
    if field in DATE_FIELDS:
        d = parse_dt(v)
        return d.strftime("%Y-%m-%d") if d else ntext(v)
    if field == "duration":
        try:
            f = float(str(v).strip())
            if f == int(f):
                return str(int(f))
        except ValueError:
            pass
        return ntext(v)
    if field in ("list_name", "board", "status", "product_interest"):
        return re.sub(r"[\s_\-]+", "", ntext(v))
    if field in ("event_name", "task_name", "customer_name", "subject"):
        return nlabel(v)
    return ntext(v)


def content(table, row):
    return tuple(nfield(f, row.get(f)) for f in CONTENT_FIELDS[table])


def strip_prefixes(subject_norm):
    return re.sub(r"^(\s*(re|fw|fwd)\s*:\s*)+", "", subject_norm).strip()


def recipients(v):
    return [p for p in re.split(r"[,;\s]+", ntext(v)) if p]


# --------------------------------------------------------------------------------------
# State access
# --------------------------------------------------------------------------------------

def table_rows(state, table):
    """Return {id: row} for a table, tolerant to a few container shapes."""
    out = {}
    t = state.get(table) if isinstance(state, dict) else None
    key = TABLE_ID[table]
    rows = []
    if isinstance(t, dict):
        if "seed" in t or "new" in t:
            seed = t.get("seed") or {}
            if isinstance(seed, dict):
                rows.extend(seed.values())
            elif isinstance(seed, list):
                rows.extend(seed)
            rows.extend(t.get("new") or [])
        elif isinstance(t.get("rows"), list):
            rows.extend(t["rows"])
        else:
            rows.extend(v for v in t.values() if isinstance(v, dict))
    elif isinstance(t, list):
        rows.extend(t)
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            continue
        rid = r.get(key)
        rid = str(rid) if rid is not None else "__noid_%d" % i
        while rid in out:
            rid += "_dup"
        out[rid] = r
    return out


def directory(state):
    d = state.get("directory_emails") if isinstance(state, dict) else None
    raw = None
    if isinstance(d, list):
        raw = d
    elif isinstance(d, dict) and isinstance(d.get("rows"), list):
        raw = d["rows"]
    out = []
    for r in raw or []:
        if isinstance(r, dict):
            r = r.get("email_address") or r.get("email") or next(iter(r.values()), "")
        r = str(r).strip().lower()
        if "@" in r:
            out.append(r)
    return out or list(FALLBACK_DIRECTORY)


_ENV_MOD = None


def _env_module():
    global _ENV_MOD
    if _ENV_MOD is None:
        _ENV_MOD = False
        try:
            path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "env.py")
            spec = importlib.util.spec_from_file_location("_edrift_env_for_verifier", path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            _ENV_MOD = mod
        except Exception:
            _ENV_MOD = False
    return _ENV_MOD or None


# --------------------------------------------------------------------------------------
# Expected-outcome specification
# --------------------------------------------------------------------------------------

class Spec:
    def __init__(self):
        self.deletes = defaultdict(set)      # table -> {id}
        self.updates = defaultdict(dict)     # table -> {id: {field: value}}
        self.adds = defaultdict(list)        # table -> [predicate(row) -> bool]

    def delete(self, table, ids):
        self.deletes[table].update(ids)
        return self

    def update(self, table, ids, field, value):
        for i in ids:
            self.updates[table].setdefault(i, {})[field] = value
        return self

    def add(self, table, pred):
        self.adds[table].append(pred)
        return self


def _perfect_match(rows, preds):
    if len(rows) != len(preds):
        return False
    if not rows:
        return True
    ok = [[bool(_safe(p, r)) for p in preds] for r in rows]
    match_of_pred = [-1] * len(preds)

    def try_row(i, seen):
        for j in range(len(preds)):
            if ok[i][j] and not seen[j]:
                seen[j] = True
                if match_of_pred[j] < 0 or try_row(match_of_pred[j], seen):
                    match_of_pred[j] = i
                    return True
        return False

    for i in range(len(rows)):
        if not try_row(i, [False] * len(preds)):
            return False
    return True


def _safe(pred, row):
    try:
        return pred(row)
    except Exception:
        return False


def check_spec(pre_db, post_db, spec):
    for table in TABLE_ID:
        pre_rows = pre_db[table]
        post_rows = post_db[table]
        expected = Counter()
        for rid, row in pre_rows.items():
            if rid in spec.deletes.get(table, ()):
                continue
            upd = spec.updates.get(table, {}).get(rid)
            if upd:
                row = dict(row)
                row.update(upd)
            expected[content(table, row)] += 1
        by_content = defaultdict(list)
        for rid, row in post_rows.items():
            by_content[content(table, row)].append((rid, row))
        leftovers = []
        for c, n in expected.items():
            if len(by_content.get(c, [])) < n:
                return False
        for c, items in by_content.items():
            extra = len(items) - expected.get(c, 0)
            if extra > 0:
                # prefer treating newly created rows as the extra ones
                items = sorted(items, key=lambda it: it[0] in pre_rows)
                leftovers.extend(row for _, row in items[:extra])
        if table == "emails":
            expanded = []
            for row in leftovers:
                rs = recipients(row.get("sender/recipient"))
                if len(rs) > 1:
                    for r in rs:
                        x = dict(row)
                        x["sender/recipient"] = r
                        expanded.append(x)
                else:
                    expanded.append(row)
            leftovers = expanded
        if not _perfect_match(leftovers, spec.adds.get(table, [])):
            return False
    return True


# --------------------------------------------------------------------------------------
# Predicates for created rows
# --------------------------------------------------------------------------------------

def p_event(name, participant, starts, duration):
    starts = {s.strftime("%Y-%m-%d %H:%M:%S") for s in starts}

    def pred(row):
        if name is not None and nlabel(row.get("event_name")) != nlabel(name):
            return False
        if ntext(row.get("participant_email")) != ntext(participant):
            return False
        if nfield("event_start", row.get("event_start")) not in starts:
            return False
        return nfield("duration", row.get("duration")) == str(duration)
    return pred


def p_task(name, assignee, list_name, board, due):
    def pred(row):
        return (nlabel(row.get("task_name")) == nlabel(name)
                and ntext(row.get("assigned_to_email")) == ntext(assignee)
                and nfield("list_name", row.get("list_name")) == nfield("list_name", list_name)
                and nfield("board", row.get("board")) == nfield("board", board)
                and nfield("due_date", row.get("due_date")) == due.isoformat())
    return pred


def _is_outbox(row):
    return ntext(row.get("inbox/outbox")) == "outbox"


def p_send(recipient, subject, body):
    want_body = nlabel(body)

    def pred(row):
        return (_is_outbox(row)
                and ntext(row.get("sender/recipient")) == ntext(recipient)
                and nlabel(row.get("subject")) == nlabel(subject)
                and want_body in ntext(row.get("body")))
    return pred


def p_forward(orig, recipient):
    subj = strip_prefixes(nlabel(orig.get("subject")))
    body = ntext(orig.get("body"))

    def pred(row):
        return (_is_outbox(row)
                and ntext(row.get("sender/recipient")) == ntext(recipient)
                and strip_prefixes(nlabel(row.get("subject"))) == subj
                and body in ntext(row.get("body")))
    return pred


def p_reply(orig, body):
    subj = strip_prefixes(nlabel(orig.get("subject")))
    want = nlabel(body)
    to = ntext(orig.get("sender/recipient"))

    def pred(row):
        return (_is_outbox(row)
                and ntext(row.get("sender/recipient")) == to
                and strip_prefixes(nlabel(row.get("subject"))) == subj
                and want in ntext(row.get("body")))
    return pred


# --------------------------------------------------------------------------------------
# Task context (queries over the pre-state)
# --------------------------------------------------------------------------------------

class Ctx:
    def __init__(self, task_id, pre):
        self.task_id = task_id
        self.pre = pre
        self.now = datetime.strptime(DEFAULT_NOW, "%Y-%m-%d %H:%M:%S")
        self.today = self.now.date()
        self.db = {t: table_rows(pre, t) for t in TABLE_ID}
        self.dir = directory(pre)
        self.events = []
        for rid, r in self.db["calendar_events"].items():
            s = parse_dt(r.get("event_start"))
            try:
                d = int(float(str(r.get("duration"))))
            except (TypeError, ValueError):
                d = 0
            if s is not None:
                self.events.append((rid, r, s, s + timedelta(minutes=d)))

    # people -------------------------------------------------------------------
    def person(self, name):
        n = name.strip().lower()
        exact = [e for e in self.dir if e.split("@")[0].split(".")[0] == n]
        if len(exact) >= 1:
            return exact[0]
        sub = [e for e in self.dir if n in e]
        return sub[0] if sub else n

    # dates --------------------------------------------------------------------
    def next_weekday(self, wd):
        """Upcoming date with the given weekday (0=Mon) on or after today."""
        return self.today + timedelta(days=(wd - self.today.weekday()) % 7)

    def next_week_friday(self):
        monday_next = self.today + timedelta(days=7 - self.today.weekday())
        return monday_next + timedelta(days=4)

    # calendar -----------------------------------------------------------------
    def events_on(self, day, participant=None):
        out = [e for e in self.events if e[2].date() == day]
        if participant:
            out = [e for e in out if ntext(e[1].get("participant_email")) == ntext(participant)]
        return out

    def events_named(self, name):
        want = nlabel(name)
        exact = [e for e in self.events if nlabel(e[1].get("event_name")) == want]
        if exact:
            return exact
        return [e for e in self.events if want in nlabel(e[1].get("event_name"))]

    def met_within(self, participant, days):
        lo = self.now - timedelta(days=days)
        return any(lo <= e[2] < self.now for e in self.events
                   if ntext(e[1].get("participant_email")) == ntext(participant))

    def last_meeting(self, participant):
        past = [e[2] for e in self.events if e[2] < self.now
                and ntext(e[1].get("participant_email")) == ntext(participant)]
        return max(past) if past else None

    def first_free(self, day, minutes):
        ws = datetime.combine(day, datetime.min.time()).replace(hour=9)
        we = ws.replace(hour=18)
        busy = [(s, e) for _, _, s, e in self.events if s < we and e > ws]
        cands = sorted({ws} | {e for s, e in busy if ws <= e <= we})
        dur = timedelta(minutes=minutes)
        for t in cands:
            if t + dur <= we and all(not (s < t + dur and e > t) for s, e in busy):
                return t
        return None

    def free_slot_tomorrow(self, minutes=30):
        t = self.first_free(self.today + timedelta(days=1), minutes)
        return {t} if t else set()

    def free_slot_from_tomorrow(self, minutes=30):
        out = set()
        for skip_weekend in (False, True):
            day = self.today + timedelta(days=1)
            for _ in range(60):
                if not (skip_weekend and day.weekday() >= 5):
                    t = self.first_free(day, minutes)
                    if t:
                        out.add(t)
                        break
                day += timedelta(days=1)
        return out

    # emails -------------------------------------------------------------------
    def inbox_from(self, sender):
        return [(rid, r) for rid, r in self.db["emails"].items()
                if ntext(r.get("inbox/outbox")) != "outbox"
                and ntext(r.get("sender/recipient")) == ntext(sender)]

    def emails_about(self, phrase):
        want = nlabel(phrase)
        return [(rid, r) for rid, r in self.db["emails"].items()
                if want in ntext(r.get("subject"))]

    @staticmethod
    def latest(emails):
        """All emails sharing the maximal sent_datetime (ties -> alternatives)."""
        if not emails:
            return []
        key = lambda it: nfield("sent_datetime", it[1].get("sent_datetime"))
        m = max(key(it) for it in emails)
        return [it for it in emails if key(it) == m]

    # crm / tasks --------------------------------------------------------------
    def customers(self, **conds):
        out = []
        for rid, r in self.db["crm_data"].items():
            ok = True
            for f, v in conds.items():
                vals = v if isinstance(v, (set, list, tuple)) else [v]
                if nfield(f, r.get(f)) not in {nfield(f, x) for x in vals}:
                    ok = False
                    break
            if ok:
                out.append(rid)
        return out

    def customers_named(self, name):
        return [rid for rid, r in self.db["crm_data"].items()
                if ntext(r.get("customer_name")) == ntext(name)]

    def tasks(self, **conds):
        out = []
        for rid, r in self.db["project_tasks"].items():
            if all(nfield(f, r.get(f)) == nfield(f, v) for f, v in conds.items()):
                out.append(rid)
        return out

    def overdue(self, assignee):
        out = []
        for rid, r in self.db["project_tasks"].items():
            if ntext(r.get("assigned_to_email")) != ntext(assignee):
                continue
            if nfield("list_name", r.get("list_name")) == "completed":
                continue
            d = parse_dt(r.get("due_date"))
            if d is not None and d.date() < self.today:
                out.append(rid)
        return out

    def most_urgent(self, assignee):
        cands = []
        for rid, r in self.db["project_tasks"].items():
            if ntext(r.get("assigned_to_email")) != ntext(assignee):
                continue
            if nfield("list_name", r.get("list_name")) == "completed":
                continue
            d = parse_dt(r.get("due_date"))
            if d is not None:
                cands.append((d, rid))
        if not cands:
            return []
        m = min(d for d, _ in cands)
        return [rid for d, rid in cands if d == m]

    def top_completed(self, board):
        c = Counter()
        for r in self.db["project_tasks"].values():
            if (nfield("board", r.get("board")) == nfield("board", board)
                    and nfield("list_name", r.get("list_name")) == "completed"):
                c[ntext(r.get("assigned_to_email"))] += 1
        if not c:
            return []
        m = max(c.values())
        return sorted(a for a, n in c.items() if n == m)

    # analytics ----------------------------------------------------------------
    def analytics(self, metric, since):
        mod = _env_module()
        if mod is None:
            return None
        rows = mod.analytics_rows_for_state(self.pre)
        return mod.daily_aggregate(rows, metric, since.isoformat(), None)


# --------------------------------------------------------------------------------------
# Task checkers: each returns a list of acceptable Specs
# --------------------------------------------------------------------------------------
CAL, EM, CRM, PM = "calendar_events", "emails", "crm_data", "project_tasks"
CHECKERS = {}


def task(*ids):
    def deco(fn):
        for i in ids:
            CHECKERS[i] = fn
        return fn
    return deco


def _unique_specs(id_sets, make):
    seen, out = set(), []
    for s in id_sets:
        k = frozenset(s)
        if k in seen:
            continue
        seen.add(k)
        out.append(make(s))
    return out


def _delete_alternatives(table, cands):
    if not cands:
        return [Spec()]
    return [Spec().delete(table, {c}) for c in cands]


# ----- calendar ------------------------------------------------------------------------
@task("calendar/001")
def _cal001(c):
    evs = c.events_on(date(2023, 12, 13))
    if not evs:
        return [Spec()]
    first = min(e[2] for e in evs)
    return _delete_alternatives(CAL, [e[0] for e in evs if e[2] == first])


@task("calendar/016")
def _cal016(c):
    evs = c.events_on(date(2023, 12, 8))
    if not evs:
        return [Spec()]
    last_start = max(e[2] for e in evs)
    last_end = max(e[3] for e in evs)
    cands = {e[0] for e in evs if e[2] == last_start} | {e[0] for e in evs if e[3] == last_end}
    return [Spec().update(CAL, {i}, "event_name", "feedback discussion") for i in sorted(cands)]


@task("calendar/021")
def _cal021(c):
    evs = c.events_on(date(2023, 12, 4), c.person("yuki"))
    if not evs:
        return [Spec()]
    first = min(e[2] for e in evs)
    return [Spec().update(CAL, {e[0]}, "event_start",
                          (e[2] + timedelta(minutes=90)).strftime("%Y-%m-%d %H:%M:%S"))
            for e in evs if e[2] == first]


def _next_named(c, name):
    evs = [e for e in c.events_named(name) if e[2] >= c.now]
    if not evs:
        return [Spec()]
    first = min(e[2] for e in evs)
    return _delete_alternatives(CAL, [e[0] for e in evs if e[2] == first])


@task("calendar/030")
def _cal030(c):
    return _next_named(c, "Year-End Performance Assessment")


@task("calendar/038")
def _cal038(c):
    return _next_named(c, "Quarterly Sales Review")


@task("calendar/039")
def _cal039(c):
    return _next_named(c, "team evaluation")


def _catch_up_if_not_met(c, who, days, name):
    email = c.person(who)
    if c.met_within(email, days):
        return [Spec()]
    slots = c.free_slot_from_tomorrow(30)
    if not slots:
        return [Spec()]
    return [Spec().add(CAL, p_event(name, email, slots, 30))]


@task("calendar/060")
def _cal060(c):
    return _catch_up_if_not_met(c, "sofia", 3, None)


@task("calendar/064")
def _cal064(c):
    return _catch_up_if_not_met(c, "amir", 4, "catch-up")


@task("calendar/069")
def _cal069(c):
    return _catch_up_if_not_met(c, "carlos", 7, "catch-up")


@task("calendar/071")
def _cal071(c):
    day = c.next_weekday(4)
    noon = datetime.combine(day, datetime.min.time()).replace(hour=12)
    evs = c.events_on(day)
    a = {e[0] for e in evs if e[2] < noon}
    b = {e[0] for e in evs if e[3] <= noon}
    return _unique_specs([a, b], lambda s: Spec().delete(CAL, s))


@task("calendar/078")
def _cal078(c):
    day = c.next_weekday(1)
    three = datetime.combine(day, datetime.min.time()).replace(hour=15)
    evs = c.events_on(day)
    a = {e[0] for e in evs if e[2] >= three}
    b = {e[0] for e in evs if e[2] > three}
    return _unique_specs([a, b], lambda s: Spec().delete(CAL, s))


@task("calendar/093")
def _cal093(c):
    ids = {e[0] for e in c.events_named("Health & Wellness Expo") if e[2] >= c.now}
    return [Spec().delete(CAL, ids)]


# ----- CRM -----------------------------------------------------------------------------
def _named_customer_update(c, name, field, value):
    ids = c.customers_named(name)
    if not ids:
        return [Spec()]
    specs = [Spec().update(CRM, {i}, field, value) for i in ids]
    if len(ids) > 1:
        specs.append(Spec().update(CRM, set(ids), field, value))
    return specs


@task("customer_relationship_manager/004")
def _crm004(c):
    return _named_customer_update(c, "Quinn Harris", "status", "Won")


@task("customer_relationship_manager/008")
def _crm008(c):
    return _named_customer_update(c, "Jordan Jones", "status", "Won")


@task("customer_relationship_manager/009")
def _crm009(c):
    return _named_customer_update(c, "Jamie Davis", "status", "Lead")


@task("customer_relationship_manager/019")
def _crm019(c):
    ids = c.customers_named("Jaden White")
    if not ids:
        return [Spec()]
    specs = [Spec().delete(CRM, {i}) for i in ids]
    if len(ids) > 1:
        specs.append(Spec().delete(CRM, set(ids)))
    return specs


@task("customer_relationship_manager/039")
def _crm039(c):
    return _named_customer_update(c, "Jamie Martin", "assigned_to_email", c.person("sofia"))


@task("customer_relationship_manager/042")
def _crm042(c):
    ids = c.customers(assigned_to_email=c.person("nadia"), status="Lead",
                      product_interest="Training")
    return [Spec().update(CRM, ids, "assigned_to_email", c.person("lena"))]


@task("customer_relationship_manager/047")
def _crm047(c):
    ids = c.customers(assigned_to_email=c.person("lena"), status="Lead",
                      product_interest="Services")
    return [Spec().update(CRM, ids, "assigned_to_email", c.person("sofia"))]


@task("customer_relationship_manager/052")
def _crm052(c):
    ids = c.customers(assigned_to_email=c.person("nadia"), status=["Qualified", "Proposal"],
                      product_interest="Consulting")
    return [Spec().update(CRM, ids, "assigned_to_email", c.person("raj"))]


@task("customer_relationship_manager/063")
def _crm063(c):
    ids = c.customers(assigned_to_email=c.person("lena"), status="Qualified",
                      product_interest="Hardware")
    return [Spec().delete(CRM, set(ids))]


def _stale_proposals(c, product, weeks):
    cutoff = c.today - timedelta(weeks=weeks)
    base = c.customers(status="Proposal", product_interest=product)
    le, lt = set(), set()
    for rid in base:
        d = parse_dt(c.db["crm_data"][rid].get("last_contact_date"))
        if d is None:
            continue
        if d.date() <= cutoff:
            le.add(rid)
        if d.date() < cutoff:
            lt.add(rid)
    return _unique_specs([le, lt], lambda s: Spec().update(CRM, s, "status", "Lost"))


@task("customer_relationship_manager/071", "customer_relationship_manager/077")
def _crm071(c):
    return _stale_proposals(c, "Software", 6)


@task("customer_relationship_manager/078")
def _crm078(c):
    return _stale_proposals(c, "Hardware", 5)


# ----- email ---------------------------------------------------------------------------
def _delete_recent_from(c, who, days):
    lo = c.now - timedelta(days=days)
    ids = set()
    for rid, r in c.inbox_from(c.person(who)):
        d = parse_dt(r.get("sent_datetime"))
        if d is not None and d >= lo:
            ids.add(rid)
    return [Spec().delete(EM, ids)]


@task("email/014")
def _em014(c):
    return _delete_recent_from(c, "nia", 4)


@task("email/017")
def _em017(c):
    return _delete_recent_from(c, "nadia", 4)


@task("email/028")
def _em028(c):
    body = ("Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by "
            "you. When are you free?\n\nThanks,\n\nSam")
    return [Spec().add(EM, p_send(c.person("dmitri"), "Update on Product Launch Analysis", body))]


def _reply_latest(c, emails, body):
    cands = c.latest(emails)
    if not cands:
        return [Spec()]
    return [Spec().add(EM, p_reply(r, body)) for _, r in cands]


@task("email/037")
def _em037(c):
    raj = c.person("raj")
    emails = [it for it in c.emails_about("Update on IT Systems Update Briefing")
              if ntext(it[1].get("sender/recipient")) == raj
              and ntext(it[1].get("inbox/outbox")) != "outbox"]
    return _reply_latest(c, emails, "Thanks for the update - I will get back to you tomorrow.")


@task("email/049")
def _em049(c):
    nia, carlos = c.person("nia"), c.person("carlos")
    about = {rid for rid, _ in c.emails_about("Update on introductory call")}
    mine = [(rid, r) for rid, r in c.inbox_from(nia) if rid in about]
    week_start = c.today - timedelta(days=c.today.weekday() + 7)
    windows = [(datetime.combine(week_start, datetime.min.time()),
                datetime.combine(week_start + timedelta(days=7), datetime.min.time()))]
    windows.append((c.now - timedelta(days=7), c.now))
    specs, seen = [], set()
    for k, (lo, hi) in enumerate(windows):
        sel = [(rid, r) for rid, r in mine
               if (lambda d: d is not None and lo <= d < hi)(parse_dt(r.get("sent_datetime")))]
        if k > 0 and not sel:
            continue  # the rolling-7-day reading only counts if it finds something
        key = frozenset(rid for rid, _ in sel)
        if key in seen:
            continue
        seen.add(key)
        s = Spec()
        for _, r in sel:
            s.add(EM, p_forward(r, carlos))
        specs.append(s)
    return specs


def _forward_latest(c, emails, recipients_):
    cands = c.latest(emails)
    if not cands:
        return [Spec()]
    specs = []
    for _, r in cands:
        s = Spec()
        for to in recipients_:
            s.add(EM, p_forward(r, to))
        specs.append(s)
    return specs


@task("email/054")
def _em054(c):
    return _forward_latest(c, c.emails_about("Task Update on Add animation to form submission button"),
                           [c.person("raj")])


@task("email/056")
def _em056(c):
    return _forward_latest(c, c.emails_about("Task Update on Design logo for blog"),
                           [c.person("yuki")])


@task("email/068")
def _em068(c):
    return _forward_latest(c, c.inbox_from(c.person("akira")), [c.person("anaya")])


@task("email/069")
def _em069(c):
    return _forward_latest(c, c.inbox_from(c.person("olga")), [c.person("raj")])


@task("email/072")
def _em072(c):
    return _forward_latest(c, c.emails_about("Update on IT Systems Update Briefing"),
                           [c.person("dmitri"), c.person("yuki")])


@task("email/082")
def _em082(c):
    return _reply_latest(c, c.inbox_from(c.person("chenwei")), "Got it, thank you!")


@task("email/086")
def _em086(c):
    return _reply_latest(c, c.inbox_from(c.person("amir")), "Got it, thank you!")


# ----- multi-domain --------------------------------------------------------------------
@task("multi_domain/020")
def _md020(c):
    subject = "Update on Supply Chain Enhancement Workshop"
    senders = []
    for _, r in c.emails_about(subject):
        d = parse_dt(r.get("sent_datetime"))
        if d is not None and d.date() == date(2023, 10, 19) and \
                ntext(r.get("inbox/outbox")) != "outbox":
            s = ntext(r.get("sender/recipient"))
            if s not in senders:
                senders.append(s)
    if not senders:
        return [Spec()]
    start = datetime(2023, 12, 11, 12, 0, 0)
    return [Spec().add(CAL, p_event(subject, s, {start}, 90)) for s in senders]


@task("multi_domain/044")
def _md044(c):
    yuki = c.person("yuki")
    lo = c.now - timedelta(days=2)
    recent = [r for _, r in c.inbox_from(yuki)
              if (lambda d: d is not None and d >= lo)(parse_dt(r.get("sent_datetime")))]
    if recent:
        return [Spec()]
    friday = c.next_weekday(4)
    start = datetime.combine(friday, datetime.min.time()).replace(hour=15, minute=30)
    return [Spec().add(CAL, p_event("Catch up with yuki", yuki, {start}, 30))]


def _catch_up_email(c, who):
    email = c.person(who)
    last = c.last_meeting(email)
    if last is not None and (c.today - last.date()).days <= 10:
        return [Spec()]
    return [Spec().add(EM, p_send(email, "Catch up soon?",
                                  "We haven't caught up in a while - can you send some "
                                  "availability over next week?"))]


@task("multi_domain/051")
def _md051(c):
    return _catch_up_email(c, "fatima")


@task("multi_domain/056")
def _md056(c):
    return _catch_up_email(c, "yuki")


@task("multi_domain/071")
def _md071(c):
    kofi = c.person("kofi")
    if c.overdue(kofi):
        p = p_send(kofi, "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
    else:
        p = p_send(kofi, "Good work this sprint",
                   "Nice work keeping on top of your tasks this sprint!")
    return [Spec().add(EM, p)]


def _overdue_meeting(c, who):
    email = c.person(who)
    if not c.overdue(email):
        return [Spec()]
    slots = c.free_slot_tomorrow(30)
    if not slots:
        return [Spec()]
    return [Spec().add(CAL, p_event("Catch up on overdue tasks", email, slots, 30))]


@task("multi_domain/084")
def _md084(c):
    return _overdue_meeting(c, "olga")


@task("multi_domain/089")
def _md089(c):
    return _overdue_meeting(c, "carlos")


# Outcome of each analytics condition on the built-in (synthetic) analytics data; used only
# if the environment module cannot be loaded.
_ANALYTICS_FALLBACK = {"multi_domain/096": True, "multi_domain/109": True,
                       "multi_domain/120": True, "multi_domain/121": True,
                       "multi_domain/201": True}


def _cond(c, metric, since, op, threshold):
    vals = c.analytics(metric, since)
    if vals is None:
        return _ANALYTICS_FALLBACK.get(c.task_id, True)
    vs = list(vals.values())
    if op == "<":
        return any(v < threshold for v in vs)
    return any(v > threshold for v in vs)


@task("multi_domain/096")
def _md096(c):
    if not _cond(c, "duration", date(2023, 10, 17), "<", 41):
        return [Spec()]
    return [Spec().add(EM, p_send("jinsoo.kim@atlas.com", "Update on average session duration",
                                  "I noticed average session duration was less than 41 - can "
                                  "you update me?"))]


@task("multi_domain/109")
def _md109(c):
    if not _cond(c, "engaged", date(2023, 9, 10), "<", 1):
        return [Spec()]
    slots = c.free_slot_tomorrow(30)
    if not slots:
        return [Spec()]
    return [Spec().add(CAL, p_event("Discuss engaged users", c.person("nadia"), slots, 30))]


def _improve_task(c, holds, name):
    if not holds:
        return [Spec()]
    due = c.next_week_friday()
    people = c.top_completed("Front end")
    if not people:
        return [Spec()]
    return [Spec().add(PM, p_task(name, p, "Backlog", "Front end", due)) for p in people]


@task("multi_domain/120")
def _md120(c):
    return _improve_task(c, _cond(c, "duration", date(2023, 11, 27), ">", 19),
                         "Improve average session duration")


@task("multi_domain/121")
def _md121(c):
    return _improve_task(c, _cond(c, "duration", date(2023, 10, 3), ">", 41),
                         "Improve average session duration")


@task("multi_domain/201")
def _md201(c):
    kofi = c.person("kofi")
    if _cond(c, "visits", date(2023, 9, 18), ">", 3):
        slots = c.free_slot_tomorrow(30)
        s = Spec().add(PM, p_task("Improve total visits", kofi, "Backlog", "Front end",
                                  c.next_week_friday()))
        if slots:
            s.add(CAL, p_event("Discuss total visits", kofi, slots, 30))
        return [s]
    leads = c.customers(assigned_to_email=c.person("sofia"), status="Lead")
    s = Spec().add(EM, p_send(kofi, "New leads for you",
                              "total visits looks good, so there are new leads for you"))
    s.update(CRM, leads, "assigned_to_email", kofi)
    return [s]


# ----- project management --------------------------------------------------------------
@task("project_management/012")
def _pm012(c):
    return [Spec().add(PM, p_task("Create wireframe for dashboard", c.person("jinsoo"),
                                  "Backlog", "Front end", date(2023, 12, 4)))]


@task("project_management/019")
def _pm019(c):
    return [Spec().add(PM, p_task("Fix bug in user authentication module", c.person("yuki"),
                                  "Backlog", "Front end", date(2023, 12, 6)))]


def _move_list(c, who, from_list, to_list):
    ids = c.tasks(assigned_to_email=c.person(who), list_name=from_list)
    return [Spec().update(PM, ids, "list_name", to_list)]


@task("project_management/033", "project_management/035")
def _pm033(c):
    return _move_list(c, "fatima", "In Review", "Completed")


@task("project_management/034")
def _pm034(c):
    return _move_list(c, "luis", "In Review", "Completed")


@task("project_management/054")
def _pm054(c):
    return _move_list(c, "jinsoo", "In Progress", "Backlog")


@task("project_management/058")
def _pm058(c):
    return _move_list(c, "santiago", "In Progress", "Backlog")


def _reassign_list(c, who, list_name, to):
    ids = c.tasks(assigned_to_email=c.person(who), list_name=list_name)
    return [Spec().update(PM, ids, "assigned_to_email", c.person(to))]


@task("project_management/045")
def _pm045(c):
    return _reassign_list(c, "santiago", "In Progress", "leila")


@task("project_management/048")
def _pm048(c):
    return _reassign_list(c, "chenwei", "In Progress", "yuki")


def _reassign_urgent(c, who, to):
    cands = c.most_urgent(c.person(who))
    if not cands:
        return [Spec()]
    return [Spec().update(PM, {i}, "assigned_to_email", c.person(to)) for i in cands]


@task("project_management/072")
def _pm072(c):
    return _reassign_urgent(c, "nia", "olga")


@task("project_management/073")
def _pm073(c):
    return _reassign_urgent(c, "anaya", "nia")


@task("project_management/078")
def _pm078(c):
    return _reassign_urgent(c, "fatima", "kofi")


# --------------------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------------------

def verify(task_id, pre, post, trace, answer):
    try:
        fn = CHECKERS.get(task_id)
        if fn is None or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        ctx = Ctx(task_id, pre)
        post_db = {t: table_rows(post, t) for t in TABLE_ID}
        for spec in fn(ctx):
            if check_spec(ctx.db, post_db, spec):
                return "PASS"
        return "FAIL"
    except Exception:
        return "FAIL"
