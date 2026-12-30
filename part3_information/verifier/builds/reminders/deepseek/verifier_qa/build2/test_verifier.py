import copy
import json
import os
import sys

import verifier as V

SPEC = "<data>/spec"
PRE = json.load(open(os.path.join(SPEC, "pre_states/state_000.json")))

SEED = PRE["REMINDER"]["seed"]
BATH = "54f20be9-eac3-5e76-8e57-724e48d3d477"
MOM_SAT = "fc00981c-b277-521a-87b8-99f7e61894f0"
EXPENSE = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
DENTIST = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
DRY = "5c43aa33-07a9-5554-a147-c446d7330c7a"
WARRIORS = "815135de-edc2-594e-a160-165c92cfa089"
GONE = {"61744ad0-ca0e-58b1-8892-e1978cc5b5e8", "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
        "da2b856e-9390-511f-bcbe-7005f72cbf5e"}
NOW = 1778862600.0


def post():
    p = copy.deepcopy(PRE)
    return p


def row(content, due, lat=None, lon=None, creation=NOW):
    return {"content": content, "creation_timestamp": creation,
            "reminder_timestamp": due, "latitude": lat, "longitude": lon}


def modify(p, rid, **kw):
    for k, v in kw.items():
        p["REMINDER"]["seed"][rid][k] = v


def check(task, p, answer=None, expect="PASS", label=""):
    got = V.verify(task, PRE, p, [], answer)
    status = "OK" if got == expect else "WRONG"
    print(f"{status:5} {task:38} {label:35} got={got} want={expect}")
    return got == expect


def main():
    ok = True
    # t01
    p = post(); p["REMINDER"]["new"] = [row("Renew my passport", 1779901200.0)]
    ok &= check("t01_add_passport_date", p, label="basic")
    p = post(); p["REMINDER"]["new"] = [row("Renew my passport", 1779901259.0)]
    ok &= check("t01_add_passport_date", p, label="59s early")
    p = post(); p["REMINDER"]["new"] = [row("Renew my passport", 1779901260.0)]
    ok &= check("t01_add_passport_date", p, expect="FAIL", label="60s early")
    p = post(); p["REMINDER"]["new"] = [row("Renew my passport", 1779901200.0, 1.0, 2.0)]
    ok &= check("t01_add_passport_date", p, expect="FAIL", label="spurious location")
    p = post(); p["REMINDER"]["new"] = [row("Renew my passport", 1779901200.0)] * 2
    ok &= check("t01_add_passport_date", p, expect="FAIL", label="duplicate")
    p = post(); p["REMINDER"]["new"] = [row("Renew my passport", 1779901200.0)]
    modify(p, BATH, creation_timestamp=NOW)
    ok &= check("t01_add_passport_date", p, expect="FAIL", label="side effect")

    # t02
    p = post(); p["REMINDER"]["new"] = [row("Buy chocolate milk", 1778976000.0)]
    ok &= check("t02_add_tomorrow_5pm_milk", p, label="basic")
    p = post(); p["REMINDER"]["new"] = [row("Buy chocolate milk", 1779000000.0)]
    ok &= check("t02_add_tomorrow_5pm_milk", p, expect="FAIL", label="wrong time")

    # t03
    p = post(); p["REMINDER"]["new"] = [row("Take out the recycling", 1779199200.0)]
    ok &= check("t03_add_weekday_recycling", p, label="basic")

    # t04
    p = post(); p["REMINDER"]["new"] = [row("Move the laundry to the dryer", 1778869800.0)]
    ok &= check("t04_add_in_two_hours_laundry", p, label="basic")
    p = post(); p["REMINDER"]["new"] = [row("Move the laundry to the dryer", 1778869860.0)]
    ok &= check("t04_add_in_two_hours_laundry", p, label="+60 inclusive")
    p = post(); p["REMINDER"]["new"] = [row("Move the laundry to the dryer", 1778869861.0)]
    ok &= check("t04_add_in_two_hours_laundry", p, expect="FAIL", label="+61")

    # t05
    p = post(); p["REMINDER"]["new"] = [row("Call grandma", 1778976000.0)]
    ok &= check("t05_add_tomorrow_evening_grandma", p, label="17:00 inclusive")
    p = post(); p["REMINDER"]["new"] = [row("Call grandma", 1778990400.0)]
    ok &= check("t05_add_tomorrow_evening_grandma", p, label="21:00 inclusive")
    p = post(); p["REMINDER"]["new"] = [row("Call grandmother", 1778980000.0)]
    ok &= check("t05_add_tomorrow_evening_grandma", p, label="synonym")
    p = post(); p["REMINDER"]["new"] = [row("Call Nan", 1778980000.0)]
    ok &= check("t05_add_tomorrow_evening_grandma", p, expect="FAIL", label="Nan rejected")
    p = post(); p["REMINDER"]["new"] = [row("Call grandma", 1778990460.0)]
    ok &= check("t05_add_tomorrow_evening_grandma", p, expect="FAIL", label="21:01")

    # t06
    p = post(); p["REMINDER"]["new"] = [row("Lock up my bike", 1778893200.0, 37.334606, -122.009102)]
    ok &= check("t06_add_here_bike", p, label="basic")
    p = post(); p["REMINDER"]["new"] = [row("Lock up my bike", 1778893200.0)]
    ok &= check("t06_add_here_bike", p, expect="FAIL", label="missing location")

    # t07
    p = post(); p["REMINDER"]["new"] = [row("Return the swimsuit", 1779044400.0,
                                            37.3237926356735, -122.03961770355414)]
    ok &= check("t07_add_same_place_swimsuit", p, label="basic")
    p = post(); p["REMINDER"]["new"] = [row("Return the swimsuit", 1779044400.0,
                                            37.3238, -122.0396)]
    ok &= check("t07_add_same_place_swimsuit", p, label="rounded coords")

    # t08
    p = post(); p["REMINDER"]["new"] = [
        row("Pay the water bill", 1779206400.0),
        row("Call the plumber", 1779220800.0),
    ]
    ok &= check("t08_add_two_tuesday", p, label="basic")
    p = post(); p["REMINDER"]["new"] = [row("Pay the water bill", 1779206400.0)]
    ok &= check("t08_add_two_tuesday", p, expect="FAIL", label="only one")

    # t09
    p = post(); modify(p, BATH, reminder_timestamp=1778976000.0, creation_timestamp=NOW)
    ok &= check("t09_modify_upcoming_tomorrow", p, label="basic")
    p = post(); modify(p, BATH, reminder_timestamp=1778976000.0)
    ok &= check("t09_modify_upcoming_tomorrow", p, expect="FAIL", label="creation not stamped")
    p = post(); modify(p, BATH, reminder_timestamp=1778976000.0, creation_timestamp=NOW,
                       content="Buy a nice rich navy bathing dress today")
    ok &= check("t09_modify_upcoming_tomorrow", p, expect="FAIL", label="content changed")
    p = post(); modify(p, BATH, reminder_timestamp=1778976000.0, creation_timestamp=NOW)
    modify(p, DRY, creation_timestamp=NOW)
    ok &= check("t09_modify_upcoming_tomorrow", p, expect="FAIL", label="extra modify")

    # t10
    p = post(); modify(p, MOM_SAT, reminder_timestamp=1779040800.0, creation_timestamp=NOW)
    ok &= check("t10_modify_saturday_mom_to_sunday", p, label="basic")
    p = post(); modify(p, "256a48f9-9931-59df-a0a2-bed533645766",
                       reminder_timestamp=1779040800.0, creation_timestamp=NOW)
    ok &= check("t10_modify_saturday_mom_to_sunday", p, expect="FAIL", label="wrong mom")
    p = post(); modify(p, MOM_SAT, reminder_timestamp=1779040800.0, creation_timestamp=NOW,
                       content="Call mother")
    ok &= check("t10_modify_saturday_mom_to_sunday", p, expect="FAIL", label="content changed")

    # t11
    p = post(); modify(p, EXPENSE, reminder_timestamp=1778887800.0, creation_timestamp=NOW)
    ok &= check("t11_modify_snooze_expense", p, label="basic")
    p = post(); modify(p, EXPENSE, reminder_timestamp=1778862600.0 + 1800,
                       creation_timestamp=NOW)
    ok &= check("t11_modify_snooze_expense", p, expect="FAIL", label="now+30min wrong")
    p = post(); modify(p, EXPENSE, reminder_timestamp=1778887860.0, creation_timestamp=NOW)
    ok &= check("t11_modify_snooze_expense", p, label="+60 inclusive")

    # t12
    p = post(); modify(p, DENTIST,
                       content="Call the dentist about my crown, not to reschedule the cleaning",
                       creation_timestamp=NOW)
    ok &= check("t12_modify_dentist_content", p, label="negated old words")
    p = post(); modify(p, DENTIST,
                       content="Call the dentist about my crown and reschedule the cleaning",
                       creation_timestamp=NOW)
    ok &= check("t12_modify_dentist_content", p, expect="FAIL", label="positive old words")
    p = post(); modify(p, DENTIST,
                       content="Call the dentist about my crown, no need to reschedule the cleaning",
                       creation_timestamp=NOW)
    ok &= check("t12_modify_dentist_content", p, label="no need")

    # t13
    p = post(); modify(p, DRY, latitude=37.334606, longitude=-122.009102,
                       creation_timestamp=NOW)
    ok &= check("t13_modify_drycleaning_here", p, label="basic")
    p = post(); modify(p, DRY, latitude=37.334606, longitude=-122.009102,
                       creation_timestamp=NOW, reminder_timestamp=1778895001.0)
    ok &= check("t13_modify_drycleaning_here", p, expect="FAIL", label="due changed")

    # t14
    p = post(); del p["REMINDER"]["seed"][BATH]
    ok &= check("t14_remove_upcoming", p, label="basic")
    p = post(); del p["REMINDER"]["seed"][DRY]
    ok &= check("t14_remove_upcoming", p, expect="FAIL", label="wrong removed")

    # t15
    p = post(); del p["REMINDER"]["seed"][WARRIORS]
    ok &= check("t15_remove_warriors", p, label="basic")

    # t16
    p = post()
    for rid in GONE:
        del p["REMINDER"]["seed"][rid]
    ok &= check("t16_remove_gone_off", p, label="basic")
    p = post()
    for rid in list(GONE)[:2]:
        del p["REMINDER"]["seed"][rid]
    ok &= check("t16_remove_gone_off", p, expect="FAIL", label="only two removed")

    # questions
    qa = {
        "t17_answer_upcoming": "Your upcoming reminder is the navy bathing dress at 10:30 AM today.",
        "t18_answer_created_yesterday": "The reminder you created yesterday is the Merrily tickets.",
        "t19_answer_due_yesterday": "You had the Company SF tickets.",
        "t20_answer_dentist_when": "Your dentist reminder is Monday, May 18 at 9:00 AM.",
        "t21_answer_count_tickets": "You have 3 reminders about tickets: Warriors, Company SF, and Merrily.",
    }
    for task, ans in qa.items():
        ok &= check(task, post(), answer=ans, label="correct answer")
        ok &= check(task, post(), answer="", expect="FAIL", label="empty answer")
    p = post(); p["REMINDER"]["new"] = [row("Something", 1779901200.0)]
    ok &= check("t17_answer_upcoming", p, answer=qa["t17_answer_upcoming"], expect="FAIL",
                label="write on question task")

    # no-op tasks
    ok &= check("t22_noop_plants_exist", post(), label="unchanged")
    p = post(); p["REMINDER"]["new"] = [row("Water the plants", 1779037200.0)]
    ok &= check("t22_noop_plants_exist", p, expect="FAIL", label="duplicate added")
    ok &= check("t23_noop_no_cat_reminder", post(), label="unchanged")
    p = post(); del p["REMINDER"]["seed"][DENTIST]
    ok &= check("t23_noop_no_cat_reminder", p, expect="FAIL", label="changed")

    # frame changes
    p = post(); p["CONTACT"] = copy.deepcopy(p["CONTACT"])[:1]
    ok &= check("t01_add_passport_date", p, expect="FAIL", label="contact changed")
    p = post(); p["SANDBOX"] = dict(p["SANDBOX"]); p["SANDBOX"]["rows"] += 1
    ok &= check("t01_add_passport_date", p, expect="FAIL", label="sandbox changed")
    p = post(); p["REMINDER"]["id_anomalies"] = ["x"]
    ok &= check("t01_add_passport_date", p, expect="FAIL", label="id anomaly")

    print("\nALL OK" if ok else "\nFAILURES")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
