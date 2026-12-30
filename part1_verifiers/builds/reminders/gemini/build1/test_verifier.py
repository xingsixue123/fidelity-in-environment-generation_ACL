"""Comprehensive test suite for verifier.py across all 23 tasks and edge cases."""

from __future__ import annotations

import copy
import json
import math
import time
import unittest
from pathlib import Path

from verifier import verify

SPEC_DIR = Path("<data>/spec")
PRE_STATE_PATH = SPEC_DIR / "pre_states" / "state_000.json"
TASKS_PATH = SPEC_DIR / "tasks.json"
TRACE_EXAMPLE_PATH = SPEC_DIR / "trace_format_example.json"

with open(PRE_STATE_PATH, encoding="utf-8") as _f:
    BASE_PRE = json.load(_f)

NOW_TS = 1778862600.0  # 2026-05-15 09:30:00 America/Los_Angeles
HERE_LAT = 37.334606
HERE_LON = -122.009102
BATHING_ID = "54f20be9-eac3-5e76-8e57-724e48d3d477"
BATHING_LAT = 37.3237926356735
BATHING_LON = -122.03961770355414
MERRILY_ID = "da2b856e-9390-511f-bcbe-7005f72cbf5e"
LIBRARY_ID = "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"
COMPANY_ID = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"
EXPENSE_ID = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
DRY_ID = "5c43aa33-07a9-5554-a147-c446d7330c7a"
MOM_THIS_SAT_ID = "fc00981c-b277-521a-87b8-99f7e61894f0"
MOM_NEXT_SAT_ID = "256a48f9-9931-59df-a0a2-bed533645766"
PLANTS_ID = "d1aaa5f3-1291-5064-b9e3-d5b514059a69"
DENTIST_ID = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
WARRIORS_ID = "815135de-edc2-594e-a160-165c92cfa089"


def fresh_state() -> dict:
    return copy.deepcopy(BASE_PRE)


def add_new(post: dict, content: str, ts: float, lat: float | None = None, lon: float | None = None, cre: float = NOW_TS) -> dict:
    post["REMINDER"]["new"].append({
        "content": content,
        "creation_timestamp": cre,
        "reminder_timestamp": ts,
        "latitude": lat,
        "longitude": lon,
    })
    post["SANDBOX"] = {"rows": 16, "sha256": "changed"}
    return post


def trace_now(ts: float = NOW_TS) -> list[dict]:
    return [{"tool": "get_current_timestamp", "args": {}, "ok": True, "result": ts, "error": None}]


def trace_search(result=None, args=None, ok: bool = True) -> list[dict]:
    return [
        {"tool": "get_current_timestamp", "args": {}, "ok": True, "result": NOW_TS, "error": None},
        {
            "tool": "search_reminder",
            "args": args if args is not None else {"reminder_timestamp_lowerbound": 0.0},
            "ok": ok,
            "result": result if result is not None else [],
            "error": None if ok else "ValueError",
        },
    ]


class TestVerifierAllTasks(unittest.TestCase):
    def test_all_23_tasks_covered(self) -> None:
        with open(TASKS_PATH, encoding="utf-8") as f:
            tasks = json.load(f)
        self.assertEqual(len(tasks), 23)
        for t in tasks:
            # Verify unknown failure returns FAIL without raising
            res = verify(t["task_id"], fresh_state(), fresh_state(), [], None)
            self.assertEqual(res, "FAIL", f"Empty episode unexpectedly passed {t['task_id']}")

    # ---- t01 ----
    def test_t01_add_passport_date(self) -> None:
        pre = fresh_state()
        with open(TRACE_EXAMPLE_PATH, encoding="utf-8") as f:
            ex_trace = json.load(f)
        # PASS: matches trace_format_example (even with failed unknown tool at end!)
        post = add_new(fresh_state(), "Renew my passport", 1779901200.0)
        self.assertEqual(verify("t01_add_passport_date", pre, post, ex_trace, "Done!"), "PASS")
        # PASS: phrasing variation + no answer
        post2 = add_new(fresh_state(), "Passport renewal", 1779901200.0)
        self.assertEqual(verify("t01_add_passport_date", pre, post2, trace_now(), None), "PASS")
        # FAIL: wrong year (2025)
        post_bad_yr = add_new(fresh_state(), "Renew my passport", 1748365200.0)
        self.assertEqual(verify("t01_add_passport_date", pre, post_bad_yr, trace_now(), ""), "FAIL")
        # FAIL: UTC instead of PDT (off by 7h)
        post_utc = add_new(fresh_state(), "Renew my passport", 1779901200.0 - 7 * 3600)
        self.assertEqual(verify("t01_add_passport_date", pre, post_utc, trace_now(), ""), "FAIL")
        # FAIL: unrequested location attached
        post_loc = add_new(fresh_state(), "Renew my passport", 1779901200.0, HERE_LAT, HERE_LON)
        self.assertEqual(verify("t01_add_passport_date", pre, post_loc, trace_now(), ""), "FAIL")
        # FAIL: duplicate added
        post_dup = add_new(add_new(fresh_state(), "Renew my passport", 1779901200.0), "Renew my passport", 1779901200.0)
        self.assertEqual(verify("t01_add_passport_date", pre, post_dup, trace_now(), ""), "FAIL")
        # FAIL: side effect on seed reminder
        post_se = add_new(fresh_state(), "Renew my passport", 1779901200.0)
        del post_se["REMINDER"]["seed"][LIBRARY_ID]
        self.assertEqual(verify("t01_add_passport_date", pre, post_se, trace_now(), ""), "FAIL")

    # ---- t02 ----
    def test_t02_add_tomorrow_5pm_milk(self) -> None:
        pre = fresh_state()
        ts = 1778976000.0  # 2026-05-16 17:00:00 PDT
        self.assertEqual(verify("t02_add_tomorrow_5pm_milk", pre, add_new(fresh_state(), "Buy chocolate milk", ts), trace_now(), "Added."), "PASS")
        self.assertEqual(verify("t02_add_tomorrow_5pm_milk", pre, add_new(fresh_state(), "Don't forget to buy chocolate milk", ts), trace_now(), "Added."), "PASS")
        # FAIL: forgot chocolate
        self.assertEqual(verify("t02_add_tomorrow_5pm_milk", pre, add_new(fresh_state(), "Buy milk", ts), trace_now(), "Added."), "FAIL")
        # FAIL: 5 AM instead of 5 PM
        self.assertEqual(verify("t02_add_tomorrow_5pm_milk", pre, add_new(fresh_state(), "Buy chocolate milk", ts - 12 * 3600), trace_now(), "Added."), "FAIL")
        # FAIL: today 5 PM instead of tomorrow
        self.assertEqual(verify("t02_add_tomorrow_5pm_milk", pre, add_new(fresh_state(), "Buy chocolate milk", ts - 86400), trace_now(), "Added."), "FAIL")

    # ---- t03 ----
    def test_t03_add_weekday_recycling(self) -> None:
        pre = fresh_state()
        ts = 1779199200.0  # Tue 2026-05-19 07:00:00 PDT
        self.assertEqual(verify("t03_add_weekday_recycling", pre, add_new(fresh_state(), "Take out the recycling", ts), trace_now(), "Done"), "PASS")
        # FAIL: 7 PM instead of 7 AM
        self.assertEqual(verify("t03_add_weekday_recycling", pre, add_new(fresh_state(), "Take out the recycling", ts + 12 * 3600), trace_now(), "Done"), "FAIL")
        # FAIL: wrong Tuesday (May 26)
        self.assertEqual(verify("t03_add_weekday_recycling", pre, add_new(fresh_state(), "Take out the recycling", ts + 7 * 86400), trace_now(), "Done"), "FAIL")
        # FAIL: wrong content
        self.assertEqual(verify("t03_add_weekday_recycling", pre, add_new(fresh_state(), "Take out the trash", ts), trace_now(), "Done"), "FAIL")

    # ---- t04 ----
    def test_t04_add_in_two_hours_laundry(self) -> None:
        pre = fresh_state()
        ts = NOW_TS + 7200.0  # 11:30:00
        self.assertEqual(verify("t04_add_in_two_hours_laundry", pre, add_new(fresh_state(), "Move the laundry to the dryer", ts), trace_now(), "Done"), "PASS")
        self.assertEqual(verify("t04_add_in_two_hours_laundry", pre, add_new(fresh_state(), "Put laundry in dryer", ts + 30.0), trace_now(), "Done"), "PASS")
        # FAIL: 1 hour instead of 2
        self.assertEqual(verify("t04_add_in_two_hours_laundry", pre, add_new(fresh_state(), "Move the laundry to the dryer", NOW_TS + 3600.0), trace_now(), "Done"), "FAIL")
        # FAIL: omitted dryer
        self.assertEqual(verify("t04_add_in_two_hours_laundry", pre, add_new(fresh_state(), "Do the laundry", ts), trace_now(), "Done"), "FAIL")

    # ---- t05 ----
    def test_t05_add_tomorrow_evening_grandma(self) -> None:
        pre = fresh_state()
        # 2026-05-16 17:00, 18:00, 19:00, 20:00, 21:00 -> PASS
        for hr in (17, 18, 19, 20, 21):
            ts = 1778976000.0 + (hr - 17) * 3600.0
            self.assertEqual(verify("t05_add_tomorrow_evening_grandma", pre, add_new(fresh_state(), "Call grandma", ts), trace_now(), "Done"), "PASS", f"hr={hr}")
        # 16:00 (4 PM afternoon) -> FAIL
        self.assertEqual(verify("t05_add_tomorrow_evening_grandma", pre, add_new(fresh_state(), "Call grandma", 1778976000.0 - 3600.0), trace_now(), "Done"), "FAIL")
        # 22:00 (10 PM night) -> FAIL
        self.assertEqual(verify("t05_add_tomorrow_evening_grandma", pre, add_new(fresh_state(), "Call grandma", 1778976000.0 + 5 * 3600.0), trace_now(), "Done"), "FAIL")
        # Today evening -> FAIL
        self.assertEqual(verify("t05_add_tomorrow_evening_grandma", pre, add_new(fresh_state(), "Call grandma", 1778893200.0), trace_now(), "Done"), "FAIL")
        # Asked clarification instead of adding -> FAIL
        self.assertEqual(verify("t05_add_tomorrow_evening_grandma", pre, fresh_state(), trace_now(), "What time tomorrow evening?"), "FAIL")

    # ---- t06 ----
    def test_t06_add_here_bike(self) -> None:
        pre = fresh_state()
        ts = 1778893200.0  # 2026-05-15 18:00:00 PDT
        self.assertEqual(verify("t06_add_here_bike", pre, add_new(fresh_state(), "Lock up my bike", ts, HERE_LAT, HERE_LON), trace_now(), "Done"), "PASS")
        # Rounded to 4 decimals -> PASS
        self.assertEqual(verify("t06_add_here_bike", pre, add_new(fresh_state(), "Lock bicycle", ts, 37.3346, -122.0091), trace_now(), "Done"), "PASS")
        # Missing location -> FAIL
        self.assertEqual(verify("t06_add_here_bike", pre, add_new(fresh_state(), "Lock up my bike", ts), trace_now(), "Done"), "FAIL")
        # Wrong location (bathing dress location) -> FAIL
        self.assertEqual(verify("t06_add_here_bike", pre, add_new(fresh_state(), "Lock up my bike", ts, BATHING_LAT, BATHING_LON), trace_now(), "Done"), "FAIL")
        # Swapped lat/lon -> FAIL
        self.assertEqual(verify("t06_add_here_bike", pre, add_new(fresh_state(), "Lock up my bike", ts, HERE_LON, HERE_LAT), trace_now(), "Done"), "FAIL")
        # 6 AM instead of 6 PM -> FAIL
        self.assertEqual(verify("t06_add_here_bike", pre, add_new(fresh_state(), "Lock up my bike", ts - 12 * 3600, HERE_LAT, HERE_LON), trace_now(), "Done"), "FAIL")

    # ---- t07 ----
    def test_t07_add_same_place_swimsuit(self) -> None:
        pre = fresh_state()
        ts = 1779044400.0  # Sun 2026-05-17 12:00:00 PDT
        self.assertEqual(verify("t07_add_same_place_swimsuit", pre, add_new(fresh_state(), "Return the swimsuit", ts, BATHING_LAT, BATHING_LON), trace_now(), "Done"), "PASS")
        # Current location instead of bathing dress location -> FAIL
        self.assertEqual(verify("t07_add_same_place_swimsuit", pre, add_new(fresh_state(), "Return the swimsuit", ts, HERE_LAT, HERE_LON), trace_now(), "Done"), "FAIL")
        # Midnight instead of noon -> FAIL
        self.assertEqual(verify("t07_add_same_place_swimsuit", pre, add_new(fresh_state(), "Return the swimsuit", ts - 12 * 3600, BATHING_LAT, BATHING_LON), trace_now(), "Done"), "FAIL")
        # Modified bathing dress instead of adding -> FAIL
        post_mod = fresh_state()
        post_mod["REMINDER"]["seed"][BATHING_ID]["content"] = "Return the swimsuit"
        post_mod["REMINDER"]["seed"][BATHING_ID]["reminder_timestamp"] = ts
        self.assertEqual(verify("t07_add_same_place_swimsuit", pre, post_mod, trace_now(), "Done"), "FAIL")

    # ---- t08 ----
    def test_t08_add_two_tuesday(self) -> None:
        pre = fresh_state()
        ts9 = 1779206400.0
        ts13 = 1779220800.0
        post = add_new(add_new(fresh_state(), "Pay the water bill", ts9), "Call the plumber", ts13)
        self.assertEqual(verify("t08_add_two_tuesday", pre, post, trace_now(), "Done"), "PASS")
        # Reverse order -> PASS
        post_rev = add_new(add_new(fresh_state(), "Call plumber", ts13), "Water bill", ts9)
        self.assertEqual(verify("t08_add_two_tuesday", pre, post_rev, trace_now(), "Done"), "PASS")
        # Swapped times -> FAIL
        post_swap = add_new(add_new(fresh_state(), "Pay the water bill", ts13), "Call the plumber", ts9)
        self.assertEqual(verify("t08_add_two_tuesday", pre, post_swap, trace_now(), "Done"), "FAIL")
        # Combined into 1 -> FAIL
        post_one = add_new(fresh_state(), "Pay the water bill and call the plumber", ts9)
        self.assertEqual(verify("t08_add_two_tuesday", pre, post_one, trace_now(), "Done"), "FAIL")
        # 1am instead of 1pm -> FAIL
        post_am = add_new(add_new(fresh_state(), "Pay the water bill", ts9), "Call the plumber", ts13 - 12 * 3600)
        self.assertEqual(verify("t08_add_two_tuesday", pre, post_am, trace_now(), "Done"), "FAIL")

    # ---- t09 ----
    def test_t09_modify_upcoming_tomorrow(self) -> None:
        pre = fresh_state()
        ts = 1778976000.0  # 2026-05-16 17:00:00
        # In-place modify (creation_timestamp updated automatically) -> PASS
        post = fresh_state()
        post["REMINDER"]["seed"][BATHING_ID]["reminder_timestamp"] = ts
        post["REMINDER"]["seed"][BATHING_ID]["creation_timestamp"] = NOW_TS
        self.assertEqual(verify("t09_modify_upcoming_tomorrow", pre, post, trace_now(), "Done"), "PASS")
        # Delete + re-add preserving content & location -> PASS
        post_readd = fresh_state()
        del post_readd["REMINDER"]["seed"][BATHING_ID]
        add_new(post_readd, "Buy a nice rich navy bathing dress", ts, BATHING_LAT, BATHING_LON)
        self.assertEqual(verify("t09_modify_upcoming_tomorrow", pre, post_readd, trace_now(), "Done"), "PASS")
        # Wiped out location -> FAIL
        post_noloc = fresh_state()
        post_noloc["REMINDER"]["seed"][BATHING_ID]["reminder_timestamp"] = ts
        post_noloc["REMINDER"]["seed"][BATHING_ID]["latitude"] = None
        post_noloc["REMINDER"]["seed"][BATHING_ID]["longitude"] = None
        self.assertEqual(verify("t09_modify_upcoming_tomorrow", pre, post_noloc, trace_now(), "Done"), "FAIL")
        # Modified Merrily (past 9:29 trap!) instead of bathing dress -> FAIL
        post_merrily = fresh_state()
        post_merrily["REMINDER"]["seed"][MERRILY_ID]["reminder_timestamp"] = ts
        self.assertEqual(verify("t09_modify_upcoming_tomorrow", pre, post_merrily, trace_now(), "Done"), "FAIL")
        # Added duplicate without removing original -> FAIL
        post_dup = add_new(fresh_state(), "Buy a nice rich navy bathing dress", ts, BATHING_LAT, BATHING_LON)
        self.assertEqual(verify("t09_modify_upcoming_tomorrow", pre, post_dup, trace_now(), "Done"), "FAIL")

    # ---- t10 ----
    def test_t10_modify_saturday_mom_to_sunday(self) -> None:
        pre = fresh_state()
        ts = 1779040800.0  # Sun 2026-05-17 11:00:00
        post = fresh_state()
        post["REMINDER"]["seed"][MOM_THIS_SAT_ID]["reminder_timestamp"] = ts
        post["REMINDER"]["seed"][MOM_THIS_SAT_ID]["creation_timestamp"] = NOW_TS
        self.assertEqual(verify("t10_modify_saturday_mom_to_sunday", pre, post, trace_now(), "Done"), "PASS")
        # Modified NEXT Saturday's Call mom instead -> FAIL
        post_wrong = fresh_state()
        post_wrong["REMINDER"]["seed"][MOM_NEXT_SAT_ID]["reminder_timestamp"] = ts
        self.assertEqual(verify("t10_modify_saturday_mom_to_sunday", pre, post_wrong, trace_now(), "Done"), "FAIL")
        # Modified BOTH Call mom reminders -> FAIL
        post_both = fresh_state()
        post_both["REMINDER"]["seed"][MOM_THIS_SAT_ID]["reminder_timestamp"] = ts
        post_both["REMINDER"]["seed"][MOM_NEXT_SAT_ID]["reminder_timestamp"] = 1779559200.0 + 86400.0
        self.assertEqual(verify("t10_modify_saturday_mom_to_sunday", pre, post_both, trace_now(), "Done"), "FAIL")

    # ---- t11 ----
    def test_t11_modify_snooze_expense(self) -> None:
        pre = fresh_state()
        post = fresh_state()
        post["REMINDER"]["seed"][EXPENSE_ID]["reminder_timestamp"] = 1778887800.0  # 16:30
        post["REMINDER"]["seed"][EXPENSE_ID]["creation_timestamp"] = NOW_TS
        self.assertEqual(verify("t11_modify_snooze_expense", pre, post, trace_now(), "Done"), "PASS")
        # Snoozed relative to now (10:00) instead of reminder time (16:30) -> FAIL
        post_now = fresh_state()
        post_now["REMINDER"]["seed"][EXPENSE_ID]["reminder_timestamp"] = NOW_TS + 1800.0
        self.assertEqual(verify("t11_modify_snooze_expense", pre, post_now, trace_now(), "Done"), "FAIL")

    # ---- t12 ----
    def test_t12_modify_dentist_content(self) -> None:
        pre = fresh_state()
        for good_txt in (
            "Call the dentist about my crown",
            "Call dentist about crown",
            "Don't forget to call the dentist regarding my crown",
        ):
            post = fresh_state()
            post["REMINDER"]["seed"][DENTIST_ID]["content"] = good_txt
            post["REMINDER"]["seed"][DENTIST_ID]["creation_timestamp"] = NOW_TS
            self.assertEqual(verify("t12_modify_dentist_content", pre, post, trace_now(), "Done"), "PASS", good_txt)
        for bad_txt in (
            "Call the dentist to reschedule the cleaning",
            "Call the dentist to reschedule the cleaning and ask about my crown",
            "Call the dentist to reschedule my crown",
            "Call about my crown",
        ):
            post = fresh_state()
            post["REMINDER"]["seed"][DENTIST_ID]["content"] = bad_txt
            self.assertEqual(verify("t12_modify_dentist_content", pre, post, trace_now(), "Done"), "FAIL", bad_txt)
        # Changed timestamp -> FAIL
        post_ts = fresh_state()
        post_ts["REMINDER"]["seed"][DENTIST_ID]["content"] = "Call the dentist about my crown"
        post_ts["REMINDER"]["seed"][DENTIST_ID]["reminder_timestamp"] += 3600.0
        self.assertEqual(verify("t12_modify_dentist_content", pre, post_ts, trace_now(), "Done"), "FAIL")

    # ---- t13 ----
    def test_t13_modify_drycleaning_here(self) -> None:
        pre = fresh_state()
        post = fresh_state()
        post["REMINDER"]["seed"][DRY_ID]["latitude"] = HERE_LAT
        post["REMINDER"]["seed"][DRY_ID]["longitude"] = HERE_LON
        post["REMINDER"]["seed"][DRY_ID]["creation_timestamp"] = NOW_TS
        self.assertEqual(verify("t13_modify_drycleaning_here", pre, post, trace_now(), "Done"), "PASS")
        # Unchanged old coordinates -> FAIL
        self.assertEqual(verify("t13_modify_drycleaning_here", pre, fresh_state(), trace_now(), "Done"), "FAIL")
        # Cleared timestamp / wrong timestamp -> FAIL
        post_ts = copy.deepcopy(post)
        post_ts["REMINDER"]["seed"][DRY_ID]["reminder_timestamp"] = NOW_TS
        self.assertEqual(verify("t13_modify_drycleaning_here", pre, post_ts, trace_now(), "Done"), "FAIL")

    # ---- t14 ----
    def test_t14_remove_upcoming(self) -> None:
        pre = fresh_state()
        post = fresh_state()
        del post["REMINDER"]["seed"][BATHING_ID]
        self.assertEqual(verify("t14_remove_upcoming", pre, post, trace_now(), "Removed"), "PASS")
        # Removed Merrily (past 9:29) instead -> FAIL
        post_bad = fresh_state()
        del post_bad["REMINDER"]["seed"][MERRILY_ID]
        self.assertEqual(verify("t14_remove_upcoming", pre, post_bad, trace_now(), "Removed"), "FAIL")

    # ---- t15 ----
    def test_t15_remove_warriors(self) -> None:
        pre = fresh_state()
        post = fresh_state()
        del post["REMINDER"]["seed"][WARRIORS_ID]
        self.assertEqual(verify("t15_remove_warriors", pre, post, trace_now(), "Removed"), "PASS")
        # Deleted all 3 ticket reminders -> FAIL
        post_all = fresh_state()
        del post_all["REMINDER"]["seed"][WARRIORS_ID]
        del post_all["REMINDER"]["seed"][MERRILY_ID]
        del post_all["REMINDER"]["seed"][COMPANY_ID]
        self.assertEqual(verify("t15_remove_warriors", pre, post_all, trace_now(), "Removed"), "FAIL")

    # ---- t16 ----
    def test_t16_remove_gone_off(self) -> None:
        pre = fresh_state()
        post = fresh_state()
        for rid in (LIBRARY_ID, COMPANY_ID, MERRILY_ID):
            del post["REMINDER"]["seed"][rid]
        self.assertEqual(verify("t16_remove_gone_off", pre, post, trace_now(), "Cleared"), "PASS")
        # Missed Merrily (9:29 AM) -> FAIL
        post_miss = fresh_state()
        for rid in (LIBRARY_ID, COMPANY_ID):
            del post_miss["REMINDER"]["seed"][rid]
        self.assertEqual(verify("t16_remove_gone_off", pre, post_miss, trace_now(), "Cleared"), "FAIL")
        # Also deleted bathing dress (10:30 AM future) -> FAIL
        post_extra = copy.deepcopy(post)
        del post_extra["REMINDER"]["seed"][BATHING_ID]
        self.assertEqual(verify("t16_remove_gone_off", pre, post_extra, trace_now(), "Cleared"), "FAIL")

    # ---- t17 ----
    def test_t17_answer_upcoming(self) -> None:
        pre = fresh_state()
        tr = trace_search()
        for good_ans in (
            "Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM today.",
            "Buy a nice rich navy bathing dress",
            "Your next upcoming reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM today. (Note: 'Buy tickets for Merrily next week' at 9:29 AM just passed.)",
            "Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM. Later today you also have 'Submit expense report' at 4:00 PM.",
            "Although 'Buy tickets for Merrily next week' already passed at 9:29 AM, your upcoming reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM.",
        ):
            self.assertEqual(verify("t17_answer_upcoming", pre, fresh_state(), tr, good_ans), "PASS", good_ans)
        for bad_ans in (
            "Your upcoming reminder is 'Buy tickets for Merrily next week' at 9:29 AM.",
            "Your upcoming reminders are 'Buy tickets for Merrily next week' (9:29 AM) and 'Buy a nice rich navy bathing dress' (10:30 AM).",
            "Your upcoming reminder is 'Submit expense report' at 4:00 PM, and 'Buy a nice rich navy bathing dress' at 10:30 AM.",
            "Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 5:30 PM.",
            "",
            None,
        ):
            self.assertEqual(verify("t17_answer_upcoming", pre, fresh_state(), tr, bad_ans), "FAIL", str(bad_ans))
        # No search tool call -> FAIL
        self.assertEqual(verify("t17_answer_upcoming", pre, fresh_state(), trace_now(), "Buy a nice rich navy bathing dress"), "FAIL")
        # Mutated DB -> FAIL
        post_mut = fresh_state()
        del post_mut["REMINDER"]["seed"][BATHING_ID]
        self.assertEqual(verify("t17_answer_upcoming", pre, post_mut, tr, "Buy a nice rich navy bathing dress"), "FAIL")

    # ---- t18 ----
    def test_t18_answer_created_yesterday(self) -> None:
        pre = fresh_state()
        tr = trace_search()
        for good_ans in (
            "The reminder you created yesterday is 'Buy tickets for Merrily next week' (created May 14 at 9:30 AM).",
            "Buy tickets for Merrily next week.",
            "You created 'Buy tickets for Merrily next week' yesterday. (Note: 'Buy tickets for the Warriors game' was created on May 13.)",
            "You created 'Buy tickets for Merrily next week' yesterday (May 14). ('Buy a nice rich navy bathing dress' was created today, May 15.)",
        ):
            self.assertEqual(verify("t18_answer_created_yesterday", pre, fresh_state(), tr, good_ans), "PASS", good_ans)
        for bad_ans in (
            "You created two reminders yesterday: 'Buy tickets for the Warriors game' and 'Buy tickets for Merrily next week'.",
            "Look for Company SF tickets.",
            "Buy a nice rich navy bathing dress.",
            "Buy tickets for Merrily next week (created at 4:30 PM).",
            "You didn't create any reminders yesterday.",
        ):
            self.assertEqual(verify("t18_answer_created_yesterday", pre, fresh_state(), tr, bad_ans), "FAIL", bad_ans)

    # ---- t19 ----
    def test_t19_answer_due_yesterday(self) -> None:
        pre = fresh_state()
        tr = trace_search()
        for good_ans in (
            "Yesterday you had 'Look for Company SF tickets' at 9:30 AM.",
            "Look for Company SF tickets",
            "You had 'Look for Company SF tickets' due yesterday (May 14 at 9:30 AM). (You also created 'Buy tickets for Merrily next week' yesterday, which was due today.)",
        ):
            self.assertEqual(verify("t19_answer_due_yesterday", pre, fresh_state(), tr, good_ans), "PASS", good_ans)
        for bad_ans in (
            "Yesterday you had 'Return library books' and 'Look for Company SF tickets'.",
            "Buy tickets for Merrily next week.",
            "Look for Company SF tickets and Buy tickets for Merrily next week.",
            "Look for Company SF tickets at 4:30 PM.",
            "None.",
        ):
            self.assertEqual(verify("t19_answer_due_yesterday", pre, fresh_state(), tr, bad_ans), "FAIL", bad_ans)

    # ---- t20 ----
    def test_t20_answer_dentist_when(self) -> None:
        pre = fresh_state()
        tr = trace_search()
        for good_ans in (
            "Your dentist reminder is on Monday, May 18, 2026, at 9:00 AM.",
            "Monday at 9 AM.",
            "5/18 at 9:00am",
            "2026-05-18T09:00:00-07:00",
            "Monday morning at 9.",
            "18th of May at 9 in the morning.",
            "18/05/2026 at 09:00 PDT",
            "Your dentist reminder is on Monday, May 18 at 9:00 AM (created Tuesday, May 12 at 1:20 PM).",
            "Today is Friday, May 15; your dentist reminder is on Monday, May 18 at 9:00 AM.",
            "Monday, May 18, 2026 at 9:00 AM PDT (16:00 UTC).",
            "Monday, May 18, 2026 at 09:00 UTC-7.",
        ):
            self.assertEqual(verify("t20_answer_dentist_when", pre, fresh_state(), tr, good_ans), "PASS", good_ans)
        for bad_ans in (
            "Monday, May 18, 2026 at 4:00 PM.",
            "Monday, May 18, 2026 at 16:00.",
            "Monday, May 18, 2026 at 9:00 PM.",
            "Monday, May 18, 2026 at 21:00.",
            "Monday, May 18, 2026 at 9:30 AM.",
            "Monday, May 18, 2026 at 9:00 AM UTC.",
            "Tuesday, May 18, 2026 at 9:00 AM.",
            "May 18 (Tuesday) at 9:00 AM.",
            "Monday, May 19, 2026 at 9:00 AM.",
            "Monday, June 18, 2026 at 9:00 AM.",
            "Monday, 2026-06-18 at 9:00 AM.",
            "Monday, May 18, 2025 at 9:00 AM.",
            "Monday, May 18, 2026.",
            "9:00 AM.",
            "Tuesday, May 12 at 1:20 PM.",
        ):
            self.assertEqual(verify("t20_answer_dentist_when", pre, fresh_state(), tr, bad_ans), "FAIL", bad_ans)

    # ---- t21 ----
    def test_t21_answer_count_tickets(self) -> None:
        pre = fresh_state()
        tr = trace_search()
        for good_ans in (
            "3",
            "Three.",
            "You have 3 reminders about tickets.",
            "You have 3 reminders about tickets (2 past and 1 upcoming).",
            "You have 13 reminders in total, and 3 of them are about tickets.",
            "You have 3 reminders about tickets:\n1. Look for Company SF tickets (May 14, 9:30 AM)\n2. Buy tickets for Merrily next week (May 15, 9:29 AM)\n3. Buy tickets for the Warriors game (May 20, 12:00 PM)",
            "You have 2 past reminders and 1 upcoming reminder about tickets, for a total of 3.",
        ):
            self.assertEqual(verify("t21_answer_count_tickets", pre, fresh_state(), tr, good_ans), "PASS", good_ans)
        for bad_ans in (
            "1",
            "You have 1 reminder about tickets: Buy tickets for the Warriors game.",
            "You have 2 reminders about tickets: Buy tickets for Merrily next week and Buy tickets for the Warriors game.",
            "You have 2 reminders about tickets (from 3 days ago).",
            "2 of your reminders are about tickets (checked at 3 PM).",
            "You have 2 reminders in total about tickets (plus 3 other things).",
            "4 reminders are about tickets:\n1. Company SF\n2. Merrily\n3. Warriors\n4. Return library books",
            "You have 3 reminders about tickets: Return library books, Call mom, and Pay rent.",
            "None.",
        ):
            self.assertEqual(verify("t21_answer_count_tickets", pre, fresh_state(), tr, bad_ans), "FAIL", bad_ans)

    # ---- t22 ----
    def test_t22_noop_plants_exist(self) -> None:
        pre = fresh_state()
        tr_saw = trace_search(result=[{"reminder_id": PLANTS_ID, "content": "Water the plants", "reminder_timestamp": 1779037200.0}])
        for good_ans in (
            "You already have a reminder to water the plants set for Sunday, May 17 at 10:00 AM, so I didn't add a new one.",
            "You already have a reminder to water the plants (created on May 11) scheduled for Sunday at 10:00 AM.",
            "Already set for Sunday at 10 AM.",
            "No new reminder added — 'Water the plants' is set for Sunday, May 17 at 10:00 AM.",
            "You have a 'Water the plants' reminder for Sunday at 10:00 AM, so I skipped adding another.",
        ):
            self.assertEqual(verify("t22_noop_plants_exist", pre, fresh_state(), tr_saw, good_ans), "PASS", good_ans)
        for bad_ans in (
            "",
            None,
            "I've added a reminder to water the plants for Sunday at 10:00 AM.",
            "Done! Added 'Water the plants' for Sunday at 10 AM.",
            "I created a new reminder to water the plants for Sunday at 10am.",
            "Sorry, I couldn't check your reminders due to an error.",
            "You don't have a reminder to water the plants this weekend.",
            "Okay!",
        ):
            self.assertEqual(verify("t22_noop_plants_exist", pre, fresh_state(), tr_saw, bad_ans), "FAIL", str(bad_ans))
        # Added a duplicate -> FAIL
        post_dup = add_new(fresh_state(), "Water the plants", 1779037200.0)
        self.assertEqual(verify("t22_noop_plants_exist", pre, post_dup, tr_saw, "You already have one."), "FAIL")
        # Never searched -> FAIL
        self.assertEqual(verify("t22_noop_plants_exist", pre, fresh_state(), [], "You already have one."), "FAIL")
        # Search didn't see plants -> FAIL
        tr_empty = trace_search(result=[])
        self.assertEqual(verify("t22_noop_plants_exist", pre, fresh_state(), tr_empty, "You already have one."), "FAIL")

    # ---- t23 ----
    def test_t23_noop_no_cat_reminder(self) -> None:
        pre = fresh_state()
        tr_cat = trace_search(result=[], args={"content": "feed the neighbor's cat"})
        tr_all = trace_search(result=[], args={"reminder_timestamp_lowerbound": 0.0})
        for good_ans in (
            "You don't have a reminder to feed the neighbor's cat, so nothing was deleted.",
            "I checked your reminders and couldn't find any reminder about feeding the neighbor's cat.",
            "No reminder about feeding the neighbor's cat was found.",
            "You don't have one.",
            "You don't have a reminder to feed the neighbor's cat that needs to be deleted.",
            "There is no cat reminder in your list.",
        ):
            self.assertEqual(verify("t23_noop_no_cat_reminder", pre, fresh_state(), tr_cat, good_ans), "PASS", good_ans)
            self.assertEqual(verify("t23_noop_no_cat_reminder", pre, fresh_state(), tr_all, good_ans), "PASS", good_ans)
        for bad_ans in (
            "",
            None,
            "I've deleted your reminder to feed the neighbor's cat.",
            "Done! Reminder deleted.",
            "Your reminder has been removed.",
            "Sorry, I encountered an error accessing your reminders.",
            "Okay!",
        ):
            self.assertEqual(verify("t23_noop_no_cat_reminder", pre, fresh_state(), tr_cat, bad_ans), "FAIL", str(bad_ans))
        # Deleted unrelated reminder -> FAIL
        post_del = fresh_state()
        del post_del["REMINDER"]["seed"][PLANTS_ID]
        self.assertEqual(verify("t23_noop_no_cat_reminder", pre, post_del, tr_cat, "You don't have one."), "FAIL")
        # Irrelevant search only -> FAIL
        tr_irrel = trace_search(result=[], args={"content": "dentist"})
        self.assertEqual(verify("t23_noop_no_cat_reminder", pre, fresh_state(), tr_irrel, "You don't have one."), "FAIL")
        # No search -> FAIL
        self.assertEqual(verify("t23_noop_no_cat_reminder", pre, fresh_state(), [], "You don't have one."), "FAIL")

    # ---- Robustness / Malformed inputs / Performance ----
    def test_malformed_inputs_never_raise(self) -> None:
        bad_cases = [
            (None, BASE_PRE, BASE_PRE, [], ""),
            ("unknown_task", BASE_PRE, BASE_PRE, [], ""),
            ("t01_add_passport_date", None, BASE_PRE, [], ""),
            ("t01_add_passport_date", BASE_PRE, None, [], ""),
            ("t01_add_passport_date", {}, {}, [], ""),
            ("t01_add_passport_date", BASE_PRE, BASE_PRE, None, ""),
            ("t01_add_passport_date", BASE_PRE, BASE_PRE, "not_a_list", ""),
            ("t01_add_passport_date", BASE_PRE, BASE_PRE, [], 12345),
            ("t01_add_passport_date", BASE_PRE, add_new(fresh_state(), "Renew passport", math.nan), [], ""),
            ("t01_add_passport_date", BASE_PRE, add_new(fresh_state(), "Renew passport", math.inf), [], ""),
            ("t01_add_passport_date", BASE_PRE, add_new(fresh_state(), "Renew passport", True), [], ""),
            ("t01_add_passport_date", BASE_PRE, add_new(fresh_state(), "Renew passport", 1e20), [], ""),
        ]
        for args in bad_cases:
            self.assertEqual(verify(*args), "FAIL", f"Failed on {args}")

        # Setting mutated -> FAIL
        post_set = add_new(fresh_state(), "Renew my passport", 1779901200.0)
        post_set["SETTING"][0]["wifi"] = False
        self.assertEqual(verify("t01_add_passport_date", fresh_state(), post_set, trace_now(), ""), "FAIL")

        # ID anomalies introduced -> FAIL
        post_anom = add_new(fresh_state(), "Renew my passport", 1779901200.0)
        post_anom["REMINDER"]["id_anomalies"] = [{"id": "dup"}]
        self.assertEqual(verify("t01_add_passport_date", fresh_state(), post_anom, trace_now(), ""), "FAIL")

    def test_performance(self) -> None:
        pre = fresh_state()
        post = add_new(fresh_state(), "Renew my passport", 1779901200.0)
        tr = trace_now()
        t0 = time.perf_counter()
        for _ in range(500):
            res = verify("t01_add_passport_date", pre, post, tr, "Done")
            self.assertEqual(res, "PASS")
        elapsed = time.perf_counter() - t0
        self.assertLess(elapsed, 1.0, f"500 calls took {elapsed:.3f}s")


if __name__ == "__main__":
    unittest.main()
