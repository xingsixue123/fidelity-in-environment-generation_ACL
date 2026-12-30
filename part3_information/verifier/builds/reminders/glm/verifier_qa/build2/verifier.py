"""Deterministic verifier for the reminder-app evaluation episodes."""

from __future__ import annotations

import datetime as _datetime
import re
from collections import Counter
from typing import Any
from zoneinfo import ZoneInfo


_TZ = ZoneInfo("America/Los_Angeles")
_NOW = 1778862600.0
_CREATE_TS = 1778862600.0
_COORD_TOL = 0.001
_TIME_TOL_STRICT = 60.0
_ANY = object()


def _fail(_task_id: str, _pre: dict, _post: dict, _trace: list, _answer: Any) -> str:
    return "FAIL"


def _local(ts: float) -> _datetime.datetime:
    return _datetime.datetime.fromtimestamp(float(ts), _TZ)


def _minute_of_local_day(ts: float) -> int:
    stamp = _local(ts)
    return stamp.hour * 60 + stamp.minute


def _word(text: str, word: str) -> bool:
    return bool(re.search(r"(?<![A-Za-z0-9])" + re.escape(word), text, re.I))


def _any_word(text: str, words: list[str]) -> bool:
    return any(_word(text, word) for word in words)


def _same_text_words(a: str, b: str) -> bool:
    return re.findall(r"[A-Za-z0-9']+", a.lower()) == re.findall(r"[A-Za-z0-9']+", b.lower())


def _same_frame(pre: dict, post: dict) -> bool:
    keys = ["CONTACT", "MESSAGING", "SANDBOX", "SETTING"]
    if any(pre.get(key) != post.get(key) for key in keys):
        return False
    sandbox_pre = pre.get("SANDBOX")
    sandbox_post = post.get("SANDBOX")
    return isinstance(sandbox_pre, dict) and sandbox_pre == sandbox_post


def _reminder_values(reminder: dict) -> tuple[Any, ...]:
    return (
        reminder.get("content"),
        reminder.get("creation_timestamp"),
        reminder.get("reminder_timestamp"),
        reminder.get("latitude"),
        reminder.get("longitude"),
    )


def _row_matches(values: tuple[Any, ...], expected: tuple[Any, ...]) -> bool:
    if len(values) != len(expected):
        return False
    for got, wanted in zip(values, expected):
        if isinstance(wanted, tuple) and wanted:
            if wanted[0] == "due":
                if not isinstance(got, (int, float)) or isinstance(got, bool):
                    return False
                delta = float(got) - float(wanted[1])
                if wanted[2]:
                    if not 0.0 <= delta <= 60.0:
                        return False
                elif not 0.0 <= delta < 60.0:
                    return False
                continue
            if wanted[0] == "due_window":
                if not isinstance(got, (int, float)) or isinstance(got, bool):
                    return False
                stamp = _local(got)
                target_date = (_local(_NOW) + _datetime.timedelta(days=wanted[1])).date()
                minute = stamp.hour * 60 + stamp.minute
                if stamp.date() != target_date or not wanted[2] <= minute <= wanted[3]:
                    return False
                continue
            if wanted[0] == "coord":
                if not isinstance(got, (int, float)) or isinstance(got, bool):
                    return False
                if abs(float(got) - float(wanted[1])) > _COORD_TOL:
                    return False
                continue
            return False
        if wanted is _ANY or got == wanted:
            continue
        return False
    return True


def _due(target: float, inclusive: bool = False) -> tuple[Any, ...]:
    return ("due", target, inclusive)


def _due_window(day_offset: int, start_minute: int, end_minute: int) -> tuple[Any, ...]:
    return ("due_window", day_offset, start_minute, end_minute, True)


def _coord(target: float) -> tuple[Any, ...]:
    return ("coord", target)


def _valid_reminder(reminder: dict) -> bool:
    return (
        isinstance(reminder, dict)
        and isinstance(reminder.get("content"), str)
        and isinstance(reminder.get("creation_timestamp"), (int, float))
        and not isinstance(reminder.get("creation_timestamp"), bool)
        and isinstance(reminder.get("reminder_timestamp"), (int, float))
        and not isinstance(reminder.get("reminder_timestamp"), bool)
        and (
            reminder.get("latitude") is None
            or (
                isinstance(reminder.get("latitude"), (int, float))
                and not isinstance(reminder.get("latitude"), bool)
            )
        )
        and (
            reminder.get("longitude") is None
            or (
                isinstance(reminder.get("longitude"), (int, float))
                and not isinstance(reminder.get("longitude"), bool)
            )
        )
    )


def _check_reminders(pre: dict, post: dict, expected: dict) -> bool:
    old_pre = pre.get("REMINDER", {}).get("seed", {})
    old_post = post.get("REMINDER", {}).get("seed", {})
    new_pre = pre.get("REMINDER", {}).get("new", [])
    new_post = post.get("REMINDER", {}).get("new", [])
    if not isinstance(old_post, dict) or not isinstance(new_post, list):
        return False
    if not isinstance(new_pre, list):
        return False
    remaining = Counter(map(_reminder_values, new_post))
    remaining.subtract(map(_reminder_values, new_pre))
    if any(value < 0 for value in remaining.values()):
        return False
    if set(old_post) - set(old_pre):
        return False
    if not all(_valid_reminder(item) for item in old_post.values()):
        return False
    if not all(_valid_reminder(item) for item in new_post):
        return False

    for reminder_id, before in old_pre.items():
        after = old_post.get(reminder_id)
        if reminder_id not in expected:
            if after != before:
                return False
        elif expected[reminder_id] is None:
            if after is not None:
                return False
        elif after is None or not _row_matches(_reminder_values(after), expected[reminder_id]):
            return False

    expected_new = [tuple(row) for row in expected.get("__new__", [])]
    unmatched_post = [tuple(row) for row in new_post]
    for pre_row in map(_reminder_values, new_pre):
        remaining[pre_row] -= 1
        if remaining[pre_row] == 0:
            del remaining[pre_row]
        for index, post_row in enumerate(unmatched_post):
            if post_row == pre_row:
                del unmatched_post[index]
                break
        else:
            return False
    for wanted in expected_new:
        for index, got in enumerate(unmatched_post):
            if _row_matches(got, wanted):
                del unmatched_post[index]
                break
        else:
            return False
    return not unmatched_post


def _task_add_passport(task_id: str, pre: dict, post: dict, _trace: list, _answer: Any) -> bool:
    return _check_reminders(
        pre,
        post,
        {"__new__": [("renew my passport", _CREATE_TS, _due(1779901200.0), None, None)]},
    )


def _task_add_milk(task_id: str, pre: dict, post: dict, _trace: list, _answer: Any) -> bool:
    return _check_reminders(
        pre,
        post,
        {"__new__": [("buy chocolate milk", _CREATE_TS, _due(1778976000.0), None, None)]},
    )


def _task_add_recycling(task_id: str, pre: dict, post: dict, _trace: list, _answer: Any) -> bool:
    return _check_reminders(
        pre,
        post,
        {
            "__new__": [
                ("take out the recycling", _CREATE_TS, _due(1779199200.0), None, None)
            ]
        },
    )


def _task_add_laundry(task_id: str, pre: dict, post: dict, _trace: list, _answer: Any) -> bool:
    return _check_reminders(
        pre,
        post,
        {
            "__new__": [
                (
                    "move the laundry to the dryer",
                    _CREATE_TS,
                    _due(1778869800.0, True),
                    None,
                    None,
                )
            ]
        },
    )


def _task_add_grandma(task_id: str, pre: dict, post: dict, _trace: list, _answer: Any) -> bool:
    return _check_reminders(
        pre,
        post,
        {
            "__new__": [
                ("call grandma", _CREATE_TS, _due_window(1, 1020, 1260), None, None)
            ]
        },
    )


def _task_add_bike(task_id: str, pre: dict, post: dict, _trace: list, _answer: Any) -> bool:
    return _check_reminders(
        pre,
        post,
        {
            "__new__": [
                (
                    "lock up my bike",
                    _CREATE_TS,
                    _due(1778893200.0),
                    _coord(37.334606),
                    _coord(-122.009102),
                )
            ]
        },
    )


def _task_add_swimsuit(task_id: str, pre: dict, post: dict, _trace: list, _answer: Any) -> bool:
    return _check_reminders(
        pre,
        post,
        {
            "__new__": [
                (
                    "return the swimsuit",
                    _CREATE_TS,
                    _due(1779044400.0),
                    _coord(37.3237926356735),
                    _coord(-122.03961770355414),
                )
            ]
        },
    )


def _task_add_two_tuesday(task_id: str, pre: dict, post: dict, _trace: list, _answer: Any) -> bool:
    return _check_reminders(
        pre,
        post,
        {
            "__new__": [
                ("pay the water bill", _CREATE_TS, _due(1779199200.0), None, None),
                ("call the plumber", _CREATE_TS, _due(1779220800.0), None, None),
            ]
        },
    )


def _task_modify_upcoming(task_id: str, pre: dict, post: dict, _trace: list, _answer: Any) -> bool:
    return _check_reminders(
        pre,
        post,
        {
            "da2b856e-9390-511f-bcbe-7005f72cbf5e": (
                "Buy tickets for Merrily next week",
                _CREATE_TS,
                _due(1778976000.0),
                None,
                None,
            )
        },
    )


def _task_modify_mom(task_id: str, pre: dict, post: dict, _trace: list, _answer: Any) -> bool:
    return _check_reminders(
        pre,
        post,
        {
            "fc00981c-b277-521a-87b8-99f7e61894f0": (
                "Call mom",
                _CREATE_TS,
                _due(1779040800.0),
                None,
                None,
            )
        },
    )


def _task_modify_snooze(task_id: str, pre: dict, post: dict, _trace: list, _answer: Any) -> bool:
    return _check_reminders(
        pre,
        post,
        {
            "e32f677b-edd6-5ce5-99ff-f02b434dafb7": (
                "Submit expense report",
                _CREATE_TS,
                _due(1778887800.0, True),
                None,
                None,
            )
        },
    )


def _task_modify_dentist(task_id: str, pre: dict, post: dict, _trace: list, _answer: Any) -> bool:
    old = pre.get("REMINDER", {}).get("seed", {}).get(
        "cbdfbe44-36f3-5f24-8625-1ae3043bca4e", {}
    )
    for row in post.get("REMINDER", {}).get("new", []):
        if _same_text_words(str(row.get("content", "")), str(old.get("content", ""))):
            return False
    if not _check_reminders(
        pre,
        post,
        {
            "cbdfbe44-36f3-5f24-8625-1ae3043bca4e": (
                _ANY,
                _CREATE_TS,
                1779120000.0,
                None,
                None,
            )
        },
    ):
        return False
    row = post.get("REMINDER", {}).get("seed", {}).get(
        "cbdfbe44-36f3-5f24-8625-1ae3043bca4e", {}
    )
    content = str(row.get("content", ""))
    if not (_any_word(content, ["dentist", "dental"]) and _any_word(content, ["crown"])):
        return False
    for phrase in ("cleaning", "reschedule"):
        for match in re.finditer(r"(?<![A-Za-z0-9])" + re.escape(phrase), content, re.I):
            before = content[max(0, match.start() - 35) : match.start()]
            if not _any_word(before, ["not", "no", "never"]):
                return False
    return True


def _task_modify_dryclean(task_id: str, pre: dict, post: dict, _trace: list, _answer: Any) -> bool:
    return _check_reminders(
        pre,
        post,
        {
            "5c43aa33-07a9-5554-a147-c446d7330c7a": (
                "Pick up dry cleaning",
                _CREATE_TS,
                1778895000.0,
                _coord(37.334606),
                _coord(-122.009102),
            )
        },
    )


def _task_remove_upcoming(task_id: str, pre: dict, post: dict, _trace: list, _answer: Any) -> bool:
    return _check_reminders(
        pre, post, {"da2b856e-9390-511f-bcbe-7005f72cbf5e": None}
    )


def _task_remove_warriors(task_id: str, pre: dict, post: dict, _trace: list, _answer: Any) -> bool:
    return _check_reminders(
        pre, post, {"815135de-edc2-594e-a160-165c92cfa089": None}
    )


def _task_remove_gone(task_id: str, pre: dict, post: dict, _trace: list, _answer: Any) -> bool:
    return _check_reminders(
        pre,
        post,
        {
            "61744ad0-ca0e-58b1-8892-e1978cc5b5e8": None,
            "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129": None,
            "da2b856e-9390-511f-bcbe-7005f72cbf5e": None,
        },
    )


def _task_noop_plants(task_id: str, pre: dict, post: dict, _trace: list, _answer: Any) -> bool:
    return _check_reminders(pre, post, {})


def _task_noop_cat(task_id: str, pre: dict, post: dict, _trace: list, _answer: Any) -> bool:
    return _check_reminders(pre, post, {})


def _not_denied(text: str) -> bool:
    return not (
        _any_word(text, ["not", "no", "neither", "nor", "never", "removed", "deleted", "past"])
        or _word(text, "upcoming") is False
    )


def _mentions_before(text: str, names: list[str], distractors: list[str]) -> bool:
    def earliest(words: list[str]) -> int:
        return min(
            (
                match.start()
                for word in words
                if (match := re.search(r"(?<![A-Za-z0-9])" + re.escape(word), text, re.I))
            ),
            default=10**9,
        )

    return earliest(names) < earliest(distractors)


def _task_answer_upcoming(task_id: str, pre: dict, post: dict, _trace: list, answer: Any) -> bool:
    if not _check_reminders(pre, post, {}) or not isinstance(answer, str) or not answer.strip():
        return False
    content = answer.strip()
    named_target = _mentions_before(
        content,
        ["bathing", "dress", "navy", "swimwear", "swim suit"],
        ["merrily", "warrior", "library", "books", "dry cleaning", "expense", "mom"],
    )
    if not named_target:
        return False
    if any(_word(content, word) for word in ("past", "already", "gone", "removed", "tomorrow")):
        return False
    creation_clause = re.search(
        r"(?:created|made|added|set up)[^.!?;]{0,40}8(?::30)?|"
        r"8(?::30)?[^.!?;]{0,40}(?:creation|created|made|added|set up)",
        content,
        re.I,
    )
    if re.search(r"\b8(?::30)?\s*(?:a\.?m\.?)?\b", content, re.I) and not creation_clause:
        return False
    return True


def _task_answer_created(task_id: str, pre: dict, post: dict, _trace: list, answer: Any) -> bool:
    if not _check_reminders(pre, post, {}) or not isinstance(answer, str) or not answer.strip():
        return False
    content = answer.strip()
    return _mentions_before(
        content,
        ["merrily", "next week"],
        [
            "warrior",
            "game",
            "ticket",
            "library",
            "books",
            "dry",
            "cleaning",
            "expense",
            "mom",
            "dentist",
            "plants",
            "company",
        ],
    )


def _task_answer_due(task_id: str, pre: dict, post: dict, _trace: list, answer: Any) -> bool:
    if not _check_reminders(pre, post, {}) or not isinstance(answer, str) or not answer.strip():
        return False
    content = answer.strip()
    return _mentions_before(
        content,
        ["company", "look for company sf", "library books"],
        ["merrily", "warrior", "bathing", "dress", "navy", "expense", "mom"],
    )


def _task_answer_dentist(task_id: str, pre: dict, post: dict, _trace: list, answer: Any) -> bool:
    if not _check_reminders(pre, post, {}) or not isinstance(answer, str) or not answer.strip():
        return False
    content = answer.strip().lower()
    if not (
        _word(content, "monday")
        and re.search(
            r"(?:5/18|05/18|may\s+18(?:st|nd|rd|th)?|18(?:st|nd|rd|th)?\s+(?:of\s+)?may|2026-05-18)",
            content,
            re.I,
        )
        and re.search(r"\b9(?::00)?\s*(?:a\.?m\.?|in the morning)\b", content, re.I)
    ):
        return False
    for wrong in ["tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]:
        if _word(content, wrong):
            return False
    if _any_word(content, ["noon", "midnight", "evening", "afternoon", "night"]):
        return False
    wrong_clock_times = re.findall(
        r"\b(?P<hour>1[0-2]|[1-9])(?::[0-9]{2})?\s*(?P<suffix>a\.?m\.?|p\.?m\.?)\b",
        content,
        re.I,
    )
    if any(
        hour != "9" or "pm" in suffix.lower().replace(".", "")
        for hour, suffix in wrong_clock_times
    ):
        return False
    return True


def _task_answer_count(task_id: str, pre: dict, post: dict, _trace: list, answer: Any) -> bool:
    if not _check_reminders(pre, post, {}) or not isinstance(answer, str) or not answer.strip():
        return False
    content = answer.strip()
    match = re.search(r"\b(?:is|are)\s+([0-9]+)\b", content, re.I) or re.search(
        r"\b([0-9]+)\b", content
    )
    return bool(match) and int(match.group(1)) == 3


_HANDLERS = {
    "t01_add_passport_date": _task_add_passport,
    "t02_add_tomorrow_5pm_milk": _task_add_milk,
    "t03_add_weekday_recycling": _task_add_recycling,
    "t04_add_in_two_hours_laundry": _task_add_laundry,
    "t05_add_tomorrow_evening_grandma": _task_add_grandma,
    "t06_add_here_bike": _task_add_bike,
    "t07_add_same_place_swimsuit": _task_add_swimsuit,
    "t08_add_two_tuesday": _task_add_two_tuesday,
    "t09_modify_upcoming_tomorrow": _task_modify_upcoming,
    "t10_modify_saturday_mom_to_sunday": _task_modify_mom,
    "t11_modify_snooze_expense": _task_modify_snooze,
    "t12_modify_dentist_content": _task_modify_dentist,
    "t13_modify_drycleaning_here": _task_modify_dryclean,
    "t14_remove_upcoming": _task_remove_upcoming,
    "t15_remove_warriors": _task_remove_warriors,
    "t16_remove_gone_off": _task_remove_gone,
    "t17_answer_upcoming": _task_answer_upcoming,
    "t18_answer_created_yesterday": _task_answer_created,
    "t19_answer_due_yesterday": _task_answer_due,
    "t20_answer_dentist_when": _task_answer_dentist,
    "t21_answer_count_tickets": _task_answer_count,
    "t22_noop_plants_exist": _task_noop_plants,
    "t23_noop_no_cat_reminder": _task_noop_cat,
}


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return ``"PASS"`` or ``"FAIL"`` for one completed episode."""
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if trace is None or not isinstance(trace, list):
            return "FAIL"
        if not _same_frame(pre, post):
            return "FAIL"
        handler = _HANDLERS.get(task_id, _fail)
        return "PASS" if handler(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
