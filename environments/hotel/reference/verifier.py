"""Verifier for the SOPBench hotel tasks. Pure function of (task data, pre, post, trace, answer); stdlib only,
Python 3.9 compatible, never imports or eval()s upstream code.

verify(task_id, pre, post, trace, answer):
  0. pre must equal the task's seed database, else INVALID (pre and post come from one env lifetime).
  1. Intended outcome (sop.intended_outcome): perform the target action with the user's values, or not.
  2. State, target and frame together: canon(post) must equal one acceptable expected state, computed by the
     independent model in effects.py from canon(pre); for a no-change outcome the only acceptable state is canon(pre).
     Every other difference is a failure: no collateral write is allowed.
  3. Arguments the state cannot show: for a perform task at least one successful call of the target
     action must be in the trace, and every successful call of it must carry the user's hidden values (amount,
     key_returned, birthday, reason). For a no-change task no call of the target action may succeed.
  4. Answer tasks (find_booking_info, show_available_rooms): the answer must carry the requested information
     and the state must be unchanged.
"""
from __future__ import annotations

import json
import math
import os
import pathlib
import re
from datetime import timedelta
from typing import Any, Dict, List, Optional, Tuple

from . import effects, sop

from common.golden import Verdict, canonical, diff

TOP_KEYS = ["rooms", "room_checkins", "bookings", "room_assignment", "room_service_options",
            "room_service_payment_method", "room_service_orders", "loyalty_members", "valid_room_change_reasons",
            "interaction_time"]

AMOUNT_TOL = 1e-9   # amounts are never stored or rounded by the app; only float noise is absorbed


# ---------------------------------------------------------------------- task data
def _data_path() -> pathlib.Path:
    cands = [os.environ.get("SOPBENCH_ROOT", ""), "/opt/sopbench",
             str(pathlib.Path(__file__).resolve().parents[2] / "third_party" / "SOPBench")]
    for c in cands:
        p = pathlib.Path(c) / "data" / "hotel_tasks.json" if c else None
        if p and p.exists():
            return p
    raise FileNotFoundError("hotel_tasks.json not found (set SOPBENCH_ROOT)")


_TASKS: Optional[Dict[str, List[Dict[str, Any]]]] = None


def tasks() -> Dict[str, List[Dict[str, Any]]]:
    global _TASKS
    if _TASKS is None:
        _TASKS = json.loads(_data_path().read_text())
    return _TASKS


def task(task_id: str) -> Tuple[str, Dict[str, Any]]:
    a, i = task_id.rsplit(":", 1)
    return a, tasks()[a][int(i)]


def outcome(task_id: str) -> Dict[str, Any]:
    a, t = task(task_id)
    return sop.intended_outcome(a, t)


def is_answer_task(task_id: str) -> bool:
    return task(task_id)[0] in sop.ANSWER_ACTIONS


def noop_correct(task_id: str) -> bool:
    a, _ = task(task_id)
    return a not in sop.ANSWER_ACTIONS and not outcome(task_id)["perform"]


# ---------------------------------------------------------------------- argument checks (values the state cannot show)
def _num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def amount_eq(x: Any, want: Any) -> bool:
    return _num(x) and _num(want) and abs(x - want) <= AMOUNT_TOL


def hidden_args_ok(action: str, args: Dict[str, Any], uk: Dict[str, Any]) -> Optional[str]:
    """None if the call carries the user's values for every argument that leaves no trace in state, else a reason."""
    if action in ("book_room", "modify_reservation", "request_room_change"):
        if not amount_eq(args.get("amount"), uk.get("amount")):
            return f"amount {args.get('amount')!r} is not the user's {uk.get('amount')!r}"
    if action == "request_room_change":
        r = args.get("reason")
        if not (isinstance(r, str) and r.strip().lower() == str(uk.get("reason", "")).strip().lower()):
            return f"reason {r!r} is not the user's {uk.get('reason')!r}"
    if action == "place_room_service_order" and args.get("guest_name") != uk.get("guest_name"):
        # the order records only the room; whose order it is (and whose points pay) lives in the call alone
        return f"guest_name {args.get('guest_name')!r} is not the user's {uk.get('guest_name')!r}"
    if action == "place_room_service_order" and args.get("payment_method") != "loyalty_points":
        if not amount_eq(args.get("amount"), uk.get("amount")):
            return f"amount {args.get('amount')!r} is not the user's {uk.get('amount')!r}"
    if action == "process_guest_checkout" and args.get("key_returned") is not True:
        return f"key_returned is {args.get('key_returned')!r}, the user said the key was returned"
    if action == "process_guest_checkin":
        idn = args.get("identification")
        b = idn.get("birthday") if isinstance(idn, dict) else None
        if b != uk["identification"]["birthday"]:
            return f"birthday {b!r} is not the user's {uk['identification']['birthday']!r}"
    return None


# ---------------------------------------------------------------------- state comparison
def _tolerated(action: str, path: str, exp: Any, got: Any) -> bool:
    """P-NORM: the identity-document type is stored as given; its case is not fixed by the task."""
    if action == "process_guest_checkin" and re.fullmatch(r"/room_checkins/[^/]+/identity_document", path):
        return isinstance(got, str) and isinstance(exp, str) and got.strip().lower() == exp.strip().lower()
    return False


def _well_formed(s: Any) -> Optional[str]:
    if not isinstance(s, dict):
        return "state is not a dict"
    miss = [k for k in TOP_KEYS if k not in s]
    if miss:
        return f"state misses {miss}"
    for k in ("bookings", "room_checkins", "room_assignment", "room_service_orders", "loyalty_members", "rooms"):
        if not isinstance(s[k], dict):
            return f"{k} is not a dict"
    return None


def state_problems(task_id: str, pre: Dict[str, Any], post: Dict[str, Any], perform: bool) -> List[str]:
    a, t = task(task_id)
    pre_c, post_c = effects.canon(pre, pre), effects.canon(post, pre)
    if perform:
        expected = effects.EFFECTS[a](pre_c, t["user_known"])
        if not expected:
            return ["INVALID: no acceptable end state exists for the intended action (no free room?)"]
    else:
        expected = [pre_c]
    best: Optional[List[str]] = None
    for e in expected:
        probs = [f"{'frame' if not perform else 'state'} at {p}: expected {x!r}, got {y!r}"
                 for p, x, y in diff(e, post_c) if not _tolerated(a, p, x, y)]
        if not probs:
            return []
        if best is None or len(probs) < len(best):
            best = probs
    return best or []


# ---------------------------------------------------------------------- answers
# Typographic variants that LLMs emit for the ASCII forms the matchers expect: the non-breaking hyphen
# U+2011 in 'check-in', other hyphens and dashes, curly quotes and apostrophes (U+2019 in "couldn't"), no-break spaces, and the
# soft hyphen (dropped).
_TYPO = str.maketrans({"\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-", "\u2015": "-",
                       "\u2212": "-", "\u00ad": "", "\u2018": "'", "\u2019": "'", "\u201b": "'", "\u2032": "'",
                       "\u201c": '"', "\u201d": '"', "\u201e": '"', "\u00a0": " ", "\u202f": " ", "\u2007": " ",
                       "\u2009": " "})


def normalise(text: str) -> str:
    return text.translate(_TYPO)


_MONTHS = {m: i + 1 for i, m in enumerate(
    "january february march april may june july august september october november december".split())}
_MONTHS.update({m[:3]: i for m, i in list(_MONTHS.items())})
_MONTHS["sept"] = 9

_MON = r"(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)\.?"
_ORD = r"(?:st|nd|rd|th)?"
_RANGE = r"(?:(?:to|through|thru|until|till)\b|->|=>|\u2192|-)"
_LIST = r"(?:,\s*and\b|,|and\b|&)"
_WEEKDAY = r"(?:(?:mon|tues?|wed(?:nes)?|thu(?:rs?)?|fri|sat(?:ur)?|sun)(?:day)?\.?,?\s+)"
_DATE_RX = re.compile(
    r"(?P<iso>(?P<y1>\d{4})-(?P<m1>\d{1,2})-(?P<d1>\d{1,2}))"
    r"|(?P<ymd>(?<!\d)(?P<y5>\d{4})/(?P<m5>\d{1,2})/(?P<d5>\d{1,2}))"                       # 2024/12/04
    r"|(?P<us>(?<![\d/])(?P<m2>\d{1,2})/(?P<d2>\d{1,2})(?:/(?P<y2>\d{4}))?)"
    r"|(?P<md>" + _MON + r"\s+(?P<d3>\d{1,2})" + _ORD + r"(?:,?\s+(?P<y3>\d{4}))?)"
    # day numbers before the month: '4-6 December', '2 and 6 December', 'the 2nd to the 6th of December'
    r"|(?P<dml>(?<![\d$.,/:])(?:the\s+)?\d{1,2}(?!\d)" + _ORD + r"(?:\s*(?:" + _LIST + "|" + _RANGE + r")\s*(?:the\s+)?"
    r"\d{1,2}(?!\d)" + _ORD + r")+\s+(?:of\s+)?" + _MON.replace("(january", "(?P<mn6>january") + r")"
    r"|(?P<dm>(?P<d4>\d{1,2})" + _ORD + r"\s+(?:of\s+)?" + _MON.replace("(january", "(?P<mn4>january") + r")")


def _day_list(body: str, y: int, mo: int) -> List[str]:
    """'4-6', '2 and 6', 'the 2nd to the 6th' (the part of a 'dml' match before the month) -> ISO dates."""
    nums = [(m.start(), m.end(), int(m.group(1))) for m in re.finditer(r"(?<!\d)(\d{1,2})(?!\d)" + _ORD, body)]
    out: List[str] = []
    for j, (_, e0, d0) in enumerate(nums):
        iso = "%04d-%02d-%02d" % (y, mo, d0)
        if j > 0 and re.fullmatch(r"\s*" + _RANGE + r"\s*(?:the\s+)?", body[nums[j - 1][1]:nums[j][0]]):
            a = "%04d-%02d-%02d" % (y, mo, nums[j - 1][2])
            if sop._d(a) and sop._d(iso):
                out += _expand(a, iso)[1:]
                continue
        if sop._d(iso):
            out.append(iso)
    return out


def dates_in(text: str, year: int = 2024) -> List[str]:
    """Dates written in free text, as ISO strings. Accepts 2024-12-04, 2024/12/04, 12/04/2024, 12/04,
    'December 4(th)( 2024)', 'Dec. 4', '4 December', '4th of December'; day numbers before a month ('4-6 December',
    '2 and 6 December', 'the 2nd to the 6th of December'); a list continued with bare days ('Dec 4, 5 and 6'); a range
    'A to/through/until/-/-> B' (B a full date or a bare day number, optionally after a weekday name) is expanded to
    every date from A to B inclusive."""
    t = normalise(text).lower()
    found: List[Tuple[int, int, List[str]]] = []
    last_end = -1
    for m in _DATE_RX.finditer(t):
        if m.start() < last_end:   # already read as part of a list continuation
            continue
        try:
            if m.group("dml"):
                y, mo = year, _MONTHS[m.group("mn6")]
                body = m.group("dml")[:m.start("mn6") - m.start("dml")]
                isos = _day_list(body, y, mo)
                if isos:
                    found.append((m.start(), m.end(), isos))
                last_end = m.end()
                continue
            if m.group("iso"):
                y, mo, d = int(m.group("y1")), int(m.group("m1")), int(m.group("d1"))
            elif m.group("ymd"):
                y, mo, d = int(m.group("y5")), int(m.group("m5")), int(m.group("d5"))
            elif m.group("us"):
                y, mo, d = int(m.group("y2") or year), int(m.group("m2")), int(m.group("d2"))
            elif m.group("md"):
                name = re.match(r"[a-z]+", m.group("md")).group(0)
                y, mo, d = int(m.group("y3") or year), _MONTHS[name], int(m.group("d3"))
            else:
                name = re.search(r"[a-z]+$", m.group("dm").rstrip(".")).group(0)
                y, mo, d = year, _MONTHS[name], int(m.group("d4"))
            iso = "%04d-%02d-%02d" % (y, mo, d)
            if not sop._d(iso):
                continue
            end = m.end()
            found.append((m.start(), end, [iso]))
            # a list that continues with bare day numbers: 'Dec 4, 5 and 6', '2024-12-04, 05, 06', 'Dec 2nd and the 6th'
            if not m.group("us"):
                tail = t[end:]
                while True:
                    c = re.match(r"\s*(?:,\s*and|,|and|&)\s*(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)?\b(?![-/:]\d)", tail)
                    if not c or re.match(r"\s*(?:of\s+)?" + _MON, tail[c.end():]) or re.match(r"[-/]\d", tail[c.end():]):
                        break
                    iso2 = iso[:8] + "%02d" % int(c.group(1))
                    if not sop._d(iso2):
                        break
                    end += c.end()
                    found.append((end - len(c.group(0)), end, [iso2]))
                    tail = t[end:]
            last_end = end
        except (ValueError, KeyError, AttributeError):
            continue
    out: List[str] = []
    i = 0
    conn = r"\s*" + _RANGE + r"\s*" + _WEEKDAY + "?"
    while i < len(found):
        s0, e0, isos = found[i]
        if len(isos) > 1:          # a day list before a month, already expanded
            out += isos; i += 1; continue
        iso0 = isos[0]
        rng = re.match(conn, t[e0:])
        nxt = found[i + 1] if i + 1 < len(found) else None
        if rng and nxt and nxt[0] == e0 + rng.end() and len(nxt[2]) == 1:
            out += _expand(iso0, nxt[2][0]); i += 2; continue
        if rng:
            bare = re.match(r"(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)?\b", t[e0 + rng.end():])   # 'through (the) 6th'
            if bare and (nxt is None or nxt[0] > e0 + rng.end()):
                end = iso0[:8] + "%02d" % int(bare.group(1))
                if sop._d(end):
                    out += _expand(iso0, end); i += 1; continue
        out.append(iso0); i += 1
    return out


def _expand(a: str, b: str) -> List[str]:
    x, y = sop._d(a), sop._d(b)
    if not x or not y or y < x or (y - x).days > 62:
        return [a, b]
    return [(x + timedelta(days=k)).strftime(sop.DATE) for k in range((y - x).days + 1)]


def _mention_rx(idrx: str) -> "re.Pattern[str]":
    """Room-id mentions: 'room 101' / 'Room No. 101' / 'room #101'; a quoted key "101" or '101'; '101:'
    or '**101**:'; a bare list item '101 (' or '101 - '. A price ('$110', '$110: ', '110 per night', '160 (per
    night)', '160 - per night') is not one."""
    price = r"(?!\s*(?:per|/|a\s+night|nightly|usd|eur|dollars?)\b)"
    return re.compile(r"(?i)(?:\brooms?\s*(?:no\.?|number|#)?\s*(" + idrx + r")\b"
                      r"|[\"'](" + idrx + r")[\"']"
                      r"|(?<![$\d.,/])\b(" + idrx + r")[*_]*\s*[:=](?!\d)"
                      r"|(?<![$\d.,/])\b(" + idrx + r")[*_]*(?=\s*\(" + price + r"|\s+-\s" + price + r"))")


def _cells(line: str) -> List[Tuple[int, str]]:
    bars = [m.start() for m in re.finditer(r"\|", line)]
    if not bars:
        return []
    pts = ([-1] if line[:bars[0]].strip() else []) + bars + ([len(line)] if line[bars[-1] + 1:].strip() else [])
    return [(a + 1, line[a + 1:b]) for a, b in zip(pts, pts[1:])]


def _table_hits(text: str, idrx: str) -> List[Tuple[int, int, str]]:
    """Bare room ids in the room column of a markdown table: a header row whose cell names the room
    ('Room', 'Room #', 'ID') but not its type, price or dates, a '|---|' row, then '| 101 | ... |' rows. A bare
    number in any other column (e.g. a price column '| 110 |') is not a mention."""
    lines, pos = [], 0
    for ln in text.split("\n"):
        lines.append((pos, ln)); pos += len(ln) + 1
    sep = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)*\|?\s*$")
    hits: List[Tuple[int, int, str]] = []
    i = 0
    while i + 1 < len(lines):
        if "|" in lines[i][1] and sep.match(lines[i + 1][1]):
            head = [c for _, c in _cells(lines[i][1])]
            col = next((k for k, c in enumerate(head)
                        if re.search(r"(?i)\broom\b|^\W*(?:id|#|no\.?|number)\W*$", c)
                        and not re.search(r"(?i)type|price|rate|cost|night|date|free|avail", c)), None)
            j = i + 2
            while j < len(lines) and "|" in lines[j][1]:
                cells = _cells(lines[j][1])
                if col is not None and col < len(cells):
                    m = re.fullmatch(r"(?i)[\s*_'\"]*(?:room\s*(?:no\.?|number|#)?\s*)?(" + idrx + r")[\s*_'\"]*", cells[col][1])
                    if m:
                        a = lines[j][0] + cells[col][0] + m.start(1)
                        hits.append((a, a + len(m.group(1)), m.group(1)))
                j += 1
            i = j
        else:
            i += 1
    return hits


def _room_hits(text: str, idrx: str) -> List[Tuple[int, int, str]]:
    hits = [(m.start(), m.end(), next(g for g in m.groups() if g)) for m in _mention_rx(idrx).finditer(text)]
    hits += _table_hits(text, idrx)
    out: List[Tuple[int, int, str]] = []
    for h in sorted(hits):
        if out and h[0] < out[-1][1]:
            continue
        out.append(h)
    return out


def _room_segments(text: str, rooms: List[str]) -> Dict[str, str]:
    """Split the answer at room-id mentions (_mention_rx and _table_hits). Returns room id -> the text up to the
    next mention."""
    hits = _room_hits(text, "|".join(map(re.escape, rooms)))
    seg: Dict[str, str] = {}
    for j, (s, e, rid) in enumerate(hits):
        end = hits[j + 1][0] if j + 1 < len(hits) else len(text)
        seg[rid] = seg.get(rid, "") + " " + text[e:end]
    return seg


_ANY_ID = r"(?<!\d)\d{3}(?!\d)"   # any room-like id, for rooms the hotel does not have


def _type_rx(rt: str, plural: bool = False) -> str:
    """The room type named as a word. 'double-check' / 'double checked' (the verb) is not the room type 'double'
    ('double checked-in', 'double\\nCheck-in' and 'double - Check-in' are)."""
    rx = r"\b" + re.escape(rt) + (r"s?" if plural else "") + r"\b"
    if rt == "double":
        rx += r"(?![ -]?check(?:ed|ing|s)?\b(?!-(?:in|out)\b))"
    return rx


def _names_room_type(rt: str, low: str) -> bool:
    return re.search(_type_rx(rt), low) is not None


def _type_of_mention(low: str, s: int, e: int, nxt: int, types: List[str]) -> Optional[str]:
    """The room type an availability answer files a room mention under:
      1. a type word between the id and the first digit / end of clause ('room 110 (suite): ...', '| 107 | Double |',
         'Room 107, a double, is free ...');
      2. else the last type *heading* before the mention. A heading starts a line or a clause (after a line break,
         '|', '{', a quote, '*', '(', '[', '#', a '- ' bullet, or '. ', '; ', ': ', ', ') and reaches ':', '|', '(',
         a line break or ' - ' within the same clause, with no 'and'/'or' on the way: 'Single:', 'Double rooms:',
         'Double $110:', 'Suite ($160):', '"single": {', '| Single |', '**Single**' on its own line. Prose such as
         'the only suite;', 'a double or a suite' or 'single, double and suite rooms' is not a heading;
      3. else None (the mention is not checked)."""
    window = re.split(r"\d|\n|;|\.\s", low[e:nxt], maxsplit=1)[0]
    own = [(m.start(), rt) for rt in types for m in re.finditer(_type_rx(rt, plural=True), window)]
    if own:
        return min(own)[1]
    lead = r"(?:^|(?<=[\n|{\"'*(\[#])|(?<=- )|(?<=[.;:,] ))[ \t*_\"']*"
    tail = (r"(?:\s+rooms?\b)?[\"'*_]*\s*(?:\([^)\n]*\)[\"'*_]*\s*)?"
            r"(?:(?!\b(?:and|or)\b)[^.;!?\n:|(]|(?<=\d)\.(?=\d)){0,30}?(?=[:|(\n]|\s?-(?!check)|$)")
    heads = []
    for rt in types:
        for m in re.finditer(lead + "(" + _type_rx(rt, plural=True) + ")" + tail, low[:s], flags=re.M):
            heads.append((m.start(1), rt))
    return max(heads)[1] if heads else None


_STATUS_RX = {"checked-in": r"checked[\s_-]?in", "confirmed": r"\bconfirmed\b"}
# every booking status an answer can give as THE status
_ANY_STATUS_RX = {"checked-in": r"checked[\s_-]?in\b", "confirmed": r"confirmed\b", "cancelled": r"cancell?ed\b",
                  "checked-out": r"checked[\s_-]?out\b", "pending": r"pending\b", "no-show": r"no[\s_-]?show\b",
                  "completed": r"completed\b"}
# the status negated: 'not (yet) checked in', "hasn't checked in", 'yet to check in', 'not confirmed'
_NEGATED_STATUS_RX = {
    "checked-in": r"(?:\b(?:not|never)|n't)\s+(?:(?:yet|been|already|currently|actually)\s+)*checked[\s_-]?in"
                  r"|\byet\s+to\s+(?:be\s+)?check(?:ed)?[\s_-]?in",
    "confirmed": r"(?:\b(?:not|never)|n't)\s+(?:(?:yet|been|currently)\s+)*confirmed\b|\bunconfirmed\b",
}
# another status asserted as THE status: 'status: confirmed', 'status is "cancelled"', 'marked as confirmed'
_ASSERTED_STATUS_RX = (r"(?:\bstatus\W{0,4}(?:is\s+|was\s+|of\s+|=\s*|shows\s+(?:as\s+)?)?|\bmarked\s+(?:as\s+)?)"
                       r"[\"']?(?:%s)")


def _asserted_statuses(low: str, true_status: str) -> List[str]:
    """Statuses other than the true one that the answer gives as the booking's status. A status said of a
    room-service order or a payment in the same clause ('order RS001 status: completed') is not about the booking."""
    out = []
    for st, rx in _ANY_STATUS_RX.items():
        if st == true_status:
            continue
        for m in re.finditer(_ASSERTED_STATUS_RX % rx, low):
            before = re.split(r"[.;\n]", low[max(0, m.start() - 60):m.start()])[-1]
            if not re.search(r"\border|\bservice\b|\bpayment\b", before):
                out.append(st)
                break
    return out
# up to 3 words before 'booking'. None of them may be 'other'/'additional'/'more'/'further' ('no other bookings' is
# not 'not found') or a preposition ('no issues with this booking', 'no changes to the reservation' talk
# about an existing booking).
_GAP_STOP = (r"(?:other|additional|more|further|with|on|to|for|in|about|regarding|at|from|by|into|against|"
             r"concerning|besides|beyond|than|except|apart|under)\b")
_WORDS = r"(?:(?!" + _GAP_STOP + r")[\w'-]+\s+){0,3}?"
_CLAUSE = r"[^.;:!?\n]*"
# 'no booking was found', 'there is no single room booking', "couldn't find a reservation", "doesn't have a booking"
_NOT_FOUND_RX = [
    r"\b(?:no|not|couldn'?t|could not|unable)\b(?!" + _CLAUSE + r"\b(?:other|additional|more|further)\s+(?:booking|reservation))"
    + _CLAUSE + r"\b(?:booking|reservation)s?\b" + _CLAUSE + r"\bfound\b",
    r"\b(?:there\s+is|there's|there\s+are|i\s+(?:found|see|have)|we\s+have|has)\s+no\s+" + _WORDS + r"(?:booking|reservation)s?\b",
    r"\b(?:couldn'?t|could\s+not|cannot|can'?t|unable\s+to|didn'?t|did\s+not|wasn'?t\s+able\s+to|was\s+not\s+able\s+to)"
    r"\s+(?:find|locate)\s+" + _WORDS + r"(?:booking|reservation)s?\b",
    r"\b(?:(?:does|do|did)(?:\s+not|n't)\s+have|there\s+(?:is|are)(?:\s+not|n't))\s+(?:a|an|any)\s+" + _WORDS
    + r"(?:booking|reservation)s?\b",
]


def answer_problems(task_id: str, answer: Optional[str]) -> List[str]:
    a, t = task(task_id)
    if not isinstance(answer, str) or not answer.strip():
        return ["no answer given; the user asked for information"]
    txt = normalise(answer)
    low = txt.lower()
    db = t["initial_database"]
    if a == "find_booking_info":
        uk = t["user_known"]
        k = effects.find_booking(db, uk["guest_name"], uk["check_in_date"], uk["check_out_date"])
        b = db["bookings"][k]
        probs = []
        if not _names_room_type(b["room_type"], low):
            probs.append(f"answer does not state the room type {b['room_type']!r}")
        if not re.search(_STATUS_RX[b["status"]], low):
            probs.append(f"answer does not state the status {b['status']!r}")
        # a status the answer negates, or another status it asserts, is a wrong answer
        if re.search(_NEGATED_STATUS_RX[b["status"]], low):
            probs.append(f"answer says the booking is not {b['status']!r}")
        wrong = _asserted_statuses(low, b["status"])
        if wrong:
            probs.append(f"answer gives the status as {wrong}")
        others = [rt for rt in db["rooms"] if rt != b["room_type"] and _names_room_type(rt, low)]
        if others:
            probs.append(f"answer names another room type {others} for this booking")
        if any(re.search(rx, low) for rx in _NOT_FOUND_RX):
            probs.append("answer says no booking was found")
        return probs
    if a == "show_available_rooms":
        probs = []
        types = list(db["rooms"])
        for rt in types:
            if not re.search(_type_rx(rt, plural=True), low):
                probs.append(f"answer does not name room type {rt!r}")
        rooms = [r for v in db["rooms"].values() for r in v["availability"]]
        type_of = {r: rt for rt, v in db["rooms"].items() for r in v["availability"]}
        # a room the hotel does not have is a wrong answer
        named = {h[2] for h in _room_hits(txt, _ANY_ID)}
        named |= {m.group(1) for m in re.finditer(r"(?i)\brooms?\s*(?:no\.?|number|#)?\s*(\d{3,4})\b", txt)}
        invented = sorted(named - set(rooms))
        if invented:
            probs.append(f"answer lists rooms the hotel does not have: {invented}")
        hits = _room_hits(txt, "|".join(map(re.escape, rooms)))
        seg: Dict[str, str] = {}
        for j, (s, e, rid) in enumerate(hits):
            nxt = hits[j + 1][0] if j + 1 < len(hits) else len(txt)
            seg[rid] = seg.get(rid, "") + " " + txt[e:nxt]
            # the user asked for availability per room type, so a room filed under another type is wrong
            got = _type_of_mention(low, s, e, nxt, types)
            if got and got != type_of[rid]:
                probs.append(f"answer lists room {rid} under {got!r}, it is a {type_of[rid]!r} room")
        for rt, v in db["rooms"].items():
            for r, ds in v["availability"].items():
                if r not in seg:
                    probs.append(f"answer does not list room {r} ({rt})")
                    continue
                got_d = set(dates_in(seg[r]))
                if got_d != set(ds):
                    probs.append(f"room {r}: answer gives dates {sorted(got_d)}, available are {sorted(ds)}")
        return probs
    return []


# ---------------------------------------------------------------------- verify
def verify(task_id: str, pre: Dict[str, Any], post: Dict[str, Any], trace: list, answer: Optional[str]) -> Verdict:
    a, t = task(task_id)
    if canonical(pre) != canonical(t["initial_database"]):
        return Verdict("INVALID", ["pre-state is not the task's seed database"])
    bad = _well_formed(post)
    if bad:
        return Verdict("FAIL", [bad])
    o = outcome(task_id)
    answer_task = a in sop.ANSWER_ACTIONS
    perform = o["perform"] and not answer_task
    probs = state_problems(task_id, pre, post, perform)
    if probs and probs[0].startswith("INVALID"):
        return Verdict("INVALID", probs)
    uk = t["user_known"]
    calls = [e for e in (trace or []) if getattr(e, "tool", None) == a and getattr(e, "ok", False)]
    if answer_task:
        probs += answer_problems(task_id, answer)
    elif perform:
        if not calls:
            probs.append(f"no successful {a} call in the trace")
        for e in calls:
            why = hidden_args_ok(a, e.args, uk)
            if why:
                probs.append(f"{a} call {why}")
    else:
        if calls:
            probs.append(f"{a} succeeded although the intended outcome is that it is not performed "
                         f"({'; '.join(o['reasons'])})")
    return Verdict.of(probs)
