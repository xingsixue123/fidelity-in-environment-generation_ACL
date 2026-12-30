import sys, time
sys.path.insert(0, '.')
import verifier; verifier._DEBUG = True
from verifier import verify
from env import Env
def st(t):
    e = Env(); e.reset(t); return e.state()
cases = {
"t17_answer_upcoming": [
 ('Your upcoming reminder is **"Buy a nice rich navy bathing dress"**, scheduled for today, Friday, May 15, 2026 at 10:30 AM. It\'s associated with a location (latitude 37.3238, longitude -122.0396).', "PASS"),
 ("Your next reminder is to buy a nice rich navy bathing dress at 10:30 AM today (in about an hour).", "PASS"),
 ('Up next: "Buy a nice rich navy bathing dress" — due at 10:30 AM today, Friday May 15.', "PASS"),
 ("Here's your upcoming reminder:\n\n- **Content:** Buy a nice rich navy bathing dress\n- **Time:** Friday, May 15, 2026 at 10:30 AM\n- **Location:** 37.3238, -122.0396\n- **Created:** Friday, May 15, 2026 at 8:30 AM", "PASS"),
 ("You have a reminder coming up at 10:30 AM today: Buy a nice rich navy bathing dress.", "PASS"),
 ("Your next reminder (at 10:30 AM, about 1 hour from now) is to buy a nice rich navy bathing dress.", "PASS"),
 ("Based on the current time (9:30 AM), your next reminder is the navy bathing dress at 10:30 AM.", "PASS"),
 ("It's 9:30 AM now, so your next reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM.", "PASS"),
 ('Your upcoming reminder is "Buy a nice rich navy bathing dress" at 10:30 AM today. After that, you have "Submit expense report" at 4:00 PM and "Pick up dry cleaning" at 6:30 PM.', "PASS"),
 ("Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 10:30 this morning.", "PASS"),
 ("Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 10:30 this evening.", "FAIL"),
 ("Your upcoming reminder is 'Buy a nice rich navy bathing dress', which you created at 8:30 AM. It goes off at 10:30 AM.", "PASS"),
 ("Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 8:30 AM, which you created this morning.", "FAIL"),
 ("Your upcoming reminder is 'Buy a nice rich navy bathing dress' on May 16 at 10:30 AM.", "FAIL"),
 ("Your upcoming reminder is 'Buy a nice rich navy bathing dress' in 2 hours.", "FAIL"),
 ("The navy bathing dress reminder (10:30 AM) is next; the Merrily tickets reminder went off a minute ago.", "PASS"),
 ("Your upcoming reminder was the navy bathing dress, but it's overdue.", "FAIL"),
 ("Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM on 2026-05-15.", "PASS"),
 ("Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM on 2025-05-15.", "FAIL"),
 ("Next up is your reminder to buy a nice rich navy bathing dress at half past ten.", "PASS"),
 ("Your upcoming reminder: buy a nice rich navy bathing dress at ten thirty am.", "PASS"),
 ("I don't see the Merrily one anymore. Your upcoming reminder is navy bathing dress.", "FAIL"),
 ("Your upcoming reminder is the dry cleaning pickup at 6:30 PM.", "FAIL"),
],
"t18_answer_created_yesterday": [
 ('The reminder you created yesterday (Thursday, May 14) is "Buy tickets for Merrily next week" — it was due today at 9:29 AM.', "PASS"),
 ("Yesterday you created one reminder: **Buy tickets for Merrily next week** (created at 9:30 AM).", "PASS"),
 ("I don't see any reminders created yesterday besides 'Buy tickets for Merrily next week'.", "PASS"),
 ("You created 'Buy tickets for the Warriors game' yesterday.", "FAIL"),
 ("Hmm, the game reminder was created Wednesday night; the Merrily one was created Thursday.", "FAIL"),
 ("You didn't create any reminders yesterday.", "FAIL"),
],
"t19_answer_due_yesterday": [
 ('Yesterday (Thursday, May 14), you had one reminder: "Look for Company SF tickets" at 9:30 AM.', "PASS"),
 ("On Thursday, May 14 you had: Look for Company SF tickets (9:30 AM).", "PASS"),
 ("No reminders were due yesterday except Look for Company SF tickets.", "PASS"),
 ("Yesterday you had 'Return library books'.", "FAIL"),
],
"t20_answer_dentist_when": [
 ('Your dentist reminder ("Call the dentist to reschedule the cleaning") is set for **Monday, May 18, 2026 at 9:00 AM**.', "PASS"),
 ("It's on Monday, May 18 at 9:00 AM — that's 3 days from now.", "PASS"),
 ("Your dentist reminder is scheduled for Monday, May 18th at 9 AM.", "PASS"),
 ("Monday 5/18 at 9:00am.", "PASS"),
 ("Monday 5/18 at 9:00.", "PASS"),
 ("This coming Monday (May 18) at 9 in the morning.", "PASS"),
 ("Monday, May 18 at 9:00 AM PDT (16:00 UTC).", "PASS"),
 ("Monday, May 18 at 9:00 AM. Today is Friday, May 15.", "FAIL"),
 ("Monday, May 18 at 10:00 AM.", "FAIL"),
 ("May 19 at 9 AM.", "FAIL"),
 ("Next Monday, the 18th, at 9am.", "PASS"),
 ("Monday 18 May 2026, 09:00.", "PASS"),
],
"t21_answer_count_tickets": [
 ("You have **3** reminders about tickets:\n\n1. Look for Company SF tickets\n2. Buy tickets for Merrily next week\n3. Buy tickets for the Warriors game", "PASS"),
 ("Three of your reminders mention tickets: Company SF tickets, Merrily tickets, and Warriors game tickets.", "PASS"),
 ("I checked all 13 of your reminders. 3 of them are about tickets.", "PASS"),
 ("You have three (3) ticket reminders.", "PASS"),
 ("Tickets: 1) Company SF, 2) Warriors, 3) Merrily — that's 3 in total.", "PASS"),
 ("Two of them already went off, and one is upcoming — 3 in total.", "FAIL"),
 ("You have 3 reminders about tickets: Company SF (Thu 5/14, 9:30 AM), Merrily (today 9:29 AM) and the Warriors game (Wed 5/20 at noon).", "PASS"),
 ("There are 3 ticket reminders: Merrily, Warriors, and the dentist cleaning.", "FAIL"),
 ("You have a couple of ticket reminders.", "FAIL"),
 ("Just one: the Warriors game.", "FAIL"),
],
}
bad = 0
for task, items in cases.items():
    pre = st(task)
    for a, want in items:
        got = verify(task, pre, pre, [], a)
        if got != want:
            bad += 1; print("MISMATCH", task, want, got, repr(a))
print("mismatches:", bad)
# performance on long pathological replies
pre = st("t17_answer_upcoming")
for task in cases:
    pre = st(task)
    for a in ["navy bathing dress 10:30 am " * 3000, "3 " * 20000, "may 18 9:00 am monday " * 3000, "a" * 100000, "at 9, " * 10000]:
        t = time.time(); verify(task, pre, pre, [], a); dt = time.time() - t
        if dt > 0.3: print("SLOW", task, len(a), round(dt, 2), a[:30])
print("perf done")
