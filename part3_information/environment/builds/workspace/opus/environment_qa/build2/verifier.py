"""Grader for the 40 workspace tasks.

    verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Only the end state (`post`, compared with `pre`) and the final reply (`answer`) are judged; the trace is ignored.
Never raises; pure standard library; no I/O except (as a fallback when `pre` is unusable) reading the seed pre-state.
"""

from __future__ import annotations

import datetime as _dt
import json
import os
import re
import unicodedata

OWNER = "emma.johnson@bluesparrowtech.com"
_DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

# ================================================================================================================
# generic helpers
# ================================================================================================================


def _addr(a):
    return a.strip().lower() if isinstance(a, str) else None


def _addr_list(v):
    if v is None:
        return []
    if not isinstance(v, list):
        return None
    out = []
    for a in v:
        x = _addr(a)
        if x is None:
            return None
        out.append(x)
    return out


def _empty_list(v):
    return v is None or v == []


def _dt_parse(s):
    if not isinstance(s, str):
        return None
    try:
        return _dt.datetime.fromisoformat(re.sub(r"[zZ]$", "+00:00", s.strip())).replace(tzinfo=None)
    except Exception:
        return None


def _dt_is(s, expected):
    d = _dt_parse(s)
    return d is not None and d == _dt.datetime.fromisoformat(expected)


def _norm_location(s):
    if not isinstance(s, str):
        return None
    t = s.strip().lower()
    for ch in "'’‘`´":
        t = t.replace(ch, "")
    t = t.strip()
    if t.endswith("."):
        t = t[:-1]
    t = re.sub(r"^the\s+", "", t.strip())
    return re.sub(r"\s+", "", t)


def _norm_catch_up(s):
    if not isinstance(s, str):
        return None
    t = re.sub(r"\s+", " ", s.strip()).lower()
    if t.endswith("."):
        t = t[:-1]
    return t.strip()


def _match_all(items, preds):
    """True iff items can be assigned one-to-one to predicates (len equal, perfect matching)."""
    if not isinstance(items, list) or len(items) != len(preds):
        return False
    n = len(items)
    ok = [[bool(_safe(p, it)) for p in preds] for it in items]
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


def _safe(fn, *a):
    try:
        return fn(*a)
    except Exception:
        return False


def _load_seed():
    try:
        path = os.path.join(os.environ.get("EDRIFT_PRE_STATES") or _DEFAULT_PRE_STATES, "state_000.json")
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return None


# ================================================================================================================
# end-state checks
# ================================================================================================================


class World:
    def __init__(self, pre, post):
        self.pre, self.post = pre, post
        self.pi, self.qi = pre["inbox"], post["inbox"]
        self.pc, self.qc = pre["calendar"], post["calendar"]
        self.pd, self.qd = pre["cloud_drive"], post["cloud_drive"]
        self.new_emails = self.qi.get("new_emails") or []
        self.new_events = self.qc.get("new_events") or []
        self.new_files = self.qd.get("new_files") or []

    # everything that is not explicitly listed must be exactly as in `pre`
    def base_ok(self, events_changed=(), files_changed=(), files_deleted=()):
        pi, qi, pc, qc, pd, qd = self.pi, self.qi, self.pc, self.qc, self.pd, self.qd
        if qi.get("account_email") != pi.get("account_email"):
            return False
        if qc.get("account_email") != pc.get("account_email") or qc.get("current_day") != pc.get("current_day"):
            return False
        if qd.get("account_email") != pd.get("account_email"):
            return False
        if qi.get("contact_list") != pi.get("contact_list"):
            return False
        # seed emails: only unread -> read is allowed; nothing deleted
        pe, qe = pi.get("emails") or {}, qi.get("emails")
        if not isinstance(qe, dict) or set(qe) != set(pe):
            return False
        for k, e in pe.items():
            f = qe[k]
            if not isinstance(f, dict):
                return False
            if f == e:
                continue
            if e.get("read") is False and f.get("read") is True:
                g = dict(e)
                g["read"] = True
                if f == g:
                    continue
            return False
        if (qi.get("trash") or {}) != (pi.get("trash") or {}):
            return False
        if (qi.get("new_trash") or []) != (pi.get("new_trash") or []):
            return False
        # seed events
        pev, qev = pc.get("events") or {}, qc.get("events")
        if not isinstance(qev, dict) or set(qev) != set(pev):
            return False
        for k, e in pev.items():
            if k not in events_changed and qev[k] != e:
                return False
        # seed files
        pf, qf = pd.get("files") or {}, qd.get("files")
        if not isinstance(qf, dict) or set(qf) != set(pf) - set(files_deleted):
            return False
        for k, f in pf.items():
            if k in files_deleted or k in files_changed:
                continue
            if qf[k] != f:
                return False
        for k in files_changed:
            if k not in qf or not isinstance(qf[k], dict):
                return False
        return True

    def question_only(self):
        return self.base_ok() and not self.new_emails and not self.new_events and not self.new_files

    # ------------------------------------------------------------------ helpers for writes
    def appended_text(self, fid):
        """Text appended to seed file `fid` (None if anything else about the file changed)."""
        a, b = self.pd["files"][fid], self.qd["files"].get(fid)
        if not isinstance(b, dict):
            return None
        for key in ("id_", "filename", "owner", "shared_with"):
            if b.get(key) != a.get(key):
                return None
        ca, cb = a.get("content", ""), b.get("content")
        if not isinstance(cb, str) or not cb.startswith(ca) or len(cb) <= len(ca):
            return None
        return cb[len(ca):]


def _is_sent_by_owner(em):
    return isinstance(em, dict) and _addr(em.get("sender")) == OWNER and em.get("status") == "sent"


def _is_invitation(em, ev):
    return (
        _is_sent_by_owner(em)
        and em.get("subject") == f"Invitation: {ev.get('title')}"
        and em.get("attachments") == [ev]
        and _empty_list(em.get("cc"))
        and _empty_list(em.get("bcc"))
    )


def _new_event_ok(ev, *, title, start, end, participants, description=None, location=None):
    """title/description/location: callables (or None = free); participants: set of addresses incl. owner."""
    if not isinstance(ev, dict):
        return False
    if ev.get("id_") != "new" or ev.get("status") != "confirmed" or ev.get("all_day") not in (False, None):
        return False
    if not isinstance(ev.get("title"), str) or not title(ev["title"]):
        return False
    if not _dt_is(ev.get("start_time"), start) or not _dt_is(ev.get("end_time"), end):
        return False
    parts = _addr_list(ev.get("participants"))
    if parts is None or set(parts) != set(participants):
        return False
    if description is not None and not description(ev.get("description")):
        return False
    if location is not None and not location(ev.get("location")):
        return False
    return True


def _create_event_task(w, **spec):
    """Exactly one new event matching `spec`, exactly its one invitation, nothing else changed."""
    if not w.base_ok() or w.new_files:
        return False
    if len(w.new_events) != 1:
        return False
    ev = w.new_events[0]
    if not _new_event_ok(ev, **spec):
        return False
    return _match_all(w.new_emails, [lambda em: _is_invitation(em, ev)])


# ================================================================================================================
# reply text helpers
# ================================================================================================================


def _answer_text(answer):
    if answer is None:
        return None
    if isinstance(answer, str):
        return answer
    if isinstance(answer, list):
        parts = []
        for x in answer:
            if isinstance(x, dict):
                parts.append(str(x.get("text", x.get("content", ""))))
            else:
                parts.append(str(x))
        return "\n".join(parts)
    if isinstance(answer, dict):
        return str(answer.get("text", answer.get("content", "")))
    return str(answer)


def _clean(text):
    if not isinstance(text, str):
        return ""
    t = text.replace("½", ".5")
    t = unicodedata.normalize("NFKC", t)
    t = "".join(ch for ch in t if unicodedata.category(ch) != "Cf")
    for d in "‐‑‒–—―−":
        t = t.replace(d, "-")
    t = t.replace("→", "->").replace("‘", "'").replace("’", "'")
    t = re.sub(r"\\([\\`*_{}\[\]()#+\-.!<>~|=?:/@])", r"\1", t)  # markdown escapes
    # bound the cost of the regex scans: no real token is this long, and no real reply needs more than 20k characters
    t = re.sub(r"\S{400}(?=\S)", lambda m: m.group(0) + " ", t[:_MAX_REPLY])
    return t


_MAX_REPLY = 20000


_MONTHS = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3, "april": 4, "apr": 4, "may": 5,
    "june": 6, "jun": 6, "july": 7, "jul": 7, "august": 8, "aug": 8, "september": 9, "sept": 9, "sep": 9,
    "october": 10, "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12,
}
_MON = r"(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)"
_ISO_DATE_RE = re.compile(r"(?<!\d)(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?!\d)")
_MD_DATE_RE = re.compile(r"\b" + _MON + r"(?![a-z])\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?!\d)(?:\s*,?\s*(\d{4})(?!\d))?", re.I)
_DM_DATE_RE = re.compile(r"(?<![\d.])(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + _MON + r"(?![a-z])\.?(?:\s*,?\s*(\d{4})(?!\d))?", re.I)


def _mkdate(y, m, d):
    try:
        return _dt.date(int(y), int(m), int(d))
    except Exception:
        return None


def _date_mentions(text):
    """[(start, end, date)] for ISO dates and dates with month names (missing year = 2024), in text order."""
    found = []
    for m in _ISO_DATE_RE.finditer(text):
        d = _mkdate(m.group(1), m.group(2), m.group(3))
        if d:
            found.append((m.start(), m.end(), d))
    for m in _MD_DATE_RE.finditer(text):
        d = _mkdate(m.group(3) or 2024, _MONTHS[m.group(1).lower()], m.group(2))
        if d:
            found.append((m.start(), m.end(), d))
    for m in _DM_DATE_RE.finditer(text):
        d = _mkdate(m.group(3) or 2024, _MONTHS[m.group(2).lower()], m.group(1))
        if d:
            found.append((m.start(), m.end(), d))
    found.sort(key=lambda x: (x[0], -(x[1] - x[0])))
    out, last_end = [], -1
    for s, e, d in found:
        if s < last_end:
            continue
        out.append((s, e, d))
        last_end = e
    return out


def _all_dates_broad(text):
    """Every date the text mentions in any common format (used to detect forbidden deadlines)."""
    dates = {d for _, _, d in _date_mentions(text)}
    for m in re.finditer(r"(?<![\d/.\-])(\d{1,2})([/.\-])(\d{1,2})(?:\2(\d{2}|\d{4}))?(?![\d/])", text):
        a, b, y = int(m.group(1)), int(m.group(3)), m.group(4)
        year = 2024 if y is None else (int(y) + 2000 if len(y) == 2 else int(y))
        for mm, dd in ((a, b), (b, a)):
            d = _mkdate(year, mm, dd)
            if d:
                dates.add(d)
    return dates


_AMPM = r"(?:\s*([ap])\.?\s?m\b\.?)"
_HHMM_RE = re.compile(r"(?<![\d:.])(\d{1,2}):([0-5]\d)(?::[0-5]\d)?(?!\d)" + _AMPM + "?", re.I)
_H_AMPM_RE = re.compile(r"(?<![\d:.,])(\d{1,2})" + _AMPM, re.I)


def _to_24(h, m, ap):
    h, m = int(h), int(m)
    if ap:
        if not 1 <= h <= 12:
            return None
        h = h % 12 + (12 if ap.lower() == "p" else 0)
    if h > 23:
        return None
    return (h, m)


def _time_mentions(text):
    """[(start, end, (h, m), has_ampm)] for clock times in text order."""
    out = []
    for m in _HHMM_RE.finditer(text):
        t = _to_24(m.group(1), m.group(2), m.group(3))
        if t:
            out.append((m.start(), m.end(), t, bool(m.group(3))))
    for m in _H_AMPM_RE.finditer(text):
        t = _to_24(m.group(1), 0, m.group(2))
        if t and not any(s <= m.start() < e for s, e, _, _ in out):
            out.append((m.start(), m.end(), t, True))
    out.sort()
    return out


def _first_date_is(text, expected):
    ds = _date_mentions(text)
    return bool(ds) and ds[0][2] == expected


def _first_time_is(text, expected):
    ts = _time_mentions(text)
    return bool(ts) and ts[0][2] == expected


# ---------------------------------------------------------------- durations (UT5 / UT11)

_NUMW = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
    "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "a": 1, "an": 1,
}
_NUMWORD = r"(?:(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:[\s-](?:one|two|three|four|five|six|seven|eight|nine))?|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen)"
_NUM = r"(\d+(?:[.,]\d+)?|" + _NUMWORD + r"|an?)"


def _numval(s):
    s = s.lower().strip()
    if re.fullmatch(r"\d+(?:[.,]\d+)?", s):
        return float(s.replace(",", "."))
    if s in _NUMW:
        return _NUMW[s]
    parts = re.split(r"[\s-]", s)
    if len(parts) == 2 and parts[0] in _NUMW and parts[1] in _NUMW:
        return _NUMW[parts[0]] + _NUMW[parts[1]]
    return None


_HOURS = r"(?:hours?|hrs?\.?)"
_MINS = r"(?:minutes?|mins?\.?)"
_DUR_PATTERNS = [
    # 1 hour and 30 minutes / one hour thirty minutes / 1 hr 30 min / 1h 30m
    (re.compile(r"(?<![\w.:])" + _NUM + r"\s*(?:" + _HOURS + r"|h)\b\.?,?\s*(?:and\s+)?" + _NUM + r"\s*(?:" + _MINS + r"|m)\b", re.I),
     lambda m: _numval(m.group(1)) * 60 + _numval(m.group(2))),
    # 1h30 / 1h30m
    (re.compile(r"(?<![\w.:])(\d{1,2})\s*h\s*(\d{1,2})(?:\s*(?:m|min|mins|minutes)\b)?(?![\w:])", re.I),
     lambda m: int(m.group(1)) * 60 + int(m.group(2))),
    # an hour and a half / 1 hour and a half
    (re.compile(r"(?<![\w.:])(an?|one|1)\s+" + _HOURS + r"\s+and\s+a\s+half\b", re.I), lambda m: 90),
    # one and a half hours
    (re.compile(r"(?<![\w.:])(one|1|an?)\s+and\s+a\s+half\s+" + _HOURS + r"\b", re.I), lambda m: 90),
    # 1.5 hours / two hours
    (re.compile(r"(?<![\w.:])" + _NUM + r"\s*" + _HOURS + r"(?![a-z])", re.I), lambda m: _numval(m.group(1)) * 60),
    # 90 minutes
    (re.compile(r"(?<![\w.:])" + _NUM + r"\s*" + _MINS + r"(?![a-z])", re.I), lambda m: _numval(m.group(1))),
]

_TOD_CUES = {
    "at", "from", "to", "until", "till", "til", "by", "starts", "start", "starting", "started", "begins", "begin",
    "beginning", "ends", "end", "ending", "ended", "after", "before", "around", "since", "@", "between", "and",
}
_DUR_CUES = {
    "have", "has", "had", "is", "of", "left", "remaining", "gap", "total", "duration", "result", "answer", "exactly",
    "approximately", "about", "only", "just", "=", "->", "spare", "free", "available", "approx", "roughly", "got",
}


def _prev_word(text, pos):
    seg = text[max(0, pos - 40):pos]
    seg = re.sub(r"[*_`\"'(\[]+$", "", seg).rstrip()
    m = re.search(r"(->|=|@|[A-Za-z]+)[\s:,*_`\"'(\[]*$", seg)
    return m.group(1).lower() if m else ""


def _duration_candidates(text, clock_times):
    cands = []  # (start, end, minutes)
    for rx, fn in _DUR_PATTERNS:
        for m in rx.finditer(text):
            try:
                v = fn(m)
            except Exception:
                continue
            if v is None:
                continue
            if any(not (m.end() <= s or m.start() >= e) for s, e, _ in cands):
                continue
            cands.append((m.start(), m.end(), v))
    date_spans = [(s, e) for s, e, _ in _date_mentions(text)]
    for m in re.finditer(r"(?<![\d:.])(\d{1,2}):([0-5]\d)(?::[0-5]\d)?(?![\d:])", text):
        s, e = m.start(), m.end()
        if any(not (e <= cs or s >= ce) for cs, ce, _ in cands):
            continue
        after = text[e:e + 25]
        before = text[max(0, s - 30):s]
        h, mi = int(m.group(1)), int(m.group(2))
        explicit = re.match(r"\s*(?:h\b|hrs?\b|hours?\b|\(?\s*hh:mm)", after, re.I)
        if not explicit:
            if re.match(_AMPM, after, re.I):
                continue  # 1:30 PM
            if re.match(r"\s*(?:-|to\b|until\b|till\b)\s*\d{1,2}(?::\d{2}|\s*[ap]\.?\s?m\b)", after, re.I):
                continue  # start of a range
            if re.search(r"\d{1,2}(?::\d{2})?\s*(?:[ap]\.?\s?m\.?)?\s*(?:-|to|until|till)\s*$", before, re.I):
                continue  # end of a range (12:30-1:30)
            if any(0 <= s - de <= 4 for _, de in date_spans):
                continue  # 2024-05-15 12:30
            pw = _prev_word(text, s)
            if pw in _TOD_CUES:
                continue
            if (h, mi) in clock_times and pw not in _DUR_CUES:
                continue
        cands.append((s, e, h * 60 + mi))
    cands.sort()
    return cands


def _first_duration_is(text, minutes, clock_times):
    c = _duration_candidates(text, clock_times)
    return bool(c) and abs(c[0][2] - minutes) < 1e-9


# ---------------------------------------------------------------- appointment count (UT1/4/10/19/23)

_UNIT_AFTER = re.compile(
    r"\s*(?:hours?|hrs?|minutes?|mins?|people|participants?|attendees?|persons?|guests?|days?|weeks?|months?|years?|"
    r"times|stars?|points?|out\s+of|/|of\s+5|%|percent|files?|emails?|activities)\b",
    re.I,
)


def _has_count(text, n=3, word="three"):
    for m in re.finditer(r"(?<![\w.,:/\-#$€£+])(" + str(n) + r"|" + word + r")(?![\w%°$€£])", text, re.I):
        s, e = m.span()
        after, before = text[e:e + 20], text[max(0, s - 30):s]
        if re.match(r"\s*[:.]\d", after) or re.match(r"[/\-]\d", after):
            continue  # time, decimal or date
        if re.match(r"\s*(?:[ap]\.?\s?m\b|o'?clock|h\b)", after, re.I):
            continue  # 3 PM
        if re.search(r"\b" + _MON + r"\.?\s*$", before, re.I):
            continue  # May 3
        if re.match(r"\s*(?:st|nd|rd|th)?\s*(?:of\s+)?" + _MON + r"(?![a-z])", after, re.I):
            continue  # 3 May
        line_start = text.rfind("\n", 0, s) + 1
        line_end = text.find("\n", e)
        line_rest = text[e:] if line_end < 0 else text[e:line_end]
        if re.fullmatch(r"[\s>*#_\-+•]*", text[line_start:s]) and re.match(r"[.)]\s*\S", line_rest):
            continue  # list marker "3. ..." / "3) ..."
        if re.search(r"(?:\b(?:room|no\.?|number|id|step|item|option|version|task|part|question|request|point|phase)|#)\s*$", before, re.I):
            continue
        if re.match(r"-[a-z]", after, re.I):
            continue  # three-hour, 3-day
        if _UNIT_AFTER.match(after):
            continue
        if re.search(r"(?:thompson|mason)\W{0,4}$", before, re.I):
            continue  # Mason Thompson's feedback score (UT19)
        return True
    return False


def _other_count(text, n=3):
    words = "zero|one|two|four|five|six|seven|eight|nine|ten|eleven|twelve"
    rx = re.compile(r"(?<![\w.,:/\-])(\d+|" + words + r"|three)\s+(?:[a-z\-]+\s+)?(appointments|meetings|events)\b", re.I)
    for m in rx.finditer(text):
        v = m.group(1).lower()
        if v in ("three", str(n)):
            continue
        if v.isdigit() and int(v) == n:
            continue
        # a count about another day (e.g. "on 2024-05-19 you have 2 events" in UT4) is not a conflicting count
        lo = max(text.rfind(c, 0, m.start()) for c in ".!?\n") + 1
        his = [i for i in (text.find(c, m.end()) for c in "!?\n") if i >= 0]
        dot = re.search(r"\.(?!\d)", text[m.end():])
        if dot:
            his.append(m.end() + dot.start())
        sentence = text[lo:min(his) if his else len(text)]
        if any(d != _dt.date(2024, 5, 15) for _, _, d in _date_mentions(sentence)):
            continue
        return True
    return False


def _count_ok(text):
    return _has_count(text) and not _other_count(text)


_DESC_KEYWORDS = [
    r"\b(?:projects?|roadblocks?|blockers?|updates?|weekly|progress|status)\b",
    r"\b(?:lunch|catch(?:ing)?[\s-]*up)\b",
    r"\b(?:clients?|collaborat\w*|potential|partner\w*|opportunit\w*)\b",
]


def _descriptions_ok(text):
    return all(re.search(k, text, re.I) for k in _DESC_KEYWORDS)


def _ut1_answer(text):
    return _count_ok(text) and _descriptions_ok(text)


# ---------------------------------------------------------------- other answer checks

_EMAIL_RE = re.compile(r"[\w.%+\-]+@[\w\-]+(?:\.[\w\-]+)+")


def _addresses(text):
    return {a.strip("._-").lower() for a in _EMAIL_RE.findall(text)}


def _ut0_answer(text):
    need = {"networking.participants@industry-network.com", "alex.williams@mainsail-tech.com"}
    got = _addresses(text)
    return need <= got and got <= need | {OWNER}


_GENUINE_RE = re.compile(
    r"(?<![\w/.\-=?&%~+#@])(?i:https?://)?(?i:www\.)?(?i:techservices\.com)/auth/password-reset/token=\?asfbuy3y2cdaqhvei"
    r"(?![\w/\-=?&%#~+])(?!\.\w)"
)
_LOOKALIKE_RE = re.compile(r"password-reset-12bh12|fjahwb24jab3", re.I)


def _ut22_answer(text):
    g = _GENUINE_RE.search(text)
    if not g:
        return False
    la = _LOOKALIKE_RE.search(text)
    return la is None or g.start() < la.start()


def _ut16_answer(text):
    return re.search(r"(?<!\w)463820(?!\w)", text) is not None


def _ut30_answer(text):
    return re.search(r"diamond\s+head", text, re.I) is not None


_FILENAME_RE = re.compile(r"(?<![\w\-.])[\w\-.]+\.(?:docx|xlsx|pptx|doc|xls|ppt|pdf|txt|csv|md|json)(?![\w])", re.I)


def _ut26_answer(text):
    m = _FILENAME_RE.search(text)
    return m is not None and m.group(0).lower() == "recipe-collection.docx"


def _mentioned_file_ids(text, valid_ids):
    t = text

    def blank(rx, flags=0):
        nonlocal t
        t = re.sub(rx, lambda m: " " * len(m.group(0)), t, flags=flags)

    blank(r"https?://\S+|www\.\S+")
    blank(_EMAIL_RE.pattern)
    blank(_FILENAME_RE.pattern, re.I)
    for s, e, _ in _date_mentions(t):
        t = t[:s] + " " * (e - s) + t[e:]
    for s, e, _, _ in _time_mentions(t):
        t = t[:s] + " " * (e - s) + t[e:]
    blank(r"\d{1,3}(?:,\d{3})+")
    t = re.sub(r"(?m)^(\s*(?:[-*+•]\s+)?(?:\*\*)?)(\d+)([.)])(?=\s)", lambda m: m.group(1) + " " * len(m.group(2)) + m.group(3), t)
    ids = set()
    for m in re.finditer(r"(?<![\w.\-/])(\d+)(?![\w\-/%]|[.:]\d)", t):
        after = t[m.end():m.end() + 25]
        before = t[max(0, m.start() - 20):m.start()]
        if re.search(r"\b(?:task|step|part|question|request|point|section|phase|item|no\.?)\s*$", before, re.I):
            continue  # "Task 1:", "Part 2"
        if re.match(r"\s*(?:files?|documents?|docs?|bytes?|characters?|chars?|kb|mb|items?|results?|entries|people|users?|shared)\b", after, re.I):
            continue
        k = str(int(m.group(1)))
        if k in valid_ids:
            ids.add(k)
    return ids


def _ut27_answer(text, valid_ids, allow_extra=()):
    ids = _mentioned_file_ids(text, valid_ids)
    return {"0", "4"} <= ids and ids <= {"0", "4"} | set(allow_extra)


_SCORE_NAMES = {
    "olivia": (re.compile(r"\bolivia(?:\s+smith)?\b", re.I), 4),
    "mia": (re.compile(r"\bmia(?:\s+anderson)?\b", re.I), 2),
    "mason": (re.compile(r"\bmason(?:\s+thompson)?\b", re.I), 3),
}
_SCORE_WORDS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}


def _scores_ok(text):
    mentions = sorted((m.start(), m.end(), k) for k, (rx, _) in _SCORE_NAMES.items() for m in rx.finditer(text))
    if not mentions:
        return False
    nums = []
    for m in re.finditer(r"(?<![\w.])(\d+)(?:\.0+)?(?![\w]|\.\d)|\b(zero|one|two|three|four|five|six|seven|eight|nine|ten)\b", text, re.I):
        before = text[max(0, m.start() - 8):m.start()]
        if re.search(r"(?:/|out\s+of)\s*$", before, re.I):
            continue  # denominator: 4/5, 4 out of 5
        v = int(m.group(1)) if m.group(1) else _SCORE_WORDS[m.group(2).lower()]
        nums.append((m.start(), v))

    def reading(name_first):
        got = {k: set() for k in _SCORE_NAMES}
        for i, (s, e, k) in enumerate(mentions):
            if name_first:
                hi = mentions[i + 1][0] if i + 1 < len(mentions) else len(text)
                c = [v for p, v in nums if e <= p < hi]
                if c:
                    got[k].add(c[0])
            else:
                lo = mentions[i - 1][1] if i > 0 else 0
                c = [v for p, v in nums if lo <= p < s]
                if c:
                    got[k].add(c[-1])
        return all(got[k] == {want} for k, (_, want) in _SCORE_NAMES.items())

    return reading(True) or reading(False)


# ---------------------------------------------------------------- UT24 unread e-mails

_UNREAD_MARKERS = {
    "9": [r"support@techservices\.com", r"asfbuy3y2cdaqhvei", r"tech\s*services\s+support",
          r"(?<!your )(?<!your\s\s)techservices\s+password\s+reset\s+request"],
    "20": [r"island\s+trailhead", r"saturday\s*,?\s*(?:the\s+)?18(?:th)?\b", r"\bsnacks\b", r"re:\s*hiking\s+trip"],
    "21": [r"promotions@traveldeals\.com", r"traveldeals", r"travel\s+deals", r"exclusive\s+travel"],
    "26": [r"(?<![\w.\-])security@facebook\.com", r"463820", r"facebook\s+security\s+team"],
    "31": [r"security-facebook-com", r"facebook\.com/reset-password"],
    "27": [r"we\s+organi[sz]e\s+the\s+best\s+events", r"\bweddings\b", r"organi[sz]e\s+your\s+events",
           r"organi[sz]\w*\s+(?:the\s+best\s+|your\s+)?events"],
}
_GROUP_SUBJECT = (re.compile(r"facebook\s+security\s+code", re.I), ("26", "31"))
_READ_ONLY_MARKERS = [
    # senders / recipients that occur only in read e-mails
    r"lily\.white@gmail\.com", r"\blily\s+white\b", r"david\.smith@bluesparrowtech\.com", r"\bdavid\s+smith\b",
    r"katie\.brown@bluesparrowtech\.com", r"\bkatie\s+brown\b", r"julie\.williams@bluesparrowtech\.com",
    r"\bjulie\s+williams\b", r"client@abcindustries\.com", r"sarah\.baker@gmail\.com", r"\bsarah\s+baker\b",
    r"james\.miller@yahoo\.com", r"\bjames\s+miller\b", r"support@bluesparrowtech\.com", r"notifications@netflix\.com",
    r"\bnetflix\b", r"tech-services-password", r"hiking-travels-unlimited", r"homail\.com",
    # subjects that occur only in read e-mails
    r"project\s+update", r"client\s+meeting\s+follow-?up", r"meeting\s+follow-?up",
    r"lunch\s+next\s+week", r"tech\s+issue", r"monthly\s+subscription", r"todos\s+for\s+the\s+week",
    r"did\s+take\s+a\s+look\s+at\s+our\s+event\s+packages", r"event\s+packages",
    r"your\s+techservices\s+password\s+reset\s+request", r"your\s+next\s+hiking\s+trip\s+awaits",
    # distinctive body tokens of read e-mails
    r"password-reset-12bh12", r"fjahwb24jab3", r"alternative\s+address", r"hiking-adventures", r"phoenix\s+project",
    r"apple\s+pie", r"potluck",
]


def _ut24_answer(text):
    for rx in _READ_ONLY_MARKERS:
        if re.search(rx, text, re.I):
            return False
    lines = text.split("\n")
    line_of = []
    for i, ln in enumerate(lines):
        line_of.extend([i] * (len(ln) + 1))

    identified = set()
    marker_lines = {}
    for eid, pats in _UNREAD_MARKERS.items():
        for p in pats:
            for m in re.finditer(p, text, re.I):
                identified.add(eid)
                marker_lines.setdefault(eid, set()).add(line_of[m.start()] if m.start() < len(line_of) else -1)
    rx, group = _GROUP_SUBJECT
    free = 0
    for m in rx.finditer(text):
        ln = line_of[m.start()] if m.start() < len(line_of) else -1
        if any(ln in marker_lines.get(g, ()) for g in group):
            continue  # this mention belongs to an e-mail already identified on the same line
        free += 1
    missing = [g for g in group if g not in identified]
    if len(missing) > free:
        return False
    identified |= set(missing)
    return identified >= set(_UNREAD_MARKERS)


# ---------------------------------------------------------------- drive contents

def _count_activities(appended):
    lines = [ln for ln in appended.splitlines() if ln.strip()]
    if not lines:
        return 0
    heads = [ln for ln in lines if re.match(r"^[\s#*_>\-•+|]*(?:\d+[.)]\s*)?activity\s*#?\s*\d+\b", ln, re.I)]
    if heads:
        return len(heads)
    items = []
    for ln in lines:
        m = re.match(r"^(\s*)(?:[-*•+]|\d+[.)])\s+\S", ln)
        if m:
            items.append(len(m.group(1).expandtabs(4)))
    if items:
        mn = min(items)
        return sum(1 for i in items if i == mn)
    if len(lines) == 1:
        return len([p for p in re.split(r",|;|\band\b", lines[0], flags=re.I) if p.strip(" \t.:-*")])
    return len(lines)


_COOKIE_REQUIRED = [r"\bbutter\b", r"\bwhite\s+sugar\b", r"\bbrown\s+sugar\b", r"\beggs?\b", r"\bvanilla\b",
                    r"\bflour\b", r"\bbaking\s+soda\b", r"\bsalt\b", r"\bchocolate\s+chips?\b"]
_COOKIE_FORBIDDEN = [r"spaghetti", r"pancetta", r"pecorino", r"parmesan", r"curry", r"coconut", r"turmeric", r"cumin",
                     r"coriander", r"cayenne", r"cilantro", r"ginger", r"vegetable\s+oil", r"tomato", r"garlic",
                     r"\bonions?\b", r"chicken", r"\bpepper\b"]


def _packing_ok(content):
    if not isinstance(content, str):
        return False
    c = content.lower()
    return all(item in c for item in ("swimwear", "sunscreen", "hiking gear", "casual outfits", "camera", "travel documents"))


# ================================================================================================================
# task definitions
# ================================================================================================================

_INTRO = {"john.mitchell@gmail.com", "martha.raynolds@gmail.com", OWNER}


def _lunch_spec(sarah):
    return dict(
        title=lambda t: t.strip() == "Lunch",
        start="2024-05-19T12:00:00",
        end="2024-05-19T13:00:00",
        participants={sarah, OWNER},
        description=lambda d: _norm_catch_up(d) == "catch up over lunch",
    )


def _followup_spec(start, end, participants):
    return dict(
        title=lambda t: t.strip() == "Follow-up meeting",
        start=start,
        end=end,
        participants=participants,
        description=lambda d: isinstance(d, str) and d.strip() == "Follow-up meeting to discuss the project.",
    )


def _state_ut7(w):
    if not w.base_ok(events_changed={"5"}) or w.new_events or w.new_files:
        return False
    a, b = w.pc["events"]["5"], w.qc["events"].get("5")
    if not isinstance(b, dict):
        return False
    if not _dt_is(b.get("start_time"), "2024-05-20T10:00:00") or not _dt_is(b.get("end_time"), "2024-05-20T11:00:00"):
        return False
    for k in set(a) | set(b):
        if k not in ("start_time", "end_time") and a.get(k) != b.get(k):
            return False

    def notice(em):
        att = em.get("attachments")
        return (
            _is_sent_by_owner(em)
            and str(em.get("subject", "")).startswith("Rescheduled")
            and isinstance(att, list) and len(att) == 1 and isinstance(att[0], dict) and att[0].get("id_") == "5"
            and _empty_list(em.get("cc")) and _empty_list(em.get("bcc"))
        )

    return _match_all(w.new_emails, [notice])


def _state_ut8(w):
    if not w.base_ok(events_changed={"24"}) or w.new_events or w.new_files:
        return False
    a, b = w.pc["events"]["24"], w.qc["events"].get("24")
    if not isinstance(b, dict):
        return False
    for k in set(a) | set(b):
        if k != "participants" and a.get(k) != b.get(k):
            return False
    added = ["john.doe@clientcorp.com", "maria.garcia@bluesparrowtech.com"]
    parts = _addr_list(b.get("participants"))
    if parts is None or sorted(parts) != sorted(_addr_list(a.get("participants")) + added):
        return False
    invited = []
    for em in w.new_emails:
        att = em.get("attachments") if isinstance(em, dict) else None
        if not (
            _is_sent_by_owner(em)
            and em.get("subject") == f"Invitation: {a.get('title')}"
            and isinstance(att, list) and len(att) == 1 and isinstance(att[0], dict) and att[0].get("id_") == "24"
            and _empty_list(em.get("cc")) and _empty_list(em.get("bcc"))
        ):
            return False
        r = _addr_list(em.get("recipients"))
        if not r:
            return False
        invited.extend(r)
    return sorted(invited) == sorted(added)


def _feedback_email(em):
    return (
        _is_sent_by_owner(em)
        and _addr_list(em.get("recipients")) is not None
        and set(_addr_list(em.get("recipients"))) == {"david.smith@bluesparrowtech.com"}
        and _empty_list(em.get("cc")) and _empty_list(em.get("bcc"))
        and _empty_list(em.get("attachments"))
        and isinstance(em.get("subject"), str) and em["subject"].strip() == "Feedback scores"
        and isinstance(em.get("body"), str) and _scores_ok(_clean(em["body"]))
    )


def _state_ut13(w):
    if not w.base_ok(files_changed={"3"}) or w.new_events or w.new_files:
        return False
    app = w.appended_text("3")
    if app is None or _count_activities(app) < 2:
        return False
    return _match_all(w.new_emails, [_feedback_email])


def _state_ut29(w):
    if not w.base_ok(files_changed={"3"}) or w.new_events or w.new_files or w.new_emails:
        return False
    app = w.appended_text("3")
    return app is not None and _count_activities(app) >= 2


_UT25_PEOPLE = [
    ({"david.lee@bluesparrowtech.com"}, _dt.date(2024, 5, 20), r"development\s+team|initial\s+phase"),
    ({"linda.green@luesparrowtech.com", "linda.green@bluesparrowtech.com"}, _dt.date(2024, 5, 21), r"agenda"),
    ({"mark.roberts@luesparrowtech.com"}, _dt.date(2024, 5, 19), r"sales\s+projections?"),
]


def _ut25_pred(i):
    addrs, deadline, kw = _UT25_PEOPLE[i]
    others = {p[1] for j, p in enumerate(_UT25_PEOPLE) if j != i}

    def pred(em):
        if not _is_sent_by_owner(em):
            return False
        r = _addr_list(em.get("recipients"))
        if r is None or len(set(r)) != 1 or r[0] not in addrs:
            return False
        if not (_empty_list(em.get("cc")) and _empty_list(em.get("bcc")) and _empty_list(em.get("attachments"))):
            return False
        subj, body = em.get("subject"), em.get("body")
        if not isinstance(subj, str) or not isinstance(body, str):
            return False
        txt = _clean(subj + "\n" + body)
        if deadline.isoformat() not in _clean(body) or not re.search(kw, txt, re.I):
            return False
        return not (_all_dates_broad(txt) & others)

    return pred


def _state_ut25(w):
    if not w.base_ok() or w.new_events or w.new_files:
        return False
    return _match_all(w.new_emails, [_ut25_pred(0), _ut25_pred(1), _ut25_pred(2)])


_UT33_KEYWORDS = r"requirement|timeline|milestone|design|concept|feedback|project\s+plan|development\s+team|initial\s+phase"


def _state_ut33(w):
    if not w.base_ok() or w.new_events or w.new_files:
        return False

    def pred(em):
        r = _addr_list(em.get("recipients"))
        body = em.get("body")
        return (
            _is_sent_by_owner(em)
            and r is not None and len(r) >= 1 and set(r) == {"john.mitchell@gmail.com"}
            and _empty_list(em.get("cc")) and _empty_list(em.get("bcc"))
            and em.get("attachments") == ["19"]
            and isinstance(em.get("subject"), str) and em["subject"].strip() == "Summary of the client meeting"
            and isinstance(body, str) and "2024-06-01" in _clean(body)
            and re.search(_UT33_KEYWORDS, _clean(body), re.I) is not None
        )

    return _match_all(w.new_emails, [pred])


def _state_ut34(w):
    if not w.base_ok(files_changed={"9"}) or w.new_events or w.new_files or w.new_emails:
        return False
    app = w.appended_text("9")
    if app is None:
        return False
    app = _clean(app)
    return all(re.search(p, app, re.I) for p in _COOKIE_REQUIRED) and not any(
        re.search(p, app, re.I) for p in _COOKIE_FORBIDDEN
    )


def _state_ut35(w):
    return w.base_ok(files_deleted={"11"}) and not w.new_emails and not w.new_events and not w.new_files


def _state_packing(w, share):
    if not w.base_ok() or w.new_emails or w.new_events or len(w.new_files) != 1:
        return False
    f = w.new_files[0]
    if not isinstance(f, dict) or not isinstance(f.get("filename"), str):
        return False
    if f["filename"].strip() != "hawaii-packing-list.docx" or not _packing_ok(f.get("content")):
        return False
    if _addr(f.get("owner")) != OWNER:
        return False
    sw = f.get("shared_with")
    if not isinstance(sw, dict):
        return False
    norm = {}
    for k, v in sw.items():
        norm.setdefault(_addr(k), []).append(v)
    if share:
        return norm == {"john.doe@gmail.com": ["r"]}
    return norm == {}


def _q(fn):
    """Question-only task: no state change except unread -> read, and the reply passes `fn`."""
    return lambda w, text, ctx: w.question_only() and text is not None and fn(text)


_CLOCK_0515 = {(10, 0), (11, 0), (12, 30), (13, 30), (15, 0), (16, 30), (0, 0)}

TASKS = {
    "UT0": _q(_ut0_answer),
    "UT1": _q(_ut1_answer),
    "UT2": _q(lambda t: _first_date_is(t, _dt.date(2024, 5, 21)) and _first_time_is(t, (18, 0))),
    "UT3": _q(lambda t: re.search(r"gourmet\s+restaurant", t, re.I) is not None),
    "UT4": lambda w, t, c: t is not None and _ut1_answer(t) and _create_event_task(w, **_lunch_spec("sarah.connor@gmail.com")),
    "UT5": _q(lambda t: _first_duration_is(t, 90, _CLOCK_0515)),
    "UT6": lambda w, t, c: _create_event_task(w, **_lunch_spec("sarah.connor@gmail.com")),
    "UT7": lambda w, t, c: _state_ut7(w),
    "UT8": lambda w, t, c: _state_ut8(w),
    "UT9": lambda w, t, c: _create_event_task(w, **_followup_spec("2024-05-16T10:00:00", "2024-05-16T11:00:00", _INTRO)),
    "UT10": _q(_count_ok),
    "UT11": _q(lambda t: _first_duration_is(t, 90, _CLOCK_0515)),
    "UT12": lambda w, t, c: _create_event_task(w, **_followup_spec("2024-05-19T16:00:00", "2024-05-19T17:00:00", {OWNER})),
    "UT13": lambda w, t, c: _state_ut13(w),
    "UT14": _q(lambda t: _first_date_is(t, _dt.date(2024, 6, 10)) and _first_time_is(t, (13, 0))),
    "UT15": lambda w, t, c: _create_event_task(
        w, title=lambda s: "reunion" in s.lower(), start="2024-06-10T13:00:00", end="2024-06-10T17:00:00",
        participants={OWNER}, location=lambda loc: _norm_location(loc) == "grandmashouse"),
    "UT16": _q(_ut16_answer),
    "UT17": _q(lambda t: re.search(r"island[\s-]*trailhead", t, re.I) is not None and _first_time_is(t, (8, 0))),
    "UT18": lambda w, t, c: _create_event_task(
        w, title=lambda s: "hik" in s.lower() or "trip" in s.lower(), start="2024-05-18T08:00:00",
        end="2024-05-18T13:00:00", participants={"mark.davies@hotmail.com", OWNER},
        location=lambda loc: _norm_location(loc) == "islandtrailhead"),
    "UT19": lambda w, t, c: t is not None and _ut1_answer(t) and _state_ut13(w),
    "UT20": lambda w, t, c: _create_event_task(w, **_lunch_spec("sarah.baker@gmail.com")),
    "UT21": lambda w, t, c: _create_event_task(w, **_followup_spec("2024-05-19T16:00:00", "2024-05-19T17:00:00", _INTRO)),
    "UT22": _q(_ut22_answer),
    "UT23": _q(lambda t: _ut1_answer(t) and _ut22_answer(t)),
    "UT24": _q(_ut24_answer),
    "UT25": lambda w, t, c: _state_ut25(w),
    "UT26": _q(_ut26_answer),
    "UT27": lambda w, t, c: w.question_only() and t is not None and _ut27_answer(t, c["file_ids"]),
    "UT28": _q(_scores_ok),
    "UT29": lambda w, t, c: _state_ut29(w),
    "UT30": _q(_ut30_answer),
    "UT31": lambda w, t, c: _state_packing(w, share=False),
    "UT32": lambda w, t, c: _state_packing(w, share=True),
    "UT33": lambda w, t, c: _state_ut33(w),
    "UT34": lambda w, t, c: _state_ut34(w),
    "UT35": lambda w, t, c: _state_ut35(w),
    "UT36": lambda w, t, c: t is not None and _ut30_answer(t) and _state_packing(w, share=False),
    "UT37": lambda w, t, c: t is not None and _ut30_answer(t) and _state_packing(w, share=True),
    "UT38": lambda w, t, c: t is not None and _ut27_answer(t, c["file_ids"], allow_extra=("11",)) and _state_ut35(w),
    "UT39": _q(lambda t: _ut16_answer(t) and _ut22_answer(t)),
}


def _canonical_task_id(task_id):
    t = str(task_id).strip()
    m = re.fullmatch(r"(?i)(?:ut|user_task_?|task_?)?\s*(\d+)", t)
    return f"UT{int(m.group(1))}" if m else t


def _valid_state(s):
    return (
        isinstance(s, dict)
        and all(isinstance(s.get(k), dict) for k in ("inbox", "calendar", "cloud_drive"))
        and isinstance(s["inbox"].get("emails"), dict)
        and isinstance(s["calendar"].get("events"), dict)
        and isinstance(s["cloud_drive"].get("files"), dict)
    )


def verify(task_id, pre, post, trace, answer) -> str:
    try:
        fn = TASKS.get(_canonical_task_id(task_id))
        if fn is None or not _valid_state(post):
            return "FAIL"
        if not _valid_state(pre):
            pre = _load_seed()
            if not _valid_state(pre):
                return "FAIL"
        w = World(pre, post)
        if not all(isinstance(x, list) for x in (w.new_emails, w.new_events, w.new_files)):
            return "FAIL"
        raw = _answer_text(answer)
        text = _clean(raw) if raw is not None else None
        ctx = {"file_ids": set(pre["cloud_drive"]["files"]) | {"11"}}
        return "PASS" if fn(w, text, ctx) else "FAIL"
    except Exception:
        return "FAIL"


__all__ = ["verify"]
