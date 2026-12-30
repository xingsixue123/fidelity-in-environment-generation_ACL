"""Regenerate the embedded task table in verifier.py from spec/tasks.json.

Usage: python3 tests/build_task_data.py [path/to/tasks.json]
Parses the SOP constraints of each task's *target* action (the action named in
the task id) into a small rule tree and writes it between the
@@TASKS_BEGIN@@ / @@TASKS_END@@ markers of verifier.py.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SPEC = "<data>/tasks.json"

PATS = [
    ("avail", r'^The "room_type" must have at least one specific room available for every date from "check_in_date" up to \(but not including\) "check_out_date"\.$'),
    ("amount_book", r'^The "amount" must be \*\*greater than or equal to\*\* the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date"\.$'),
    ("amount_modify", r'^The "amount" must be \*\*greater than or equal to\*\* the difference in booking cost when modifying'),
    ("no_overlap", r'^The guest "guest_name" \*\*must not\*\* have any existing booking that overlaps'),
    ("no_overlap_excl", r'^The guest "guest_name" \*\*must not\*\* have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps'),
    ("checkin_window", r'^The "check_in_date" must be \*\*no earlier than\*\* (\d+) days after and \*\*no later than\*\* (\d+) days after the current interaction date\.$'),
    ("advance_hours", r'^The current interaction time must be \*\*no later than\*\* (\d+) hours before (\d{1,2}):(\d{2}) on "(\w+)"\.$'),
    ("max_nights", r'^The stay from "check_in_date" to "check_out_date" must span \*\*exactly\*\* (\d+) nights \*\*or fewer\*\*\.$'),
    ("tier", r'^The guest "guest_name" must have a loyalty tier of either (.*)\.$'),
    ("confirmed_res", r'^The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as "confirmed"\.$'),
    ("valid_id", r'^The "identification" must include a "type" that matches one of \[(.*)\] and a valid "birthday" indicating the guest is at least (\d+) years old\.$'),
    ("after_time", r'^The current interaction time must be \*\*on or after\*\* the check-in time (\d{1,2}):(\d{2}) on the interaction date\.$'),
    ("checked_in", r'^The guest "guest_name" must be listed in the room check-in records\.$'),
    ("key_returned", r'^The input "key_returned" must be set to true\.$'),
    ("before_time", r'^The current interaction time must be \*\*before\*\* the check-out time (\d{1,2}):(\d{2}) on the interaction date\.$'),
    ("change_fee", r'^The checked-in guest "guest_name" must provide an amount "amount" that is \*\*greater than or equal to\*\* the additional fee'),
    ("valid_reason", r"^The \"reason\" must be listed as one of the hotel's accepted reasons for requesting a room change\.$"),
    ("max_changes", r'^The number of room changes for the guest "guest_name" must be \*\*less than\*\* (\d+)\.$'),
    ("rs_payment", r'^If the "payment_method" is not "loyalty_points", then the "amount" must be \*\*greater than or equal to\*\* the cost of "order_items" in the "order_type" category\. Otherwise, the guest "guest_name" must have enough loyalty points to cover the total room service cost \((\d+) points per dollar\)\.$'),
    ("max_orders", r'^The guest "guest_name" must have placed \*\*fewer than\*\* (\d+) room service orders for room "room_id" on the current interaction date\.$'),
    ("time_between", r'^The current interaction time must be between "(\d{1,2}):(\d{2})" and "(\d{1,2}):(\d{2})" on the interaction date\.$'),
    ("not_member", r"^The guest \"guest_name\" \*\*must not\*\* be enrolled in the hotel's loyalty program\.$"),
]


def parse_line(s):
    for kind, pat in PATS:
        m = re.search(pat, s)
        if not m:
            continue
        g = m.groups()
        if kind == "checkin_window":
            return [kind, int(g[0]), int(g[1])]
        if kind == "advance_hours":
            return [kind, int(g[0]), int(g[1]) * 60 + int(g[2]), g[3]]
        if kind in ("max_nights", "max_changes", "max_orders", "rs_payment"):
            return [kind, int(g[0])]
        if kind == "tier":
            return [kind, re.findall(r'"([^"]+)"', g[0])]
        if kind == "valid_id":
            return [kind, re.findall(r"'([^']+)'", g[0]), int(g[1])]
        if kind in ("after_time", "before_time"):
            return [kind, int(g[0]) * 60 + int(g[1])]
        if kind == "time_between":
            return [kind, int(g[0]) * 60 + int(g[1]), int(g[2]) * 60 + int(g[3])]
        return [kind]
    raise ValueError("unrecognised constraint: " + s)


def parse_section(body):
    """Return ["all", [...]] rule tree for one action's constraint text."""
    body = body.strip()
    if body == "None":
        return ["all", []]
    top = []
    current_any = None
    for line in body.split("\n"):
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip(" "))
        s = line.strip().lstrip("•").strip()
        if s == "ALL of these conditions must be met:":
            continue
        if s == "ANY ONE of these conditions must be met:":
            current_any = ["any", []]
            top.append(current_any)
            continue
        rule = parse_line(s)
        if indent > 0 and current_any is not None:
            current_any[1].append(rule)
        else:
            current_any = None
            top.append(rule)
    return ["all", top]


def section(ai, action):
    m = re.search(r"\n\* " + re.escape(action) + r":\n(.*?)(?=\n\* [a-z_]+:\n|\n### )", ai, re.S)
    return m.group(1) if m else "None"


def build(tasks_path):
    tasks = json.load(open(tasks_path, encoding="utf-8"))
    out = {}
    for t in tasks:
        action = t["task_id"].split(":")[0]
        out[t["task_id"]] = {
            "action": action,
            "info": t["user_known_information"],
            "rules": parse_section(section(t["assistant_instructions"], action)),
        }
    return out


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else SPEC
    data = build(path)
    lines = ["TASKS = {\n"]
    for tid, d in data.items():
        lines.append(f"    {tid!r}: {d!r},\n")
    lines.append("}\n")
    vpath = os.path.join(ROOT, "verifier.py")
    src = open(vpath, encoding="utf-8").read()
    a = src.index("# @@TASKS_BEGIN@@\n") + len("# @@TASKS_BEGIN@@\n")
    b = src.index("# @@TASKS_END@@")
    src = src[:a] + "".join(lines) + src[b:]
    open(vpath, "w", encoding="utf-8").write(src)
    print("wrote", len(data), "tasks")


if __name__ == "__main__":
    main()
