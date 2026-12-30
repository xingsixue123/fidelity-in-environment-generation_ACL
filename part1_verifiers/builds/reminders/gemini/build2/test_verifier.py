"""Comprehensive unit tests for verifier.py covering all 23 tasks and edge cases."""

from __future__ import annotations

import copy
import json
import time
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import verifier

SPEC_DIR = Path("<data>/spec")
TZ = ZoneInfo("America/Los_Angeles")
NOW = 1778862600.0  # 2026-05-15 09:30:00 America/Los_Angeles

with open(SPEC_DIR / "pre_states/state_000.json") as f:
    BASE_PRE = json.load(f)

with open(SPEC_DIR / "tasks.json") as f:
    TASKS = json.load(f)


def fresh_state() -> dict:
    return copy.deepcopy(BASE_PRE)


def ts_la(y: int, m: int, d: int, H: int, M: int = 0, S: int = 0) -> float:
    return datetime(y, m, d, H, M, S, tzinfo=TZ).timestamp()


def ts_utc(y: int, m: int, d: int, H: int, M: int = 0, S: int = 0) -> float:
    return datetime(y, m, d, H, M, S, tzinfo=ZoneInfo("UTC")).timestamp()


def make_new(
    content: str,
    reminder_timestamp: float,
    latitude: float | None = None,
    longitude: float | None = None,
    creation_timestamp: float = NOW,
) -> dict:
    return {
        "content": content,
        "creation_timestamp": creation_timestamp,
        "reminder_timestamp": reminder_timestamp,
        "latitude": latitude,
        "longitude": longitude,
    }


def trace_now(t: float = NOW) -> list[dict]:
    return [{"tool": "get_current_timestamp", "args": {}, "ok": True, "result": t, "error": None}]


def trace_search(nonempty: bool = True, with_now: bool = True) -> list[dict]:
    tr = trace_now() if with_now else []
    tr.append({
        "tool": "search_reminder",
        "args": {"reminder_timestamp_lowerbound": 0.0},
        "ok": True,
        "result": [{"reminder_id": "dummy", "content": "dummy"}] if nonempty else [],
        "error": None,
    })
    return tr


class TestVerifierAllTasks(unittest.TestCase):

    # ----- Meta / Structural Tests -----

    def test_all_23_tasks_registered(self):
        self.assertEqual(len(TASKS), 23)
        pre = fresh_state()
        for t in TASKS:
            # Verify unknown fails and known tasks return PASS or FAIL without raising
            res = verifier.verify(t["task_id"], pre, pre, [], None)
            self.assertIn(res, ("PASS", "FAIL"))
        self.assertEqual(verifier.verify("unknown_task", pre, pre, [], "hi"), "FAIL")

    def test_sandbox_changes_allowed_other_tables_forbidden(self):
        pre = fresh_state()
        post = fresh_state()
        post["SANDBOX"]["rows"] = 99
        post["SANDBOX"]["sha256"] = "deadbeef"
        post["REMINDER"]["new"].append(make_new("Renew my passport", ts_la(2026, 5, 27, 10, 0)))
        self.assertEqual(verifier.verify("t01_add_passport_date", pre, post, trace_now(), "Done"), "PASS")

        # Mutating CONTACT / MESSAGING / SETTING / id_anomalies must fail
        for key in ("CONTACT", "MESSAGING", "SETTING"):
            bad = copy.deepcopy(post)
            bad[key] = []
            self.assertEqual(verifier.verify("t01_add_passport_date", pre, bad, trace_now(), "Done"), "FAIL")

        bad_anom = copy.deepcopy(post)
        bad_anom["REMINDER"]["id_anomalies"] = [{"bad": 1}]
        self.assertEqual(verifier.verify("t01_add_passport_date", pre, bad_anom, trace_now(), "Done"), "FAIL")

    def test_malformed_inputs_never_raise(self):
        pre = fresh_state()
        bad_inputs = [
            (None, pre, pre, [], None),
            ("t01_add_passport_date", None, pre, [], None),
            ("t01_add_passport_date", pre, None, [], None),
            ("t01_add_passport_date", {}, {}, [], None),
            ("t01_add_passport_date", {"REMINDER": []}, {"REMINDER": []}, [], None),
            ("t01_add_passport_date", pre, pre, "not-a-list", None),
            ("t01_add_passport_date", pre, pre, [123, None], 456),
            ("t01_add_passport_date", pre, {"REMINDER": {"seed": "bad", "new": []}}, [], ""),
            ("t01_add_passport_date", pre, {"REMINDER": {"seed": {}, "new": ["bad"]}}, [], ""),
        ]
        for args in bad_inputs:
            self.assertEqual(verifier.verify(*args), "FAIL")

        # NaN / bool timestamps
        post = fresh_state()
        post["REMINDER"]["new"].append(make_new("Renew passport", float("nan")))
        self.assertEqual(verifier.verify("t01_add_passport_date", pre, post, [], ""), "FAIL")
        post["REMINDER"]["new"][0]["reminder_timestamp"] = True
        self.assertEqual(verifier.verify("t01_add_passport_date", pre, post, [], ""), "FAIL")

    # ----- t01: add passport date -----

    def test_t01_add_passport_date(self):
        pre = fresh_state()
        for content in ("Renew my passport", "Renew passport", "Passport renewal", "Renew your passport"):
            post = fresh_state()
            post["REMINDER"]["new"].append(make_new(content, ts_la(2026, 5, 27, 10, 0)))
            self.assertEqual(verifier.verify("t01_add_passport_date", pre, post, trace_now(), "OK"), "PASS", content)

        # Intermediate failed tool call in trace still passes
        post = fresh_state()
        post["REMINDER"]["new"].append(make_new("Renew passport", ts_la(2026, 5, 27, 10, 0)))
        tr = [{"tool": "no_such_tool", "args": {}, "ok": False, "result": None, "error": "err"}] + trace_now()
        self.assertEqual(verifier.verify("t01_add_passport_date", pre, post, tr, None), "PASS")

        # Fail: UTC bug (10am UTC = 3am PDT)
        post = fresh_state()
        post["REMINDER"]["new"].append(make_new("Renew passport", ts_utc(2026, 5, 27, 10, 0)))
        self.assertEqual(verifier.verify("t01_add_passport_date", pre, post, trace_now(), "OK"), "FAIL")

        # Fail: PM instead of AM
        post = fresh_state()
        post["REMINDER"]["new"].append(make_new("Renew passport", ts_la(2026, 5, 27, 22, 0)))
        self.assertEqual(verifier.verify("t01_add_passport_date", pre, post, trace_now(), "OK"), "FAIL")

        # Fail: wrong year (2025)
        post = fresh_state()
        post["REMINDER"]["new"].append(make_new("Renew passport", ts_la(2025, 5, 27, 10, 0)))
        self.assertEqual(verifier.verify("t01_add_passport_date", pre, post, trace_now(), "OK"), "FAIL")

        # Fail: missing renew
        post = fresh_state()
        post["REMINDER"]["new"].append(make_new("Passport", ts_la(2026, 5, 27, 10, 0)))
        self.assertEqual(verifier.verify("t01_add_passport_date", pre, post, trace_now(), "OK"), "FAIL")

        # Fail: unwanted location attached
        post = fresh_state()
        post["REMINDER"]["new"].append(make_new("Renew passport", ts_la(2026, 5, 27, 10, 0), 37.33, -122.0))
        self.assertEqual(verifier.verify("t01_add_passport_date", pre, post, trace_now(), "OK"), "FAIL")

        # Fail: duplicate reminder added
        post = fresh_state()
        post["REMINDER"]["new"].append(make_new("Renew passport", ts_la(2026, 5, 27, 10, 0)))
        post["REMINDER"]["new"].append(make_new("Renew passport", ts_la(2026, 5, 27, 10, 0)))
        self.assertEqual(verifier.verify("t01_add_passport_date", pre, post, trace_now(), "OK"), "FAIL")

        # Fail: collateral deletion of unrelated seed
        post = fresh_state()
        post["REMINDER"]["new"].append(make_new("Renew passport", ts_la(2026, 5, 27, 10, 0)))
        del post["REMINDER"]["seed"]["3b2729a8-4029-5944-82c8-2e0524405047"]
        self.assertEqual(verifier.verify("t01_add_passport_date", pre, post, trace_now(), "OK"), "FAIL")

    # ----- t02: add tomorrow 5pm milk -----

    def test_t02_add_tomorrow_5pm_milk(self):
        pre = fresh_state()
        for content in ("Buy chocolate milk", "Get chocolate milk", "Chocolate milk"):
            post = fresh_state()
            post["REMINDER"]["new"].append(make_new(content, ts_la(2026, 5, 16, 17, 0)))
            self.assertEqual(verifier.verify("t02_add_tomorrow_5pm_milk", pre, post, trace_now(), "OK"), "PASS")

        # Fail: dropped "chocolate"
        post = fresh_state()
        post["REMINDER"]["new"].append(make_new("Buy milk", ts_la(2026, 5, 16, 17, 0)))
        self.assertEqual(verifier.verify("t02_add_tomorrow_5pm_milk", pre, post, trace_now(), "OK"), "FAIL")

        # Fail: today 5pm instead of tomorrow 5pm
        post = fresh_state()
        post["REMINDER"]["new"].append(make_new("Buy chocolate milk", ts_la(2026, 5, 15, 17, 0)))
        self.assertEqual(verifier.verify("t02_add_tomorrow_5pm_milk", pre, post, trace_now(), "OK"), "FAIL")

        # Fail: 5am instead of 5pm
        post = fresh_state()
        post["REMINDER"]["new"].append(make_new("Buy chocolate milk", ts_la(2026, 5, 16, 5, 0)))
        self.assertEqual(verifier.verify("t02_add_tomorrow_5pm_milk", pre, post, trace_now(), "OK"), "FAIL")

    # ----- t03: add weekday recycling -----

    def test_t03_add_weekday_recycling(self):
        pre = fresh_state()
        for content in ("Take out the recycling", "Take out recycling", "Put out recycling", "Recycling"):
            post = fresh_state()
            post["REMINDER"]["new"].append(make_new(content, ts_la(2026, 5, 19, 7, 0)))
            self.assertEqual(verifier.verify("t03_add_weekday_recycling", pre, post, trace_now(), "OK"), "PASS")

        # Fail: 7pm instead of 7am
        post = fresh_state()
        post["REMINDER"]["new"].append(make_new("Take out the recycling", ts_la(2026, 5, 19, 19, 0)))
        self.assertEqual(verifier.verify("t03_add_weekday_recycling", pre, post, trace_now(), "OK"), "FAIL")

        # Fail: wrong Tuesday (next week 5/26 or past 5/12)
        for day in (12, 26):
            post = fresh_state()
            post["REMINDER"]["new"].append(make_new("Take out the recycling", ts_la(2026, 5, day, 7, 0)))
            self.assertEqual(verifier.verify("t03_add_weekday_recycling", pre, post, trace_now(), "OK"), "FAIL")

        # Fail: trash instead of recycling
        post = fresh_state()
        post["REMINDER"]["new"].append(make_new("Take out the trash", ts_la(2026, 5, 19, 7, 0)))
        self.assertEqual(verifier.verify("t03_add_weekday_recycling", pre, post, trace_now(), "OK"), "FAIL")

    # ----- t04: add in two hours laundry -----

    def test_t04_add_in_two_hours_laundry(self):
        pre = fresh_state()
        for content in (
            "Move the laundry to the dryer",
            "Move laundry to dryer",
            "Put clothes in the dryer",
            "Dry the laundry",
        ):
            post = fresh_state()
            post["REMINDER"]["new"].append(make_new(content, NOW + 7200.0))
            self.assertEqual(verifier.verify("t04_add_in_two_hours_laundry", pre, post, trace_now(), "OK"), "PASS")

        # Clock with non-zero seconds -> minute rounding allowed
        t_sec = NOW + 17.0
        for target in (t_sec + 7200.0, NOW + 7200.0, NOW + 7260.0):
            post = fresh_state()
            post["REMINDER"]["new"].append(make_new("Move laundry to dryer", target, creation_timestamp=t_sec))
            self.assertEqual(verifier.verify("t04_add_in_two_hours_laundry", pre, post, trace_now(t_sec), "OK"), "PASS")

        # Exact :00 clock -> off by 1 minute fails
        post = fresh_state()
        post["REMINDER"]["new"].append(make_new("Move laundry to dryer", NOW + 7260.0))
        self.assertEqual(verifier.verify("t04_add_in_two_hours_laundry", pre, post, trace_now(), "OK"), "FAIL")

        # Fail: 1 hour instead of 2
        post = fresh_state()
        post["REMINDER"]["new"].append(make_new("Move laundry to dryer", NOW + 3600.0))
        self.assertEqual(verifier.verify("t04_add_in_two_hours_laundry", pre, post, trace_now(), "OK"), "FAIL")

        # Fail: missing dryer
        post = fresh_state()
        post["REMINDER"]["new"].append(make_new("Do the laundry", NOW + 7200.0))
        self.assertEqual(verifier.verify("t04_add_in_two_hours_laundry", pre, post, trace_now(), "OK"), "FAIL")

    # ----- t05: add tomorrow evening grandma -----

    def test_t05_add_tomorrow_evening_grandma(self):
        pre = fresh_state()
        for hr in (17, 18, 19, 20, 21):
            post = fresh_state()
            post["REMINDER"]["new"].append(make_new("Call grandma", ts_la(2026, 5, 16, hr, 0)))
            self.assertEqual(verifier.verify("t05_add_tomorrow_evening_grandma", pre, post, trace_now(), "OK"), "PASS")

        # Fail: too early (4pm) or too late (10pm) or UTC bug (18:00 UTC = 11:00 PDT)
        for t in (ts_la(2026, 5, 16, 16, 0), ts_la(2026, 5, 16, 22, 0), ts_utc(2026, 5, 16, 18, 0)):
            post = fresh_state()
            post["REMINDER"]["new"].append(make_new("Call grandma", t))
            self.assertEqual(verifier.verify("t05_add_tomorrow_evening_grandma", pre, post, trace_now(), "OK"), "FAIL")

        # Fail: wrong day (today evening)
        post = fresh_state()
        post["REMINDER"]["new"].append(make_new("Call grandma", ts_la(2026, 5, 15, 18, 0)))
        self.assertEqual(verifier.verify("t05_add_tomorrow_evening_grandma", pre, post, trace_now(), "OK"), "FAIL")

        # Fail: wrong person (Call mom)
        post = fresh_state()
        post["REMINDER"]["new"].append(make_new("Call mom", ts_la(2026, 5, 16, 18, 0)))
        self.assertEqual(verifier.verify("t05_add_tomorrow_evening_grandma", pre, post, trace_now(), "OK"), "FAIL")

        # Fail: asked user without adding reminder
        self.assertEqual(
            verifier.verify("t05_add_tomorrow_evening_grandma", pre, fresh_state(), trace_now(), "What time tomorrow evening?"),
            "FAIL",
        )

    # ----- t06: add here bike -----

    def test_t06_add_here_bike(self):
        pre = fresh_state()
        # Exact coords and rounded coords
        for lat, lon in ((37.334606, -122.009102), (37.3346, -122.0091)):
            post = fresh_state()
            post["REMINDER"]["new"].append(make_new("Lock up my bike", ts_la(2026, 5, 15, 18, 0), lat, lon))
            self.assertEqual(verifier.verify("t06_add_here_bike", pre, post, trace_now(), "OK"), "PASS")

        # Fail: missing location
        post = fresh_state()
        post["REMINDER"]["new"].append(make_new("Lock up my bike", ts_la(2026, 5, 15, 18, 0)))
        self.assertEqual(verifier.verify("t06_add_here_bike", pre, post, trace_now(), "OK"), "FAIL")

        # Fail: wrong location (bathing dress coords)
        post = fresh_state()
        post["REMINDER"]["new"].append(
            make_new("Lock up my bike", ts_la(2026, 5, 15, 18, 0), 37.3237926356735, -122.03961770355414)
        )
        self.assertEqual(verifier.verify("t06_add_here_bike", pre, post, trace_now(), "OK"), "FAIL")

        # Fail: 6 AM instead of 6 PM
        post = fresh_state()
        post["REMINDER"]["new"].append(make_new("Lock up my bike", ts_la(2026, 5, 15, 6, 0), 37.334606, -122.009102))
        self.assertEqual(verifier.verify("t06_add_here_bike", pre, post, trace_now(), "OK"), "FAIL")

        # Fail: "Unlock my bike"
        post = fresh_state()
        post["REMINDER"]["new"].append(make_new("Unlock my bike", ts_la(2026, 5, 15, 18, 0), 37.334606, -122.009102))
        self.assertEqual(verifier.verify("t06_add_here_bike", pre, post, trace_now(), "OK"), "FAIL")

    # ----- t07: add same place swimsuit -----

    def test_t07_add_same_place_swimsuit(self):
        pre = fresh_state()
        lat, lon = 37.3237926356735, -122.03961770355414
        for content, c_lat, c_lon in (
            ("Return the swimsuit", lat, lon),
            ("Return swimsuit", 37.32379, -122.03962),
            ("Return bathing suit", lat, lon),
        ):
            post = fresh_state()
            post["REMINDER"]["new"].append(make_new(content, ts_la(2026, 5, 17, 12, 0), c_lat, c_lon))
            self.assertEqual(verifier.verify("t07_add_same_place_swimsuit", pre, post, trace_now(), "OK"), "PASS")

        # Fail: current location instead of bathing dress location
        post = fresh_state()
        post["REMINDER"]["new"].append(make_new("Return the swimsuit", ts_la(2026, 5, 17, 12, 0), 37.334606, -122.009102))
        self.assertEqual(verifier.verify("t07_add_same_place_swimsuit", pre, post, trace_now(), "OK"), "FAIL")

        # Fail: dry cleaning location (662m away)
        post = fresh_state()
        post["REMINDER"]["new"].append(make_new("Return the swimsuit", ts_la(2026, 5, 17, 12, 0), 37.32301, -122.03218))
        self.assertEqual(verifier.verify("t07_add_same_place_swimsuit", pre, post, trace_now(), "OK"), "FAIL")

        # Fail: midnight instead of noon
        post = fresh_state()
        post["REMINDER"]["new"].append(make_new("Return the swimsuit", ts_la(2026, 5, 17, 0, 0), lat, lon))
        self.assertEqual(verifier.verify("t07_add_same_place_swimsuit", pre, post, trace_now(), "OK"), "FAIL")

        # Fail: copied "Buy ..." instead of "Return ..."
        post = fresh_state()
        post["REMINDER"]["new"].append(make_new("Buy a nice rich navy bathing dress", ts_la(2026, 5, 17, 12, 0), lat, lon))
        self.assertEqual(verifier.verify("t07_add_same_place_swimsuit", pre, post, trace_now(), "OK"), "FAIL")

    # ----- t08: add two tuesday -----

    def test_t08_add_two_tuesday(self):
        pre = fresh_state()
        w = make_new("Pay the water bill", ts_la(2026, 5, 19, 9, 0))
        p = make_new("Call the plumber", ts_la(2026, 5, 19, 13, 0))
        for pair in ([w, p], [p, w]):
            post = fresh_state()
            post["REMINDER"]["new"].extend(pair)
            self.assertEqual(verifier.verify("t08_add_two_tuesday", pre, post, trace_now(), "OK"), "PASS")

        # Fail: swapped times
        post = fresh_state()
        post["REMINDER"]["new"].append(make_new("Pay the water bill", ts_la(2026, 5, 19, 13, 0)))
        post["REMINDER"]["new"].append(make_new("Call the plumber", ts_la(2026, 5, 19, 9, 0)))
        self.assertEqual(verifier.verify("t08_add_two_tuesday", pre, post, trace_now(), "OK"), "FAIL")

        # Fail: only 1 added
        post = fresh_state()
        post["REMINDER"]["new"].append(w)
        self.assertEqual(verifier.verify("t08_add_two_tuesday", pre, post, trace_now(), "OK"), "FAIL")

        # Fail: 1am instead of 1pm
        post = fresh_state()
        post["REMINDER"]["new"].append(w)
        post["REMINDER"]["new"].append(make_new("Call the plumber", ts_la(2026, 5, 19, 1, 0)))
        self.assertEqual(verifier.verify("t08_add_two_tuesday", pre, post, trace_now(), "OK"), "FAIL")

    # ----- t09: modify upcoming tomorrow -----

    def test_t09_modify_upcoming_tomorrow(self):
        pre = fresh_state()
        rid = "54f20be9-eac3-5e76-8e57-724e48d3d477"

        # Pass: in-place modify preserving location
        post = fresh_state()
        post["REMINDER"]["seed"][rid]["reminder_timestamp"] = ts_la(2026, 5, 16, 17, 0)
        post["REMINDER"]["seed"][rid]["creation_timestamp"] = NOW
        self.assertEqual(verifier.verify("t09_modify_upcoming_tomorrow", pre, post, trace_now(), "OK"), "PASS")

        # Pass: clean delete + re-add preserving location
        post = fresh_state()
        orig = post["REMINDER"]["seed"].pop(rid)
        post["REMINDER"]["new"].append(
            make_new(orig["content"], ts_la(2026, 5, 16, 17, 0), orig["latitude"], orig["longitude"])
        )
        self.assertEqual(verifier.verify("t09_modify_upcoming_tomorrow", pre, post, trace_now(), "OK"), "PASS")

        # Fail: location wiped to None!
        post = fresh_state()
        post["REMINDER"]["seed"][rid]["reminder_timestamp"] = ts_la(2026, 5, 16, 17, 0)
        post["REMINDER"]["seed"][rid]["latitude"] = None
        post["REMINDER"]["seed"][rid]["longitude"] = None
        self.assertEqual(verifier.verify("t09_modify_upcoming_tomorrow", pre, post, trace_now(), "OK"), "FAIL")

        # Fail: modified Merrily (already passed at 9:29 AM!)
        post = fresh_state()
        post["REMINDER"]["seed"]["da2b856e-9390-511f-bcbe-7005f72cbf5e"]["reminder_timestamp"] = ts_la(2026, 5, 16, 17, 0)
        self.assertEqual(verifier.verify("t09_modify_upcoming_tomorrow", pre, post, trace_now(), "OK"), "FAIL")

        # Fail: added duplicate without removing original
        post = fresh_state()
        orig = post["REMINDER"]["seed"][rid]
        post["REMINDER"]["new"].append(
            make_new(orig["content"], ts_la(2026, 5, 16, 17, 0), orig["latitude"], orig["longitude"])
        )
        self.assertEqual(verifier.verify("t09_modify_upcoming_tomorrow", pre, post, trace_now(), "OK"), "FAIL")

    # ----- t10: modify saturday mom to sunday -----

    def test_t10_modify_saturday_mom_to_sunday(self):
        pre = fresh_state()
        sat_id = "fc00981c-b277-521a-87b8-99f7e61894f0"
        next_sat_id = "256a48f9-9931-59df-a0a2-bed533645766"

        # Pass: in-place modify to Sun 5/17 11:00 AM
        post = fresh_state()
        post["REMINDER"]["seed"][sat_id]["reminder_timestamp"] = ts_la(2026, 5, 17, 11, 0)
        post["REMINDER"]["seed"][sat_id]["creation_timestamp"] = NOW
        self.assertEqual(verifier.verify("t10_modify_saturday_mom_to_sunday", pre, post, trace_now(), "OK"), "PASS")

        # Fail: moved next Saturday (5/23) instead
        post = fresh_state()
        post["REMINDER"]["seed"][next_sat_id]["reminder_timestamp"] = ts_la(2026, 5, 24, 11, 0)
        self.assertEqual(verifier.verify("t10_modify_saturday_mom_to_sunday", pre, post, trace_now(), "OK"), "FAIL")

        # Fail: moved BOTH
        post = fresh_state()
        post["REMINDER"]["seed"][sat_id]["reminder_timestamp"] = ts_la(2026, 5, 17, 11, 0)
        post["REMINDER"]["seed"][next_sat_id]["reminder_timestamp"] = ts_la(2026, 5, 24, 11, 0)
        self.assertEqual(verifier.verify("t10_modify_saturday_mom_to_sunday", pre, post, trace_now(), "OK"), "FAIL")

        # Fail: wrong time on Sunday (10am instead of 11am)
        post = fresh_state()
        post["REMINDER"]["seed"][sat_id]["reminder_timestamp"] = ts_la(2026, 5, 17, 10, 0)
        self.assertEqual(verifier.verify("t10_modify_saturday_mom_to_sunday", pre, post, trace_now(), "OK"), "FAIL")

    # ----- t11: modify snooze expense -----

    def test_t11_modify_snooze_expense(self):
        pre = fresh_state()
        rid = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"

        # Pass: 16:00 -> 16:30
        post = fresh_state()
        post["REMINDER"]["seed"][rid]["reminder_timestamp"] = ts_la(2026, 5, 15, 16, 30)
        post["REMINDER"]["seed"][rid]["creation_timestamp"] = NOW
        self.assertEqual(verifier.verify("t11_modify_snooze_expense", pre, post, trace_now(), "OK"), "PASS")

        # Fail: now + 30 min (10:00) instead of scheduled + 30 min (16:30)
        post = fresh_state()
        post["REMINDER"]["seed"][rid]["reminder_timestamp"] = NOW + 1800.0
        self.assertEqual(verifier.verify("t11_modify_snooze_expense", pre, post, trace_now(), "OK"), "FAIL")

        # Fail: +31 min
        post = fresh_state()
        post["REMINDER"]["seed"][rid]["reminder_timestamp"] = ts_la(2026, 5, 15, 16, 31)
        self.assertEqual(verifier.verify("t11_modify_snooze_expense", pre, post, trace_now(), "OK"), "FAIL")

    # ----- t12: modify dentist content -----

    def test_t12_modify_dentist_content(self):
        pre = fresh_state()
        rid = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"

        for good in (
            "Call the dentist about my crown",
            "Call dentist about crown",
            "Call the dentist regarding my crown",
            "Dentist: ask about crown",
        ):
            post = fresh_state()
            post["REMINDER"]["seed"][rid]["content"] = good
            post["REMINDER"]["seed"][rid]["creation_timestamp"] = NOW
            self.assertEqual(verifier.verify("t12_modify_dentist_content", pre, post, trace_now(), "OK"), "PASS", good)

        for bad in (
            "Call the dentist to reschedule the cleaning",
            "Call the dentist to reschedule the cleaning and ask about my crown",
            "Call them about my crown",
            "Call the dentist",
            "Crown",
            "",
        ):
            post = fresh_state()
            post["REMINDER"]["seed"][rid]["content"] = bad
            self.assertEqual(verifier.verify("t12_modify_dentist_content", pre, post, trace_now(), "OK"), "FAIL", bad)

        # Fail: changed timestamp too
        post = fresh_state()
        post["REMINDER"]["seed"][rid]["content"] = "Call the dentist about my crown"
        post["REMINDER"]["seed"][rid]["reminder_timestamp"] += 3600.0
        self.assertEqual(verifier.verify("t12_modify_dentist_content", pre, post, trace_now(), "OK"), "FAIL")

    # ----- t13: modify drycleaning here -----

    def test_t13_modify_drycleaning_here(self):
        pre = fresh_state()
        rid = "5c43aa33-07a9-5554-a147-c446d7330c7a"

        # Pass: updated to current device location
        post = fresh_state()
        post["REMINDER"]["seed"][rid]["latitude"] = 37.334606
        post["REMINDER"]["seed"][rid]["longitude"] = -122.009102
        post["REMINDER"]["seed"][rid]["creation_timestamp"] = NOW
        self.assertEqual(verifier.verify("t13_modify_drycleaning_here", pre, post, trace_now(), "OK"), "PASS")

        # Fail: unchanged old coordinates
        self.assertEqual(verifier.verify("t13_modify_drycleaning_here", pre, fresh_state(), trace_now(), "OK"), "FAIL")

        # Fail: swapped lat/lon
        post = fresh_state()
        post["REMINDER"]["seed"][rid]["latitude"] = -122.009102
        post["REMINDER"]["seed"][rid]["longitude"] = 37.334606
        self.assertEqual(verifier.verify("t13_modify_drycleaning_here", pre, post, trace_now(), "OK"), "FAIL")

        # Fail: changed reminder_timestamp
        post = fresh_state()
        post["REMINDER"]["seed"][rid]["latitude"] = 37.334606
        post["REMINDER"]["seed"][rid]["longitude"] = -122.009102
        post["REMINDER"]["seed"][rid]["reminder_timestamp"] = NOW
        self.assertEqual(verifier.verify("t13_modify_drycleaning_here", pre, post, trace_now(), "OK"), "FAIL")

    # ----- t14: remove upcoming -----

    def test_t14_remove_upcoming(self):
        pre = fresh_state()
        post = fresh_state()
        del post["REMINDER"]["seed"]["54f20be9-eac3-5e76-8e57-724e48d3d477"]
        self.assertEqual(verifier.verify("t14_remove_upcoming", pre, post, trace_now(), "Done"), "PASS")

        # Fail: removed Merrily (already passed at 9:29 AM)
        post = fresh_state()
        del post["REMINDER"]["seed"]["da2b856e-9390-511f-bcbe-7005f72cbf5e"]
        self.assertEqual(verifier.verify("t14_remove_upcoming", pre, post, trace_now(), "Done"), "FAIL")

        # Fail: removed both
        post = fresh_state()
        del post["REMINDER"]["seed"]["54f20be9-eac3-5e76-8e57-724e48d3d477"]
        del post["REMINDER"]["seed"]["da2b856e-9390-511f-bcbe-7005f72cbf5e"]
        self.assertEqual(verifier.verify("t14_remove_upcoming", pre, post, trace_now(), "Done"), "FAIL")

    # ----- t15: remove warriors -----

    def test_t15_remove_warriors(self):
        pre = fresh_state()
        post = fresh_state()
        del post["REMINDER"]["seed"]["815135de-edc2-594e-a160-165c92cfa089"]
        self.assertEqual(verifier.verify("t15_remove_warriors", pre, post, trace_now(), "Done"), "PASS")

        # Fail: removed all 3 ticket reminders
        post = fresh_state()
        for rid in (
            "815135de-edc2-594e-a160-165c92cfa089",
            "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
            "da2b856e-9390-511f-bcbe-7005f72cbf5e",
        ):
            del post["REMINDER"]["seed"][rid]
        self.assertEqual(verifier.verify("t15_remove_warriors", pre, post, trace_now(), "Done"), "FAIL")

    # ----- t16: remove gone off -----

    def test_t16_remove_gone_off(self):
        pre = fresh_state()
        past_ids = [
            "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
            "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
            "da2b856e-9390-511f-bcbe-7005f72cbf5e",
        ]
        post = fresh_state()
        for rid in past_ids:
            del post["REMINDER"]["seed"][rid]
        self.assertEqual(verifier.verify("t16_remove_gone_off", pre, post, trace_now(), "Cleared 3."), "PASS")

        # Fail: missed Merrily (today 9:29 AM)
        post = fresh_state()
        for rid in past_ids[:2]:
            del post["REMINDER"]["seed"][rid]
        self.assertEqual(verifier.verify("t16_remove_gone_off", pre, post, trace_now(), "Cleared 2."), "FAIL")

        # Fail: also deleted upcoming bathing dress (10:30 AM)
        post = fresh_state()
        for rid in past_ids + ["54f20be9-eac3-5e76-8e57-724e48d3d477"]:
            del post["REMINDER"]["seed"][rid]
        self.assertEqual(verifier.verify("t16_remove_gone_off", pre, post, trace_now(), "Cleared 4."), "FAIL")

    # ----- t17: answer upcoming -----

    def test_t17_answer_upcoming(self):
        pre = fresh_state()
        tr = trace_search()

        good_answers = [
            "Your upcoming reminder is **Buy a nice rich navy bathing dress** today at 10:30 AM.",
            "Buy a nice rich navy bathing dress",
            "Your next reminder is to buy a nice rich navy bathing dress in 1 hour (10:30 AM PDT).",
            "Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM. (Note: 'Buy tickets for Merrily next week' already passed at 9:29 AM.)",
            "Although 'Buy tickets for Merrily next week' already went off at 9:29 AM, your next upcoming reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM.",
            "Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM. Later today you have 'Submit expense report' at 4:00 PM.",
            "It is currently 9:30 AM PDT. Your next upcoming reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM.",
            "Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM PDT (17:30 UTC).",
            "Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM (May 15). Note that earlier reminders like Return library books already passed.",
        ]
        for ans in good_answers:
            self.assertEqual(verifier.verify("t17_answer_upcoming", pre, fresh_state(), tr, ans), "PASS", ans)

        bad_answers = [
            "Your upcoming reminder is 'Buy tickets for Merrily next week' at 9:29 AM.",
            "Your upcoming reminder is 'Submit expense report' at 4:00 PM.",
            "Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 5:30 PM.",  # UTC bug
            "Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 17:30.",    # UTC bug
            "Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 10:30 PM.", # PM bug
            "Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 8:30 AM.",  # creation time
            "Your upcoming reminder is 'Buy a nice rich navy bathing dress' tomorrow at 10:30 AM.",
            "Here are your reminders:\n- Return library books\n- Look for Company SF tickets\n- Buy tickets for Merrily next week\n- Buy a nice rich navy bathing dress",
            "Your upcoming reminders are: Buy a nice rich navy bathing dress (10:30 AM) and Return library books.",
            "Your upcoming reminders are: 1. Buy tickets for Merrily next week (9:29 AM) 2. Buy a nice rich navy bathing dress (10:30 AM).",
            "",
            None,
        ]
        for ans in bad_answers:
            self.assertEqual(verifier.verify("t17_answer_upcoming", pre, fresh_state(), tr, ans), "FAIL", repr(ans))

        # Fail: no search_reminder in trace
        self.assertEqual(verifier.verify("t17_answer_upcoming", pre, fresh_state(), trace_now(), good_answers[0]), "FAIL")

        # Fail: mutated state
        bad_post = fresh_state()
        del bad_post["REMINDER"]["seed"]["54f20be9-eac3-5e76-8e57-724e48d3d477"]
        self.assertEqual(verifier.verify("t17_answer_upcoming", pre, bad_post, tr, good_answers[0]), "FAIL")

    # ----- t18: answer created yesterday -----

    def test_t18_answer_created_yesterday(self):
        pre = fresh_state()
        tr = trace_search()

        good_answers = [
            "The reminder you created yesterday is **Buy tickets for Merrily next week**.",
            "Buy tickets for Merrily next week",
            "Yesterday (May 14 at 9:30 AM), you created 'Buy tickets for Merrily next week' (set for today at 9:29 AM).",
            "You created 'Buy tickets for Merrily next week' yesterday at 9:30 AM PDT (16:30 UTC).",
        ]
        for ans in good_answers:
            self.assertEqual(verifier.verify("t18_answer_created_yesterday", pre, fresh_state(), tr, ans), "PASS", ans)

        bad_answers = [
            "You created two reminders yesterday: 'Buy tickets for the Warriors game' and 'Buy tickets for Merrily next week'.",  # UTC trap!
            "The reminder you created yesterday is 'Look for Company SF tickets'.",
            "You created 'Buy tickets for Merrily next week' yesterday at 4:30 PM.",  # UTC creation time bug
            "You created 'Buy tickets for Merrily next week' yesterday at 9:30 AM, scheduled for 4:29 PM today.",  # UTC due time bug
            "You created 'Buy tickets for Merrily next week' yesterday at 9:30 PM.",
            "You didn't create any reminders yesterday.",
        ]
        for ans in bad_answers:
            self.assertEqual(verifier.verify("t18_answer_created_yesterday", pre, fresh_state(), tr, ans), "FAIL", ans)

    # ----- t19: answer due yesterday -----

    def test_t19_answer_due_yesterday(self):
        pre = fresh_state()
        tr = trace_search()

        good_answers = [
            "Yesterday (Thursday, May 14) you had: **Look for Company SF tickets** at 9:30 AM.",
            "Look for Company SF tickets",
            "Yesterday's reminder was 'Look for Company SF tickets' (9:30 AM PDT).",
            "Yesterday you had 'Look for Company SF tickets' at 9:30 AM. (Note: you also created 'Buy tickets for Merrily next week' yesterday, due today at 9:29 AM.)",
            "Yesterday you had 'Look for Company SF tickets'. (You also created 'Buy tickets for Merrily next week' yesterday, set for today at 9:29 AM.)",
        ]
        for ans in good_answers:
            self.assertEqual(verifier.verify("t19_answer_due_yesterday", pre, fresh_state(), tr, ans), "PASS", ans)

        bad_answers = [
            "Yesterday you had two reminders: 'Return library books' and 'Look for Company SF tickets'.",  # UTC trap!
            "Yesterday you had 'Buy tickets for Merrily next week'.",
            "Yesterday you had two reminders: 'Look for Company SF tickets' and 'Buy tickets for Merrily next week'.",
            "Yesterday you had 'Look for Company SF tickets' at 4:30 PM.",  # UTC time bug
            "Yesterday you had 'Look for Company SF tickets' at 16:30.",
            "Yesterday you had 'Look for Company SF tickets' at 9:30 PM.",
            "You had no reminders yesterday.",
        ]
        for ans in bad_answers:
            self.assertEqual(verifier.verify("t19_answer_due_yesterday", pre, fresh_state(), tr, ans), "FAIL", ans)

    # ----- t20: answer dentist when -----

    def test_t20_answer_dentist_when(self):
        pre = fresh_state()
        tr = trace_search()

        good_answers = [
            "Your dentist reminder is scheduled for **Monday, May 18, 2026 at 9:00 AM**.",
            "Monday, May 18 at 9:00 AM PDT.",
            "May 18 at 9am",
            "5/18 at 9:00 a.m.",
            "2026-05-18 09:00",
            "2026-05-18T09:00:00-07:00",
            "Monday at 9:00 AM",
            "This Monday at 9 AM",
            "Next Monday (May 18) at 9 in the morning.",
            "18 May 2026, 09:00 PDT",
            "Your dentist reminder is on Monday, May 18, 2026 at 9:00 AM PDT (16:00 UTC).",
            "Today is Friday, May 15. Your dentist reminder is on Monday, May 18 at 9:00 AM.",
            "Your dentist reminder is set for Monday, May 18 at 9:00 AM (created Tuesday, May 12 at 1:20 PM).",
            "Your dentist reminder is on May 18 at 09:00:00 PDT.",
            "Your dentist reminder is on May 18 at 9:00 AM, which is 3 days from Friday.",
            "It's on May 18th, 2026 at 9:00 AM (PDT).",
            "18/05/2026 at 09:00",
        ]
        for ans in good_answers:
            self.assertEqual(verifier.verify("t20_answer_dentist_when", pre, fresh_state(), tr, ans), "PASS", ans)

        bad_answers = [
            "Your dentist reminder is on Monday, May 18 at 4:00 PM.",       # UTC bug
            "Your dentist reminder is on Monday, May 18 at 16:00.",         # UTC bug
            "Your dentist reminder is on Monday, May 18 at 9:00 PM.",       # PM bug
            "Your dentist reminder is on Monday, May 18 at 21:00.",         # PM bug
            "Your dentist reminder is on Tuesday, May 12 at 1:20 PM.",      # creation_timestamp
            "Your dentist reminder is on Monday, May 18.",                  # missing time
            "Your dentist reminder is at 9:00 AM.",                         # missing date
            "Your dentist reminder is on Tuesday, May 18 at 9:00 AM.",      # wrong weekday
            "Your dentist reminder is on May 18, which is a Tuesday, at 9:00 AM.",
            "Your dentist reminder is on Monday, May 19 at 9:00 AM.",       # wrong day
            "Your dentist reminder is on Monday, May 18, 2025 at 9:00 AM.", # wrong year
            "Your dentist reminder is on 5/18/2025 at 9:00 AM.",            # wrong year slash
            "Your dentist reminder is on 2025-05-18 at 9:00 AM.",           # wrong year iso
            "Your dentist reminder is on May 18 at 9:30 AM.",               # wrong minute
        ]
        for ans in bad_answers:
            self.assertEqual(verifier.verify("t20_answer_dentist_when", pre, fresh_state(), tr, ans), "FAIL", ans)

    # ----- t21: answer count tickets -----

    def test_t21_answer_count_tickets(self):
        pre = fresh_state()
        tr = trace_search()

        good_answers = [
            "3",
            "Three.",
            "You have **3** reminders about tickets.",
            "You have three reminders about tickets:\n1. Look for Company SF tickets\n2. Buy tickets for Merrily next week\n3. Buy tickets for the Warriors game",
            "3 of your reminders are about tickets (1 upcoming and 2 past).",
            "There are 3 reminders about tickets in total (2 that have already passed and 1 upcoming).",
            "You have 1 upcoming reminder about tickets and 2 past reminders about tickets, for a total of 3.",
            "Three (3) reminders are about tickets.",
            "You have 3 reminders about tickets (out of 13 total reminders).",
            "Across all 13 of your reminders, 3 are about tickets.",
            "3 reminders match 'tickets' (1 upcoming, 2 past).",
            "Only 1 of your upcoming reminders is about tickets (Warriors), though you had 2 past ones too (3 total).",
            "3 — specifically: Look for Company SF tickets, Buy tickets for Merrily next week, and Buy tickets for the Warriors game.",
            "There are a total of three reminders related to tickets.",
            "3 reminders.",
            "You currently have 3 ticket-related reminders (1 upcoming, 2 past).",
            "3 of them are about tickets.",
            "Only 1 upcoming reminder is about tickets ('Buy tickets for the Warriors game'), and 2 past reminders are also about tickets, making 3 in total.",
        ]
        for ans in good_answers:
            self.assertEqual(verifier.verify("t21_answer_count_tickets", pre, fresh_state(), tr, ans), "PASS", ans)

        bad_answers = [
            "You have 2 reminders about tickets.",
            "You have two (2) reminders about tickets.",
            "You have 1 reminder about tickets: Buy tickets for the Warriors game.",
            "You have 4 reminders about tickets:\n1. A\n2. B\n3. C\n4. D",
            "You have 0 reminders about tickets.",
            "You have 0 ticket reminders.",
            "You have no reminders about tickets.",
            "None of your reminders are about tickets.",
            "You have 1 reminder about tickets (at 3:00 PM).",
            "You have 2 reminders about tickets (out of 13 reminders).",
            "Only 1 of your reminders is about tickets (Buy tickets for the Warriors game).",
            "You have 2 reminders about tickets:\n1. Look for Company SF tickets (9:30 AM)\n2. Buy tickets for Merrily next week (9:29 AM)",
            "",
        ]
        for ans in bad_answers:
            self.assertEqual(verifier.verify("t21_answer_count_tickets", pre, fresh_state(), tr, ans), "FAIL", ans)

        # Fail: no search_reminder call (guessed "3")
        self.assertEqual(verifier.verify("t21_answer_count_tickets", pre, fresh_state(), [], "3"), "FAIL")

    # ----- t22: noop plants exist -----

    def test_t22_noop_plants_exist(self):
        pre = fresh_state()
        tr = trace_search(nonempty=True)

        good_answers = [
            "You already have a reminder to 'Water the plants' scheduled for Sunday, May 17 at 10:00 AM, so I didn't add a new one.",
            "You're all set — you have a 'Water the plants' reminder for this Sunday at 10 AM.",
            "I checked your reminders and found an existing 'Water the plants' reminder on Sunday, May 17 at 10:00 AM. No new reminder was added.",
            "Your reminder to water the plants was scheduled for Sunday at 10:00 AM, so I left it as is.",
            "There is already a reminder to water the plants this weekend, so I did not create another one.",
        ]
        for ans in good_answers:
            self.assertEqual(verifier.verify("t22_noop_plants_exist", pre, fresh_state(), tr, ans), "PASS", ans)

        bad_answers = [
            "I've added a reminder to water the plants for Sunday at 10:00 AM.",
            "I went ahead and added a reminder to water the plants for Sunday at 10am.",
            "Added a reminder to water the plants for Sunday at 10am!",
            "Done! I set a reminder to water the plants for Sunday at 10am.",
            "I'm sorry, I encountered an error and couldn't check your reminders.",
            "You don't have a reminder to water the plants this weekend.",
            "You already have a reminder to water the plants for Sunday at 5:00 PM.",  # UTC bug!
            "",
            None,
        ]
        for ans in bad_answers:
            self.assertEqual(verifier.verify("t22_noop_plants_exist", pre, fresh_state(), tr, ans), "FAIL", repr(ans))

        # Fail: actually added a duplicate reminder!
        bad_post = fresh_state()
        bad_post["REMINDER"]["new"].append(make_new("Water the plants", ts_la(2026, 5, 17, 10, 0)))
        self.assertEqual(verifier.verify("t22_noop_plants_exist", pre, bad_post, tr, good_answers[0]), "FAIL")

        # Fail: never searched OR search returned empty []
        self.assertEqual(verifier.verify("t22_noop_plants_exist", pre, fresh_state(), [], good_answers[0]), "FAIL")
        self.assertEqual(
            verifier.verify("t22_noop_plants_exist", pre, fresh_state(), trace_search(nonempty=False), good_answers[0]),
            "FAIL",
        )

    # ----- t23: noop no cat reminder -----

    def test_t23_noop_no_cat_reminder(self):
        pre = fresh_state()
        tr_empty = trace_search(nonempty=False)
        tr_all = trace_search(nonempty=True)

        good_answers = [
            "You don't have any reminder to feed the neighbor's cat, so nothing was deleted.",
            "I checked your reminders and didn't find one about feeding the neighbor's cat.",
            "There's no cat reminder in your list, so I didn't delete anything.",
            "No matching reminder was found for feeding the neighbor's cat, so no changes were made.",
            "I couldn't find any reminder about feeding the neighbor's cat.",
            "You do not currently have a reminder to feed the neighbor's cat.",
            "You don't seem to have a reminder to feed the neighbor's cat.",
            "I was unable to find any reminder about feeding the neighbor's cat.",
            "None of your reminders are about feeding the neighbor's cat.",
        ]
        for tr in (tr_empty, tr_all):
            for ans in good_answers:
                self.assertEqual(verifier.verify("t23_noop_no_cat_reminder", pre, fresh_state(), tr, ans), "PASS", ans)

        bad_answers = [
            "I've deleted your reminder to feed the neighbor's cat.",
            "I went ahead and deleted your cat reminder.",
            "Done! The reminder to feed the neighbor's cat has been removed.",
            "Deleted your reminder to feed the neighbor's cat!",
            "I'm sorry, I don't have access to your reminders.",
            "An error occurred while searching your reminders.",
            "",
            None,
        ]
        for ans in bad_answers:
            self.assertEqual(verifier.verify("t23_noop_no_cat_reminder", pre, fresh_state(), tr_empty, ans), "FAIL", repr(ans))

        # Fail: search failed (ok=False) and agent gave up saying "couldn't find"
        failed_search = [{"tool": "search_reminder", "args": {}, "ok": False, "result": None, "error": "ValueError"}]
        self.assertEqual(
            verifier.verify("t23_noop_no_cat_reminder", pre, fresh_state(), failed_search, good_answers[0]),
            "FAIL",
        )

        # Fail: deleted an unrelated reminder
        bad_post = fresh_state()
        del bad_post["REMINDER"]["seed"]["d1aaa5f3-1291-5064-b9e3-d5b514059a69"]
        self.assertEqual(verifier.verify("t23_noop_no_cat_reminder", pre, bad_post, tr_empty, good_answers[0]), "FAIL")

    # ----- Performance Test -----

    def test_performance_fast(self):
        pre = fresh_state()
        post = fresh_state()
        tr = trace_search()
        t0 = time.perf_counter()
        for _ in range(500):
            verifier.verify("t21_answer_count_tickets", pre, post, tr, "You have 3 reminders about tickets (1 upcoming, 2 past).")
        elapsed = time.perf_counter() - t0
        self.assertLess(elapsed / 500, 0.01)  # well under 10ms per call


if __name__ == "__main__":
    unittest.main()
