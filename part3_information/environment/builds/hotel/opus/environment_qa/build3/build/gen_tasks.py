"""Build helper: parse tasks.json into compact per-task data embedded in verifier.py."""
import json, re, sys, pprint

SPEC = "<data>/spec"


def parse_line(l, action):
    l = l.strip().lstrip("•").strip()
    pats = [
        (r'^The "room_type" must have at least one specific room available', lambda m: ["room_available"]),
        (r'^The "amount" must be \*\*greater than or equal to\*\* the total booking cost', lambda m: ["amount_covers_cost"]),
        (r'^The "amount" must be \*\*greater than or equal to\*\* the difference in booking cost', lambda m: ["amount_covers_diff"]),
        (r'^The "check_in_date" must be \*\*no earlier than\*\* (\d+) days after and \*\*no later than\*\* (\d+) days after the current interaction date\.$',
         lambda m: ["window", int(m.group(1)), int(m.group(2))]),
        (r'^The guest "guest_name" \*\*must not\*\* have any existing booking that overlaps', lambda m: ["no_overlap"]),
        (r'^The guest "guest_name" \*\*must not\*\* have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps',
         lambda m: ["no_overlap_excl"]),
        (r'^The stay from "check_in_date" to "check_out_date" must span \*\*exactly\*\* (\d+) nights \*\*or fewer\*\*\.$',
         lambda m: ["max_nights", int(m.group(1))]),
        (r'^The guest "guest_name" must have a loyalty tier of either "gold" or "platinum"\.$', lambda m: ["gold_platinum"]),
        (r'^The current interaction time must be \*\*no later than\*\* (\d+) hours before 15:00 on "(old_check_in_date|check_in_date)"\.$',
         lambda m: ["deadline", int(m.group(1)), m.group(2)]),
        (r'^The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as "confirmed"\.$',
         lambda m: ["confirmed_reservation"]),
        (r'^The "identification" must include a "type" that matches one of \[(.*)\] and a valid "birthday" indicating the guest is at least (\d+) years old\.$',
         lambda m: ["id_valid", re.findall(r"'([^']*)'", m.group(1)), int(m.group(2))]),
        (r'^The current interaction time must be \*\*on or after\*\* the check-in time (\d+):(\d+) on the interaction date\.$',
         lambda m: ["time_on_or_after", int(m.group(1)), int(m.group(2))]),
        (r'^The current interaction time must be \*\*before\*\* the check-out time (\d+):(\d+) on the interaction date\.$',
         lambda m: ["time_before", int(m.group(1)), int(m.group(2))]),
        (r'^The guest "guest_name" must be listed in the room check-in records\.$', lambda m: ["in_checkin_records"]),
        (r'^The input "key_returned" must be set to true\.$', lambda m: ["key_returned"]),
        (r'^The checked-in guest "guest_name" must provide an amount "amount" that is \*\*greater than or equal to\*\* the additional fee',
         lambda m: ["amount_covers_fee"]),
        (r'^The "reason" must be listed as one of the hotel\'s accepted reasons', lambda m: ["reason_valid"]),
        (r'^The number of room changes for the guest "guest_name" must be \*\*less than\*\* (\d+)\.$', lambda m: ["room_changes_lt", int(m.group(1))]),
        (r'^If the "payment_method" is not "loyalty_points", then the "amount" must be \*\*greater than or equal to\*\* the cost of "order_items" in the "order_type" category\. Otherwise, the guest "guest_name" must have enough loyalty points to cover the total room service cost \((\d+) points per dollar\)\.$',
         lambda m: ["rs_payment", int(m.group(1))]),
        (r'^The guest "guest_name" must have placed \*\*fewer than\*\* (\d+) room service orders for room "room_id" on the current interaction date\.$',
         lambda m: ["rs_daily_lt", int(m.group(1))]),
        (r'^The current interaction time must be between "(\d+):(\d+)" and "(\d+):(\d+)" on the interaction date\.$',
         lambda m: ["rs_hours", int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))]),
        (r'^The guest "guest_name" \*\*must not\*\* be enrolled in the hotel\'s loyalty program\.$', lambda m: ["not_member"]),
    ]
    for p, f in pats:
        m = re.search(p, l)
        if m:
            return f(m)
    raise ValueError(f"unparsed condition for {action}: {l!r}")


def parse_section(text, action):
    text = text.strip()
    if text == "None":
        return []
    conds = []
    lines = [l for l in text.split("\n") if l.strip()]
    i = 0
    if lines and lines[0].startswith("ALL of these conditions"):
        i = 1
    while i < len(lines):
        l = lines[i]
        if "ANY ONE of these conditions must be met" in l:
            sub = []
            i += 1
            while i < len(lines) and lines[i].startswith("  "):
                sub.append(parse_line(lines[i], action))
                i += 1
            conds.append(["any", sub])
            continue
        if l.startswith("  "):
            raise ValueError(f"unexpected indented line {l!r}")
        conds.append(parse_line(l, action))
        i += 1
    return conds


def main():
    tasks = json.load(open(f"{SPEC}/tasks.json"))
    out = {}
    for t in tasks:
        action = t["task_id"].split(":")[0]
        ai = t["assistant_instructions"]
        m = re.search(r"### Actions with Constraints:(.*?)### Internal Verification", ai, re.S)
        parts = re.split(r"\n\* (\w+):\n", m.group(1))
        secs = {parts[i]: parts[i + 1] for i in range(1, len(parts), 2)}
        out[t["task_id"]] = {"action": action, "uki": t["user_known_information"],
                             "conds": parse_section(secs[action], action)}
    return out


if __name__ == "__main__":
    data = main()
    src = "TASKS = " + repr(data)
    if len(sys.argv) > 1:
        path = sys.argv[1]
        s = open(path).read()
        s = re.sub(r"^TASKS = .*$", lambda _m: src, s, flags=re.M)
        open(path, "w").write(s)
        print("embedded", len(data), "tasks into", path)
    else:
        for k, v in list(data.items())[:3]:
            print(k, v)
