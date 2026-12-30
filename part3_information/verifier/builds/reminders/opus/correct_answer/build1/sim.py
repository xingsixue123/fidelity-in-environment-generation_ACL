"""Tiny simulator of the reminder environment, used only by the tests.

It mimics the tool surface in spec/tools.json closely enough to turn a list of
tool calls (as in the reference solutions) into a trace and a post-state.
"""
import copy
import datetime as dt
import difflib
import json
import os
import uuid

SPEC = "<data>/spec"
REFS = "<data>/correct_answers"

NOW = 1778862600.0
TZ_OFF = -7 * 3600  # PDT, valid for all dates used here
NG = object()


def load_pre():
    with open(os.path.join(SPEC, "pre_states", "state_000.json")) as f:
        return json.load(f)


def load_tasks():
    with open(os.path.join(SPEC, "tasks.json")) as f:
        return json.load(f)


def load_ref(task_id):
    with open(os.path.join(REFS, task_id + ".json")) as f:
        return json.load(f)


class ToolError(Exception):
    pass


def _float(v, name):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ToolError("Argument %s must be float, got %r" % (name, v))
    return float(v)


def _int(v, name):
    if isinstance(v, bool) or not isinstance(v, int):
        raise ToolError("Argument %s must be int, got %r" % (name, v))
    return v


def _str(v, name):
    if not isinstance(v, str):
        raise ToolError("Argument %s must be str, got %r" % (name, v))
    return v


class Env:
    def __init__(self, pre, now=NOW, new_with_ids=True, flat=False):
        self.pre = pre
        self.now = now
        self.new_with_ids = new_with_ids
        self.flat = flat
        self.rows = []  # list of dict with reminder_id
        for rid, r in pre["REMINDER"]["seed"].items():
            row = dict(r)
            row["reminder_id"] = rid
            self.rows.append(row)
        self.seed_ids = set(pre["REMINDER"]["seed"])
        s = pre["SETTING"][0]
        self.loc = {"latitude": s["latitude"], "longitude": s["longitude"]}
        self.trace = []

    # ---- tools ------------------------------------------------------------
    def add_reminder(self, content, reminder_timestamp, latitude=None, longitude=None):
        _str(content, "content")
        ts = _float(reminder_timestamp, "reminder_timestamp")
        lat = None if latitude is None else _float(latitude, "latitude")
        lon = None if longitude is None else _float(longitude, "longitude")
        rid = str(uuid.uuid4())
        self.rows.append({"reminder_id": rid, "content": content, "creation_timestamp": self.now,
                          "reminder_timestamp": ts, "latitude": lat, "longitude": lon})
        return rid

    def _get(self, rid):
        m = [r for r in self.rows if r["reminder_id"] == rid]
        if not m:
            raise ToolError("NoDataError: no reminder with id %s" % rid)
        return m[0]

    def modify_reminder(self, reminder_id, content=NG, reminder_timestamp=NG, latitude=NG, longitude=NG):
        _str(reminder_id, "reminder_id")
        if all(x is NG for x in (content, reminder_timestamp, latitude, longitude)):
            raise ToolError("ValueError: all arguments None")
        row = self._get(reminder_id)
        upd = {}
        if content is not NG:
            upd["content"] = _str(content, "content")
        if reminder_timestamp is not NG:
            upd["reminder_timestamp"] = _float(reminder_timestamp, "reminder_timestamp")
        if latitude is not NG:
            upd["latitude"] = None if latitude is None else _float(latitude, "latitude")
        if longitude is not NG:
            upd["longitude"] = None if longitude is None else _float(longitude, "longitude")
        row.update(upd)
        row["creation_timestamp"] = self.now
        return None

    def search_reminder(self, **kw):
        if not kw:
            raise ToolError("ValueError: no arguments")
        out = []
        for r in self.rows:
            ok = True
            for k, v in kw.items():
                if k == "reminder_id":
                    ok &= r["reminder_id"] == v
                elif k == "content":
                    _str(v, k)
                    a, b = v.lower(), r["content"].lower()
                    ok &= (a in b) or difflib.SequenceMatcher(None, a, b).ratio() > 0.6 or any(
                        w in b for w in a.split() if len(w) > 3)
                elif k.endswith("lowerbound"):
                    f = k.replace("_lowerbound", "")
                    ok &= r[f] >= _float(v, k)
                elif k.endswith("upperbound"):
                    f = k.replace("_upperbound", "")
                    ok &= r[f] <= _float(v, k)
                elif k in ("latitude", "longitude"):
                    ok &= r[k] == _float(v, k)
                else:
                    raise ToolError("unexpected argument %s" % k)
            if ok:
                out.append(dict(r))
        return out

    def remove_reminder(self, reminder_id):
        row = self._get(_str(reminder_id, "reminder_id"))
        self.rows.remove(row)
        return reminder_id

    def get_current_timestamp(self):
        return self.now

    def timestamp_to_datetime_info(self, timestamp):
        t = _float(timestamp, "timestamp")
        d = dt.datetime(1970, 1, 1) + dt.timedelta(seconds=t + TZ_OFF)
        return {"year": d.year, "month": d.month, "day": d.day, "hour": d.hour, "minute": d.minute,
                "second": d.second, "isoweekday": d.isoweekday()}

    def datetime_info_to_timestamp(self, year, month, day, hour, minute, second):
        vals = [_int(v, n) for v, n in zip((year, month, day, hour, minute, second),
                                            ("year", "month", "day", "hour", "minute", "second"))]
        d = dt.datetime(*vals)
        return (d - dt.datetime(1970, 1, 1)).total_seconds() - TZ_OFF

    def shift_timestamp(self, timestamp, weeks=0, days=0, hours=0, minutes=0, seconds=0):
        t = _float(timestamp, "timestamp")
        return t + dt.timedelta(weeks=weeks, days=days, hours=hours, minutes=minutes,
                                seconds=seconds).total_seconds()

    def get_current_location(self):
        return dict(self.loc)

    TOOLS = ("add_reminder", "modify_reminder", "search_reminder", "remove_reminder", "get_current_timestamp",
             "timestamp_to_datetime_info", "datetime_info_to_timestamp", "shift_timestamp",
             "get_current_location")

    def call(self, tool, args):
        entry = {"tool": tool, "args": args, "ok": True, "result": None, "error": None}
        try:
            if tool not in self.TOOLS:
                raise ToolError("Unknown tool %r: not part of this unit's surface" % tool)
            entry["result"] = getattr(self, tool)(**args)
        except Exception as e:  # noqa
            entry["ok"] = False
            entry["error"] = str(e)
        self.trace.append(entry)
        return entry

    # ---- state dump -------------------------------------------------------
    def post(self):
        post = copy.deepcopy(self.pre)
        cols = ["content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"]
        if self.flat:
            post["REMINDER"] = [dict(r) for r in self.rows]
        else:
            seed, new = {}, []
            for r in self.rows:
                if r["reminder_id"] in self.seed_ids:
                    seed[r["reminder_id"]] = {c: r[c] for c in cols}
                else:
                    row = {c: r[c] for c in cols}
                    if self.new_with_ids:
                        row["reminder_id"] = r["reminder_id"]
                    new.append(row)
            new.sort(key=lambda x: (x["content"], x["reminder_timestamp"]))
            post["REMINDER"]["seed"] = seed
            post["REMINDER"]["new"] = new
        post["SANDBOX"] = {"rows": len(self.rows) + 1, "sha256": "x"}
        return post


def run(calls, pre=None, **kw):
    env = Env(pre or load_pre(), **kw)
    for c in calls:
        env.call(c["tool"], dict(c.get("args", {})))
    return env.post(), env.trace


def run_ref(task_id, **kw):
    ref = load_ref(task_id)
    post, trace = run(ref["tool_calls"], **kw)
    return post, trace, ref.get("final_answer")
