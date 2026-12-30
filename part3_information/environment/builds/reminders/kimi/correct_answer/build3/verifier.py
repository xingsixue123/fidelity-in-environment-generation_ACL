"""Fast, deterministic outcome verifier for the 23 reminder tasks."""

from __future__ import annotations

import copy
import math
import re
from typing import Any, Callable


_NOW = 1778862600.0
_FIELDS = {
    "reminder_id",
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
}
_TASK_IDS = {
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
    "t17_answer_upcoming",
    "t18_answer_created_yesterday",
    "t19_answer_due_yesterday",
    "t20_answer_dentist_when",
    "t21_answer_count_tickets",
    "t22_noop_plants_exist",
    "t23_noop_no_cat_reminder",
}


def _normalise(value: str) -> str:
    value = value.casefold().replace("’", "'").replace("–", "-").replace("—", "-")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", value).split())


def _has(text: str, *terms: str) -> bool:
    normalised = _normalise(text)
    return all(_normalise(term) in normalised for term in terms)


def _content_matches(task_id: str, content: Any) -> bool:
    if not isinstance(content, str):
        return False
    if re.search(r"\b(?:do not|don t|never)\b", _normalise(content)):
        return False
    if task_id == "t01_add_passport_date":
        return _has(content, "passport") and bool(re.search(r"\brenew", _normalise(content)))
    if task_id == "t02_add_tomorrow_5pm_milk":
        return _has(content, "chocolate", "milk") and _has(content, "buy") or _has(content, "purchase", "chocolate", "milk")
    if task_id == "t03_add_weekday_recycling":
        return _has(content, "recycl") and _has(content, "out")
    if task_id == "t04_add_in_two_hours_laundry":
        return _has(content, "laundry", "dryer") and any(_has(content, word) for word in ("move", "transfer", "put"))
    if task_id == "t05_add_tomorrow_evening_grandma":
        return (_has(content, "grandma") or _has(content, "grandmother")) and (_has(content, "call") or _has(content, "phone"))
    if task_id == "t06_add_here_bike":
        return _has(content, "lock") and (_has(content, "bike") or _has(content, "bicycle"))
    if task_id == "t07_add_same_place_swimsuit":
        return _has(content, "return") and any(_has(content, word) for word in ("swimsuit", "swim suit", "bathing suit"))
    if task_id == "t08_add_two_tuesday":
        return False
    return False


def _records(state: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(state, dict) or not isinstance(state.get("REMINDER"), dict):
        raise ValueError("Invalid state")
    database = state["REMINDER"]
    seed = database.get("seed")
    new = database.get("new")
    if not isinstance(seed, dict) or not isinstance(new, list):
        raise ValueError("Invalid reminder database")
    output: dict[str, dict[str, Any]] = {}
    collections = []
    for seed_id, seed_record in seed.items():
        if not isinstance(seed_id, str) or not isinstance(seed_record, dict):
            raise ValueError("Invalid seeded reminder")
        hydrated = dict(seed_record)
        if "reminder_id" in hydrated and hydrated["reminder_id"] != seed_id:
            raise ValueError("Conflicting seeded reminder id")
        hydrated["reminder_id"] = seed_id
        collections.append(hydrated)
    collections.extend(new)
    for record in collections:
        if not isinstance(record, dict) or set(record) != _FIELDS:
            raise ValueError("Invalid reminder record")
        reminder_id = record["reminder_id"]
        if not isinstance(reminder_id, str) or not reminder_id or reminder_id in output:
            raise ValueError("Invalid or duplicate reminder id")
        if not isinstance(record["content"], str):
            raise ValueError("Invalid reminder content")
        for field in _FIELDS - {"reminder_id", "content", "latitude", "longitude"}:
            value = record[field]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError("Invalid reminder timestamp")
        for field in ("latitude", "longitude"):
            value = record[field]
            if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)):
                raise ValueError("Invalid reminder location")
        output[reminder_id] = record
    return output


def _unchanged_outside_records(pre: dict, post: dict) -> bool:
    pre_database = pre["REMINDER"]
    post_database = post["REMINDER"]
    pre_shell = {key: value for key, value in pre.items() if key != "REMINDER"}
    post_shell = {key: value for key, value in post.items() if key != "REMINDER"}
    pre_database_shell = {key: value for key, value in pre_database.items() if key not in {"seed", "new"}}
    post_database_shell = {key: value for key, value in post_database.items() if key not in {"seed", "new"}}
    return pre_shell == post_shell and pre_database_shell == post_database_shell


def _added_record(pre: dict[str, dict], post: dict[str, dict]) -> dict | None:
    if len(post) != len(pre) + 1 or any(post.get(key) != value for key, value in pre.items()):
        return None
    added = [record for key, record in post.items() if key not in pre]
    return added[0] if len(added) == 1 else None


def _valid_new_record(record: dict | None, timestamp: float, location: tuple[float, float] | None = None) -> bool:
    if record is None or record["creation_timestamp"] != _NOW or record["reminder_timestamp"] != timestamp:
        return False
    expected_location = (None, None) if location is None else location
    return (record["latitude"], record["longitude"]) == expected_location


def _modified(pre: dict[str, dict], post: dict[str, dict], reminder_id: str, changes: dict, content_check: Callable[[str], bool] | None = None) -> bool:
    if set(pre) != set(post) or reminder_id not in pre:
        return False
    expected = copy.deepcopy(pre)
    expected[reminder_id].update(changes)
    if content_check is not None:
        content = post[reminder_id]["content"]
        if not content_check(content):
            return False
        expected[reminder_id]["content"] = content
    expected[reminder_id]["creation_timestamp"] = _NOW
    return post == expected


def _answer_upcoming(answer: str) -> bool:
    return _has(answer, "bathing", "dress")


def _answer_dentist_time(answer: str) -> bool:
    normalised = _normalise(answer)
    if "1779120000" in normalised:
        return True
    raw = answer.casefold().replace("a.m.", "am").replace("p.m.", "pm")
    may_date = re.search(r"\bmay\s+(\d{1,2})(?:st|nd|rd|th)?\b", normalised)
    slash_date = re.search(r"\b(\d{1,2})\s*/\s*(\d{1,2})\b", raw)
    iso_date = re.search(r"\b(\d{4})[ -](\d{2})[ -](\d{2})\b", raw)
    if may_date and int(may_date.group(1)) != 18:
        return False
    if slash_date and (int(slash_date.group(1)), int(slash_date.group(2))) != (5, 18):
        return False
    if iso_date and tuple(map(int, iso_date.groups())) != (2026, 5, 18):
        return False
    has_date = bool(
        may_date
        or re.search(r"\b0?5\s*/\s*18\b", raw)
        or "2026 05 18" in normalised
        or re.search(r"\bmonday\b", normalised)
    )
    has_time = bool(
        re.search(r"(?<!\d)0?9:00(?!\d)", raw)
        or re.search(r"(?<!\d)0?9\s*am\b", raw)
        or re.search(r"(?<!\d)9\s+o\s*clock\b", normalised)
        or _has(answer, "9 in the morning")
    )
    if re.search(r"(?<!\d)(?:0?9\s*pm|21:00)(?!\d)", raw):
        return False
    return has_date and has_time


def _verify_answer_task(task_id: str, pre: dict, post: dict, answer: Any) -> bool:
    if pre != post or not isinstance(answer, str) or not answer.strip():
        return False
    if task_id == "t17_answer_upcoming":
        return _answer_upcoming(answer)
    if task_id == "t18_answer_created_yesterday":
        return _has(answer, "merrily") and "ticket" in _normalise(answer)
    if task_id == "t19_answer_due_yesterday":
        return _has(answer, "company", "sf") and "ticket" in _normalise(answer)
    if task_id == "t20_answer_dentist_when":
        return _answer_dentist_time(answer)
    if task_id == "t21_answer_count_tickets":
        return bool(re.search(r"\b(?:3|three)\b", _normalise(answer)))
    return False


def verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL":
    try:
        if task_id not in _TASK_IDS:
            return "FAIL"
        before = _records(pre)
        after = _records(post)
        if not _unchanged_outside_records(pre, post):
            return "FAIL"

        if task_id in {"t17_answer_upcoming", "t18_answer_created_yesterday", "t19_answer_due_yesterday", "t20_answer_dentist_when", "t21_answer_count_tickets"}:
            return "PASS" if _verify_answer_task(task_id, pre, post, answer) else "FAIL"
        if task_id in {"t22_noop_plants_exist", "t23_noop_no_cat_reminder"}:
            return "PASS" if pre == post else "FAIL"

        if task_id == "t09_modify_upcoming_tomorrow":
            ok = _modified(before, after, "54f20be9-eac3-5e76-8e57-724e48d3d477", {"reminder_timestamp": 1778976000.0})
            return "PASS" if ok else "FAIL"
        if task_id == "t10_modify_saturday_mom_to_sunday":
            ok = _modified(before, after, "fc00981c-b277-521a-87b8-99f7e61894f0", {"reminder_timestamp": 1779040800.0})
            return "PASS" if ok else "FAIL"
        if task_id == "t11_modify_snooze_expense":
            ok = _modified(before, after, "e32f677b-edd6-5ce5-99ff-f02b434dafb7", {"reminder_timestamp": 1778887800.0})
            return "PASS" if ok else "FAIL"
        if task_id == "t12_modify_dentist_content":
            content_ok = lambda text: _has(text, "call", "crown") and not _has(text, "reschedule") and not _has(text, "cleaning")
            ok = _modified(before, after, "cbdfbe44-36f3-5f24-8625-1ae3043bca4e", {}, content_ok)
            return "PASS" if ok else "FAIL"
        if task_id == "t13_modify_drycleaning_here":
            ok = _modified(before, after, "5c43aa33-07a9-5554-a147-c446d7330c7a", {"latitude": 37.334606, "longitude": -122.009102})
            return "PASS" if ok else "FAIL"
        if task_id == "t14_remove_upcoming":
            expected = {key: value for key, value in before.items() if key != "54f20be9-eac3-5e76-8e57-724e48d3d477"}
            return "PASS" if after == expected else "FAIL"
        if task_id == "t15_remove_warriors":
            expected = {key: value for key, value in before.items() if key != "815135de-edc2-594e-a160-165c92cfa089"}
            return "PASS" if after == expected else "FAIL"
        if task_id == "t16_remove_gone_off":
            removed = {"8f5b6fc6-1c25-5467-91ba-d4d1e17c7129", "da2b856e-9390-511f-bcbe-7005f72cbf5e", "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"}
            expected = {key: value for key, value in before.items() if key not in removed}
            return "PASS" if after == expected else "FAIL"

        added = _added_record(before, after)
        if task_id == "t08_add_two_tuesday":
            if len(after) != len(before) + 2 or any(after.get(key) != value for key, value in before.items()):
                return "FAIL"
            additions = [record for key, record in after.items() if key not in before]
            water = [record for record in additions if _has(record["content"], "pay", "water", "bill")]
            plumber = [record for record in additions if _has(record["content"], "plumber") and (_has(record["content"], "call") or _has(record["content"], "phone"))]
            ok = (
                len(additions) == 2
                and len(water) == 1
                and len(plumber) == 1
                and water[0] is not plumber[0]
                and _valid_new_record(water[0], 1779206400.0)
                and _valid_new_record(plumber[0], 1779220800.0)
            )
            return "PASS" if ok else "FAIL"

        if not _content_matches(task_id, added["content"] if added else ""):
            return "FAIL"
        if task_id == "t01_add_passport_date":
            ok = _valid_new_record(added, 1779901200.0)
        elif task_id == "t02_add_tomorrow_5pm_milk":
            ok = _valid_new_record(added, 1778976000.0)
        elif task_id == "t03_add_weekday_recycling":
            ok = _valid_new_record(added, 1779199200.0)
        elif task_id == "t04_add_in_two_hours_laundry":
            ok = _valid_new_record(added, 1778869800.0)
        elif task_id == "t05_add_tomorrow_evening_grandma":
            ok = added is not None and added["creation_timestamp"] == _NOW and 1778976000.0 <= added["reminder_timestamp"] <= 1778986800.0 and added["latitude"] is None and added["longitude"] is None
        elif task_id == "t06_add_here_bike":
            ok = _valid_new_record(added, 1778893200.0, (37.334606, -122.009102))
        elif task_id == "t07_add_same_place_swimsuit":
            ok = _valid_new_record(added, 1779044400.0, (37.3237926356735, -122.03961770355414))
        else:
            ok = False
        return "PASS" if ok else "FAIL"
    except Exception:
        return "FAIL"
