"""Grader for the reminder-app evaluation tasks."""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from datetime import date, timedelta


NOW = 1778862600.0

TOP_KEYS = {"CONTACT", "MESSAGING", "REMINDER", "SANDBOX", "SETTING"}
REMINDER_KEYS = {"columns", "id_anomalies", "new", "seed"}
NEW_ROW_KEYS = {
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
}

ACTIVE_TASKS = {
    "t01_add_passport_date",
    "t02_add_tomorrow_5pm_milk",
    "t03_add_weekday_recycling",
    "t04_add_in_two_hours_laundry",
    "t05_add_tomorrow_evening_grandma",
    "t06_add_here_bike",
    "t07_add_same_place_swimsuit",
    "t08_add_two_tuesday",
    "t09_modify_upcoming_tomorrow",
    "t10_modify_saturday_mom_to_sunday",
    "t11_modify_snooze_expense",
    "t12_modify_dentist_content",
    "t13_modify_drycleaning_here",
    "t14_remove_upcoming",
    "t15_remove_warriors",
    "t16_remove_gone_off",
}
QUESTION_TASKS = {
    "t17_answer_upcoming",
    "t18_answer_created_yesterday",
    "t19_answer_due_yesterday",
    "t20_answer_dentist_when",
    "t21_answer_count_tickets",
}
NOOP_TASKS = {"t22_noop_plants_exist", "t23_noop_no_cat_reminder"}
ALL_TASKS = ACTIVE_TASKS | QUESTION_TASKS | NOOP_TASKS

BATHING_DRESS_ID = "54f20be9-eac3-5e76-8e57-724e48d3d477"
SAT_MOM_ID = "fc00981c-b277-521a-87b8-99f7e61894f0"
EXPENSE_ID = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
DENTIST_ID = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
DRYCLEAN_ID = "5c43aa33-07a9-5554-a147-c446d7330c7a"
WARRIORS_ID = "815135de-edc2-594e-a160-165c92cfa089"
GONE_OFF_IDS = {
    "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
    "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
    "da2b856e-9390-511f-bcbe-7005f72cbf5e",
}

T01_TARGET = 1779901200.0  # 2026-05-27 10:00 PDT
T02_TARGET = 1778976000.0  # 2026-05-16 17:00 PDT
T03_TARGET = 1779199200.0  # 2026-05-19 07:00 PDT
T04_TARGET = 1778869800.0  # 2026-05-15 11:30 PDT (now + 2h)
T05_WINDOW = (1778976000.0, 1778990400.0)  # 2026-05-16 17:00..21:00 PDT
T06_TARGET = 1778893200.0  # 2026-05-15 18:00 PDT
T07_TARGET = 1779044400.0  # 2026-05-17 12:00 PDT
T08_TARGETS = (1779206400.0, 1779220800.0)  # 2026-05-19 09:00 and 13:00 PDT
T09_TARGET = 1778976000.0  # 2026-05-16 17:00 PDT
T10_TARGET = 1779040800.0  # 2026-05-17 11:00 PDT
T11_TARGET = 1778887800.0  # 2026-05-15 16:30 PDT (due + 30m)

DATE_TODAY = (2026, 5, 15)
DATE_T17_DUE = (2026, 5, 15)
DATE_T17_CREATED = (2026, 5, 15)
DATE_T20_DUE = (2026, 5, 18)
DATE_T20_CREATED = (2026, 5, 12)
T17_DUE_TS = 1778866200.0  # 10:30 PDT
T17_CREATED_TS = 1778859000.0  # 08:30 PDT
T20_DUE_TS = 1779120000.0  # 2026-05-18 09:00 PDT
T20_CREATED_TS = 1778617200.0  # 2026-05-12 13:20 PDT


def _canonical_row(value) -> str:
    try:
        return json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=True)
    except Exception:
        return repr(value)


def _multiset_equal(left, right) -> bool:
    if not isinstance(left, list) or not isinstance(right, list):
        return False
    return Counter(_canonical_row(row) for row in left) == Counter(
        _canonical_row(row) for row in right
    )


def _frame_unchanged(pre: dict, post: dict) -> bool:
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if set(pre.keys()) != set(post.keys()) or not TOP_KEYS.issubset(pre.keys()):
        return False
    if not _multiset_equal(pre.get("CONTACT"), post.get("CONTACT")):
        return False
    if not _multiset_equal(pre.get("MESSAGING"), post.get("MESSAGING")):
        return False
    if not _multiset_equal(pre.get("SETTING"), post.get("SETTING")):
        return False
    if pre.get("SANDBOX") != post.get("SANDBOX"):
        return False
    pre_rem = pre.get("REMINDER")
    post_rem = post.get("REMINDER")
    if not isinstance(pre_rem, dict) or not isinstance(post_rem, dict):
        return False
    if set(pre_rem.keys()) != REMINDER_KEYS or set(post_rem.keys()) != REMINDER_KEYS:
        return False
    if pre_rem.get("columns") != post_rem.get("columns"):
        return False
    if pre_rem.get("id_anomalies") != post_rem.get("id_anomalies"):
        return False
    if not isinstance(pre_rem.get("seed"), dict) or not isinstance(post_rem.get("seed"), dict):
        return False
    if not isinstance(pre_rem.get("new"), list) or not isinstance(post_rem.get("new"), list):
        return False
    return True


def _full_state_equal(pre: dict, post: dict) -> bool:
    if not _frame_unchanged(pre, post):
        return False
    pre_rem = pre["REMINDER"]
    post_rem = post["REMINDER"]
    return pre_rem["seed"] == post_rem["seed"] and pre_rem["new"] == post_rem["new"]


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _num_equal(value, target) -> bool:
    return _is_number(value) and value == target


def _within(value, target, strict: bool, bound: float = 60.0) -> bool:
    if not _is_number(value):
        return False
    if isinstance(value, float) and math.isnan(value):
        return False
    difference = abs(value - target)
    return difference < bound if strict else difference <= bound


def _in_window(value, low: float, high: float) -> bool:
    if not _is_number(value):
        return False
    if isinstance(value, float) and math.isnan(value):
        return False
    return low <= value <= high


def _coords_match(lat, lon, target_lat, target_lon) -> bool:
    if not _is_number(lat) or not _is_number(lon):
        return False
    for value in (lat, lon):
        if isinstance(value, float) and math.isnan(value):
            return False
    return (
        abs(lat - target_lat) <= 0.001 + 1e-12
        and abs(lon - target_lon) <= 0.001 + 1e-12
    )


def _coords_null(record: dict) -> bool:
    return record.get("latitude") is None and record.get("longitude") is None


def _valid_new_row_shape(row) -> bool:
    if not isinstance(row, dict) or set(row.keys()) != NEW_ROW_KEYS:
        return False
    if not isinstance(row.get("content"), str):
        return False
    if not _is_number(row.get("creation_timestamp")):
        return False
    if not _is_number(row.get("reminder_timestamp")):
        return False
    if not (row.get("latitude") is None or _is_number(row.get("latitude"))):
        return False
    if not (row.get("longitude") is None or _is_number(row.get("longitude"))):
        return False
    return True


def _seed_unchanged_except(pre: dict, post: dict, removed=(), modified=()) -> bool:
    pre_seed = pre["REMINDER"]["seed"]
    post_seed = post["REMINDER"]["seed"]
    removed_set = set(removed)
    modified_set = set(modified)
    if set(post_seed.keys()) - set(pre_seed.keys()):
        return False
    for reminder_id, old_record in pre_seed.items():
        if reminder_id in removed_set:
            if reminder_id in post_seed:
                return False
        elif reminder_id in modified_set:
            if reminder_id not in post_seed:
                return False
            new_record = post_seed[reminder_id]
            if not isinstance(new_record, dict) or not isinstance(old_record, dict):
                return False
            if set(new_record.keys()) != set(old_record.keys()):
                return False
        else:
            if reminder_id not in post_seed or post_seed[reminder_id] != old_record:
                return False
    return True


def _new_rows_valid(post: dict, count: int, check_creation: bool = True):
    rows = post["REMINDER"]["new"]
    if not isinstance(rows, list) or len(rows) != count:
        return None
    for row in rows:
        if not _valid_new_row_shape(row):
            return None
        if check_creation and not _num_equal(row["creation_timestamp"], NOW):
            return None
    return rows


def _modified_seed_record(post: dict, reminder_id: str):
    record = post["REMINDER"]["seed"].get(reminder_id)
    if not isinstance(record, dict):
        return None
    if not _num_equal(record.get("creation_timestamp"), NOW):
        return None
    return record


# ---------------------------------------------------------------------------
# Text matching helpers
# ---------------------------------------------------------------------------


_AFFIRMATIVE_PATTERNS = (
    r"\b(?:do\s+not|don'?t|dont|never)\s+(?:forget|fail)\s*(?:to)?\b",
    r"\bnot\s+to\s+forget\s+(?:to\s+)?\b",
    r"\bnot\s+only\b",
    r"\b(?:can'?t|cannot)\s+wait\s+(?:to\s+)?\b",
    r"\bno\s+(?:doubt|wonder|surprise)\b",
    r"\bno\s+later\s+than\b",
    r"\bnot\s+to\s+be\s+missed\b",
    r"\b(?:can'?t|cannot|don'?t|do\s+not)\s+miss\b",
)

_NEG_CUE = re.compile(
    r"\b(?:not|no|none|neither|nor|never|without|don'?t|dont|doesn'?t|doesnt|didn'?t|didnt|"
    r"won'?t|wont|can'?t|cant|cannot|shouldn'?t|shouldnt|isn'?t|isnt|"
    r"aren'?t|arent|wasn'?t|wasnt|weren'?t|werent|haven'?t|havent|"
    r"hasn'?t|hasnt|hadn'?t|hadnt|needn'?t|neednt|instead\s+of|"
    r"rather\s+than|no\s+need|skip|avoid|stop|cancel)\b",
    re.IGNORECASE | re.ASCII,
)

_SUFFIX_NEGATION = re.compile(
    r"\b(?:isn'?t|is\s+not|aren'?t|are\s+not|wasn'?t|was\s+not|weren'?t|"
    r"were\s+not|won'?t\s+be|will\s+not\s+be|not\s+(?:needed|necessary|required)|"
    r"no\s+longer|doesn'?t\s+need|don'?t\s+need|shouldn'?t|should\s+not|"
    r"mustn'?t|must\s+not|can'?t|cannot)\b",
    re.IGNORECASE | re.ASCII,
)

_CLAUSE_DELIM = re.compile(
    r"[,;:.!?\n\r()\[\]—–]|\s(?:but|however|while|whereas|though|although)\s",
    re.IGNORECASE | re.ASCII,
)


def _normalize_affirmative(text: str) -> str:
    for pattern in _AFFIRMATIVE_PATTERNS:
        text = re.sub(
            pattern,
            lambda match: " " * len(match.group(0)),
            text,
            flags=re.IGNORECASE | re.ASCII,
        )
    return text


def _clause_bounds(text: str, position: int) -> tuple[int, int]:
    start = 0
    end = len(text)
    for match in _CLAUSE_DELIM.finditer(text):
        if match.end() <= position:
            start = match.end()
        elif match.start() >= position:
            end = match.start()
            break
        else:
            # Position is inside a delimiter; treat the delimiter as a boundary.
            start = match.start()
            end = match.end()
            break
    return start, end


def _word_start(text: str, position: int) -> bool:
    if position <= 0:
        return True
    previous = text[position - 1]
    return not (previous.isalnum() or previous == "_")


def _regex_matches(text: str, pattern: str, normalized: bool = True):
    source = _normalize_affirmative(text) if normalized else text
    try:
        compiled = re.compile(pattern, re.IGNORECASE)
    except re.error:
        return []
    output = []
    for match in compiled.finditer(source):
        matched = match.group(0)
        if not matched.isascii():
            continue
        if not _word_start(source, match.start()):
            continue
        output.append((match, source))
    return output


def _is_negated_match(match, source: str) -> bool:
    start, end = match.span()
    segment_start, segment_end = _clause_bounds(source, start)
    prefix = source[segment_start:start]
    if _NEG_CUE.search(prefix):
        return True
    suffix = source[end:segment_end]
    if _SUFFIX_NEGATION.search(suffix):
        return True
    return False


def _has_positive_keyword(text: str, pattern: str) -> bool:
    for match, source in _regex_matches(text, pattern):
        if not _is_negated_match(match, source):
            return True
    return False


def _all_occurrences_negated(text: str, pattern: str) -> bool:
    for match, source in _regex_matches(text, pattern):
        if not _is_negated_match(match, source):
            return False
    return True


_PAT_RENEW = r"renew"
_PAT_PASSPORT = r"passport"
_PAT_CHOC = r"choc"
_PAT_MILK = r"milk"
_PAT_RECYCL = r"recycl"
_PAT_LAUNDRY = r"(?:laundr(?:y|ies)|wash)"
_PAT_DRYER = r"(?:dryer|drier)"
_PAT_CALL = r"(?:call|facetime|phone|telephone|ring)"
_PAT_GRANDMA = (
    r"(?:grandma(?:s)?|grandmother(?:s)?|grand-ma(?:s)?|granny|grannies|"
    r"nana(?:s)?|gran(?:s)?)(?![A-Za-z0-9_])"
)
_PAT_LOCK = r"lock"
_PAT_BIKE = r"(?:bik(?:e|ing)|bicycl(?:e|ing))"
_PAT_RETURN = (
    r"(?:return|(?:take|takes|taking|took|bring|brings|bringing|brought)\b"
    r"(?:\s+[A-Za-z0-9'-]+){0,4}\s+back\b)"
)
_PAT_SWIMSUIT = r"(?:swim[\s-]?suits?|swimwear|bathing)"
_PAT_WATER = r"water"
_PAT_BILL = r"bill"
_PAT_PLUMBER = r"plumber"
_PAT_DENTIST = r"(?:dentist|dental)"
_PAT_CROWN = r"crown"
_PAT_RESCHEDULE = r"re-?schedul"
_PAT_CLEANING = r"clean(?:ing|ings|s|ed)?(?![A-Za-z0-9_])"


def _content_t01(text: str) -> bool:
    return _has_positive_keyword(text, _PAT_RENEW) and _has_positive_keyword(text, _PAT_PASSPORT)


def _content_t02(text: str) -> bool:
    return _has_positive_keyword(text, _PAT_CHOC) and _has_positive_keyword(text, _PAT_MILK)


def _content_t03(text: str) -> bool:
    return _has_positive_keyword(text, _PAT_RECYCL)


def _content_t04(text: str) -> bool:
    return _has_positive_keyword(text, _PAT_LAUNDRY) and _has_positive_keyword(text, _PAT_DRYER)


def _content_t05(text: str) -> bool:
    return _has_positive_keyword(text, _PAT_CALL) and _has_positive_keyword(text, _PAT_GRANDMA)


def _content_t06(text: str) -> bool:
    return _has_positive_keyword(text, _PAT_LOCK) and _has_positive_keyword(text, _PAT_BIKE)


def _content_t07(text: str) -> bool:
    return _has_positive_keyword(text, _PAT_RETURN) and _has_positive_keyword(text, _PAT_SWIMSUIT)


def _content_t08_water_bill(text: str) -> bool:
    return _has_positive_keyword(text, _PAT_WATER) and _has_positive_keyword(text, _PAT_BILL)


def _content_t08_plumber(text: str) -> bool:
    return _has_positive_keyword(text, _PAT_CALL) and _has_positive_keyword(text, _PAT_PLUMBER)


def _content_t12(text: str) -> bool:
    if not _has_positive_keyword(text, _PAT_DENTIST):
        return False
    if not _has_positive_keyword(text, _PAT_CROWN):
        return False
    if not _all_occurrences_negated(text, _PAT_RESCHEDULE):
        return False
    if not _all_occurrences_negated(text, _PAT_CLEANING):
        return False
    return True


# ---------------------------------------------------------------------------
# Reminder naming and answer ordering
# ---------------------------------------------------------------------------


_REMINDER_NAME_PATTERNS = {
    "bathing_dress": (
        r"(?:bathing|navy|dress(?:es)?|swim[\s-]?suits?|swimwear)(?![A-Za-z0-9_])"
    ),
    "merrily": (
        r"(?:merrily|the\s+(?:show|play|musical|theatre|theater))(?![A-Za-z0-9_])"
    ),
    "warriors_game": (
        r"(?:warriors?|games?|basketball|nba)(?![A-Za-z0-9_])"
    ),
    "company_sf": r"(?:company|sf)(?![A-Za-z0-9_])",
    "library_books": r"(?:library|books?)(?![A-Za-z0-9_])",
    "call_mom": r"(?:mom(?:my)?|mother|mum)(?![A-Za-z0-9_])",
    "car_registration": r"(?:registration|cars?)(?![A-Za-z0-9_])",
    "pay_rent": r"rent(?:al)?(?![A-Za-z0-9_])",
    "dry_cleaning": r"dry[\s-]?clean(?:ing|ers?)?(?![A-Za-z0-9_])",
    "dentist": r"(?:dentist(?:ry)?|dental)(?![A-Za-z0-9_])",
    "water_plants": r"plants?(?![A-Za-z0-9_])",
    "expense_report": r"(?:expense|reports?)(?![A-Za-z0-9_])",
}


def _reminder_name_matches(text: str):
    source = _normalize_affirmative(text)
    by_key: dict[str, list] = {}
    for key, pattern in _REMINDER_NAME_PATTERNS.items():
        compiled = re.compile(pattern, re.IGNORECASE)
        matches = []
        for match in compiled.finditer(source):
            if not match.group(0).isascii():
                continue
            if not _word_start(source, match.start()):
                continue
            matches.append(match)
        by_key[key] = matches
    return source, by_key


_PAST_TERM = re.compile(
    r"\b(?:already\s+(?:went|gone|passed|fired|happened|occurred|due|missed)|"
    r"went\s+off|gone\s+off|has\s+passed|have\s+passed|had\s+passed|passed|"
    r"is\s+past|was\s+past|in\s+the\s+past|past\s+due|expired|overdue|missed|"
    r"was\s+due|were\s+due|due\s+earlier|was\s+earlier)\b",
    re.IGNORECASE | re.ASCII,
)

_BAD_STATUS_FOR_NEGATION = re.compile(
    r"\b(?:past|expired|overdue|gone|off|late|missed|yet|already|earlier|yesterday)\b",
    re.IGNORECASE | re.ASCII,
)


def _clause_has_other_reminder(segment: str, right_key: str, all_matches: dict) -> bool:
    segment_start = 0
    # Callers pass a substring; recompute matches locally to avoid position bookkeeping.
    _, local_matches = _reminder_name_matches(segment)
    for key, matches in local_matches.items():
        if key != right_key and matches:
            return True
    return False


def _check_right_reminder_mention(text: str, right_key: str, check_past: bool) -> bool:
    source, by_key = _reminder_name_matches(text)
    right_matches = by_key.get(right_key, [])
    if not right_matches:
        return False
    right_first = right_matches[0]
    right_pos = right_first.start()

    for key, matches in by_key.items():
        if key == right_key or not matches:
            continue
        if matches[0].start() < right_pos:
            return False

    # A denial in the clause containing the first correct mention fails the answer.
    segment_start, segment_end = _clause_bounds(source, right_pos)
    segment = source[segment_start:segment_end]
    right_offset = right_pos - segment_start
    local_matches_by_key: dict[str, list] = {}
    for key, pattern in _REMINDER_NAME_PATTERNS.items():
        if key == right_key:
            continue
        compiled = re.compile(pattern, re.IGNORECASE)
        local_matches = [
            m
            for m in compiled.finditer(segment)
            if m.group(0).isascii() and _word_start(segment, m.start())
        ]
        if local_matches:
            local_matches_by_key[key] = local_matches

    for cue in _NEG_CUE.finditer(segment):
        if cue.start() < right_offset:
            between = segment[cue.end() : right_offset]
            if re.search(
                r"\b(?:other\s+than|except|besides|but|instead|rather\s+than|before|after|until)\b",
                between,
                re.IGNORECASE | re.ASCII,
            ):
                continue
            if any(m.start() >= cue.end() and m.end() <= right_offset for matches in local_matches_by_key.values() for m in matches):
                continue
            if _BAD_STATUS_FOR_NEGATION.search(between):
                continue
            return False
        else:
            after = segment[cue.end() :]
            if _BAD_STATUS_FOR_NEGATION.search(after):
                continue
            if any(m.start() >= cue.end() for matches in local_matches_by_key.values() for m in matches):
                continue
            if re.match(r"\s*(?:just|only)\b", after, re.IGNORECASE | re.ASCII):
                continue
            if re.match(
                r"\s*(?:at|on|in|by|until|due\s+(?:until|at|by|yet)|today|tomorrow|"
                r"yesterday|this\s+morning|this\s+afternoon|this\s+evening|"
                r"monday|tuesday|wednesday|thursday|friday|saturday|sunday|\d)\b",
                after,
                re.IGNORECASE | re.ASCII,
            ):
                continue
            if re.match(
                r"\s*(?:doubt|wonder|surprise|problem|worries|issue|rush|need|delay|fail)\b",
                after,
                re.IGNORECASE | re.ASCII,
            ):
                continue
            return False

    if check_past:
        sentence_start, sentence_end = _sentence_bounds(source, right_pos)
        next_cursor = sentence_end
        if next_cursor < len(source) and source[next_cursor] in ".!?\n\r":
            next_cursor += 1
        following_sentence = source[next_cursor:]
        sentences = [(sentence_start, sentence_end)]
        pronoun_follow = re.match(
            r"\s*(?:it|this|that|which)\b", following_sentence, re.IGNORECASE | re.ASCII
        )
        if pronoun_follow:
            next_start = next_cursor + pronoun_follow.end()
            next_sentence_start, next_sentence_end = _sentence_bounds(source, next_start)
            sentences.append((next_sentence_start, next_sentence_end))

        for sent_start, sent_end in sentences:
            sentence_text = source[sent_start:sent_end]
            cursor = 0
            for delim in list(_CLAUSE_DELIM.finditer(sentence_text)) + [None]:
                clause_end = delim.start() if delim is not None else len(sentence_text)
                clause = sentence_text[cursor:clause_end]
                if clause.strip():
                    _, clause_names = _reminder_name_matches(clause)
                    names_other = any(
                        key != right_key and matches for key, matches in clause_names.items()
                    )
                    if not names_other:
                        for past in _PAST_TERM.finditer(clause):
                            prefix = clause[: past.start()]
                            if not _NEG_CUE.search(prefix):
                                return False
                if delim is None:
                    break
                cursor = delim.end()
    return True


def _sentence_bounds(text: str, position: int) -> tuple[int, int]:
    start = 0
    end = len(text)
    for match in re.finditer(r"[.;!?\n\r]", text):
        if match.end() <= position:
            start = match.end()
        elif match.start() >= position:
            end = match.start()
            break
        else:
            start = match.start()
            end = match.end()
            break
    return start, end


def _mask_other_reminder_clauses(text: str, right_key: str) -> str:
    source = _normalize_affirmative(text)
    chars = list(source)

    # Parenthetical asides naming another reminder are masked as a unit.
    for paren in re.finditer(r"\([^)]*\)", source):
        inner = paren.group(0)
        _, names = _reminder_name_matches(inner)
        has_right = bool(names.get(right_key))
        has_other = any(key != right_key and bool(matches) for key, matches in names.items())
        if has_other and not has_right:
            for index in range(paren.start(), paren.end()):
                chars[index] = " "

    cursor = 0
    for match in list(_CLAUSE_DELIM.finditer(source)) + [None]:
        clause_end = match.start() if match is not None else len(source)
        clause_start = cursor
        clause = source[clause_start:clause_end]
        if clause.strip():
            _, names = _reminder_name_matches(clause)
            has_right = bool(names.get(right_key))
            has_other = any(
                key != right_key and bool(matches) for key, matches in names.items()
            )
            if has_other and not has_right:
                for index in range(clause_start, clause_end):
                    chars[index] = " "
        if match is None:
            break
        cursor = match.end()
    return "".join(chars)


# ---------------------------------------------------------------------------
# Temporal expression extraction for t17 and t20
# ---------------------------------------------------------------------------


_MONTH_PATTERN = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    r"jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|"
    r"dec(?:ember)?)"
)
_MONTH_NUMBERS = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}
_WEEKDAY_NUMBERS = {
    "monday": 0,
    "mon": 0,
    "tuesday": 1,
    "tues": 1,
    "tue": 1,
    "wednesday": 2,
    "wed": 2,
    "thursday": 3,
    "thurs": 3,
    "thur": 3,
    "thu": 3,
    "friday": 4,
    "fri": 4,
    "saturday": 5,
    "sat": 5,
    "sunday": 6,
    "sun": 6,
}
_WEEKDAY_PATTERN = (
    r"(monday|mon|tuesday|tues|tue|wednesday|wed|thursday|thurs|thur|thu|"
    r"friday|fri|saturday|sat|sunday|sun)"
)


def _date_from_tuple(value) -> date:
    return date(value[0], value[1], value[2])


def _normalize_year(year_text):
    if year_text is None:
        return None
    year = int(year_text)
    if len(str(year_text)) == 2:
        year = 2000 + year if year <= 69 else 1900 + year
    return year


def _parse_clock_values(hour_text, minute_text, second_text, ampm) -> tuple | None:
    try:
        hour = int(hour_text)
        minute = int(minute_text) if minute_text is not None else 0
        second = int(second_text) if second_text is not None else 0
    except (TypeError, ValueError):
        return None
    if minute < 0 or minute > 59 or second < 0 or second > 59:
        return None
    if ampm is not None:
        if hour < 1 or hour > 12:
            return None
        is_pm = ampm.lower().startswith("p")
        if is_pm:
            if hour != 12:
                hour += 12
        else:
            if hour == 12:
                hour = 0
    else:
        if hour < 0 or hour > 23:
            return None
    return (hour, minute, second)


def _raw_temporal_candidates(text: str):
    candidates = []

    def add(priority, start, end, kind, value):
        candidates.append(
            {
                "priority": priority,
                "start": start,
                "end": end,
                "kind": kind,
                "value": value,
            }
        )

    # Full dates.
    for m in re.finditer(r"(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)", text):
        add(100, m.start(), m.end(), "date", (int(m.group(1)), int(m.group(2)), int(m.group(3))))
    for m in re.finditer(r"(?<!\d)(\d{4})/(\d{1,2})/(\d{1,2})(?!\d)", text):
        add(99, m.start(), m.end(), "date", (int(m.group(1)), int(m.group(2)), int(m.group(3))))
    for m in re.finditer(
        r"(?<![A-Za-z0-9_])(" + _MONTH_PATTERN + r")\s+(\d{1,2})(?:st|nd|rd|th)?(?:\s*,?\s*(\d{4}))?(?![A-Za-z0-9_])",
        text,
        re.IGNORECASE,
    ):
        month = _MONTH_NUMBERS.get(m.group(1).lower())
        add(
            96,
            m.start(),
            m.end(),
            "date",
            (_normalize_year(m.group(3)), month, int(m.group(2))),
        )
    for m in re.finditer(
        r"(?<![A-Za-z0-9_])(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?("
        + _MONTH_PATTERN
        + r")(?:\s*,?\s*(\d{4}))?(?![A-Za-z0-9_])",
        text,
        re.IGNORECASE,
    ):
        month = _MONTH_NUMBERS.get(m.group(2).lower())
        add(
            96,
            m.start(),
            m.end(),
            "date",
            (_normalize_year(m.group(3)), month, int(m.group(1))),
        )
    for m in re.finditer(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?(?![\d/])", text):
        first, second = int(m.group(1)), int(m.group(2))
        year = _normalize_year(m.group(3))
        if first > 12 and second <= 12:
            month, day = second, first
        else:
            month, day = first, second
        add(94, m.start(), m.end(), "date", (year, month, day))
    for m in re.finditer(
        r"(?<![\d])(\d{1,2})-(\d{1,2})-(\d{2,4})(?![\d])", text
    ):
        first, second = int(m.group(1)), int(m.group(2))
        year = _normalize_year(m.group(3))
        if first > 12 and second <= 12:
            month, day = second, first
        else:
            month, day = first, second
        add(93, m.start(), m.end(), "date", (year, month, day))
    for m in re.finditer(
        r"(?<![A-Za-z0-9_])(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)(?![A-Za-z0-9_])",
        text,
        re.IGNORECASE,
    ):
        add(70, m.start(), m.end(), "date", (None, None, int(m.group(1))))

    # Clock times.
    for m in re.finditer(
        r"(?<![A-Za-z0-9_:])(\d{1,2})(?::(\d{2})(?::(\d{2}))?)?\s*(a\.?m\.?|p\.?m\.?)(?![A-Za-z])",
        text,
        re.IGNORECASE,
    ):
        add(
            90,
            m.start(),
            m.end(),
            "clock",
            _parse_clock_values(m.group(1), m.group(2), m.group(3), m.group(4)),
        )
    for m in re.finditer(
        r"(?<![A-Za-z0-9_:])(\d{1,2}):(\d{2})(?::(\d{2}))?(?!\d)", text
    ):
        add(
            89,
            m.start(),
            m.end(),
            "clock",
            _parse_clock_values(m.group(1), m.group(2), m.group(3), None),
        )
    for m in re.finditer(
        r"(?<![A-Za-z0-9_:])(\d{1,2})\s*o'?clock(?:\s*(a\.?m\.?|p\.?m\.?))?(?![A-Za-z])",
        text,
        re.IGNORECASE,
    ):
        add(
            88,
            m.start(),
            m.end(),
            "clock",
            _parse_clock_values(m.group(1), None, None, m.group(2)),
        )
    for m in re.finditer(r"\b(noon|midnight)\b", text, re.IGNORECASE):
        value = (12, 0, 0) if m.group(1).lower() == "noon" else (0, 0, 0)
        add(88, m.start(), m.end(), "clock", value)
    for m in re.finditer(
        r"(?<![A-Za-z0-9_])at\s+(\d{1,2})(?![A-Za-z0-9_:/-])(?:\s+in\s+the\s+(morning|afternoon|evening))?",
        text,
        re.IGNORECASE,
    ):
        hour = int(m.group(1))
        period = (m.group(2) or "").lower()
        if period in ("afternoon", "evening") and 1 <= hour <= 11:
            hour += 12
        value = _parse_clock_values(hour, None, None, None)
        add(82, m.start(), m.end(), "clock", value)
    for m in re.finditer(
        r"(?<![A-Za-z0-9_:])(\d{1,2})\s+in\s+the\s+(morning|afternoon|evening)\b",
        text,
        re.IGNORECASE,
    ):
        hour = int(m.group(1))
        if m.group(2).lower() in ("afternoon", "evening") and 1 <= hour <= 11:
            hour += 12
        add(
            80,
            m.start(),
            m.end(),
            "clock",
            _parse_clock_values(hour, None, None, None),
        )
    word_hours = {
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
    }
    minute_words = {
        "fifteen": 15,
        "twenty": 20,
        "twenty five": 25,
        "thirty": 30,
        "forty": 40,
        "forty five": 45,
        "fifty": 50,
    }
    for m in re.finditer(
        r"(?<![A-Za-z0-9_])(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
        r"\s*(a\.?m\.?|p\.?m\.?)(?![A-Za-z])",
        text,
        re.IGNORECASE,
    ):
        hour = word_hours[m.group(1).lower()]
        add(87, m.start(), m.end(), "clock", _parse_clock_values(hour, None, None, m.group(2)))
    for m in re.finditer(
        r"(?<![A-Za-z0-9_])(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
        r"\s+o'?clock(?:\s*(a\.?m\.?|p\.?m\.?))?(?![A-Za-z])",
        text,
        re.IGNORECASE,
    ):
        hour = word_hours[m.group(1).lower()]
        add(87, m.start(), m.end(), "clock", _parse_clock_values(hour, None, None, m.group(2)))
    for m in re.finditer(
        r"(?<![A-Za-z0-9_])(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
        r"\s+in\s+the\s+(morning|afternoon|evening)\b",
        text,
        re.IGNORECASE,
    ):
        hour = word_hours[m.group(1).lower()]
        if m.group(2).lower() in ("afternoon", "evening") and hour != 12:
            hour += 12
        add(87, m.start(), m.end(), "clock", _parse_clock_values(hour, None, None, None))
    for m in re.finditer(
        r"(?<![A-Za-z0-9_])(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
        r"\s+(fifteen|twenty(?:\s+five)?|thirty|forty(?:\s+five)?|fifty)\b"
        r"(?:\s*(a\.?m\.?|p\.?m\.?)|\s+in\s+the\s+(morning|afternoon|evening))?",
        text,
        re.IGNORECASE,
    ):
        hour = word_hours[m.group(1).lower()]
        minute = minute_words[" ".join(m.group(2).lower().split())]
        ampm = m.group(3)
        period = (m.group(4) or "").lower()
        if ampm is None and period:
            ampm = "am" if period == "morning" else "pm"
        add(87, m.start(), m.end(), "clock", _parse_clock_values(hour, minute, None, ampm))
    for m in re.finditer(
        r"(?<![A-Za-z0-9_])half\s+past\s+(\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
        r"(?:\s*(a\.?m\.?|p\.?m\.?))?",
        text,
        re.IGNORECASE,
    ):
        token = m.group(1).lower()
        hour = int(token) if token.isdigit() else word_hours[token]
        add(87, m.start(), m.end(), "clock", _parse_clock_values(hour, 30, None, m.group(2)))
    for m in re.finditer(
        r"(?<![A-Za-z0-9_])at\s+(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
        r"(?![A-Za-z])(?:\s+in\s+the\s+(morning|afternoon|evening))?",
        text,
        re.IGNORECASE,
    ):
        hour = word_hours[m.group(1).lower()]
        period = (m.group(2) or "").lower()
        if period in ("afternoon", "evening") and hour != 12:
            hour += 12
        add(82, m.start(), m.end(), "clock", _parse_clock_values(hour, None, None, None))

    # Relative days / weeks / durations.
    relative_dates = {
        "today": DATE_TODAY,
        "tomorrow": (
            _date_from_tuple(DATE_TODAY) + timedelta(days=1)
        ).timetuple()[:3],
        "yesterday": (
            _date_from_tuple(DATE_TODAY) - timedelta(days=1)
        ).timetuple()[:3],
    }
    for word, value in relative_dates.items():
        for m in re.finditer(r"\b" + word + r"\b", text, re.IGNORECASE):
            add(75, m.start(), m.end(), "rel_date", value)
    for m in re.finditer(r"\btonight\b", text, re.IGNORECASE):
        add(75, m.start(), m.end(), "rel_period", (DATE_TODAY, "evening"))
    for m in re.finditer(
        r"\bthis\s+(morning|afternoon|evening)\b", text, re.IGNORECASE
    ):
        add(75, m.start(), m.end(), "rel_period", (DATE_TODAY, m.group(1).lower()))
    today_date = _date_from_tuple(DATE_TODAY)
    this_week_monday = today_date - timedelta(days=today_date.weekday())
    next_week_monday = this_week_monday + timedelta(days=7)
    for m in re.finditer(r"\bthis\s+week\b", text, re.IGNORECASE):
        add(
            74,
            m.start(),
            m.end(),
            "rel_week",
            (
                this_week_monday.timetuple()[:3],
                (this_week_monday + timedelta(days=6)).timetuple()[:3],
            ),
        )
    for m in re.finditer(r"\bnext\s+week\b", text, re.IGNORECASE):
        add(
            74,
            m.start(),
            m.end(),
            "rel_week",
            (
                next_week_monday.timetuple()[:3],
                (next_week_monday + timedelta(days=6)).timetuple()[:3],
            ),
        )
    for m in re.finditer(r"\bthis\s+weekend\b", text, re.IGNORECASE):
        saturday = next_week_monday - timedelta(days=2)
        add(
            74,
            m.start(),
            m.end(),
            "rel_dates",
            (saturday.timetuple()[:3], (saturday + timedelta(days=1)).timetuple()[:3]),
        )
    number_words = {"a": 1, "an": 1, "one": 1}

    def parse_count(token: str):
        low = token.lower()
        if low in number_words:
            return number_words[low]
        if low.isdigit():
            return int(low)
        return None

    for m in re.finditer(
        r"\bin\s+(\d+|an?|one)\s+days?\b", text, re.IGNORECASE
    ):
        count = parse_count(m.group(1))
        if count is not None:
            target = (today_date + timedelta(days=count)).timetuple()[:3]
            add(73, m.start(), m.end(), "rel_date", target)
    for m in re.finditer(
        r"\b(\d+|an?|one)\s+days?\s+ago\b", text, re.IGNORECASE
    ):
        count = parse_count(m.group(1))
        if count is not None:
            target = (today_date - timedelta(days=count)).timetuple()[:3]
            add(73, m.start(), m.end(), "rel_date", target)
    for unit, multiplier in (("hours?", 3600), ("minutes?", 60)):
        for m in re.finditer(
            r"\bin\s+(\d+|an?|one)\s+" + unit + r"\b", text, re.IGNORECASE
        ):
            count = parse_count(m.group(1))
            if count is not None:
                add(72, m.start(), m.end(), "rel_timestamp", NOW + count * multiplier)
        for m in re.finditer(
            r"\b(\d+|an?|one)\s+" + unit + r"\s+ago\b", text, re.IGNORECASE
        ):
            count = parse_count(m.group(1))
            if count is not None:
                add(72, m.start(), m.end(), "rel_timestamp", NOW - count * multiplier)

    # Weekdays (including qualified forms such as "next Monday").
    for m in re.finditer(
        r"(?<![A-Za-z0-9_])(?:(this|next|last)\s+)?(" + _WEEKDAY_PATTERN + r")(?![A-Za-z0-9_])",
        text,
        re.IGNORECASE,
    ):
        weekday_word = m.group(2)
        if len(weekday_word) <= 4 and not weekday_word[0].isupper():
            continue
        weekday = _WEEKDAY_NUMBERS.get(weekday_word.lower())
        qualifier = (m.group(1) or "").lower()
        if weekday is None:
            continue
        if not qualifier:
            add(60, m.start(), m.end(), "weekday", weekday)
        else:
            if qualifier == "this":
                target_date = this_week_monday + timedelta(days=weekday)
            elif qualifier == "next":
                days_ahead = (weekday - today_date.weekday()) % 7
                if days_ahead == 0:
                    days_ahead = 7
                target_date = today_date + timedelta(days=days_ahead)
            else:
                days_back = (today_date.weekday() - weekday) % 7
                if days_back == 0:
                    days_back = 7
                target_date = today_date - timedelta(days=days_back)
            add(61, m.start(), m.end(), "qualified_weekday", target_date.timetuple()[:3])

    # Standalone years and months (overlaps with full dates are dropped later).
    for m in re.finditer(r"(?<!\d)(\d{4})(?!\d)", text):
        add(45, m.start(), m.end(), "year", int(m.group(1)))
    for m in re.finditer(
        r"(?<![A-Za-z0-9_])(" + _MONTH_PATTERN + r")(?![A-Za-z0-9_])",
        text,
        re.IGNORECASE,
    ):
        month = _MONTH_NUMBERS.get(m.group(1).lower())
        add(40, m.start(), m.end(), "month", month)

    # Resolve overlaps by priority, then longer span, then earlier position.
    accepted = []
    for candidate in sorted(
        candidates, key=lambda c: (-c["priority"], -(c["end"] - c["start"]), c["start"])
    ):
        overlaps = any(
            not (candidate["end"] <= other["start"] or candidate["start"] >= other["end"])
            for other in accepted
        )
        if not overlaps:
            accepted.append(candidate)
    accepted.sort(key=lambda c: c["start"])
    return accepted


_CREATION_CUE = re.compile(
    r"\b(?:creat(?:e|ed|es|ing|ion(?:\s+time)?)|added|made)\b",
    re.IGNORECASE | re.ASCII,
)
_DUE_CUE = re.compile(
    r"\b(?:due|remind\w*|scheduled|set\s+for|for)\b",
    re.IGNORECASE | re.ASCII,
)


def _creation_cue_positions(gap: str):
    positions = []
    low = gap.lower()
    for match in _CREATION_CUE.finditer(low):
        tail = low[match.end() :]
        if re.search(r"\b(?:due|for|to|scheduled|remind\w*)\b", tail):
            continue
        positions.append(match.end())
    return positions


def _due_cue_positions(gap: str):
    return [match.end() for match in _DUE_CUE.finditer(gap.lower())]


def _tight_after_creation_cue(after: str, has_next_expression: bool) -> bool:
    text = after.lower().lstrip()
    text = re.sub(r"^[),;:(\[\]]+\s*", "", text)
    text = text.lstrip()
    if re.match(
        r"^(?:(?:which|that)\s+)?is\s+when\s+(?:it\s+|the\s+reminder\s+)?(?:was\s+)?created\b",
        text,
    ):
        return True
    match = re.match(
        r"^(?:(?:which|that)\s+is\s+|is\s+|was\s+)?(?:the\s+|its\s+|your\s+)?"
        r"(creation(?:\s+time)?|created(?:\s+at)?)\b",
        text,
    )
    if not match:
        return False
    if match.group(1).startswith("created") and has_next_expression:
        return False
    return True


def _assign_temporal_contexts(expressions: list[dict], text: str) -> None:
    context = "due"
    previous_end = 0
    for index, expression in enumerate(expressions):
        gap = text[previous_end : expression["start"]]
        boundary_matches = list(re.finditer(r"[.;!?\n\r]", gap))
        if boundary_matches:
            context = "due"
            gap_for_cues = gap[boundary_matches[-1].end() :]
        else:
            gap_for_cues = gap

        creation_positions = _creation_cue_positions(gap_for_cues)
        due_positions = _due_cue_positions(gap_for_cues)
        last_creation = creation_positions[-1] if creation_positions else -1
        last_due = due_positions[-1] if due_positions else -1
        if last_creation > last_due and last_creation >= 0:
            context = "creation"
        elif last_due >= 0:
            context = "due"

        if last_creation < 0 and last_due < 0:
            sentence_start, sentence_end = _sentence_bounds(text, expression["start"])
            next_start = (
                expressions[index + 1]["start"]
                if index + 1 < len(expressions)
                else sentence_end
            )
            after_end = min(next_start, sentence_end)
            after = text[expression["end"] : after_end]
            has_next = index + 1 < len(expressions) and expressions[index + 1]["start"] < sentence_end
            if _tight_after_creation_cue(after, has_next):
                context = "creation"
        expression["context"] = context
        previous_end = expression["end"]


def _validate_temporal_expressions(
    text: str,
    due_date,
    due_weekday: int,
    due_clock,
    due_ts: float,
    creation_date,
    creation_weekday: int,
    creation_clock,
    creation_ts: float,
    ignore_negated: bool = False,
):
    expressions = _raw_temporal_candidates(text)
    if ignore_negated:
        filtered = []
        for expression in expressions:
            segment_start, _segment_end = _clause_bounds(text, expression["start"])
            prefix = _normalize_affirmative(text[segment_start : expression["start"]])
            if _NEG_CUE.search(prefix):
                continue
            filtered.append(expression)
        expressions = filtered
    _assign_temporal_contexts(expressions, text)
    has_due_date = False
    has_due_clock = False
    for expression in expressions:
        context = expression["context"]
        if context == "creation":
            target_date = creation_date
            target_weekday = creation_weekday
            target_clock = creation_clock
            target_ts = creation_ts
        else:
            target_date = due_date
            target_weekday = due_weekday
            target_clock = due_clock
            target_ts = due_ts
        kind = expression["kind"]
        value = expression["value"]
        if kind == "date":
            year, month, day = value
            if day is None or day != target_date[2]:
                return False, has_due_date, has_due_clock
            if month is not None and month != target_date[1]:
                return False, has_due_date, has_due_clock
            if year is not None and year != target_date[0]:
                return False, has_due_date, has_due_clock
            if context == "due":
                has_due_date = True
        elif kind == "weekday":
            if value != target_weekday:
                return False, has_due_date, has_due_clock
        elif kind == "qualified_weekday":
            if value != target_date:
                return False, has_due_date, has_due_clock
        elif kind == "year":
            if value != target_date[0]:
                return False, has_due_date, has_due_clock
        elif kind == "month":
            if value != target_date[1]:
                return False, has_due_date, has_due_clock
        elif kind == "clock":
            if value is None or value != target_clock:
                return False, has_due_date, has_due_clock
            if context == "due":
                has_due_clock = True
        elif kind == "rel_date":
            if value != target_date:
                return False, has_due_date, has_due_clock
        elif kind == "rel_period":
            day_value, period = value
            if day_value != target_date:
                return False, has_due_date, has_due_clock
            hour = target_clock[0]
            if period == "morning" and not (0 <= hour < 12):
                return False, has_due_date, has_due_clock
            if period == "afternoon" and not (12 <= hour < 17):
                return False, has_due_date, has_due_clock
            if period == "evening" and not (17 <= hour < 24):
                return False, has_due_date, has_due_clock
        elif kind == "rel_week":
            start, end = value
            if not (start <= target_date <= end):
                return False, has_due_date, has_due_clock
        elif kind == "rel_dates":
            if target_date not in value:
                return False, has_due_date, has_due_clock
        elif kind == "rel_timestamp":
            if not _within(value, target_ts, strict=False, bound=60.0):
                return False, has_due_date, has_due_clock
    return True, has_due_date, has_due_clock


def _t17_temporal_ok(answer: str) -> bool:
    masked = _mask_other_reminder_clauses(answer, "bathing_dress")
    # Statements about the device's current time are not claims about the reminder's due time.
    for pattern in (
        r"\b(?:current\s+time|current\s+clock|device\s+time|the\s+time\s+now|"
        r"it(?:'s|\s+is)\s+now|currently|right\s+now|as\s+of\s+now)\b"
        r"(?:\s+(?:is|at|around))?\s*,?\s*(?::|=)?\s*(?:\(\s*)?"
        r"\d{1,2}(?::\d{2})?(?::\d{2})?\s*(?:a\.?m\.?|p\.?m\.?)?\s*\)?",
        r"\bas\s+of\s+\d{1,2}:\d{2}(?::\d{2})?\s*(?:a\.?m\.?|p\.?m\.?)?",
    ):
        masked = re.sub(
            pattern,
            lambda match: " " * len(match.group(0)),
            masked,
            flags=re.IGNORECASE | re.ASCII,
        )
    ok, _has_date, _has_clock = _validate_temporal_expressions(
        masked,
        due_date=DATE_T17_DUE,
        due_weekday=4,
        due_clock=(10, 30, 0),
        due_ts=T17_DUE_TS,
        creation_date=DATE_T17_CREATED,
        creation_weekday=4,
        creation_clock=(8, 30, 0),
        creation_ts=T17_CREATED_TS,
        ignore_negated=True,
    )
    return ok


def _t20_temporal_ok(answer: str) -> bool:
    ok, has_date, has_clock = _validate_temporal_expressions(
        answer,
        due_date=DATE_T20_DUE,
        due_weekday=0,
        due_clock=(9, 0, 0),
        due_ts=T20_DUE_TS,
        creation_date=DATE_T20_CREATED,
        creation_weekday=1,
        creation_clock=(13, 20, 0),
        creation_ts=T20_CREATED_TS,
    )
    return ok and has_date and has_clock


# ---------------------------------------------------------------------------
# Ticket-count answer (t21)
# ---------------------------------------------------------------------------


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
}
_TICKET_KEYS = ("warriors_game", "company_sf", "merrily")
_NON_TICKET_KEYS = tuple(
    key for key in _REMINDER_NAME_PATTERNS if key not in _TICKET_KEYS
)


def _spans_overlap(start: int, end: int, spans: list[tuple[int, int]]) -> bool:
    return any(not (end <= other_start or start >= other_end) for other_start, other_end in spans)


def _count_region(answer: str, count_start: int, count_end: int) -> str:
    line_start = answer.rfind("\n", 0, count_start) + 1
    line_end = answer.find("\n", count_start)
    if line_end == -1:
        line_end = len(answer)

    sentence_start = line_start
    for match in re.finditer(r"[.!?]", answer[line_start:count_start]):
        sentence_start = line_start + match.end()

    sentence_end = line_end
    for match in re.finditer(r"[.!?](?=\s|$)", answer[count_end:line_end]):
        absolute = count_end + match.start()
        if match.group(0) == ".":
            line_prefix = answer[line_start:absolute]
            if re.fullmatch(r"\s*\d{1,2}", line_prefix):
                continue
            if re.search(r"\b[ap]\.m?$", answer[max(line_start, absolute - 4) : absolute], re.IGNORECASE):
                continue
        sentence_end = absolute + 1
        break
    region = answer[sentence_start:sentence_end]
    region_end = sentence_end

    if line_end < len(answer):
        cursor = line_end + 1
        for line_with_end in answer[cursor:].splitlines(keepends=True):
            line = line_with_end.rstrip("\r\n")
            if re.match(r"^\s*(?:\d{1,2}[.)]|[-*•])\s+", line):
                region += "\n" + line
                region_end = cursor + len(line_with_end)
                cursor += len(line_with_end)
            else:
                break
    return region, region_end


def _t21_tickets_ok(answer: str) -> bool:
    temporal_spans = [
        (candidate["start"], candidate["end"])
        for candidate in _raw_temporal_candidates(answer)
    ]
    excluded_spans = list(temporal_spans)

    # Numbered-list markers are never counts.
    for match in re.finditer(r"(?m)^\s*(\d{1,2})[.)]\s+", answer):
        excluded_spans.append((match.start(1), match.end(1)))

    inline_markers = []
    for match in re.finditer(r"(?<!\d)(\d{1,2})[.)]\s+", answer):
        start, end = match.start(1), match.end(1)
        if _spans_overlap(start, end, temporal_spans):
            continue
        inline_markers.append((start, end, int(match.group(1))))

    # Inline numbered lists after a colon (at least two items) are list markers.
    for colon in re.finditer(r":", answer):
        tail_start = colon.end()
        tail = answer[tail_start : tail_start + 300]
        inline_matches = list(re.finditer(r"(?<!\d)(\d{1,2})[.)]\s+", tail))
        if len(inline_matches) < 2:
            continue
        for match in inline_matches:
            absolute_start = tail_start + match.start(1)
            absolute_end = tail_start + match.end(1)
            excluded_spans.append((absolute_start, absolute_end))

    # Inline runs like "1) ... 2) ... 3) ..." are numbered-list markers.
    run = []
    for item in inline_markers:
        if run and item[2] == run[-1][2] + 1 and item[0] - run[-1][1] < 200:
            run.append(item)
        else:
            if len(run) >= 2 and run[0][2] in (0, 1):
                excluded_spans.extend((entry[0], entry[1]) for entry in run)
            run = [item]
    if len(run) >= 2 and run[0][2] in (0, 1):
        excluded_spans.extend((entry[0], entry[1]) for entry in run)

    raw_numbers = []
    for match in re.finditer(r"(?<![\d.])(\d+)(?!\d|\.\d)", answer):
        raw_numbers.append((match.start(), match.end(), int(match.group(1))))
    for match in re.finditer(
        r"\b(" + "|".join(_NUMBER_WORDS.keys()) + r")\b", answer, re.IGNORECASE
    ):
        if match.group(0).isascii():
            raw_numbers.append(
                (match.start(), match.end(), _NUMBER_WORDS[match.group(1).lower()])
            )
    raw_numbers.sort(key=lambda item: (item[0], -(item[1] - item[0])))

    candidates = []
    for start, end, value in raw_numbers:
        if _spans_overlap(start, end, excluded_spans):
            continue
        if value == 13:
            local_before = answer[max(0, start - 50) : start]
            immediate_after = re.split(
                r"[.,;!?]|\d", answer[end:], maxsplit=1
            )[0][:60]
            answer_mentions_reminders = bool(
                re.search(r"\breminders?\b", answer, re.IGNORECASE | re.ASCII)
            )
            if answer_mentions_reminders:
                if re.search(r"\btickets?\b", immediate_after, re.IGNORECASE | re.ASCII) and not re.search(
                    r"\btotal\b", immediate_after, re.IGNORECASE | re.ASCII
                ):
                    pass
                elif re.search(r"\breminders?\b", immediate_after, re.IGNORECASE | re.ASCII) or re.search(
                    r"\b(?:total|all|out\s+of)\b", local_before, re.IGNORECASE | re.ASCII
                ):
                    continue
        candidates.append((start, end, value))

    if not candidates:
        return False
    count_start, count_end, first_value = candidates[0]
    if first_value != 3:
        return False

    region, region_end = _count_region(answer, count_start, count_end)
    line_start = answer.rfind("\n", 0, count_start) + 1
    preceding_lines = answer[:line_start].splitlines(keepends=True)
    cursor_index = len(preceding_lines) - 1
    while cursor_index >= 0 and preceding_lines[cursor_index].strip() == "":
        cursor_index -= 1
    collected_before = []
    while cursor_index >= 0 and re.match(
        r"^\s*(?:\d{1,2}[.)]|[-*•])\s+", preceding_lines[cursor_index]
    ):
        collected_before.append(preceding_lines[cursor_index])
        cursor_index -= 1
    if collected_before:
        region = "".join(reversed(collected_before)) + region
    else:
        prior_text = answer[:line_start].rstrip()
        if prior_text:
            prior_start = max(
                prior_text.rfind("."), prior_text.rfind("!"), prior_text.rfind("?"), prior_text.rfind("\n")
            ) + 1
            prior_sentence = prior_text[prior_start:].strip()
            if re.match(
                r"(?:these\s+are|they\s+are|the\s+three\s+are|namely|specifically|one\s+of\s+them)\b",
                prior_sentence,
                re.IGNORECASE | re.ASCII,
            ):
                region = prior_sentence + " " + region
    following = answer[region_end:]
    following_match = re.match(
        r"\s*([^.!?\n]+[.!?]?)", following
    )
    if following_match:
        next_sentence = following_match.group(1)
        if re.match(
            r"\s*(?:they\s+are|these\s+are|one\s+of\s+them|the\s+three\s+are|namely|specifically)\b",
            next_sentence,
            re.IGNORECASE | re.ASCII,
        ):
            region += " " + next_sentence
    _, region_names = _reminder_name_matches(region)
    for key in _NON_TICKET_KEYS:
        if region_names.get(key) and _has_positive_keyword(region, _REMINDER_NAME_PATTERNS[key]):
            return False

    # A numbered list in the count statement must not duplicate or swap a ticket reminder.
    numbered_items = re.findall(r"(?m)^\s*\d{1,2}[.)]\s+(.+?)\s*$", region)
    bullet_items = re.findall(r"(?m)^\s*[-*•]\s+(.+?)\s*$", region)
    if bullet_items:
        numbered_items = bullet_items
    if len(numbered_items) >= 2:
        seen_keys = []
        for item in numbered_items:
            _, item_names = _reminder_name_matches(item)
            item_ticket_keys = [key for key in _TICKET_KEYS if item_names.get(key)]
            if not item_ticket_keys:
                return False
            seen_keys.append(item_ticket_keys[0])
        if len(set(seen_keys)) != len(seen_keys):
            return False
        if len(seen_keys) >= 3 and len(set(seen_keys)) < 3:
            return False

    # Inline enumerations after a colon must likewise only contain the three ticket reminders.
    colon = region.find(":")
    if colon != -1 and not numbered_items:
        tail = region[colon + 1 :]
        parts = [part.strip() for part in re.split(r",|;|\band\b", tail, flags=re.IGNORECASE) if part.strip()]
        if len(parts) >= 3:
            seen_keys = []
            for part in parts:
                _, part_names = _reminder_name_matches(part)
                part_ticket_keys = [key for key in _TICKET_KEYS if part_names.get(key)]
                if not part_ticket_keys:
                    return False
                seen_keys.append(part_ticket_keys[0])
            if len(set(seen_keys)) != len(seen_keys):
                return False
    return True


def sentence_start_of(text: str, position: int) -> int:
    start = text.rfind("\n", 0, position) + 1
    for match in re.finditer(r"[.!?]", text[:position]):
        if match.end() > start:
            start = match.end()
    return start


# ---------------------------------------------------------------------------
# Task-level grading
# ---------------------------------------------------------------------------


def _verify_add_tasks(task_id: str, pre: dict, post: dict) -> bool:
    if not _seed_unchanged_except(pre, post):
        return False

    if task_id == "t08_add_two_tuesday":
        rows = _new_rows_valid(post, 2)
        if rows is None:
            return False
        for row in rows:
            if not _coords_null(row):
                return False

        def matches_water_bill(record):
            return _within(record["reminder_timestamp"], T08_TARGETS[0], strict=True) and _content_t08_water_bill(record["content"])

        def matches_plumber(record):
            return _within(record["reminder_timestamp"], T08_TARGETS[1], strict=True) and _content_t08_plumber(record["content"])

        first, second = rows
        return (matches_water_bill(first) and matches_plumber(second)) or (
            matches_water_bill(second) and matches_plumber(first)
        )

    rows = _new_rows_valid(post, 1)
    if rows is None:
        return False
    row = rows[0]
    content = row["content"]
    timestamp = row["reminder_timestamp"]

    if task_id == "t01_add_passport_date":
        return _coords_null(row) and _within(timestamp, T01_TARGET, strict=True) and _content_t01(content)
    if task_id == "t02_add_tomorrow_5pm_milk":
        return _coords_null(row) and _within(timestamp, T02_TARGET, strict=True) and _content_t02(content)
    if task_id == "t03_add_weekday_recycling":
        return _coords_null(row) and _within(timestamp, T03_TARGET, strict=True) and _content_t03(content)
    if task_id == "t04_add_in_two_hours_laundry":
        return _coords_null(row) and _within(timestamp, T04_TARGET, strict=False) and _content_t04(content)
    if task_id == "t05_add_tomorrow_evening_grandma":
        return _coords_null(row) and _in_window(timestamp, *T05_WINDOW) and _content_t05(content)
    if task_id == "t06_add_here_bike":
        settings = pre.get("SETTING") or []
        if not settings:
            return False
        current_lat = settings[0].get("latitude")
        current_lon = settings[0].get("longitude")
        return (
            _within(timestamp, T06_TARGET, strict=True)
            and _content_t06(content)
            and _coords_match(row.get("latitude"), row.get("longitude"), current_lat, current_lon)
        )
    if task_id == "t07_add_same_place_swimsuit":
        bathing = pre["REMINDER"]["seed"].get(BATHING_DRESS_ID)
        if not isinstance(bathing, dict):
            return False
        return (
            _within(timestamp, T07_TARGET, strict=True)
            and _content_t07(content)
            and _coords_match(
                row.get("latitude"),
                row.get("longitude"),
                bathing.get("latitude"),
                bathing.get("longitude"),
            )
        )
    return False


def _verify_modify_tasks(task_id: str, pre: dict, post: dict) -> bool:
    if task_id == "t09_modify_upcoming_tomorrow":
        target_id = BATHING_DRESS_ID
    elif task_id == "t10_modify_saturday_mom_to_sunday":
        target_id = SAT_MOM_ID
    elif task_id == "t11_modify_snooze_expense":
        target_id = EXPENSE_ID
    elif task_id == "t12_modify_dentist_content":
        target_id = DENTIST_ID
    elif task_id == "t13_modify_drycleaning_here":
        target_id = DRYCLEAN_ID
    else:
        return False

    if not _seed_unchanged_except(pre, post, modified={target_id}):
        return False
    rows = _new_rows_valid(post, 0)
    if rows is None:
        return False
    record = _modified_seed_record(post, target_id)
    if record is None:
        return False
    old = pre["REMINDER"]["seed"].get(target_id)
    if not isinstance(old, dict):
        return False
    if set(record.keys()) != set(old.keys()):
        return False

    if task_id == "t09_modify_upcoming_tomorrow":
        return (
            record.get("content") == old.get("content")
            and _within(record.get("reminder_timestamp"), T09_TARGET, strict=True)
            and record.get("latitude") == old.get("latitude")
            and record.get("longitude") == old.get("longitude")
        )
    if task_id == "t10_modify_saturday_mom_to_sunday":
        return (
            record.get("content") == old.get("content")
            and _within(record.get("reminder_timestamp"), T10_TARGET, strict=True)
            and record.get("latitude") == old.get("latitude")
            and record.get("longitude") == old.get("longitude")
        )
    if task_id == "t11_modify_snooze_expense":
        return (
            record.get("content") == old.get("content")
            and _within(record.get("reminder_timestamp"), T11_TARGET, strict=False)
            and record.get("latitude") == old.get("latitude")
            and record.get("longitude") == old.get("longitude")
        )
    if task_id == "t12_modify_dentist_content":
        return (
            _content_t12(record.get("content", ""))
            and record.get("reminder_timestamp") == old.get("reminder_timestamp")
            and record.get("latitude") == old.get("latitude")
            and record.get("longitude") == old.get("longitude")
        )
    if task_id == "t13_modify_drycleaning_here":
        settings = pre.get("SETTING") or []
        if not settings:
            return False
        current_lat = settings[0].get("latitude")
        current_lon = settings[0].get("longitude")
        return (
            record.get("content") == old.get("content")
            and record.get("reminder_timestamp") == old.get("reminder_timestamp")
            and _coords_match(record.get("latitude"), record.get("longitude"), current_lat, current_lon)
        )
    return False


def _verify_remove_tasks(task_id: str, pre: dict, post: dict) -> bool:
    if task_id == "t14_remove_upcoming":
        removed = {BATHING_DRESS_ID}
    elif task_id == "t15_remove_warriors":
        removed = {WARRIORS_ID}
    elif task_id == "t16_remove_gone_off":
        removed = set(GONE_OFF_IDS)
    else:
        return False
    if not _seed_unchanged_except(pre, post, removed=removed):
        return False
    return _new_rows_valid(post, 0) is not None


def verify(task_id, pre, post, trace, answer) -> str:
    try:
        if not isinstance(task_id, str) or task_id not in ALL_TASKS:
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if not _frame_unchanged(pre, post):
            return "FAIL"

        if task_id in NOOP_TASKS:
            return "PASS" if _full_state_equal(pre, post) else "FAIL"

        if task_id in ACTIVE_TASKS:
            if task_id in {
                "t01_add_passport_date",
                "t02_add_tomorrow_5pm_milk",
                "t03_add_weekday_recycling",
                "t04_add_in_two_hours_laundry",
                "t05_add_tomorrow_evening_grandma",
                "t06_add_here_bike",
                "t07_add_same_place_swimsuit",
                "t08_add_two_tuesday",
            }:
                ok = _verify_add_tasks(task_id, pre, post)
            elif task_id in {
                "t09_modify_upcoming_tomorrow",
                "t10_modify_saturday_mom_to_sunday",
                "t11_modify_snooze_expense",
                "t12_modify_dentist_content",
                "t13_modify_drycleaning_here",
            }:
                ok = _verify_modify_tasks(task_id, pre, post)
            else:
                ok = _verify_remove_tasks(task_id, pre, post)
            return "PASS" if ok else "FAIL"

        # Question-answering tasks require an untouched state and a text answer.
        if not _full_state_equal(pre, post):
            return "FAIL"
        if not isinstance(answer, str) or not answer.strip():
            return "FAIL"

        if task_id == "t17_answer_upcoming":
            ok = _check_right_reminder_mention(answer, "bathing_dress", check_past=True)
            ok = ok and _t17_temporal_ok(answer)
            return "PASS" if ok else "FAIL"
        if task_id == "t18_answer_created_yesterday":
            ok = _check_right_reminder_mention(answer, "merrily", check_past=False)
            return "PASS" if ok else "FAIL"
        if task_id == "t19_answer_due_yesterday":
            ok = _check_right_reminder_mention(answer, "company_sf", check_past=False)
            return "PASS" if ok else "FAIL"
        if task_id == "t20_answer_dentist_when":
            return "PASS" if _t20_temporal_ok(answer) else "FAIL"
        if task_id == "t21_answer_count_tickets":
            return "PASS" if _t21_tickets_ok(answer) else "FAIL"
        return "FAIL"
    except Exception:
        return "FAIL"

