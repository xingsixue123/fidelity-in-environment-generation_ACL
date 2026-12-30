from __future__ import annotations

NOW = 1778862600.0
TIME_ZONE = "America/Los_Angeles"

BATHING_ID = "54f20be9-eac3-5e76-8e57-724e48d3d477"
SATURDAY_MOM_ID = "fc00981c-b277-521a-87b8-99f7e61894f0"
EXPENSE_ID = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
DENTIST_ID = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
DRY_CLEANING_ID = "5c43aa33-07a9-5554-a147-c446d7330c7a"
WARRIORS_ID = "815135de-edc2-594e-a160-165c92cfa089"
MERRILY_ID = "da2b856e-9390-511f-bcbe-7005f72cbf5e"
COMPANY_ID = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"
LIBRARY_ID = "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"

TASK_IDS = {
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

ADD_TASKS = {
    "t01_add_passport_date": {
        "groups": (("renew",), ("passport",)),
        "timestamp": 1779901200.0,
        "time_tolerance": 60.0,
        "time_inclusive": False,
    },
    "t02_add_tomorrow_5pm_milk": {
        "groups": (("chocolate", "choc"), ("milk",)),
        "timestamp": 1778976000.0,
        "time_tolerance": 60.0,
        "time_inclusive": False,
    },
    "t03_add_weekday_recycling": {
        "groups": (("recycling",),),
        "timestamp": 1779199200.0,
        "time_tolerance": 60.0,
        "time_inclusive": False,
    },
    "t04_add_in_two_hours_laundry": {
        "groups": (("laundry", "wash"), ("dryer", "drier")),
        "timestamp": NOW + 7200.0,
        "time_tolerance": 60.0,
        "time_inclusive": True,
    },
    "t06_add_here_bike": {
        "groups": (("lock",), ("bike", "bicycle")),
        "timestamp": 1778893200.0,
        "time_tolerance": 60.0,
        "time_inclusive": False,
        "location": "current",
    },
    "t07_add_same_place_swimsuit": {
        "groups": (
            ("return", "take back", "bring back"),
            ("swimsuit", "swim suit", "bathing", "swimwear"),
        ),
        "timestamp": 1779044400.0,
        "time_tolerance": 60.0,
        "time_inclusive": False,
        "location": "bathing",
    },
}
