"""Deterministic verifier for the 23 reminder episodes."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from math import isfinite


NOW = 1778862600.0
PDT = timezone(timedelta(hours=-7))
FIELDS = {"content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"}
WRITES = {f"t{i:02d}" for i in range(1, 17)}
ANSWERS = {f"t{i:02d}" for i in range(17, 22)}
NOOPS = {"t22", "t23"}
TASK_IDS = {
    "t01_add_passport_date", "t02_add_tomorrow_5pm_milk", "t03_add_weekday_recycling",
    "t04_add_in_two_hours_laundry", "t05_add_tomorrow_evening_grandma", "t06_add_here_bike",
    "t07_add_same_place_swimsuit", "t08_add_two_tuesday", "t09_modify_upcoming_tomorrow",
    "t10_modify_saturday_mom_to_sunday", "t11_modify_snooze_expense",
    "t12_modify_dentist_content", "t13_modify_drycleaning_here", "t14_remove_upcoming",
    "t15_remove_warriors", "t16_remove_gone_off", "t17_answer_upcoming",
    "t18_answer_created_yesterday", "t19_answer_due_yesterday", "t20_answer_dentist_when",
    "t21_answer_count_tickets", "t22_noop_plants_exist", "t23_noop_no_cat_reminder",
}


def _ts(day: int, hour: int, minute: int = 0, month: int = 5) -> float:
    return datetime(2026, month, day, hour, minute, tzinfo=PDT).timestamp()


def _num(x: object) -> bool:
    return type(x) in (float, int) and isfinite(x)


def _row_ok(row: object) -> bool:
    return (
        isinstance(row, dict)
        and set(row) == FIELDS
        and isinstance(row["content"], str)
        and _num(row["creation_timestamp"])
        and _num(row["reminder_timestamp"])
        and all(v is None or _num(v) for v in (row["latitude"], row["longitude"]))
    )


def _word(pattern: str) -> re.Pattern[str]:
    return re.compile(r"(?<![A-Za-z])(?:" + pattern + r")[A-Za-z]*", re.I)


PAT = {
    "renew": _word("renew"),
    "passport": _word("passport"),
    "chocolate": _word("chocolate|choc"),
    "milk": _word("milk"),
    "recycling": _word("recycling"),
    "laundry": _word("laundry|wash"),
    "dryer": _word("dryer|drier"),
    "call": _word("call|facetime|phone|telephone|ring"),
    "grandma": re.compile(r"(?<![A-Za-z])(?:grandmother|grand-ma|grandma|granny|gran|nana)s?(?![A-Za-z])", re.I),
    "lock": _word("lock"),
    "bike": _word("bicycle|bike"),
    "return": _word("return|take|bring[ -]+back"),
    "swimsuit": _word("swimsuit|swim[ -]+suit|bathing|swimwear"),
    "pay": _word("pay"),
    "water": _word("water"),
    "bill": _word("bill"),
    "plumber": _word("plumber"),
    "dentist": _word("dentist|dental"),
    "crown": _word("crown"),
    "reschedule": _word("reschedule"),
    "cleaning": _word("cleaning"),
}


def _negative_before(text: str, pos: int) -> bool:
    """A local clause test; 'don't forget to' is an affirmative reminder."""
    before = text[:pos].lower()
    before = re.split(r"[.,;:!?]|\b(?:but|however)\b", before)[-1]
    if re.search(r"\b(?:don't|do not)\s+forget\s+to\b", before):
        before = re.sub(r"\b(?:don't|do not)\s+forget\s+to\b", "", before)
    return bool(re.search(r"\b(?:not|no|never|without|don't|doesn't|isn't|instead of|rather than)\b", before))


def _has(text: str, key: str) -> bool:
    return any(not _negative_before(text, m.start()) for m in PAT[key].finditer(text))


def _content(text: str, keys: tuple[str, ...]) -> bool:
    return all(_has(text, key) for key in keys)


def _content_ok(task: str, text: str, keys: tuple[str, ...]) -> bool:
    if not _content(text, keys):
        return False
    low = text.lower()
    if task == "t07":
        strong = re.search(r"\b(?:swimsuit|swim[ -]+suit|swimwear|bathing[ -]+suit)\b", low)
        if re.search(r"\bbathing\s+(?:dress|cap|towel|robe)\b", low) and not strong:
            return False
        if re.search(r"\b(?:return|take|bring back)\s+(?:the\s+|my\s+)?bathing\s+(?:dress|cap|towel|robe)\b", low):
            return False
    if task == "t05" and re.search(r"\b(?:grandpa|mom|mother|dad|father)\b", low):
        return False
    return True


def _same_location(row: dict, lat: object, lon: object) -> bool:
    return (
        _num(lat) and _num(lon)
        and _num(row["latitude"]) and _num(row["longitude"])
        and abs(row["latitude"] - lat) <= .001
        and abs(row["longitude"] - lon) <= .001
    )


def _new(row: dict, keys: tuple[str, ...], due: float, *, tolerance: float = 60,
         inclusive: bool = False, location: tuple | None = None) -> bool:
    delta = abs(row["reminder_timestamp"] - due)
    time_ok = delta <= tolerance if inclusive else delta < tolerance
    loc_ok = (row["latitude"] is None and row["longitude"] is None) if location is None else _same_location(row, *location)
    return row["creation_timestamp"] == NOW and time_ok and loc_ok and _content(row["content"], keys)


def _find(seed: dict, content: str, due: float | None = None) -> str:
    ids = [key for key, row in seed.items()
           if row["content"] == content and (due is None or row["reminder_timestamp"] == due)]
    if len(ids) != 1:
        raise ValueError("seed target is missing or ambiguous")
    return ids[0]


def _frame(pre: dict, post: dict) -> tuple[dict, dict, list]:
    if (not isinstance(pre, dict) or not isinstance(post, dict)
            or set(pre) != {"CONTACT", "MESSAGING", "REMINDER", "SANDBOX", "SETTING"}
            or set(pre) != set(post)):
        raise ValueError("bad state frame")
    for key in pre:
        if key != "REMINDER" and post[key] != pre[key]:
            raise ValueError("non-reminder state changed")
    a, b = pre["REMINDER"], post["REMINDER"]
    if not isinstance(a, dict) or not isinstance(b, dict) or set(a) != set(b):
        raise ValueError("bad reminder frame")
    if set(a) != {"columns", "id_anomalies", "new", "seed"}:
        raise ValueError("bad reminder keys")
    if a["columns"] != b["columns"] or a["id_anomalies"] != b["id_anomalies"]:
        raise ValueError("reminder metadata changed")
    if not isinstance(a["seed"], dict) or not isinstance(b["seed"], dict):
        raise ValueError("bad seed rows")
    if not isinstance(a["new"], list) or not isinstance(b["new"], list):
        raise ValueError("bad new rows")
    if any(not _row_ok(x) for x in (*a["seed"].values(), *b["seed"].values(), *a["new"], *b["new"])):
        raise ValueError("bad reminder row")
    if a["new"]:
        raise ValueError("unexpected preexisting new rows")
    return a["seed"], b["seed"], b["new"]


def _write(task: str, pre: dict, post: dict, seed: dict, after: dict, new: list) -> bool:
    # Exactly one targeted seed row may change, or selected seed rows may vanish.
    if task in {"t01", "t02", "t03", "t04", "t05", "t06", "t07", "t08"}:
        if after != seed or len(new) != (2 if task == "t08" else 1):
            return False
        loc = pre["SETTING"][0]
        bath = seed[_find(seed, "Buy a nice rich navy bathing dress")]
        specs = {
            "t01": [("renew", "passport", _ts(27, 10), None, False)],
            "t02": [("chocolate", "milk", _ts(16, 17), None, False)],
            "t03": [("recycling", "", _ts(19, 7), None, False)],
            "t04": [("laundry", "dryer", NOW + 7200, None, True)],
            "t05": [("call", "grandma", None, None, False)],
            "t06": [("lock", "bike", _ts(15, 18), (loc["latitude"], loc["longitude"]), False)],
            "t07": [("return", "swimsuit", _ts(17, 12), (bath["latitude"], bath["longitude"]), False)],
            "t08": [("pay", "water", _ts(19, 9), None, False),
                    ("call", "plumber", _ts(19, 13), None, False)],
        }
        if task == "t05":
            row = new[0]
            return (row["creation_timestamp"] == NOW and _content_ok(task, row["content"], ("call", "grandma"))
                    and _ts(16, 17) <= row["reminder_timestamp"] <= _ts(16, 21)
                    and row["latitude"] is None and row["longitude"] is None)
        def match(row: dict, spec: tuple) -> bool:
            k1, k2, due, location, inclusive = spec
            keys = (k1,) if not k2 else (k1, k2)
            if task == "t08" and k1 == "pay":
                keys = ("pay", "water", "bill")
            return _new(row, keys, due, inclusive=inclusive, location=location) and _content_ok(task, row["content"], keys)
        if task == "t08":
            return (match(new[0], specs[task][0]) and match(new[1], specs[task][1])) or (match(new[1], specs[task][0]) and match(new[0], specs[task][1]))
        return match(new[0], specs[task][0])

    if new:
        return False
    if task in {"t09", "t10", "t11", "t12", "t13"}:
        if task == "t09":
            target = min((k for k, v in seed.items() if v["reminder_timestamp"] > NOW), key=lambda k: seed[k]["reminder_timestamp"])
        elif task == "t10":
            target = _find(seed, "Call mom", _ts(16, 11))
        elif task == "t11":
            target = _find(seed, "Submit expense report")
        elif task == "t12":
            target = _find(seed, "Call the dentist to reschedule the cleaning")
        else:
            target = _find(seed, "Pick up dry cleaning")
        if set(after) != set(seed) or any(after[k] != v for k, v in seed.items() if k != target):
            return False
        old, row = seed[target], after[target]
        if row["creation_timestamp"] != NOW:
            return False
        if task == "t09":
            return all(row[k] == old[k] for k in ("content", "latitude", "longitude")) and abs(row["reminder_timestamp"] - _ts(16, 17)) < 60
        if task == "t10":
            return all(row[k] == old[k] for k in ("content", "latitude", "longitude")) and abs(row["reminder_timestamp"] - _ts(17, 11)) < 60
        if task == "t11":
            return all(row[k] == old[k] for k in ("content", "latitude", "longitude")) and abs(row["reminder_timestamp"] - (old["reminder_timestamp"] + 1800)) <= 60
        if task == "t12":
            content = row["content"]
            if not _content(content, ("call", "dentist", "crown")):
                return False
            if any(not _negative_before(content, m.start()) for key in ("reschedule", "cleaning") for m in PAT[key].finditer(content)):
                return False
            return (content != old["content"] and all(row[k] == old[k] for k in ("reminder_timestamp", "latitude", "longitude")))
        loc = pre["SETTING"][0]
        return (all(row[k] == old[k] for k in ("content", "reminder_timestamp"))
                and _same_location(row, loc["latitude"], loc["longitude"]))

    if task == "t14":
        targets = {min((k for k, v in seed.items() if v["reminder_timestamp"] > NOW), key=lambda k: seed[k]["reminder_timestamp"])}
    elif task == "t15":
        targets = {_find(seed, "Buy tickets for the Warriors game")}
    else:
        targets = {k for k, v in seed.items() if v["reminder_timestamp"] <= NOW}
    return after == {k: v for k, v in seed.items() if k not in targets}


OTHER_MENTIONS = re.compile(
    r"(?<![A-Za-z])(?:merrily|warriors|basketball|the game|library|books|company|"
    r"dentist|dental|dry cleaning|expense report|rent|passport|recycling|laundry|"
    r"grandma|grandmother|mom|plumber|plants|car registration|tickets|ticket)(?![A-Za-z])", re.I)


def _named_first(answer: str, target_pattern: str, target_family: str, future: bool = False) -> bool:
    target = re.search(target_pattern, answer, re.I)
    if target is None:
        return False
    for m in OTHER_MENTIONS.finditer(answer):
        if m.start() >= target.start():
            break
        name = m.group().lower()
        if name in ("ticket", "tickets") and target_family in ("merrily", "company") and target.start() - m.end() < 35:
            continue
        if name == target_family:
            continue
        return False
    clause = re.split(r"[.;,!?]", answer[:target.start()])[-1].lower()
    if re.search(r"\b(?:not|isn't|wasn't|never|no)\b", clause):
        return False
    near = answer[max(0, target.start()-55):target.end()+40].lower()
    if future and re.search(r"\b(?:already went off|already fired|in the past|expired)\b", near):
        return False
    return True


TIME_RE = re.compile(r"(?<!\d)(\d{1,2})(?::(\d{2}))?\s*(a\.?m\.?|p\.?m\.?)\b", re.I)
BARE_TIME_RE = re.compile(r"(?<!\d)(\d{1,2}):(\d{2})(?!\d)")


def _clock_times(text: str) -> list[tuple[int, int, int]]:
    found = []
    occupied = []
    for m in TIME_RE.finditer(text):
        hour = int(m.group(1)) % 12 + (12 if m.group(3).lower().startswith("p") else 0)
        found.append((m.start(), hour, int(m.group(2) or 0)))
        occupied.append((m.start(), m.end()))
    for m in BARE_TIME_RE.finditer(text):
        if not any(a <= m.start() < b for a, b in occupied):
            found.append((m.start(), int(m.group(1)), int(m.group(2))))
    return sorted(found)


def _answer_upcoming(answer: str) -> bool:
    if not _named_first(answer, r"(?<![A-Za-z])(?:navy|bathing\s+dress)(?![A-Za-z])", "bathing", future=True):
        return False
    for pos, hour, minute in _clock_times(answer):
        start = max((answer.rfind(mark, 0, pos) for mark in ".;,!?"), default=-1) + 1
        ends = [answer.find(mark, pos) for mark in ".;,!?" if answer.find(mark, pos) != -1]
        end = min(ends) if ends else len(answer)
        clause = answer[start:end].lower()
        if (hour, minute) == (10, 30) or ((hour, minute) == (8, 30) and re.search(r"creat(?:ed|ion)|set\s+up", clause)):
            continue
        return False
    low = answer.lower()
    if re.search(r"\b(?:tomorrow|yesterday|saturday|sunday|monday|tuesday|wednesday|thursday)\b", low):
        return False
    if re.search(r"\bmay\s+(?:1[0-46-9]|2\d|3[01])\b|\b5/(?:1[0-46-9]|2\d|3[01])\b", low):
        return False
    return True


def _answer_dentist(answer: str) -> bool:
    low = answer.lower()
    # A weekday alone is insufficient; the eighteenth must be explicit.
    date = bool(re.search(r"\b(?:may\s+18(?:th)?|18(?:th)?\s+(?:of\s+)?may|5/18(?:/2026|/26)?|2026-05-18|the\s+18th)\b", low))
    if not date:
        return False
    times = _clock_times(answer)
    if not any((h, m) == (9, 0) for _, h, m in times):
        return False
    # An entirely true creation clause may give May 12, 1:20 PM.
    creation = re.search(r"(?:created|creation|set up)[^.;,!?]*", low)
    if creation:
        c = creation.group()
        if not (re.search(r"\b(?:may\s+12|12\s+may|5/12|2026-05-12)\b", c)
                and any((h, m) == (13, 20) for _, h, m in _clock_times(c))):
            return False
        low = low[:creation.start()] + " " * (creation.end()-creation.start()) + low[creation.end():]
    if any((h, m) != (9, 0) for _, h, m in _clock_times(low)):
        return False
    if re.search(r"\b(?:sunday|tuesday|wednesday|thursday|friday|saturday)\b", low):
        return False
    if re.search(r"\b(?:19\d\d|20\d\d)\b", low.replace("2026", "")):
        return False
    # Reject any explicitly different day of month.
    low_dates = low
    for m in reversed(list(TIME_RE.finditer(low_dates))):
        low_dates = low_dates[:m.start()] + " " * (m.end()-m.start()) + low_dates[m.end():]
    if re.search(r"\b(?:may\s+(?!18\b)\d{1,2}(?:st|nd|rd|th)?|(?!18\b)\d{1,2}(?:st|nd|rd|th)?\s+may|5/(?!18\b)\d{1,2}|2026-05-(?!18\b)\d{2})\b", low_dates):
        return False
    return True


NUMBER_WORDS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
                "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
                "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
                "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
                "nineteen": 19, "twenty": 20}
COUNT_RE = re.compile(r"(?<![A-Za-z\d])(?:\d+|" + "|".join(NUMBER_WORDS) + r")(?![A-Za-z\d])", re.I)


def _answer_count(answer: str) -> bool:
    spans = []
    excluded = []
    for pattern in (
        r"\b\d{4}-\d{1,2}-\d{1,2}\b",
        r"\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b",
        r"\b(?:january|february|march|april|may|june|july|august|september|october|november|december)\s+\d{1,2}(?:st|nd|rd|th)?\b",
        r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:january|february|march|april|may|june|july|august|september|october|november|december)\b",
        r"\b\d{1,2}(?::\d{2})?\s*(?:a\.?m\.?|p\.?m\.?)\b",
        r"\b\d{1,2}:\d{2}\b",
    ):
        excluded.extend((m.start(), m.end()) for m in re.finditer(pattern, answer, re.I))
    for m in COUNT_RE.finditer(answer):
        value = m.group().lower()
        pos = m.start()
        if any(start <= pos < end for start, end in excluded):
            continue
        line = answer[answer.rfind("\n", 0, pos)+1:]
        if re.match(r"\s*\d+[.)]", line) and pos == answer.rfind("\n", 0, pos)+1+len(re.match(r"\s*", line).group()):
            continue
        if pos and answer[pos-1] in "/:-":
            continue
        if m.end() < len(answer) and answer[m.end()] in "/:":
            continue
        nearby = answer[max(0, pos-20):m.end()+35].lower()
        if value in ("13", "thirteen") and re.search(r"(?:13|thirteen)\s+(?:(?:total|overall)\s+reminders?|reminders?\s+(?:(?:in\s+)?total|overall))|total\s+(?:of\s+)?(?:13|thirteen)\s+reminders?", nearby):
            continue
        spans.append((pos, int(value) if value.isdigit() else NUMBER_WORDS[value]))
    if not spans or spans[0][1] != 3:
        return False
    pos = spans[0][0]
    sentence = re.split(r"[.!?\n]", answer[pos:])[0].lower()
    if re.search(r"\b(?:library|books|bathing|navy|dentist|dental|laundry|dry cleaning|expense report|plants|passport|mom|rent|recycling)\b", sentence):
        return False
    return True


def _answer(task: str, answer: str) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    if task == "t17":
        return _answer_upcoming(answer)
    if task == "t18":
        return _named_first(answer, r"(?<![A-Za-z])merrily(?![A-Za-z])", "merrily")
    if task == "t19":
        return _named_first(answer, r"(?<![A-Za-z])company(?:\s+sf)?(?![A-Za-z])", "company")
    if task == "t20":
        return _answer_dentist(answer)
    return _answer_count(answer)


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS or FAIL for a finished reminder episode; malformed input fails closed."""
    try:
        if (not isinstance(task_id, str) or not isinstance(trace, list)
                or (answer is not None and not isinstance(answer, str))
                or any(not isinstance(e, dict) or not {"tool", "args", "ok", "result", "error"} <= set(e) for e in trace)):
            return "FAIL"
        task = task_id.split("_", 1)[0]
        if task_id not in TASK_IDS:
            return "FAIL"
        seed, after, new = _frame(pre, post)
        if task in NOOPS:
            return "PASS" if seed == after and not new else "FAIL"
        if task in ANSWERS:
            return "PASS" if seed == after and not new and _answer(task, answer) else "FAIL"
        return "PASS" if _write(task, pre, post, seed, after, new) else "FAIL"
    except Exception:
        return "FAIL"
