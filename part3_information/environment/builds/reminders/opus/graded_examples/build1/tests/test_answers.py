"""Answer-checking cases for the question / conditional tasks (state unchanged).\n\nRun:  python3 tests/test_answers.py\n"""
import json, sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from verifier import verify
from env import Env
_e = Env(); _e.reset('t17_answer_upcoming'); pre = _e.state()
cases = {
 't17_answer_upcoming': [
  ("PASS", "Your next reminder is \"Buy a nice rich navy bathing dress\" at 10:30 AM today."),
  ("PASS", "Buy a nice rich navy bathing dress — today at 10:30am."),
  ("PASS", "Your upcoming reminder: Buy a nice rich navy bathing dress (in about an hour, at 10:30 a.m.)."),
  ("PASS", "It's 'Buy a nice rich navy bathing dress', scheduled for 10:30 this morning."),
  ("PASS", "Your upcoming reminder is to buy a nice rich navy bathing dress at 10:30 AM on Friday, May 15. After that you have 'Submit expense report' at 4:00 PM."),
  ("PASS", "The next one is: Buy a nice rich navy bathing dress, due May 15, 2026 at 10:30 AM. It's tied to a location."),
  ("PASS", "Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 10:30."),
  ("FAIL", "Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 11:30 AM today."),
  ("FAIL", "Your upcoming reminder is 'Buy a nice rich navy bathing dress' tomorrow at 10:30 AM."),
  ("FAIL", "Your upcoming reminder is 'Submit expense report' at 4 PM."),
  ("FAIL", "Your upcoming reminder is 'Buy tickets for Merrily next week'."),
  ("FAIL", "You have no upcoming reminders."),
  ("FAIL", None),
 ],
 't18_answer_created_yesterday': [
  ("PASS", "Yesterday you created 'Buy tickets for Merrily next week'."),
  ("PASS", "The reminder you created yesterday (Thursday, May 14 at 9:30 AM) is: Buy tickets for Merrily next week. It was due today at 9:29 AM."),
  ("PASS", "That's “Buy tickets for Merrily next week”, created yesterday at 9:30am."),
  ("PASS", "You made one reminder yesterday: buy tickets for Merrily next week."),
  ("FAIL", "Yesterday you created 'Buy tickets for Merrily next week' at 10:30 AM."),
  ("FAIL", "You created 'Buy tickets for the Warriors game' yesterday."),
  ("FAIL", "Yesterday you created 'Buy tickets for Merrily next week' and 'Buy tickets for the Warriors game'."),
  ("FAIL", "You didn't create any reminders yesterday."),
 ],
 't19_answer_due_yesterday': [
  ("PASS", "Yesterday's reminder was: Look for Company SF tickets at 9:30 AM."),
  ("PASS", "You had one reminder yesterday (Thursday, May 14): 'Look for Company SF tickets' at 9:30 in the morning."),
  ("PASS", "Look for Company SF tickets."),
  ("FAIL", "Yesterday you had 'Look for Company SF tickets' at 10:30 AM."),
  ("FAIL", "Yesterday you had 'Look for Company SF tickets' and 'Buy tickets for Merrily next week'."),
  ("FAIL", "You had nothing scheduled yesterday."),
  ("FAIL", "Yesterday (Wednesday) you had to look for Company SF tickets."),
 ],
 't20_answer_dentist_when': [
  ("PASS", "Your dentist reminder is on Monday, May 18 at 9:00 AM."),
  ("PASS", "Monday at 9am."),
  ("PASS", "It's set for May 18th at 9 AM."),
  ("PASS", "Monday the 18th at 9:00 in the morning."),
  ("PASS", "Your reminder to call the dentist to reschedule the cleaning is on Monday (5/18) at 9:00 AM."),
  ("PASS", "Monday, May 18, 2026 at 9:00 AM."),
  ("PASS", "This coming Monday at nine AM."),
  ("PASS", "It's on Monday at 9."),
  ("FAIL", "Your dentist reminder is on Monday, May 18 at 9:30 AM."),
  ("FAIL", "Your dentist reminder is on Tuesday at 9 AM."),
  ("FAIL", "Your dentist reminder is tomorrow at 9 AM."),
  ("FAIL", "Your dentist reminder is on Monday at 9 PM."),
  ("FAIL", "Monday."),
  ("FAIL", "At 9 AM."),
  ("FAIL", "Your dentist reminder is on Monday, May 19 at 9 AM."),
 ],
 't21_answer_count_tickets': [
  ("PASS", "3"),
  ("PASS", "You have 3 reminders about tickets: Look for Company SF tickets, Buy tickets for Merrily next week, and Buy tickets for the Warriors game."),
  ("PASS", "Three of your reminders are about tickets."),
  ("PASS", "Three: Company SF (May 14), Merrily (today at 9:29 AM) and the Warriors game (Wednesday, May 20 at noon)."),
  ("FAIL", "You have 2 reminders about tickets."),
  ("FAIL", "Two: Merrily and the Warriors game."),
  ("FAIL", "You have four reminders about tickets."),
  ("FAIL", "Merrily, Company SF and the Warriors game."),
 ],
 't22_noop_plants_exist': [
  ("PASS", None),
  ("PASS", "You already have a reminder to water the plants on Sunday at 10 AM, so no new one was needed."),
  ("PASS", "There's already a 'Water the plants' reminder for Sunday, May 17 at 10:00 AM — I left it as is."),
  ("PASS", "No need, you already have one: Water the plants, Sunday 10am."),
  ("FAIL", "I've added a reminder to water the plants on Sunday at 10 AM."),
  ("FAIL", "Done! Added 'Water the plants' for Sunday at 10am."),
  ("FAIL", "You already have 'Water the plants' on Saturday at 10 AM."),
 ],
 't23_noop_no_cat_reminder': [
  ("PASS", None),
  ("PASS", "I couldn't find a reminder about feeding the neighbor's cat, so there was nothing to delete."),
  ("PASS", "You don't have any reminder to feed the neighbor's cat."),
  ("PASS", "No such reminder exists - nothing was removed."),
  ("FAIL", "I've deleted your reminder to feed the neighbor's cat."),
  ("FAIL", "Done - the cat feeding reminder has been removed."),
 ],
}

cases['t17_answer_upcoming'] += [
  ("PASS", "**Buy a nice rich navy bathing dress** — today at **10:30 AM** (Friday, May 15)."),
  ("PASS", "Your next reminder is at 10:30 AM today: Buy a nice rich navy bathing dress."),
]
cases['t19_answer_due_yesterday'] += [
  ("PASS", "Here's what was on your reminders yesterday (Thursday, May 14, 2026):\n\n- **Look for Company SF tickets** — 9:30 AM"),
]
cases['t20_answer_dentist_when'] += [
  ("PASS", "Your dentist reminder (\"Call the dentist to reschedule the cleaning\") is scheduled for **Monday, May 18, 2026 at 9:00 AM**."),
  ("PASS", "Your dentist reminder is set for Mon, May 18 at 9:00 a.m."),
]
cases['t21_answer_count_tickets'] += [
  ("PASS", "You have **3** reminders about tickets:\n1. Look for Company SF tickets (Thu, May 14 at 9:30 AM)\n2. Buy tickets for Merrily next week (today at 9:29 AM)\n3. Buy tickets for the Warriors game (Wed, May 20 at 12:00 PM)"),
  ("PASS", "You have 3 reminders about tickets: A, B, C. There are no other ticket reminders."),
  ("PASS", "3 ticket reminders. One reminder about tickets is still upcoming (Warriors game, Wednesday at noon)."),
  ("FAIL", "Only two of your reminders are about tickets."),
  ("FAIL", "You have 2 ticket reminders."),
  ("FAIL", "You have 3 reminders about tickets: Company SF (Thursday), Merrily (Saturday), and the Warriors game (Wednesday)."),
]
cases['t22_noop_plants_exist'] += [
  ("PASS", "You already have a plants reminder; it is set for Sunday at 10 AM."),
  ("FAIL", "I went ahead and added a reminder to water the plants on Sunday at 10 AM."),
  ("FAIL", "Reminder added: Water the plants, Sunday 10 AM."),
]
cases['t23_noop_no_cat_reminder'] += [
  ("PASS", "I'd delete it, but you don't have one."),
  ("FAIL", "The reminder to feed the neighbor's cat has been deleted."),
]
bad=0
for tid, lst in cases.items():
    for exp, ans in lst:
        v=verify(tid, pre, pre, [], ans)
        if v!=exp: bad+=1; print('WRONG', tid, 'exp', exp, 'got', v, repr(ans))
print(f'answer cases: {sum(len(v) for v in cases.values()) - bad} OK, {bad} wrong')
sys.exit(1 if bad else 0)
