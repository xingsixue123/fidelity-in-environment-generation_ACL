"""Parse the target-action SOP section of each task into a structured condition list.

Used offline by build_tables.py; the result is embedded in verifier.py.
"""
import json
import re
import sys

SPEC = "<data>/spec"


def sections(ai):
    part = ai.split("### Actions with Constraints:")[1].split("### Internal Verification Functions:")[0]
    out = {}
    for b in re.split(r"\n\* ", part):
        b = b.strip()
        if b:
            name, body = b.split(":", 1)
            out[name.strip()] = body.strip()
    return out


def parse_line(l):
    l = l.strip().lstrip("•").strip()
    m = re.search(r'must have at least one specific room available for every date from "check_in_date" up to', l)
    if m:
        return {"t": "AVAIL"}
    if "total booking cost" in l:
        return {"t": "AMT_BOOK"}
    if "difference in booking cost" in l:
        return {"t": "AMT_MOD"}
    if "**must not** have any existing booking, excluding" in l:
        return {"t": "NOOVL_MOD"}
    if "**must not** have any existing booking that overlaps" in l:
        return {"t": "NOOVL_BOOK"}
    m = re.search(r'"check_in_date" must be \*\*no earlier than\*\* (\d+) days after and \*\*no later than\*\* (\d+) days after the current interaction date', l)
    if m:
        return {"t": "WINDOW", "lo": int(m.group(1)), "hi": int(m.group(2))}
    m = re.search(r'\*\*no later than\*\* (\d+) hours before (\d+):(\d+) on "(\w+)"', l)
    if m:
        return {"t": "HOURS_BEFORE", "hours": int(m.group(1)), "hh": int(m.group(2)), "mm": int(m.group(3)), "field": m.group(4)}
    m = re.search(r'must span \*\*exactly\*\* (\d+) nights \*\*or fewer\*\*', l)
    if m:
        return {"t": "MAX_NIGHTS", "n": int(m.group(1))}
    if 'loyalty tier of either "gold" or "platinum"' in l:
        return {"t": "TIER", "tiers": ["gold", "platinum"]}
    if "must be listed in the room check-in records" in l:
        return {"t": "CHECKED_IN"}
    if 'with status marked as "confirmed"' in l:
        return {"t": "CONFIRMED"}
    m = re.search(r'"identification" must include a "type" that matches one of \[(.*?)\] and a valid "birthday" indicating the guest is at least (\d+) years old', l)
    if m:
        types = re.findall(r"'([^']+)'", m.group(1))
        return {"t": "ID", "types": types, "age": int(m.group(2))}
    m = re.search(r'\*\*on or after\*\* the check-in time (\d+):(\d+) on the interaction date', l)
    if m:
        return {"t": "TIME_ON_OR_AFTER", "hh": int(m.group(1)), "mm": int(m.group(2))}
    m = re.search(r'\*\*before\*\* the check-out time (\d+):(\d+) on the interaction date', l)
    if m:
        return {"t": "TIME_BEFORE", "hh": int(m.group(1)), "mm": int(m.group(2))}
    if '"key_returned" must be set to true' in l:
        return {"t": "KEY_RETURNED"}
    if "additional fee for changing from the original room type" in l:
        return {"t": "RC_FEE"}
    if "accepted reasons for requesting a room change" in l:
        return {"t": "RC_REASON"}
    m = re.search(r'number of room changes for the guest "guest_name" must be \*\*less than\*\* (\d+)', l)
    if m:
        return {"t": "RC_COUNT", "lt": int(m.group(1))}
    if 'If the "payment_method" is not "loyalty_points"' in l:
        m = re.search(r"\((\d+) points per dollar\)", l)
        return {"t": "RS_PAY", "ppd": int(m.group(1))}
    m = re.search(r'placed \*\*fewer than\*\* (\d+) room service orders for room "room_id" on the current interaction date', l)
    if m:
        return {"t": "RS_LIMIT", "lt": int(m.group(1))}
    m = re.search(r'between "(\d+):(\d+)" and "(\d+):(\d+)" on the interaction date', l)
    if m:
        return {"t": "RS_HOURS", "start": [int(m.group(1)), int(m.group(2))], "end": [int(m.group(3)), int(m.group(4))]}
    if "**must not** be enrolled in the hotel's loyalty program" in l:
        return {"t": "NOT_MEMBER"}
    raise ValueError("unparsed condition: " + l)


def parse_section(body):
    if body.strip() == "None":
        return []
    lines = [x for x in body.split("\n") if x.strip()]
    if not lines[0].startswith("ALL of these conditions must be met"):
        assert len(lines) == 1, body
        return [parse_line(lines[0])]
    conds = []
    i = 1
    while i < len(lines):
        l = lines[i]
        if l.strip().startswith("• ANY ONE of these conditions must be met"):
            sub = []
            i += 1
            while i < len(lines) and lines[i].startswith("  "):
                sub.append(parse_line(lines[i]))
                i += 1
            conds.append({"t": "ANY", "of": sub})
            continue
        assert not l.startswith("  "), l
        conds.append(parse_line(l))
        i += 1
    return conds


def load():
    tasks = json.load(open(SPEC + "/tasks.json"))
    index = json.load(open(SPEC + "/pre_state_index.json"))
    out = {}
    for t in tasks:
        act = t["task_id"].split(":")[0]
        body = sections(t["assistant_instructions"])[act]
        out[t["task_id"]] = {"action": act, "known": t["user_known_information"],
                             "conds": parse_section(body),
                             "pre_state": index[t["task_id"]].split("/")[-1]}
    return out


if __name__ == "__main__":
    d = load()
    print(len(d))
    json.dump(d, sys.stdout if len(sys.argv) < 2 else open(sys.argv[1], "w"), sort_keys=True)
