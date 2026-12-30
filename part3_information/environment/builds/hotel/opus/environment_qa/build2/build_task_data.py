"""Build-time helper: parse tasks.json into the compact TASKS table embedded in verifier.py.

    python3 build_task_data.py [path/to/spec]        # rewrites the TASKS block in verifier.py

Every SOP line of the target action must match one of the known templates (asserted), so a
spec change cannot be silently mis-parsed.  verifier.py itself never reads tasks.json.
"""

import json
import os
import re
import sys

SPEC = "<data>/spec"
HERE = os.path.dirname(os.path.abspath(__file__))

TEMPLATES = [
    (r'The "room_type" must have at least one specific room available for every date from '
     r'"check_in_date" up to \(but not including\) "check_out_date"\.', lambda m: {"k": "avail"}),
    (r'The "amount" must be \*\*greater than or equal to\*\* the total booking cost for the selected '
     r'"room_type" from "check_in_date" to "check_out_date"\.', lambda m: {"k": "amount_cost"}),
    (r'The "amount" must be \*\*greater than or equal to\*\* the difference in booking cost when '
     r'modifying from the original stay \("old_check_in_date" to "old_check_out_date"\) to the new '
     r'stay \("check_in_date" to "check_out_date"\) with a new room type "room_type"\.',
     lambda m: {"k": "amount_diff"}),
    (r'The "check_in_date" must be \*\*no earlier than\*\* (\d+) days after and \*\*no later than\*\* '
     r'(\d+) days after the current interaction date\.',
     lambda m: {"k": "window", "min": int(m.group(1)), "max": int(m.group(2))}),
    (r'The guest "guest_name" \*\*must not\*\* have any existing booking that overlaps with the new '
     r'date range from "check_in_date" to "check_out_date" when booking\.',
     lambda m: {"k": "no_overlap"}),
    (r'The guest "guest_name" \*\*must not\*\* have any existing booking, excluding the one from '
     r'"old_check_in_date" to "old_check_out_date", that overlaps with the new date range from '
     r'"check_in_date" to "check_out_date" when modifying their reservation\.',
     lambda m: {"k": "no_overlap_excl"}),
    (r'The stay from "check_in_date" to "check_out_date" must span \*\*exactly\*\* (\d+) nights '
     r'\*\*or fewer\*\*\.', lambda m: {"k": "max_nights", "n": int(m.group(1))}),
    (r'The guest "guest_name" must have a loyalty tier of either "gold" or "platinum"\.',
     lambda m: {"k": "tier_gold_plat"}),
    (r'The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with '
     r'status marked as "confirmed"\.', lambda m: {"k": "status_confirmed"}),
    (r'The current interaction time must be \*\*no later than\*\* (\d+) hours before (\d+):(\d+) on '
     r'"(check_in_date|old_check_in_date)"\.',
     lambda m: {"k": "deadline", "hours": int(m.group(1)), "hh": int(m.group(2)),
                "mm": int(m.group(3)), "ref": m.group(4)}),
    (r'The "identification" must include a "type" that matches one of (\[.*?\]) and a valid '
     r'"birthday" indicating the guest is at least (\d+) years old\.',
     lambda m: {"k": "id_check", "types": json.loads(m.group(1).replace("'", '"')),
                "min_age": int(m.group(2))}),
    (r'The current interaction time must be \*\*on or after\*\* the check-in time (\d+):(\d+) on the '
     r'interaction date\.', lambda m: {"k": "time_on_or_after", "hh": int(m.group(1)),
                                        "mm": int(m.group(2))}),
    (r'The guest "guest_name" must be listed in the room check-in records\.',
     lambda m: {"k": "in_checkin_records"}),
    (r'The input "key_returned" must be set to true\.', lambda m: {"k": "key_returned"}),
    (r'The current interaction time must be \*\*before\*\* the check-out time (\d+):(\d+) on the '
     r'interaction date\.', lambda m: {"k": "time_before", "hh": int(m.group(1)),
                                        "mm": int(m.group(2))}),
    (r'The checked-in guest "guest_name" must provide an amount "amount" that is \*\*greater than or '
     r'equal to\*\* the additional fee for changing from the original room type to "room_type" for '
     r'the remaining nights between the current interaction date and the "check_out_date" in their '
     r'reservation\.', lambda m: {"k": "change_fee"}),
    (r'The "reason" must be listed as one of the hotel\'s accepted reasons for requesting a room '
     r'change\.', lambda m: {"k": "reason_valid"}),
    (r'The number of room changes for the guest "guest_name" must be \*\*less than\*\* (\d+)\.',
     lambda m: {"k": "max_changes", "n": int(m.group(1))}),
    (r'If the "payment_method" is not "loyalty_points", then the "amount" must be \*\*greater than or '
     r'equal to\*\* the cost of "order_items" in the "order_type" category\. Otherwise, the guest '
     r'"guest_name" must have enough loyalty points to cover the total room service cost \((\d+) '
     r'points per dollar\)\.', lambda m: {"k": "rs_payment", "ppd": int(m.group(1))}),
    (r'The guest "guest_name" must have placed \*\*fewer than\*\* (\d+) room service orders for room '
     r'"room_id" on the current interaction date\.', lambda m: {"k": "rs_daily", "n": int(m.group(1))}),
    (r'The current interaction time must be between "(\d+):(\d+)" and "(\d+):(\d+)" on the '
     r'interaction date\.', lambda m: {"k": "rs_hours", "start": [int(m.group(1)), int(m.group(2))],
                                        "end": [int(m.group(3)), int(m.group(4))]}),
    (r'The guest "guest_name" \*\*must not\*\* be enrolled in the hotel\'s loyalty program\.',
     lambda m: {"k": "not_member"}),
]


def parse_line(text):
    for pat, fn in TEMPLATES:
        m = re.fullmatch(pat, text)
        if m:
            return fn(m)
    raise ValueError("unrecognised SOP line: %r" % text)


def sections(instr):
    body = instr.split("### Actions with Constraints:")[1].split("### Internal Verification Functions:")[0]
    parts = re.split(r"\n\* (\w+):\n", "\n" + body)
    return {parts[i]: parts[i + 1].strip() for i in range(1, len(parts), 2)}


def parse_section(text):
    """-> list of conditions (implicit AND); an "any" node holds alternatives."""
    if text == "None":
        return []
    lines = [l for l in text.split("\n") if l.strip()]
    conds = []
    for line in lines:
        if line.strip() == "ALL of these conditions must be met:":
            continue
        if line.startswith("  • "):
            assert conds and conds[-1]["k"] == "any", line
            conds[-1]["of"].append(parse_line(line[4:].strip()))
        elif line.startswith("• "):
            rest = line[2:].strip()
            if rest == "ANY ONE of these conditions must be met:":
                conds.append({"k": "any", "of": []})
            else:
                conds.append(parse_line(rest))
        else:
            conds.append(parse_line(line.strip()))
    return conds


def build(spec):
    tasks = json.load(open(os.path.join(spec, "tasks.json"), encoding="utf-8"))
    out = {}
    for t in tasks:
        action = t["task_id"].split(":")[0]
        sec = sections(t["assistant_instructions"])
        out[t["task_id"]] = {"action": action, "uki": t["user_known_information"],
                             "conds": parse_section(sec[action])}
    return out


def render(table):
    lines = ["TASKS = {"]
    for tid, d in table.items():
        lines.append("    %r: %r," % (tid, d))  # repr gives exact Python literals
    lines.append("}")
    return "\n".join(lines)


def main():
    spec = sys.argv[1] if len(sys.argv) > 1 else SPEC
    table = build(spec)
    path = os.path.join(HERE, "verifier.py")
    src = open(path, encoding="utf-8").read()
    begin, end = "# BEGIN TASKS (generated by build_task_data.py)\n", "# END TASKS\n"
    i, j = src.index(begin) + len(begin), src.index(end)
    src = src[:i] + render(table) + "\n" + src[j:]
    open(path, "w", encoding="utf-8").write(src)
    print("wrote %d tasks into %s" % (len(table), path))


if __name__ == "__main__":
    main()
