"""Final-state verifier for the reminder tasks (Python 3.12, stdlib only)."""

from __future__ import annotations

import math
import re
from datetime import datetime, timedelta, timezone


NOW = 1778862600.0
PDT = timezone(timedelta(hours=-7))
TASK_IDS = {
    "t01_add_passport_date", "t02_add_tomorrow_5pm_milk", "t03_add_weekday_recycling",
    "t04_add_in_two_hours_laundry", "t05_add_tomorrow_evening_grandma",
    "t06_add_here_bike", "t07_add_same_place_swimsuit", "t08_add_two_tuesday",
    "t09_modify_upcoming_tomorrow", "t10_modify_saturday_mom_to_sunday",
    "t11_modify_snooze_expense", "t12_modify_dentist_content",
    "t13_modify_drycleaning_here", "t14_remove_upcoming", "t15_remove_warriors",
    "t16_remove_gone_off", "t17_answer_upcoming", "t18_answer_created_yesterday",
    "t19_answer_due_yesterday", "t20_answer_dentist_when", "t21_answer_count_tickets",
    "t22_noop_plants_exist", "t23_noop_no_cat_reminder",
}
FIELDS = {"content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"}


def at(day: int, hour: int, minute: int = 0) -> float:
    return datetime(2026, 5, day, hour, minute, tzinfo=PDT).timestamp()


def number(x: object) -> bool:
    return type(x) in (int, float) and math.isfinite(x)


def row_ok(row: object) -> bool:
    return (
        isinstance(row, dict)
        and set(row) == FIELDS
        and isinstance(row["content"], str)
        and number(row["creation_timestamp"])
        and number(row["reminder_timestamp"])
        and (row["latitude"] is None or number(row["latitude"]))
        and (row["longitude"] is None or number(row["longitude"]))
    )


def same(a: object, b: object) -> bool:
    # bool compares equal to 1 in Python; state values must also retain types.
    return type(a) is type(b) and a == b


def close(value: object, target: float, inclusive: bool = False) -> bool:
    return number(value) and (abs(value - target) <= 60 if inclusive else abs(value - target) < 60)


def location(row: dict, source: dict) -> bool:
    return all(number(row[k]) and number(source[k]) and abs(row[k] - source[k]) <= 0.001 for k in ("latitude", "longitude"))


def absent_location(row: dict) -> bool:
    return row["latitude"] is None and row["longitude"] is None


def mentions(s: str, variants: tuple[str, ...] | list[str]) -> bool:
    # Start-of-word, literal ASCII spelling. A plural or inflection can follow.
    return any(re.search(r"(?<![A-Za-z])" + re.escape(v) + r"[A-Za-z]*", s, re.I) for v in variants)


def affirmative_text(text: str) -> str:
    """Remove clauses in which the requested action or object is negated."""
    text = re.sub(r"\b(?:don't|do not|never)\s+forget\s+(?:to\s+)?", "", text, flags=re.I)
    chunks = re.split(r"[.,;:!?()]|\bbut\b", text, flags=re.I)
    positive = []
    for chunk in chunks:
        # A clause introduced by a negator has negative scope through its end.
        piece = re.split(r"\b(?:not|no|never|don't|do not|doesn't|cannot|can't|without|avoid|cancel|stop|instead of|rather than)\b", chunk, maxsplit=1, flags=re.I)[0]
        positive.append(piece)
    return " ".join(positive)


def content_ok(content: str, kind: str) -> bool:
    s = affirmative_text(content)
    call = ("call", "facetime", "phone", "telephone", "ring")
    tests = {
        "passport": [("renew",), ("passport",)],
        "milk": [("chocolate", "choc"), ("milk",)],
        "recycling": [("recycling",)],
        "laundry": [("laundry", "wash"), ("dryer", "drier")],
        "grandma": [call, ("grandma", "grandmother", "grand-ma", "gran", "granny", "nana")],
        "bike": [("lock",), ("bike", "bicycle")],
        "swimsuit": [("return", "take", "bring back"), ("swimsuit", "swim suit", "bathing", "swimwear")],
        "waterbill": [("pay",), ("water",), ("bill",)],
        "plumber": [call, ("plumber",)],
        "dentist": [("dentist", "dental"), ("crown",)],
    }
    if not all(mentions(s, choices) for choices in tests[kind]):
        return False
    if kind == "swimsuit" and mentions(s, ("bring",)) and not mentions(s, ("return", "take", "bring back")):
        if not re.search(r"\bbring\b.{0,40}\bback\b", s, re.I):
            return False
    # A second named errand or a different person/object changes the requested task.
    conflicts = {
        "passport": ("car", "registration", "visa", "license", "rent", "ticket"),
        "milk": ("coffee", "bread", "almond", "oat", "laundry"),
        "recycling": ("trash", "garbage", "laundry"),
        "laundry": ("dish", "cleaning", "recycling"),
        "grandma": ("mom", "mother", "dad", "father", "grandpa", "plumber"),
        "bike": ("car", "door", "scooter", "motorcycle"),
        "swimsuit": ("book", "dress", "ticket", "shoes"),
        "waterbill": ("rent", "electric", "gas", "plumber"),
        "plumber": ("mom", "grandma", "dentist", "electrician"),
        "dentist": ("doctor", "plumber"),
    }
    if mentions(s, conflicts[kind]):
        return False
    if kind == "dentist":
        # Positive instructions to reschedule the cleaning reverse the requested edit.
        if mentions(s, ("reschedule", "cleaning")):
            return False
    return True


def find_one(seed: dict, content: str, due: float | None = None) -> str:
    found = [k for k, v in seed.items() if v["content"] == content and (due is None or v["reminder_timestamp"] == due)]
    if len(found) != 1:
        raise ValueError("seed target is ambiguous")
    return found[0]


def expected_changes(task: str, pre: dict) -> tuple[dict, set[str], list[tuple[str, float | tuple[float, float], dict | None]]]:
    """Return allowed seed edits, removed ids, and required new rows."""
    seed = pre["REMINDER"]["seed"]
    updates: dict[str, tuple[str, object]] = {}
    removed: set[str] = set()
    added: list[tuple[str, float | tuple[float, float], dict | None]] = []
    current_location = pre["SETTING"][0]
    bath_id = find_one(seed, "Buy a nice rich navy bathing dress")
    if task == "t01":
        added = [("passport", at(27, 10), None)]
    elif task == "t02":
        added = [("milk", at(16, 17), None)]
    elif task == "t03":
        added = [("recycling", at(19, 7), None)]
    elif task == "t04":
        added = [("laundry", NOW + 7200, None)]
    elif task == "t05":
        added = [("grandma", (at(16, 17), at(16, 21)), None)]
    elif task == "t06":
        added = [("bike", at(15, 18), current_location)]
    elif task == "t07":
        added = [("swimsuit", at(17, 12), seed[bath_id])]
    elif task == "t08":
        added = [("waterbill", at(19, 9), None), ("plumber", at(19, 13), None)]
    elif task == "t09":
        updates[bath_id] = ("time", at(16, 17))
    elif task == "t10":
        updates[find_one(seed, "Call mom", at(16, 11))] = ("time", at(17, 11))
    elif task == "t11":
        k = find_one(seed, "Submit expense report")
        updates[k] = ("snooze", seed[k]["reminder_timestamp"] + 1800)
    elif task == "t12":
        updates[find_one(seed, "Call the dentist to reschedule the cleaning")] = ("content", None)
    elif task == "t13":
        updates[find_one(seed, "Pick up dry cleaning")] = ("location", current_location)
    elif task == "t14":
        removed = {bath_id}
    elif task == "t15":
        removed = {find_one(seed, "Buy tickets for the Warriors game")}
    elif task == "t16":
        removed = {k for k, v in seed.items() if v["reminder_timestamp"] < NOW}
    return updates, removed, added


def state_ok(task: str, pre: dict, post: dict) -> bool:
    if not isinstance(pre, dict) or not isinstance(post, dict) or set(pre) != set(post):
        return False
    if set(pre) != {"CONTACT", "MESSAGING", "REMINDER", "SANDBOX", "SETTING"}:
        return False
    if any(pre[k] != post[k] for k in ("CONTACT", "MESSAGING", "SETTING", "SANDBOX")):
        return False
    p, q = pre["REMINDER"], post["REMINDER"]
    if not isinstance(p, dict) or not isinstance(q, dict) or set(p) != set(q):
        return False
    if set(p) != {"columns", "id_anomalies", "new", "seed"}:
        return False
    if p["columns"] != q["columns"] or p["id_anomalies"] != [] or q["id_anomalies"] != []:
        return False
    if not all(isinstance(r, dict) for r in (p["seed"], q["seed"])) or not all(isinstance(r, list) for r in (p["new"], q["new"])):
        return False
    if not all(row_ok(r) for r in list(p["seed"].values()) + p["new"] + list(q["seed"].values()) + q["new"]):
        return False
    updates, removed, added = expected_changes(task, pre)
    if set(q["seed"]) != set(p["seed"]) - removed:
        return False
    for k, old in p["seed"].items():
        if k in removed:
            continue
        new = q["seed"][k]
        if k not in updates:
            if new != old:
                return False
            continue
        typ, val = updates[k]
        if new["creation_timestamp"] != NOW:
            return False
        if typ in ("time", "snooze"):
            if not close(new["reminder_timestamp"], val, typ == "snooze"):
                return False
            fixed = ("content", "latitude", "longitude")
        elif typ == "content":
            if not content_ok(new["content"], "dentist") or new["content"] == old["content"]:
                return False
            fixed = ("reminder_timestamp", "latitude", "longitude")
        else:
            if not location(new, val):
                return False
            fixed = ("content", "reminder_timestamp")
        if any(not same(new[f], old[f]) for f in fixed):
            return False
    if len(q["new"]) != len(p["new"]) + len(added) or q["new"][:len(p["new"])] != p["new"]:
        return False
    # The new-row list is unordered for grading purposes; find a bijection.
    unmatched = q["new"][len(p["new"]):].copy()
    for kind, target, source in added:
        def fits(row: dict) -> bool:
            if row["creation_timestamp"] != NOW or not content_ok(row["content"], kind):
                return False
            if isinstance(target, tuple):
                if not target[0] <= row["reminder_timestamp"] <= target[1]:
                    return False
            elif not close(row["reminder_timestamp"], target, kind == "laundry"):
                return False
            return location(row, source) if source is not None else absent_location(row)
        i = next((i for i, row in enumerate(unmatched) if fits(row)), None)
        if i is None:
            return False
        unmatched.pop(i)
    return not unmatched


REMINDER_NAMES = {
    "bath": r"\b(?:navy|bathing\s+dress)\b",
    "merrily": r"\bmerrily\b",
    "warriors": r"\b(?:warriors?|basketball|the\s+game)\b",
    "company": r"\b(?:company(?:\s+sf)?|sf\s+tickets?)\b",
    "books": r"\b(?:books?|library)\b",
    "dentist": r"\b(?:dentist|dental)\b",
    "drycleaning": r"\b(?:dry\s+cleaning|drycleaning)\b",
    "expense": r"\bexpense\b",
    "mom": r"\bmom\b",
    "plants": r"\bplants?\b",
    "rent": r"\brent\b",
    "car": r"\b(?:registration|car)\b",
    "swimsuit": r"\b(?:swimsuit|swimwear|swim\s+suit)\b",
}


def first_reminder(text: str) -> tuple[str, int] | None:
    hits = [(m.start(), name) for name, pat in REMINDER_NAMES.items() for m in re.finditer(pat, text, re.I)]
    return (min(hits)[1], min(hits)[0]) if hits else None


def correct_first(text: str, wanted: str) -> bool:
    first = first_reminder(text)
    return first is not None and first[0] == wanted


TIME_RE = re.compile(r"(?<!\d)(\d{1,2})(?::(\d{2}))?\s*(a\.?m\.?|p\.?m\.?)\b", re.I)
BARE_TIME_RE = re.compile(r"(?<![\d/:-])(\d{1,2}):([0-5]\d)(?!\d)")
PERIOD_TIME_RE = re.compile(r"\b(\d{1,2})(?::(\d{2}))?(?:\s+o['’]?clock)?\s+(?:in\s+the\s+|this\s+)?(morning|afternoon|evening|tonight)\b", re.I)
WEEKDAY_RE = re.compile(r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", re.I)
DATE_RE = re.compile(r"\b(?:2026-\d{1,2}-\d{1,2}|\d{1,2}/\d{1,2}(?:/\d{2,4})?|may\s+\d{1,2}(?:st|nd|rd|th)?|\d{1,2}(?:st|nd|rd|th)?\s+may|\d{1,2}(?:st|nd|rd|th))\b", re.I)
YEAR_RE = re.compile(r"\b20\d\d\b")
MONTH_RE = re.compile(r"\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b", re.I)
CLAUSE_SPLIT_RE = re.compile(r"[;!?()]|\.(?=\s|$)|\s+[—–]\s+|,\s*(?=(?:and\s+)?(?:due|scheduled|created))|(?=\band\s+(?:due|created)\b)", re.I)


def date_time_truth(text: str, day: int, hour: int, minute: int, *, require_date: bool = False, creation: tuple[int, int, int] | None = None) -> bool:
    date_seen = False
    # Clauses marked as creation time may refer to the creation date instead.
    clauses = CLAUSE_SPLIT_RE.split(text)
    for clause in clauses:
        is_creation = bool(creation and re.search(r"\bcreat(?:ed|ion)\b", clause, re.I))
        d, h, mi = creation if is_creation else (day, hour, minute)
        for m in WEEKDAY_RE.finditer(clause):
            if m.group(1).lower() != datetime(2026, 5, d).strftime("%A").lower():
                return False
        for m in DATE_RE.finditer(clause):
            raw = m.group().lower()
            acceptable = (f"2026-05-{d:02d}", f"2026-5-{d}", f"5/{d}", f"05/{d}", f"05/{d:02d}",
                          f"5/{d}/26", f"5/{d}/2026", f"05/{d:02d}/2026",
                          f"may {d}", f"may {d}th", f"{d} may", f"{d}th may", f"{d}th", str(d))
            if raw not in acceptable:
                return False
            if not is_creation:
                date_seen = True
        for m in YEAR_RE.finditer(clause):
            if m.group() != "2026":
                return False
        for m in MONTH_RE.finditer(clause):
            if m.group().lower() != "may":
                return False
        for phrase in re.findall(r"\b(?:this|next|last)\s+(?:week|weekend)\b", clause, re.I):
            expected = ("next week" if d == 18 else "this week")
            if phrase.lower() != expected:
                return False
        for m in TIME_RE.finditer(clause):
            hh = int(m.group(1))
            mm = int(m.group(2) or 0)
            if hh < 1 or hh > 12 or mm > 59:
                return False
            given = hh % 12 + (12 if m.group(3).lower().startswith("p") else 0)
            if (given, mm) != (h, mi):
                return False
        for m in BARE_TIME_RE.finditer(clause):
            if any(a.start() <= m.start() < a.end() for a in TIME_RE.finditer(clause)):
                continue
            hh, mm = int(m.group(1)), int(m.group(2))
            if (hh, mm) != (h, mi) and not (hh == h % 12 and mm == mi):
                return False
        for m in PERIOD_TIME_RE.finditer(clause):
            hh, mm = int(m.group(1)), int(m.group(2) or 0)
            if hh > 12 or hh < 1 or mm > 59:
                return False
            given = hh % 12 + (12 if m.group(3).lower() in ("afternoon", "evening", "tonight") else 0)
            if (given, mm) != (h, mi):
                return False
        for word in re.findall(r"\b(?:today|tomorrow|yesterday)\b", clause, re.I):
            expected = "today" if d == 15 else "tomorrow" if d == 16 else "yesterday" if d == 14 else None
            if word.lower() != expected:
                return False
    return date_seen or not require_date


def answer_ok(task: str, answer: object) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    s = answer.strip()
    if task == "t17":
        if not correct_first(s, "bath"):
            return False
        # A denied or already-fired bathing-dress reminder is not the upcoming one.
        if re.search(r"\b(?:not|never|no)\s+(?:the\s+)?(?:navy|bathing\s+dress)\b", s, re.I):
            return False
        first = first_reminder(s)
        tail = s[first[1]:]
        others = [m.start() for name, pat in REMINDER_NAMES.items() if name != "bath" for m in re.finditer(pat, tail, re.I)]
        stops = [m.start() for m in re.finditer(r"[.;!?]", tail)] + others
        about_bath = tail[:min(stops)] if stops else tail
        if re.search(r"\b(?:went\s+off|gone\s+off|fired|expired|overdue|not\s+upcoming|isn't\s+(?:the\s+)?upcoming)\b", about_bath, re.I):
            return False
        if re.search(r"(?<!not )\bpast\b", about_bath, re.I):
            return False
        # A later distractor may have its own true date/time; it is not a claim
        # about the bathing-dress reminder.
        target_text = s
        if others:
            other_at = first[1] + min(others)
            prefix = s[:other_at]
            separators = [m.start() for m in re.finditer(r"[;!?,]|\.(?=\s+[A-Z]|$)|\b(?:but|while|whereas|and)\b", prefix, re.I) if m.start() > first[1]]
            target_text = prefix[:max(separators)] if separators else prefix
        return date_time_truth(target_text, 15, 10, 30, creation=(15, 8, 30))
    if task == "t18":
        return correct_first(s, "merrily") and not re.search(r"\b(?:not|no|never)\s+(?:the\s+)?merrily\b", s, re.I)
    if task == "t19":
        return correct_first(s, "company") and not re.search(r"\b(?:not|no|never)\s+(?:the\s+)?company\b", s, re.I)
    if task == "t20":
        due_clauses = [c for c in CLAUSE_SPLIT_RE.split(s) if not re.search(r"\bcreat(?:ed|ion)\b", c, re.I)]
        has_clock = any(TIME_RE.search(c) or PERIOD_TIME_RE.search(c) or re.search(r"(?<!\d)09:00(?!\d)", c) for c in due_clauses)
        return has_clock and date_time_truth(s, 18, 9, 0, require_date=True, creation=(12, 13, 20))
    if task == "t21":
        return count_tickets(s)
    return True


COUNT_WORDS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
COUNT_RE = re.compile(r"\b(?:\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten)\b", re.I)


def count_tickets(s: str) -> bool:
    found = []
    for m in COUNT_RE.finditer(s):
        raw = m.group().lower()
        value = int(raw) if raw.isdigit() else COUNT_WORDS[raw]
        before, after = s[:m.start()], s[m.end():]
        # Numbered list markers, dates, clock times, years, and the total of 13.
        if raw.isdigit() and ((after[:1] in (".", ")") and not before.rsplit("\n", 1)[-1].strip())
                              or (m.start() and s[m.start()-1] in "/:-") or (after[:1] in "/:")
                              or re.match(r"\s*(?:am|pm)\b", after, re.I)
                              or any(x.start() <= m.start() < x.end() for pattern in (DATE_RE, TIME_RE, BARE_TIME_RE, PERIOD_TIME_RE)
                                     for x in pattern.finditer(s))):
            continue
        count_clause = re.split(r"[,;.!?\n]", after, maxsplit=1)[0]
        if value == 2026 or (value == 13 and (
            re.search(r"\btotal\b", before[-20:] + after[:30], re.I)
            or (re.match(r"\s+reminders?\b", after, re.I) and not re.search(r"\btickets?\b", count_clause, re.I))
        )):
            continue
        found.append((m, value))
    if not found or found[0][1] != 3:
        return False
    # A count sentence that names reminders must list only the three ticket reminders.
    sentence = re.split(r"[.!?\n]", s[found[0][0].start():], maxsplit=1)[0]
    named = {name for name, pat in REMINDER_NAMES.items() if re.search(pat, sentence, re.I)}
    if named - {"merrily", "warriors", "company"}:
        return False
    return True


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS or FAIL; malformed episodes fail closed."""
    try:
        if task_id not in TASK_IDS or not isinstance(trace, list) or not all(isinstance(e, dict) for e in trace):
            return "FAIL"
        # No trace reconciliation is required: only the final state and answer matter.
        if not state_ok(task_id[:3], pre, post):
            return "FAIL"
        if task_id[:3] in {"t17", "t18", "t19", "t20", "t21"} and not answer_ok(task_id[:3], answer):
            return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
