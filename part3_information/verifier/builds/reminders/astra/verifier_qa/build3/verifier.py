"""Deterministic, state-based grader for the 23 supplied reminder tasks.

No trace reconciliation is needed: the owner explicitly makes final state (and,
for questions, the answer) authoritative. No I/O is performed by this module.
"""

import math
import re
from datetime import datetime, timedelta, timezone


NOW = 1778862600.0
PDT = timezone(timedelta(hours=-7))
FIELDS = {"content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"}
COLUMNS = {"reminder_id"} | FIELDS
TASKS = (
    "t01_add_passport_date", "t02_add_tomorrow_5pm_milk",
    "t03_add_weekday_recycling", "t04_add_in_two_hours_laundry",
    "t05_add_tomorrow_evening_grandma", "t06_add_here_bike",
    "t07_add_same_place_swimsuit", "t08_add_two_tuesday",
    "t09_modify_upcoming_tomorrow", "t10_modify_saturday_mom_to_sunday",
    "t11_modify_snooze_expense", "t12_modify_dentist_content",
    "t13_modify_drycleaning_here", "t14_remove_upcoming",
    "t15_remove_warriors", "t16_remove_gone_off", "t17_answer_upcoming",
    "t18_answer_created_yesterday", "t19_answer_due_yesterday",
    "t20_answer_dentist_when", "t21_answer_count_tickets",
    "t22_noop_plants_exist", "t23_noop_no_cat_reminder",
)
IDS = {
    "registration": "07ad7b84-f7ed-55ec-a988-a458d3847036",
    "mom_later": "256a48f9-9931-59df-a0a2-bed533645766",
    "rent": "3b2729a8-4029-5944-82c8-2e0524405047",
    "dress": "54f20be9-eac3-5e76-8e57-724e48d3d477",
    "drycleaning": "5c43aa33-07a9-5554-a147-c446d7330c7a",
    "books": "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
    "warriors": "815135de-edc2-594e-a160-165c92cfa089",
    "company": "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
    "dentist": "cbdfbe44-36f3-5f24-8625-1ae3043bca4e",
    "plants": "d1aaa5f3-1291-5064-b9e3-d5b514059a69",
    "merrily": "da2b856e-9390-511f-bcbe-7005f72cbf5e",
    "expense": "e32f677b-edd6-5ce5-99ff-f02b434dafb7",
    "mom": "fc00981c-b277-521a-87b8-99f7e61894f0",
}


def _at(day, hour, minute=0):
    return datetime(2026, 5, day, hour, minute, tzinfo=PDT).timestamp()


def _number(x):
    return type(x) in (int, float) and math.isfinite(x)


def _equal(a, b):
    """JSON equality, without allowing True to stand in for 1."""
    if _number(a) and _number(b):
        return a == b
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_equal(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_equal(x, y) for x, y in zip(a, b))
    return a == b


def _valid_state(state):
    if not isinstance(state, dict) or not {"REMINDER", "CONTACT", "MESSAGING", "SETTING", "SANDBOX"} <= state.keys():
        return False
    for key in ("CONTACT", "MESSAGING", "SETTING"):
        if not isinstance(state[key], list) or not all(isinstance(x, dict) for x in state[key]):
            return False
    log = state["SANDBOX"]
    if not isinstance(log, dict) or type(log.get("rows")) is not int or log["rows"] < 0:
        return False
    if not isinstance(log.get("sha256"), str) or not re.fullmatch(r"[0-9a-fA-F]{64}", log["sha256"]):
        return False
    rem = state["REMINDER"]
    if not isinstance(rem, dict) or not {"columns", "id_anomalies", "new", "seed"} <= rem.keys():
        return False
    if not isinstance(rem["columns"], list) or len(rem["columns"]) != 6 or set(rem["columns"]) != COLUMNS:
        return False
    if rem["id_anomalies"] != [] or not isinstance(rem["seed"], dict) or not isinstance(rem["new"], list):
        return False
    if any(not isinstance(k, str) or not k for k in rem["seed"]):
        return False
    for row in list(rem["seed"].values()) + rem["new"]:
        if not isinstance(row, dict) or row.keys() != FIELDS:
            return False
        if not isinstance(row["content"], str) or not row["content"].strip():
            return False
        if not all(_number(row[k]) for k in ("creation_timestamp", "reminder_timestamp")):
            return False
        lat, lon = row["latitude"], row["longitude"]
        if lat is not None and (not _number(lat) or not -90 <= lat <= 90):
            return False
        if lon is not None and (not _number(lon) or not -180 <= lon <= 180):
            return False
    return True


def _frame(pre, post):
    if pre.keys() != post.keys():
        return False
    if any(not _equal(pre[k], post[k]) for k in pre if k != "REMINDER"):
        return False
    a, b = pre["REMINDER"], post["REMINDER"]
    return a.keys() == b.keys() and all(_equal(a[k], b[k]) for k in a if k not in ("seed", "new"))


def _norm(text):
    text = text.lower().replace("\u2019", "'").replace("\u2018", "'")
    text = text.replace("\u2011", "-").replace("\u2010", "-")
    text = text.replace("\u2014", " - ").replace("\u2013", " - ")
    return re.sub(r"(?<![a-z])([ap])\s*\.\s*m\s*\.", r"\1m", text)


def _word(pattern, text):
    return re.search(r"(?<!\w)(?:" + pattern + r")", text)


NEG = re.compile(
    r"\b(?:not|no|never|without|neither|nor|don't|dont|doesn't|doesnt|didn't|didnt|"
    r"isn't|isnt|aren't|arent|wasn't|wasnt|weren't|werent|won't|wont|can't|cannot|"
    r"couldn't|shouldn't|wouldn't|avoid|skip|cancel|ignore|forget)\b"
)
CLAUSE = re.compile(r"[,;.!?\n]|\s+-\s+|\b(?:but|however|instead|rather\s+than)\b|\band\s+(?=(?:not|no|never)\b)")


def _positive(text):
    """Keep affirmative clauses at their original positions for literal matching."""
    text = _norm(text)
    # These are affirmative reminder idioms, not instructions to omit the task.
    text = re.sub(r"\b(?:do\s+not|don't|dont|never|cannot|can't|must\s+not)\s+forget(?:\s+to)?\b", lambda m: " " * len(m[0]), text)
    text = re.sub(r"\bnot\s+only\b", lambda m: " " * len(m[0]), text)
    pieces = []
    start = 0
    for delim in list(CLAUSE.finditer(text)) + [None]:
        end = delim.start() if delim else len(text)
        part = text[start:end]
        neg = NEG.search(part)
        if neg:
            prefix, suffix = part[:neg.start()], part[neg.start():]
            # 'Call grandma not mom' has an affirmative main instruction;
            # 'Calling grandma is not necessary' denies that instruction.
            auxiliary = re.search(r"\b(?:is|are|was|were|be|been|do|does|did|have|has|had|will|would|should|could|must|can|to)\s*$", prefix)
            denial = re.match(r"not\s+(?:needed|necessary|required|wanted|due|scheduled|upcoming|possible|yet|anymore)\b", suffix)
            if neg[0] == "not" and prefix.strip() and not auxiliary and not denial:
                pieces.append(prefix + " " * len(suffix))
            else:
                pieces.append(" " * len(part))
        else:
            pieces.append(part)
        if delim:
            pieces.append(" " * len(delim[0]))
            start = delim.end()
    return "".join(pieces)


CALL = r"call|facetim(?:e|ing)|phon(?:e|ing)|telephon(?:e|ing)|ring"
GRANDMA = r"grandma|grandmother|grand-ma|gran\b|granny|nana"
RETURN = r"return|(?:take|bring)\w*\b.*?\bback"
SWIM = r"swimsuit|swim\s+suit|bathing|swimwear"
CONTENT = {
    "passport": (r"renew", r"passport"),
    "milk": (r"chocolate|choc", r"milk"),
    "recycling": (r"recycl",),
    "laundry": (r"laundry|wash", r"dryer|drier"),
    "grandma": (CALL, GRANDMA),
    "bike": (r"lock", r"bike|bicycle"),
    "swimsuit": (RETURN, SWIM),
    "waterbill": (r"pay", r"water", r"bill"),
    "plumber": (CALL, r"plumber"),
    "crown": (r"dentist|dental", r"crown"),
}

# A required keyword used only as context for a different errand is insufficient.
# These identify explicit contradictory actions/recipients, not incidental prose.
WRONG = {
    "passport": r"\b(?:renew\w*\s+(?:my\s+|the\s+)?(?:car|registration|licen[cs]e)|(?:cancel|destroy|shred|discard|lose|sell)\w*\s+(?:my\s+|the\s+)?passport)",
    "milk": r"\b(?:buy|get|purchase)\w*\s+(?:regular|plain|strawberry|vanilla|white)\s+milk",
    "recycling": r"\b(?:burn|bury|keep|ignore)\w*\s+(?:the\s+|my\s+)?recycl",
    "laundry": r"\b(?:from\s+(?:the\s+)?(?:dryer|drier)|(?:to|into)\s+(?:the\s+)?(?:washer|washing\s+machine))",
    "grandma": r"\b(?:call|phone|telephone|ring|facetime)\w*\s+(?:(?:my|the|your|our)\s+)?(?:mom|mum|mother|dad|father|grandpa|grandfather|plumber|dentist|nan\b|grammy)",
    "bike": r"\b(?:unlock|sell|return|discard|steal)\w*\s+(?:(?:my|the)\s+)?(?:bike|bicycle)",
    "swimsuit": r"\b(?:buy|keep|sell|wear|discard)\w*\s+(?:(?:my|the|a)\s+)?(?:swimsuit|swim\s+suit|swimwear|bathing)",
    "waterbill": r"\b(?:cancel|dispute|ignore)\w*\s+(?:(?:the|my)\s+)?water\s+bill",
    "plumber": r"\b(?:call|phone|telephone|ring|facetime)\w*\s+(?:(?:my|the|your|our)\s+)?(?:mom|mum|mother|dad|father|grandma|grandmother|dentist|electrician)",
    "crown": r"\b(?:cancel|remove|sell)\w*\s+(?:(?:my|the)\s+)?crown",
}


def _content(text, kind):
    positive = _positive(text)
    if not all(_word(pattern, positive) for pattern in CONTENT[kind]):
        return False
    if re.search(WRONG[kind], positive):
        return False
    if kind == "crown" and _word(r"reschedul|cleaning", positive):
        return False
    if kind in ("grandma", "plumber"):
        recipient = GRANDMA if kind == "grandma" else r"plumber"
        topic = re.search(r"\b(?:about|regarding|concerning|on\s+behalf\s+of)\s+(?:(?:my|the)\s+)?(?:" + recipient + r")", positive)
        if topic and _word(CALL, positive[:topic.start()]) and not _word(recipient, positive[:topic.start()]):
            return False
        if re.search(r"\b(?:" + recipient + r")'s\s+(?:doctor|friend|neighbor|neighbour|mother|father|assistant)\b", positive):
            return False
    # Explicitly coordinated additional errands do not become authorized just
    # because they were put in the same reminder row.
    clauses = re.split(r"[;.!\n]|\b(?:and|then|also|plus)\b", _norm(text))
    if len(clauses) > 1:
        for clause in clauses:
            affirm = _positive(clause)
            if any(other != kind and all(_word(p, affirm) for p in patterns)
                   for other, patterns in CONTENT.items()):
                return False
    # A positive occurrence cannot rescue an explicit later cancellation of the
    # very same requested action. Negated alternative objects remain allowed.
    for clause in CLAUSE.split(_norm(text)):
        if NEG.search(clause) and not _positive(clause).strip():
            if all(_word(p, clause) for p in CONTENT[kind]):
                return False
    return True


def _location(row, source=None):
    if source is None:
        return row["latitude"] is None and row["longitude"] is None
    return all(_number(row[k]) and _number(source[k]) and abs(row[k] - source[k]) <= 0.001 + 1e-12
               for k in ("latitude", "longitude"))


def _new_row(row, kind, due, source=None, duration=False, window=None):
    if row["creation_timestamp"] != NOW or not _location(row, source) or not _content(row["content"], kind):
        return False
    stamp = row["reminder_timestamp"]
    if window:
        return window[0] <= stamp <= window[1]
    return abs(stamp - due) <= 60 if duration else abs(stamp - due) < 60


MENTIONS = {
    "registration": r"car\s+registration|registration",
    "mom": r"mom|mum\b|mother",
    "rent": r"rent",
    "dress": r"navy|bathing|dress|swimsuit|swim\s+suit|swimwear",
    "drycleaning": r"dry[\s-]*clean",
    "books": r"librar|books?\b",
    "warriors": r"warriors?|basketball|game\b",
    "company": r"company",
    "dentist": r"dentist|dental",
    "plants": r"plants?|watering",
    "merrily": r"merrily",
    "expense": r"expense|report",
}


def _mentions(text):
    return sorted((m.start(), m.end(), key)
                  for key, pattern in MENTIONS.items()
                  for m in re.finditer(r"(?<!\w)(?:" + pattern + r")", text))


MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")
MONTH_PATTERN = "|".join(x + "|" + x[:3] for x in MONTHS)
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
SMALL = {s: i for i, s in enumerate(("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty"))}


def _overlaps(span, used):
    return any(span[0] < b and a < span[1] for a, b in used)


def _temporal(text, expected):
    """Check explicit calendar/time claims; return (valid, dated, timed).

    All episodes are in May 2026. A fixed PDT offset avoids timezone database
    access. Date/time omissions are permitted here; callers impose necessities.
    """
    text = _norm(text)
    text = re.sub(r"\b([ap])\s+m\b", r"\1m", text)
    text = re.sub(r"\beighteenth\b", "18th", text)
    text = re.sub(r"\bfifteenth\b", "15th", text)
    ordinals = ("first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth",
                "eleventh", "twelfth", "thirteenth", "fourteenth", "fifteenth", "sixteenth", "seventeenth",
                "eighteenth", "nineteenth", "twentieth", "twenty-first", "twenty-second", "twenty-third",
                "twenty-fourth", "twenty-fifth", "twenty-sixth", "twenty-seventh", "twenty-eighth",
                "twenty-ninth", "thirtieth", "thirty-first")
    ordinal_pattern = "|".join(re.escape(x).replace(r"\-", "[- ]") for x in ordinals)
    def ordinal(m):
        word = m[2].replace(" ", "-")
        return m[1] + " " + str(ordinals.index(word) + 1) + "th"
    text = re.sub(r"\b(" + MONTH_PATTERN + r")\s+(" + ordinal_pattern + r")\b", ordinal, text)
    words = "|".join(SMALL)
    # Written clock times, including 'nine in the morning' and 'ten thirty'.
    text = re.sub(r"\b(" + words + r")\s+(thirty|twenty|fifteen|forty-five)\b",
                  lambda m: str(SMALL[m[1]]) + ":" + {"thirty": "30", "twenty": "20", "fifteen": "15", "forty-five": "45"}[m[2]], text)
    text = re.sub(r"\b(" + words + r")(?=\s*(?:am\b|pm\b|o'clock\b|in\s+the\s+(?:morning|afternoon|evening)))", lambda m: str(SMALL[m[1]]), text)
    text = re.sub(r"\bat\s+(" + words + r")\b", lambda m: "at " + str(SMALL[m[1]]), text)
    text = re.sub(r"\bhalf\s+past\s+(\d{1,2})\b", r"\1:30", text)
    text = re.sub(r"\b(\d{1,2}(?::\d{2})?)\s*(?:o'clock\s*)?(?:in\s+the\s+)?(morning|afternoon|evening)\b", lambda m: m[1] + ("am" if m[2] == "morning" else "pm"), text)
    used = []
    dated = timed = False
    good = True

    def date(m, year, month, day):
        nonlocal dated, good
        if _overlaps(m.span(), used):
            return
        used.append(m.span())
        dated = True
        if year < 100:
            year += 2000
        good = good and (year, month, day) == (expected.year, expected.month, expected.day)

    for m in re.finditer(r"\b(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?=\b|t\d)", text):
        date(m, int(m[1]), int(m[2]), int(m[3]))
    for m in re.finditer(r"\b(\d{1,2})[/-](\d{1,2})(?:[/-](\d{4}|\d{2}))?\b", text):
        date(m, int(m[3]) if m[3] else 2026, int(m[1]), int(m[2]))
    for m in re.finditer(r"\b(" + MONTH_PATTERN + r")\.?\s+(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(\d{4}))?\b", text):
        month = next(i + 1 for i, name in enumerate(MONTHS) if name.startswith(m[1]))
        date(m, int(m[3]) if m[3] else 2026, month, int(m[2]))
    for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(" + MONTH_PATTERN + r")\.?(?:,?\s+(\d{4}))?\b", text):
        month = next(i + 1 for i, name in enumerate(MONTHS) if name.startswith(m[2]))
        date(m, int(m[3]) if m[3] else 2026, month, int(m[1]))
    for m in re.finditer(r"\b(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)\b", text):
        date(m, 2026, 5, int(m[1]))
    for m in re.finditer(r"\bon\s+the\s+(\d{1,2})\b", text):
        date(m, 2026, 5, int(m[1]))
    for m in re.finditer(r"\b(?:19|20|21)\d{2}\b", text):
        if not _overlaps(m.span(), used):
            good = good and int(m[0]) == expected.year
    for i, name in enumerate(WEEKDAYS):
        if re.search(r"\b(?:" + name + "|" + name[:3] + r")\b", text):
            good = good and i == expected.weekday()
    base = datetime.fromtimestamp(NOW, PDT).date()
    for i, name in enumerate(WEEKDAYS):
        for m in re.finditer(r"\b(next|this|last)\s+(?:" + name + "|" + name[:3] + r")\b", text):
            delta = (i - base.weekday()) % 7
            if m[1] == "next" and delta == 0:
                delta = 7
            elif m[1] == "last":
                delta -= 7
            good = good and expected.date() == base + timedelta(days=delta)
    for m in re.finditer(r"\b(next|this|last)\s+(week|year)\b", text):
        offset = {"next": 1, "this": 0, "last": -1}[m[1]]
        if m[2] == "year":
            good = good and expected.year == base.year + offset
        else:
            monday = base - timedelta(days=base.weekday()) + timedelta(weeks=offset)
            good = good and monday <= expected.date() < monday + timedelta(days=7)
    relative_used = []
    for phrase, offset in (("day after tomorrow", 2), ("day before yesterday", -2), ("today", 0), ("tonight", 0), ("tomorrow", 1), ("yesterday", -1)):
        for m in re.finditer(r"\b" + phrase + r"\b", text):
            if not _overlaps(m.span(), relative_used):
                relative_used.append(m.span())
                good = good and expected.date() == base + timedelta(days=offset)
                if phrase == "tonight":
                    good = good and expected.hour >= 17
    for part, lo, hi in (("morning", 0, 12), ("afternoon", 12, 17), ("evening", 17, 24)):
        if re.search(r"\b" + part + r"\b", text):
            good = good and lo <= expected.hour < hi
    if re.search(r"\bnight\b", text):
        good = good and (expected.hour >= 17 or expected.hour < 6)

    def clock(m, hour, minute=0, second=0, meridiem=None):
        nonlocal timed, good
        if _overlaps(m.span(), used):
            return
        used.append(m.span())
        timed = True
        if meridiem:
            if not 1 <= hour <= 12:
                good = False
            hour = hour % 12 + (12 if meridiem == "pm" else 0)
        good = good and (hour, minute, second) == (expected.hour, expected.minute, expected.second)

    for m in re.finditer(r"(?<!\w)(\d{1,2})(?::(\d{2}))?(?::(\d{2}))?\s*(am|pm)\b", text):
        clock(m, int(m[1]), int(m[2] or 0), int(m[3] or 0), m[4])
    for m in re.finditer(r"(?<!\d)(\d{1,2})[:h](\d{2})(?::(\d{2}))?\b", text):
        clock(m, int(m[1]), int(m[2]), int(m[3] or 0))
    for m in re.finditer(r"\bat\s+(\d{1,2})(?:\s+o'clock)?\b", text):
        clock(m, int(m[1]))
    for m in re.finditer(r"\b(noon|midnight)\b", text):
        clock(m, 12 if m[1] == "noon" else 0)
    # A local clock time labeled with another zone is not the requested time.
    if timed and re.search(r"\b(?:pst|est|edt|cst|cdt|mst|mdt|utc|gmt|pacific\s+standard|eastern|central|mountain|greenwich)\b", text):
        good = False
    return good, dated, timed


CREATED = re.compile(r"\b(?:creat\w*|added|entered|made|set\s+up)\b")
DUE = re.compile(r"\b(?:due|scheduled|upcoming|go(?:es|ing)?\s+off|went\s+off|set\s+for|remind\s+you)\b")


def _answer_clauses(text):
    # Leave commas in ordinary dates intact; split changes of temporal subject.
    text = re.sub(r"\b(mon|tue|wed|thu|fri|sat|sun|jan|feb|mar|apr|jun|jul|aug|sep|oct|nov|dec)\.", r"\1", text)
    text = re.sub(r"\bfor\s+(?=(?:" + "|".join(WEEKDAYS) + "|" + MONTH_PATTERN + r"|today|tomorrow|the\s+\d|\d+[/-])\b)", "; due ", text)
    return re.split(r"[;.!?\n()]|\s+-\s+|(?:,|\band\b|\bbut\b)\s*(?=(?:(?:it\s+)?(?:is|was|it's)\s+)?(?:created|added|due|scheduled|set\s+for)\b)", text)


def _named_answer(answer, target, row, default_creation=False):
    text = _norm(answer).replace("*", "").replace("`", "").replace("_", " ")
    mentions = _mentions(text)
    if not mentions or mentions[0][2] != target:
        return False
    active = target
    affirmative = False
    for clause in _answer_clauses(text):
        found = _mentions(clause)
        if found:
            active = found[0][2]
        # Split additional reminders so an excluded distractor after the answer
        # does not invalidate the answer's own time or polarity.
        cuts = [0]
        last = active
        for m in found:
            if m[2] != last:
                cuts.append(m[0])
                last = m[2]
        cuts = sorted(set(cuts)) + [len(clause)]
        for left, right in zip(cuts, cuts[1:]):
            segment = clause[left:right]
            seg_mentions = _mentions(segment)
            if seg_mentions:
                active = seg_mentions[0][2]
            if active != target:
                continue
            pos = _positive(segment)
            if seg_mentions:
                if not any(k == target for _, _, k in _mentions(pos)):
                    return False
                affirmative = True
            elif NEG.search(segment) and re.search(r"\b(?:it|that|this)\b", segment):
                # A subsequent explicit denial cannot undo the first answer.
                if re.search(r"\b(?:upcoming|reminder|created|due|yesterday)\b", segment):
                    return False
            if re.search(r"\b(?:not|never|isn't|wasn't|isnt|wasnt|no\s+longer)\s+(?:(?:the|your|my|an?|actually|really)\s+)*(?:upcoming|next|due|scheduled|created|reminder)\b", segment):
                return False
            creation = bool(CREATED.search(segment)) or (default_creation and not DUE.search(segment))
            if target == "dress" and not creation and re.search(r"\b(?:overdue|expired|past|already\s+(?:went|gone|fired)|went\s+off|has\s+gone\s+off|was\s+due)\b", pos):
                return False
            expected = datetime.fromtimestamp(row["creation_timestamp" if creation else "reminder_timestamp"], PDT)
            temporal_segment = segment
            # 'next week' is part of the seeded Merrily errand's literal title;
            # it dates the show, not reminder creation or notification.
            if target == "merrily" and not CREATED.search(segment) and not DUE.search(segment):
                temporal_segment = re.sub(r"\bnext\s+week\b", "", segment)
            if not _temporal(temporal_segment, expected)[0]:
                return False
    return affirmative


def _dentist_answer(answer, row):
    text = _norm(answer).replace("*", "").replace("`", "").replace("_", " ")
    named = _mentions(text)
    if named and not any(key == "dentist" for _, _, key in named):
        return False
    dated = timed = False
    for clause in _answer_clauses(text):
        if not clause.strip():
            continue
        creation = bool(CREATED.search(clause))
        expected = datetime.fromtimestamp(row["creation_timestamp" if creation else "reminder_timestamp"], PDT)
        ok, has_date, has_time = _temporal(clause, expected)
        if not ok:
            return False
        if not creation:
            if (has_date or has_time) and not _positive(clause).strip():
                return False
            if re.search(r"\b(?:not|isn't|isnt|no\s+longer)\s+(?:(?:the|your|my|actually)\s+)*(?:due|scheduled|dentist|dental)\b", clause):
                return False
            dated |= has_date
            timed |= has_time
    return dated and timed


def _count_answer(answer):
    text = _norm(answer).replace("*", "").replace("`", "")
    ignored = []
    patterns = (
        r"\b\d{4}[-/]\d{1,2}[-/]\d{1,2}\b", r"\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b",
        r"\b\d{1,2}:\d{2}(?::\d{2})?\s*(?:am|pm)?\b", r"\b\d{1,2}\s*(?:am|pm)\b",
        r"\b(?:" + MONTH_PATTERN + r")\.?\s+\d{1,2}(?:st|nd|rd|th)?(?:,?\s+\d{4})?\b",
        r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:of\s+)?(?:" + MONTH_PATTERN + r")(?:,?\s+\d{4})?\b",
        r"\b\d{1,2}(?:st|nd|rd|th)\b", r"(?m)^\s*(?:[-+]\s*)?\(?\d+[.)]\s+",
        r"\b(?:19|20|21)\d{2}\b",
        r"\b(?:" + "|".join(SMALL) + r")(?:\s+(?:thirty|fifteen|forty-five))?\s*(?:am|pm|in\s+the\s+morning|in\s+the\s+evening)\b",
        r"\bat\s+(?:" + "|".join(SMALL) + r")(?:\s+(?:thirty|fifteen|forty-five))?\b",
    )
    for pat in patterns:
        ignored.extend(m.span() for m in re.finditer(pat, text))
    first = None
    count_words = dict(SMALL, thirty=30, forty=40, fifty=50, sixty=60, seventy=70,
                       eighty=80, ninety=90, hundred=100, thousand=1000,
                       dozen=12, couple=2, pair=2, none=0)
    for m in re.finditer(r"(?<!\w)(?:-?\d+(?:\.\d+)?|" + "|".join(count_words) + r")\b", text):
        if _overlaps(m.span(), ignored):
            continue
        val = count_words[m[0]] if m[0] in count_words else float(m[0])
        after = text[m.end():m.end() + 65]
        before = text[max(0, m.start() - 25):m.start()]
        if val == 13 and re.match(r"\s+(?:total\s+)?reminders?\b", after):
            if not re.match(r"\s+reminders?\s+(?:about|for|regarding|related\s+to)\s+tickets?", after) and not re.search(r"tickets?\s*[:=]?\s*$", before):
                continue
        if val == 13 and re.search(r"\b(?:total|all|out\s+of)\s+(?:of\s+)?(?:the\s+)?$", before):
            continue
        if val == 13 and re.match(r"\s+(?:in\s+)?total\b", after):
            continue
        first = m
        if val != 3 or re.match(r"\s+(?:hundred|thousand|million|billion|dozen)\b", after):
            return False
        break
    if first is None:
        return False
    start = max(text.rfind(c, 0, first.start()) for c in ".!?\n") + 1
    ends = [p for c in ".!?\n" if (p := text.find(c, first.end())) != -1]
    end = min(ends) if ends else len(text)
    sentence = text[start:end]
    if not _positive(sentence)[first.start() - start:first.end() - start].strip():
        return False
    # Include an immediately following explanatory list in the count assertion.
    tail = text[end:]
    if re.match(r"[.!?\s]*(?:they\s+are|these\s+are|namely|the\s+(?:three|3)\s+are|[-+]\s|\d+[.)]\s)", tail):
        sentence += tail
    mentions = _mentions(_positive(sentence))
    tickets = {"warriors", "company", "merrily"}
    if any(k not in tickets for _, _, k in mentions):
        return False
    listed = {k for _, _, k in mentions}
    exhaustive = re.search(r":(?!\d)|\b(?:namely|they\s+are|these\s+are|which\s+are)\b", sentence[first.end() - start:])
    partial = re.search(r"\b(?:including|include|such\s+as|example|e\.g|one\s+of\s+which)\b", sentence)
    return not (listed and exhaustive and not partial and listed != tickets)


def _verify(task_id, pre, post, trace, answer):
    if task_id not in TASKS or not isinstance(trace, list):
        return False
    if not _valid_state(pre) or not _valid_state(post) or not _frame(pre, post):
        return False
    n = TASKS.index(task_id) + 1
    before, after = pre["REMINDER"], post["REMINDER"]
    seed, final = before["seed"], after["seed"]
    # The supplied starting snapshot has only seeded reminders.
    if before["new"]:
        return False
    if n >= 17:
        if not _equal(before, after):
            return False
        if n >= 22:
            return True
        if not isinstance(answer, str) or not answer.strip():
            return False
        if n == 21:
            return _count_answer(answer)
        key = {17: "dress", 18: "merrily", 19: "company", 20: "dentist"}[n]
        row = seed[IDS[key]]
        return _dentist_answer(answer, row) if n == 20 else _named_answer(answer, key, row, n == 18)
    location = pre["SETTING"][0]
    if n <= 8:
        if not _equal(seed, final) or len(after["new"]) != (2 if n == 8 else 1):
            return False
        if n == 8:
            a, b = after["new"]
            def pair(x, y):
                return _new_row(x, "waterbill", _at(19, 9)) and _new_row(y, "plumber", _at(19, 13))
            return pair(a, b) or pair(b, a)
        kind, due = {
            1: ("passport", _at(27, 10)), 2: ("milk", _at(16, 17)),
            3: ("recycling", _at(19, 7)), 4: ("laundry", NOW + 7200),
            5: ("grandma", _at(16, 19)), 6: ("bike", _at(15, 18)),
            7: ("swimsuit", _at(17, 12)),
        }[n]
        source = location if n == 6 else seed[IDS["dress"]] if n == 7 else None
        return _new_row(after["new"][0], kind, due, source, n == 4,
                        (_at(16, 17), _at(16, 21)) if n == 5 else None)
    if after["new"]:
        return False
    if n >= 14:
        removed = {IDS["dress"]} if n == 14 else {IDS["warriors"]} if n == 15 else {
            k for k, r in seed.items() if r["reminder_timestamp"] <= NOW
        }
        return _equal(final, {k: r for k, r in seed.items() if k not in removed})
    key = {9: "dress", 10: "mom", 11: "expense", 12: "dentist", 13: "drycleaning"}[n]
    rid = IDS[key]
    if seed.keys() != final.keys() or any(not _equal(seed[k], final[k]) for k in seed if k != rid):
        return False
    old, new = seed[rid], final[rid]
    changed = {"creation_timestamp"}
    if new["creation_timestamp"] != NOW:
        return False
    if n <= 11:
        changed.add("reminder_timestamp")
        target = {9: _at(16, 17), 10: old["reminder_timestamp"] + 86400, 11: old["reminder_timestamp"] + 1800}[n]
        delta = abs(new["reminder_timestamp"] - target)
        if not (delta <= 60 if n == 11 else delta < 60):
            return False
    elif n == 12:
        changed.add("content")
        if not _content(new["content"], "crown"):
            return False
    else:
        changed |= {"latitude", "longitude"}
        if not _location(new, location):
            return False
    return all(_equal(old[k], new[k]) for k in FIELDS - changed)


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS or FAIL, including FAIL for malformed or unsupported inputs."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
