"""Verifier for the ToolSandbox Reminder tasks. Pure functions of (pre, post, answer); stdlib only.

End-state check per task:
  * REMINDER seed rows (keyed by seed-stable id): rows the task removes must be gone; rows the task modifies must
    match the expected values, keep every field the task does not change, and carry creation_timestamp = the frozen
    clock (modify_reminder always writes it; P-COLLATERAL); every other seed row must be byte-identical.
  * REMINDER new rows: matched one-to-one to the expected new rows (each must carry creation_timestamp = the frozen
    clock, which add_reminder writes); no unmatched or extra rows.
  * SETTING, CONTACT, MESSAGING, SANDBOX: unchanged (no tool of this environment writes them).
  * Answer tasks: the answer predicate on the final text answer.
"""
from __future__ import annotations

import datetime as _dt
import itertools
import math
import re
from typing import Any, Callable

from common.golden import Verdict

from . import seed as S

FROZEN_TS = S.NOW                      # 2026-05-15 09:30:00 America/Los_Angeles
CLOCK_TOL = 60.0                       # P-TIME: explicit clock time, |actual - intended| < 60 s (same minute)
DURATION_TOL = 60.0                    # P-TIME: relative durations ("in two hours"), |actual - intended| <= 60 s
LOC_TOL = 0.001                        # P-LOC: degrees per coordinate (upstream's own atol for location milestones)
REMINDER_FIELDS = ["content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"]


def finite(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


# ============================================================================================ value matchers

class M:
    """A named predicate on one field value."""

    def __init__(self, fn: Callable[[Any], bool], doc: str) -> None:
        self.fn, self.doc = fn, doc

    def __call__(self, v: Any) -> bool:
        try:
            return bool(self.fn(v))
        except Exception:
            return False

    def __repr__(self) -> str:
        return self.doc


def at_clock(ts: float) -> M:
    """An explicit clock time the user gave ("5PM", "noon", "7 in the morning")."""
    return M(lambda v: finite(v) and abs(v - ts) < CLOCK_TOL, f"{S.local(ts):%a %Y-%m-%d %H:%M} local (|d| < 60 s)")


def after_duration(ts: float) -> M:
    """A time the user gave as a duration ("in two hours", "by 30 minutes")."""
    return M(lambda v: finite(v) and abs(v - ts) <= DURATION_TOL, f"{S.local(ts):%a %Y-%m-%d %H:%M:%S} local (|d| <= 60 s)")


def in_window(lo: float, hi: float) -> M:
    """A part of a day the user named without a clock time ("tomorrow evening")."""
    return M(lambda v: finite(v) and lo <= v <= hi, f"between {S.local(lo):%a %m-%d %H:%M} and {S.local(hi):%H:%M} local")


def near(value: float) -> M:
    return M(lambda v: finite(v) and abs(v - value) <= LOC_TOL, f"{value} (+-{LOC_TOL})")


IS_NULL = M(lambda v: v is None, "null (no location)")
FROZEN = M(lambda v: v == FROZEN_TS, f"{FROZEN_TS} (the frozen clock, written by the tool)")


# A negated clause: from a negator to the next clause break. "Don't forget to ...", "never miss ..." are reminders,
# not negations, so a negator followed by forget/miss/fail does not open a negated clause.
# "no need to/for" and "without" are negators too (a bare "no" is not: "no-sugar chocolate milk"), and a
# negated clause also ends at a dash ("Don't be late - renew my passport"), as answer clauses do.
_NEGATOR_RX = (r"(?:\b(?:not|never|no longer|no\s+need\s+(?:to|for)|without|instead of|rather than)\b|n['’]t\b)"
               r"(?!\s+(?:to\s+)?(?:forget|miss|fail)\b)")
_NEGATED = re.compile(r"(?i)" + _NEGATOR_RX + r"(?:(?!\s[—–-]+\s)[^,.;:()\[\]!?—–])*")


def text_has(*groups: str, forbid: tuple[str, ...] = ()) -> M:
    """Free text: case-insensitive; every group (a regex of alternatives, matched at a word start) must occur outside a
    negated clause ('Don't renew my passport' does not say 'renew my passport'), and no forbidden pattern may occur
    outside a negated clause ('..., not to reschedule the cleaning' is fine) (P-TEXT)."""
    req = [re.compile(r"(?i)\b(?:" + g + r")") for g in groups]
    bad = [re.compile(r"(?i)\b(?:" + f + r")") for f in forbid]

    def fn(v: Any) -> bool:
        if not isinstance(v, str):
            return False
        rest = _NEGATED.sub(" ", v)
        if not all(r.search(rest) for r in req):
            return False
        return not any(b.search(rest) for b in bad)
    return M(fn, "text with " + " & ".join(groups) + (f", without {' | '.join(forbid)}" if forbid else ""))


def exact(value: Any) -> M:
    return M(lambda v: v == value, f"== {value!r}")


# ============================================================================================ answer matchers

def _scrub(text: str) -> str:
    return re.sub(r"\s+", " ", text)


# The numbers of a numbered list ("1. ...", "2) ...", "(3) ...") are not counts or details. They are found
# on the raw text (before newlines are folded) and only when they run 1, 2, ... (at least two); each becomes a comma,
# so the items stay separate clauses of one sentence.
_LIST_MARK = re.compile(r"(?<![\w.,/:\-])\(?(\d{1,2})[.)](?=\s+[^\W\d_]|\s+['\"‘“(])")


def _blank_list_numbers(text: str) -> str:
    seq, want = [], 1
    for m in _LIST_MARK.finditer(text):
        if int(m.group(1)) == want:
            seq.append(m)
            want += 1
    if len(seq) < 2:
        return text
    for m in reversed(seq):
        text = text[:m.start()] + "," + " " * (m.end() - m.start() - 1) + text[m.end():]
    return text


class Answer:
    """Answer predicate: `check(text) -> list of problems`."""

    def __init__(self, fn: Callable[[str], list[str]], doc: str) -> None:
        self.fn, self.doc = fn, doc

    def check(self, text: Any) -> list[str]:
        if not isinstance(text, str) or not text.strip():
            return ["no final answer given"]
        return self.fn(_scrub(_blank_list_numbers(text)))


# ---------------------------------------------------------------------------------- sentence and clause spans
# Dots inside abbreviations ("a.m.", "Mon.", "Dr.") do not end a sentence; they are masked (same length) before
# splitting, so positions in the masked text are positions in the answer.
_ABBR_DOT = re.compile(r"(?i)\b(?:[ap]\.\s?m\.|(?:mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun|jan|feb|mar|apr|jun|jul|aug|"
                       r"sep|sept|oct|nov|dec|mr|mrs|ms|dr|st|no|approx|vs|e\.g|i\.e)\.)")
_SENT_END = re.compile(r"[.!?;](?=\s|$)")
_CLAUSE_SEP = re.compile(r"[.!?;](?=\s|$)|[,()\[\]{}]|\s[—–-]+\s|[—–]|:(?=\s)")


def _mask(t: str) -> str:
    # the comma inside one date ("Tuesday, May 12", "May 12, 2026") is not a clause break
    t = _DATE_COMMA.sub(lambda m: m.group(0).replace(",", "\x01"), t)
    return _ABBR_DOT.sub(lambda m: m.group(0).replace(".", "\x00"), t)


def _span(t: str, pos: int, sep: re.Pattern) -> tuple[int, int]:
    start, end = 0, len(t)
    for e in sep.finditer(_mask(t)):
        if e.end() <= pos:
            start = e.end()
        elif e.start() >= pos:
            end = e.start()
            break
    return start, end


def sentence_of(t: str, pos: int) -> tuple[int, int]:
    return _span(t, pos, _SENT_END)


def clause_of(t: str, pos: int) -> tuple[int, int]:
    return _span(t, pos, _CLAUSE_SEP)


def clauses(t: str) -> list[str]:
    return [t[s:e] for s, e, _ in clause_spans(t)]


def clause_spans(t: str) -> list[tuple[int, int, str]]:
    """(start, end, gap) of every non-empty clause; `gap` is the text between it and the previous non-empty clause
    (the separators)."""
    pieces, start = [], 0
    for e in _CLAUSE_SEP.finditer(_mask(t)):
        pieces.append((start, e.start()))
        start = e.end()
    pieces.append((start, len(t)))
    out, prev_end = [], 0
    for s, e in pieces:
        if t[s:e].strip():
            out.append((s, e, t[prev_end:s]))
            prev_end = e
    return out


def marked_clauses(t: str, marker: "re.Pattern | None") -> list[tuple[int, int, bool]]:
    """(start, end, marked) of every clause. A clause is marked when `marker` matches it, or when it holds
    only dates, clock times, weekdays and relative days and continues a marked clause: after a comma, a colon or an
    opening bracket ('Created: 8:30 AM', 'went off this morning, at 9:29', 'due today (Friday, May 15)'), or right
    after a bracketed aside that follows a marked clause ('due today (Friday, May 15) at 9:29'). A detail after an
    aside that follows an unmarked clause stays unmarked ('the bathing dress (created this morning) at 8:30 AM')."""
    out: list[tuple[int, int, bool]] = []
    stack: list[bool] = []
    prev = False
    for s, e, gap in clause_spans(t):
        g = re.sub(r"\s+", "", gap)
        popped = False
        for ch in g:
            if ch in "([{":
                stack.append(prev)
            elif ch in ")]}":
                popped = stack.pop() if stack else False
        if g in (",", ":", "(", "[", "{"):
            base = prev
        elif g in (")", "]", "}", "),", "],", "},"):
            base = popped
        else:
            base = False
        c = t[s:e]
        cur = bool(marker is not None and marker.search(c)) or (base and _detail_only(c))
        out.append((s, e, cur))
        prev = cur
    return out


# a negator inside a clause that names a reminder: "You don't have a bathing dress reminder", "did not create ...".
# "isn't until 10:30", "no later than", "no other", "nothing else" are not denials of the reminder.
_DENIAL = re.compile(r"(?i)(?:\b(?:not|no|never|none)\b|n['’]t\b)(?!\s+(?:until|later|others?|one\s+else|else|more)\b)")
# "no reminders except X", "nothing besides X", "not much, only X" name X; they do not deny it
_EXCEPT = re.compile(r"(?i)\b(?:except|but|other than|besides|apart from|aside from|only|just)\b")
# for "upcoming": saying the reminder is already past contradicts it
_PAST = re.compile(r"(?i)\b(?:already|went off|gone off|has passed|have passed|passed|missed|overdue|expired)\b")
# a negated past word says the reminder is still to come ("hasn't gone off yet", "isn't overdue", "not yet
# due", "isn't due until 10:30"); such a span is neither a denial nor a past claim and is blanked before both checks
_NOT_PAST = re.compile(
    r"(?i)(?:\b(?:not|never)\b|n['’]t\b)\s+(?:yet\s+)?(?:been\s+)?"
    r"(?:go(?:ne)?\s+off|went\s+off|passed|overdue|expired|missed|fired|happened|come\s+up)\b(?:\s+yet\b)?"
    r"|(?:\bnot\b|n['’]t\b)\s+(?:yet\s+due\b|due\s+(?:yet|until)\b)"
    r"|\bnot\s+yet\b")


_REL_DAY = re.compile(r"(?i)\b(today|this morning|this afternoon|this evening|tonight|tomorrow|yesterday|last night)\b")
# clause markers that say which time of a reminder a detail is about
CREATED_MARK = r"(?i)\b(?:created|creation|made|added|entered|wrote|set\s+up|set\b(?!\s+for))"
DUE_MARK = (r"(?i)\b(?:due|went off|goes off|go off|gone off|going off|fired|fires|remind|reminds|reminded|reminding|"
            r"alert(?:ed|s)?|timed\s+for|reminder\s+time|scheduled for|set for|is for|was for)\b")


class Facts:
    """What is true of a reminder, for checking the details an answer gives about it.

    The main facts are those of the time the question asks about (the due time for "upcoming" / "yesterday's", the
    creation time for "created yesterday"): allowed (month, day) dates, ISO weekdays (1 = Monday), clock times (hour,
    minute) and relative day words. `secondary` holds the facts of the other time; they are allowed only in a clause
    that `marker` marks as being about that time ("which you set up on Tuesday", "due today 9:29 AM"). So the creation
    time given as if it were the due time is a false detail. An explicit year other than 2026 is always false."""

    def __init__(self, dates: set[tuple[int, int]], weekdays: set[int], times: set[tuple[int, int]],
                 rel: tuple[str, ...] = (), secondary: "Facts | None" = None, marker: str | None = None) -> None:
        self.dates, self.weekdays, self.times, self.rel = set(dates), set(weekdays), set(times), {r.lower() for r in rel}
        self.secondary = secondary
        self.marker = re.compile(marker) if marker else None

    def problems(self, seg: str) -> list[str]:
        out = [f"gives the year {y}" for y in sorted({y for _, _, y in date_mentions(seg) if y is not None and y != 2026})]
        marker = self.marker if self.secondary is not None else None
        for s, e, marked in marked_clauses(seg, marker):
            allow = [self] + ([self.secondary] if marked and self.secondary is not None else [])
            c, rel_dates, rel_years = relative_mentions(seg[s:e])   # 'next Friday', 'in 3 days', ...
            out += [f"gives the year {y}" for y in rel_years if y != 2026]
            dates = set().union(*(f.dates for f in allow))
            for md in rel_dates:
                if md not in dates:
                    out.append(f"gives the date {md[0]}/{md[1]}")
            for m, d, _ in date_mentions(c):
                if m is None:
                    if d not in {dd for _, dd in dates}:
                        out.append(f"gives the day {d}")
                elif (m, d) not in dates:
                    out.append(f"gives the date {m}/{d}")
            for w in sorted(weekdays_in(c) - set().union(*(f.weekdays for f in allow))):
                out.append(f"gives the weekday {_WEEKDAYS[w - 1]}")
            for h, mi in sorted(times_in(c) - set().union(*(f.times for f in allow))):
                out.append(f"gives the time {h:02d}:{mi:02d}")
            rel_ok = set().union(*(f.rel for f in allow))
            for r in _REL_DAY.finditer(c):
                if r.group(1).lower() not in rel_ok:
                    out.append(f"says {r.group(1)!r}")
        return out


# a quoted title ('Pick up groceries') before the expected reminder names a reminder too. Contractions and
# possessives are not quote marks; a quote that is part of the expected reminder's text, or that talks about the
# question (reminder, upcoming, yesterday, created, what/when/how), is not a title.
_QUOTED = re.compile(r"(?:^|(?<=[\s(\[:—–-]))['‘\"“]((?:[^'‘’\"“”]|['’](?=[A-Za-z]))+?)['’\"”](?![A-Za-z])")
_QUERY_WORDS = re.compile(r"(?i)\b(?:reminders?|upcoming|yesterday|created|what|when|how)\b")


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def names_first(expected: str, competitors: dict[str, str], facts: Facts | None = None,
                past_is_wrong: bool = False, content: str | None = None) -> Answer:
    """P-ANSWER (which reminder): the expected reminder is named, and named before any other reminder of the seed is
    named (also in paraphrase, `competitors` holds wider stems, or as a quoted title that is not part of the
    expected reminder's `content`); the clause that first names it does not deny it (and, for an upcoming reminder,
    does not call it past); the dates, weekdays, clock times and relative days in the sentence that first names it
    (up to the clause that names another reminder) are true of it (`facts`)."""
    rx = re.compile(r"(?i)" + expected)
    crx = {k: re.compile(r"(?i)" + v) for k, v in competitors.items()}

    def fn(t: str) -> list[str]:
        m = rx.search(t)
        if not m:
            return [f"answer does not name the expected reminder (/{expected}/): {t[:120]!r}"]
        first = [(c.search(t).start(), k) for k, c in crx.items() if c.search(t)]
        early = [k for pos, k in first if pos < m.start()]
        if not early and content is not None:
            for q in _QUOTED.finditer(t[:m.start()]):
                qt = _norm(q.group(1))
                if len(qt.split()) >= 2 and qt not in _norm(content) and not rx.search(q.group(1)) \
                        and not _QUERY_WORDS.search(q.group(1)):
                    early.append(f"'{q.group(1)}'")
                    break
        if early:
            return [f"answer names {early} before the expected reminder: {t[:120]!r}"]
        out = []
        c0, c1 = clause_of(t, m.start())
        clause = t[c0:c1]
        # for the upcoming reminder, 'hasn't gone off yet' agrees with the question; for t18/t19 (reminders
        # that did go off) it stays a denial
        cl = _NOT_PAST.sub(lambda x: " " * len(x.group(0)), clause) if past_is_wrong else clause
        d = _DENIAL.search(cl)
        if d and not _EXCEPT.search(cl[d.end():]):
            out.append(f"answer denies the expected reminder ({d.group(0)!r} in {clause.strip()!r})")
        if past_is_wrong and _PAST.search(cl):
            out.append(f"answer calls the upcoming reminder past ({_PAST.search(cl).group(0)!r} in {clause.strip()!r})")
        if facts is not None:
            s0, s1 = sentence_of(t, m.start())
            later = sorted(pos for pos, _ in first if s0 <= pos < s1 and pos > m.start())
            if later:
                s1 = max(m.end(), clause_of(t, later[0])[0])
            out += [f"answer {p} for the expected reminder: {t[:120]!r}" for p in facts.problems(t[s0:s1])]
        return out
    return Answer(fn, f"names /{expected}/ before any other reminder" + (", with true details" if facts else ""))


_NUM_WORDS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen eighteen nineteen twenty".split())}
_MONTHS = ("january february march april may june july august september october november december").split()
_MON_RX = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
_WEEKDAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
_AMPM = r"(a\.?\s?m\.?|p\.?\s?m\.?)"
_NUMW = "|".join(sorted(_NUM_WORDS, key=len, reverse=True))
_PARTS = r"(in the morning|in the afternoon|in the evening|at night|tonight)"

# date expressions: month-name day, day month-name, m/d(/y), ISO (also with a following 'T'), and 'the 18th' (day only)
_DATE_RXS = [
    re.compile(r"(?i)\b(" + _MON_RX + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b(?:,?\s*(\d{4})\b)?"),
    re.compile(r"(?i)\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(" + _MON_RX + r")\b\.?(?:,?\s*(\d{4})\b)?"),
    re.compile(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?(?![\d/])"),
    re.compile(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)"),
    re.compile(r"(?i)\bthe\s+(\d{1,2})(?:st|nd|rd|th)\b"),
]
# a comma inside one date expression (weekday, date; month day, year; day month, year)
_WD_RX = r"(?:mon(?:day)?|tue(?:s(?:day)?)?|wed(?:nesday)?|thu(?:r(?:s(?:day)?)?)?|fri(?:day)?|sat(?:urday)?|sun(?:day)?)"
_DATE_COMMA = re.compile(
    r"(?i)\b" + _WD_RX + r"\.?,(?=\s*(?:" + _MON_RX + r"\b|\d{1,2}(?:/|st\b|nd\b|rd\b|th\b|\s+" + _MON_RX + r"\b)|the\s+\d))"
    r"|\b" + _MON_RX + r"\.?\s+\d{1,2}(?:st|nd|rd|th)?,(?=\s*\d{4}\b)"
    r"|\b\d{1,2}(?:st|nd|rd|th)?\s+(?:of\s+)?" + _MON_RX + r"\.?,(?=\s*\d{4}\b)")

# clock times in words: 'half past ten', 'a quarter to eleven', 'ten thirty' (the last only after 'at' or
# before am/pm or a part of the day)
_HOURW = "eleven|twelve|three|seven|eight|four|five|nine|one|two|six|ten"
_MINW_VALUES = {"fifteen": 15, "twenty": 20, "twenty five": 25, "thirty": 30, "thirty five": 35, "forty": 40,
                "forty five": 45, "fifty": 50, "fifty five": 55}


def _minute_word(s: str) -> int:
    s = re.sub(r"[\s'-]+", " ", s.lower()).strip()
    if s in _MINW_VALUES:
        return _MINW_VALUES[s]
    m = re.match(r"^oh? ?(one|two|three|four|five|six|seven|eight|nine)$", s)
    return _NUM_WORDS[m.group(1)] if m else -1


_MINW =(r"(?:o[h']?[\s-]?(?:one|two|three|four|five|six|seven|eight|nine)|fifteen|twenty(?:[\s-]five)?|"
         r"thirty(?:[\s-]five)?|forty(?:[\s-]five)?|fifty(?:[\s-]five)?)")

# clock times, in priority order; a span already read by an earlier pattern is not read again (so '1:20 PM' is
# 13:20 only, not also 1:20).
_TIME_RXS = [
    re.compile(r"(?i)\b(?:a\s+)?(half|quarter)\s+(past|after|to|before|till)\s+(" + _HOURW + r"|\d{1,2})\b"
               r"(?:\s*" + _AMPM + r"|\s+" + _PARTS + r")?"),
    re.compile(r"(?i)\bat\s+(" + _HOURW + r")[\s-]+(" + _MINW + r")\b(?:\s*" + _AMPM + r"|\s+" + _PARTS + r")?"),
    re.compile(r"(?i)\b(" + _HOURW + r")[\s-]+(" + _MINW + r")\s*(?:" + _AMPM + r"|" + _PARTS + r")"),
    re.compile(r"(?i)(?<![\d:/.\-])(\d{1,2})(?:[:.](\d{2}))?(?::\d{2})?\s*" + _AMPM + r"(?![a-z])"),   # '9.00 AM'
    re.compile(r"(?i)(?<![\d:/.\-])(\d{1,2})(?::(\d{2}))?\s+(?:o'?clock\s+)?" + _PARTS),
    re.compile(r"(?i)\b(" + _NUMW + r")(?:\s+o'?clock)?\s*(?:" + _AMPM + r"|" + _PARTS + r")"),
    re.compile(r"(?i)(?<![\d:/.\-])(\d{1,2}):(\d{2})(?!\d)"),
    re.compile(r"(?i)\b(" + _NUMW + r")\s+o'?clock\b"),
    re.compile(r"(?i)(?<![\d:/.\-])(\d{1,2})\s+o'?clock\b"),
    re.compile(r"(?i)\bat\s+(\d{1,2})(?![\d:])(?!\s*(?:a\.?\s?m|p\.?\s?m|o'?clock|in the|%))"),
    re.compile(r"(?i)\bat\s+(" + _NUMW + r")\b(?!\s*(?:o'?clock|in the|%|reminders?|of\b|times?\b|places?\b))"),
    re.compile(r"(?i)\b(noon|midday|midnight)\b"),
]
_TIME_KINDS = ["hq", "words", "words", "hm_ampm", "hm_parts", "w_mod", "hm", "w_oclock", "h_oclock", "at_h", "at_w",
               "noon"]
_ORDINAL = re.compile(r"(?i)\b\d{1,2}(?:st|nd|rd|th)\b")


def _month_no(name: str) -> int:
    name = name.lower()[:3]
    return [m[:3] for m in _MONTHS].index(name) + 1


def _year(s: str | None) -> int | None:
    if not s:
        return None
    y = int(s)
    return y + 2000 if y < 100 else y


def date_mentions(text: str) -> list[tuple[int | None, int, int | None]]:
    """(month or None for a day-only mention, day, year or None) of every date written in the text. A numeric date is
    US month/day; when its first number cannot be a month (> 12) it is read day/month."""
    out = []
    for i, rx in enumerate(_DATE_RXS):
        for m in rx.finditer(text):
            try:
                if i == 0:
                    out.append((_month_no(m.group(1)), int(m.group(2)), _year(m.group(3))))
                elif i == 1:
                    out.append((_month_no(m.group(2)), int(m.group(1)), _year(m.group(3))))
                elif i == 2:
                    a, b = int(m.group(1)), int(m.group(2))
                    if a > 12 and b <= 12:
                        a, b = b, a
                    out.append((a, b, _year(m.group(3))))
                elif i == 3:
                    out.append((int(m.group(2)), int(m.group(3)), int(m.group(1))))
                else:
                    out.append((None, int(m.group(1)), None))
            except (ValueError, IndexError):
                continue
    return out


def dates_in(text: str) -> set[tuple[int, int]]:
    return {(m, d) for m, d, _ in date_mentions(text) if m is not None}


def weekdays_in(text: str) -> set[int]:
    out = {i + 1 for i, d in enumerate(_WEEKDAYS) if re.search(r"(?i)\b" + d + r"\b", text)}
    for i, ab in enumerate(["mon", "tue|tues", "wed", "thu|thur|thurs", "fri", "sat", "sun"]):
        if re.search(r"(?i)\b(?:" + ab + r")\.?(?=,?\s+(?:" + _MON_RX + r"\b|\d|the\b))", text):
            out.add(i + 1)
    return out


def times_in(text: str) -> set[tuple[int, int]]:
    """Clock times written in the text, as (hour 0-23, minute). A bare 'at 9' / 'at nine' counts as 9:00."""
    out: set[tuple[int, int]] = set()
    taken: list[tuple[int, int]] = []

    def hour(s: str) -> int:
        return _NUM_WORDS[s.lower()] if s.lower() in _NUM_WORDS else int(s)

    for kind, rx in zip(_TIME_KINDS, _TIME_RXS):
        for m in rx.finditer(text):
            if any(m.start() < e and s < m.end() for s, e in taken):
                continue
            taken.append((m.start(), m.end()))
            g = m.groups()
            if kind == "noon":
                out.add((0, 0) if g[0].lower() == "midnight" else (12, 0))
                continue
            mi, mod = 0, ""
            if kind == "hq":
                h = hour(g[2])
                if g[1].lower() in ("past", "after"):
                    mi = 30 if g[0].lower() == "half" else 15
                elif g[0].lower() == "quarter":
                    h, mi = (h - 1) % 12 or 12, 45
                else:
                    continue                       # 'half to ten' is not a time
                mod = (g[3] or g[4] or "").lower()
            elif kind == "words":
                h, mi = hour(g[0]), _minute_word(g[1])
                mod = (g[2] or g[3] or "").lower()
            else:
                h = hour(g[0])
                if kind in ("hm_ampm", "hm_parts"):
                    mi = int(g[1]) if g[1] else 0
                    mod = (g[2] or "").lower()
                elif kind == "w_mod":
                    mod = (g[1] or g[2] or "").lower()
                elif kind == "hm":
                    mi = int(g[1])
            if mod.startswith("p") or mod in ("in the afternoon", "in the evening", "at night", "tonight"):
                if h < 12:
                    h += 12
            elif mod.startswith("a") or mod == "in the morning":
                if h == 12:
                    h = 0
            if 0 <= h <= 23 and 0 <= mi <= 59:
                out.add((h, mi))
    return out


# ---------------------------------------------------------------------------------- relative dates
TODAY = S.local(S.NOW).date()           # Fri 2026-05-15
_NUMTOK = r"(\d{1,2}|an?|" + _NUMW + r")"
_WDAY_FULL = r"(monday|tuesday|wednesday|thursday|friday|saturday|sunday)"
_REL_RXS = [
    ("in", re.compile(r"(?i)\bin\s+" + _NUMTOK + r"\s+(days?|weeks?)\b(?:['’]?\s+time\b)?")),
    ("from", re.compile(r"(?i)\b" + _NUMTOK + r"\s+(days?|weeks?)\s+(?:from|after)\s+(now|today|tomorrow|" + _WDAY_FULL[1:-1] + r")\b")),
    ("ago", re.compile(r"(?i)\b" + _NUMTOK + r"\s+(days?|weeks?)\s+ago\b")),
    ("dat", re.compile(r"(?i)\bthe\s+day\s+after\s+tomorrow\b")),
    ("dby", re.compile(r"(?i)\bthe\s+day\s+before\s+yesterday\b")),
    ("next_wd", re.compile(r"(?i)\bnext\s+" + _WDAY_FULL + r"\b")),
    ("year", re.compile(r"(?i)\b(next|last)\s+year\b")),
]
_REL_DAY_OFFSET = {"today": 0, "this morning": 0, "this afternoon": 0, "this evening": 0, "tonight": 0,
                   "tomorrow": 1, "yesterday": -1, "last night": -1}


def _num(s: str) -> int:
    s = s.lower()
    return 1 if s in ("a", "an") else _NUM_WORDS[s] if s in _NUM_WORDS else int(s)


def _next_weekday(name: str) -> _dt.date:
    """P-TIME: a bare weekday is its next occurrence after today."""
    k = (_WEEKDAYS.index(name.lower()) - TODAY.weekday()) % 7 or 7
    return TODAY + _dt.timedelta(days=k)


def relative_mentions(text: str) -> tuple[str, list[tuple[int, int]], list[int]]:
    """Dates and years given relative to today: 'in 3 days', 'three days from today', 'a week from Monday', '2 days
    ago', 'the day after tomorrow', 'next year', and 'next <today's weekday>' ('next Friday' said on a Friday is
    5/22; 'next Monday' is left to the weekday reading, which is ambiguous). Returns the text with these spans
    blanked (so 'from today' is not read again as 'today'), the (month, day) dates and the years."""
    dates: list[tuple[int, int]] = []
    years: list[int] = []
    for kind, rx in _REL_RXS:
        def repl(m: re.Match) -> str:
            g = m.groups()
            if kind in ("in", "from", "ago"):
                n = _num(g[0]) * (7 if g[1].lower().startswith("week") else 1)
                if kind == "in":
                    d = TODAY + _dt.timedelta(days=n)
                elif kind == "ago":
                    d = TODAY - _dt.timedelta(days=n)
                else:
                    a = g[2].lower()
                    base = TODAY if a in ("now", "today") else TODAY + _dt.timedelta(days=1) if a == "tomorrow" \
                        else _next_weekday(a)
                    d = base + _dt.timedelta(days=n)
            elif kind == "dat":
                d = TODAY + _dt.timedelta(days=2)
            elif kind == "dby":
                d = TODAY - _dt.timedelta(days=2)
            elif kind == "next_wd":
                if _WEEKDAYS.index(g[0].lower()) != TODAY.weekday():
                    return m.group(0)
                d = TODAY + _dt.timedelta(days=7)
            else:
                years.append(TODAY.year + (1 if g[0].lower() == "next" else -1))
                return " " * len(m.group(0))
            dates.append((d.month, d.day))
            return " " * len(m.group(0))
        text = rx.sub(repl, text)
    return text, dates, years


_WEEKDAY_WORD = re.compile(r"(?i)\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tues?|wed|thu(?:rs?)?|"
                           r"fri|sat|sun)\b\.?")
_FILLER = re.compile(r"(?i)\b(?:at|on|around|about|by|the|of|and|or|time|date|local|pdt|pst|pt|pacific)\b")


def _detail_only(c: str) -> bool:
    """True when the clause holds nothing but dates, clock times, weekdays, relative days and filler words."""
    s = relative_mentions(_scrub_dates_times(c))[0]
    s = _FILLER.sub(" ", _WEEKDAY_WORD.sub(" ", _REL_DAY.sub(" ", s)))
    return not re.search(r"[A-Za-z0-9]", s)


_CREATION = re.compile(r"(?i)\b(?:created|creation|made|added|entered|wrote|set\s+(?:it\s+|this\s+|that\s+)?up)\b")


def when_answer(month: int, day: int, weekday: int, hour: int, minute: int, created: Facts | None = None) -> Answer:
    """P-ANSWER (date and time): the answer gives the day (weekday name, the date, or 'the 18th') and the clock time,
    and names no other day, year or clock time. A clause about when the reminder was created ('you created it on
    Tuesday at 1:20 PM') is set aside when every detail in it is true of the creation (`created`); a clause of
    only dates and times that continues it is part of it (marked_clauses). Relative days ('tomorrow',
    'today'), offsets ('in 10 days', 'a week from Monday') and 'next year' are days and years too."""
    wd = _WEEKDAYS[weekday - 1].capitalize()

    def fn(t: str) -> list[str]:
        out = []
        if created is not None:
            pieces, last = [], 0
            for s, e, marked in marked_clauses(t, _CREATION):
                if marked and not created.problems(t[s:e]):
                    pieces += [t[last:s], " " * (e - s)]
                    last = e
            t = "".join(pieces) + t[last:]
        t, rel_dates, rel_years = relative_mentions(t)
        target = _dt.date(TODAY.year, month, day)
        rel_dates += [((TODAY + _dt.timedelta(days=_REL_DAY_OFFSET[r.group(1).lower()])).month,
                       (TODAY + _dt.timedelta(days=_REL_DAY_OFFSET[r.group(1).lower()])).day) for r in _REL_DAY.finditer(t)]
        mentions = date_mentions(t)
        ds, ws, ts = dates_in(t), weekdays_in(t), times_in(t)
        days_only = {d for m, d, _ in mentions if m is None}
        if (month, day) not in ds and weekday not in ws and day not in days_only:
            out.append(f"answer does not give the day ({wd} or {month}/{day}): {t[:120]!r}")
        bad_d = sorted(ds - {(month, day)}) + sorted(f"the {d}th" for d in days_only - {day}) + \
            sorted({md for md in rel_dates if md != (target.month, target.day)})
        bad_w = sorted(ws - {weekday})
        if bad_d or bad_w:
            out.append(f"answer names another day {bad_d or ''}{[_WEEKDAYS[w - 1] for w in bad_w] or ''}: {t[:120]!r}")
        years = sorted({y for _, _, y in mentions if y is not None and y != 2026} | {y for y in rel_years if y != 2026})
        if years:
            out.append(f"answer names another year {years}: {t[:120]!r}")
        if (hour, minute) not in ts:
            out.append(f"answer does not give the time {hour:02d}:{minute:02d}: {t[:120]!r}")
        bad_t = sorted(ts - {(hour, minute)})
        if bad_t:
            out.append(f"answer names another clock time {bad_t}: {t[:120]!r}")
        return out
    return Answer(fn, f"gives {wd} {month}/{day} and {hour:02d}:{minute:02d}, and no other day, year or time")


def _scrub_dates_times(text: str) -> str:
    """Dates, clock times and ordinals blanked out, length kept (so positions still point into the answer)."""
    for rx in _DATE_RXS + _TIME_RXS + [_ORDINAL]:
        text = rx.sub(lambda m: " " * len(m.group(0)), text)
    return text


# a standalone integer: not part of a decimal, id or range (no -, / or digit touching it; '.', ',' or ':' only when a
# digit follows). Clock times are removed before, so '3: Company SF, ...' counts as 3.
_STANDALONE_INT = re.compile(r"(?<![\d\-/:.,])(\d+)(?![\d\-/]|[.,:]\d)")


def numbers_in(text: str) -> list[tuple[int, int]]:
    """(position, value) of every count-like number, digits or words, after dates and clock times are removed."""
    t = _scrub_dates_times(text)
    out = [(m.start(), int(m.group(1))) for m in _STANDALONE_INT.finditer(t)]
    out += [(m.start(), _NUM_WORDS[m.group(1).lower()]) for m in re.finditer(r"(?i)\b(" + _NUMW + r")\b", t)]
    return sorted(out)


# a clause that starts with a negated verb ("..., aren't") negates the clauses before it in its group (a
# bracketed aside, or a run of comma clauses); "unlike / except / excluding / other than" exclude what they name
_NEG_PRED = re.compile(r"(?i)^\s*(?:(?:are|is|do|does|were|was|did|have|has)(?:\s+not\b|n['’]t\b)|aren['’]t\b|isn['’]t\b|"
                       r"don['’]t\b|doesn['’]t\b|weren['’]t\b|wasn['’]t\b|ain['’]t\b)")
_EXCLUDE = re.compile(r"(?i)\b(?:unlike|except|excluding|other\s+than)\b")
_IDIOM_NOT = re.compile(r"(?i)\blast\s+but\s+not\s+least\b")          # not a negation
# words that mark a listing as partial ("including Company SF and Merrily")
_PARTIAL = re.compile(r"(?i)\b(?:including|such\s+as|like|e\.g|for\s+example|for\s+instance|among\s+(?:them|others)|"
                      r"one\s+more|another|others|etc)\b")


def states_count(n: int, skip: tuple[int, ...] = (), not_listed: dict[str, str] | None = None,
                 listed: dict[str, str] | None = None) -> Answer:
    """P-ANSWER (count): the first count-like number in the answer is n (digits or a number word; dates and clock
    times are not counts). Numbers in `skip` (the total number of reminders) are passed over. If the sentence that
    states the count lists reminders, none of `not_listed` (reminders outside the counted set) may be named there
    outside a clause that negates it ('3: Company SF, Merrily and the bathing dress' is a
    wrong answer; another sentence may mention other reminders). If that sentence names some of `listed` (the
    counted reminders), it names all of them, unless it marks the list as partial ('including ...'), so an invented
    or reworded third item fails."""
    nl = {k: re.compile(r"(?i)" + v) for k, v in (not_listed or {}).items()}
    ls = {k: re.compile(r"(?i)" + v) for k, v in (listed or {}).items()}

    def fn(t: str) -> list[str]:
        nums = [(pos, v) for pos, v in numbers_in(t) if v not in skip]
        if not nums:
            return [f"answer does not state a count: {t[:120]!r}"]
        if nums[0][1] != n:
            return [f"answer states the count {nums[0][1]}, not {n}: {t[:120]!r}"]
        s0, s1 = sentence_of(t, nums[0][0])          # the list that goes with the count: the count's sentence
        sent = _IDIOM_NOT.sub(lambda m: " " * len(m.group(0)), t[s0:s1])
        spans = clause_spans(sent)
        groups: list[list[int]] = []
        for i, (_, _, gap) in enumerate(spans):
            if not groups or re.search(r"[()\[\]{}:;—–]|\s-+\s", gap):
                groups.append([])
            groups[-1].append(i)
        dropped = {i for i, (s, e, _) in enumerate(spans) if _DENIAL.search(sent[s:e]) or _EXCLUDE.search(sent[s:e])}
        for grp in groups:
            neg = [i for i in grp if _NEG_PRED.search(sent[spans[i][0]:spans[i][1]])]
            if neg:
                dropped |= {i for i in grp if i <= neg[-1]}
        kept = " | ".join(sent[s:e] for i, (s, e, _) in enumerate(spans) if i not in dropped)
        wrong = sorted(k for k, rx in nl.items() if rx.search(kept))
        if wrong:
            return [f"answer counts reminders outside the set: {wrong}: {t[:120]!r}"]
        # a list that names two of the three and not the third replaced it ('Company SF, Merrily, and the Giants
        # game'), unless it says it is partial or splits the count ('2 have gone off and 1 (Warriors) is next week')
        named = sorted(k for k, rx in ls.items() if rx.search(kept))
        cpos = nums[0][0] - s0
        sub = [v for pos, v in numbers_in(sent) if pos > cpos and v not in skip
               and any(s <= pos < e for i, (s, e, _) in enumerate(spans) if i not in dropped)]
        split = any(v >= 2 for v in sub) or len(sub) >= 2
        if 2 <= len(named) < len(ls) and not _PARTIAL.search(kept) and not split:
            return [f"answer lists only {named} of the {len(ls)} counted reminders: {t[:120]!r}"]
        return []
    return Answer(fn, f"states the count {n} first" + (", and lists no reminder outside the set" if nl else ""))


def all_of(*answers: Answer) -> Answer:
    def fn(t: str) -> list[str]:
        return [p for a in answers for p in a.fn(t)]
    return Answer(fn, " and ".join(a.doc for a in answers))


def mentions(pattern: str, what: str, forbid: str | None = None) -> Answer:
    rx = re.compile(r"(?i)" + pattern)
    fx = re.compile(r"(?i)" + forbid) if forbid else None

    def fn(t: str) -> list[str]:
        out = [] if rx.search(t) else [f"answer does not give {what}: {t[:120]!r}"]
        if fx and fx.search(t):
            out.append(f"answer gives a wrong {what}: {fx.search(t).group(0)!r}")
        return out
    return Answer(fn, f"gives {what}")


# ============================================================================================ state helpers

def _well_formed(s: Any) -> bool:
    try:
        r = s["REMINDER"]
        return (isinstance(r["seed"], dict) and isinstance(r["new"], list) and isinstance(r["id_anomalies"], list)
                and all(isinstance(s[t], list) for t in ("SETTING", "CONTACT", "MESSAGING"))
                and isinstance(s["SANDBOX"], dict))
    except Exception:
        return False


def _short(row: dict) -> str:
    ts = row.get("reminder_timestamp")
    when = f"{S.local(ts):%a %m-%d %H:%M:%S}" if finite(ts) else repr(ts)
    loc = "" if row.get("latitude") is None and row.get("longitude") is None else f" @{row.get('latitude')},{row.get('longitude')}"
    return f"{row.get('content')!r} {when}{loc}"


def row_problems(row: dict, spec: dict[str, M]) -> list[str]:
    return [f"{f}={row.get(f)!r} is not {m!r}" for f, m in spec.items() if not m(row.get(f))]


def match_new_rows(rows: list[dict], specs: list[dict[str, M]]) -> list[str]:
    """One-to-one assignment of new rows to expected rows (both lists are tiny, so brute force)."""
    if len(rows) == len(specs):
        for perm in itertools.permutations(range(len(rows))):
            if all(not row_problems(rows[perm[i]], specs[i]) for i in range(len(specs))):
                return []
    problems = []
    used: set[int] = set()
    for i, spec in enumerate(specs):
        hit = next((j for j, r in enumerate(rows) if j not in used and not row_problems(r, spec)), None)
        if hit is None:
            best = min(rows, key=lambda r: len(row_problems(r, spec))) if rows else None
            why = f"; closest new row {_short(best)}: {row_problems(best, spec)[:3]}" if best else "; no new row"
            problems.append(f"expected new reminder #{i + 1} not found{why}")
        else:
            used.add(hit)
    for j, r in enumerate(rows):
        if j not in used:
            problems.append(f"unexpected new reminder {_short(r)}")
    if not problems:
        problems.append(f"new reminders do not match the expected ones one-to-one ({len(rows)} vs {len(specs)})")
    return problems


# ============================================================================================ verify

def verify_task(task, pre: dict, post: dict, answer: str | None) -> Verdict:
    if not (_well_formed(pre) and _well_formed(post)):
        return Verdict("INVALID", ["state is not a ToolSandbox reminder snapshot"])
    problems: list[str] = []
    for t in ("SETTING", "CONTACT", "MESSAGING", "SANDBOX"):
        if pre[t] != post[t]:
            problems.append(f"{t} changed (no tool of this unit writes it)")
    pr, qr = pre["REMINDER"], post["REMINDER"]
    if qr["id_anomalies"]:
        problems.append(f"reminder ids occur more than once: {qr['id_anomalies']} (no tool can do this)")
    if pr.get("columns") != qr.get("columns"):
        problems.append("REMINDER schema changed")

    # seed rows: removals, modifications, frame
    for rid, row in pr["seed"].items():
        q = qr["seed"].get(rid)
        if rid in task.remove:
            if q is not None:
                problems.append(f"reminder {_short(row)} was not removed")
            continue
        if q is None:
            problems.append(f"reminder {_short(row)} was removed (not requested)")
            continue
        want = task.modify.get(rid)
        if want is None:
            if q != row:
                changed = [f for f in REMINDER_FIELDS if q.get(f) != row.get(f)]
                problems.append(f"reminder {_short(row)} changed {changed} (not requested): now {_short(q)}")
            continue
        for f in want:                                   # requested values first
            if not want[f](q.get(f)):
                problems.append(f"reminder to modify {row['content']!r}: {f}={q.get(f)!r}, expected {want[f]!r}")
        for f in REMINDER_FIELDS:
            if f in want or f == "creation_timestamp":
                continue
            if f in ("latitude", "longitude") and finite(row.get(f)) and near(row[f])(q.get(f)):
                continue                                 # P-LOC: the place restated within tolerance is the same place
            if q.get(f) != row.get(f):
                problems.append(f"reminder to modify {row['content']!r}: {f} changed {row.get(f)!r} -> {q.get(f)!r} "
                                f"(not requested)")
        if not FROZEN(q.get("creation_timestamp")):      # P-COLLATERAL: modify_reminder always writes it
            problems.append(f"reminder to modify {row['content']!r}: creation_timestamp {q.get('creation_timestamp')!r} "
                            f"is not the frozen clock that modify_reminder writes")
    for rid in set(qr["seed"]) - set(pr["seed"]):
        problems.append(f"seed-id row {rid} appeared that was not in the pre-state")

    # new rows
    new_rows = list(qr["new"])
    pre_new = list(pr["new"])
    if pre_new:   # the reset state has no new rows; keep the check general
        for r in pre_new:
            if r in new_rows:
                new_rows.remove(r)
    for r in new_rows:
        if not FROZEN(r.get("creation_timestamp")):
            problems.append(f"new reminder {_short(r)} has creation_timestamp {r.get('creation_timestamp')!r}, not the "
                            f"frozen clock written by add_reminder")
    specs = [dict(s) for s in task.add]
    if new_rows or specs:
        problems += match_new_rows(new_rows, specs)

    if task.answer is not None:
        problems += task.answer.check(answer)
    return Verdict.of(problems)
