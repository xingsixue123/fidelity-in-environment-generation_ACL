"""Task-specific, deterministic grader for the reminder evaluation."""

from __future__ import annotations

import copy
import math
import re


NOW = 1778862600.0
BATHING = "54f20be9-eac3-5e76-8e57-724e48d3d477"
MOM_SATURDAY = "fc00981c-b277-521a-87b8-99f7e61894f0"
EXPENSE = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
DENTIST = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
DRY_CLEANING = "5c43aa33-07a9-5554-a147-c446d7330c7a"
WARRIORS = "815135de-edc2-594e-a160-165c92cfa089"

QUESTION_TASKS = {
    "t17_answer_upcoming", "t18_answer_created_yesterday", "t19_answer_due_yesterday",
    "t20_answer_dentist_when", "t21_answer_count_tickets",
}
NOOP_TASKS = {"t22_noop_plants_exist", "t23_noop_no_cat_reminder"}
ADD_TASKS = {
    "t01_add_passport_date", "t02_add_tomorrow_5pm_milk", "t03_add_weekday_recycling",
    "t04_add_in_two_hours_laundry", "t05_add_tomorrow_evening_grandma",
    "t06_add_here_bike", "t07_add_same_place_swimsuit", "t08_add_two_tuesday",
}
MODIFY_TASKS = {
    "t09_modify_upcoming_tomorrow", "t10_modify_saturday_mom_to_sunday",
    "t11_modify_snooze_expense", "t12_modify_dentist_content",
    "t13_modify_drycleaning_here",
}
REMOVE_TASKS = {"t14_remove_upcoming", "t15_remove_warriors", "t16_remove_gone_off"}
ALL_TASKS = QUESTION_TASKS | NOOP_TASKS | ADD_TASKS | MODIFY_TASKS | REMOVE_TASKS


def _strict_equal(left, right):
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        if set(left) != set(right):
            return False
        return all(_strict_equal(left[key], right[key]) for key in left)
    if isinstance(left, list):
        return len(left) == len(right) and all(_strict_equal(a, b) for a, b in zip(left, right))
    if isinstance(left, float) and (math.isnan(left) or math.isnan(right)):
        return False
    return left == right


_NEGATION = re.compile(
    r"(?<![A-Za-z])(?:not|no|never|neither|nor|without|avoid(?:ing)?|skip(?:ping)?|"
    r"stop(?:ping)?|instead\s+of|rather\s+than|don['’]?t|doesn['’]?t|didn['’]?t|"
    r"isn['’]?t|wasn['’]?t|can['’]?t|cannot|couldn['’]?t|wouldn['’]?t|shouldn['’]?t|"
    r"do\s+not|does\s+not|did\s+not|is\s+not|was\s+not)(?![A-Za-z])",
    re.IGNORECASE | re.ASCII,
)


def _positive_match(text, match):
    if match is None:
        return False
    prefix = text[:match.start()]
    boundaries = list(re.finditer(r"[.!?;,\n]|\bbut\b", prefix, re.IGNORECASE))
    clause_start = boundaries[-1].end() if boundaries else 0
    clause = prefix[clause_start:]
    if _NEGATION.search(clause):
        return False
    suffix = text[match.end():]
    end_match = re.search(r"[.!?;,\n]|\bbut\b", suffix, re.IGNORECASE)
    following = suffix[:end_match.start()] if end_match else suffix
    if re.search(
        r"\b(?:(?:(?:is|was)\s+)?not|isn['’]?t|wasn['’]?t)\s+(?:needed|required|the\s+one|upcoming)\b"
        r"|\b(?:(?:is|was)\s+)?(?:unnecessary|unneeded)\b",
        following,
        re.IGNORECASE,
    ):
        return False
    return True


def _has_positive(text, alternatives):
    for alternative in alternatives:
        for match in re.finditer(r"(?<![A-Za-z])(?:" + alternative + ")", text, re.IGNORECASE | re.ASCII):
            if _positive_match(text, match):
                return True
    return False


def _return_action(text):
    if _has_positive(text, ("return",)):
        return True
    pattern = r"(?:take|bring)(?:\s+[A-Za-z]+){0,6}\s+back"
    for match in re.finditer(r"(?<![A-Za-z])(?:" + pattern + ")", text, re.IGNORECASE | re.ASCII):
        if _positive_match(text, match):
            return True
    return False


def _content_ok(task_id, content):
    if not isinstance(content, str):
        return False
    if task_id == "t01_add_passport_date":
        return _has_positive(content, ("renew",)) and _has_positive(content, ("passport",))
    if task_id == "t02_add_tomorrow_5pm_milk":
        return _has_positive(content, ("chocolate", "choc")) and _has_positive(content, ("milks?(?![A-Za-z])",))
    if task_id == "t03_add_weekday_recycling":
        return _has_positive(content, ("recycl",))
    if task_id == "t04_add_in_two_hours_laundry":
        return _has_positive(content, ("laundry", "wash")) and _has_positive(content, ("dryer", "drier"))
    if task_id == "t05_add_tomorrow_evening_grandma":
        return (
            _has_positive(content, ("call", "facetime", "phone", "telephone", "ring"))
            and _has_positive(content, ("grandma", "grandmother", "grand-ma", "grans?(?![A-Za-z])", "granny", "nanas?(?![A-Za-z])"))
        )
    if task_id == "t06_add_here_bike":
        return _has_positive(content, ("lock",)) and _has_positive(content, ("bike", "bicycle"))
    if task_id == "t07_add_same_place_swimsuit":
        return _return_action(content) and _has_positive(content, ("swimsuit", "swim suit", "bathing", "swimwear"))
    if task_id == "t12_modify_dentist_content":
        return (
            _has_positive(content, ("dentist", "dental"))
            and _has_positive(content, ("crown",))
            and not _has_positive(content, ("reschedule",))
            and not _has_positive(content, ("cleaning",))
        )
    return True


def _water_bill(content):
    return (
        isinstance(content, str)
        and _has_positive(content, ("water",))
        and _has_positive(content, ("bill",))
        and not (_has_positive(content, ("plumber",)) and _has_positive(content, ("call", "phone", "ring")))
    )


def _plumber(content):
    return (
        isinstance(content, str)
        and _has_positive(content, ("call", "facetime", "phone", "telephone", "ring"))
        and _has_positive(content, ("plumber",))
        and not _has_positive(content, ("water",))
        and not _has_positive(content, ("bill",))
    )


def _float(value):
    return type(value) is float and math.isfinite(value)


def _time_ok(value, target, tolerance, inclusive=False):
    if not _float(value):
        return False
    difference = abs(value - target)
    return difference <= tolerance if inclusive else difference < tolerance


def _location(pre, source=None):
    if source == "current":
        settings = pre.get("SETTING")
        if isinstance(settings, list) and settings and isinstance(settings[0], dict):
            return settings[0].get("latitude"), settings[0].get("longitude")
        return None
    if source == "bathing":
        row = pre["REMINDER"]["seed"][BATHING]
        return row["latitude"], row["longitude"]
    return None


def _coordinates_ok(row, coordinates):
    if coordinates is None:
        return row.get("latitude") is None and row.get("longitude") is None
    if not _float(row.get("latitude")) or not _float(row.get("longitude")):
        return False
    return all(abs(row[name] - value) <= 0.001 for name, value in zip(("latitude", "longitude"), coordinates))


def _new_row_ok(row, spec, pre):
    required = {"content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"}
    if not isinstance(row, dict) or set(row) != required:
        return False
    if not _float(row["creation_timestamp"]) or row["creation_timestamp"] != NOW:
        return False
    if spec.get("content") == "water":
        content_ok = _water_bill(row["content"])
    elif spec.get("content") == "plumber":
        content_ok = _plumber(row["content"])
    else:
        content_ok = _content_ok(spec["task"], row["content"])
    if not content_ok:
        return False
    if "window" in spec:
        if not _float(row["reminder_timestamp"]):
            return False
        lower, upper = spec["window"]
        if not lower <= row["reminder_timestamp"] <= upper:
            return False
    elif not _time_ok(row["reminder_timestamp"], spec["time"], spec.get("tolerance", 60), spec.get("inclusive", False)):
        return False
    return _coordinates_ok(row, _location(pre, spec.get("location")))


def _reminder_parts(pre, post):
    if not isinstance(pre, dict) or not isinstance(post, dict) or set(pre) != set(post):
        return None
    for key in pre:
        if key != "REMINDER" and not _strict_equal(pre[key], post[key]):
            return None
    before = pre.get("REMINDER")
    after = post.get("REMINDER")
    if not isinstance(before, dict) or not isinstance(after, dict) or set(before) != set(after):
        return None
    for key in before:
        if key not in ("seed", "new") and not _strict_equal(before[key], after[key]):
            return None
    if not isinstance(before.get("seed"), dict) or not isinstance(after.get("seed"), dict):
        return None
    if not isinstance(before.get("new"), list) or not isinstance(after.get("new"), list):
        return None
    return before["seed"], after["seed"], before["new"], after["new"]


def _new_rows_ok(pre_new, post_new, specs, pre):
    if len(post_new) != len(pre_new) + len(specs):
        return False
    if not _strict_equal(post_new[:len(pre_new)], pre_new):
        return False
    candidates = post_new[len(pre_new):]
    used = set()

    def assign(index):
        if index == len(specs):
            return True
        for candidate_index, candidate in enumerate(candidates):
            if candidate_index not in used and _new_row_ok(candidate, specs[index], pre):
                used.add(candidate_index)
                if assign(index + 1):
                    return True
                used.remove(candidate_index)
        return False

    return assign(0)


def _add_specs(task_id):
    specs = {
        "t01_add_passport_date": [{"time": 1779901200.0}],
        "t02_add_tomorrow_5pm_milk": [{"time": 1778976000.0}],
        "t03_add_weekday_recycling": [{"time": 1779199200.0}],
        "t04_add_in_two_hours_laundry": [{"time": 1778869800.0, "inclusive": True}],
        "t05_add_tomorrow_evening_grandma": [{"window": (1778976000.0, 1778990400.0)}],
        "t06_add_here_bike": [{"time": 1778893200.0, "location": "current"}],
        "t07_add_same_place_swimsuit": [{"time": 1779044400.0, "location": "bathing"}],
        "t08_add_two_tuesday": [
            {"time": 1779206400.0, "content": "water"},
            {"time": 1779220800.0, "content": "plumber"},
        ],
    }
    result = copy.deepcopy(specs[task_id])
    for spec in result:
        spec["task"] = task_id
    return result


def _modified_ok(before, after, task_id, pre):
    if not isinstance(after, dict) or set(before) != set(after):
        return False
    if not _float(after.get("creation_timestamp")) or after["creation_timestamp"] != NOW:
        return False
    for key in before:
        if key not in ("content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"):
            if not _strict_equal(before[key], after[key]):
                return False
    if task_id == "t12_modify_dentist_content":
        if not _content_ok(task_id, after.get("content")):
            return False
    elif not _strict_equal(before.get("content"), after.get("content")):
        return False
    if task_id in ("t09_modify_upcoming_tomorrow", "t10_modify_saturday_mom_to_sunday", "t11_modify_snooze_expense"):
        target = {
            "t09_modify_upcoming_tomorrow": 1778976000.0,
            "t10_modify_saturday_mom_to_sunday": 1779040800.0,
            "t11_modify_snooze_expense": 1778887800.0,
        }[task_id]
        if not _time_ok(after.get("reminder_timestamp"), target, 60, task_id == "t11_modify_snooze_expense"):
            return False
    elif not _strict_equal(before.get("reminder_timestamp"), after.get("reminder_timestamp")):
        return False
    if task_id == "t13_modify_drycleaning_here":
        return _coordinates_ok(after, _location(pre, "current"))
    return _strict_equal(before.get("latitude"), after.get("latitude")) and _strict_equal(before.get("longitude"), after.get("longitude"))


def _verify_action(task_id, pre, post):
    parts = _reminder_parts(pre, post)
    if parts is None:
        return False
    pre_seed, post_seed, pre_new, post_new = parts
    if task_id in ADD_TASKS:
        return _strict_equal(pre_seed, post_seed) and _new_rows_ok(pre_new, post_new, _add_specs(task_id), pre)
    if task_id in MODIFY_TASKS:
        target = {
            "t09_modify_upcoming_tomorrow": BATHING,
            "t10_modify_saturday_mom_to_sunday": MOM_SATURDAY,
            "t11_modify_snooze_expense": EXPENSE,
            "t12_modify_dentist_content": DENTIST,
            "t13_modify_drycleaning_here": DRY_CLEANING,
        }[task_id]
        if target not in pre_seed or target not in post_seed:
            return False
        before_target = pre_seed[target]
        if not isinstance(before_target, dict):
            return False
        before_others = {key: value for key, value in pre_seed.items() if key != target}
        after_others = {key: value for key, value in post_seed.items() if key != target}
        return (
            _strict_equal(before_others, after_others)
            and _modified_ok(before_target, post_seed[target], task_id, pre)
            and _strict_equal(pre_new, post_new)
        )
    expected = copy.deepcopy(pre_seed)
    if task_id == "t14_remove_upcoming":
        expected.pop(BATHING, None)
    elif task_id == "t15_remove_warriors":
        expected.pop(WARRIORS, None)
    else:
        expected = {key: row for key, row in expected.items() if row.get("reminder_timestamp", NOW + 1) > NOW}
    return _strict_equal(expected, post_seed) and _strict_equal(pre_new, post_new)


_ALIASES = {
    "bathing": ("bathing dress", "bathing", "navy", "swimsuit", "swim suit", "swimwear"),
    "merrily": ("merrily",),
    "warriors": ("warriors", "basketball", "game"),
    "company": ("company sf", "company", "sf tickets"),
    "library": ("library", "book"),
    "dry": ("dry cleaning", "dry-cleaning"),
    "mom": ("call mom", "mom"),
    "dentist": ("dentist", "dental"),
    "plants": ("water the plants", "plants"),
    "expense": ("expense report", "expense"),
    "rent": ("pay rent", "rent"),
    "car": ("car registration", "registration"),
}


def _first_alias(text, names, positive=False):
    best = None
    for name in names:
        for alias in _ALIASES[name]:
            for found in re.finditer(r"(?<![A-Za-z])(?:" + re.escape(alias) + ")", text, re.IGNORECASE | re.ASCII):
                if positive and not _positive_match(text, found):
                    continue
                if best is None or found.start() < best.start():
                    best = found
    return best


def _ordered_answer(answer, correct):
    correct_match = _first_alias(answer, (correct,), positive=True)
    if correct_match is None:
        return None
    others = tuple(name for name in _ALIASES if name != correct)
    other_match = _first_alias(answer, others)
    if other_match is not None and other_match.start() < correct_match.start():
        return None
    end = len(answer)
    for found in re.finditer(r"(?<![A-Za-z])(?:" + "|".join(
        re.escape(alias) for name in others for alias in _ALIASES[name]
    ) + ")", answer[correct_match.end():], re.IGNORECASE | re.ASCII):
        end = correct_match.end() + found.start()
        break
    return answer[:end]


def _time_values(text):
    values = []
    for malformed in re.finditer(r"(?<!\d)(\d{1,3}):(\d{1,3})(?::(\d{1,3}))?(?!\d)", text):
        hour_text, minute_text, second_text = malformed.groups()
        if (
            len(minute_text) != 2
            or (second_text is not None and len(second_text) != 2)
            or int(hour_text) > 23
            or int(minute_text) > 59
            or (second_text is not None and int(second_text) > 59)
        ):
            values.append(None)
    pattern = re.compile(
        r"(?<![\d:])(?:(?P<hour>[01]?\d|2[0-3]):(?P<minute>[0-5]\d)(?::(?P<second>[0-5]\d))?|(?P<bare>[1-9]|1[0-2]))"
        r"\s*(?P<meridiem>a\.?m\.?|p\.?m\.?)?",
        re.IGNORECASE | re.ASCII,
    )
    for found in pattern.finditer(text):
        following_start = found.end()
        if found.group("meridiem") is not None:
            following_start = found.start("meridiem")
        else:
            trailing_space = re.search(r"\s+$", found.group(0))
            if trailing_space:
                following_start -= len(trailing_space.group(0))
        following = text[following_start:]
        if found.group("bare") is not None and found.group("meridiem") is None:
            prefix = text[max(0, found.start() - 12):found.start()].lower()
            if not re.search(r"(?:\bat|\baround|\bby)\s*$", prefix) and not re.match(r"\s+(?:o['’]?clock\b|in\s+the\s+(?:morning|afternoon|evening)\b)", following, re.IGNORECASE):
                continue
        hour = int(found.group("hour") or found.group("bare"))
        minute = int(found.group("minute") or 0)
        second = int(found.group("second") or 0)
        meridiem = found.group("meridiem")
        if meridiem:
            if hour > 12:
                values.append(None)
                continue
            hour %= 12
            if meridiem.lower().startswith("p"):
                hour += 12
        else:
            if re.match(r"\s+in\s+the\s+(?:afternoon|evening)\b|\s+at\s+night\b", following, re.IGNORECASE) and hour < 12:
                hour += 12
        values.append(hour * 3600 + minute * 60 + second)
    word_hours = {name: index for index, name in enumerate(("twelve", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven"))}
    small_numbers = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen")
    minute_words = {name: index for index, name in enumerate(small_numbers)}
    minute_words["oh"] = 0
    for tens, base in (("twenty", 20), ("thirty", 30), ("forty", 40), ("fifty", 50)):
        minute_words[tens] = base
        for unit in range(1, 10):
            minute_words[f"{tens} {small_numbers[unit]}"] = base + unit
    minute_pattern = "|".join(re.escape(name).replace(r"\ ", r"[\s-]") for name in sorted(minute_words, key=len, reverse=True))
    word_pattern = r"(?<![A-Za-z])(" + "|".join(word_hours) + r")(?::([0-5]\d)|\s+(" + minute_pattern + r")(?![A-Za-z]))?\s*(a\.?m\.?|p\.?m\.?)?"
    for found in re.finditer(word_pattern, text, re.IGNORECASE | re.ASCII):
        prefix = text[max(0, found.start() - 12):found.start()].lower()
        following = text[found.end():]
        meridiem = found.group(4)
        if not meridiem and not found.group(3) and not re.search(r"(?:\bat|\baround|\bby)\s*$", prefix) and not re.match(r"\s+(?:o['’]?clock\b|in\s+the\s+(?:morning|afternoon|evening)\b|at\s+night\b)", following, re.IGNORECASE):
            continue
        hour = word_hours[found.group(1).lower()] % 12
        if meridiem and meridiem.lower().startswith("p"):
            hour += 12
        elif not meridiem and re.match(r"\s+in\s+the\s+(?:afternoon|evening)\b|\s+at\s+night\b", following, re.IGNORECASE):
            hour += 12
        minute = int(found.group(2)) if found.group(2) else minute_words.get(found.group(3).lower().replace("-", " "), 0) if found.group(3) else 0
        values.append(hour * 3600 + minute * 60)
    for found in re.finditer(r"(?<![A-Za-z])(noon|midday|midnight)(?![A-Za-z])", text, re.IGNORECASE):
        values.append(0 if found.group(1).lower() == "midnight" else 12 * 3600)
    return values


_WEEKDAYS = {
    "monday": 0, "mon": 0, "tuesday": 1, "tue": 1, "tues": 1,
    "wednesday": 2, "wed": 2, "thursday": 3, "thu": 3, "thur": 3, "thurs": 3,
    "friday": 4, "fri": 4, "saturday": 5, "sat": 5, "sunday": 6, "sun": 6,
}
_MONTHS = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3,
    "april": 4, "apr": 4, "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7,
    "august": 8, "aug": 8, "september": 9, "sep": 9, "sept": 9,
    "october": 10, "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12,
}


def _date_facts(text):
    facts = []
    weekday_pattern = "|".join(sorted(_WEEKDAYS, key=len, reverse=True))
    for found in re.finditer(r"(?<![A-Za-z])(" + weekday_pattern + r")(?![A-Za-z])", text, re.IGNORECASE):
        facts.append(("weekday", _WEEKDAYS[found.group(1).lower()]))
    for found in re.finditer(r"(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)", text):
        facts.append(("date", (int(found.group(2)), int(found.group(3)), int(found.group(1)))))
    for found in re.finditer(r"(?<!\d)(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?(?!\d)", text):
        year = int(found.group(3)) if found.group(3) else 2026
        if year < 100:
            year += 2000
        facts.append(("date", (int(found.group(1)), int(found.group(2)), year)))
    month_pattern = "|".join(sorted(_MONTHS, key=len, reverse=True))
    for found in re.finditer(
        r"(?<![A-Za-z])(" + month_pattern + r")(?![A-Za-z])(?:\s+|(?=\d))(\d{1,2})(?:st|nd|rd|th)?(?!\d)(?:\s*,?\s*(\d{4}))?",
        text, re.IGNORECASE,
    ):
        facts.append(("date", (_MONTHS[found.group(1).lower()], int(found.group(2)), int(found.group(3) or 2026))))
    for found in re.finditer(
        r"(?<!\d)(\d{1,2})(?:st|nd|rd|th)?(?!\d)(?:\s+|(?=[A-Za-z]))(" + month_pattern + r")(?![A-Za-z])(?:\s*,?\s*(\d{4}))?",
        text, re.IGNORECASE,
    ):
        facts.append(("date", (_MONTHS[found.group(2).lower()], int(found.group(1)), int(found.group(3) or 2026))))
    for found in re.finditer(r"(?<!\d)(\d{1,2})(?:st|nd|rd|th)(?![A-Za-z])", text, re.IGNORECASE):
        facts.append(("ordinal", int(found.group(1))))
    for found in re.finditer(r"(?<!\d)((?:19|20)\d{2})(?!\d)", text):
        facts.append(("year", int(found.group(1))))
    for found in re.finditer(r"(?<![A-Za-z])(today|tomorrow|yesterday|tonight)(?![A-Za-z])", text, re.IGNORECASE):
        facts.append(("relative", found.group(1).lower()))
    return facts


def _facts_match(facts, month, day, weekday, today=False):
    for kind, value in facts:
        if kind == "weekday" and value != weekday:
            return False
        if kind == "date" and value != (month, day, 2026):
            return False
        if kind == "ordinal" and value != day:
            return False
        if kind == "year" and value != 2026:
            return False
        if kind == "relative" and (value != "today" or not today):
            return False
    return True


def _timezone_ok(text):
    if re.search(r"(?<![A-Za-z])(?:UTC|GMT|PST|CST|CDT|MST|MDT|EST|EDT|AST|ADT|NST|NDT|HST|HDT|AKST|AKDT|BST|CET|CEST|EET|EEST|IST|JST|KST|AEST|AEDT|NZST|NZDT)(?![A-Za-z])", text, re.IGNORECASE):
        return False
    if re.search(r"\bPacific\s+Standard\s+Time\b", text, re.IGNORECASE):
        return False
    return re.search(r"\bAmerica/(?!Los_Angeles\b)[A-Za-z_]+(?:/[A-Za-z_]+)?", text) is None


def _dayparts_ok(text, seconds):
    hour = seconds // 3600
    for found in re.finditer(r"(?<![A-Za-z])(morning|afternoon|evening|night)(?![A-Za-z])", text, re.IGNORECASE):
        daypart = found.group(1).lower()
        if daypart == "morning" and not 5 <= hour < 12:
            return False
        if daypart == "afternoon" and not 12 <= hour < 17:
            return False
        if daypart in ("evening", "night") and not (17 <= hour < 24 or hour < 5):
            return False
    return True


def _without_true_creation_clauses(text, month, day, weekday, seconds, today=False):
    main_clause = r"(?:it\s+|the\s+reminder\s+|reminder\s+)?(?:is\s+)?(?:due|on|scheduled)\b"
    creation_clause = r"(?:it\s+|which\s+)?(?:was\s+)?creat"
    pieces = re.split(
        r"[.!?;\n()\[\]]+"
        r"|\s+and\s+(?=" + main_clause + r"|" + creation_clause + r")"
        r"|,\s*(?=and\s+" + main_clause + r"|" + main_clause + r"|" + creation_clause + r")",
        text,
        flags=re.IGNORECASE,
    )
    kept = []
    for piece in pieces:
        if re.search(r"creat", piece, re.IGNORECASE):
            facts = _date_facts(piece)
            times = _time_values(piece)
            if _timezone_ok(piece) and _dayparts_ok(piece, seconds) and _facts_match(facts, month, day, weekday, today) and all(value == seconds for value in times):
                continue
        kept.append(piece)
    return " ".join(kept)


def _upcoming_answer(answer):
    relevant = _ordered_answer(answer, "bathing")
    if relevant is None:
        return False
    if _has_positive(relevant, ("went off", "gone off", "fired", "expired", "overdue", "past", "yesterday", "ago")):
        return False
    if re.search(r"\b(?:not|isn['’]?t|wasn['’]?t)\s+(?:the\s+)?upcoming\b", relevant, re.IGNORECASE):
        return False
    if re.search(r"\b(?:cannot|can['’]?t)\s+(?:be\s+)?(?:the\s+)?upcoming\b", relevant, re.IGNORECASE):
        return False
    relevant = _without_true_creation_clauses(relevant, 5, 15, 4, 8 * 3600 + 30 * 60, True)
    if not _timezone_ok(relevant) or not _dayparts_ok(relevant, 10 * 3600 + 30 * 60) or not _facts_match(_date_facts(relevant), 5, 15, 4, True):
        return False
    return all(value == 10 * 3600 + 30 * 60 for value in _time_values(relevant))


def _dentist_answer(answer):
    answer = _without_true_creation_clauses(answer, 5, 12, 1, 13 * 3600 + 20 * 60)
    if not _timezone_ok(answer) or not _dayparts_ok(answer, 9 * 3600):
        return False
    facts = _date_facts(answer)
    if not _facts_match(facts, 5, 18, 0):
        return False
    if not any(kind in ("date", "ordinal") for kind, _ in facts):
        return False
    times = _time_values(answer)
    return bool(times) and all(value == 9 * 3600 for value in times)


_NUMBER_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19, "twenty": 20,
}


def _first_count(answer):
    pattern = r"(?<![A-Za-z])(\d+|" + "|".join(_NUMBER_WORDS) + r")(?![A-Za-z])"
    for found in re.finditer(pattern, answer, re.IGNORECASE):
        token = found.group(1).lower()
        value = int(token) if token.isdigit() else _NUMBER_WORDS[token]
        before = answer[:found.start()]
        after = answer[found.end():]
        if re.match(r"[.)]", after) and re.search(r"(?:^|\n)\s*$", before):
            continue
        if re.search(r"[:/\-]\s*$", before) or re.match(r"\s*(?::|/|-|[ap]\.?m\.?\b|o['’]?clock\b|st\b|nd\b|rd\b|th\b)", after, re.IGNORECASE):
            continue
        if re.search(r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\s+$", before, re.IGNORECASE):
            continue
        if value == 1 and re.match(r"\s+(?:of\s+(?:them|those|these)\b|is\b)", after, re.IGNORECASE):
            continue
        context = answer[max(0, found.start() - 35):found.end() + 35]
        local = re.match(r"\s+reminders\b", after, re.IGNORECASE) or re.search(r"\b(?:total|altogether|overall)\b|\b13\s+reminders\b", context, re.IGNORECASE)
        ticket_claim = re.match(r"\s+ticket\b|\s+reminders?\s+(?:about|regarding|for|are\s+about)\s+ticket", after, re.IGNORECASE)
        if value == 13 and local and not ticket_claim:
            continue
        return value, found
    return None


def _ticket_count_answer(answer):
    counted = _first_count(answer)
    if counted is None or counted[0] != 3:
        return False
    _, found = counted
    start = max(answer.rfind(".", 0, found.start()), answer.rfind("!", 0, found.start()), answer.rfind("?", 0, found.start()), answer.rfind("\n", 0, found.start()), answer.rfind(";", 0, found.start())) + 1
    ends = [position for position in (answer.find(".", found.end()), answer.find("!", found.end()), answer.find("?", found.end()), answer.find("\n", found.end()), answer.find(";", found.end())) if position >= 0]
    end = min(ends) if ends else len(answer)
    sentence = answer[start:end]
    non_tickets = ("bathing", "library", "dry", "mom", "dentist", "plants", "expense", "rent", "car")
    return _first_alias(sentence, non_tickets) is None


def _verify_answer(task_id, answer):
    if not isinstance(answer, str) or not answer.strip():
        return False
    if task_id == "t17_answer_upcoming":
        return _upcoming_answer(answer)
    if task_id == "t18_answer_created_yesterday":
        return _ordered_answer(answer, "merrily") is not None
    if task_id == "t19_answer_due_yesterday":
        return _ordered_answer(answer, "company") is not None
    if task_id == "t20_answer_dentist_when":
        return _dentist_answer(answer)
    return _ticket_count_answer(answer)


def verify(task_id, pre, post, trace, answer):
    try:
        if task_id not in ALL_TASKS:
            return "FAIL"
        if task_id in QUESTION_TASKS:
            passed = _strict_equal(pre, post) and _verify_answer(task_id, answer)
        elif task_id in NOOP_TASKS:
            passed = _strict_equal(pre, post)
        else:
            passed = _verify_action(task_id, pre, post)
        return "PASS" if passed else "FAIL"
    except Exception:
        return "FAIL"
