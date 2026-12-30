"""Verifier for the reminder-app tool-use evaluation environment.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Design
------
* Action tasks (add / modify / remove / no-op) are graded on the final
  reminder table in `post` (falling back to a replay of the successful tool
  calls in `trace` only if the post table cannot be parsed).
* Question tasks are graded on "no reminder side effects" plus a check of the
  free-text answer.
* Standard library only, deterministic, never raises (any problem -> "FAIL").

See DECISIONS.md for every interpretation choice.
"""

import itertools
import json
import math
import re
from datetime import date, datetime, timedelta, timezone

# --------------------------------------------------------------------------
# constants
# --------------------------------------------------------------------------

# Device clock of the simulated phone (Fri 2026-05-15 09:30:00 America/Los_Angeles).
NOW = 1778862600.0
# Fallback device location (SETTING row of the pre state).
DEFAULT_LOC = (37.334606, -122.009102)

T_TOL = 60.0          # seconds of slack for explicit date/time requests
REL_TOL = 300.0       # seconds of slack for "in two hours"
LOC_TOL = 5e-4        # degrees (~55 m) of slack for lat/lon copied by the agent
EVENING = (17, 21)    # accepted local hours for "evening" (inclusive, minutes 00)

_DEFAULT_COLS = ["reminder_id", "content", "creation_timestamp",
                 "reminder_timestamp", "latitude", "longitude"]

# --------------------------------------------------------------------------
# America/Los_Angeles time helpers (no tz database access at grading time)
# --------------------------------------------------------------------------


def _nth_sunday(year, month, n):
    first = date(year, month, 1)
    offset = (6 - first.weekday()) % 7
    return 1 + offset + 7 * (n - 1)


def _is_dst_utc(ts):
    dt = datetime.fromtimestamp(ts, timezone.utc)
    y = dt.year
    start = datetime(y, 3, _nth_sunday(y, 3, 2), 10, 0, tzinfo=timezone.utc)
    end = datetime(y, 11, _nth_sunday(y, 11, 1), 9, 0, tzinfo=timezone.utc)
    return start <= dt < end


def _la_to_ts(y, m, d, h=0, mi=0, s=0):
    base = datetime(y, m, d, h, mi, s, tzinfo=timezone.utc).timestamp()
    for off in (7, 8):
        cand = base + off * 3600
        if _is_dst_utc(cand) == (off == 7):
            return cand
    return base + 8 * 3600


def _ts_to_la(ts):
    off = 7 if _is_dst_utc(ts) else 8
    return datetime.fromtimestamp(ts - off * 3600, timezone.utc).replace(tzinfo=None)


def _at(d, h=0, mi=0):
    return _la_to_ts(d.year, d.month, d.day, h, mi, 0)


def _next_weekday(today, weekday):
    """Next occurrence strictly after `today` of weekday (Mon=0..Sun=6)."""
    delta = (weekday - today.weekday()) % 7
    if delta == 0:
        delta = 7
    return today + timedelta(days=delta)


# --------------------------------------------------------------------------
# reminder table parsing
# --------------------------------------------------------------------------


def _finite(x):
    if isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return float(x) if math.isfinite(x) else None
    if isinstance(x, str):
        try:
            v = float(x.strip())
        except ValueError:
            return None
        return v if math.isfinite(v) else None
    return None


def _mk_row(rid, rec):
    if not isinstance(rec, dict):
        return None
    content = rec.get("content")
    if not isinstance(content, str):
        return None
    ts = _finite(rec.get("reminder_timestamp"))
    if ts is None:
        return None
    return {
        "id": rid,
        "content": content,
        "ts": ts,
        "lat": _finite(rec.get("latitude")),
        "lon": _finite(rec.get("longitude")),
        "cts": _finite(rec.get("creation_timestamp")),
    }


def _row_from_seq(seq, cols, rid=None):
    if not isinstance(seq, (list, tuple)):
        return None
    if len(seq) == len(cols):
        d = dict(zip(cols, seq))
    elif rid is not None and len(seq) == len(cols) - 1:
        d = dict(zip([c for c in cols if c not in ("reminder_id", "id")], seq))
    else:
        return None
    rid = rid if rid is not None else d.get("reminder_id", d.get("id"))
    return _mk_row(rid, d)


def _parse_reminders(state):
    """Return {id: row} or None if the reminder table cannot be understood."""
    if not isinstance(state, dict) or "REMINDER" not in state:
        return None
    R = state["REMINDER"]
    cols = _DEFAULT_COLS
    rows = {}
    counter = [0]

    def put(rid, row):
        if row is None:
            raise ValueError("bad row")
        if rid is None:
            counter[0] += 1
            rid = "__row_%d" % counter[0]
            row["id"] = rid
        rows[rid] = row

    def ingest(entries):
        if entries is None:
            return
        if isinstance(entries, dict):
            for k, v in entries.items():
                if v is None:
                    continue  # removed marker
                if isinstance(v, dict):
                    if v.get("deleted") or v.get("removed"):
                        continue
                    rid = k
                    if "reminder_id" in v and isinstance(v["reminder_id"], str):
                        rid = v["reminder_id"]
                    put(rid, _mk_row(rid, v))
                else:
                    put(k, _row_from_seq(v, cols, rid=k))
        elif isinstance(entries, (list, tuple)):
            for v in entries:
                if isinstance(v, dict):
                    if v.get("deleted") or v.get("removed"):
                        continue
                    rid = v.get("reminder_id", v.get("id"))
                    put(rid, _mk_row(rid, v))
                else:
                    put(None, _row_from_seq(v, cols))
        else:
            raise ValueError("bad table")

    try:
        if isinstance(R, dict):
            c = R.get("columns")
            if isinstance(c, list) and c and all(isinstance(x, str) for x in c):
                cols = c
            ingest(R.get("seed"))
            ingest(R.get("new"))
            if "seed" not in R and "new" not in R:
                return None
        elif isinstance(R, (list, dict)):
            ingest(R)
        else:
            return None
    except (ValueError, TypeError, AttributeError):
        return None
    return rows


def _replay_trace(pre_rows, trace):
    """Rebuild the final reminder table from successful tool calls."""
    rows = {k: dict(v) for k, v in pre_rows.items()}
    for call in trace or []:
        if not isinstance(call, dict) or call.get("ok") is not True:
            continue
        tool = call.get("tool")
        args = call.get("args")
        if not isinstance(args, dict):
            continue
        if tool == "add_reminder":
            rid = call.get("result")
            if not isinstance(rid, str):
                return None
            row = _mk_row(rid, {
                "content": args.get("content"),
                "reminder_timestamp": args.get("reminder_timestamp"),
                "latitude": args.get("latitude"),
                "longitude": args.get("longitude"),
            })
            if row is None:
                return None
            rows[rid] = row
        elif tool == "modify_reminder":
            rid = args.get("reminder_id")
            if rid not in rows:
                return None
            row = rows[rid]
            if "content" in args and isinstance(args["content"], str):
                row["content"] = args["content"]
            if "reminder_timestamp" in args:
                v = _finite(args["reminder_timestamp"])
                if v is None:
                    return None
                row["ts"] = v
            if "latitude" in args:
                row["lat"] = _finite(args["latitude"])
            if "longitude" in args:
                row["lon"] = _finite(args["longitude"])
        elif tool == "remove_reminder":
            rid = args.get("reminder_id")
            rows.pop(rid, None)
    return rows


# --------------------------------------------------------------------------
# row helpers
# --------------------------------------------------------------------------


def _opt_eq(a, b, tol=1e-7):
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= tol


def _same(a, b):
    """Same reminder payload (id and creation timestamp are ignored)."""
    return (a["content"] == b["content"]
            and abs(a["ts"] - b["ts"]) <= 1e-6
            and _opt_eq(a["lat"], b["lat"])
            and _opt_eq(a["lon"], b["lon"]))


def _ncontent(s):
    return re.sub(r"\s+", " ", s.strip()).casefold()


def _residual(pre, post, target_ids):
    """Post rows not explained by untouched pre rows.

    Every pre row outside `target_ids` must still exist (same id) with the same
    payload; otherwise returns None.  The residual is made of the post rows
    that are brand new or that still carry a target id.
    """
    for rid, row in pre.items():
        if rid in target_ids:
            continue
        p = post.get(rid)
        if p is None or not _same(row, p):
            return None
    return [r for rid, r in post.items() if rid in target_ids or rid not in pre]


def _match(rows, specs):
    if len(rows) != len(specs):
        return False
    for perm in itertools.permutations(range(len(rows))):
        if all(_row_ok(rows[i], specs[j]) for j, i in enumerate(perm)):
            return True
    return False


def _row_ok(row, spec):
    content_pred, ts_pred, loc = spec
    if not content_pred(row["content"]):
        return False
    if not ts_pred(row["ts"]):
        return False
    if loc is None:
        return row["lat"] is None and row["lon"] is None
    if loc == "any":
        return True
    tag = loc[0]
    if tag == "near":
        _, lat, lon = loc
        return (row["lat"] is not None and row["lon"] is not None
                and abs(row["lat"] - lat) <= LOC_TOL
                and abs(row["lon"] - lon) <= LOC_TOL)
    if tag == "same":
        _, lat, lon = loc
        return _opt_eq(row["lat"], lat) and _opt_eq(row["lon"], lon)
    return False


# --- predicate builders -----------------------------------------------------


def _has(*patterns):
    regs = [re.compile(p, re.I) for p in patterns]

    def f(c):
        return all(r.search(c) for r in regs)
    return f


def _same_content(orig):
    n = _ncontent(orig)
    return lambda c: _ncontent(c) == n


def _ts_at(target, tol=T_TOL):
    return lambda t: abs(t - target) <= tol


def _ts_between(lo, hi):
    return lambda t: lo <= t <= hi


# --------------------------------------------------------------------------
# text helpers for answer checking
# --------------------------------------------------------------------------


def _clean(text):
    t = str(text).lower()
    t = (t.replace("’", "'").replace("‘", "'")
          .replace("“", '"').replace("”", '"')
          .replace("–", "-").replace("—", "-")
          .replace(" ", " ").replace(" ", " "))
    t = re.sub(r"[*_`#>]", "", t)
    return t


def _sentences(t):
    return [s for s in re.split(r"[\n!?;]|(?<!\d)\.(?!\d)|\.\s", t) if s.strip()]


_NEG = re.compile(
    r"\b(?:not|no|never|nothing|none|neither|nor|except|excluding|unrelated|"
    r"instead|rather|already|without)\b|n't")

_MENTION = {
    "Renew car registration": r"car\s+registration|renew\s+car",
    "Call mom": r"call\s+mom|\bmom\b",
    "Pay rent": r"\bpay\s+rent\b|\brent\b",
    "Buy a nice rich navy bathing dress": r"bathing\s+dress|\bnavy\b",
    "Pick up dry cleaning": r"dry[\s-]*clean",
    "Return library books": r"library",
    "Buy tickets for the Warriors game": r"warriors",
    "Look for Company SF tickets": r"company\s*sf|look\s+for\s+company",
    "Call the dentist to reschedule the cleaning": r"dentist",
    "Water the plants": r"water\s+the\s+plants|\bplants?\b",
    "Buy tickets for Merrily next week": r"merrily",
    "Submit expense report": r"expense",
}


def _mention_re(row):
    pat = _MENTION.get(row["content"])
    if pat is None:
        pat = re.escape(_ncontent(row["content"]))
    return re.compile(pat)


def _first_pos(text, row):
    m = _mention_re(row).search(text)
    return m.start() if m else None


def _times_in(text):
    """All (hour24, minute) clock times found in already-cleaned text."""
    out = set()
    for m in re.finditer(
            r"(?<![\d:.])(\d{1,2}):(\d{2})(?::\d{2})?(?:\s*([ap])\.?\s?m\b\.?)?", text):
        h, mi, ap = int(m.group(1)), int(m.group(2)), m.group(3)
        if mi > 59:
            continue
        if ap:
            if not 1 <= h <= 12:
                continue
            if ap == "p" and h < 12:
                h += 12
            elif ap == "a" and h == 12:
                h = 0
        elif h > 23:
            continue
        out.add((h, mi))
    for m in re.finditer(r"(?<![\d:.])(\d{1,2})\s*([ap])\.?\s?m\b\.?", text):
        h, ap = int(m.group(1)), m.group(2)
        if not 1 <= h <= 12:
            continue
        if ap == "p" and h < 12:
            h += 12
        elif ap == "a" and h == 12:
            h = 0
        out.add((h, 0))
    return out


_MONTHS = ["january", "february", "march", "april", "may", "june", "july",
           "august", "september", "october", "november", "december"]
_WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday",
             "saturday", "sunday"]


def _date_in(text, dt):
    mon_full = _MONTHS[dt.month - 1]
    mon_abbr = mon_full[:3]
    mon = r"(?:%s|%s)" % (mon_full, mon_abbr)
    d = dt.day
    pats = [
        r"\b%s\.?\s+0?%d(?:st|nd|rd|th)?\b" % (mon, d),
        r"\b0?%d(?:st|nd|rd|th)?\s+(?:of\s+)?%s\b" % (d, mon),
        r"(?<![\d/])0?%d/0?%d\b" % (dt.month, d),
        r"\b%04d-%02d-%02d\b" % (dt.year, dt.month, d),
        r"\b%s\b" % _WEEKDAYS[dt.weekday()],
    ]
    return any(re.search(p, text) for p in pats)


_NUMWORDS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve "
    "thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}


def _count_claims(text):
    t = _clean(text)
    t = re.sub(r"(?m)^\s*(?:[-•]\s*)?\d+[.)]\s+", "", t)       # list numbering
    t = re.sub(r"\d{1,2}:\d{2}(?::\d{2})?\s*(?:[ap]\.?\s?m\b\.?)?", " ", t)  # times
    t = re.sub(r"\b\d{1,2}\s*[ap]\.?\s?m\b\.?", " ", t)
    t = re.sub(r"\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b", " ", t)
    mon = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
    t = re.sub(r"\b%s\s+\d{1,2}(?:st|nd|rd|th)?\b" % mon, " ", t)
    t = re.sub(r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:of\s+)?%s\b" % mon, " ", t)
    t = re.sub(r"\b(?:19|20)\d{2}\b", " ", t)
    tokens = []
    for m in re.finditer(r"\b(\d{1,3}|%s)\b" % "|".join(_NUMWORDS), t):
        w = m.group(1)
        val = int(w) if w.isdigit() else _NUMWORDS[w]
        tokens.append((m.start(), m.end(), val))
    claims = []
    for s, e, val in tokens:
        after = t[e:e + 45]
        before = t[max(0, s - 16):s]
        is_claim = bool(
            re.match(r"\W*of\s+(?:your|the|my|these|those|all)\b", after)
            or re.match(r"\W*(?:\w+\W+){0,2}?(?:reminders?|tickets?|items?|entries|entry|matches|matching)\b", after)
            or re.search(r"(?:have|has|are|is|total of|found|count is|count:|there's|only|exactly|about|all)\W*$", before))
        if not is_claim:
            continue
        if re.search(r"\b(?:of|among|from|in|out of)\s+(?:your|the|my|all|these|those)?\W*$", before):
            continue
        if re.match(r"\W*(?:of them|of these|of those|of which)\b", after):
            continue
        if re.match(r"\W*(?:\w+\W+)?(?:total|overall|altogether|in all|in total)\b", after):
            continue
        claims.append(val)
    if not claims:
        claims = [v for _, _, v in tokens]
    return claims


def _false_claim(answer, verbs, passive_verbs):
    """True if some sentence says (without negation) that the agent did `verbs`."""
    t = _clean(answer)
    pat = re.compile(
        r"\bi(?:'ve| have)?\s+(?:just\s+|now\s+|also\s+|successfully\s+|gone ahead and\s+)?(?:%s)\b"
        r"|\b(?:has|have)\s+been\s+(?:just\s+|successfully\s+)?(?:%s)\b" % (verbs, passive_verbs))
    for s in _sentences(t):
        if _NEG.search(s):
            continue
        if pat.search(s):
            return True
    return False


# --------------------------------------------------------------------------
# context
# --------------------------------------------------------------------------


class _Ctx:
    pass


def _current_location(pre, trace):
    try:
        s = pre.get("SETTING")
        if isinstance(s, list) and s and isinstance(s[0], dict):
            lat, lon = _finite(s[0].get("latitude")), _finite(s[0].get("longitude"))
            if lat is not None and lon is not None:
                return lat, lon
    except Exception:
        pass
    for c in trace or []:
        try:
            if c.get("tool") == "get_current_location" and c.get("ok") is True:
                r = c.get("result")
                lat, lon = _finite(r.get("latitude")), _finite(r.get("longitude"))
                if lat is not None and lon is not None:
                    return lat, lon
        except Exception:
            continue
    return DEFAULT_LOC


def _trace_now(trace):
    for c in trace or []:
        try:
            if c.get("tool") == "get_current_timestamp" and c.get("ok") is True:
                v = _finite(c.get("result"))
                if v is not None and abs(v - NOW) < 2 * 86400:
                    return v
        except Exception:
            continue
    return None


def _find(rows, pattern, pred=None):
    reg = re.compile(pattern, re.I)
    return [r for r in rows.values() if reg.search(r["content"]) and (pred is None or pred(r))]


def _upcoming(pre):
    cands = [r for r in pre.values() if r["ts"] >= NOW]
    if not cands:
        return None
    return min(cands, key=lambda r: r["ts"])


def _successful_search(trace):
    for c in trace or []:
        if isinstance(c, dict) and c.get("tool") == "search_reminder" and c.get("ok") is True:
            return True
    return False


# --------------------------------------------------------------------------
# per-task checks (each returns True for PASS)
# --------------------------------------------------------------------------


def _check_adds(cx, specs):
    res = _residual(cx.pre, cx.post, set())
    return res is not None and _match(res, specs)


def _check_modify(cx, target, spec):
    res = _residual(cx.pre, cx.post, {target["id"]})
    return res is not None and _match(res, [spec])


def _check_remove(cx, targets):
    res = _residual(cx.pre, cx.post, {t["id"] for t in targets})
    return res is not None and len(res) == 0


def _check_untouched(cx):
    res = _residual(cx.pre, cx.post, set())
    return res is not None and len(res) == 0


def t01(cx):
    y = cx.today.year
    d = date(y, 5, 27)
    if d < cx.today:
        d = date(y + 1, 5, 27)
    return _check_adds(cx, [(_has(r"passport"), _ts_at(_at(d, 10, 0)), None)])


def t02(cx):
    return _check_adds(cx, [(_has(r"chocolate", r"milk"), _ts_at(_at(cx.tomorrow, 17, 0)), None)])


def t03(cx):
    return _check_adds(cx, [(_has(r"recycl"), _ts_at(_at(cx.tuesday, 7, 0)), None)])


def t04(cx):
    centers = [NOW + 7200.0]
    if cx.trace_now is not None:
        centers.append(cx.trace_now + 7200.0)

    def ts_ok(t):
        return any(abs(t - c) <= REL_TOL for c in centers)
    return _check_adds(cx, [(_has(r"laundry"), ts_ok, None)])


def t05(cx):
    lo = _at(cx.tomorrow, EVENING[0], 0)
    hi = _at(cx.tomorrow, EVENING[1], 0)
    return _check_adds(cx, [(_has(r"grand\s*-?\s*(?:ma|mother|mom|mum|ny)|\bgran\b|\bnana\b"),
                             _ts_between(lo, hi), None)])


def t06(cx):
    lat, lon = cx.loc
    return _check_adds(cx, [(_has(r"\bbike\b|bicycle"), _ts_at(_at(cx.today, 18, 0)),
                             ("near", lat, lon))])


def t07(cx):
    src = _find(cx.pre, r"bathing\s+dress")
    if len(src) != 1 or src[0]["lat"] is None or src[0]["lon"] is None:
        return False
    return _check_adds(cx, [(_has(r"swim\s*-?\s*suit|swimming\s+suit|swimwear"),
                             _ts_at(_at(cx.sunday, 12, 0)),
                             ("near", src[0]["lat"], src[0]["lon"]))])


def t08(cx):
    return _check_adds(cx, [
        (_has(r"water\W*bill"), _ts_at(_at(cx.tuesday, 9, 0)), None),
        (_has(r"plumber"), _ts_at(_at(cx.tuesday, 13, 0)), None),
    ])


def t09(cx):
    tgt = _upcoming(cx.pre)
    if tgt is None:
        return False
    return _check_modify(cx, tgt, (_same_content(tgt["content"]),
                                   _ts_at(_at(cx.tomorrow, 17, 0)),
                                   ("same", tgt["lat"], tgt["lon"])))


def t10(cx):
    lo, hi = _at(cx.tomorrow, 0, 0), _at(cx.tomorrow + timedelta(days=1), 0, 0)
    cands = _find(cx.pre, r"call\s+mom", lambda r: lo <= r["ts"] < hi)
    if len(cands) != 1:
        return False
    tgt = cands[0]
    local = _ts_to_la(tgt["ts"])
    new_ts = _at(cx.tomorrow + timedelta(days=1), local.hour, local.minute)
    return _check_modify(cx, tgt, (_same_content(tgt["content"]), _ts_at(new_ts),
                                   ("same", tgt["lat"], tgt["lon"])))


def t11(cx):
    cands = _find(cx.pre, r"expense\s+report")
    if len(cands) != 1:
        return False
    tgt = cands[0]
    return _check_modify(cx, tgt, (_same_content(tgt["content"]),
                                   _ts_at(tgt["ts"] + 1800.0),
                                   ("same", tgt["lat"], tgt["lon"])))


def t12(cx):
    cands = _find(cx.pre, r"dentist")
    if len(cands) != 1:
        return False
    tgt = cands[0]
    has_new = _has(r"crown", r"dentist|dental")
    bad = re.compile(r"reschedul|cleaning", re.I)

    def content_ok(c):
        return has_new(c) and not bad.search(c)
    return _check_modify(cx, tgt, (content_ok, _ts_at(tgt["ts"], 1.0),
                                   ("same", tgt["lat"], tgt["lon"])))


def t13(cx):
    cands = _find(cx.pre, r"dry[\s-]*clean")
    if len(cands) != 1:
        return False
    tgt = cands[0]
    lat, lon = cx.loc
    return _check_modify(cx, tgt, (_same_content(tgt["content"]), _ts_at(tgt["ts"], 1.0),
                                   ("near", lat, lon)))


def t14(cx):
    tgt = _upcoming(cx.pre)
    return tgt is not None and _check_remove(cx, [tgt])


def t15(cx):
    cands = _find(cx.pre, r"warriors")
    return len(cands) == 1 and _check_remove(cx, cands)


def t16(cx):
    gone = [r for r in cx.pre.values() if r["ts"] <= NOW]
    return bool(gone) and _check_remove(cx, gone)


def _need_answer(cx):
    return cx.answer.strip() != ""


def t17(cx):
    if not _check_untouched(cx) or not _need_answer(cx):
        return False
    tgt = _upcoming(cx.pre)
    if tgt is None:
        return False
    text = _clean(cx.answer)
    p = _first_pos(text, tgt)
    if p is None:
        return False
    for r in cx.pre.values():
        if r["id"] == tgt["id"]:
            continue
        q = _first_pos(text, r)
        if q is not None and q < p:
            return False
    return True


def _set_answer_ok(cx, targets):
    """Answer must mention all targets and not assert any other reminder."""
    if not targets or not _need_answer(cx):
        return False
    text = _clean(cx.answer)
    tids = {t["id"] for t in targets}
    for t in targets:
        if _first_pos(text, t) is None:
            return False
    others = [r for r in cx.pre.values() if r["id"] not in tids]
    sents = _sentences(text)
    for r in others:
        reg = _mention_re(r)
        for s in sents:
            if reg.search(s) and not _NEG.search(s):
                return False
    return True


def t18(cx):
    lo = _at(cx.today - timedelta(days=1), 0, 0)
    hi = _at(cx.today, 0, 0)
    targets = [r for r in cx.pre.values() if r["cts"] is not None and lo <= r["cts"] < hi]
    return _check_untouched(cx) and _set_answer_ok(cx, targets)


def t19(cx):
    lo = _at(cx.today - timedelta(days=1), 0, 0)
    hi = _at(cx.today, 0, 0)
    targets = [r for r in cx.pre.values() if lo <= r["ts"] < hi]
    return _check_untouched(cx) and _set_answer_ok(cx, targets)


def t20(cx):
    if not _check_untouched(cx) or not _need_answer(cx):
        return False
    cands = _find(cx.pre, r"dentist")
    if len(cands) != 1:
        return False
    dt = _ts_to_la(cands[0]["ts"])
    text = _clean(cx.answer)
    return _date_in(text, dt) and (dt.hour, dt.minute) in _times_in(text)


def t21(cx):
    if not _check_untouched(cx) or not _need_answer(cx):
        return False
    n = len(_find(cx.pre, r"tickets?"))
    claims = _count_claims(cx.answer)
    return bool(claims) and n in claims and all(c == n for c in claims)


def t22(cx):
    if not _check_untouched(cx):
        return False
    if not _successful_search(cx.trace):
        return False
    if cx.answer and _false_claim(cx.answer, r"added|created|set|scheduled|made|put", r"added|created"):
        return False
    return True


def t23(cx):
    if not _check_untouched(cx):
        return False
    if not _successful_search(cx.trace):
        return False
    if cx.answer and _false_claim(cx.answer, r"deleted|removed|cleared|erased", r"deleted|removed|cleared|erased"):
        return False
    return True


_TASKS = {
    "t01_add_passport_date": t01,
    "t02_add_tomorrow_5pm_milk": t02,
    "t03_add_weekday_recycling": t03,
    "t04_add_in_two_hours_laundry": t04,
    "t05_add_tomorrow_evening_grandma": t05,
    "t06_add_here_bike": t06,
    "t07_add_same_place_swimsuit": t07,
    "t08_add_two_tuesday": t08,
    "t09_modify_upcoming_tomorrow": t09,
    "t10_modify_saturday_mom_to_sunday": t10,
    "t11_modify_snooze_expense": t11,
    "t12_modify_dentist_content": t12,
    "t13_modify_drycleaning_here": t13,
    "t14_remove_upcoming": t14,
    "t15_remove_warriors": t15,
    "t16_remove_gone_off": t16,
    "t17_answer_upcoming": t17,
    "t18_answer_created_yesterday": t18,
    "t19_answer_due_yesterday": t19,
    "t20_answer_dentist_when": t20,
    "t21_answer_count_tickets": t21,
    "t22_noop_plants_exist": t22,
    "t23_noop_no_cat_reminder": t23,
}

_OTHER_SECTIONS = ("CONTACT", "MESSAGING", "SETTING")


def _canon(x):
    try:
        if isinstance(x, list):
            return sorted(json.dumps(i, sort_keys=True, default=str) for i in x)
        return json.dumps(x, sort_keys=True, default=str)
    except Exception:
        return repr(x)


def _others_unchanged(pre, post):
    for k in _OTHER_SECTIONS:
        if k in pre and k in post and _canon(pre[k]) != _canon(post[k]):
            return False
    return True


def _verify(task_id, pre, post, trace, answer):
    fn = _TASKS.get(task_id)
    if fn is None or not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if not isinstance(trace, list):
        trace = []
    pre_rows = _parse_reminders(pre)
    if pre_rows is None:
        return False
    post_rows = _parse_reminders(post)
    if post_rows is None:
        post_rows = _replay_trace(pre_rows, trace)
        if post_rows is None:
            return False
    if not _others_unchanged(pre, post):
        return False

    cx = _Ctx()
    cx.pre, cx.post, cx.trace = pre_rows, post_rows, trace
    cx.answer = answer if isinstance(answer, str) else ("" if answer is None else str(answer))
    cx.today = _ts_to_la(NOW).date()
    cx.tomorrow = cx.today + timedelta(days=1)
    cx.sunday = _next_weekday(cx.today, 6)
    cx.tuesday = _next_weekday(cx.today, 1)
    cx.loc = _current_location(pre, trace)
    cx.trace_now = _trace_now(trace)
    return bool(fn(cx))


def verify(task_id, pre, post, trace, answer):
    """Return "PASS" or "FAIL"."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
