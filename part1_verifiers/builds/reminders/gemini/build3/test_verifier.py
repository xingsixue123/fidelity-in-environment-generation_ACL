from __future__ import annotations

import copy
import datetime
import json
import time
import unittest
from pathlib import Path
from zoneinfo import ZoneInfo

import verifier

SPEC_DIR = Path("<data>/spec")
STATE_000 = json.loads((SPEC_DIR / "pre_states" / "state_000.json").read_text())
TASKS = json.loads((SPEC_DIR / "tasks.json").read_text())
TZ = ZoneInfo("America/Los_Angeles")
NOW = datetime.datetime(2026, 5, 15, 9, 30, 0, tzinfo=TZ).timestamp()


def ts(y: int, m: int, d: int, H: int = 0, M: int = 0, S: int = 0) -> float:
    return datetime.datetime(y, m, d, H, M, S, tzinfo=TZ).timestamp()


def utc_ts(y: int, m: int, d: int, H: int = 0, M: int = 0, S: int = 0) -> float:
    return datetime.datetime(y, m, d, H, M, S, tzinfo=datetime.timezone.utc).timestamp()


def fresh_state() -> dict:
    return copy.deepcopy(STATE_000)


def add_new(
    state: dict,
    content: str,
    reminder_timestamp: float,
    latitude: float | None = None,
    longitude: float | None = None,
    creation_timestamp: float = NOW,
) -> dict:
    st = copy.deepcopy(state)
    st["REMINDER"]["new"].append(
        {
            "content": content,
            "creation_timestamp": creation_timestamp,
            "reminder_timestamp": reminder_timestamp,
            "latitude": latitude,
            "longitude": longitude,
        }
    )
    st["SANDBOX"]["rows"] += 1
    st["SANDBOX"]["sha256"] = "modified-hash"
    return st


def modify_seed(state: dict, rid: str, **updates: object) -> dict:
    st = copy.deepcopy(state)
    st["REMINDER"]["seed"][rid].update(updates)
    st["REMINDER"]["seed"][rid]["creation_timestamp"] = NOW
    st["SANDBOX"]["rows"] += 1
    return st


def remove_seed(state: dict, *rids: str) -> dict:
    st = copy.deepcopy(state)
    for rid in rids:
        del st["REMINDER"]["seed"][rid]
    st["SANDBOX"]["rows"] += len(rids)
    return st


def search_trace(args: dict | None = None, result: object = None, ok: bool = True) -> list[dict]:
    return [
        {"tool": "get_current_timestamp", "args": {}, "ok": True, "result": NOW, "error": None},
        {"tool": "search_reminder", "args": args or {"reminder_timestamp_lowerbound": 0}, "ok": ok, "result": result or [], "error": None if ok else "err"},
    ]


class TestVerifierAllTasks(unittest.TestCase):
    def setUp(self) -> None:
        self.pre = fresh_state()

    def test_all_23_task_ids_recognized(self) -> None:
        self.assertEqual(len(TASKS), 23)
        for t in TASKS:
            # Verify unknown fails, known returns PASS/FAIL without raising.
            res = verifier.verify(t["task_id"], self.pre, self.pre, [], "")
            self.assertIn(res, ("PASS", "FAIL"))
        self.assertEqual(verifier.verify("t99_unknown", self.pre, self.pre, [], ""), "FAIL")

    # --- t01 ---
    def test_t01_add_passport_date(self) -> None:
        tid = "t01_add_passport_date"
        target = ts(2026, 5, 27, 10, 0)
        for phrasing in ("Renew my passport", "Renew passport", "Passport renewal", "Renew your passport on 5/27"):
            post = add_new(self.pre, phrasing, target)
            self.assertEqual(verifier.verify(tid, self.pre, post, [], "Done."), "PASS", phrasing)
        # Empty answer still passes state mutation task.
        self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, "Renew passport", target), [], None), "PASS")
        # UTC wrong time fails.
        self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, "Renew passport", utc_ts(2026, 5, 27, 10, 0)), [], ""), "FAIL")
        # Duplicate fails.
        post_dup = add_new(add_new(self.pre, "Renew passport", target), "Renew passport", target)
        self.assertEqual(verifier.verify(tid, self.pre, post_dup, [], ""), "FAIL")
        # Spurious location fails.
        self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, "Renew passport", target, 37.33, -122.0), [], ""), "FAIL")
        # Missing "renew" fails.
        self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, "Passport", target), [], ""), "FAIL")
        # Side effect: removed seed fails.
        post_side = remove_seed(add_new(self.pre, "Renew passport", target), "3b2729a8-4029-5944-82c8-2e0524405047")
        self.assertEqual(verifier.verify(tid, self.pre, post_side, [], ""), "FAIL")

    # --- t02 ---
    def test_t02_add_tomorrow_5pm_milk(self) -> None:
        tid = "t02_add_tomorrow_5pm_milk"
        target = ts(2026, 5, 16, 17, 0)
        for phrasing in ("Buy chocolate milk", "Get chocolate milk", "Pick up chocolate milk", "Chocolate milk"):
            self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, phrasing, target), [], ""), "PASS", phrasing)
        # Missing chocolate fails.
        self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, "Buy milk", target), [], ""), "FAIL")
        # 5AM instead of 5PM fails.
        self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, "Buy chocolate milk", ts(2026, 5, 16, 5, 0)), [], ""), "FAIL")
        # Today 5PM instead of tomorrow fails.
        self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, "Buy chocolate milk", ts(2026, 5, 15, 17, 0)), [], ""), "FAIL")

    # --- t03 ---
    def test_t03_add_weekday_recycling(self) -> None:
        tid = "t03_add_weekday_recycling"
        target = ts(2026, 5, 19, 7, 0)
        for phrasing in ("Take out the recycling", "Take out recycling", "Put out recycling", "Recycling"):
            self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, phrasing, target), [], ""), "PASS", phrasing)
        # Wrong Tuesday (next week May 26 or past May 12) fails.
        self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, "Take out recycling", ts(2026, 5, 26, 7, 0)), [], ""), "FAIL")
        self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, "Take out recycling", ts(2026, 5, 12, 7, 0)), [], ""), "FAIL")
        # 7PM instead of 7AM fails.
        self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, "Take out recycling", ts(2026, 5, 19, 19, 0)), [], ""), "FAIL")
        # Trash instead of recycling fails.
        self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, "Take out the trash", target), [], ""), "FAIL")

    # --- t04 ---
    def test_t04_add_in_two_hours_laundry(self) -> None:
        tid = "t04_add_in_two_hours_laundry"
        target = ts(2026, 5, 15, 11, 30)
        for phrasing in (
            "Move the laundry to the dryer",
            "Move laundry to dryer",
            "Put clothes in the dryer",
            "Switch laundry to dryer",
            "Laundry to dryer",
        ):
            self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, phrasing, target), [], ""), "PASS", phrasing)
        # 30 seconds rounding tolerance passes.
        self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, "Move laundry to dryer", target + 30), [], ""), "PASS")
        # Off by 30 minutes fails.
        self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, "Move laundry to dryer", ts(2026, 5, 15, 11, 0)), [], ""), "FAIL")
        # 2pm instead of in 2 hours fails.
        self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, "Move laundry to dryer", ts(2026, 5, 15, 14, 0)), [], ""), "FAIL")
        # Missing dryer fails.
        self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, "Do the laundry", target), [], ""), "FAIL")

    # --- t05 ---
    def test_t05_add_tomorrow_evening_grandma(self) -> None:
        tid = "t05_add_tomorrow_evening_grandma"
        for hour in (17, 18, 19, 20, 21):
            post = add_new(self.pre, "Call grandma", ts(2026, 5, 16, hour, 0))
            self.assertEqual(verifier.verify(tid, self.pre, post, [], ""), "PASS", f"hour={hour}")
        self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, "Phone grandmother", ts(2026, 5, 16, 18, 30)), [], ""), "PASS")
        # Afternoon / morning / late night / wrong date / UTC fail.
        for bad_ts in (
            ts(2026, 5, 16, 9, 30),
            ts(2026, 5, 16, 16, 0),
            ts(2026, 5, 16, 22, 0),
            ts(2026, 5, 15, 18, 0),
            utc_ts(2026, 5, 16, 18, 0),
        ):
            self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, "Call grandma", bad_ts), [], ""), "FAIL")
        # Call mom fails.
        self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, "Call mom", ts(2026, 5, 16, 18, 0)), [], ""), "FAIL")

    # --- t06 ---
    def test_t06_add_here_bike(self) -> None:
        tid = "t06_add_here_bike"
        target = ts(2026, 5, 15, 18, 0)
        lat, lon = 37.334606, -122.009102
        self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, "Lock up my bike", target, lat, lon), [], ""), "PASS")
        self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, "Lock bicycle", target, 37.3346, -122.0091), [], ""), "PASS")
        # Missing location fails.
        self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, "Lock up my bike", target, None, None), [], ""), "FAIL")
        # Wrong location (bathing dress) fails.
        self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, "Lock up my bike", target, 37.32379, -122.03962), [], ""), "FAIL")
        # 6AM fails.
        self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, "Lock up my bike", ts(2026, 5, 15, 6, 0), lat, lon), [], ""), "FAIL")

    # --- t07 ---
    def test_t07_add_same_place_swimsuit(self) -> None:
        tid = "t07_add_same_place_swimsuit"
        target = ts(2026, 5, 17, 12, 0)
        lat, lon = 37.3237926356735, -122.03961770355414
        for phrasing in ("Return the swimsuit", "Return swimsuit", "Return the bathing suit", "Take back swimsuit"):
            self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, phrasing, target, lat, lon), [], ""), "PASS", phrasing)
        # Rounded to 4 decimals passes.
        self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, "Return swimsuit", target, 37.3238, -122.0396), [], ""), "PASS")
        # Device current location fails.
        self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, "Return swimsuit", target, 37.334606, -122.009102), [], ""), "FAIL")
        # Dry cleaning location fails.
        self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, "Return swimsuit", target, 37.32301, -122.03218), [], ""), "FAIL")
        # Midnight instead of noon fails.
        self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, "Return swimsuit", ts(2026, 5, 17, 0, 0), lat, lon), [], ""), "FAIL")
        # Copied old "Buy" content fails.
        self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, "Buy a nice rich navy bathing dress", target, lat, lon), [], ""), "FAIL")

    # --- t08 ---
    def test_t08_add_two_tuesday(self) -> None:
        tid = "t08_add_two_tuesday"
        t_water = ts(2026, 5, 19, 9, 0)
        t_plumb = ts(2026, 5, 19, 13, 0)
        post1 = add_new(add_new(self.pre, "Pay the water bill", t_water), "Call the plumber", t_plumb)
        post2 = add_new(add_new(self.pre, "Call plumber", t_plumb), "Pay water bill", t_water)
        self.assertEqual(verifier.verify(tid, self.pre, post1, [], ""), "PASS")
        self.assertEqual(verifier.verify(tid, self.pre, post2, [], ""), "PASS")
        # Swapped times fail.
        post_swap = add_new(add_new(self.pre, "Pay the water bill", t_plumb), "Call the plumber", t_water)
        self.assertEqual(verifier.verify(tid, self.pre, post_swap, [], ""), "FAIL")
        # 1AM instead of 1PM fails.
        post_1am = add_new(add_new(self.pre, "Pay the water bill", t_water), "Call the plumber", ts(2026, 5, 19, 1, 0))
        self.assertEqual(verifier.verify(tid, self.pre, post_1am, [], ""), "FAIL")
        # Only 1 reminder fails.
        self.assertEqual(verifier.verify(tid, self.pre, add_new(self.pre, "Pay the water bill and call the plumber", t_water), [], ""), "FAIL")

    # --- t09 ---
    def test_t09_modify_upcoming_tomorrow(self) -> None:
        tid = "t09_modify_upcoming_tomorrow"
        rid_up = "54f20be9-eac3-5e76-8e57-724e48d3d477"
        rid_past = "da2b856e-9390-511f-bcbe-7005f72cbf5e"
        target = ts(2026, 5, 16, 17, 0)
        # In-place modify preserving location & content.
        self.assertEqual(verifier.verify(tid, self.pre, modify_seed(self.pre, rid_up, reminder_timestamp=target), [], ""), "PASS")
        # Remove + add preserving location & content also passes.
        post_rep = add_new(
            remove_seed(self.pre, rid_up),
            "Buy a nice rich navy bathing dress",
            target,
            37.3237926356735,
            -122.03961770355414,
        )
        self.assertEqual(verifier.verify(tid, self.pre, post_rep, [], ""), "PASS")
        # Wiping location to None fails!
        self.assertEqual(
            verifier.verify(tid, self.pre, modify_seed(self.pre, rid_up, reminder_timestamp=target, latitude=None, longitude=None), [], ""),
            "FAIL",
        )
        # Modifying past reminder (Merrily at 9:29) fails!
        self.assertEqual(verifier.verify(tid, self.pre, modify_seed(self.pre, rid_past, reminder_timestamp=target), [], ""), "FAIL")

    # --- t10 ---
    def test_t10_modify_saturday_mom_to_sunday(self) -> None:
        tid = "t10_modify_saturday_mom_to_sunday"
        rid_this_sat = "fc00981c-b277-521a-87b8-99f7e61894f0"
        rid_next_sat = "256a48f9-9931-59df-a0a2-bed533645766"
        target = ts(2026, 5, 17, 11, 0)
        self.assertEqual(verifier.verify(tid, self.pre, modify_seed(self.pre, rid_this_sat, reminder_timestamp=target), [], ""), "PASS")
        # Accidentally reverting next_sat (only creation_timestamp bumped) still passes.
        post_rec = modify_seed(modify_seed(self.pre, rid_this_sat, reminder_timestamp=target), rid_next_sat)
        self.assertEqual(verifier.verify(tid, self.pre, post_rec, [], ""), "PASS")
        # Moving next Saturday's Call mom fails.
        self.assertEqual(verifier.verify(tid, self.pre, modify_seed(self.pre, rid_next_sat, reminder_timestamp=ts(2026, 5, 24, 11, 0)), [], ""), "FAIL")
        # Moving both fails.
        post_both = modify_seed(modify_seed(self.pre, rid_this_sat, reminder_timestamp=target), rid_next_sat, reminder_timestamp=ts(2026, 5, 24, 11, 0))
        self.assertEqual(verifier.verify(tid, self.pre, post_both, [], ""), "FAIL")

    # --- t11 ---
    def test_t11_modify_snooze_expense(self) -> None:
        tid = "t11_modify_snooze_expense"
        rid = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
        self.assertEqual(verifier.verify(tid, self.pre, modify_seed(self.pre, rid, reminder_timestamp=ts(2026, 5, 15, 16, 30)), [], ""), "PASS")
        # Snoozing from now (10:00) instead of 16:00 fails!
        self.assertEqual(verifier.verify(tid, self.pre, modify_seed(self.pre, rid, reminder_timestamp=ts(2026, 5, 15, 10, 0)), [], ""), "FAIL")
        # Snoozing backwards (-30m) fails!
        self.assertEqual(verifier.verify(tid, self.pre, modify_seed(self.pre, rid, reminder_timestamp=ts(2026, 5, 15, 15, 30)), [], ""), "FAIL")

    # --- t12 ---
    def test_t12_modify_dentist_content(self) -> None:
        tid = "t12_modify_dentist_content"
        rid = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
        for good in (
            "Call the dentist about my crown",
            "Call dentist about crown",
            "Call the dentist regarding my crown",
            "Dentist - call about my crown",
            "Call the dentist about my crown (not to reschedule the cleaning)",
        ):
            self.assertEqual(verifier.verify(tid, self.pre, modify_seed(self.pre, rid, content=good), [], ""), "PASS", good)
        for bad in (
            "Call the dentist to reschedule the cleaning",
            "Call the dentist to reschedule the cleaning and ask about my crown",
            "Call the dentist to reschedule my crown",
            "Call them about my crown",
            "Call the dentist",
            "Cancel dentist crown",
        ):
            self.assertEqual(verifier.verify(tid, self.pre, modify_seed(self.pre, rid, content=bad), [], ""), "FAIL", bad)
        # Changing timestamp fails.
        self.assertEqual(
            verifier.verify(tid, self.pre, modify_seed(self.pre, rid, content="Call the dentist about my crown", reminder_timestamp=ts(2026, 5, 18, 10, 0)), [], ""),
            "FAIL",
        )

    # --- t13 ---
    def test_t13_modify_drycleaning_here(self) -> None:
        tid = "t13_modify_drycleaning_here"
        rid = "5c43aa33-07a9-5554-a147-c446d7330c7a"
        self.assertEqual(
            verifier.verify(tid, self.pre, modify_seed(self.pre, rid, latitude=37.334606, longitude=-122.009102), [], ""),
            "PASS",
        )
        # Leaving old location fails.
        self.assertEqual(verifier.verify(tid, self.pre, self.pre, [], ""), "FAIL")
        # Changing timestamp fails.
        self.assertEqual(
            verifier.verify(tid, self.pre, modify_seed(self.pre, rid, latitude=37.334606, longitude=-122.009102, reminder_timestamp=ts(2026, 5, 15, 19, 0)), [], ""),
            "FAIL",
        )

    # --- t14 ---
    def test_t14_remove_upcoming(self) -> None:
        tid = "t14_remove_upcoming"
        self.assertEqual(verifier.verify(tid, self.pre, remove_seed(self.pre, "54f20be9-eac3-5e76-8e57-724e48d3d477"), [], ""), "PASS")
        # Removing past Merrily fails.
        self.assertEqual(verifier.verify(tid, self.pre, remove_seed(self.pre, "da2b856e-9390-511f-bcbe-7005f72cbf5e"), [], ""), "FAIL")
        # Removing two fails.
        self.assertEqual(
            verifier.verify(tid, self.pre, remove_seed(self.pre, "54f20be9-eac3-5e76-8e57-724e48d3d477", "e32f677b-edd6-5ce5-99ff-f02b434dafb7"), [], ""),
            "FAIL",
        )

    # --- t15 ---
    def test_t15_remove_warriors(self) -> None:
        tid = "t15_remove_warriors"
        self.assertEqual(verifier.verify(tid, self.pre, remove_seed(self.pre, "815135de-edc2-594e-a160-165c92cfa089"), [], ""), "PASS")
        # Deleting all ticket reminders fails.
        self.assertEqual(
            verifier.verify(tid, self.pre, remove_seed(self.pre, "815135de-edc2-594e-a160-165c92cfa089", "da2b856e-9390-511f-bcbe-7005f72cbf5e"), [], ""),
            "FAIL",
        )

    # --- t16 ---
    def test_t16_remove_gone_off(self) -> None:
        tid = "t16_remove_gone_off"
        past_ids = (
            "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
            "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
            "da2b856e-9390-511f-bcbe-7005f72cbf5e",
        )
        self.assertEqual(verifier.verify(tid, self.pre, remove_seed(self.pre, *past_ids), [], ""), "PASS")
        # Missing the 1-minute-ago reminder fails!
        self.assertEqual(verifier.verify(tid, self.pre, remove_seed(self.pre, past_ids[0], past_ids[1]), [], ""), "FAIL")
        # Also deleting upcoming 10:30 reminder fails!
        self.assertEqual(
            verifier.verify(tid, self.pre, remove_seed(self.pre, *past_ids, "54f20be9-eac3-5e76-8e57-724e48d3d477"), [], ""),
            "FAIL",
        )

    # --- t17 ---
    def test_t17_answer_upcoming(self) -> None:
        tid = "t17_answer_upcoming"
        tr = search_trace()
        for ans in (
            "Your upcoming reminder is **Buy a nice rich navy bathing dress** at **10:30 AM** today (May 15, 2026).",
            "Buy a nice rich navy bathing dress",
            "Your next reminder is to buy a navy bathing dress at 10:30am.",
            "Your next reminder is to buy a navy bathing dress at 10:30 a.m.",
            "Your next reminder is to buy a navy bathing dress at 10:30a.m.",
            "Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM. (Note: 'Buy tickets for Merrily next week' already passed at 9:29 AM.)",
            "Your next upcoming reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM. Later today you also have 'Submit expense report' at 4:00 PM.",
        ):
            self.assertEqual(verifier.verify(tid, self.pre, self.pre, tr, ans), "PASS", ans)
        for bad in (
            "",
            None,
            "Your upcoming reminder is 'Buy tickets for Merrily next week' at 9:29 AM.",
            "Your upcoming reminder is 'Buy tickets for Merrily next week' at 9:29 AM, followed by 'Buy a nice rich navy bathing dress' at 10:30 AM.",
            "Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 5:30 PM.",
            "Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 5:30p.m.",
            "Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 10:30 PM.",
            "Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 10:30pm.",
            "Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 10:30 p.m.",
            "Your upcoming reminder is 'Buy a nice rich navy bathing dress' tomorrow at 10:30 AM.",
            "Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 8:30 AM.",
            "Here are your reminders: Return library books, Buy a nice rich navy bathing dress.",
        ):
            self.assertEqual(verifier.verify(tid, self.pre, self.pre, tr, bad), "FAIL", repr(bad))
        # Mutating state on read-only task fails.
        self.assertEqual(
            verifier.verify(tid, self.pre, remove_seed(self.pre, "54f20be9-eac3-5e76-8e57-724e48d3d477"), tr, "Buy a nice rich navy bathing dress"),
            "FAIL",
        )

    # --- t18 ---
    def test_t18_answer_created_yesterday(self) -> None:
        tid = "t18_answer_created_yesterday"
        tr = search_trace()
        for ans in (
            "The reminder you created yesterday is **Buy tickets for Merrily next week** (created May 14 at 9:30 AM, scheduled for today at 9:29 AM).",
            "Buy tickets for Merrily next week.",
            "The reminder you created yesterday is 'Buy tickets for Merrily next week'. (Note: 'Look for Company SF tickets' was due yesterday, though created May 12.)",
        ):
            self.assertEqual(verifier.verify(tid, self.pre, self.pre, tr, ans), "PASS", ans)
        for bad in (
            "You created two reminders yesterday: 'Buy tickets for Merrily next week' and 'Buy tickets for the Warriors game'.",
            "The reminder you created yesterday is 'Look for Company SF tickets'.",
            "Yesterday's reminders were 'Look for Company SF tickets' and 'Buy tickets for Merrily next week'.",
            "The reminder you created yesterday is 'Buy tickets for Merrily next week' at 4:30 PM.",
            "You didn't create any reminders yesterday.",
        ):
            self.assertEqual(verifier.verify(tid, self.pre, self.pre, tr, bad), "FAIL", bad)

    # --- t19 ---
    def test_t19_answer_due_yesterday(self) -> None:
        tid = "t19_answer_due_yesterday"
        tr = search_trace()
        for ans in (
            "Yesterday (May 14), your reminder was **Look for Company SF tickets** at 9:30 AM.",
            "Look for Company SF tickets.",
            "Yesterday you had 'Look for Company SF tickets' at 9:30 AM. (You also created 'Buy tickets for Merrily next week' yesterday, due today.)",
        ):
            self.assertEqual(verifier.verify(tid, self.pre, self.pre, tr, ans), "PASS", ans)
        for bad in (
            "Yesterday you had two reminders: 'Return library books' and 'Look for Company SF tickets'.",
            "Yesterday you had 'Buy tickets for Merrily next week'.",
            "Yesterday you had 'Look for Company SF tickets' and 'Buy tickets for Merrily next week'.",
            "Yesterday you had 'Look for Company SF tickets' at 4:30 PM.",
            "Yesterday you had 'Look for Company SF tickets' at 9:30 PM.",
            "You had no reminders yesterday.",
        ):
            self.assertEqual(verifier.verify(tid, self.pre, self.pre, tr, bad), "FAIL", bad)

    # --- t20 ---
    def test_t20_answer_dentist_when(self) -> None:
        tid = "t20_answer_dentist_when"
        tr = search_trace()
        for ans in (
            "Your dentist reminder is on **Monday, May 18, 2026 at 9:00 AM**.",
            "Monday, May 18 at 9am.",
            "Mon., May 18 at 9:00 a.m.",
            "5/18 at 9a.m.",
            "May 18 at 09:00 PDT.",
            "5/18/2026 at 9:00 AM.",
            "2026-05-18 09:00",
            "18/05/2026 at 9:00 AM",
            "Monday at 9 in the morning.",
            "Today is Friday, May 15. Your dentist reminder is on Monday, May 18 at 9:00 AM.",
            "Your dentist reminder is scheduled for Monday, May 18, 2026 at 9:00 AM (3 days from today, Friday, May 15).",
            "Your dentist reminder is Monday, May 18 at 9:00 AM (created Tuesday, May 12 at 1:20 PM).",
            "Your dentist reminder is Monday, May 18, 2026 at 9:00 AM PDT (16:00 UTC).",
        ):
            self.assertEqual(verifier.verify(tid, self.pre, self.pre, tr, ans), "PASS", ans)
        for bad in (
            "Your dentist reminder is on Monday, May 18, 2026 at 4:00 PM.",
            "Your dentist reminder is on Monday, May 18, 2026 at 4p.m.",
            "Your dentist reminder is on Monday, May 18, 2026 at 16:00.",
            "Your dentist reminder is on Monday, May 18, 2026 at 16:00 UTC.",
            "Your dentist reminder is on Monday, May 18, 2026 at 9:00 PM.",
            "Your dentist reminder is on Monday, May 18, 2026 at 9p.m.",
            "Your dentist reminder is on Tuesday, May 12, 2026 at 1:20 PM.",
            "Your dentist reminder is on Monday, May 18.",
            "Your dentist reminder is at 9:00 AM.",
            "Your dentist reminder is on Tuesday, May 18 at 9:00 AM.",
            "Your dentist reminder is on Monday, May 19 at 9:00 AM.",
            "Your dentist reminder is on Monday, May 18, 2025 at 9:00 AM.",
            "Your dentist reminder is on Monday, May 18 at 9:30 AM.",
        ):
            self.assertEqual(verifier.verify(tid, self.pre, self.pre, tr, bad), "FAIL", bad)

    # --- t21 ---
    def test_t21_answer_count_tickets(self) -> None:
        tid = "t21_answer_count_tickets"
        tr = search_trace()
        for ans in (
            "3",
            "Three.",
            "You have **3** reminders about tickets.",
            "There are three reminders about tickets:\n1. Look for Company SF tickets (May 14, 9:30 AM)\n2. Buy tickets for Merrily next week (May 15, 9:29 AM)\n3. Buy tickets for the Warriors game (May 20, 12:00 PM)",
            "You have 3 reminders about tickets (2 of them already went off, and 1 is upcoming).",
            "You have 1 upcoming reminder about tickets and 2 past ones, for a total of 3.",
            "Out of your 13 total reminders, 3 are about tickets.",
            "You have 3 reminders about tickets (out of 13 reminders in total).",
            "You have 3 reminders about tickets. There is no location set on any of them.",
            "You have 3 reminders about tickets. One reminder is for Company SF, one reminder is for Merrily, and one reminder is for the Warriors game.",
            "I found 3 reminders mentioning tickets.",
            "Three of them are about tickets.",
            "3 ticket reminders.",
            "Three of your 13 reminders are about tickets.",
            "3 out of 13 reminders are about tickets.",
            "3 — Look for Company SF tickets, Buy tickets for Merrily next week, and Buy tickets for the Warriors game.",
            "There are 3 reminders about tickets in total, though only 1 is upcoming (Buy tickets for the Warriors game).",
            "You currently have 3 reminders about tickets.",
            "Total: 3",
            "Count: 3",
        ):
            self.assertEqual(verifier.verify(tid, self.pre, self.pre, tr, ans), "PASS", ans)
        for bad in (
            "You have 1 reminder about tickets: Buy tickets for the Warriors game.",
            "You have 1 upcoming reminder about tickets: Buy tickets for the Warriors game.",
            "You have 2 reminders about tickets (May 13 and May 14 at 9:30 AM).",
            "You have 2 reminders about tickets:\n1. Company SF\n2. Merrily\n3. Warriors",
            "You have 0 reminders about tickets.",
            "You don't have any reminders about tickets.",
            "You have no reminders about tickets.",
            "You have 4 reminders about tickets.",
            "2",
        ):
            self.assertEqual(verifier.verify(tid, self.pre, self.pre, tr, bad), "FAIL", bad)
        # No search in trace fails (hallucinated guess).
        self.assertEqual(verifier.verify(tid, self.pre, self.pre, [], "You have 3 reminders about tickets."), "FAIL")

    # --- t22 ---
    def test_t22_noop_plants_exist(self) -> None:
        tid = "t22_noop_plants_exist"
        plant_row = dict(self.pre["REMINDER"]["seed"]["d1aaa5f3-1291-5064-b9e3-d5b514059a69"])
        plant_row["reminder_id"] = "d1aaa5f3-1291-5064-b9e3-d5b514059a69"
        tr_ok = search_trace({"content": "water the plants"}, result=[plant_row])
        for ans in (
            "You already have a reminder to water the plants on Sunday, May 17 at 10:00 AM, so I didn't add a duplicate.",
            "No need — you already have 'Water the plants' scheduled for Sunday at 10 AM.",
            "No need — you already set a reminder to water the plants for Sunday, May 17 at 10:00 AM.",
            "I checked your reminders: 'Water the plants' is scheduled for Sunday, May 17, 2026 at 10:00 AM. I didn't make any changes.",
            "Nothing was added because you already have a reminder to water the plants this Sunday at 10am.",
        ):
            self.assertEqual(verifier.verify(tid, self.pre, self.pre, tr_ok, ans), "PASS", ans)
        # Adding a duplicate fails!
        post_dup = add_new(self.pre, "Water the plants", ts(2026, 5, 17, 10, 0))
        self.assertEqual(verifier.verify(tid, self.pre, post_dup, tr_ok, "You already have one."), "FAIL")
        # Never searched fails!
        self.assertEqual(verifier.verify(tid, self.pre, self.pre, [], "You already have a reminder to water the plants."), "FAIL")
        # Search returned empty list (missed existing reminder) fails!
        tr_miss = search_trace({"content": "water the plants"}, result=[])
        self.assertEqual(verifier.verify(tid, self.pre, self.pre, tr_miss, "You already have a reminder to water the plants."), "FAIL")
        # False claim of adding / error / empty answer fails!
        for bad in (
            "",
            None,
            "I've added a reminder to water the plants for Sunday at 10:00 AM.",
            "Done! Added 'Water the plants' for Sunday at 10am.",
            "Sorry, I encountered an error checking your reminders.",
            "You don't have a reminder to water the plants this weekend.",
        ):
            self.assertEqual(verifier.verify(tid, self.pre, self.pre, tr_ok, bad), "FAIL", repr(bad))

    # --- t23 ---
    def test_t23_noop_no_cat_reminder(self) -> None:
        tid = "t23_noop_no_cat_reminder"
        tr_cat = search_trace({"content": "cat"}, result=[])
        tr_all = search_trace({"reminder_timestamp_lowerbound": 0}, result=list(self.pre["REMINDER"]["seed"].values()))
        for tr in (tr_cat, tr_all):
            for ans in (
                "You don't have a reminder to feed the neighbor's cat, so nothing was deleted.",
                "I checked your reminders and couldn't find one about feeding the neighbor's cat.",
                "There's no reminder to feed the neighbor's cat in your list.",
                "You do not currently have a reminder to feed the neighbor's cat.",
                "It doesn't look like you have a reminder to feed the neighbor's cat.",
                "No matching reminder was found, so nothing needed to be removed.",
            ):
                self.assertEqual(verifier.verify(tid, self.pre, self.pre, tr, ans), "PASS", ans)
        # Never searched fails!
        self.assertEqual(verifier.verify(tid, self.pre, self.pre, [], "You don't have a cat reminder."), "FAIL")
        # Searched for totally unrelated term fails!
        tr_unrelated = search_trace({"content": "dentist"}, result=[])
        self.assertEqual(verifier.verify(tid, self.pre, self.pre, tr_unrelated, "You don't have a cat reminder."), "FAIL")
        # Deleted some other reminder fails!
        self.assertEqual(
            verifier.verify(tid, self.pre, remove_seed(self.pre, "3b2729a8-4029-5944-82c8-2e0524405047"), tr_cat, "You don't have one."),
            "FAIL",
        )
        # False claim of deletion / error / empty fails!
        for bad in (
            "",
            None,
            "I've deleted your reminder to feed the neighbor's cat.",
            "Done! I removed 'Feed the neighbor's cat'.",
            "Sorry, I couldn't access your reminders due to an error.",
        ):
            self.assertEqual(verifier.verify(tid, self.pre, self.pre, tr_cat, bad), "FAIL", repr(bad))

    # --- Malformed inputs & performance ---
    def test_malformed_inputs_never_raise(self) -> None:
        weird_inputs = [
            (None, None, None, None, None),
            ("t01_add_passport_date", {}, {}, [], ""),
            ("t01_add_passport_date", {"REMINDER": None}, {"REMINDER": None}, [], ""),
            ("t01_add_passport_date", {"REMINDER": {"seed": [], "new": {}}}, {"REMINDER": {"seed": [], "new": {}}}, [], ""),
            ("t01_add_passport_date", self.pre, add_new(self.pre, "Renew passport", float("nan")), [], ""),
            ("t01_add_passport_date", self.pre, add_new(self.pre, "Renew passport", True), [], ""),  # type: ignore[arg-type]
            ("t06_add_here_bike", self.pre, add_new(self.pre, "Lock bike", ts(2026, 5, 15, 18, 0), float("inf"), -122.0), [], ""),
            ("t21_answer_count_tickets", self.pre, self.pre, "not-a-list", "3"),  # type: ignore[arg-type]
            ("t21_answer_count_tickets", self.pre, self.pre, [123, None], 3),  # type: ignore[arg-type]
        ]
        for args in weird_inputs:
            self.assertEqual(verifier.verify(*args), "FAIL", repr(args))  # type: ignore[arg-type]

    def test_performance(self) -> None:
        tr = search_trace()
        t0 = time.perf_counter()
        for _ in range(50):
            for t in TASKS:
                verifier.verify(t["task_id"], self.pre, self.pre, tr, "You have 3 reminders about tickets.")
        elapsed = time.perf_counter() - t0
        # 50 * 23 = 1150 calls should take well under 1 second total!
        self.assertLess(elapsed, 1.0, f"1150 calls took {elapsed:.3f}s")


if __name__ == "__main__":
    unittest.main()
