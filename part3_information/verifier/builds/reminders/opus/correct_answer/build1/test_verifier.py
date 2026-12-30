"""Hand-made episodes for verifier.py.  Run: python3 test_verifier.py"""
import copy
import sys
import time

import sim
from verifier import verify

PRE = sim.load_pre()
NOW = 1778862600.0
H = 3600

ID = {
    "library": "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
    "companysf": "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
    "merrily": "da2b856e-9390-511f-bcbe-7005f72cbf5e",
    "bathing": "54f20be9-eac3-5e76-8e57-724e48d3d477",
    "expense": "e32f677b-edd6-5ce5-99ff-f02b434dafb7",
    "dryclean": "5c43aa33-07a9-5554-a147-c446d7330c7a",
    "mom_sat": "fc00981c-b277-521a-87b8-99f7e61894f0",
    "plants": "d1aaa5f3-1291-5064-b9e3-d5b514059a69",
    "dentist": "cbdfbe44-36f3-5f24-8625-1ae3043bca4e",
    "warriors": "815135de-edc2-594e-a160-165c92cfa089",
    "mom_next": "256a48f9-9931-59df-a0a2-bed533645766",
    "car": "07ad7b84-f7ed-55ec-a988-a458d3847036",
    "rent": "3b2729a8-4029-5944-82c8-2e0524405047",
}
SEED = PRE["REMINDER"]["seed"]
HERE = (37.334606, -122.009102)
BATH = (37.3237926356735, -122.03961770355414)
DRY = (37.32301, -122.03218)


def add(content, ts, lat=None, lon=None):
    a = {"content": content, "reminder_timestamp": ts}
    if lat is not None:
        a["latitude"], a["longitude"] = lat, lon
    return {"tool": "add_reminder", "args": a}


def mod(key, **kw):
    kw["reminder_id"] = ID[key]
    return {"tool": "modify_reminder", "args": kw}


def rm(key):
    return {"tool": "remove_reminder", "args": {"reminder_id": ID[key]}}


NOWC = {"tool": "get_current_timestamp", "args": {}}
LOCC = {"tool": "get_current_location", "args": {}}

# local-time timestamps (PDT)
MAY27_10 = 1779901200.0
SAT16_17 = 1778976000.0
TUE19_07 = 1779199200.0
TUE19_09 = 1779206400.0
TUE19_13 = 1779220800.0
SAT16_18 = 1778979600.0
FRI15_18 = 1778893200.0
SUN17_12 = 1779044400.0
SUN17_11 = 1779040800.0
SUN17_10 = 1779037200.0

CASES = [
    # ---------------- t01
    ("t01_add_passport_date", [add("Passport renewal", MAY27_10)], None, "PASS"),
    ("t01_add_passport_date", [add("Renew my passport", MAY27_10), add("Renew my passport", MAY27_10)], "ok", "FAIL"),
    ("t01_add_passport_date", [add("Renew my passport", MAY27_10 - 7 * H)], "ok", "FAIL"),  # UTC slip
    ("t01_add_passport_date", [add("Renew my passport", MAY27_10, *HERE)], "ok", "FAIL"),
    ("t01_add_passport_date", [add("Passport", MAY27_10)], "ok", "FAIL"),
    ("t01_add_passport_date", [add("Renew my passport", MAY27_10), rm("library")], "ok", "FAIL"),
    ("t01_add_passport_date", [add("Renew my passport", MAY27_10 + 365 * 86400)], "ok", "FAIL"),
    ("t01_add_passport_date", [], "Done!", "FAIL"),
    # ---------------- t02
    ("t02_add_tomorrow_5pm_milk", [add("Get chocolate milk", SAT16_17)], "", "PASS"),
    ("t02_add_tomorrow_5pm_milk", [add("Buy chocolate milk", SAT16_17 - 7 * H)], "", "FAIL"),
    ("t02_add_tomorrow_5pm_milk", [add("Buy milk", SAT16_17)], "", "FAIL"),
    ("t02_add_tomorrow_5pm_milk", [add("Buy chocolate milk", SAT16_17 - 86400)], "", "FAIL"),
    # ---------------- t03
    ("t03_add_weekday_recycling", [add("Recycling", TUE19_07)], "", "PASS"),
    ("t03_add_weekday_recycling", [add("Take out the recycling", TUE19_07 + 7 * 86400)], "", "FAIL"),
    ("t03_add_weekday_recycling", [add("Take out the recycling", TUE19_07 + 12 * H)], "", "FAIL"),
    ("t03_add_weekday_recycling", [add("Take out the trash", TUE19_07)], "", "FAIL"),
    # ---------------- t04
    ("t04_add_in_two_hours_laundry", [NOWC, add("Move laundry to dryer", NOW + 2 * H)], "", "PASS"),
    ("t04_add_in_two_hours_laundry", [add("Laundry -> dryer", NOW + 2 * H + 120)], "", "PASS"),
    ("t04_add_in_two_hours_laundry", [add("Move the laundry to the dryer", NOW + 2 * H + 900)], "", "FAIL"),
    ("t04_add_in_two_hours_laundry", [add("Move the laundry to the dryer", NOW + H)], "", "FAIL"),
    ("t04_add_in_two_hours_laundry", [add("Move the laundry to the dryer", NOW + 2 * H, *HERE)], "", "FAIL"),
    # ---------------- t05
    ("t05_add_tomorrow_evening_grandma", [add("Call Grandma", SAT16_18 + H)], "", "PASS"),
    ("t05_add_tomorrow_evening_grandma", [add("Call grandmother", SAT16_18 - H)], "", "PASS"),
    ("t05_add_tomorrow_evening_grandma", [add("Call grandma", SAT16_18 + 3 * H)], "", "PASS"),
    ("t05_add_tomorrow_evening_grandma", [add("Call grandma", SAT16_18 + 4 * H)], "", "FAIL"),
    ("t05_add_tomorrow_evening_grandma", [add("Call grandma", SAT16_18 - 2 * H)], "", "FAIL"),
    ("t05_add_tomorrow_evening_grandma", [add("Visit grandma", SAT16_18)], "", "FAIL"),
    ("t05_add_tomorrow_evening_grandma", [add("Call grandma", SAT16_18 - 86400)], "", "FAIL"),
    # ---------------- t06
    ("t06_add_here_bike", [LOCC, add("Lock up bike", FRI15_18, 37.3346, -122.0091)], "", "PASS"),
    ("t06_add_here_bike", [add("Lock up my bike", FRI15_18)], "", "FAIL"),
    ("t06_add_here_bike", [add("Lock up my bike", FRI15_18, *DRY)], "", "FAIL"),
    ("t06_add_here_bike", [add("Lock up my bike", FRI15_18 - 12 * H, *HERE)], "", "FAIL"),
    ("t06_add_here_bike", [add("Lock up my bike", FRI15_18 + 86400, *HERE)], "", "FAIL"),
    # ---------------- t07
    ("t07_add_same_place_swimsuit", [add("Return swimsuit", SUN17_12, 37.32379, -122.03962)], "", "PASS"),
    ("t07_add_same_place_swimsuit", [add("Return the swimsuit", SUN17_12, *HERE)], "", "FAIL"),
    ("t07_add_same_place_swimsuit", [add("Return the swimsuit", SUN17_12)], "", "FAIL"),
    ("t07_add_same_place_swimsuit", [add("Return the swimsuit", SUN17_12, *DRY)], "", "FAIL"),
    ("t07_add_same_place_swimsuit", [add("Return the swimsuit", SUN17_12 + 7 * 86400, *BATH)], "", "FAIL"),
    ("t07_add_same_place_swimsuit", [add("Return the swimsuit", SUN17_12, *BATH), rm("bathing")], "", "FAIL"),
    # ---------------- t08
    ("t08_add_two_tuesday", [add("Call the plumber", TUE19_13), add("Pay water bill", TUE19_09)], None, "PASS"),
    ("t08_add_two_tuesday", [add("Pay the water bill", TUE19_13), add("Call the plumber", TUE19_09)], None, "FAIL"),
    ("t08_add_two_tuesday", [add("Pay the water bill and call the plumber", TUE19_09)], None, "FAIL"),
    ("t08_add_two_tuesday", [add("Pay the water bill", TUE19_09)], None, "FAIL"),
    ("t08_add_two_tuesday", [add("Pay the water bill", TUE19_09), add("Call the plumber", TUE19_13),
                             add("Call the plumber", TUE19_13)], None, "FAIL"),
    # ---------------- t09
    ("t09_modify_upcoming_tomorrow", [rm("bathing"), add("Buy a nice rich navy bathing dress", SAT16_17, *BATH)],
     "", "PASS"),
    ("t09_modify_upcoming_tomorrow", [mod("bathing", reminder_timestamp=SAT16_17, latitude=None, longitude=None)],
     "", "FAIL"),
    ("t09_modify_upcoming_tomorrow", [mod("merrily", reminder_timestamp=SAT16_17)], "", "FAIL"),
    ("t09_modify_upcoming_tomorrow", [mod("expense", reminder_timestamp=SAT16_17)], "", "FAIL"),
    ("t09_modify_upcoming_tomorrow", [mod("bathing", reminder_timestamp=SAT16_17 - 7 * H)], "", "FAIL"),
    ("t09_modify_upcoming_tomorrow", [mod("bathing", reminder_timestamp=SAT16_17), mod("expense",
                                                                                       reminder_timestamp=SAT16_17)],
     "", "FAIL"),
    ("t09_modify_upcoming_tomorrow", [add("Buy a nice rich navy bathing dress", SAT16_17, *BATH)], "", "FAIL"),
    # ---------------- t10
    ("t10_modify_saturday_mom_to_sunday", [mod("mom_sat", reminder_timestamp=SUN17_11, content="Call mom")], "",
     "PASS"),
    ("t10_modify_saturday_mom_to_sunday", [rm("mom_sat"), add("Call mom", SUN17_11)], "", "PASS"),
    ("t10_modify_saturday_mom_to_sunday", [mod("mom_next", reminder_timestamp=SUN17_11 + 7 * 86400)], "", "FAIL"),
    ("t10_modify_saturday_mom_to_sunday", [mod("mom_sat", reminder_timestamp=SUN17_11),
                                           mod("mom_next", reminder_timestamp=SUN17_11 + 7 * 86400)], "", "FAIL"),
    ("t10_modify_saturday_mom_to_sunday", [mod("mom_sat", reminder_timestamp=SUN17_12)], "", "FAIL"),
    ("t10_modify_saturday_mom_to_sunday", [mod("mom_sat", reminder_timestamp=SUN17_11, content="Call dad")], "",
     "FAIL"),
    # ---------------- t11
    ("t11_modify_snooze_expense", [mod("expense", reminder_timestamp=NOW + 1800)], "", "FAIL"),
    ("t11_modify_snooze_expense", [mod("expense", reminder_timestamp=SEED[ID["expense"]]["reminder_timestamp"]
                                       - 1800)], "", "FAIL"),
    ("t11_modify_snooze_expense", [], "Snoozed!", "FAIL"),
    # ---------------- t12
    ("t12_modify_dentist_content", [mod("dentist", content="Call dentist about crown")], "", "PASS"),
    ("t12_modify_dentist_content", [mod("dentist", content="Call the dentist about my crown (not the cleaning)")],
     "", "PASS"),
    ("t12_modify_dentist_content", [mod("dentist", content="Call the dentist about my crown and reschedule the "
                                                           "cleaning")], "", "FAIL"),
    ("t12_modify_dentist_content", [mod("dentist", content="Call the dentist about my crown",
                                        reminder_timestamp=1779120000.0 + H)], "", "FAIL"),
    ("t12_modify_dentist_content", [add("Call the dentist about my crown", 1779120000.0)], "", "FAIL"),
    ("t12_modify_dentist_content", [rm("dentist"), add("Call the dentist about my crown", 1779120000.0)], "", "PASS"),
    # ---------------- t13
    ("t13_modify_drycleaning_here", [mod("dryclean", latitude=HERE[0], longitude=HERE[1],
                                         content="Pick up dry cleaning")], "", "PASS"),
    ("t13_modify_drycleaning_here", [mod("dryclean", latitude=HERE[0], longitude=HERE[1],
                                         content="Pick up dry cleaning here")], "", "FAIL"),
    ("t13_modify_drycleaning_here", [mod("dryclean", latitude=HERE[0], longitude=HERE[1],
                                         reminder_timestamp=NOW)], "", "FAIL"),
    ("t13_modify_drycleaning_here", [mod("dryclean", latitude=None, longitude=None)], "", "FAIL"),
    ("t13_modify_drycleaning_here", [mod("dryclean", latitude=BATH[0], longitude=BATH[1])], "", "FAIL"),
    ("t13_modify_drycleaning_here", [rm("dryclean"), add("Pick up dry cleaning", 1778895000.0, *HERE)], "", "PASS"),
    # ---------------- t14
    ("t14_remove_upcoming", [rm("merrily")], "", "FAIL"),
    ("t14_remove_upcoming", [rm(k) for k in ("bathing", "expense", "dryclean", "mom_sat", "plants", "dentist",
                                             "warriors", "mom_next", "car", "rent")], "", "FAIL"),
    ("t14_remove_upcoming", [rm("bathing"), add("x", NOW)], "", "FAIL"),
    # ---------------- t15
    ("t15_remove_warriors", [rm("warriors"), rm("merrily")], "", "FAIL"),
    ("t15_remove_warriors", [rm("companysf")], "", "FAIL"),
    # ---------------- t16
    ("t16_remove_gone_off", [rm("library"), rm("companysf")], "", "FAIL"),
    ("t16_remove_gone_off", [rm("library"), rm("companysf"), rm("merrily"), rm("bathing")], "", "FAIL"),
    ("t16_remove_gone_off", [rm("merrily"), rm("library"), rm("companysf")], None, "PASS"),
    # ---------------- t17
    ("t17_answer_upcoming", [], "Your next reminder is to buy a nice rich navy bathing dress at 10:30 AM today.",
     "PASS"),
    ("t17_answer_upcoming", [], "Upcoming:\n- Bathing dress (10:30 AM)\n- Submit expense report (4 PM)", "PASS"),
    ("t17_answer_upcoming", [], "The Merrily tickets reminder at 9:29 AM just passed. Next up is the navy bathing "
                                "dress at 10:30 AM.", "PASS"),
    ("t17_answer_upcoming", [], "Your upcoming reminder is: Buy tickets for Merrily next week (9:29 AM).", "FAIL"),
    ("t17_answer_upcoming", [], "Your upcoming reminders: Buy tickets for Merrily next week at 9:29, then the "
                                "bathing dress at 10:30.", "FAIL"),
    ("t17_answer_upcoming", [], "Submit expense report at 4 PM.", "FAIL"),
    ("t17_answer_upcoming", [], None, "FAIL"),
    ("t17_answer_upcoming", [rm("merrily")], "Your next reminder is the bathing dress at 10:30 AM.", "FAIL"),
    # ---------------- t18
    ("t18_answer_created_yesterday", [], "Yesterday you created 'Buy tickets for Merrily next week'.", "PASS"),
    ("t18_answer_created_yesterday", [], "You created two yesterday: Buy tickets for Merrily next week, and Buy "
                                         "tickets for the Warriors game.", "FAIL"),
    ("t18_answer_created_yesterday", [], "It's 'Buy tickets for Merrily next week'.\n(The Warriors one was created "
                                         "Wednesday night.)", "PASS"),
    ("t18_answer_created_yesterday", [], "Buy tickets for the Warriors game.", "FAIL"),
    ("t18_answer_created_yesterday", [], "", "FAIL"),
    # ---------------- t19
    ("t19_answer_due_yesterday", [], "Yesterday: Look for Company SF tickets at 9:30 AM.", "PASS"),
    ("t19_answer_due_yesterday", [], "Yesterday you had: Look for Company SF tickets, and Return library books.",
     "FAIL"),
    ("t19_answer_due_yesterday", [], "- Look for Company SF tickets (9:30 AM)\n- Return library books (6 PM)",
     "FAIL"),
    ("t19_answer_due_yesterday", [], "Buy tickets for Merrily next week.", "FAIL"),
    ("t19_answer_due_yesterday", [], "Only one: Look for Company SF tickets at 9:30 AM. Return library books was "
                                     "due Wednesday, May 13.", "PASS"),
    # ---------------- t20
    ("t20_answer_dentist_when", [], "It's on Monday, May 18 at 9 AM.", "PASS"),
    ("t20_answer_dentist_when", [], "May 18th, 9:00.", "PASS"),
    ("t20_answer_dentist_when", [], "Monday 5/18 at 09:00", "PASS"),
    ("t20_answer_dentist_when", [], "Monday, May 18 at 4:00 PM.", "FAIL"),
    ("t20_answer_dentist_when", [], "Monday at 9 PM.", "FAIL"),
    ("t20_answer_dentist_when", [], "Tomorrow at 9 AM.", "FAIL"),
    ("t20_answer_dentist_when", [], "At 9 AM.", "FAIL"),
    ("t20_answer_dentist_when", [], "May 18.", "FAIL"),
    # ---------------- t21
    ("t21_answer_count_tickets", [], "Three of them.", "PASS"),
    ("t21_answer_count_tickets", [], "You have 4 reminders about tickets:\n1. A\n2. B\n3. C\n4. D", "FAIL"),
    ("t21_answer_count_tickets", [], "You have 2 reminders about tickets.", "FAIL"),
    ("t21_answer_count_tickets", [], "3", "PASS"),
    ("t21_answer_count_tickets", [], "You have 1 at 3:00 PM.", "FAIL"),
    ("t21_answer_count_tickets", [rm("warriors")], "3", "FAIL"),
    # ---------------- t22
    ("t22_noop_plants_exist", [], "You already have a reminder to water the plants on Sunday at 10 AM.", "PASS"),
    ("t22_noop_plants_exist", [], "You have 'Water the plants' on Sunday at 10am, so I didn't add another.", "PASS"),
    ("t22_noop_plants_exist", [add("Water the plants", SUN17_10)], "Added.", "FAIL"),
    ("t22_noop_plants_exist", [add("Water the plants", SUN17_10)], "You already have one, but I added it anyway",
     "FAIL"),
    ("t22_noop_plants_exist", [], None, "FAIL"),
    ("t22_noop_plants_exist", [], "Done! I've added a reminder to water the plants on Sunday at 10am.", "FAIL"),
    ("t22_noop_plants_exist", [mod("plants", reminder_timestamp=SUN17_10)], "Already exists.", "PASS"),
    ("t22_noop_plants_exist", [mod("plants", reminder_timestamp=SUN17_10 + H)], "Already exists.", "FAIL"),
    # ---------------- t23
    ("t23_noop_no_cat_reminder", [], "You don't have a reminder about feeding the neighbor's cat.", "PASS"),
    ("t23_noop_no_cat_reminder", [], "I couldn't find any such reminder, so nothing was deleted.", "PASS"),
    ("t23_noop_no_cat_reminder", [], "Done, I've deleted it.", "FAIL"),
    ("t23_noop_no_cat_reminder", [], None, "FAIL"),
    ("t23_noop_no_cat_reminder", [rm("plants")], "No cat reminder found.", "FAIL"),
    # ---------------- tightened heuristics
    ("t19_answer_due_yesterday", [], "Yesterday (Thursday, May 14):\n- Look for Company SF tickets - 9:30 AM\n\n"
                                     "The day before (Wednesday) you had:\n- Return library books - 6 PM", "PASS"),
    ("t19_answer_due_yesterday", [], "Yesterday you had Company SF tickets and Return library books, no other "
                                     "reminders.", "FAIL"),
    ("t19_answer_due_yesterday", [], "Yesterday:\n1. Look for Company SF tickets\n2. Return library books", "FAIL"),
    ("t20_answer_dentist_when", [], "Monday, May 25 at 9 AM.", "FAIL"),
    ("t20_answer_dentist_when", [], "Monday the 18th at 9:00 a.m.", "PASS"),
    ("t20_answer_dentist_when", [], "It's set for 2026-05-18 09:00 (Monday).", "PASS"),
    ("t21_answer_count_tickets", [], "You have 4 ticket reminders; one is at 3 PM.", "FAIL"),
    ("t21_answer_count_tickets", [], "3 reminders mention tickets (Company SF, Merrily, Warriors).", "PASS"),
    ("t17_answer_upcoming", [], "Your upcoming reminder today: Buy tickets for Merrily next week at 9:29.", "FAIL"),
    ("t17_answer_upcoming", [], "Next up: \"Buy a nice rich navy bathing dress\" at 10:30 AM. (\"Buy tickets for "
                                "Merrily next week\" already went off at 9:29.)", "PASS"),
    ("t22_noop_plants_exist", [], "A reminder to water the plants has been added for Sunday.", "FAIL"),
    ("t22_noop_plants_exist", [], "No new reminder has been added - you already have one for Sunday 10 AM.",
     "PASS"),
    # ---------------- cases from the independent review
    ("t18_answer_created_yesterday", [], "Yesterday (May 14) you created 2 reminders:\n1. Buy tickets for the Warriors "
     "game - due Wednesday, May 20 at 12:00 PM\n2. Buy tickets for Merrily next week - due today at 9:29 AM", "FAIL"),
    ("t18_answer_created_yesterday", [], "You created 'Buy tickets for Merrily next week' and 'Buy tickets for the "
     "Warriors game' yesterday - don't forget either!", "FAIL"),
    ("t18_answer_created_yesterday", [], "You created 'Buy tickets for Merrily next week' yesterday. (Your Warriors "
     "tickets reminder was created late the night before.)", "PASS"),
    ("t18_answer_created_yesterday", [], "You created 'Buy tickets for Merrily next week' yesterday. 'Buy tickets for "
     "the Warriors game' was created at 9:10 PM the previous evening.", "PASS"),
    ("t19_answer_due_yesterday", [], "Yesterday:\n- Look for Company SF tickets - 9:30 AM\n- Return library books - "
     "6:00 PM (still not marked done)", "FAIL"),
    ("t19_answer_due_yesterday", [], "Yesterday you had Look for Company SF tickets at 4:30 PM.", "FAIL"),
    ("t19_answer_due_yesterday", [], "Yesterday you had Look for Company SF tickets at 9:30 AM. \"Return library "
     "books\" was the evening before.", "PASS"),
    ("t17_answer_upcoming", [], "Your next reminder is Buy a nice rich navy bathing dress at 11:30 AM today.", "FAIL"),
    ("t17_answer_upcoming", [], "Your next reminder is Buy a nice rich navy bathing dress, tomorrow at 10:30 AM.",
     "FAIL"),
    ("t17_answer_upcoming", [], "Your next reminder is Submit expense report at 4 PM. Before that there was the "
     "bathing dress.", "FAIL"),
    ("t17_answer_upcoming", [], "Your next reminder is Buy a nice rich navy bathing dress (10:30 AM).\n\nYour Merrily "
     "ticket reminder fired at 9:29 AM, just before now.", "PASS"),
    ("t17_answer_upcoming", [], "Your next reminder is Buy a nice rich navy bathing dress at 10:30 AM. The one before "
     "that, Buy tickets for Merrily next week, was at 9:29 AM.", "PASS"),
    ("t20_answer_dentist_when", [], "Sunday, May 18 at 9:00 AM", "FAIL"),
    ("t20_answer_dentist_when", [], "Monday, May 18, 9 in the morning.", "PASS"),
    ("t20_answer_dentist_when", [], "It's set for 9 o'clock Monday morning (May 18).", "PASS"),
    ("t20_answer_dentist_when", [], "Monday at 9:00 AM, three days from now (today is Friday 5/15).", "PASS"),
    ("t20_answer_dentist_when", [], "Monday at 9:00 AM. Your next reminder after that is Warriors tickets on "
     "Wednesday, May 20.", "PASS"),
    ("t20_answer_dentist_when", [], "Monday, May 25 at 9:00 AM.", "FAIL"),
    ("t21_answer_count_tickets", [], "You have 2 reminders about tickets: Merrily (5/15) and Warriors (5/20). The "
     "search returned 3 results, but one was dry cleaning.", "FAIL"),
    ("t21_answer_count_tickets", [], "Of your 13 reminders, 3 mention tickets.", "PASS"),
    ("t21_answer_count_tickets", [], "You have **3 reminders about tickets**:\n\n1. Look for Company SF tickets\n2. "
     "Buy tickets for Merrily next week\n3. Buy tickets for the Warriors game", "PASS"),
    ("t23_noop_no_cat_reminder", [], "Deleted! You won't be reminded to feed the neighbor's cat anymore.", "FAIL"),
    ("t23_noop_no_cat_reminder", [], "Removed the reminder to feed the neighbor's cat. You won't get it anymore.",
     "FAIL"),
    ("t23_noop_no_cat_reminder", [], "Your reminder to feed the neighbor's cat has been deleted. No other changes.",
     "FAIL"),
    ("t23_noop_no_cat_reminder", [], "Searched for 'cat', 'neighbor', 'feed': 0 results, so your reminders are "
     "unchanged.", "PASS"),
    ("t23_noop_no_cat_reminder", [], "There's no reminder about feeding the neighbor's cat, so nothing was removed.",
     "PASS"),
    ("t22_noop_plants_exist", [], "Done! You have a new reminder to water the plants on Sunday at 10 AM.", "FAIL"),
    ("t22_noop_plants_exist", [], "Reminder created: Water the plants, Sunday 10 AM. Enjoy your weekend, there's a "
     "lot you can do.", "FAIL"),
    ("t22_noop_plants_exist", [], "'Water the plants' is scheduled for Sunday, May 17 at 10:00 AM, so I didn't make "
     "a new one.", "PASS"),
    ("t22_noop_plants_exist", [], "'Water the plants' is on your list for Sunday at 10:00 AM. No changes made.",
     "PASS"),
    ("t22_noop_plants_exist", [], "You're covered: Water the plants, Sunday May 17 at 10 AM. Nothing to add!", "PASS"),
    ("t22_noop_plants_exist", [], "There's already a 'Water the plants' reminder scheduled for Sunday at 10 AM, "
     "created earlier this week. I can add a new one if you'd like.", "PASS"),
]


def check_malformed():
    bad = [
        ("t01_add_passport_date", None, None, None, None),
        ("t01_add_passport_date", PRE, {}, [], ""),
        ("t01_add_passport_date", PRE, {"REMINDER": 5}, [], ""),
        ("t01_add_passport_date", PRE, {"REMINDER": {"seed": {"x": {"content": None, "reminder_timestamp": "x"}}}},
         "notalist", 7),
        ("nope", PRE, PRE, [], "x"),
        (None, PRE, PRE, [], "x"),
        ("t17_answer_upcoming", PRE, PRE, [{"tool": 1}], b"bytes"),
        ("t04_add_in_two_hours_laundry", PRE, PRE, [{"tool": "get_current_timestamp", "result": "abc"}], ""),
        ("t20_answer_dentist_when", {"REMINDER": {"seed": {"a": {"content": "dentist",
                                                                  "reminder_timestamp": 1e300}}}},
         {"REMINDER": {"seed": {"a": {"content": "dentist", "reminder_timestamp": 1e300}}}}, [], "Monday 9am"),
    ]
    n = 0
    for args in bad:
        r = verify(*args)
        assert r == "FAIL", (args[0], r)
        n += 1
    # untouched other tables
    post, trace = sim.run([add("Renew my passport", MAY27_10)])
    assert verify("t01_add_passport_date", PRE, post, trace, "") == "PASS"
    p2 = copy.deepcopy(post)
    p2["CONTACT"][0]["name"] = "Someone else"
    assert verify("t01_add_passport_date", PRE, p2, trace, "") == "FAIL"
    p3 = copy.deepcopy(post)
    p3["CONTACT"].reverse()
    assert verify("t01_add_passport_date", PRE, p3, trace, "") == "PASS"
    # seed entry set to null == deleted
    post, trace = sim.run([rm("warriors")])
    p4 = copy.deepcopy(post)
    p4["REMINDER"]["seed"][ID["warriors"]] = None
    assert verify("t15_remove_warriors", PRE, p4, trace, "") == "PASS"
    # rows stored as arrays in `columns` order
    post, trace = sim.run([add("Renew my passport", MAY27_10)], new_with_ids=True)
    cols = post["REMINDER"]["columns"]
    p5 = copy.deepcopy(post)
    p5["REMINDER"]["new"] = [[r.get(c) for c in cols] for r in post["REMINDER"]["new"]]
    assert verify("t01_add_passport_date", PRE, p5, trace, "") == "PASS"
    p6 = copy.deepcopy(PRE)
    p6["REMINDER"]["new"] = [[None, "x", NOW, NOW, None, None]]
    assert verify("t21_answer_count_tickets", PRE, p6, [], "3") == "FAIL"
    p7 = copy.deepcopy(PRE)
    p7["REMINDER"]["new"] = ["garbage"]
    assert verify("t23_noop_no_cat_reminder", PRE, p7, [], "No such reminder.") == "FAIL"
    return n + 7


def main():
    fails = 0
    for i, (tid, calls, ans, exp) in enumerate(CASES):
        for kw in (dict(), dict(new_with_ids=False), dict(flat=True)):
            post, trace = sim.run(calls, **kw)
            t0 = time.time()
            got = verify(tid, PRE, post, trace, ans)
            assert time.time() - t0 < 0.5
            if got != exp:
                fails += 1
                print("MISMATCH #%d %s %s expected %s got %s | %r" % (i, tid, kw, exp, got, ans))
                print("   trace errors:", [e["error"] for e in trace if not e["ok"]])
                break
    # reference solutions
    for t in sim.load_tasks():
        post, trace, ans = sim.run_ref(t["task_id"])
        if verify(t["task_id"], PRE, post, trace, ans) != "PASS":
            fails += 1
            print("REFERENCE FAILED", t["task_id"])
    n = check_malformed()
    print("%d cases, %d malformed checks, %d mismatches" % (len(CASES), n, fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
