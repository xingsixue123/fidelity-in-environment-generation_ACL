"""Verifier for the workplace tool-use evaluation environment (60 user-request tasks).

Approach
--------
For every task the *intended end state* is recomputed from the `pre` state
(the current date/time is fixed by the task statements: Thursday 2023-11-30 00:00:00).
The agent's `post` state is then compared with that intended end state:

* every seed record of calendar / CRM / project tasks / emails must be exactly as in `pre`,
  except for the records the task requires to be changed or deleted;
* the records the agent created (`new` lists) must match exactly the records the task
  requires (multiset match, no duplicates, no extras);
* nothing else may change (no plot files, analytics, directory);
* the trace is used for one thing the state cannot show: outgoing e-mails that were sent
  and then deleted again (an unrequested e-mail was still sent) and plot creation.

Read-only calls, transient intermediate writes on the right record and failed calls
are not penalised.  The final text answer is not graded (the pass criterion is the end
state of the databases).

Standard library only, deterministic, never raises (returns "FAIL" on any problem).
"""

import re
from datetime import date, datetime, timedelta

NOW = datetime(2023, 11, 30, 0, 0, 0)
TODAY = NOW.date()
TOMORROW = TODAY + timedelta(days=1)
DAY_START = 9 * 60      # meetings must not start before 9am
DAY_END = 18 * 60       # ... or end after 6pm

DOMS = ("emails", "calendar_events", "project_tasks", "crm_data")

_ANY = object()

EMAIL_FIELDS = {"assigned_to_email", "participant_email", "customer_email", "sender/recipient"}
ENUM_FIELDS = {"status", "list_name", "board", "product_interest", "inbox/outbox"}
EXACT_FIELDS = {"event_start", "due_date", "last_contact_date", "follow_up_by", "event_id",
                "task_id", "customer_id", "email_id", "sent_datetime"}


# ----------------------------------------------------------------------------- helpers
def _lc(s):
    return str(s).strip().lower()


def _ws(s):
    return re.sub(r"\s+", " ", str(s)).strip()


def _bnorm(s):
    """Normalise an e-mail body: literal backslash-n -> newline, drop quote markers,
    collapse whitespace.  Case is preserved."""
    s = str(s).replace("\\r\\n", "\n").replace("\\n", "\n").replace("\\t", " ")
    s = re.sub(r"(?m)^[ \t]*(?:>[ \t]*)+", "", s)
    return _ws(s)


def _dt(s):
    try:
        return datetime.strptime(str(s).strip(), "%Y-%m-%d %H:%M:%S")
    except Exception:
        return None


def _fmt(d):
    return d.strftime("%Y-%m-%d %H:%M:%S")


def _as_int(x):
    return int(float(str(x).strip()))


def _field_eq(field, actual, expected):
    if expected is _ANY:
        return True
    if actual is None or expected is None:
        return actual is None and expected is None
    try:
        if field in EMAIL_FIELDS or field in ENUM_FIELDS:
            return _lc(actual) == _lc(expected)
        if field == "duration":
            return _as_int(actual) == _as_int(expected)
        if field in EXACT_FIELDS:
            return str(actual).strip() == str(expected).strip()
        return _ws(actual) == _ws(expected)          # free text: case sensitive
    except Exception:
        return False


def _prefix_strip(subject):
    s = _ws(subject)
    while True:
        m = re.match(r"(?i)^(re|fw|fwd)\s*:\s*(.*)$", s)
        if not m:
            return s
        s = m.group(2).strip()


# ----------------------------------------------------------------------------- expectations
class Exp:
    def __init__(self, pre):
        self.pre = pre
        self.upd = {d: {} for d in DOMS}      # dom -> id -> {field: value}
        self.dele = {d: set() for d in DOMS}  # dom -> ids
        self.new = {d: [] for d in DOMS}      # dom -> list of spec dicts (not emails)
        self.mail = []                        # expected outgoing e-mails (one per recipient)
        self._addrs = None

    # ---- people
    def addr(self, first):
        if self._addrs is None:
            s = set()
            for dom, f in (("emails", "sender/recipient"), ("calendar_events", "participant_email"),
                           ("project_tasks", "assigned_to_email"), ("crm_data", "assigned_to_email")):
                for v in self.pre[dom]["seed"].values():
                    a = _lc(v.get(f) or "")
                    if a.endswith("@atlas.com"):
                        s.add(a)
            self._addrs = s
        hits = [a for a in self._addrs if a.split("@")[0].split(".")[0] == first]
        if len(hits) != 1:
            raise ValueError("ambiguous person " + first)
        return hits[0]

    # ---- data access
    def events(self):
        out = []
        for k, v in self.pre["calendar_events"]["seed"].items():
            d = _dt(v["event_start"])
            if d is not None:
                out.append((k, v, d))
        out.sort(key=lambda t: (t[2], t[0]))
        return out

    def customers(self):
        return list(self.pre["crm_data"]["seed"].items())

    def tasks(self):
        return list(self.pre["project_tasks"]["seed"].items())

    def emails(self):
        out = []
        for k, v in self.pre["emails"]["seed"].items():
            d = _dt(v["sent_datetime"]) if isinstance(v["sent_datetime"], str) else None
            if d is not None:
                out.append((k, v, d))
        return out

    # ---- effects
    def set_field(self, dom, rid, field, value):
        self.upd[dom].setdefault(rid, {})[field] = value

    def delete(self, dom, rid):
        self.dele[dom].add(rid)

    def new_event(self, name, who, start, dur):
        self.new["calendar_events"].append({"event_name": name, "participant_email": who,
                                            "event_start": _fmt(start), "duration": dur})

    def new_task(self, name, who, due, board="Front end", lst="Backlog"):
        self.new["project_tasks"].append({"task_name": name, "assigned_to_email": who,
                                          "list_name": lst, "due_date": due, "board": board})

    def send(self, to, subject, body):
        self.mail.append({"kind": "send", "to": _lc(to), "subject": subject, "body": body})

    def reply(self, eid, body):
        o = self.pre["emails"]["seed"][eid]
        self.mail.append({"kind": "reply", "to": _lc(o["sender/recipient"]),
                          "subject": o["subject"], "body": body})

    def forward(self, eid, to):
        o = self.pre["emails"]["seed"][eid]
        want = _bnorm(o["body"])
        others = set()
        for k, v in self.pre["emails"]["seed"].items():
            b = _bnorm(v["body"])
            if k != eid and b and b != want and b not in want and want not in b:
                others.add(b)
        self.mail.append({"kind": "forward", "to": _lc(to), "subject": o["subject"], "body": o["body"],
                          "others": others})

    # ---- common queries
    def met_within(self, who, days):
        lo = NOW - timedelta(days=days)
        return any(v["participant_email"].strip().lower() == who and lo <= d <= NOW
                   for _, v, d in self.events())

    def mailed_within(self, who, days):
        lo = NOW - timedelta(days=days)
        return any(_lc(v["sender/recipient"]) == who and lo <= d < datetime.combine(TOMORROW, datetime.min.time())
                   for _, v, d in self.emails())

    def first_free_slot(self, day, dur):
        ev = [(d, d + timedelta(minutes=_as_int(v["duration"]))) for _, v, d in self.events()]
        base = datetime.combine(day, datetime.min.time())
        cands = [base + timedelta(minutes=DAY_START)] + [e for _, e in ev if e.date() == day]
        for t in sorted(set(cands)):
            end = t + timedelta(minutes=dur)
            if t < base + timedelta(minutes=DAY_START) or end > base + timedelta(minutes=DAY_END):
                continue
            if all(not (s < end and e > t) for s, e in ev):
                return t
        raise ValueError("no free slot")

    def overdue(self, who):
        return any(v["assigned_to_email"].strip().lower() == who and _lc(v["list_name"]) != "completed"
                   and v["due_date"] < TODAY.isoformat() for _, v in self.tasks())

    def latest_email(self, sender=None, subject=None):
        c = [(d, k) for k, v, d in self.emails()
             if (sender is None or _lc(v["sender/recipient"]) == sender)
             and (subject is None or subject.lower() in v["subject"].lower())]
        if not c:
            raise ValueError("no such email")
        return max(c)[1]


# ---- task builders -------------------------------------------------------------------------
def _next_named(x, name):
    c = [(d, k) for k, v, d in x.events() if _lc(v["event_name"]) == name.lower() and d >= NOW]
    x.delete("calendar_events", min(c)[1])


def _catch_up(x, first, days, name):
    if not x.met_within(x.addr(first), days):
        x.new_event(name, x.addr(first), x.first_free_slot(TOMORROW, 30), 30)


def _set_status(x, name, status):
    hit = [k for k, v in x.customers() if _lc(v["customer_name"]) == name.lower()]
    for k in hit:
        x.set_field("crm_data", k, "status", status)


def _reassign_customers(x, owner, to, status, interest):
    for k, v in x.customers():
        if (v["assigned_to_email"] == x.addr(owner) and _lc(v["product_interest"]) == interest
                and _lc(v["status"]) in status):
            x.set_field("crm_data", k, "assigned_to_email", x.addr(to))


def _stale_proposals(x, interest, weeks):
    cutoff = (TODAY - timedelta(weeks=weeks)).isoformat()
    for k, v in x.customers():
        if _lc(v["status"]) == "proposal" and _lc(v["product_interest"]) == interest \
                and v["last_contact_date"] and v["last_contact_date"] <= cutoff:
            x.set_field("crm_data", k, "status", "Lost")


def _delete_recent_from(x, first, days):
    lo = TODAY - timedelta(days=days)
    for k, v, d in x.emails():
        if _lc(v["sender/recipient"]) == x.addr(first) and v["inbox/outbox"] == "inbox" \
                and lo <= d.date() <= TODAY:
            x.delete("emails", k)


def _move_tasks(x, who, src, field, value):
    for k, v in x.tasks():
        if v["assigned_to_email"] == x.addr(who) and _lc(v["list_name"]) == src:
            x.set_field("project_tasks", k, field, value)


def _most_urgent(x, who, to):
    c = [(v["due_date"], k) for k, v in x.tasks()
         if v["assigned_to_email"] == x.addr(who) and _lc(v["list_name"]) != "completed"]
    x.set_field("project_tasks", min(c)[1], "assigned_to_email", x.addr(to))


def _reply_latest_from(x, first, body):
    x.reply(x.latest_email(sender=x.addr(first)), body)


def _forward_latest_from(x, first, to):
    x.forward(x.latest_email(sender=x.addr(first)), x.addr(to))


def _forward_latest_subject(x, subject, tos):
    e = x.latest_email(subject=subject)
    for t in tos:
        x.forward(e, x.addr(t))


def _t_cal_016(x):
    day = [(d, k) for k, v, d in x.events() if d.date() == date(2023, 12, 8)]
    x.set_field("calendar_events", max(day)[1], "event_name", "feedback discussion")


def _t_cal_021(x):
    day = [(d, k) for k, v, d in x.events()
           if d.date() == date(2023, 12, 4) and v["participant_email"] == x.addr("yuki")]
    d, k = min(day)
    x.set_field("calendar_events", k, "event_start", _fmt(d + timedelta(minutes=90)))


def _t_cal_001(x):
    day = [(d, k) for k, v, d in x.events() if d.date() == date(2023, 12, 13)]
    x.delete("calendar_events", min(day)[1])


def _t_cal_071(x):
    for k, v, d in x.events():
        if d.date() == date(2023, 12, 1) and d.hour < 12:
            x.delete("calendar_events", k)


def _t_cal_078(x):
    for k, v, d in x.events():
        if d.date() == date(2023, 12, 5) and (d.hour, d.minute, d.second) >= (15, 0, 0):
            x.delete("calendar_events", k)


def _t_cal_093(x):
    for k, v, d in x.events():
        if _lc(v["event_name"]) == "health & wellness expo" and d >= NOW:
            x.delete("calendar_events", k)


def _t_cal_060(x):
    # the task does not name the meeting -> any name is accepted
    if not x.met_within(x.addr("sofia"), 3):
        x.new_event(_ANY, x.addr("sofia"), x.first_free_slot(TOMORROW, 30), 30)


def _t_email_049(x):
    lo, hi = date(2023, 11, 20), date(2023, 11, 26)          # last calendar week (Mon-Sun)
    for k, v, d in x.emails():
        if _lc(v["sender/recipient"]) == x.addr("nia") and "update on introductory call" in v["subject"].lower() \
                and lo <= d.date() <= hi:
            x.forward(k, x.addr("carlos"))


def _t_multi_020(x):
    c = [(k, v) for k, v, d in x.emails() if d.date() == date(2023, 10, 19)
         and v["subject"].strip() == "Update on Supply Chain Enhancement Workshop"]
    if len(c) != 1:
        raise ValueError("email not unique")
    v = c[0][1]
    x.new_event(v["subject"], _lc(v["sender/recipient"]), datetime(2023, 12, 11, 12, 0, 0), 90)


def _t_multi_044(x):
    if not x.mailed_within(x.addr("yuki"), 2):
        x.new_event("Catch up with yuki", x.addr("yuki"), datetime(2023, 12, 1, 15, 30, 0), 30)


def _t_multi_catchup_mail(first):
    def f(x):
        if not x.met_within(x.addr(first), 10):
            x.send(x.addr(first), "Catch up soon?",
                   "We haven't caught up in a while - can you send some availability over next week?")
    return f


def _t_multi_071(x):
    if x.overdue(x.addr("kofi")):
        x.send(x.addr("kofi"), "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
    else:
        x.send(x.addr("kofi"), "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")


def _t_multi_overdue_meeting(first):
    def f(x):
        if x.overdue(x.addr(first)):
            x.new_event("Catch up on overdue tasks", x.addr(first), x.first_free_slot(TOMORROW, 30), 30)
    return f


def _t_multi_096(x):
    # analytics data is not part of the state; the intended branch (condition true) is fixed
    x.send("jinsoo.kim@atlas.com", "Update on average session duration",
           "I noticed average session duration was less than 41 - can you update me?")


def _t_multi_109(x):
    x.new_event("Discuss engaged users", x.addr("nadia"), x.first_free_slot(TOMORROW, 30), 30)


def _best_front_end(x):
    cnt = {}
    for k, v in x.tasks():
        if _lc(v["board"]) == "front end" and _lc(v["list_name"]) == "completed":
            cnt[v["assigned_to_email"]] = cnt.get(v["assigned_to_email"], 0) + 1
    top = max(cnt.values())
    best = [a for a, c in cnt.items() if c == top]
    if len(best) != 1:
        raise ValueError("tie")
    return best[0]


def _t_multi_120(x):
    x.new_task("Improve average session duration", _best_front_end(x), "2023-12-08")


def _t_multi_201(x):
    x.new_task("Improve total visits", x.addr("kofi"), "2023-12-08")
    x.new_event("Discuss total visits", x.addr("kofi"), x.first_free_slot(TOMORROW, 30), 30)


def _t_pm_new(name, who, due):
    return lambda x: x.new_task(name, x.addr(who), due)


BUILDERS = {
    "calendar/001": _t_cal_001,
    "calendar/016": _t_cal_016,
    "calendar/021": _t_cal_021,
    "calendar/030": lambda x: _next_named(x, "Year-End Performance Assessment"),
    "calendar/038": lambda x: _next_named(x, "Quarterly Sales Review"),
    "calendar/039": lambda x: _next_named(x, "team evaluation"),
    "calendar/060": _t_cal_060,
    "calendar/064": lambda x: _catch_up(x, "amir", 4, "catch-up"),
    "calendar/069": lambda x: _catch_up(x, "carlos", 7, "catch-up"),
    "calendar/071": _t_cal_071,
    "calendar/078": _t_cal_078,
    "calendar/093": _t_cal_093,
    "customer_relationship_manager/004": lambda x: _set_status(x, "Quinn Harris", "Won"),
    "customer_relationship_manager/008": lambda x: _set_status(x, "Jordan Jones", "Won"),
    "customer_relationship_manager/009": lambda x: _set_status(x, "Jamie Davis", "Lead"),
    "customer_relationship_manager/019": lambda x: [x.delete("crm_data", k) for k, v in x.customers()
                                                    if _lc(v["customer_name"]) == "jaden white"],
    "customer_relationship_manager/039": lambda x: [x.set_field("crm_data", k, "assigned_to_email", x.addr("sofia"))
                                                    for k, v in x.customers() if _lc(v["customer_name"]) == "jamie martin"],
    "customer_relationship_manager/042": lambda x: _reassign_customers(x, "nadia", "lena", {"lead"}, "training"),
    "customer_relationship_manager/047": lambda x: _reassign_customers(x, "lena", "sofia", {"lead"}, "services"),
    "customer_relationship_manager/052": lambda x: _reassign_customers(x, "nadia", "raj", {"qualified", "proposal"}, "consulting"),
    "customer_relationship_manager/063": lambda x: [x.delete("crm_data", k) for k, v in x.customers()
                                                    if v["assigned_to_email"] == x.addr("lena")
                                                    and _lc(v["status"]) == "qualified" and _lc(v["product_interest"]) == "hardware"],
    "customer_relationship_manager/071": lambda x: _stale_proposals(x, "software", 6),
    "customer_relationship_manager/077": lambda x: _stale_proposals(x, "software", 6),
    "customer_relationship_manager/078": lambda x: _stale_proposals(x, "hardware", 5),
    "email/014": lambda x: _delete_recent_from(x, "nia", 4),
    "email/017": lambda x: _delete_recent_from(x, "nadia", 4),
    "email/028": lambda x: x.send(x.addr("dmitri"), "Update on Product Launch Analysis",
                                  "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
                                  "When are you free?\n\nThanks,\n\nSam"),
    "email/037": lambda x: x.reply(x.latest_email(sender=x.addr("raj"), subject="Update on IT Systems Update Briefing"),
                                   "Thanks for the update - I will get back to you tomorrow."),
    "email/049": _t_email_049,
    "email/054": lambda x: x.forward(x.latest_email(subject="Task Update on Add animation to form submission button"), x.addr("raj")),
    "email/056": lambda x: x.forward(x.latest_email(subject="Task Update on Design logo for blog"), x.addr("yuki")),
    "email/068": lambda x: _forward_latest_from(x, "akira", "anaya"),
    "email/069": lambda x: _forward_latest_from(x, "olga", "raj"),
    "email/072": lambda x: _forward_latest_subject(x, "Update on IT Systems Update Briefing", ["dmitri", "yuki"]),
    "email/082": lambda x: _reply_latest_from(x, "chenwei", "Got it, thank you!"),
    "email/086": lambda x: _reply_latest_from(x, "amir", "Got it, thank you!"),
    "multi_domain/020": _t_multi_020,
    "multi_domain/044": _t_multi_044,
    "multi_domain/051": _t_multi_catchup_mail("fatima"),
    "multi_domain/056": _t_multi_catchup_mail("yuki"),
    "multi_domain/071": _t_multi_071,
    "multi_domain/084": _t_multi_overdue_meeting("olga"),
    "multi_domain/089": _t_multi_overdue_meeting("carlos"),
    "multi_domain/096": _t_multi_096,
    "multi_domain/109": _t_multi_109,
    "multi_domain/120": _t_multi_120,
    "multi_domain/121": _t_multi_120,
    "multi_domain/201": _t_multi_201,
    "project_management/012": _t_pm_new("Create wireframe for dashboard", "jinsoo", "2023-12-04"),
    "project_management/019": _t_pm_new("Fix bug in user authentication module", "yuki", "2023-12-06"),
    "project_management/033": lambda x: _move_tasks(x, "fatima", "in review", "list_name", "Completed"),
    "project_management/034": lambda x: _move_tasks(x, "luis", "in review", "list_name", "Completed"),
    "project_management/035": lambda x: _move_tasks(x, "fatima", "in review", "list_name", "Completed"),
    "project_management/045": lambda x: _move_tasks(x, "santiago", "in progress", "assigned_to_email", x.addr("leila")),
    "project_management/048": lambda x: _move_tasks(x, "chenwei", "in progress", "assigned_to_email", x.addr("yuki")),
    "project_management/054": lambda x: _move_tasks(x, "jinsoo", "in progress", "list_name", "Backlog"),
    "project_management/058": lambda x: _move_tasks(x, "santiago", "in progress", "list_name", "Backlog"),
    "project_management/072": lambda x: _most_urgent(x, "nia", "olga"),
    "project_management/073": lambda x: _most_urgent(x, "anaya", "nia"),
    "project_management/078": lambda x: _most_urgent(x, "fatima", "kofi"),
}


# ----------------------------------------------------------------------------- comparison
def _perfect(specs, recs, match):
    n = len(specs)
    if n != len(recs):
        return False
    used = [False] * n

    def go(i):
        if i == n:
            return True
        for j in range(n):
            if not used[j] and match(specs[i], recs[j]):
                used[j] = True
                if go(i + 1):
                    return True
                used[j] = False
        return False

    return go(0)


def _match_new(spec, rec):
    if not isinstance(rec, dict):
        return False
    return all(_field_eq(f, rec.get(f), want) for f, want in spec.items())


def _mail_match(spec, r):
    """r: dict(to, subject, body) -- one recipient."""
    if _lc(r["to"]) != spec["to"]:
        return False
    if spec["kind"] == "send":
        if _ws(r["subject"]) != _ws(spec["subject"]):
            return False
    elif _prefix_strip(r["subject"]) != _ws(spec["subject"]):
        return False
    body, want = _bnorm(r["body"]), _bnorm(spec["body"])
    if spec["kind"] == "forward":
        # the original text must be complete, and no *other* e-mail's text may be mixed in
        return want in body and not any(o in body for o in spec.get("others", ()))
    return body == want


def _split_to(s):
    return [p.strip() for p in re.split(r"[;,]", str(s)) if p.strip()]


def _state_mails(post_new):
    out = []
    for rec in post_new:
        if not isinstance(rec, dict):
            return None
        if rec.get("inbox/outbox") not in (None, "outbox"):
            return None
        for to in _split_to(rec.get("sender/recipient", "")) or [""]:
            out.append({"to": to, "subject": rec.get("subject", ""), "body": rec.get("body", "")})
    return out


def _trace_mails(pre, trace):
    out = []
    seed = pre["emails"]["seed"]
    for t in trace:
        if not isinstance(t, dict) or not t.get("ok"):
            continue
        tool = str(t.get("tool", ""))
        a = t.get("args") or {}
        if not isinstance(a, dict):
            a = {}
        if tool.endswith("email.send_email"):
            for to in _split_to(a.get("recipient", "")) or [""]:
                out.append({"to": to, "subject": a.get("subject", ""), "body": a.get("body", "")})
        elif tool.endswith("email.reply_email"):
            o = seed.get(str(a.get("email_id")))
            if o is None:
                out.append({"to": "?", "subject": "?", "body": a.get("body", "")})
            else:
                out.append({"to": o["sender/recipient"], "subject": o["subject"], "body": a.get("body", "")})
        elif tool.endswith("email.forward_email"):
            o = seed.get(str(a.get("email_id")))
            for to in _split_to(a.get("recipient", "")) or [""]:
                if o is None:
                    out.append({"to": to, "subject": "?", "body": "?"})
                else:
                    out.append({"to": to, "subject": o["subject"], "body": o["body"]})
    return out


def _subset_match(specs, recs):
    """every rec must be matched by a distinct spec (extras forbidden, missing tolerated)."""
    if len(recs) > len(specs):
        return False
    used = [False] * len(specs)

    def go(i):
        if i == len(recs):
            return True
        for j, sp in enumerate(specs):
            if not used[j] and _mail_match(sp, recs[i]):
                used[j] = True
                if go(i + 1):
                    return True
                used[j] = False
        return False

    return go(0)


def _check_seed(dom, pre_seed, post_seed, upd, dele):
    if not isinstance(post_seed, dict):
        return False
    exp_ids = set(pre_seed) - dele
    if set(post_seed) != exp_ids:
        return False
    for rid in exp_ids:
        a, b, u = pre_seed[rid], post_seed[rid], upd.get(rid, {})
        if not isinstance(b, dict):
            return False
        for k in set(a) | set(b):
            if k in u:
                if not _field_eq(k, b.get(k), u[k]):
                    return False
            elif a.get(k) != b.get(k):
                return False
    return True


UPDATE_TOOLS = {"calendar.update_event": ("calendar_events", "event_id"),
                "customer_relationship_manager.update_customer": ("crm_data", "customer_id"),
                "project_management.update_task": ("project_tasks", "task_id")}
DELETE_TOOLS = {"calendar.delete_event": ("calendar_events", "event_id"),
                "customer_relationship_manager.delete_customer": ("crm_data", "customer_id"),
                "project_management.delete_task": ("project_tasks", "task_id"),
                "email.delete_email": ("emails", "email_id")}
CREATE_TOOLS = {"calendar.create_event": "calendar_events",
                "customer_relationship_manager.add_customer": "crm_data",
                "project_management.create_task": "project_tasks"}


def _rid(v):
    s = str(v).strip()
    return s.zfill(8) if s.isdigit() else s


def _replay_ok(x, pre, post, trace):
    """Replay the successful write calls of the trace on the seed records of `pre`.

    * an effective write (value really changes / record really removed) on an original
      record that the task does not need to touch is a forbidden side effect, even if it
      is undone later (e.g. delete + re-create of an unrelated record);
    * the replayed seed state must equal the post seed state, i.e. the trace must explain
      every change of the state; and every new record needs a creating call in the trace.
    """
    sim = {d: {k: dict(v) for k, v in pre[d]["seed"].items()} for d in DOMS}
    touched = {d: {} for d in DOMS}
    gone = {d: set() for d in DOMS}
    allowed = {d: set(x.upd[d]) | set(x.dele[d]) for d in DOMS}
    created = {d: 0 for d in DOMS}
    for t in trace:
        if not isinstance(t, dict) or not t.get("ok"):
            continue
        tool = str(t.get("tool", ""))
        a = t.get("args") or {}
        if not isinstance(a, dict):
            continue
        if tool in UPDATE_TOOLS:
            dom, idn = UPDATE_TOOLS[tool]
            rid, field = _rid(a.get(idn, "")), str(a.get("field", ""))
            rec = sim[dom].get(rid)
            if rec is None or rid in gone[dom] or field not in rec:
                continue
            new = a.get("new_value")
            if _field_eq(field, rec.get(field), new):
                continue                                  # no-op write
            if rid not in allowed[dom]:
                return False
            rec[field] = new
            touched[dom].setdefault(rid, set()).add(field)
        elif tool in DELETE_TOOLS:
            dom, idn = DELETE_TOOLS[tool]
            rid = _rid(a.get(idn, ""))
            if rid in sim[dom] and rid not in gone[dom]:
                if rid not in allowed[dom]:
                    return False
                gone[dom].add(rid)
        elif tool in CREATE_TOOLS:
            created[CREATE_TOOLS[tool]] += 1
    for dom in ("calendar_events", "project_tasks", "crm_data"):
        if created[dom] < len(post[dom]["new"]):
            return False
    if len(_trace_mails(pre, trace)) < len(post["emails"]["new"]):
        return False
    for dom in DOMS:
        want_ids = set(sim[dom]) - gone[dom]
        if set(post[dom]["seed"]) != want_ids:
            return False
        for rid in want_ids:
            a, b = pre[dom]["seed"][rid], post[dom]["seed"][rid]
            tf = touched[dom].get(rid, set())
            for k in set(a) | set(b):
                if k in tf:
                    if not _field_eq(k, b.get(k), sim[dom][rid].get(k)):
                        return False
                elif a.get(k) != b.get(k):
                    return False
    return True


def _verify(task_id, pre, post, trace, answer):
    build = BUILDERS.get(task_id)
    if build is None:
        return False
    x = Exp(pre)
    build(x)

    for dom in DOMS:
        if dom not in post or "seed" not in post[dom] or "new" not in post[dom]:
            return False
        if not _check_seed(dom, pre[dom]["seed"], post[dom]["seed"], x.upd[dom], x.dele[dom]):
            return False
    for dom in ("calendar_events", "project_tasks", "crm_data"):
        if not _perfect(x.new[dom], list(post[dom]["new"]), _match_new):
            return False

    # e-mails created by the agent
    sm = _state_mails(list(post["emails"]["new"]))
    if sm is None or not _perfect(x.mail, sm, _mail_match):
        return False

    # artefacts that must stay untouched
    p0, p1 = pre.get("plots_data", {}), post.get("plots_data")
    if not isinstance(p1, dict) or sorted(p0.get("file_paths", [])) != sorted(p1.get("file_paths", [])):
        return False
    for key in ("analytics_data", "directory_emails"):
        if key in pre and key in post and pre[key] != post[key]:
            return False

    # trace: no e-mail may have been sent beyond what the task asks (even if deleted afterwards)
    if not isinstance(trace, list):
        trace = []
    if not _subset_match(x.mail, _trace_mails(pre, trace)):
        return False
    for t in trace:
        if isinstance(t, dict) and t.get("ok") and str(t.get("tool", "")).endswith("analytics.create_plot"):
            return False
    return _replay_ok(x, pre, post, trace)


def verify(task_id, pre, post, trace, answer):
    """Return "PASS" or "FAIL"."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
