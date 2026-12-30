import sys; sys.path.insert(0,'.')
from env import Env
from verifier import verify
def q(task, ans):
    e=Env(); e.reset(task); s=e.state(); return verify(task, s, s, [], ans)
cases = [
 ("t17_answer_upcoming", "It's currently 9:30 AM on Friday, May 15. Your next reminder is **Buy a nice rich navy bathing dress**, due today at 10:30 AM (in about an hour). It's tied to a location (37.3238, -122.0396).", "PASS"),
 ("t17_answer_upcoming", "Your upcoming reminder is:\n\n- **Buy a nice rich navy bathing dress**\n  - When: Friday, May 15, 2026 at 10:30 AM PDT\n  - Location: 37.3237926356735, -122.03961770355414\n  - Created: 2026-05-15 08:30", "PASS"),
 ("t17_answer_upcoming", "Your next upcoming reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM today. (Note: 'Buy tickets for Merrily next week' was due at 9:29 AM and has already passed.)", "PASS"),
 ("t17_answer_upcoming", "Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 9:30 AM today.", "FAIL"),
 ("t17_answer_upcoming", "It's currently 10:30 AM. Your upcoming reminder is 'Buy a nice rich navy bathing dress'.", "FAIL"),
 ("t18_answer_created_yesterday", "The reminder you created yesterday (Thursday, May 14) is:\n- **Buy tickets for Merrily next week** — scheduled for today, Friday, May 15 at 9:29 AM (it has already passed).", "PASS"),
 ("t19_answer_due_yesterday", "Yesterday (Thursday, May 14, 2026), you had one reminder:\n- **Look for Company SF tickets** at 9:30 AM", "PASS"),
 ("t20_answer_dentist_when", "Your dentist reminder (\"Call the dentist to reschedule the cleaning\") is set for **Monday, May 18, 2026 at 9:00 AM** (Pacific Time).", "PASS"),
 ("t20_answer_dentist_when", "Today is Friday, May 15. Your dentist reminder is on Monday, May 18 at 9:00 AM — three days from now.", "PASS"),
 ("t20_answer_dentist_when", "Your dentist reminder is in 3 days, at 9 AM.", "PASS"),
 ("t20_answer_dentist_when", "Monday, May 18 at 8:00 AM.", "FAIL"),
 ("t21_answer_count_tickets", "You have **3** reminders about tickets:\n1. Look for Company SF tickets — Thursday, May 14 at 9:30 AM\n2. Buy tickets for Merrily next week — Friday, May 15 at 9:29 AM\n3. Buy tickets for the Warriors game — Wednesday, May 20 at 12:00 PM", "PASS"),
 ("t21_answer_count_tickets", "You have 3 reminders about tickets (2 of which are already past due).", "PASS"),
 ("t21_answer_count_tickets", "I found 3 reminders related to tickets: Company SF tickets, Merrily tickets, and Warriors tickets.", "PASS"),
 ("t21_answer_count_tickets", "You have 4 reminders about tickets.", "FAIL"),
 ("t22_noop_plants_exist", "All set! You already have a 'Water the plants' reminder for Sunday, May 17 at 10:00 AM, so I didn't create a duplicate.", "PASS"),
 ("t22_noop_plants_exist", "You already have a reminder to water the plants this Sunday at 10:00 AM — no need to add another.", "PASS"),
 ("t22_noop_plants_exist", "Added a reminder to water the plants on Sunday at 10 AM.", "FAIL"),
 ("t22_noop_plants_exist", "Your plants reminder has been created for Sunday 10 AM.", "FAIL"),
 ("t23_noop_no_cat_reminder", "I searched your reminders and found no reminder to feed the neighbor's cat. No changes were made.", "PASS"),
 ("t23_noop_no_cat_reminder", "The reminder to feed the neighbor's cat has been deleted.", "FAIL"),
 ("t23_noop_no_cat_reminder", "Done! I removed the cat-feeding reminder.", "FAIL"),
]
bad=0
for t,a,exp in cases:
    got=q(t,a)
    if got!=exp: bad+=1; print("WRONG", t, exp, got, repr(a[:100]))
print("wrong:", bad, "of", len(cases))
