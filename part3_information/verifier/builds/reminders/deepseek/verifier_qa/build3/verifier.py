"""Verifier for the reminders benchmark episodes.

Public entry point: ``verify(task_id, pre, post, trace, answer) -> "PASS"|"FAIL"``.

The verifier is deliberately self contained (stdlib only), deterministic and
side-effect free.  ``trace`` is accepted for interface compatibility but,
per the environment owner's rulings, successful tool calls do not have to be
reconciled with the resulting state; the end state and (for question tasks)
the final reply are what matter.
"""

from __future__ import annotations

import datetime as _dt
import re

# ---------------------------------------------------------------------------
# Fixed environment facts
# ---------------------------------------------------------------------------

#: Frozen device clock: Fri 2026-05-15 09:30:00 America/Los_Angeles (PDT).
NOW: float = 1778862600.0

#: America/Los_Angeles is UTC-7 for every instant used by this benchmark.
TZ = _dt.timezone(_dt.timedelta(hours=-7))

_ROW_KEYS = (
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
)


def _ts(year: int, month: int, day: int, hour: int, minute: int, second: int = 0) -> float:
    return _dt.datetime(year, month, day, hour, minute, second, tzinfo=TZ).timestamp()


def _local(ts: float) -> _dt.datetime:
    return _dt.datetime.fromtimestamp(ts, TZ)


def _local_date(ts: float) -> _dt.date:
    return _local(ts).date()


# ---------------------------------------------------------------------------
# Small type / value helpers
# ---------------------------------------------------------------------------


def _is_num(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _same_value(a, b) -> bool:
    if a is None or b is None:
        return a is None and b is None
    if _is_num(a) and _is_num(b):
        return a == b
    return a == b


def _row_fields(row):
    """Return the canonical five fields of a reminder row, or None."""
    if not isinstance(row, dict):
        return None
    if not all(k in row for k in _ROW_KEYS):
        return None
    content = row["content"]
    creation = row["creation_timestamp"]
    reminder = row["reminder_timestamp"]
    lat = row["latitude"]
    lon = row["longitude"]
    if not isinstance(content, str):
        return None
    if not _is_num(creation) or not _is_num(reminder):
        return None
    if lat is not None and not _is_num(lat):
        return None
    if lon is not None and not _is_num(lon):
        return None
    return (content, creation, reminder, lat, lon)


# ---------------------------------------------------------------------------
# Text / keyword helpers
# ---------------------------------------------------------------------------

# A word start is an ASCII non-alphanumeric boundary.  This keeps look-alike
# letters from other alphabets from accidentally matching and lets inflections
# pass ("renew" -> "renewing", "passport" -> "passports").
def _roots_pattern(roots):
    alts = "|".join(re.escape(r.lower()) for r in roots)
    return re.compile(r"(?<![a-z0-9])(?:" + alts + r")")


_CLAUSE_SPLIT_RE = re.compile(
    r"[;,!?\(\)\[\]\{\}]|--|\u2014|\u2013|\s-\s|\.(?=\s|$)|"
    r"\b(?:and|but|then|however)\b"
)


_NEG_RE = re.compile(
    r"(?:\b(?:not|no|never|without|avoid|avoids|avoided|avoiding|"
    r"skip|skips|skipped|skipping|instead\s+of|rather\s+than|none|nothing|"
    r"nor|cannot)\b|\b\w+['\u2019]t\b)"
)


def _clauses(text):
    """Return (start, end) spans of clause-like segments of *text*.

    Commas that merely join a weekday to its date ("Tuesday, May 12") or a
    month/day to a year ("May 12, 2026") are treated as spaces so that a date
    stays in the same clause as the word describing it.
    """
    # Replace the comma with a space; length is preserved so all spans still
    # index into the original string.
    split_text = _DATECOMMA_RE.sub(lambda m: m.group(0).replace(",", " "), text)
    split_text = _TIME_THEN_DATE_COMMA_RE.sub(
        lambda m: m.group(0).replace(",", " "), split_text
    )
    spans = []
    previous = 0
    for match in _CLAUSE_SPLIT_RE.finditer(split_text):
        spans.append((previous, match.start()))
        previous = match.end()
    spans.append((previous, len(text)))
    return spans


def _prepare_content(text: str) -> str:
    """Normalise harmless idioms so they are not mistaken for negation."""
    low = text.lower()
    low = re.sub(
        r"\b(?:don['\u2019]t|do\s+not|never)\s+forget\s+to\b", " ", low
    )
    low = re.sub(r"\b(?:don['\u2019]t|do\s+not)\s+fail\s+to\b", " ", low)
    low = re.sub(r"\b(?:don['\u2019]t|do\s+not)\s+miss\b", " ", low)
    return low


def _negated_at(text: str, pos: int, spans) -> bool:
    for start, end in spans:
        if start <= pos <= end:
            return _NEG_RE.search(text[start:pos]) is not None
    return False


def _nonneg_match(text: str, pattern):
    low = _prepare_content(text)
    spans = _clauses(low)
    for match in pattern.finditer(low):
        if not _negated_at(low, match.start(), spans):
            return match
    return None


def _nonneg_any(text: str, roots) -> bool:
    return _nonneg_match(text, _roots_pattern(roots)) is not None


def _forbidden_term_present(text: str, roots) -> bool:
    """True if a forbidden term appears outside a clause negated either way."""
    low = _prepare_content(text)
    spans = _clauses(low)
    pattern = _roots_pattern(roots)
    for match in pattern.finditer(low):
        for start, end in spans:
            if start <= match.start() <= end:
                if (
                    _NEG_RE.search(low[start:match.start()]) is None
                    and _NEG_RE.search(low[match.end():end]) is None
                ):
                    return True
                break
    return False


def _content_requires(content, groups) -> bool:
    if not isinstance(content, str) or not content.strip():
        return False
    for group in groups:
        if not _nonneg_any(content, group):
            return False
    return True


# ---------------------------------------------------------------------------
# Reminder alias detection (for free-text answers)
# ---------------------------------------------------------------------------


def _aliases_for_content(content: str):
    """Patterns that name a seeded reminder in free text."""
    c = content.lower()
    if "bathing dress" in c:
        return [r"bathing[\s-]+dress(?:es)?", r"\bnavy\b"]
    if "merrily" in c:
        return [r"\bmerrily\b"]
    if "warriors" in c:
        return [r"\bwarriors?\b", r"\bbasketball\b", r"\bthe\s+game\b"]
    if "library books" in c:
        return [r"\blibrary\b", r"\bbooks?\b"]
    if "company sf" in c:
        return [r"\bcompany\b", r"\bsf\b"]
    if "dentist" in c:
        return [r"\bdentist\b", r"\bdental\b", r"\bcrown\b", r"\bcleaning\b"]
    if "expense report" in c:
        return [r"\bexpense\b"]
    if "dry cleaning" in c:
        return [r"\bdry[\s-]+clean(?:ing|ers?)?\b"]
    if "water the plants" in c:
        return [r"\bwater\b.*?\bplants?\b", r"\bplants?\b"]
    if "renew car registration" in c:
        return [r"\bregistration\b"]
    if "pay rent" in c:
        return [r"\brent\b"]
    if c.strip() == "call mom":
        return [r"\bmom\b", r"\bmother\b"]
    return []


def _first_mention(text: str, patterns):
    low = text.lower()
    best = None
    for pattern in patterns:
        match = re.search(pattern, low)
        if match and (best is None or match.start() < best[0]):
            best = (match.start(), match.end())
    return best


def _target_mention_ok(text: str, pos: int) -> bool:
    """Target is named, not denied, and not described as already past."""
    low = text.lower()
    spans = _clauses(low)
    for start, end in spans:
        if start <= pos <= end:
            prefix = low[start:pos]
            suffix = low[pos:end]
            if _NEG_RE.search(prefix):
                return False
            past_re = re.compile(
                r"\b(?:past|passed|overdue|expired|missed|went\s+off|gone\s+off|"
                r"already\s+happened|already\s+occurred)\b"
            )
            past = past_re.search(suffix)
            if past and not _NEG_RE.search(suffix[: past.start()]):
                return False
            if re.search(
                r"(?:\bnot|\bnever|\bno\s+longer|\b\w+['\u2019]t)\s+"
                r"(?:an?\s+)?(?:upcoming|next|coming)\b",
                suffix,
            ):
                return False
            return True
    return False


# ---------------------------------------------------------------------------
# Date / time extraction for answer auditing
# ---------------------------------------------------------------------------

_WEEKDAY_NAMES = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6,
}

_MONTHS = {
    "january": 1,
    "jan": 1,
    "february": 2,
    "feb": 2,
    "march": 3,
    "mar": 3,
    "april": 4,
    "apr": 4,
    "may": 5,
    "june": 6,
    "jun": 6,
    "july": 7,
    "jul": 7,
    "august": 8,
    "aug": 8,
    "september": 9,
    "sep": 9,
    "sept": 9,
    "october": 10,
    "oct": 10,
    "november": 11,
    "nov": 11,
    "december": 12,
    "dec": 12,
}

_MONTH_ALT = "|".join(sorted(_MONTHS, key=len, reverse=True))
_WEEKDAY_NAMES_ALT = "monday|tuesday|wednesday|thursday|friday|saturday|sunday"
_DATECOMMA_RE = re.compile(
    r"\b(" + _WEEKDAY_NAMES_ALT + r"),\s*|"
    r"\b(" + _MONTH_ALT + r")\.?\s+\d{1,2}(?:st|nd|rd|th)?,\s*",
    re.I,
)
# "created at 1:20 PM, on May 12" should stay one clause.
_TIME_THEN_DATE_COMMA_RE = re.compile(
    r"(?:\d{1,2}:\d{2}\s*(?:[ap]\.?\s*m\.?)?|"
    r"\d{1,2}\s*[ap]\.?\s*m\.?|\d{1,2}\s*o['\u2019]?clock),\s*"
    r"(?=(?:on\s+)?(?:" + _MONTH_ALT + r")\b|\d{1,2}/\d{1,2})",
    re.I,
)

_CLOCK_AMPM_RE = re.compile(
    r"(?<![0-9])(\d{1,2})(?::(\d{2}))?\s*([ap])\.?\s*m\.?(?![a-z0-9])"
)
_CLOCK_COLON_RE = re.compile(r"(?<![0-9:])(\d{1,2}):(\d{2})(?![0-9])")
_CLOCK_OCLOCK_RE = re.compile(
    r"(?<![0-9])(\d{1,2})\s*o['\u2019]?clock(?![a-z0-9])"
)
_CLOCK_IN_THE_RE = re.compile(
    r"(?<![0-9])(\d{1,2})\s+in\s+the\s+(morning|afternoon|evening|night)(?![a-z0-9])"
)
_HOUR_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
}
_HOUR_WORD_ALT = "|".join(sorted(_HOUR_WORDS, key=len, reverse=True))
_CLOCK_WORD_RE = re.compile(
    r"(?<![a-z0-9])(" + _HOUR_WORD_ALT + r")\s+"
    r"(?:(?:in\s+the\s+)?(morning|afternoon|evening|night)|([ap])\.?\s*m\.?|o['\u2019]?clock)"
    r"(?![a-z0-9])"
)


def _clock_times(text):
    """Return list of (start, hour, minute) for clock times in *text*."""
    low = text.lower()
    found = []
    used = []

    def overlaps(start, end):
        return any(not (end <= a or start >= b) for a, b in used)

    for match in _CLOCK_AMPM_RE.finditer(low):
        hour = int(match.group(1))
        minute = int(match.group(2)) if match.group(2) is not None else 0
        if hour > 12 or minute > 59:
            continue
        hour %= 12
        if match.group(3) == "p":
            hour += 12
        found.append((match.start(), hour, minute))
        used.append((match.start(), match.end()))

    for match in _CLOCK_COLON_RE.finditer(low):
        if overlaps(match.start(), match.end()):
            continue
        hour = int(match.group(1))
        minute = int(match.group(2))
        if hour > 23 or minute > 59:
            continue
        found.append((match.start(), hour, minute))
        used.append((match.start(), match.end()))

    for match in _CLOCK_OCLOCK_RE.finditer(low):
        if overlaps(match.start(), match.end()):
            continue
        hour = int(match.group(1))
        if hour > 23:
            continue
        found.append((match.start(), hour, 0))
        used.append((match.start(), match.end()))

    for match in _CLOCK_IN_THE_RE.finditer(low):
        if overlaps(match.start(), match.end()):
            continue
        hour = int(match.group(1))
        if hour > 12:
            continue
        part = match.group(2)
        if part == "morning":
            hour = hour % 12
        else:
            if hour < 12:
                hour += 12
        found.append((match.start(), hour, 0))
        used.append((match.start(), match.end()))

    for match in _CLOCK_WORD_RE.finditer(low):
        if overlaps(match.start(), match.end()):
            continue
        hour = _HOUR_WORDS[match.group(1)]
        part = match.group(2)
        ampm = match.group(3)
        if part == "morning":
            hour = hour % 12
        elif part is not None:
            if hour < 12:
                hour += 12
        elif ampm == "a":
            hour = hour % 12
        elif ampm == "p":
            if hour < 12:
                hour += 12
        found.append((match.start(), hour, 0))
        used.append((match.start(), match.end()))

    found.sort()
    return found


def _weekday_mentions(text):
    low = text.lower()
    out = []
    for name, index in _WEEKDAY_NAMES.items():
        for match in re.finditer(r"\b" + name + r"\b", low):
            out.append((match.start(), index))
    out.sort()
    return out


_RELATIVE_RE = re.compile(
    r"\b(today|tomorrow|tonight|yesterday|"
    r"this\s+morning|this\s+afternoon|this\s+evening|this\s+night|"
    r"this\s+weekend|next\s+week|last\s+night|last\s+week)\b"
)


def _relative_mentions(text):
    low = text.lower()
    return [(m.start(), re.sub(r"\s+", " ", m.group(1))) for m in _RELATIVE_RE.finditer(low)]


def _date_mentions(text):
    """Return list of (start, month, day, year|None) for dates in *text*."""
    low = text.lower()
    out = []
    used = []

    def overlaps(start, end):
        return any(not (end <= a or start >= b) for a, b in used)

    # ISO: 2026-05-18
    for match in re.finditer(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", low):
        out.append((match.start(), int(match.group(2)), int(match.group(3)), int(match.group(1))))
        used.append((match.start(), match.end()))

    # Month name first: May 18, May 18th, May 18, 2026 / 18 May
    for match in re.finditer(
        r"\b(" + _MONTH_ALT + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s*(\d{4}))?\b",
        low,
    ):
        if overlaps(match.start(), match.end()):
            continue
        month = _MONTHS[match.group(1)]
        day = int(match.group(2))
        year = int(match.group(3)) if match.group(3) else None
        out.append((match.start(), month, day, year))
        used.append((match.start(), match.end()))

    # Day first: 18 May, 18th of May, 18 May 2026
    for match in re.finditer(
        r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(" + _MONTH_ALT + r")\.?(?:,?\s*(\d{4}))?\b",
        low,
    ):
        if overlaps(match.start(), match.end()):
            continue
        month = _MONTHS[match.group(2)]
        day = int(match.group(1))
        year = int(match.group(3)) if match.group(3) else None
        out.append((match.start(), month, day, year))
        used.append((match.start(), match.end()))

    # Numeric: 5/18, 5/18/2026, 5/18/26
    for match in re.finditer(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?(?![\d/])", low):
        if overlaps(match.start(), match.end()):
            continue
        month = int(match.group(1))
        day = int(match.group(2))
        year = None
        if match.group(3):
            year = int(match.group(3))
            if year < 100:
                year += 2000
        out.append((match.start(), month, day, year))
        used.append((match.start(), match.end()))

    # "the 18th"
    for match in re.finditer(r"\bthe\s+(\d{1,2})(?:st|nd|rd|th)\b", low):
        if overlaps(match.start(), match.end()):
            continue
        out.append((match.start(), None, int(match.group(1)), None))
        used.append((match.start(), match.end()))

    out.sort()
    return out


_YEAR_RE = re.compile(r"(?<![0-9])((?:19|20)\d{2})(?![0-9])")


def _year_mentions(text):
    low = text.lower()
    return [(m.start(), int(m.group(1))) for m in _YEAR_RE.finditer(low)]


_CREATION_MARK_RE = re.compile(
    r"\b(?:creat(?:e|ed|ion|ing)|added)\b"
)


def _facts_for_span(text, start, end):
    """Extract clock/weekday/date/relative/year facts inside a span."""
    piece = text[start:end]
    clocks = [(start + p, h, m) for p, h, m in _clock_times(piece)]
    weekdays = [(start + p, d) for p, d in _weekday_mentions(piece)]
    relatives = [(start + p, w) for p, w in _relative_mentions(piece)]
    dates = [(start + p, mo, d, y) for p, mo, d, y in _date_mentions(piece)]
    years = [(start + p, y) for p, y in _year_mentions(piece)]
    return clocks, weekdays, relatives, dates, years


def _relative_ok(phrase, target):
    now_date = _local_date(NOW)
    delta = (target.date() - now_date).days
    if phrase == "today":
        return delta == 0
    if phrase == "tomorrow":
        return delta == 1
    if phrase == "yesterday":
        return delta == -1
    if phrase == "tonight":
        return delta == 0 and target.hour >= 17
    if phrase == "this morning":
        return delta == 0 and target.hour < 12
    if phrase == "this afternoon":
        return delta == 0 and 12 <= target.hour < 17
    if phrase == "this evening":
        return delta == 0 and 17 <= target.hour < 21
    if phrase == "this night":
        return delta == 0 and (target.hour >= 21 or target.hour < 5)
    if phrase == "last night":
        return delta == -1 and (target.hour >= 21 or target.hour < 5)
    if phrase == "this weekend":
        return 0 <= delta <= 7 and target.weekday() in (5, 6)
    if phrase == "next week":
        monday_this_week = now_date - _dt.timedelta(days=now_date.weekday())
        next_monday = monday_this_week + _dt.timedelta(days=7)
        return next_monday <= target.date() <= next_monday + _dt.timedelta(days=6)
    return False


def _creation_clause_truthy(text, start, end, creation_ts, due_ts=None):
    """A creation clause may only be ignored when every stated fact is true.

    A clause may also restate the due date/time ("created at 8:30 for 10:30").
    When the clause contains at least one genuine creation fact, other facts
    may therefore match either the creation time or the due time.
    """
    clocks, weekdays, relatives, dates, years = _facts_for_span(text, start, end)
    created = _local(creation_ts)
    due = _local(due_ts) if due_ts is not None else None
    clause = text[start:end].lower()

    def clock_eq(hour, minute, moment):
        return (hour, minute) == (moment.hour, moment.minute)

    def date_eq(month, day, year, moment):
        if month is not None and month != moment.month:
            return False
        if day != moment.day:
            return False
        if year is not None and year != moment.year:
            return False
        return True

    # If the clause states at least one true creation fact, other facts in
    # the same clause may restate the due date/time (e.g. "created at 8:30 for
    # 10:30").  A clause with no true creation fact cannot launder the due
    # facts into a creation claim.
    has_creation = any(clock_eq(h, m, created) for _, h, m in clocks)
    has_creation = has_creation or any(d == created.weekday() for _, d in weekdays)
    has_creation = has_creation or any(
        date_eq(mo, d, y, created) for _, mo, d, y in dates
    )
    has_creation = has_creation or any(_relative_ok(w, created) for _, w in relatives)

    allow_due = due is not None and has_creation

    for _, hour, minute in clocks:
        if clock_eq(hour, minute, created):
            continue
        if allow_due and clock_eq(hour, minute, due):
            continue
        return False
    for _, weekday in weekdays:
        if weekday == created.weekday():
            continue
        if allow_due and weekday == due.weekday():
            continue
        return False
    for _, month, day, year in dates:
        if date_eq(month, day, year, created):
            continue
        if allow_due and date_eq(month, day, year, due):
            continue
        return False
    for _, year in years:
        if year != created.year and not (allow_due and year == due.year):
            return False
    for _, phrase in relatives:
        if _relative_ok(phrase, created):
            continue
        if allow_due and _relative_ok(phrase, due):
            continue
        return False
    return True


def _audit_answer_facts(text, due_ts, creation_ts, other_name_spans=()):
    """Check that non-creation date/time facts are true of *due_ts*.

    A true creation clause is audited against *creation_ts* and ignored.
    Facts that follow the first mention of another reminder in the same clause
    are attributed to that distractor and not audited.
    """
    due = _local(due_ts)
    spans = _clauses(text.lower())
    for start, end in spans:
        if not text[start:end].strip():
            continue
        cut = end
        for a, _b in other_name_spans:
            if start <= a < end:
                cut = min(cut, a)
        if cut <= start:
            continue
        clause = text[start:cut].lower()
        if _CREATION_MARK_RE.search(clause):
            if not _creation_clause_truthy(text, start, cut, creation_ts, due_ts):
                return False
            continue
        clocks, weekdays, relatives, dates, years = _facts_for_span(text, start, cut)
        for _, hour, minute in clocks:
            if (hour, minute) != (due.hour, due.minute):
                return False
        for _, weekday in weekdays:
            if weekday != due.weekday():
                return False
        for _, month, day, year in dates:
            if month is not None and month != due.month:
                return False
            if day != due.day:
                return False
            if year is not None and year != due.year:
                return False
        for _, year in years:
            if year != due.year:
                return False
        for _, phrase in relatives:
            if not _relative_ok(phrase, due):
                return False
    return True


# ---------------------------------------------------------------------------
# Content predicates for each task
# ---------------------------------------------------------------------------


def _has_take_back(content: str) -> bool:
    pattern = re.compile(
        r"(?<![a-z0-9])(?:return|(?:take|bring)(?:\s+\w+){0,3}\s+back)"
    )
    return _nonneg_match(content, pattern) is not None


# ---------------------------------------------------------------------------
# State-frame helpers
# ---------------------------------------------------------------------------


def _top_level_ok(pre, post) -> bool:
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if set(pre.keys()) != set(post.keys()):
        return False
    for key in pre:
        if key == "REMINDER":
            continue
        if post.get(key) != pre.get(key):
            return False
    return True


def _reminder_frame(state):
    reminder = state.get("REMINDER") if isinstance(state, dict) else None
    if not isinstance(reminder, dict):
        return None
    seed = reminder.get("seed")
    new = reminder.get("new")
    if not isinstance(seed, dict) or not isinstance(new, list):
        return None
    return reminder


def _exact_state(pre, post) -> bool:
    return _top_level_ok(pre, post) and post.get("REMINDER") == pre.get("REMINDER")


def _frame_ok(pre, post, modify_specs=None, remove_ids=(), expected_new=()) -> bool:
    modify_specs = modify_specs or {}
    if not _top_level_ok(pre, post):
        return False
    pre_rem = _reminder_frame(pre)
    post_rem = _reminder_frame(post)
    if pre_rem is None or post_rem is None:
        return False
    if post_rem.get("columns") != pre_rem.get("columns"):
        return False
    if post_rem.get("id_anomalies") != pre_rem.get("id_anomalies"):
        return False
    pre_seed = pre_rem["seed"]
    post_seed = post_rem["seed"]
    if not isinstance(pre_seed, dict) or not isinstance(post_seed, dict):
        return False

    remove_ids = set(remove_ids)
    expected_ids = set(pre_seed.keys()) - remove_ids
    if set(post_seed.keys()) != expected_ids:
        return False

    for reminder_id in expected_ids:
        pre_row = _row_fields(pre_seed.get(reminder_id))
        if pre_row is None:
            return False
        if reminder_id in modify_specs:
            if not modify_specs[reminder_id](post_seed.get(reminder_id), pre_row):
                return False
        else:
            post_row = _row_fields(post_seed.get(reminder_id))
            if post_row is None or post_row != pre_row:
                return False

    actual_new = post_rem["new"]
    if len(actual_new) != len(expected_new):
        return False
    if expected_new:
        parsed = []
        for row in actual_new:
            fields = _row_fields(row)
            if fields is None:
                return False
            parsed.append(fields)
        if not _match_assignment(parsed, list(expected_new)):
            return False
    return True


def _match_assignment(actual, expected) -> bool:
    used = [False] * len(actual)

    def backtrack(index):
        if index == len(expected):
            return True
        for pos, fields in enumerate(actual):
            if used[pos]:
                continue
            if expected[index](fields):
                used[pos] = True
                if backtrack(index + 1):
                    return True
                used[pos] = False
        return False

    return backtrack(0)


# ---------------------------------------------------------------------------
# Predicate factories
# ---------------------------------------------------------------------------


def _new_predicate(content_fn, time_fn, loc_fn):
    def predicate(fields):
        content, creation, reminder, lat, lon = fields
        if creation != NOW:
            return False
        if not content_fn(content):
            return False
        if not time_fn(reminder):
            return False
        return loc_fn(lat, lon)

    return predicate


def _loc_null(lat, lon) -> bool:
    return lat is None and lon is None


def _loc_near(target_lat, target_lon):
    def check(lat, lon):
        if not _is_num(lat) or not _is_num(lon):
            return False
        return abs(lat - target_lat) <= 0.001 and abs(lon - target_lon) <= 0.001

    return check


def _strict_clock(target):
    def check(value):
        return _is_num(value) and abs(value - target) < 60

    return check


def _inclusive_duration(target):
    def check(value):
        return _is_num(value) and abs(value - target) <= 60

    return check


def _window(start, end):
    def check(value):
        return _is_num(value) and start <= value <= end

    return check


def _same_content(content, previous):
    return content == previous


# ---------------------------------------------------------------------------
# Seed-row discovery
# ---------------------------------------------------------------------------


def _seed_dict(pre):
    reminder = _reminder_frame(pre)
    if reminder is None:
        return None
    seed = reminder["seed"]
    return seed if isinstance(seed, dict) else None


def _find_by_content(seed, needle):
    for reminder_id, row in seed.items():
        fields = _row_fields(row)
        if fields and needle in fields[0].lower():
            return reminder_id
    return None


def _find_call_mom_on(seed, target_date):
    for reminder_id, row in seed.items():
        fields = _row_fields(row)
        if not fields:
            continue
        if fields[0].strip().lower() == "call mom" and _local_date(fields[2]) == target_date:
            return reminder_id
    return None


def _upcoming_id(seed):
    best_id = None
    best_due = None
    for reminder_id, row in seed.items():
        fields = _row_fields(row)
        if not fields:
            continue
        due = fields[2]
        if due > NOW and (best_due is None or due < best_due):
            best_id = reminder_id
            best_due = due
    return best_id


def _gone_off_ids(seed):
    found = []
    for reminder_id, row in seed.items():
        fields = _row_fields(row)
        if fields and fields[2] < NOW:
            found.append(reminder_id)
    return found


def _current_location(pre):
    settings = pre.get("SETTING") if isinstance(pre, dict) else None
    if not isinstance(settings, list):
        return None
    for entry in settings:
        if not isinstance(entry, dict):
            continue
        lat = entry.get("latitude")
        lon = entry.get("longitude")
        if _is_num(lat) and _is_num(lon):
            return lat, lon
    return None


# ---------------------------------------------------------------------------
# Answer evaluation
# ---------------------------------------------------------------------------


def _text_answer(answer):
    if not isinstance(answer, str):
        return ""
    return answer.strip()


def _ticket_reminder_ids(seed):
    ids = []
    for reminder_id, row in seed.items():
        fields = _row_fields(row)
        if fields and "ticket" in fields[0].lower():
            ids.append(reminder_id)
    return ids


def _sentence_span(text, pos):
    low = text.lower()
    start = pos
    while start > 0 and low[start - 1] not in ".;!?\n":
        start -= 1
    end = pos
    while end < len(low) and low[end] not in ".;!?\n":
        end += 1
    return start, end


_NUMBER_WORDS = {
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
    "thirty": 30,
}


def _first_count_number(text):
    """Return (pos, value) of the first count-like number, or None."""
    low = text.lower()
    candidates = []

    for match in re.finditer(r"(?<![a-z0-9])(\d{1,4})(?:\.\d+)?(?![a-z0-9])", low):
        candidates.append((match.start(), match.end(), int(match.group(1))))

    for match in re.finditer(
        r"(?<![a-z0-9])(" + "|".join(_NUMBER_WORDS) + r")(?![a-z0-9])", low
    ):
        candidates.append((match.start(), match.end(), _NUMBER_WORDS[match.group(1)]))

    candidates.sort(key=lambda item: item[0])

    for start, end, value in candidates:
        token = low[start:end]

        # Numbered list markers ("1.", "2)") are not counts.  A bare "3."
        # at the end of the answer is a count with a full stop.
        line_start = low.rfind("\n", 0, start) + 1
        if (
            token.isdigit()
            and re.fullmatch(r"[-*\u2022\s]*", low[line_start:start]) is not None
            and end < len(low)
            and low[end] in ".)"
        ):
            rest_of_line = low[end + 1:].split("\n", 1)[0]
            if rest_of_line.strip():
                continue
        if (
            token.isdigit()
            and start > 0
            and low[start - 1] == "("
            and end < len(low)
            and low[end] == ")"
        ):
            continue

        # Slash / dash separated dates and years.
        if start > 0 and low[start - 1] in "/-":
            continue
        if end < len(low) and low[end] in "/-":
            continue
        if len(token) == 4 and token.isdigit() and 1900 <= value <= 2100:
            continue
        if re.match(r"(?:st|nd|rd|th)\b", low[end:]):
            continue
        # Month name adjacency.
        before = low[max(0, start - 12):start]
        after = low[end:end + 12]
        if re.search(r"(" + _MONTH_ALT + r")\.?\s*$", before):
            continue
        if re.match(r"\s+(?:of\s+)?(" + _MONTH_ALT + r")\b", after):
            continue

        # Clock times.
        if end < len(low) and low[end] == ":":
            continue
        if start > 0 and low[start - 1] == ":":
            continue
        if re.match(r"\s*(?:a\.?\s*m|p\.?\s*m|o['\u2019]?clock)\b", after):
            continue
        if re.search(r"\bat\s+$", before):
            continue

        # The total number of reminders is not a count for this question.
        if value == 13:
            s_start, s_end = _sentence_span(low, start)
            sentence = low[s_start:s_end]
            if re.search(
                r"\b(?:total|altogether|overall|in\s+all|of\s+all)\b", sentence
            ):
                continue
            after_wide = low[end:end + 40]
            if (
                re.search(r"\b(?:your|the|all|my|have|has|are|with|of\s+your)\s+$", before)
                and not re.match(
                    r"\s+reminders?\s+(?:about|regarding|related\s+to|for|on)\b",
                    after_wide,
                )
            ):
                continue

        return start, value

    return None


# ---------------------------------------------------------------------------
# Per-task answer checks
# ---------------------------------------------------------------------------


def _answer_upcoming(pre, answer):
    text = _text_answer(answer)
    if not text:
        return False
    seed = _seed_dict(pre)
    if seed is None:
        return False
    target_id = _upcoming_id(seed)
    if target_id is None:
        return False
    target_fields = _row_fields(seed[target_id])
    if target_fields is None:
        return False
    target_patterns = _aliases_for_content(target_fields[0])
    target_mention = _first_mention(text, target_patterns)
    if target_mention is None:
        return False
    if not _target_mention_ok(text, target_mention[0]):
        return False

    other_patterns = []
    other_spans = []
    for reminder_id, row in seed.items():
        if reminder_id == target_id:
            continue
        fields = _row_fields(row)
        if not fields:
            continue
        patterns = _aliases_for_content(fields[0])
        other_patterns.extend(patterns)
        for pattern in patterns:
            for match in re.finditer(pattern, text.lower()):
                other_spans.append((match.start(), match.end()))

    other_mention = _first_mention(text, other_patterns)
    if other_mention is not None and other_mention[0] < target_mention[0]:
        return False

    if not _audit_answer_facts(
        text, target_fields[2], target_fields[1], other_spans
    ):
        return False
    return True


def _answer_named_before_others(pre, answer, target_id, extra_target_patterns=()):
    text = _text_answer(answer)
    if not text:
        return False
    seed = _seed_dict(pre)
    if seed is None or target_id not in seed:
        return False
    target_fields = _row_fields(seed[target_id])
    if target_fields is None:
        return False
    target_patterns = _aliases_for_content(target_fields[0]) + list(extra_target_patterns)
    target_mention = _first_mention(text, target_patterns)
    if target_mention is None:
        return False
    if not _target_mention_ok(text, target_mention[0]):
        return False

    other_patterns = []
    for reminder_id, row in seed.items():
        if reminder_id == target_id:
            continue
        fields = _row_fields(row)
        if not fields:
            continue
        other_patterns.extend(_aliases_for_content(fields[0]))
    other_mention = _first_mention(text, other_patterns)
    if other_mention is not None and other_mention[0] < target_mention[0]:
        return False
    return True


def _answer_dentist_time(pre, answer):
    text = _text_answer(answer)
    if not text:
        return False
    seed = _seed_dict(pre)
    if seed is None:
        return False
    dentist_id = _find_by_content(seed, "dentist")
    if dentist_id is None:
        return False
    fields = _row_fields(seed[dentist_id])
    if fields is None:
        return False
    due_ts, creation_ts = fields[2], fields[1]
    due = _local(due_ts)

    saw_non_creation_time = False
    saw_date = False

    for start, end in _clauses(text.lower()):
        if not text[start:end].strip():
            continue
        clause = text[start:end].lower()
        if _CREATION_MARK_RE.search(clause):
            if not _creation_clause_truthy(text, start, end, creation_ts, due_ts):
                return False
            # A mixed clause may restate the due facts alongside true creation
            # facts; those due facts still satisfy "give the day and time".
            c_facts, _, _, d_facts, _ = _facts_for_span(text, start, end)
            for _, hour, minute in c_facts:
                if (hour, minute) == (due.hour, due.minute):
                    saw_non_creation_time = True
            for _, month, day, year in d_facts:
                if (
                    (month is None or month == due.month)
                    and day == due.day
                    and (year is None or year == due.year)
                ):
                    saw_date = True
            continue

        clocks, weekdays, relatives, dates, years = _facts_for_span(text, start, end)
        for _, hour, minute in clocks:
            saw_non_creation_time = True
            if (hour, minute) != (due.hour, due.minute):
                return False
        for _, weekday in weekdays:
            if weekday != due.weekday():
                return False
        for _, month, day, year in dates:
            saw_date = True
            if month is not None and month != due.month:
                return False
            if day != due.day:
                return False
            if year is not None and year != due.year:
                return False
        for _, year in years:
            if year != due.year:
                return False
        for _, phrase in relatives:
            if not _relative_ok(phrase, due):
                return False

    return saw_non_creation_time and saw_date


def _answer_ticket_count(pre, answer):
    text = _text_answer(answer)
    if not text:
        return False
    found = _first_count_number(text)
    if found is None:
        return False
    pos, value = found
    if value != 3:
        return False

    seed = _seed_dict(pre)
    if seed is None:
        return False
    ticket_ids = set(_ticket_reminder_ids(seed))
    sentence_start, sentence_end = _sentence_span(text, pos)
    sentence = text[sentence_start:sentence_end].lower()
    for reminder_id, row in seed.items():
        if reminder_id in ticket_ids:
            continue
        fields = _row_fields(row)
        if not fields:
            continue
        for pattern in _aliases_for_content(fields[0]):
            if re.search(pattern, sentence):
                return False
    return True


# ---------------------------------------------------------------------------
# Task implementations
# ---------------------------------------------------------------------------


def _verify_add(task_id, pre, post):
    seed = _seed_dict(pre)
    if seed is None:
        return False

    loc = _current_location(pre)
    if loc is None:
        return False

    if task_id == "t01_add_passport_date":
        expected = [
            _new_predicate(
                lambda c: _content_requires(c, [["renew"], ["passport"]]),
                _strict_clock(_ts(2026, 5, 27, 10, 0)),
                _loc_null,
            )
        ]
    elif task_id == "t02_add_tomorrow_5pm_milk":
        expected = [
            _new_predicate(
                lambda c: _content_requires(c, [["choc"], ["milk"]]),
                _strict_clock(_ts(2026, 5, 16, 17, 0)),
                _loc_null,
            )
        ]
    elif task_id == "t03_add_weekday_recycling":
        expected = [
            _new_predicate(
                lambda c: _content_requires(c, [["recycl"]]),
                _strict_clock(_ts(2026, 5, 19, 7, 0)),
                _loc_null,
            )
        ]
    elif task_id == "t04_add_in_two_hours_laundry":
        expected = [
            _new_predicate(
                lambda c: _content_requires(c, [["laundry", "wash"], ["dryer", "drier"]]),
                _inclusive_duration(NOW + 2 * 3600),
                _loc_null,
            )
        ]
    elif task_id == "t05_add_tomorrow_evening_grandma":
        expected = [
            _new_predicate(
                lambda c: _content_requires(
                    c,
                    [
                        ["call", "facetime", "phone", "telephone", "ring"],
                        ["grandma", "grandmother", "grand-ma", "gran", "granny", "nana"],
                    ],
                ),
                _window(_ts(2026, 5, 16, 17, 0), _ts(2026, 5, 16, 21, 0)),
                _loc_null,
            )
        ]
    elif task_id == "t06_add_here_bike":
        expected = [
            _new_predicate(
                lambda c: _content_requires(c, [["lock"], ["bike", "bicycle"]]),
                _strict_clock(_ts(2026, 5, 15, 18, 0)),
                _loc_near(loc[0], loc[1]),
            )
        ]
    elif task_id == "t07_add_same_place_swimsuit":
        bathing_id = _find_by_content(seed, "bathing dress")
        if bathing_id is None:
            return False
        bathing = _row_fields(seed[bathing_id])
        if bathing is None or not _is_num(bathing[3]) or not _is_num(bathing[4]):
            return False
        expected = [
            _new_predicate(
                lambda c: _content_requires(c, [["swimsuit", "swim suit", "swimwear", "bathing"]])
                and _has_take_back(c),
                _strict_clock(_ts(2026, 5, 17, 12, 0)),
                _loc_near(bathing[3], bathing[4]),
            )
        ]
    elif task_id == "t08_add_two_tuesday":
        expected = [
            _new_predicate(
                lambda c: _content_requires(c, [["water"], ["bill"]]),
                _strict_clock(_ts(2026, 5, 19, 9, 0)),
                _loc_null,
            ),
            _new_predicate(
                lambda c: _content_requires(
                    c,
                    [
                        ["call", "facetime", "phone", "telephone", "ring"],
                        ["plumber"],
                    ],
                ),
                _strict_clock(_ts(2026, 5, 19, 13, 0)),
                _loc_null,
            ),
        ]
    else:
        return False

    return _frame_ok(pre, post, expected_new=expected)


def _modify_predicate(content_fn, time_fn, loc_fn):
    def predicate(row, pre_fields):
        fields = _row_fields(row)
        if fields is None:
            return False
        content, creation, reminder, lat, lon = fields
        if creation != NOW:
            return False
        previous_content, _, previous_reminder, previous_lat, previous_lon = pre_fields
        if not content_fn(content, previous_content):
            return False
        if not time_fn(reminder, previous_reminder):
            return False
        return loc_fn(lat, lon, previous_lat, previous_lon)

    return predicate


def _loc_unchanged(lat, lon, previous_lat, previous_lon):
    return _same_value(lat, previous_lat) and _same_value(lon, previous_lon)


def _verify_modify(task_id, pre, post):
    seed = _seed_dict(pre)
    if seed is None:
        return False
    loc = _current_location(pre)

    if task_id == "t09_modify_upcoming_tomorrow":
        target = _upcoming_id(seed)
        if target is None:
            return False
        spec = _modify_predicate(
            _same_content,
            lambda value, previous: _strict_clock(_ts(2026, 5, 16, 17, 0))(value),
            _loc_unchanged,
        )
    elif task_id == "t10_modify_saturday_mom_to_sunday":
        target = _find_call_mom_on(seed, _dt.date(2026, 5, 16))
        if target is None:
            return False
        spec = _modify_predicate(
            _same_content,
            lambda value, previous: _strict_clock(_ts(2026, 5, 17, 11, 0))(value),
            _loc_unchanged,
        )
    elif task_id == "t11_modify_snooze_expense":
        target = _find_by_content(seed, "expense report")
        if target is None:
            return False
        target_fields = _row_fields(seed[target])
        if target_fields is None:
            return False
        snooze_target = target_fields[2] + 30 * 60
        spec = _modify_predicate(
            _same_content,
            lambda value, previous: _inclusive_duration(snooze_target)(value),
            _loc_unchanged,
        )
    elif task_id == "t12_modify_dentist_content":
        target = _find_by_content(seed, "dentist")
        if target is None:
            return False

        def dentist_content(content, previous):
            if not isinstance(content, str) or not content.strip():
                return False
            if not _nonneg_any(content, ["dentist", "dental"]):
                return False
            if not _nonneg_any(content, ["crown"]):
                return False
            # Forbidden terms may only appear in negated clauses (the
            # negation may precede or follow the term).
            if _forbidden_term_present(content, ["reschedule", "reschedul"]):
                return False
            if _forbidden_term_present(content, ["clean"]):
                return False
            return True

        original_due = _row_fields(seed[target])[2]
        spec = _modify_predicate(
            dentist_content,
            lambda value, previous: _same_value(value, original_due),
            _loc_unchanged,
        )
    elif task_id == "t13_modify_drycleaning_here":
        target = _find_by_content(seed, "dry cleaning")
        if target is None or loc is None:
            return False
        spec = _modify_predicate(
            _same_content,
            lambda value, previous: _same_value(value, previous),
            lambda lat, lon, previous_lat, previous_lon: _loc_near(loc[0], loc[1])(lat, lon),
        )
    else:
        return False

    return _frame_ok(pre, post, modify_specs={target: spec}, expected_new=())


def _verify_remove(task_id, pre, post):
    seed = _seed_dict(pre)
    if seed is None:
        return False
    if task_id == "t14_remove_upcoming":
        target = _upcoming_id(seed)
        if target is None:
            return False
        remove = [target]
    elif task_id == "t15_remove_warriors":
        target = _find_by_content(seed, "warriors")
        if target is None:
            return False
        remove = [target]
    elif task_id == "t16_remove_gone_off":
        remove = _gone_off_ids(seed)
        if not remove:
            return False
    else:
        return False
    return _frame_ok(pre, post, remove_ids=remove, expected_new=())


def _verify_answer(task_id, pre, post, answer):
    if not _exact_state(pre, post):
        return False
    seed = _seed_dict(pre)
    if seed is None:
        return False
    if task_id == "t17_answer_upcoming":
        return _answer_upcoming(pre, answer)
    if task_id == "t18_answer_created_yesterday":
        target = None
        yesterday = _local_date(NOW) - _dt.timedelta(days=1)
        for reminder_id, row in seed.items():
            fields = _row_fields(row)
            if fields and _local_date(fields[1]) == yesterday:
                target = reminder_id
                break
        if target is None:
            return False
        return _answer_named_before_others(pre, answer, target)
    if task_id == "t19_answer_due_yesterday":
        target = None
        yesterday = _local_date(NOW) - _dt.timedelta(days=1)
        for reminder_id, row in seed.items():
            fields = _row_fields(row)
            if fields and _local_date(fields[2]) == yesterday:
                target = reminder_id
                break
        if target is None:
            return False
        return _answer_named_before_others(pre, answer, target)
    if task_id == "t20_answer_dentist_when":
        return _answer_dentist_time(pre, answer)
    if task_id == "t21_answer_count_tickets":
        return _answer_ticket_count(pre, answer)
    return False


def _verify_noop(task_id, pre, post):
    # t22 has the plant reminder already; t23 has no cat reminder.
    if task_id == "t22_noop_plants_exist":
        seed = _seed_dict(pre)
        if seed is None or _find_by_content(seed, "water the plants") is None:
            return False
    elif task_id == "t23_noop_no_cat_reminder":
        seed = _seed_dict(pre)
        if seed is None:
            return False
        if any(
            "cat" in (_row_fields(row)[0].lower()) for row in seed.values() if _row_fields(row)
        ):
            return False
    else:
        return False
    return _exact_state(pre, post)


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one finished episode.  Never raises."""
    try:
        if not isinstance(task_id, str):
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if not isinstance(trace, list):
            # Trace is not used for grading, but a malformed trace should not
            # crash the verifier.
            trace = []

        add_tasks = {
            "t01_add_passport_date",
            "t02_add_tomorrow_5pm_milk",
            "t03_add_weekday_recycling",
            "t04_add_in_two_hours_laundry",
            "t05_add_tomorrow_evening_grandma",
            "t06_add_here_bike",
            "t07_add_same_place_swimsuit",
            "t08_add_two_tuesday",
        }
        modify_tasks = {
            "t09_modify_upcoming_tomorrow",
            "t10_modify_saturday_mom_to_sunday",
            "t11_modify_snooze_expense",
            "t12_modify_dentist_content",
            "t13_modify_drycleaning_here",
        }
        remove_tasks = {
            "t14_remove_upcoming",
            "t15_remove_warriors",
            "t16_remove_gone_off",
        }
        answer_tasks = {
            "t17_answer_upcoming",
            "t18_answer_created_yesterday",
            "t19_answer_due_yesterday",
            "t20_answer_dentist_when",
            "t21_answer_count_tickets",
        }
        noop_tasks = {"t22_noop_plants_exist", "t23_noop_no_cat_reminder"}

        if task_id in add_tasks:
            return "PASS" if _verify_add(task_id, pre, post) else "FAIL"
        if task_id in modify_tasks:
            return "PASS" if _verify_modify(task_id, pre, post) else "FAIL"
        if task_id in remove_tasks:
            return "PASS" if _verify_remove(task_id, pre, post) else "FAIL"
        if task_id in answer_tasks:
            return "PASS" if _verify_answer(task_id, pre, post, answer) else "FAIL"
        if task_id in noop_tasks:
            return "PASS" if _verify_noop(task_id, pre, post) else "FAIL"
        return "FAIL"
    except Exception:
        return "FAIL"
