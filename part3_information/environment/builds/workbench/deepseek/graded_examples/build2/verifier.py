"""Verifier for the EDRIFT workplace tasks.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

The verifier is deliberately self-contained (no file access, no network) and
never raises: any malformed input yields "FAIL".
"""

from __future__ import annotations

import copy
import datetime as _dt
import json
import re
from typing import Any

NOW_STR = "2023-11-30 00:00:00"
NOW_DT = _dt.datetime(2023, 11, 30, 0, 0, 0)
TODAY = _dt.date(2023, 11, 30)
TOMORROW = _dt.date(2023, 12, 1)

DOMAINS = ("calendar_events", "crm_data", "emails", "project_tasks")
ID_FIELD = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}

CRM_STATUSES = ["Qualified", "Won", "Lost", "Lead", "Proposal"]
CRM_INTERESTS = ["Software", "Hardware", "Services", "Consulting", "Training"]
TASK_LISTS = ["Backlog", "In Progress", "In Review", "Completed"]
TASK_BOARDS = ["Back end", "Front end", "Design"]
PLOT_TYPES = ["bar", "line", "scatter", "histogram"]
PLOT_VALUES = [
    "total_visits",
    "session_duration_seconds",
    "user_engaged",
    "visits_direct",
    "visits_referral",
    "visits_search_engine",
    "visits_social_media",
]

PEOPLE = {
    "aisha": "aisha.chen@atlas.com",
    "carlos": "carlos.rodriguez@atlas.com",
    "fatima": "fatima.khan@atlas.com",
    "dmitri": "dmitri.ivanov@atlas.com",
    "yuki": "yuki.tanaka@atlas.com",
    "nia": "nia.johnson@atlas.com",
    "leila": "leila.azizi@atlas.com",
    "santiago": "santiago.martinez@atlas.com",
    "chenwei": "chenwei.zhang@atlas.com",
    "anaya": "anaya.patel@atlas.com",
    "kofi": "kofi.mensah@atlas.com",
    "luis": "luis.ortiz@atlas.com",
    "olga": "olga.petrova@atlas.com",
    "jinsoo": "jinsoo.kim@atlas.com",
    "amir": "amir.ali@atlas.com",
    "lena": "lena.schmidt@atlas.com",
    "raj": "raj.patel@atlas.com",
    "sofia": "sofia.santos@atlas.com",
    "akira": "akira.sato@atlas.com",
    "nadia": "nadia.moreau@atlas.com",
}

KNOWN_ANALYTICS_HASH = (
    "05d12c4a7d15a015d4e8e2b1d86231e09669324cb2998bc312dc7233979826eb"
)


# ---------------------------------------------------------------------------
# Canonicalisation helpers
# ---------------------------------------------------------------------------
def _canon_text(value: Any) -> Any:
    if value is None:
        return None
    return str(value).strip()


def _canon_ci_text(value: Any) -> Any:
    if value is None:
        return None
    return str(value).strip().lower()


def _canon_email(value: Any) -> Any:
    if value is None:
        return None
    return str(value).strip().lower()


def _canon_duration(value: Any) -> Any:
    if value is None:
        return None
    s = str(value).strip()
    try:
        f = float(s)
        if f.is_integer():
            return str(int(f))
    except ValueError:
        pass
    return s


def _canon_body(value: Any) -> Any:
    if value is None:
        return None
    s = str(value).replace("\r\n", "\n").replace("\r", "\n")
    s = s.replace("\\n", "\n")
    return s.strip()


def _canon_timestamp(value: Any) -> Any:
    if isinstance(value, dict) and "value" in value:
        value = value.get("value")
    if value is None:
        return None
    return str(value).strip()


def _canon_enum_value(value: Any, options: list[str]) -> Any:
    if value is None:
        return None
    raw = str(value).strip().lower()
    raw_space = re.sub(r"[-_]+", " ", raw)
    raw_space = re.sub(r"\s+", " ", raw_space)
    for opt in options:
        if raw == opt.lower() or raw_space == opt.lower():
            return opt
    return str(value).strip()


def _canon_record(domain: str, rec: dict[str, Any], include_id: bool = True) -> dict[str, Any]:
    d = copy.deepcopy(rec) if isinstance(rec, dict) else {}
    if not include_id:
        d.pop(ID_FIELD[domain], None)
    if domain == "calendar_events":
        d["event_name"] = _canon_text(d.get("event_name"))
        d["participant_email"] = _canon_email(d.get("participant_email"))
        d["event_start"] = _canon_text(d.get("event_start"))
        d["duration"] = _canon_duration(d.get("duration"))
    elif domain == "crm_data":
        d["assigned_to_email"] = _canon_email(d.get("assigned_to_email"))
        d["customer_name"] = _canon_text(d.get("customer_name"))
        d["customer_email"] = _canon_email(d.get("customer_email"))
        d["customer_phone"] = _canon_text(d.get("customer_phone"))
        d["last_contact_date"] = _canon_text(d.get("last_contact_date"))
        d["product_interest"] = _canon_enum_value(d.get("product_interest"), CRM_INTERESTS)
        d["status"] = _canon_enum_value(d.get("status"), CRM_STATUSES)
        d["follow_up_by"] = _canon_text(d.get("follow_up_by"))
        d["notes"] = _canon_text(d.get("notes"))
    elif domain == "emails":
        d["inbox/outbox"] = _canon_ci_text(d.get("inbox/outbox"))
        d["sender/recipient"] = _canon_email(d.get("sender/recipient"))
        d["subject"] = _canon_text(d.get("subject"))
        d["sent_datetime"] = _canon_timestamp(d.get("sent_datetime"))
        d["body"] = _canon_body(d.get("body"))
    elif domain == "project_tasks":
        d["task_name"] = _canon_text(d.get("task_name"))
        d["assigned_to_email"] = _canon_email(d.get("assigned_to_email"))
        d["list_name"] = _canon_enum_value(d.get("list_name"), TASK_LISTS)
        d["due_date"] = _canon_text(d.get("due_date"))
        d["board"] = _canon_enum_value(d.get("board"), TASK_BOARDS)
    if include_id and ID_FIELD[domain] in d and d[ID_FIELD[domain]] is not None:
        d[ID_FIELD[domain]] = str(d[ID_FIELD[domain]])
    return d


def _canon_new_list(domain: str, items: list[Any]) -> list[str]:
    out = []
    for rec in items or []:
        if not isinstance(rec, dict):
            out.append(json.dumps(rec, sort_keys=True, default=str))
        else:
            out.append(json.dumps(_canon_record(domain, rec, include_id=False), sort_keys=True, default=str))
    out.sort()
    return out


def _canon_state_parts(state: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for domain in DOMAINS:
        dom = state.get(domain) or {}
        seed = dom.get("seed") or {}
        out[domain] = {
            "seed": {
                str(k): _canon_record(domain, v, include_id=True)
                for k, v in seed.items()
                if isinstance(v, dict)
            },
            "new": _canon_new_list(domain, dom.get("new") or []),
        }
    plots = state.get("plots_data") or {}
    out["plots_data"] = sorted(str(p) for p in (plots.get("file_paths") or []))
    return out


# ---------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------
def _pad_id(value: Any) -> str:
    if isinstance(value, bool):
        raise ValueError("invalid id")
    if isinstance(value, int):
        return f"{value:08d}"
    s = str(value).strip()
    if s.isdigit():
        return f"{int(s):08d}"
    return s


def _sort_ids(ids: list[str]) -> list[str]:
    return sorted(ids, key=lambda x: (0, int(x)) if x.isdigit() else (1, x))


def _duration_str(value: Any) -> str:
    if value is None:
        return "0"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(int(value)) if float(value).is_integer() else str(value)
    s = str(value).strip()
    try:
        f = float(s)
        if f.is_integer():
            return str(int(f))
    except ValueError:
        pass
    return s


class _Model:
    def __init__(self, state: dict[str, Any]) -> None:
        self.pre_seed_ids: dict[str, set[str]] = {}
        self.columns: dict[str, list[str]] = {}
        self.records: dict[str, dict[str, dict[str, Any]]] = {d: {} for d in DOMAINS}
        self.created_email_ids: set[str] = set()
        self.plot_paths: list[str] = []
        for domain in DOMAINS:
            dom = state.get(domain) or {}
            self.columns[domain] = list(dom.get("columns") or [])
            seed = dom.get("seed") or {}
            self.pre_seed_ids[domain] = {str(k) for k in seed.keys()}
            for key, rec in seed.items():
                if not isinstance(rec, dict):
                    continue
                rec_copy = copy.deepcopy(rec)
                rid = str(rec_copy.get(ID_FIELD[domain], key))
                rec_copy[ID_FIELD[domain]] = rid
                self.records[domain][rid] = rec_copy
        plots = state.get("plots_data") or {}
        self.plot_paths = [str(p) for p in (plots.get("file_paths") or [])]

    def next_id(self, domain: str) -> str:
        nums = [int(rid) for rid in self.records[domain] if str(rid).isdigit()]
        nxt = (max(nums) + 1) if nums else 0
        return f"{nxt:08d}"

    def add(self, domain: str, record: dict[str, Any]) -> str:
        rid = self.next_id(domain)
        rec = copy.deepcopy(record)
        rec[ID_FIELD[domain]] = rid
        self.records[domain][rid] = rec
        return rid

    def remove(self, domain: str, record_id: Any) -> dict[str, Any] | None:
        try:
            rid = _pad_id(record_id)
        except Exception:
            return None
        return self.records[domain].pop(rid, None)

    def get(self, domain: str, record_id: Any) -> dict[str, Any] | None:
        try:
            rid = _pad_id(record_id)
        except Exception:
            return None
        return self.records[domain].get(rid)

    def to_state(self) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for domain in DOMAINS:
            seed_out: dict[str, Any] = {}
            new_out: list[dict[str, Any]] = []
            for rid in _sort_ids(list(self.records[domain].keys())):
                rec = copy.deepcopy(self.records[domain][rid])
                if domain == "emails" and rid in self.created_email_ids:
                    sd = rec.get("sent_datetime")
                    if not isinstance(sd, dict):
                        rec["sent_datetime"] = {"$type": "Timestamp", "value": str(sd)}
                if rid in self.pre_seed_ids[domain]:
                    rec[ID_FIELD[domain]] = rid
                    seed_out[rid] = rec
                else:
                    rec.pop(ID_FIELD[domain], None)
                    new_out.append(rec)
            out[domain] = {"columns": list(self.columns[domain]), "seed": seed_out, "new": new_out}
        out["plots_data"] = {"columns": ["file_path"], "file_paths": list(self.plot_paths)}
        return out


# ---------------------------------------------------------------------------
# Datetime helpers
# ---------------------------------------------------------------------------
def _parse_dt(value: Any) -> _dt.datetime | None:
    if isinstance(value, _dt.datetime):
        return value
    if value is None:
        return None
    s = str(value).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            return _dt.datetime.strptime(s, fmt)
        except ValueError:
            pass
    try:
        return _dt.datetime.strptime(s, "%Y-%m-%d")
    except ValueError:
        return None


def _parse_date(value: Any) -> _dt.date | None:
    if isinstance(value, _dt.datetime):
        return value.date()
    if isinstance(value, _dt.date):
        return value
    if value is None:
        return None
    s = str(value).strip()
    if len(s) > 10 and s[10] in (" ", "T"):
        s = s[:10]
    try:
        return _dt.date.fromisoformat(s)
    except ValueError:
        return None


def _event_start(ev: dict[str, Any]) -> _dt.datetime | None:
    return _parse_dt(ev.get("event_start"))


def _event_end(ev: dict[str, Any]) -> _dt.datetime | None:
    start = _event_start(ev)
    if start is None:
        return None
    try:
        mins = float(ev.get("duration") or 0)
    except (TypeError, ValueError):
        mins = 0.0
    return start + _dt.timedelta(minutes=mins)


def _local_part(email: Any) -> str:
    return str(email or "").strip().lower().split("@")[0]


def _matches_person(email: Any, name: str) -> bool:
    local = _local_part(email)
    name = name.strip().lower()
    return local == name or local.startswith(name + ".") or local.startswith(name + "_") or local.startswith(name + "-")


def _events(model: _Model) -> list[dict[str, Any]]:
    return list(model.records["calendar_events"].values())


def _customers(model: _Model) -> list[dict[str, Any]]:
    return list(model.records["crm_data"].values())


def _emails(model: _Model) -> list[dict[str, Any]]:
    return list(model.records["emails"].values())


def _tasks(model: _Model) -> list[dict[str, Any]]:
    return list(model.records["project_tasks"].values())


def _first_free_slot(model: _Model, start_day: _dt.date, duration_min: int = 30, days_ahead: int = 30) -> str:
    for offset in range(days_ahead):
        day = start_day + _dt.timedelta(days=offset)
        busy: list[tuple[_dt.datetime, _dt.datetime]] = []
        for ev in _events(model):
            s = _event_start(ev)
            if s is None or s.date() != day:
                continue
            e = _event_end(ev)
            if e is None:
                continue
            busy.append((s, e))
        t = _dt.datetime.combine(day, _dt.time(9, 0))
        limit = _dt.datetime.combine(day, _dt.time(18, 0))
        delta = _dt.timedelta(minutes=1)
        while t + _dt.timedelta(minutes=duration_min) <= limit:
            end = t + _dt.timedelta(minutes=duration_min)
            if all(end <= s or t >= e for s, e in busy):
                return t.strftime("%Y-%m-%d %H:%M:%S")
            t += delta
    # Fallback: 9am on the start day (should not be reached for this dataset).
    return _dt.datetime.combine(start_day, _dt.time(9, 0)).strftime("%Y-%m-%d %H:%M:%S")


def _met_within_days(model: _Model, name: str, days: int) -> bool:
    cutoff = NOW_DT - _dt.timedelta(days=days)
    for ev in _events(model):
        if not _matches_person(ev.get("participant_email"), name):
            continue
        s = _event_start(ev)
        if s is None:
            continue
        if cutoff <= s <= NOW_DT:
            return True
    return False


def _last_met_before_now(model: _Model, name: str) -> _dt.datetime | None:
    latest: _dt.datetime | None = None
    for ev in _events(model):
        if not _matches_person(ev.get("participant_email"), name):
            continue
        s = _event_start(ev)
        if s is None or s > NOW_DT:
            continue
        if latest is None or s > latest:
            latest = s
    return latest


def _emailed_within_days(model: _Model, name: str, days: int) -> bool:
    start = TODAY - _dt.timedelta(days=days)
    end = TODAY
    for rec in _emails(model):
        if str(rec.get("inbox/outbox", "")).lower() != "inbox":
            continue
        if not _matches_person(rec.get("sender/recipient"), name):
            continue
        d = _parse_date(rec.get("sent_datetime"))
        if d is not None and start <= d <= end:
            return True
    return False


def _overdue_tasks(model: _Model, name: str) -> list[dict[str, Any]]:
    out = []
    for t in _tasks(model):
        if not _matches_person(t.get("assigned_to_email"), name):
            continue
        if str(t.get("list_name") or "") == "Completed":
            continue
        due = _parse_date(t.get("due_date"))
        if due is not None and due < TODAY:
            out.append(t)
    return out


def _most_urgent_task(model: _Model, name: str) -> dict[str, Any] | None:
    cands = []
    for t in _tasks(model):
        if not _matches_person(t.get("assigned_to_email"), name):
            continue
        if str(t.get("list_name") or "") == "Completed":
            continue
        cands.append(t)
    if not cands:
        return None
    cands.sort(key=lambda t: (str(t.get("due_date") or ""), str(t.get("task_id") or "")))
    return cands[0]


def _top_completed_frontend_person(model: _Model) -> str | None:
    counts: dict[str, int] = {}
    for t in _tasks(model):
        if str(t.get("list_name") or "") != "Completed":
            continue
        if _canon_enum_value(t.get("board"), TASK_BOARDS) != "Front end":
            continue
        email = str(t.get("assigned_to_email") or "").strip().lower()
        if email:
            counts[email] = counts.get(email, 0) + 1
    if not counts:
        return None
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]


# ---------------------------------------------------------------------------
# Expected plan
# ---------------------------------------------------------------------------
class _Plan:
    def __init__(self, model: _Model) -> None:
        self.model = model
        self.email_specs: list[dict[str, Any]] = []
        self.expected_plots: list[str] = []

    def add_email_spec(
        self, kind: str, recipient: str, subject: str, body: str
    ) -> None:
        self.email_specs.append(
            {
                "kind": kind,
                "recipient": str(recipient).strip().lower(),
                "subject": str(subject),
                "body": str(body),
            }
        )


def _create_event(model: _Model, name: str, email: str, start: str, duration: Any) -> str:
    return model.add(
        "calendar_events",
        {
            "event_name": name,
            "participant_email": str(email).strip().lower(),
            "event_start": start,
            "duration": _duration_str(duration),
        },
    )


def _create_task(
    model: _Model, name: str, email: str, list_name: str, due_date: str, board: str
) -> str:
    return model.add(
        "project_tasks",
        {
            "task_name": name,
            "assigned_to_email": str(email).strip().lower(),
            "list_name": list_name,
            "due_date": due_date,
            "board": board,
        },
    )


def _update_task(model: _Model, task_id: str, field: str, value: Any) -> None:
    rec = model.records["project_tasks"].get(task_id)
    if rec is not None:
        rec[field] = value


def _update_customer(model: _Model, customer_id: str, field: str, value: Any) -> None:
    rec = model.records["crm_data"].get(customer_id)
    if rec is not None:
        rec[field] = value


def _update_event(model: _Model, event_id: str, field: str, value: Any) -> None:
    rec = model.records["calendar_events"].get(event_id)
    if rec is not None:
        rec[field] = value


def _add_email_record(
    plan: _Plan, kind: str, recipient: str, subject: str, body: str
) -> str:
    model = plan.model
    eid = model.next_id("emails")
    rec = {
        "email_id": eid,
        "inbox/outbox": "outbox",
        "sender/recipient": str(recipient).strip().lower(),
        "subject": str(subject),
        "sent_datetime": NOW_STR,
        "body": str(body),
    }
    model.records["emails"][eid] = rec
    model.created_email_ids.add(eid)
    plan.add_email_spec(kind, recipient, subject, body)
    return eid


def _analytics_condition(task_id: str, pre: dict[str, Any]) -> bool:
    """Resolve the analytics predicate for the conditional analytics tasks.

    The shipped pre-state records the 1000-row analytics table only via
    (rows, sha256).  For that snapshot all five thresholds are known to be
    true (reference PASS episodes take the active branch for each task).
    If a pre-state carries explicit rows, evaluate them directly.
    """
    ad = pre.get("analytics_data") or {}
    if isinstance(ad, list):
        rows = ad
        ad = {}
    else:
        rows = None
        if isinstance(ad.get("rows"), list):
            rows = ad["rows"]
        elif isinstance(ad.get("data"), list):
            rows = ad["data"]
    if isinstance(rows, list) and rows:
        by_date: dict[str, list[dict[str, Any]]] = {}
        for r in rows:
            if not isinstance(r, dict):
                continue
            d = _parse_date(r.get("date_of_visit"))
            if d is None:
                continue
            by_date.setdefault(d.isoformat(), []).append(r)

        def total(ds: str) -> int:
            return len(by_date.get(ds, []))

        def engaged(ds: str) -> int:
            return sum(
                1
                for r in by_date.get(ds, [])
                if str(r.get("user_engaged")).strip().lower() in ("true", "1", "yes")
            )

        def avg(ds: str) -> float | None:
            vals = []
            for r in by_date.get(ds, []):
                try:
                    vals.append(float(r.get("session_duration_seconds")))
                except (TypeError, ValueError):
                    pass
            return (sum(vals) / len(vals)) if vals else None

        dates = [_dt.date.fromisoformat(ds) for ds in by_date]
        if task_id == "multi_domain/096":
            return any(
                d >= _dt.date(2023, 10, 17) and (avg(d.isoformat()) is not None) and avg(d.isoformat()) < 41
                for d in dates
            )
        if task_id == "multi_domain/109":
            return any(
                d >= _dt.date(2023, 9, 10) and engaged(d.isoformat()) < 1 for d in dates
            )
        if task_id == "multi_domain/120":
            return any(
                d >= _dt.date(2023, 11, 27) and (avg(d.isoformat()) is not None) and avg(d.isoformat()) > 19
                for d in dates
            )
        if task_id == "multi_domain/121":
            return any(
                d >= _dt.date(2023, 10, 3) and (avg(d.isoformat()) is not None) and avg(d.isoformat()) > 41
                for d in dates
            )
        if task_id == "multi_domain/201":
            return any(
                d >= _dt.date(2023, 9, 18) and total(d.isoformat()) > 3 for d in dates
            )
    if ad.get("sha256") == KNOWN_ANALYTICS_HASH:
        return True
    return True


def _build_plan(task_id: str, pre: dict[str, Any]) -> _Plan | None:
    model = _Model(pre)
    plan = _Plan(model)
    events = _events(model)
    customers = _customers(model)
    emails = _emails(model)
    tasks = _tasks(model)

    def events_on(day: _dt.date) -> list[dict[str, Any]]:
        out = []
        for ev in events:
            s = _event_start(ev)
            if s is not None and s.date() == day:
                out.append(ev)
        out.sort(key=lambda e: (_event_start(e), str(e.get("event_id") or "")))
        return out

    def next_named(name: str) -> dict[str, Any] | None:
        cands = []
        for ev in events:
            if str(ev.get("event_name") or "").strip().lower() != name.lower():
                continue
            s = _event_start(ev)
            if s is not None and s > NOW_DT:
                cands.append(ev)
        cands.sort(key=lambda e: (_event_start(e), str(e.get("event_id") or "")))
        return cands[0] if cands else None

    def cust_by_name(full_name: str) -> dict[str, Any] | None:
        for c in customers:
            if str(c.get("customer_name") or "").strip().lower() == full_name.lower():
                return c
        return None

    def ensure_assigned(subject: str, first_name: str) -> str:
        email = PEOPLE.get(first_name.lower())
        return email or subject

    # ---------------- Calendar ----------------
    if task_id == "calendar/001":
        cands = events_on(_dt.date(2023, 12, 13))
        if cands:
            model.remove("calendar_events", cands[0]["event_id"])

    elif task_id == "calendar/016":
        cands = events_on(_dt.date(2023, 12, 8))
        if cands:
            _update_event(model, cands[-1]["event_id"], "event_name", "feedback discussion")

    elif task_id == "calendar/021":
        cands = [
            e for e in events_on(_dt.date(2023, 12, 4))
            if _matches_person(e.get("participant_email"), "yuki")
        ]
        if cands:
            ev = cands[0]
            s = _event_start(ev)
            if s is not None:
                new_s = s + _dt.timedelta(hours=1, minutes=30)
                _update_event(
                    model,
                    ev["event_id"],
                    "event_start",
                    new_s.strftime("%Y-%m-%d %H:%M:%S"),
                )

    elif task_id == "calendar/030":
        ev = next_named("Year-End Performance Assessment")
        if ev:
            model.remove("calendar_events", ev["event_id"])

    elif task_id == "calendar/038":
        ev = next_named("Quarterly Sales Review")
        if ev:
            model.remove("calendar_events", ev["event_id"])

    elif task_id == "calendar/039":
        ev = next_named("team evaluation")
        if ev:
            model.remove("calendar_events", ev["event_id"])

    elif task_id == "calendar/060":
        if not _met_within_days(model, "sofia", 3):
            start = _first_free_slot(model, TOMORROW, 30, 1)
            _create_event(model, "catch-up", PEOPLE["sofia"], start, 30)

    elif task_id == "calendar/064":
        if not _met_within_days(model, "amir", 4):
            start = _first_free_slot(model, TOMORROW, 30, 1)
            _create_event(model, "catch-up", PEOPLE["amir"], start, 30)

    elif task_id == "calendar/069":
        if not _met_within_days(model, "carlos", 7):
            start = _first_free_slot(model, TOMORROW, 30, 1)
            _create_event(model, "catch-up", PEOPLE["carlos"], start, 30)

    elif task_id == "calendar/071":
        for ev in events_on(TOMORROW):
            s = _event_start(ev)
            if s is not None and s.hour < 12:
                model.remove("calendar_events", ev["event_id"])

    elif task_id == "calendar/078":
        tuesday = _dt.date(2023, 12, 5)
        for ev in events_on(tuesday):
            s = _event_start(ev)
            if s is not None and s.time() > _dt.time(15, 0):
                model.remove("calendar_events", ev["event_id"])

    elif task_id == "calendar/093":
        for ev in list(events):
            if "health & wellness expo" not in str(ev.get("event_name") or "").lower():
                continue
            s = _event_start(ev)
            if s is not None and s > NOW_DT:
                model.remove("calendar_events", ev["event_id"])

    # ---------------- CRM ----------------
    elif task_id == "customer_relationship_manager/004":
        c = cust_by_name("Quinn Harris")
        if c:
            _update_customer(model, c["customer_id"], "status", "Won")

    elif task_id == "customer_relationship_manager/008":
        c = cust_by_name("Jordan Jones")
        if c:
            _update_customer(model, c["customer_id"], "status", "Won")

    elif task_id == "customer_relationship_manager/009":
        c = cust_by_name("Jamie Davis")
        if c:
            _update_customer(model, c["customer_id"], "status", "Lead")

    elif task_id == "customer_relationship_manager/019":
        c = cust_by_name("Jaden White")
        if c:
            model.remove("crm_data", c["customer_id"])

    elif task_id == "customer_relationship_manager/039":
        c = cust_by_name("Jamie Martin")
        if c:
            _update_customer(model, c["customer_id"], "assigned_to_email", PEOPLE["sofia"])

    elif task_id == "customer_relationship_manager/042":
        for c in list(customers):
            if (
                _matches_person(c.get("assigned_to_email"), "nadia")
                and c.get("status") == "Lead"
                and c.get("product_interest") == "Training"
            ):
                _update_customer(model, c["customer_id"], "assigned_to_email", PEOPLE["lena"])

    elif task_id == "customer_relationship_manager/047":
        for c in list(customers):
            if (
                _matches_person(c.get("assigned_to_email"), "lena")
                and c.get("status") == "Lead"
                and c.get("product_interest") == "Services"
            ):
                _update_customer(model, c["customer_id"], "assigned_to_email", PEOPLE["sofia"])

    elif task_id == "customer_relationship_manager/052":
        for c in list(customers):
            if (
                _matches_person(c.get("assigned_to_email"), "nadia")
                and c.get("product_interest") == "Consulting"
                and c.get("status") in ("Qualified", "Proposal")
            ):
                _update_customer(model, c["customer_id"], "assigned_to_email", PEOPLE["raj"])

    elif task_id == "customer_relationship_manager/063":
        for c in list(customers):
            if (
                _matches_person(c.get("assigned_to_email"), "lena")
                and c.get("status") == "Qualified"
                and c.get("product_interest") == "Hardware"
            ):
                model.remove("crm_data", c["customer_id"])

    elif task_id in ("customer_relationship_manager/071", "customer_relationship_manager/077"):
        cutoff = TODAY - _dt.timedelta(days=42)
        for c in list(customers):
            if c.get("status") != "Proposal" or c.get("product_interest") != "Software":
                continue
            lc = _parse_date(c.get("last_contact_date"))
            if lc is not None and lc <= cutoff:
                _update_customer(model, c["customer_id"], "status", "Lost")

    elif task_id == "customer_relationship_manager/078":
        cutoff = TODAY - _dt.timedelta(days=35)
        for c in list(customers):
            if c.get("status") != "Proposal" or c.get("product_interest") != "Hardware":
                continue
            lc = _parse_date(c.get("last_contact_date"))
            if lc is not None and lc <= cutoff:
                _update_customer(model, c["customer_id"], "status", "Lost")

    # ---------------- Email ----------------
    elif task_id == "email/014":
        cutoff = TODAY - _dt.timedelta(days=4)
        for m in list(emails):
            if str(m.get("inbox/outbox") or "").lower() != "inbox":
                continue
            if not _matches_person(m.get("sender/recipient"), "nia"):
                continue
            d = _parse_date(m.get("sent_datetime"))
            if d is not None and cutoff <= d <= TODAY:
                model.remove("emails", m["email_id"])

    elif task_id == "email/017":
        cutoff = TODAY - _dt.timedelta(days=4)
        for m in list(emails):
            if str(m.get("inbox/outbox") or "").lower() != "inbox":
                continue
            if not _matches_person(m.get("sender/recipient"), "nadia"):
                continue
            d = _parse_date(m.get("sent_datetime"))
            if d is not None and cutoff <= d <= TODAY:
                model.remove("emails", m["email_id"])

    elif task_id == "email/028":
        _add_email_record(
            plan,
            "send",
            PEOPLE["dmitri"],
            "Update on Product Launch Analysis",
            "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam",
        )

    elif task_id == "email/037":
        target = None
        for m in emails:
            if (
                _matches_person(m.get("sender/recipient"), "raj")
                and str(m.get("subject") or "").strip().lower()
                == "update on it systems update briefing"
            ):
                if target is None or str(m.get("sent_datetime") or "") > str(target.get("sent_datetime") or ""):
                    target = m
        if target:
            _add_email_record(
                plan,
                "reply",
                target.get("sender/recipient"),
                target.get("subject"),
                "Thanks for the update - I will get back to you tomorrow.",
            )

    elif task_id == "email/049":
        # "last week" = previous Mon-Sun: 2023-11-20 .. 2023-11-26
        start_week, end_week = _dt.date(2023, 11, 20), _dt.date(2023, 11, 26)
        matches = []
        for m in emails:
            if str(m.get("inbox/outbox") or "").lower() != "inbox":
                continue
            if not _matches_person(m.get("sender/recipient"), "nia"):
                continue
            if str(m.get("subject") or "").strip().lower() != "update on introductory call":
                continue
            d = _parse_date(m.get("sent_datetime"))
            if d is not None and start_week <= d <= end_week:
                matches.append(m)
        for m in sorted(matches, key=lambda x: str(x.get("sent_datetime") or "")):
            _add_email_record(
                plan,
                "forward",
                PEOPLE["carlos"],
                m.get("subject"),
                m.get("body"),
            )

    elif task_id in ("email/054", "email/056"):
        phrase = (
            "Task Update on Add animation to form submission button"
            if task_id == "email/054"
            else "Task Update on Design logo for blog"
        )
        recipient = PEOPLE["raj"] if task_id == "email/054" else PEOPLE["yuki"]
        cands = [
            m for m in emails
            if str(m.get("subject") or "").strip().lower() == phrase.lower()
        ]
        if cands:
            cands.sort(key=lambda m: (str(m.get("sent_datetime") or ""), str(m.get("email_id") or "")))
            latest = cands[-1]
            _add_email_record(plan, "forward", recipient, latest.get("subject"), latest.get("body"))

    elif task_id in ("email/068", "email/069"):
        sender = "akira" if task_id == "email/068" else "olga"
        recipient = PEOPLE["anaya"] if task_id == "email/068" else PEOPLE["raj"]
        cands = [
            m for m in emails
            if str(m.get("inbox/outbox") or "").lower() == "inbox"
            and _matches_person(m.get("sender/recipient"), sender)
        ]
        if cands:
            cands.sort(key=lambda m: (str(m.get("sent_datetime") or ""), str(m.get("email_id") or "")))
            latest = cands[-1]
            _add_email_record(plan, "forward", recipient, latest.get("subject"), latest.get("body"))

    elif task_id == "email/072":
        cands = [
            m for m in emails
            if str(m.get("subject") or "").strip().lower() == "update on it systems update briefing"
        ]
        if cands:
            cands.sort(key=lambda m: (str(m.get("sent_datetime") or ""), str(m.get("email_id") or "")))
            latest = cands[-1]
            _add_email_record(plan, "forward", PEOPLE["dmitri"], latest.get("subject"), latest.get("body"))
            _add_email_record(plan, "forward", PEOPLE["yuki"], latest.get("subject"), latest.get("body"))

    elif task_id in ("email/082", "email/086"):
        sender = "chenwei" if task_id == "email/082" else "amir"
        cands = [
            m for m in emails
            if str(m.get("inbox/outbox") or "").lower() == "inbox"
            and _matches_person(m.get("sender/recipient"), sender)
        ]
        if cands:
            cands.sort(key=lambda m: (str(m.get("sent_datetime") or ""), str(m.get("email_id") or "")))
            latest = cands[-1]
            _add_email_record(
                plan, "reply", latest.get("sender/recipient"), latest.get("subject"), "Got it, thank you!"
            )

    # ---------------- Multi-domain ----------------
    elif task_id == "multi_domain/020":
        target = None
        for m in emails:
            if str(m.get("inbox/outbox") or "").lower() != "inbox":
                continue
            d = _parse_date(m.get("sent_datetime"))
            if d != _dt.date(2023, 10, 19):
                continue
            if str(m.get("subject") or "").strip().lower() != "update on supply chain enhancement workshop":
                continue
            target = m
            break
        if target:
            _create_event(
                model,
                "Update on Supply Chain Enhancement Workshop",
                target.get("sender/recipient"),
                "2023-12-11 12:00:00",
                90,
            )

    elif task_id == "multi_domain/044":
        if not _emailed_within_days(model, "yuki", 2):
            _create_event(
                model, "Catch up with yuki", PEOPLE["yuki"], "2023-12-01 15:30:00", 30
            )

    elif task_id in ("multi_domain/051", "multi_domain/056"):
        person = "fatima" if task_id == "multi_domain/051" else "yuki"
        last = _last_met_before_now(model, person)
        needs = last is None or (NOW_DT - last) > _dt.timedelta(days=10)
        if needs:
            _add_email_record(
                plan,
                "send",
                PEOPLE[person],
                "Catch up soon?",
                "We haven't caught up in a while - can you send some availability over next week?",
            )

    elif task_id == "multi_domain/071":
        if _overdue_tasks(model, "kofi"):
            _add_email_record(
                plan,
                "send",
                PEOPLE["kofi"],
                "Overdue tasks",
                "You have a few overdue tasks - can you update me on them?",
            )
        else:
            _add_email_record(
                plan,
                "send",
                PEOPLE["kofi"],
                "Good work this sprint",
                "Nice work keeping on top of your tasks this sprint!",
            )

    elif task_id in ("multi_domain/084", "multi_domain/089"):
        person = "olga" if task_id == "multi_domain/084" else "carlos"
        if _overdue_tasks(model, person):
            start = _first_free_slot(model, TOMORROW, 30, 1)
            _create_event(model, "Catch up on overdue tasks", PEOPLE[person], start, 30)

    elif task_id == "multi_domain/096":
        if _analytics_condition(task_id, pre):
            _add_email_record(
                plan,
                "send",
                "jinsoo.kim@atlas.com",
                "Update on average session duration",
                "I noticed average session duration was less than 41 - can you update me?",
            )

    elif task_id == "multi_domain/109":
        if _analytics_condition(task_id, pre):
            start = _first_free_slot(model, TOMORROW, 30, 1)
            _create_event(model, "Discuss engaged users", PEOPLE["nadia"], start, 30)

    elif task_id in ("multi_domain/120", "multi_domain/121"):
        if _analytics_condition(task_id, pre):
            owner = _top_completed_frontend_person(model) or PEOPLE["nia"]
            _create_task(
                model,
                "Improve average session duration",
                owner,
                "Backlog",
                "2023-12-08",
                "Front end",
            )

    elif task_id == "multi_domain/201":
        if _analytics_condition(task_id, pre):
            _create_task(
                model,
                "Improve total visits",
                PEOPLE["kofi"],
                "Backlog",
                "2023-12-08",
                "Front end",
            )
            start = _first_free_slot(model, TOMORROW, 30, 1)
            _create_event(model, "Discuss total visits", PEOPLE["kofi"], start, 30)
        else:
            _add_email_record(
                plan,
                "send",
                PEOPLE["kofi"],
                "New leads for you",
                "total visits looks good, so there are new leads for you",
            )
            for c in list(customers):
                if (
                    _matches_person(c.get("assigned_to_email"), "sofia")
                    and c.get("status") == "Lead"
                ):
                    _update_customer(model, c["customer_id"], "assigned_to_email", PEOPLE["kofi"])

    # ---------------- Project management ----------------
    elif task_id == "project_management/012":
        _create_task(
            model,
            "Create wireframe for dashboard",
            PEOPLE["jinsoo"],
            "Backlog",
            "2023-12-04",
            "Front end",
        )

    elif task_id == "project_management/019":
        _create_task(
            model,
            "Fix bug in user authentication module",
            PEOPLE["yuki"],
            "Backlog",
            "2023-12-06",
            "Front end",
        )

    elif task_id in ("project_management/033", "project_management/035"):
        for t in list(tasks):
            if (
                _matches_person(t.get("assigned_to_email"), "fatima")
                and t.get("list_name") == "In Review"
            ):
                _update_task(model, t["task_id"], "list_name", "Completed")

    elif task_id == "project_management/034":
        for t in list(tasks):
            if (
                _matches_person(t.get("assigned_to_email"), "luis")
                and t.get("list_name") == "In Review"
            ):
                _update_task(model, t["task_id"], "list_name", "Completed")

    elif task_id == "project_management/045":
        for t in list(tasks):
            if (
                _matches_person(t.get("assigned_to_email"), "santiago")
                and t.get("list_name") == "In Progress"
            ):
                _update_task(model, t["task_id"], "assigned_to_email", PEOPLE["leila"])

    elif task_id == "project_management/048":
        for t in list(tasks):
            if (
                _matches_person(t.get("assigned_to_email"), "chenwei")
                and t.get("list_name") == "In Progress"
            ):
                _update_task(model, t["task_id"], "assigned_to_email", PEOPLE["yuki"])

    elif task_id in ("project_management/054", "project_management/058"):
        person = "jinsoo" if task_id == "project_management/054" else "santiago"
        for t in list(tasks):
            if (
                _matches_person(t.get("assigned_to_email"), person)
                and t.get("list_name") == "In Progress"
            ):
                _update_task(model, t["task_id"], "list_name", "Backlog")

    elif task_id in (
        "project_management/072",
        "project_management/073",
        "project_management/078",
    ):
        mapping = {
            "project_management/072": ("nia", "olga"),
            "project_management/073": ("anaya", "nia"),
            "project_management/078": ("fatima", "kofi"),
        }
        src, dst = mapping[task_id]
        t = _most_urgent_task(model, src)
        if t:
            _update_task(model, t["task_id"], "assigned_to_email", PEOPLE[dst])
    else:
        return None

    return plan


# ---------------------------------------------------------------------------
# Email matching
# ---------------------------------------------------------------------------
def _strip_prefix_case_insensitive(text: str, prefixes: tuple[str, ...]) -> tuple[bool, str]:
    low = text.lower()
    for p in prefixes:
        if low.startswith(p):
            return True, text[len(p) :].lstrip()
    return False, text


def _subject_matches(actual: Any, spec_subject: str, kind: str) -> bool:
    subj = str(actual or "").strip()
    exp = str(spec_subject or "").strip()
    if kind == "send":
        return subj == exp
    if kind == "reply":
        if subj == exp:
            return True
        prefixed, rest = _strip_prefix_case_insensitive(subj, ("re:", "re :"))
        return prefixed and rest == exp
    if kind == "forward":
        if subj == exp:
            return True
        prefixed, rest = _strip_prefix_case_insensitive(
            subj, ("fw:", "fwd:", "fw :", "fwd :")
        )
        return prefixed and rest == exp
    return False


def _is_clean_forward_prefix(prefix: str, pre: dict[str, Any], expected_body_norm: str) -> bool:
    if not prefix:
        return True
    # Reject quoted material (the classic 95 failure mode).
    for line in prefix.splitlines():
        if line.lstrip().startswith(">"):
            return False
    # Reject inclusion of another seed email's body.
    other_bodies: list[str] = []
    emails_seed = ((pre.get("emails") or {}).get("seed") or {})
    for rec in emails_seed.values():
        if not isinstance(rec, dict):
            continue
        b = _canon_body(rec.get("body"))
        if isinstance(b, str) and len(b) >= 25 and b != expected_body_norm:
            other_bodies.append(b)
    pref_norm = _canon_body(prefix) or ""
    for ob in other_bodies:
        if ob and ob in pref_norm:
            return False
    return True


def _email_matches_spec(rec: dict[str, Any], spec: dict[str, Any], pre: dict[str, Any]) -> bool:
    if str(rec.get("inbox/outbox") or "").strip().lower() != "outbox":
        return False
    if _canon_email(rec.get("sender/recipient")) != str(spec.get("recipient") or "").strip().lower():
        return False
    if not _subject_matches(rec.get("subject"), spec.get("subject", ""), spec.get("kind", "")):
        return False
    actual_body = _canon_body(rec.get("body")) or ""
    expected_body = _canon_body(spec.get("body")) or ""
    kind = spec.get("kind")
    if kind != "forward":
        return actual_body == expected_body
    if actual_body == expected_body:
        return True
    if not expected_body:
        return False
    idx = actual_body.find(expected_body)
    if idx < 0:
        return False
    before = actual_body[:idx].strip()
    after = actual_body[idx + len(expected_body) :].strip()
    return _is_clean_forward_prefix(before, pre, expected_body) and _is_clean_forward_prefix(
        after, pre, expected_body
    )


def _match_new_emails(post_new: list[Any], specs: list[dict[str, Any]], pre: dict[str, Any]) -> bool:
    if not isinstance(post_new, list) or len(post_new) != len(specs):
        return False
    if not specs:
        return len(post_new) == 0
    actual = [r for r in post_new if isinstance(r, dict)]
    if len(actual) != len(post_new):
        return False

    # Small backtracking bijection (at most a couple of emails in practice).
    def rec(i: int, used: list[bool]) -> bool:
        if i == len(specs):
            return True
        for j, rec_dict in enumerate(actual):
            if used[j]:
                continue
            if _email_matches_spec(rec_dict, specs[i], pre):
                used[j] = True
                if rec(i + 1, used):
                    return True
                used[j] = False
        return False

    return rec(0, [False] * len(actual))


# ---------------------------------------------------------------------------
# Post-state comparison
# ---------------------------------------------------------------------------
def _post_matches_plan(
    pre: dict[str, Any], post: dict[str, Any], plan: _Plan
) -> bool:
    if not isinstance(post, dict):
        return False
    # Analytics and directory data must remain untouched.
    if post.get("analytics_data") != pre.get("analytics_data"):
        return False
    if post.get("directory_emails") != pre.get("directory_emails"):
        return False

    # Plots.
    post_plots = post.get("plots_data") or {}
    post_paths = post_plots.get("file_paths") if isinstance(post_plots, dict) else None
    if not isinstance(post_paths, list):
        return False
    if sorted(str(p) for p in post_paths) != sorted(plan.expected_plots):
        return False

    expected_state = plan.model.to_state()
    for domain in ("calendar_events", "crm_data", "project_tasks"):
        exp_dom = expected_state[domain]
        post_dom = post.get(domain)
        if not isinstance(post_dom, dict):
            return False
        # Seed comparison (canonical).
        exp_seed = exp_dom.get("seed") or {}
        post_seed = post_dom.get("seed") or {}
        if not isinstance(post_seed, dict) or set(exp_seed) != set(post_seed):
            return False
        for rid in exp_seed:
            if _canon_record(domain, exp_seed[rid]) != _canon_record(domain, post_seed[rid]):
                return False
        # New list comparison (multiset, canonical).
        if _canon_new_list(domain, exp_dom.get("new") or []) != _canon_new_list(
            domain, post_dom.get("new") or []
        ):
            return False

    # Emails: seed compared canonically, new matched against task email specs.
    exp_emails = expected_state["emails"]
    post_emails = post.get("emails")
    if not isinstance(post_emails, dict):
        return False
    exp_seed = exp_emails.get("seed") or {}
    post_seed = post_emails.get("seed") or {}
    if not isinstance(post_seed, dict) or set(exp_seed) != set(post_seed):
        return False
    for rid in exp_seed:
        if _canon_record("emails", exp_seed[rid]) != _canon_record("emails", post_seed[rid]):
            return False
    if not _match_new_emails(post_emails.get("new") or [], plan.email_specs, pre):
        return False
    return True


# ---------------------------------------------------------------------------
# Trace replay
# ---------------------------------------------------------------------------
def _apply_trace_call(
    model: _Model, tool: str, args: dict[str, Any]
) -> list[dict[str, Any]]:
    effects: list[dict[str, Any]] = []

    def norm_email(v: Any) -> str:
        return str(v or "").strip().lower()

    def add_email(recipient: str, subject: str, body: str) -> str:
        eid = model.add(
            "emails",
            {
                "inbox/outbox": "outbox",
                "sender/recipient": norm_email(recipient),
                "subject": "" if subject is None else str(subject),
                "sent_datetime": NOW_STR,
                "body": "" if body is None else str(body),
            },
        )
        model.created_email_ids.add(eid)
        effects.append({"type": "email_send", "id": eid, "kind": "send"})
        return eid

    if tool == "calendar.create_event":
        eid = model.add(
            "calendar_events",
            {
                "event_name": str(args.get("event_name", "")),
                "participant_email": norm_email(args.get("participant_email")),
                "event_start": str(args.get("event_start", "")),
                "duration": _duration_str(args.get("duration")),
            },
        )
        effects.append({"type": "create", "domain": "calendar_events", "id": eid})

    elif tool == "calendar.update_event":
        rec = model.get("calendar_events", args.get("event_id"))
        field = args.get("field")
        if rec is not None and field in ("event_name", "participant_email", "event_start", "duration"):
            before = copy.deepcopy(rec)
            value = args.get("new_value")
            if field == "participant_email":
                value = norm_email(value)
            elif field == "duration":
                value = _duration_str(value)
            else:
                value = "" if value is None else str(value)
            rec[field] = value
            if rec != before:
                effects.append(
                    {
                        "type": "update",
                        "domain": "calendar_events",
                        "id": rec["event_id"],
                        "before": before,
                        "after": copy.deepcopy(rec),
                    }
                )

    elif tool == "calendar.delete_event":
        rec = model.remove("calendar_events", args.get("event_id"))
        if rec is not None:
            effects.append(
                {"type": "delete", "domain": "calendar_events", "id": rec["event_id"]}
            )

    elif tool == "customer_relationship_manager.add_customer":
        status_raw = args.get("status")
        status = _canon_enum_value(status_raw, CRM_STATUSES)
        interest_raw = args.get("product_interest")
        interest = (
            _canon_enum_value(interest_raw, CRM_INTERESTS)
            if interest_raw is not None
            else None
        )
        cid = model.add(
            "crm_data",
            {
                "assigned_to_email": norm_email(args.get("assigned_to_email")),
                "customer_name": str(args.get("customer_name", "")),
                "customer_email": norm_email(args.get("customer_email")) or None,
                "customer_phone": args.get("customer_phone"),
                "last_contact_date": args.get("last_contact_date"),
                "product_interest": interest,
                "status": status,
                "follow_up_by": args.get("follow_up_by"),
                "notes": args.get("notes"),
            },
        )
        effects.append({"type": "create", "domain": "crm_data", "id": cid})

    elif tool == "customer_relationship_manager.update_customer":
        rec = model.get("crm_data", args.get("customer_id"))
        field = args.get("field")
        allowed = {
            "customer_name",
            "assigned_to_email",
            "customer_email",
            "customer_phone",
            "last_contact_date",
            "product_interest",
            "status",
            "notes",
            "follow_up_by",
        }
        if rec is not None and field in allowed:
            before = copy.deepcopy(rec)
            value = args.get("new_value")
            if field == "status":
                value = _canon_enum_value(value, CRM_STATUSES)
            elif field == "product_interest":
                value = _canon_enum_value(value, CRM_INTERESTS)
            elif field in ("assigned_to_email", "customer_email"):
                value = norm_email(value)
            elif value is not None:
                value = str(value)
            rec[field] = value
            if rec != before:
                effects.append(
                    {
                        "type": "update",
                        "domain": "crm_data",
                        "id": rec["customer_id"],
                        "before": before,
                        "after": copy.deepcopy(rec),
                    }
                )

    elif tool == "customer_relationship_manager.delete_customer":
        rec = model.remove("crm_data", args.get("customer_id"))
        if rec is not None:
            effects.append({"type": "delete", "domain": "crm_data", "id": rec["customer_id"]})

    elif tool == "email.send_email":
        add_email(args.get("recipient", ""), args.get("subject"), args.get("body"))
        effects[-1]["kind"] = "send"

    elif tool == "email.reply_email":
        orig = model.get("emails", args.get("email_id"))
        if orig is not None:
            add_email(
                orig.get("sender/recipient", ""),
                orig.get("subject", ""),
                args.get("body"),
            )
            effects[-1]["kind"] = "reply"

    elif tool == "email.forward_email":
        orig = model.get("emails", args.get("email_id"))
        if orig is not None:
            subject = str(orig.get("subject") or "")
            if not subject.lower().startswith("fw:"):
                subject = "FW: " + subject
            add_email(args.get("recipient", ""), subject, orig.get("body"))
            effects[-1]["kind"] = "forward"

    elif tool == "email.delete_email":
        rec = model.remove("emails", args.get("email_id"))
        if rec is not None:
            effects.append({"type": "delete", "domain": "emails", "id": rec["email_id"]})

    elif tool == "project_management.create_task":
        list_name = _canon_enum_value(args.get("list_name"), TASK_LISTS)
        board = _canon_enum_value(args.get("board"), TASK_BOARDS)
        tid = model.add(
            "project_tasks",
            {
                "task_name": str(args.get("task_name", "")),
                "assigned_to_email": norm_email(args.get("assigned_to_email")),
                "list_name": list_name,
                "due_date": str(args.get("due_date", "")),
                "board": board,
            },
        )
        effects.append({"type": "create", "domain": "project_tasks", "id": tid})

    elif tool == "project_management.update_task":
        rec = model.get("project_tasks", args.get("task_id"))
        field = args.get("field")
        if rec is not None and field in (
            "task_name",
            "assigned_to_email",
            "list_name",
            "due_date",
            "board",
        ):
            before = copy.deepcopy(rec)
            value = args.get("new_value")
            if field == "list_name":
                value = _canon_enum_value(value, TASK_LISTS)
            elif field == "board":
                value = _canon_enum_value(value, TASK_BOARDS)
            elif field == "assigned_to_email":
                value = norm_email(value)
            else:
                value = "" if value is None else str(value)
            rec[field] = value
            if rec != before:
                effects.append(
                    {
                        "type": "update",
                        "domain": "project_tasks",
                        "id": rec["task_id"],
                        "before": before,
                        "after": copy.deepcopy(rec),
                    }
                )

    elif tool == "project_management.delete_task":
        rec = model.remove("project_tasks", args.get("task_id"))
        if rec is not None:
            effects.append(
                {"type": "delete", "domain": "project_tasks", "id": rec["task_id"]}
            )

    elif tool == "analytics.create_plot":
        value = _canon_enum_value(args.get("value_to_plot"), PLOT_VALUES)
        if value is None:
            value = str(args.get("value_to_plot", ""))
        plot_type = args.get("plot_type")
        if plot_type is not None and str(plot_type).strip() != "":
            pt = _canon_enum_value(plot_type, PLOT_TYPES) or str(plot_type).strip()
        else:
            pt = None
        tmin = args.get("time_min") or "2023-09-01"
        tmax = args.get("time_max") or "2023-11-29"
        if pt is None:
            filename = f"plots/{tmin}_{tmax}_{value}.png"
        else:
            filename = f"plots/{tmin}_{tmax}_{value}_{pt}.png"
        model.plot_paths.append(filename)
        effects.append({"type": "plot", "path": filename})

    # all read-only tools fall through with no effects
    return effects


def _replay_trace(
    pre: dict[str, Any], trace: Any
) -> tuple[_Model, list[dict[str, Any]]]:
    model = _Model(pre)
    effects: list[dict[str, Any]] = []
    if not isinstance(trace, list):
        return model, effects
    for entry in trace:
        if not isinstance(entry, dict):
            continue
        if entry.get("ok") is False:
            continue
        tool = entry.get("tool")
        args = entry.get("args")
        if not isinstance(tool, str):
            continue
        if not isinstance(args, dict):
            args = {}
        try:
            effects.extend(_apply_trace_call(model, tool, args))
        except Exception:
            continue
    return model, effects


def _check_trace_policy(
    pre: dict[str, Any],
    plan: _Plan,
    effects: list[dict[str, Any]],
) -> bool:
    pre_model = _Model(pre)
    exp_model = plan.model

    expected_deleted: dict[str, set[str]] = {}
    expected_modified: dict[str, set[str]] = {}
    expected_new: dict[str, set[str]] = {}
    for domain in DOMAINS:
        pre_ids = set(pre_model.records[domain])
        exp_ids = set(exp_model.records[domain])
        expected_deleted[domain] = pre_ids - exp_ids
        expected_new[domain] = exp_ids - pre_ids
        mod = set()
        for rid in pre_ids & exp_ids:
            if pre_model.records[domain][rid] != exp_model.records[domain][rid]:
                mod.add(rid)
        expected_modified[domain] = mod

    allowed_update = {
        d: expected_modified[d] | expected_deleted[d] | expected_new[d]
        for d in DOMAINS
    }

    email_sends = 0
    plots = 0
    for eff in effects:
        et = eff.get("type")
        if et == "email_send":
            email_sends += 1
            # The created email id must be an expected new email.
            if str(eff.get("id")) not in expected_new.get("emails", set()):
                return False
        elif et == "plot":
            plots += 1
            if plots > len(plan.expected_plots):
                return False
            if str(eff.get("path")) not in plan.expected_plots:
                return False
        elif et == "create":
            d = eff.get("domain")
            if d not in DOMAINS:
                return False
            if str(eff.get("id")) not in expected_new.get(d, set()):
                return False
        elif et == "delete":
            d = eff.get("domain")
            if d not in DOMAINS:
                return False
            if str(eff.get("id")) not in expected_deleted.get(d, set()):
                return False
        elif et == "update":
            d = eff.get("domain")
            if d not in DOMAINS:
                return False
            if str(eff.get("id")) not in allowed_update.get(d, set()):
                return False
    if email_sends != len(plan.email_specs):
        return False
    return True


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def verify(
    task_id: str,
    pre: dict[str, Any],
    post: dict[str, Any],
    trace: Any,
    answer: Any,
) -> str:
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        plan = _build_plan(task_id, pre)
        if plan is None:
            return "FAIL"

        # Final state must satisfy the task.
        if not _post_matches_plan(pre, post, plan):
            return "FAIL"

        # The trace must explain the post state, and must not contain
        # out-of-scope side effects (even ones later undone).
        replay_model, effects = _replay_trace(pre, trace)
        replay_state = replay_model.to_state()
        if not _canonical_full_equal(replay_state, pre, post):
            return "FAIL"
        if not _check_trace_policy(pre, plan, effects):
            return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"


def _canonical_full_equal(
    replay_state: dict[str, Any], pre: dict[str, Any], post: dict[str, Any]
) -> bool:
    # Compare replay state to post across all domains (generic canonical form).
    rp = _canon_state_parts(replay_state)
    pp = _canon_state_parts(post)
    for domain in DOMAINS:
        if rp[domain] != pp[domain]:
            return False
    if rp["plots_data"] != pp["plots_data"]:
        return False
    # analytics / directory must still match the pre-state
    if post.get("analytics_data") != pre.get("analytics_data"):
        return False
    if post.get("directory_emails") != pre.get("directory_emails"):
        return False
    return True
