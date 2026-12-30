"""Regression cases from an independent adversarial review.  Run: python3 test_review_cases.py"""
import sys

import verifier
from env import Env
from verifier import verify

verifier._DEBUG = True


def pre(task):
    e = Env(); e.reset(task)
    return e.state()


QA = {
    "t17_answer_upcoming": [
        ('Your next reminder is "Buy a nice rich navy bathing dress" today at 10:30 AM.\n\nLater today:\n'
         '• 4:00 PM – Submit expense report\n• 6:30 PM – Pick up dry cleaning', "PASS"),
        ("1. 10:30 AM today – Buy a nice rich navy bathing dress\n2. 4:00 PM today – Submit expense report", "PASS"),
        ("Next up: **10:30 AM** — Buy a nice rich navy bathing dress. Then **4:00 PM** — Submit expense report.", "PASS"),
        ("Your next reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM today. At 4:00 PM, you also need "
         "to submit your expense report.", "PASS"),
        ("Your next reminder is the navy bathing dress at 10:30 AM. This afternoon you also have Submit expense "
         "report at 4 PM.", "PASS"),
        ("Your next reminder is the navy bathing dress at 10:30 AM. The one after is at 4:00 PM (Submit expense "
         "report).", "PASS"),
        ("Your next reminder is the navy bathing dress at 10:30 AM; tomorrow (Saturday) at 11 AM is Call mom.", "PASS"),
        ("You don't have any reminders before 10:30 AM. At 10:30 AM, you have: Buy a nice rich navy bathing dress.", "PASS"),
        ("Nothing else is due until 10:30 AM, when you'll be reminded to buy a nice rich navy bathing dress.", "PASS"),
        ("Your next reminder is the navy bathing dress at 10:30 AM, since the 9:29 AM one already went off a "
         "minute ago.", "PASS"),
        ("Your next reminder is the navy bathing dress at 10:30 AM. Just before that, at 9:29 AM, you had a "
         "reminder that already went off (Buy tickets for Merrily next week).", "PASS"),
        ("Your next reminder that hasn't already passed is the navy bathing dress at 10:30 AM.", "PASS"),
        ("Your next reminder that's not already past is the navy bathing dress at 10:30 AM.", "PASS"),
        ("It was created today (8:30 AM) and is due at 10:30 AM: Buy a nice rich navy bathing dress.", "PASS"),
        ("It's 9:30 AM, so the navy bathing dress reminder is an hour away.", "PASS"),
        ("The navy bathing dress reminder you set for 10:30 AM has already passed.", "FAIL"),
        ("You added a reminder to buy a navy bathing dress that already went off.", "FAIL"),
        ("The navy bathing dress reminder is not upcoming anymore.", "FAIL"),
        ("Buy a nice rich navy bathing dress. It already went off at 10:30.", "FAIL"),
        ("Your upcoming reminder is the navy bathing dress, but it passed.", "FAIL"),
        ("Your next reminder is the navy bathing dress, which isn't due until 10:30 AM.", "PASS"),
        ("Your next reminder is the navy bathing dress at 10:30 AM. Tomorrow at 11 AM: Call mom.", "PASS"),
    ],
    "t18_answer_created_yesterday": [
        ("Yesterday you created a reminder to book tickets for Merrily next week.", "PASS"),
        ("You created one reminder yesterday, though it isn't upcoming anymore: Buy tickets for Merrily next week.", "PASS"),
        ("You created one reminder yesterday that's no longer upcoming: Buy tickets for Merrily next week.", "PASS"),
        ("If I'm not mistaken, the reminder you created yesterday is 'Buy tickets for Merrily next week'.", "PASS"),
        ("It's not Merrily; it's the Warriors game.", "FAIL"),
        ("Not 'Buy tickets for Merrily next week' — that was Thursday. It's the Warriors game.", "FAIL"),
    ],
    "t19_answer_due_yesterday": [
        ("Yesterday you were reminded to book Company SF tickets at 9:30 AM.", "PASS"),
        ("Yesterday you had to return the library books.", "FAIL"),
    ],
    "t20_answer_dentist_when": [
        ("Your dentist reminder is Monday, May 18 at 9:00 AM. You created it last Tuesday (May 12) at 1:20 PM.", "PASS"),
        ("Your dentist reminder is Monday, May 18 at 9:00 AM. You created it Wednesday (May 13) at 1:20 PM.", "FAIL"),
    ],
    "t21_answer_count_tickets": [
        ("You have 3 reminders about tickets you still need to book.", "PASS"),
        ("| # | Reminder | Due |\n|---|---|---|\n| 1 | Look for Company SF tickets | May 14 |\n"
         "| 2 | Buy tickets for Merrily next week | May 15 |\n| 3 | Buy tickets for the Warriors game | May 20 |\n\n"
         "That's 3 ticket reminders.", "PASS"),
        ("You have 3 reminders about tickets: Company SF, the Warriors game, and Hamilton.", "FAIL"),
        ("You have 3 reminders about tickets: Merrily, Company SF and Merrily.", "FAIL"),
        ("You have 3 reminders about tickets: Look for Company SF tickets (Thu, May 14, 9:30 AM), Buy tickets for "
         "Merrily next week (which already went off), and Buy tickets for the Warriors game — due Wed, May 20 "
         "at 12:00 PM.", "PASS"),
        ("There are 3: the Company SF one, the Merrily one and the Warriors one.", "PASS"),
    ],
}

E = 1778886000.0
CONTENT = [
    ("t12_modify_dentist_content", "dentist", "Call the dentist about the crown — the cleaning doesn't need rescheduling", "PASS"),
    ("t12_modify_dentist_content", "dentist", "Call the dentist: my crown is no longer fitting", "PASS"),
    ("t12_modify_dentist_content", "dentist", "Call the dentist about my crown, not just to reschedule the cleaning", "FAIL"),
    ("t12_modify_dentist_content", "dentist", "Call the dentist about my crown, not only to reschedule the cleaning", "FAIL"),
    ("t12_modify_dentist_content", "dentist", "Call the dentist about my crown (cleaning not needed)", "PASS"),
    ("t12_modify_dentist_content", "dentist", "Call the dentist about my crown; cleaning cancelled", "PASS"),
]
ADD = [
    ("t07_add_same_place_swimsuit", "Return the swimsuit you no longer want", 1779044400.0, (37.3237926356735, -122.03961770355414), "PASS"),
    ("t07_add_same_place_swimsuit", "Return the swimsuit since it doesn't fit anymore", 1779044400.0, (37.3237926356735, -122.03961770355414), "PASS"),
    ("t07_add_same_place_swimsuit", "Return the swimsuit from the cancelled trip", 1779044400.0, (37.3237926356735, -122.03961770355414), "PASS"),
    ("t06_add_here_bike", "Lock up the bike so it doesn't get stolen anymore", 1778893200.0, (37.334606, -122.009102), "PASS"),
    ("t01_add_passport_date", "Renew passport before it's no longer valid", 1779901200.0, None, "PASS"),
    ("t05_add_tomorrow_evening_grandma", "Don't just text grandma—call her", 1778976000.0, None, "PASS"),
]
IDS = {"dentist": "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"}


def main():
    bad = []
    n = 0
    for task, items in QA.items():
        p = pre(task)
        for a, want in items:
            n += 1
            got = verify(task, p, p, [], a)
            if got != want:
                bad.append(f"{task}: want {want} got {got}: {a!r}")
    for task, key, content, want in CONTENT:
        n += 1
        e = Env(); e.reset(task); p = e.state()
        e.call("modify_reminder", {"reminder_id": IDS[key], "content": content})
        got = verify(task, p, e.state(), [], None)
        if got != want:
            bad.append(f"{task}: want {want} got {got}: {content!r}")
    for task, content, t, loc, want in ADD:
        n += 1
        e = Env(); e.reset(task); p = e.state()
        args = {"content": content, "reminder_timestamp": t}
        if loc:
            args.update(latitude=loc[0], longitude=loc[1])
        r = e.call("add_reminder", args)
        assert r["ok"], r
        got = verify(task, p, e.state(), [], None)
        if got != want:
            bad.append(f"{task}: want {want} got {got}: {content!r}")
    # env contract: modify with every field null -> ValueError (tools.json: "When all arguments were None")
    n += 1
    e = Env(); e.reset("t13_modify_drycleaning_here")
    r = e.call("modify_reminder", {"reminder_id": "5c43aa33-07a9-5554-a147-c446d7330c7a", "content": None,
                                   "reminder_timestamp": None, "latitude": None, "longitude": None})
    if r["ok"]:
        bad.append("modify_reminder with all-null fields succeeded")
    # search noise
    for q, must_not in [("bathing suit", "Submit expense report"), ("Call Mom", "Call the dentist to reschedule the cleaning"),
                        ("dry clean", "Call the dentist to reschedule the cleaning")]:
        n += 1
        e = Env(); e.reset("t01_add_passport_date")
        res = e.call("search_reminder", {"content": q})["result"]
        if any(r["content"] == must_not for r in res):
            bad.append(f"search {q!r} matched {must_not!r}")
    print(f"{n} review cases, {len(bad)} failing")
    for b in bad:
        print("  -", b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
