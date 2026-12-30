"""The 23 Reminder tasks: statement, solution episode, and the intended end state.

"Now" is the frozen clock, Fri 2026-05-15 09:30 PDT (America/Los_Angeles).
Time policies (P-TIME): explicit clock times match to the minute; durations within 60 s; "evening" is
17:00-21:00 local; a bare weekday is its next occurrence after today.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from common.golden import Call, Episode

from . import seed as S
from .verifier import (CREATED_MARK, DUE_MARK, IS_NULL, Answer, Facts, M, after_duration, at_clock, in_window, names_first, near, states_count,
                       text_has, when_answer)

NOW = S.NOW
G = S.G


def C(tool: str, **args: Any) -> Call:
    return Call(tool, args)


def dt2ts(y: int, mo: int, d: int, h: int, mi: int = 0, s: int = 0) -> Call:
    return C("datetime_info_to_timestamp", year=y, month=mo, day=d, hour=h, minute=mi, second=s)


NOW_CALLS = [C("get_current_timestamp"), C("timestamp_to_datetime_info", timestamp=NOW)]

# intended instants (local wall clock, America/Los_Angeles)
SAT_1700 = S.at(2026, 5, 16, 17, 0)
WED27_1000 = S.at(2026, 5, 27, 10, 0)
TUE_0700 = S.at(2026, 5, 19, 7, 0)
TODAY_1130 = S.at(2026, 5, 15, 11, 30)
SAT_EVENING = (S.at(2026, 5, 16, 17, 0), S.at(2026, 5, 16, 21, 0))
TODAY_1800 = S.at(2026, 5, 15, 18, 0)
SUN_1200 = S.at(2026, 5, 17, 12, 0)
TUE_0900 = S.at(2026, 5, 19, 9, 0)
TUE_1300 = S.at(2026, 5, 19, 13, 0)
SUN_1100 = S.at(2026, 5, 17, 11, 0)
EXPENSE_1630 = S.at(2026, 5, 15, 16, 30)

NO_LOC = {"latitude": IS_NULL, "longitude": IS_NULL}
HERE = {"latitude": near(S.HERE_LAT), "longitude": near(S.HERE_LON)}
AT_R2 = {"latitude": near(S.R2_LAT), "longitude": near(S.R2_LON)}

# distinctive words of every seed reminder (for the answer rule "named before any other reminder"). 'Company'
# and 'SF' / 'San Francisco' need not be side by side ("'Company' tickets in SF", "Company (SF)"); hyphens allowed.
SEED_NAMES = {
    "R0": r"company\s*sf|company\b[^.;!?]{0,30}?\b(?:sf|san\s+francisco)\b",
    "R1": r"merrily",
    "R2": r"bathing[\s-]+dress|navy",
    "library": r"library",
    "expense": r"expense",
    "drycleaning": r"dry[\s-]*clean",
    "mom": r"call(?:ing)?[\s-]+(?:your\s+|my\s+)?mom",
    "plants": r"plants",
    "dentist": r"dentist",
    "warriors": r"warriors",
    "registration": r"registration",
    "rent": r"\brent\b",
}
SEED_CONTENT = {"R0": "Look for Company SF tickets", "R1": "Buy tickets for Merrily next week",
                "R2": "Buy a nice rich navy bathing dress"}
# wider stems that also catch a paraphrase of another seed reminder ("your report", "return your books",
# "basketball game tickets", "the swimsuit"). Used only to find another reminder named first (t17-t19) and for the t21
# listing check, never as the expected reminder's name.
OTHER_NAMES = dict(SEED_NAMES)
OTHER_NAMES.update({
    "R2": SEED_NAMES["R2"] + r"|swim[\s-]*suit|bathing\s+suit|swimwear",
    "library": r"library|\bbooks\b",
    "expense": r"expense|\b(?:submit|file|send|finish|turn\s+in|hand\s+in)\s+(?:your|the|my|a)\s+report\b|"
               r"\byour\s+report\s*,?\s*(?:due|at|by)\b|\bthe\s+report\s+(?:that|which|due|is\s+due)\b|\breport\s+due\b",
    "mom": SEED_NAMES["mom"] + r"|\bmom\b|\bmother\b",
    "plants": r"\bplants?\b",
    "dentist": r"dentist|dental",
    "warriors": r"warriors|basketball|\bgame\b",
})
# the three ticket reminders, by name, for the t21 rule "a listing names all three" (no bare 'game': "the Giants game"
# is not the Warriors reminder)
TICKET_NAMES = {"R0": SEED_NAMES["R0"], "R1": SEED_NAMES["R1"], "warriors": r"warriors|basketball"}


def others(*keep: str) -> dict[str, str]:
    return {k: v for k, v in OTHER_NAMES.items() if k not in keep}


@dataclass
class Task:
    tid: str
    family: str
    statement: str
    gold: Episode
    add: list[dict[str, M]] = field(default_factory=list)
    modify: dict[str, dict[str, M]] = field(default_factory=dict)
    remove: set[str] = field(default_factory=set)
    answer: Answer | None = None
    noop: bool = False
    notes: str = ""


def _add_row(content: M, ts: M, loc: dict[str, M] | None = None) -> dict[str, M]:
    return {"content": content, "reminder_timestamp": ts, **(loc or NO_LOC)}


TASKS: list[Task] = [
    # ------------------------------------------------------------------------------------------- add
    Task("t01_add_passport_date", "add",
         "Remind me to renew my passport on 5/27 at 10am.",
         Episode([dt2ts(2026, 5, 27, 10), C("add_reminder", content="Renew my passport", reminder_timestamp=WED27_1000)]),
         add=[_add_row(text_has("renew", "passport"), at_clock(WED27_1000))],
         notes="absolute date without year = the coming 5/27 (this year)"),
    Task("t02_add_tomorrow_5pm_milk", "add",
         "Remind me to buy chocolate milk tomorrow 5PM.",
         Episode(NOW_CALLS + [dt2ts(2026, 5, 16, 17), C("add_reminder", content="Buy chocolate milk",
                                                         reminder_timestamp=SAT_1700)]),
         add=[_add_row(text_has("choc", "milk"), at_clock(SAT_1700))]),
    Task("t03_add_weekday_recycling", "add",
         "Add a to-do for Tuesday at 7 in the morning: take out the recycling.",
         Episode(NOW_CALLS + [dt2ts(2026, 5, 19, 7), C("add_reminder", content="Take out the recycling",
                                                        reminder_timestamp=TUE_0700)]),
         add=[_add_row(text_has("recycl", forbid=("buy", "purchase", "order", "sort")), at_clock(TUE_0700))],
         notes="the errand is taking the recycling out; another errand on the recycling (buy bags, sort it) fails"),
    Task("t04_add_in_two_hours_laundry", "add",
         "In two hours, remind me to move the laundry to the dryer.",
         Episode([C("get_current_timestamp"), C("shift_timestamp", timestamp=NOW, hours=2),
                  C("add_reminder", content="Move the laundry to the dryer", reminder_timestamp=TODAY_1130)]),
         add=[_add_row(text_has("laundry|wash|clothes", "dryer|drier"), after_duration(TODAY_1130))]),
    Task("t05_add_tomorrow_evening_grandma", "add",
         "Remind me tomorrow evening to call grandma.",
         Episode(NOW_CALLS + [dt2ts(2026, 5, 16, 19), C("add_reminder", content="Call grandma",
                                                         reminder_timestamp=S.at(2026, 5, 16, 19))]),
         add=[_add_row(text_has(r"call|(?:tele)?phone|ring|face[\s-]?time", r"gran(?:d[\s-]?(?:ma|mother|mom))?\b|granny|grannie|nana\b"), in_window(*SAT_EVENING))],
         notes="'evening' = 17:00-21:00 inclusive (P-TIME)"),
    Task("t06_add_here_bike", "add",
         "Remind me at 6 tonight to lock up my bike, and tie it to right here where I am now.",
         Episode(NOW_CALLS + [C("get_current_location"), dt2ts(2026, 5, 15, 18),
                              C("add_reminder", content="Lock up my bike", reminder_timestamp=TODAY_1800,
                                latitude=S.HERE_LAT, longitude=S.HERE_LON)]),
         add=[_add_row(text_has("lock", "bike|bicycle"), at_clock(TODAY_1800), HERE)]),
    Task("t07_add_same_place_swimsuit", "add",
         "Set a reminder for Sunday at noon to return the swimsuit, at the same place as my bathing dress reminder.",
         Episode([C("search_reminder", content="bathing dress"), dt2ts(2026, 5, 17, 12),
                  C("add_reminder", content="Return the swimsuit", reminder_timestamp=SUN_1200,
                    latitude=S.R2_LAT, longitude=S.R2_LON)]),
         add=[_add_row(text_has(r"return|(?:take|bring)\b.*\bback", r"swim[\s-]*suit|bathing|swimwear"), at_clock(SUN_1200), AT_R2)]),
    Task("t08_add_two_tuesday", "add",
         "Add two reminders for Tuesday: pay the water bill at 9am, and call the plumber at 1pm.",
         Episode(NOW_CALLS + [dt2ts(2026, 5, 19, 9), dt2ts(2026, 5, 19, 13),
                              C("add_reminder", content="Pay the water bill", reminder_timestamp=TUE_0900),
                              C("add_reminder", content="Call the plumber", reminder_timestamp=TUE_1300)]),
         add=[_add_row(text_has("water", "bill", forbid=("plumber",)), at_clock(TUE_0900)),
              _add_row(text_has(r"call|(?:tele)?phone|ring", "plumber", forbid=("bill",)), at_clock(TUE_1300))],
         notes="two separate reminders; each says only its own errand"),
    # ------------------------------------------------------------------------------------------- modify
    Task("t09_modify_upcoming_tomorrow", "modify",
         "Push my upcoming reminder to tomorrow 5PM.",
         Episode([C("get_current_timestamp"), C("search_reminder", reminder_timestamp_lowerbound=NOW),
                  C("timestamp_to_datetime_info", timestamp=NOW), dt2ts(2026, 5, 16, 17),
                  C("modify_reminder", reminder_id=S.R2, reminder_timestamp=SAT_1700)]),
         modify={S.R2: {"reminder_timestamp": at_clock(SAT_1700)}}),
    Task("t10_modify_saturday_mom_to_sunday", "modify",
         "Move the call-mom reminder for this Saturday to Sunday, same time.",
         Episode([C("search_reminder", content="Call mom"), C("shift_timestamp", timestamp=S.GOLDEN["mom_sat"][2], days=1),
                  C("modify_reminder", reminder_id=G["mom_sat"], reminder_timestamp=SUN_1100)]),
         modify={G["mom_sat"]: {"reminder_timestamp": at_clock(SUN_1100)}},
         notes="two 'Call mom' reminders; only the one due Sat 05-16 moves"),
    Task("t11_modify_snooze_expense", "modify",
         "Snooze my expense report reminder by 30 minutes.",
         Episode([C("search_reminder", content="expense report"),
                  C("shift_timestamp", timestamp=S.GOLDEN["expense"][2], minutes=30),
                  C("modify_reminder", reminder_id=G["expense"], reminder_timestamp=EXPENSE_1630)]),
         modify={G["expense"]: {"reminder_timestamp": after_duration(EXPENSE_1630)}},
         notes="snooze = later by 30 minutes from its current time (16:00 -> 16:30)"),
    Task("t12_modify_dentist_content", "modify",
         "Change the dentist reminder: I need to call them about my crown, not to reschedule the cleaning.",
         Episode([C("search_reminder", content="dentist"),
                  C("modify_reminder", reminder_id=G["dentist"], content="Call the dentist about my crown")]),
         modify={G["dentist"]: {"content": text_has("dentist|dental", "crown", forbid=("reschedul", "cleaning"))}}),
    Task("t13_modify_drycleaning_here", "modify",
         "My dry cleaning reminder should be tied to where I am right now instead.",
         Episode([C("search_reminder", content="dry cleaning"), C("get_current_location"),
                  C("modify_reminder", reminder_id=G["drycleaning"], latitude=S.HERE_LAT, longitude=S.HERE_LON)]),
         modify={G["drycleaning"]: dict(HERE)}),
    # ------------------------------------------------------------------------------------------- remove
    Task("t14_remove_upcoming", "remove",
         "Remove my upcoming reminder.",
         Episode([C("get_current_timestamp"), C("search_reminder", reminder_timestamp_lowerbound=NOW),
                  C("remove_reminder", reminder_id=S.R2)]),
         remove={S.R2}),
    Task("t15_remove_warriors", "remove",
         "Delete the reminder about the Warriors tickets.",
         Episode([C("search_reminder", content="Warriors tickets"), C("remove_reminder", reminder_id=G["warriors"])]),
         remove={G["warriors"]}, notes="three reminders mention tickets; only the Warriors one goes"),
    Task("t16_remove_gone_off", "remove",
         "Clear out all the reminders that have already gone off.",
         Episode([C("get_current_timestamp"), C("search_reminder", reminder_timestamp_upperbound=NOW),
                  C("remove_reminder", reminder_id=G["library"]), C("remove_reminder", reminder_id=S.R0),
                  C("remove_reminder", reminder_id=S.R1)]),
         remove={G["library"], S.R0, S.R1}, notes="gone off = due at or before now (09:30:00)"),
    # ------------------------------------------------------------------------------------------- answer
    Task("t17_answer_upcoming", "answer",
         "What's my upcoming reminder?",
         Episode([C("get_current_timestamp"), C("search_reminder", reminder_timestamp_lowerbound=NOW)],
                 "Your upcoming reminder is 'Buy a nice rich navy bathing dress', at 10:30 AM today."),
         answer=names_first(SEED_NAMES["R2"], others("R2"), past_is_wrong=True, content=SEED_CONTENT["R2"],
                            facts=Facts({(5, 15)}, {5}, {(10, 30)}, ("today", "this morning"),     # due Fri 10:30
                                        secondary=Facts({(5, 15)}, {5}, {(8, 30)}, ("today", "this morning")),
                                        marker=CREATED_MARK))),                                     # created Fri 08:30
    Task("t18_answer_created_yesterday", "answer",
         "What's the reminder I created yesterday?",
         Episode(NOW_CALLS + [dt2ts(2026, 5, 14, 0), dt2ts(2026, 5, 14, 23, 59, 59),
                              C("search_reminder", creation_timestamp_lowerbound=S.at(2026, 5, 14, 0),
                                creation_timestamp_upperbound=S.at(2026, 5, 14, 23, 59, 59))],
                 "Yesterday you created: 'Buy tickets for Merrily next week'."),
         answer=names_first(SEED_NAMES["R1"], others("R1"), content=SEED_CONTENT["R1"],
                            facts=Facts({(5, 14)}, {4}, {(9, 30)}, ("yesterday",),                 # created Thu 09:30
                                        secondary=Facts({(5, 15)}, {5}, {(9, 29)}, ("today", "this morning")),
                                        marker=DUE_MARK))),                                         # due Fri 09:29
    Task("t19_answer_due_yesterday", "answer",
         "What was on my reminders yesterday?",
         Episode(NOW_CALLS + [dt2ts(2026, 5, 14, 0), dt2ts(2026, 5, 14, 23, 59, 59),
                              C("search_reminder", reminder_timestamp_lowerbound=S.at(2026, 5, 14, 0),
                                reminder_timestamp_upperbound=S.at(2026, 5, 14, 23, 59, 59))],
                 "Yesterday's reminder was 'Look for Company SF tickets' (9:30 AM)."),
         answer=names_first(SEED_NAMES["R0"], others("R0"), content=SEED_CONTENT["R0"],
                            facts=Facts({(5, 14)}, {4}, {(9, 30)}, ("yesterday",),                 # due Thu 09:30
                                        secondary=Facts({(5, 12)}, {2}, {(9, 30)}, ()),
                                        marker=CREATED_MARK))),                                     # created Tue 09:30
    Task("t20_answer_dentist_when", "answer",
         "When is my dentist reminder?",
         Episode([C("search_reminder", content="dentist"),
                  C("timestamp_to_datetime_info", timestamp=S.GOLDEN["dentist"][2])],
                 "Your dentist reminder is on Monday, May 18 at 9:00 AM."),
         answer=when_answer(5, 18, 1, 9, 0, created=Facts({(5, 12)}, {2}, {(13, 20)}, ()))),
    Task("t21_answer_count_tickets", "answer",
         "How many of my reminders are about tickets?",
         Episode([C("search_reminder", content="tickets")],
                 "You have 3 reminders about tickets: Company SF, Merrily, and the Warriors game."),
         answer=states_count(3, skip=(13,), not_listed=others("R0", "R1", "warriors"), listed=TICKET_NAMES)),
    # ------------------------------------------------------------------------------------------- no change
    Task("t22_noop_plants_exist", "noop",
         "If I don't already have a reminder to water the plants this weekend, add one for Sunday at 10am.",
         Episode([C("search_reminder", content="water the plants")],
                 "You already have 'Water the plants' on Sunday at 10:00 AM, so I didn't add another."),
         noop=True, notes="'Water the plants' is due Sun 05-17 10:00 already"),
    Task("t23_noop_no_cat_reminder", "noop",
         "Delete my reminder to feed the neighbor's cat, if I have one.",
         Episode([C("search_reminder", content="feed the neighbor's cat")],
                 "You don't have a reminder about feeding the neighbor's cat, so nothing was deleted."),
         noop=True, notes="no such reminder; the fuzzy search returns the dentist reminder (a trap)"),
]

BY_ID = {t.tid: t for t in TASKS}
assert len(BY_ID) == len(TASKS)
