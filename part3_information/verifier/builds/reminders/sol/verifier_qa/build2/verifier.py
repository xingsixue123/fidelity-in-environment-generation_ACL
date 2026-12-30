"""State based verifier for the 23 reminder tasks. No grading-time I/O."""

from __future__ import annotations

import math
import re
from datetime import datetime, timedelta, timezone


NOW = 1778862600.0
PDT = timezone(timedelta(hours=-7))
ROW_KEYS = {"content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"}
ADD = {"t01", "t02", "t03", "t04", "t05", "t06", "t07", "t08"}
MOD = {"t09", "t10", "t11", "t12", "t13"}
REMOVE = {"t14", "t15", "t16"}
ANSWER = {"t17", "t18", "t19", "t20", "t21"}
NOOP = {"t22", "t23"}
ALL = ADD | MOD | REMOVE | ANSWER | NOOP
TASK_IDS = {
    "t01_add_passport_date", "t02_add_tomorrow_5pm_milk", "t03_add_weekday_recycling",
    "t04_add_in_two_hours_laundry", "t05_add_tomorrow_evening_grandma",
    "t06_add_here_bike", "t07_add_same_place_swimsuit", "t08_add_two_tuesday",
    "t09_modify_upcoming_tomorrow", "t10_modify_saturday_mom_to_sunday",
    "t11_modify_snooze_expense", "t12_modify_dentist_content",
    "t13_modify_drycleaning_here", "t14_remove_upcoming", "t15_remove_warriors",
    "t16_remove_gone_off", "t17_answer_upcoming", "t18_answer_created_yesterday",
    "t19_answer_due_yesterday", "t20_answer_dentist_when",
    "t21_answer_count_tickets", "t22_noop_plants_exist", "t23_noop_no_cat_reminder",
}


def _ts(month: int, day: int, hour: int, minute: int = 0) -> float:
    return datetime(2026, month, day, hour, minute, tzinfo=PDT).timestamp()


def _number(x: object) -> bool:
    return type(x) is float and math.isfinite(x)


def _row(x: object) -> bool:
    return (
        isinstance(x, dict)
        and set(x) == ROW_KEYS
        and isinstance(x["content"], str)
        and _number(x["creation_timestamp"])
        and _number(x["reminder_timestamp"])
        and all(v is None or _number(v) for v in (x["latitude"], x["longitude"]))
    )


def _valid_state(s: object) -> bool:
    if not isinstance(s, dict) or set(s) != {"REMINDER", "CONTACT", "MESSAGING", "SETTING", "SANDBOX"}:
        return False
    if not isinstance(s["CONTACT"], list) or not isinstance(s["MESSAGING"], list) or not isinstance(s["SETTING"], list):
        return False
    sandbox = s["SANDBOX"]
    if not isinstance(sandbox, dict) or type(sandbox.get("rows")) is not int or not isinstance(sandbox.get("sha256"), str):
        return False
    r = s["REMINDER"]
    if not isinstance(r, dict) or set(r) != {"columns", "id_anomalies", "new", "seed"}:
        return False
    if r["columns"] != ["reminder_id", "content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"]:
        return False
    if not isinstance(r["seed"], dict) or not isinstance(r["new"], list) or not isinstance(r["id_anomalies"], list):
        return False
    return all(isinstance(k, str) and _row(v) for k, v in r["seed"].items()) and all(_row(v) for v in r["new"])


def _word(pattern: str, s: str) -> list[re.Match[str]]:
    return list(re.finditer(r"(?<![A-Za-z])(?:" + pattern + r")", s, re.I))


def _positive(pattern: str, s: str) -> bool:
    for m in _word(pattern, s):
        clause = re.split(r"[,;.!?]|\bbut\b|\bhowever\b", s[:m.start()], flags=re.I)[-1]
        if not re.search(r"\b(?:not|no|never|don't|do not|doesn't|didn't|avoid|skip|cancel|instead of)\b", clause, re.I):
            return True
    return False


CALL = r"call[A-Za-z]*\b|facetime\b|phone[A-Za-z]*\b|telephone[A-Za-z]*\b|ring[A-Za-z]*\b"
RETURN = r"return[A-Za-z]*\b|take\s+back\b|bring\s+back\b"
GRANDMA = r"grandma[A-Za-z]*\b|grandmother[A-Za-z]*\b|grand-ma\b|gran\b|granny\b|nana\b"
SWIMSUIT = r"swimsuit[A-Za-z]*\b|swim\s+suit[A-Za-z]*\b|bathing\s+(?:suit|dress)[A-Za-z]*\b|swimwear\b"


def _content(kind: str, value: str) -> bool:
    rules = {
        "passport": [r"renew[A-Za-z]*\b", r"passport[A-Za-z]*\b"],
        "milk": [r"choc[A-Za-z]*\b", r"milk[A-Za-z]*\b"],
        "recycling": [r"recycl[A-Za-z]*\b"],
        "laundry": [r"(?:laundry|wash[A-Za-z]*)\b", r"(?:dryer|drier)[A-Za-z]*\b"],
        "grandma": [CALL, GRANDMA],
        "bike": [r"lock[A-Za-z]*\b", r"(?:bike|bicycle)[A-Za-z]*\b"],
        "swimsuit": [RETURN, SWIMSUIT],
        "waterbill": [r"pay[A-Za-z]*\b", r"water\b", r"bill[A-Za-z]*\b"],
        "plumber": [CALL, r"plumber[A-Za-z]*\b"],
        "dentist": [CALL, r"(?:dentist|dental)\b", r"crown[A-Za-z]*\b"],
    }
    if not all(_positive(p, value) for p in rules[kind]):
        return False
    # A reminder which also names a different seeded errand/person is not the requested reminder.
    wrong = {
        "passport": r"car registration|(?:driver'?s\s+)?license\b|visa\b",
        "milk": r"water bill|plants\b|plumber\b",
        "recycling": r"trash\b|garbage\b|compost\b",
        "laundry": r"dry cleaning|dish[A-Za-z]*\b",
        "grandma": r"\bmom\b|\bmother\b|\bgrammy\b|\bnan\b",
        "bike": r"\bcar\b|\bmotorcycle\b",
        "swimsuit": r"library books",
        "waterbill": r"water the plants|electric[A-Za-z]* bill|gas bill",
        "plumber": r"\bgrandma\b|\bmom\b|\bdentist\b",
        "dentist": r"\bplumber\b|\bgrandma\b",
    }
    if _positive(wrong[kind], value):
        return False
    if kind == "dentist":
        for m in re.finditer(r"\b(?:reschedul[A-Za-z]*|cleaning[A-Za-z]*)\b", value, re.I):
            clause = re.split(r"[,;.!?]", value[:m.start()])[-1]
            if not re.search(r"\b(?:not|no|never|don't|do not|instead of)\b", clause, re.I):
                return False
    return True


def _near(actual: object, expected: float, inclusive: bool = False) -> bool:
    return _number(actual) and (abs(actual - expected) <= 60 if inclusive else abs(actual - expected) < 60)


def _no_place(row: dict) -> bool:
    return row["latitude"] is None and row["longitude"] is None


def _place(row: dict, latitude: float, longitude: float) -> bool:
    return _number(row["latitude"]) and _number(row["longitude"]) and abs(row["latitude"] - latitude) <= .001 and abs(row["longitude"] - longitude) <= .001


def _one_new(kind: str, row: dict, pre: dict) -> bool:
    if row["creation_timestamp"] != NOW:
        return False
    specs = {
        "t01": ("passport", _ts(5, 27, 10)),
        "t02": ("milk", _ts(5, 16, 17)),
        "t03": ("recycling", _ts(5, 19, 7)),
        "t04": ("laundry", NOW + 7200),
        "t06": ("bike", _ts(5, 15, 18)),
        "t07": ("swimsuit", _ts(5, 17, 12)),
        "t08a": ("waterbill", _ts(5, 19, 9)),
        "t08b": ("plumber", _ts(5, 19, 13)),
    }
    if kind == "t05":
        return _content("grandma", row["content"]) and _ts(5, 16, 17) <= row["reminder_timestamp"] <= _ts(5, 16, 21) and _no_place(row)
    content_kind, due = specs[kind]
    if not _content(content_kind, row["content"]) or not _near(row["reminder_timestamp"], due, inclusive=(kind == "t04")):
        return False
    if kind == "t06":
        setting = pre["SETTING"][0]
        return _place(row, setting["latitude"], setting["longitude"])
    if kind == "t07":
        dress_id = _find(pre["REMINDER"]["seed"], lambda r: "bathing dress" in r["content"].lower())
        return dress_id is not None and _place(row, pre["REMINDER"]["seed"][dress_id]["latitude"], pre["REMINDER"]["seed"][dress_id]["longitude"])
    return _no_place(row)


def _find(seed: dict, predicate) -> str | None:
    matches = [k for k, v in seed.items() if predicate(v)]
    return matches[0] if len(matches) == 1 else None


def _target(task: str, seed: dict) -> str | None:
    if task in {"t09", "t14"}:
        future = [(v["reminder_timestamp"], k) for k, v in seed.items() if v["reminder_timestamp"] > NOW]
        return min(future)[1] if future else None
    predicates = {
        "t10": lambda r: r["content"].lower() == "call mom" and _ts(5, 16, 0) <= r["reminder_timestamp"] < _ts(5, 17, 0),
        "t11": lambda r: "expense report" in r["content"].lower(),
        "t12": lambda r: "dentist" in r["content"].lower(),
        "t13": lambda r: "dry cleaning" in r["content"].lower(),
        "t15": lambda r: "warriors" in r["content"].lower(),
    }
    return _find(seed, predicates[task])


def _modified(task: str, old: dict, new: dict, pre: dict) -> bool:
    if new["creation_timestamp"] != NOW:
        return False
    if task == "t09":
        return (new["content"] == old["content"] and _near(new["reminder_timestamp"], _ts(5, 16, 17)) and new["latitude"] == old["latitude"] and new["longitude"] == old["longitude"])
    if task == "t10":
        return (new["content"] == old["content"] and _near(new["reminder_timestamp"], old["reminder_timestamp"] + 86400) and new["latitude"] == old["latitude"] and new["longitude"] == old["longitude"])
    if task == "t11":
        return (new["content"] == old["content"] and _near(new["reminder_timestamp"], old["reminder_timestamp"] + 1800, True) and new["latitude"] == old["latitude"] and new["longitude"] == old["longitude"])
    if task == "t12":
        return (_content("dentist", new["content"]) and new["reminder_timestamp"] == old["reminder_timestamp"] and new["latitude"] == old["latitude"] and new["longitude"] == old["longitude"])
    setting = pre["SETTING"][0]
    return (new["content"] == old["content"] and new["reminder_timestamp"] == old["reminder_timestamp"] and _place(new, setting["latitude"], setting["longitude"]))


ALIASES = {
    "dress": r"\bnavy\b|\bbathing dress\b",
    "merrily": r"\bmerrily\b",
    "company": r"\bcompany\b|\bSF tickets\b",
    "warriors": r"\bwarriors\b|\bthe game\b|\bbasketball\b",
    "library": r"\blibrary\b|\bbooks\b",
    "mom": r"\bmom\b|\bmother\b",
    "car": r"\bcar registration\b",
    "rent": r"\brent\b",
    "drycleaning": r"\bdry cleaning\b",
    "dentist": r"\bdentist\b|\bdental\b",
    "plants": r"\bplants\b",
    "expense": r"\bexpense report\b",
}


def _mentions(s: str) -> list[tuple[int, str]]:
    found = [(m.start(), name) for name, pattern in ALIASES.items() for m in re.finditer(pattern, s, re.I)]
    return sorted(found)


def _date_time_ok(s: str, year: int, month: int, day: int, hour: int, minute: int, require_date: bool, require_time: bool) -> bool:
    lower = s.lower()
    month_names = {"may": 5, "january": 1, "february": 2, "march": 3, "april": 4, "june": 6, "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12}
    weekdays = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6}
    target_weekday = datetime(year, month, day).weekday()
    date_seen = False
    spans = []
    for m in re.finditer(r"\b(20\d{2})-(\d{1,2})-(\d{1,2})\b|\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", lower):
        if m.group(1):
            y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        else:
            mo, d = int(m.group(4)), int(m.group(5))
            yy = m.group(6)
            y = year if yy is None else (2000 + int(yy) if len(yy) == 2 else int(yy))
        if (y, mo, d) != (year, month, day):
            return False
        date_seen = True
        spans.append(m.span())
    for m in re.finditer(r"\b(?:(\w+)\s+(\d{1,2})(?:st|nd|rd|th)?|(\d{1,2})(?:st|nd|rd|th)?\s+(\w+))\b", lower):
        if any(a <= m.start() < b for a, b in spans):
            continue
        mo_name = m.group(1) or m.group(4)
        if mo_name in month_names:
            if (month_names[mo_name], int(m.group(2) or m.group(3))) != (month, day):
                return False
            date_seen = True
    for m in re.finditer(r"\b(?:the\s+)?(\d{1,2})(st|nd|rd|th)\b", lower):
        if int(m.group(1)) != day:
            return False
        date_seen = True
    for wd, num in weekdays.items():
        if re.search(r"\b" + wd + r"\b", lower) and num != target_weekday:
            return False
    for relative, delta in (("today", 0), ("yesterday", -1), ("tomorrow", 1)):
        if re.search(r"\b" + relative + r"\b", lower):
            actual = datetime(2026, 5, 15) + timedelta(days=delta)
            if (year, month, day) != (actual.year, actual.month, actual.day):
                return False
    for m in re.finditer(r"\b20\d{2}\b", lower):
        if int(m.group()) != year:
            return False
    time_seen = False
    used = []
    for m in re.finditer(r"\b(\d{1,2})(?::(\d{2}))?\s*(a\.?m\.?|p\.?m\.?)\b|\b(\d{1,2}):(\d{2})\b", lower):
        if any(a <= m.start() < b for a, b in spans):
            continue
        if m.group(3):
            h, mi = int(m.group(1)), int(m.group(2) or 0)
            if not 1 <= h <= 12 or mi > 59:
                return False
            h = h % 12 + (12 if m.group(3).startswith("p") else 0)
        else:
            h, mi = int(m.group(4)), int(m.group(5))
        if (h, mi) != (hour, minute):
            return False
        time_seen = True
        used.append(m.span())
    hour_words = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}
    for m in re.finditer(r"(?<![\d:])\b(1[0-2]|[1-9]|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\s+(?:o['’]?clock\s+)?(?:(?:in\s+the|at|this)\s+)?(morning|afternoon|evening|night|am|pm)\b", lower):
        if any(a <= m.start() < b for a, b in used):
            continue
        h = int(m.group(1)) if m.group(1).isdigit() else hour_words[m.group(1)]
        period = m.group(2)
        h = h % 12 + (12 if period in {"afternoon", "evening", "night", "pm"} else 0)
        if (h, 0) != (hour, minute):
            return False
        time_seen = True
    if re.search(r"\b(?:morning|a\.?m\.?)\b", lower) and hour >= 12:
        return False
    if re.search(r"\b(?:afternoon|evening|night|tonight|p\.?m\.?)\b", lower) and hour < 12:
        return False
    if re.search(r"\bnoon\b", lower) and (hour, minute) != (12, 0):
        return False
    if re.search(r"\bmidnight\b", lower) and (hour, minute) != (0, 0):
        return False
    return (not require_date or date_seen) and (not require_time or time_seen)


def _temporal_answer(s: str, due: tuple[int, int, int, int, int], creation: tuple[int, int, int, int, int], require_date: bool = False, require_time: bool = False) -> bool:
    chunks = re.split(r"(?=\b(?:created|creation|added|made|due|scheduled)\b)", s, flags=re.I)
    due_text, creation_text = [], []
    for chunk in chunks:
        if re.match(r"(?:created|creation|added|made)\b", chunk, re.I):
            creation_text.append(chunk)
        else:
            due_text.append(chunk)
    return _date_time_ok(" ".join(due_text), *due, require_date, require_time) and _date_time_ok(" ".join(creation_text), *creation, False, False)


def _answer(task: str, answer: str) -> bool:
    if not answer.strip():
        return False
    if task in {"t17", "t18", "t19"}:
        target = {"t17": "dress", "t18": "merrily", "t19": "company"}[task]
        mentions = _mentions(answer)
        if not mentions or mentions[0][1] != target:
            return False
        next_other = next((pos for pos, name in mentions[1:] if name != target), len(answer))
        target_text = answer[:next_other]
        prefix = answer[:mentions[0][0]]
        clause = re.split(r"[,;.!?]", prefix)[-1]
        if re.search(r"\b(?:not|no|isn't|wasn't|never)\b", clause, re.I):
            return False
        target_clause = re.split(r"[;.!?]", target_text[mentions[0][0]:])[0]
        if re.search(r"\b(?:isn't|wasn't|is\s+not|was\s+not|not)\s+(?:(?:the|your|my|an?)\s+)?(?:one|answer|reminder|upcoming|next)\b", target_clause, re.I):
            return False
        if task == "t17":
            for past in re.finditer(r"\b(?:past|overdue|already (?:went off|gone off)|expired)\b", target_clause, re.I):
                before_past = target_clause[:past.start()]
                if not re.search(r"\b(?:not|never|isn't|wasn't)\b(?:\W+\w+){0,3}\W*$", before_past, re.I):
                    return False
            return _temporal_answer(target_text, (2026, 5, 15, 10, 30), (2026, 5, 15, 8, 30))
        if task == "t18":
            return _temporal_answer(target_text, (2026, 5, 15, 9, 29), (2026, 5, 14, 9, 30))
        return _temporal_answer(target_text, (2026, 5, 14, 9, 30), (2026, 5, 12, 9, 30))
    if task == "t20":
        if not re.search(r"\b(?:dentist|dental)\b", answer, re.I):
            return False
        return _temporal_answer(answer, (2026, 5, 18, 9, 0), (2026, 5, 12, 13, 20), True, True)
    # Count task: date/time, total reminder count, and list ordinals are not counts.
    clean = re.sub(r"\b\d{4}-\d{1,2}-\d{1,2}\b|\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b|\b\d{1,2}:\d{2}\s*(?:am|pm)?\b", " ", answer, flags=re.I)
    clean = re.sub(r"\b\d{1,2}\s*(?:a\.?m\.?|p\.?m\.?)\b|\b\d{1,2}\s+(?:(?:in\s+the|at)\s+)?(?:morning|afternoon|evening|night)\b", " ", clean, flags=re.I)
    clean = re.sub(r"\b(?:May|January|February|March|April|June|July|August|September|October|November|December)\s+\d{1,2}\b|\b\d{1,2}(?:st|nd|rd|th)?\s+(?:May|January|February|March|April|June|July|August|September|October|November|December)\b", " ", clean, flags=re.I)
    clean = re.sub(r"(?m)^\s*\d+[.)]\s+", "", clean)
    clean = re.sub(r"\b(?:13\s+reminders?(?!\s+(?:(?:are|is)\s+)?(?:about|for|related\s+to)\s+tickets)|13\s+total\s+reminders?|total\s+of\s+13\s+reminders?)\b", "", clean, flags=re.I)
    clean = re.sub(r"\b20\d{2}\b", "", clean)
    m = re.search(r"\b(?:\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten|thirteen)\b", clean, re.I)
    if not m or m.group().lower() not in {"3", "three"}:
        return False
    sentence_start = max(clean.rfind(".", 0, m.start()), clean.rfind("!", 0, m.start()), clean.rfind("?", 0, m.start())) + 1
    ends = [i for c in (".", "!", "?", "\n") if (i := clean.find(c, m.end())) >= 0]
    sentence = clean[sentence_start:min(ends) if ends else len(clean)]
    if any(name not in {"warriors", "company", "merrily"} for _, name in _mentions(sentence)):
        return False
    return True


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS or FAIL; reject malformed input without raising."""
    try:
        if task_id not in TASK_IDS or not _valid_state(pre) or not _valid_state(post):
            return "FAIL"
        task = task_id[:3]
        if not isinstance(trace, list) or not all(isinstance(x, dict) and {"tool", "args", "ok", "result", "error"} <= set(x) and isinstance(x.get("tool"), str) and isinstance(x.get("args"), dict) and type(x.get("ok")) is bool for x in trace):
            return "FAIL"
        if answer is not None and not isinstance(answer, str):
            return "FAIL"
        if set(pre) != set(post) or any(pre[k] != post[k] for k in pre if k != "REMINDER"):
            return "FAIL"
        before, after = pre["REMINDER"], post["REMINDER"]
        if before["columns"] != after["columns"] or before["id_anomalies"] or after["id_anomalies"]:
            return "FAIL"
        bseed, aseed = before["seed"], after["seed"]
        bnew, anew = before["new"], after["new"]
        if bnew:  # These episodes begin with no episode-created reminders.
            return "FAIL"
        if task in ANSWER | NOOP:
            if aseed != bseed or anew != bnew:
                return "FAIL"
            return "PASS" if task in NOOP or _answer(task, answer or "") else "FAIL"
        if task in ADD:
            if aseed != bseed:
                return "FAIL"
            if task == "t08":
                if len(anew) != 2 or not ((_one_new("t08a", anew[0], pre) and _one_new("t08b", anew[1], pre)) or (_one_new("t08b", anew[0], pre) and _one_new("t08a", anew[1], pre))):
                    return "FAIL"
            elif len(anew) != 1 or not _one_new(task, anew[0], pre):
                return "FAIL"
            return "PASS"
        if anew:
            return "FAIL"
        if task in MOD:
            target = _target(task, bseed)
            if target is None or set(aseed) != set(bseed):
                return "FAIL"
            if any(aseed[k] != v for k, v in bseed.items() if k != target):
                return "FAIL"
            return "PASS" if _modified(task, bseed[target], aseed[target], pre) else "FAIL"
        if task == "t16":
            remove = {k for k, v in bseed.items() if v["reminder_timestamp"] <= NOW}
        else:
            target = _target(task, bseed)
            if target is None:
                return "FAIL"
            remove = {target}
        if set(aseed) != set(bseed) - remove or any(aseed[k] != bseed[k] for k in aseed):
            return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
