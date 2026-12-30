"""Dev tool: parse tasks.json SOPs into structured conditions and embed them
(plus the task -> pre-state map) into verifier.py / env.py between markers."""
import json, os, re, sys

SPEC = "<data>/spec"
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def section(instr, act):
    i = instr.find("* " + act + ":")
    assert i >= 0, act
    ends = [x for x in (instr.find("\n* ", i + 3), instr.find("### Internal", i)) if x > 0]
    return instr[i:min(ends)].strip()


PATTERNS = [
    (r'The "room_type" must have at least one specific room available for every date from "check_in_date" up to \(but not including\) "check_out_date"\.', lambda m: ["avail"]),
    (r'The "amount" must be \*\*greater than or equal to\*\* the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date"\.', lambda m: ["amount_book"]),
    (r'The "amount" must be \*\*greater than or equal to\*\* the difference in booking cost when modifying', lambda m: ["amount_modify"]),
    (r'The guest "guest_name" \*\*must not\*\* have any existing booking that overlaps with the new date range', lambda m: ["no_overlap"]),
    (r'The guest "guest_name" \*\*must not\*\* have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps', lambda m: ["no_overlap_excl"]),
    (r'The "check_in_date" must be \*\*no earlier than\*\* (\d+) days after and \*\*no later than\*\* (\d+) days after the current interaction date\.', lambda m: ["window", int(m.group(1)), int(m.group(2))]),
    (r'The current interaction time must be \*\*no later than\*\* (\d+) hours before 15:00 on "(old_check_in_date|check_in_date)"\.', lambda m: ["lead", int(m.group(1)), m.group(2)]),
    (r'The stay from "check_in_date" to "check_out_date" must span \*\*exactly\*\* (\d+) nights \*\*or fewer\*\*\.', lambda m: ["nights_max", int(m.group(1))]),
    (r'The guest "guest_name" must have a loyalty tier of either "gold" or "platinum"\.', lambda m: ["tier_gold_plat"]),
    (r'The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as "confirmed"\.', lambda m: ["confirmed_res"]),
    (r'The "identification" must include a "type" that matches one of \[(.*?)\] and a valid "birthday" indicating the guest is at least (\d+) years old\.', lambda m: ["id_valid", re.findall(r"'([^']+)'", m.group(1)), int(m.group(2))]),
    (r'The current interaction time must be \*\*on or after\*\* the check-in time (\d+:\d+) on the interaction date\.', lambda m: ["checkin_time", m.group(1)]),
    (r'The guest "guest_name" must be listed in the room check-in records\.', lambda m: ["checked_in"]),
    (r'The input "key_returned" must be set to true\.', lambda m: ["key_true"]),
    (r'The current interaction time must be \*\*before\*\* the check-out time (\d+:\d+) on the interaction date\.', lambda m: ["checkout_time", m.group(1)]),
    (r'The checked-in guest "guest_name" must provide an amount "amount" that is \*\*greater than or equal to\*\* the additional fee', lambda m: ["rc_fee"]),
    (r'The "reason" must be listed as one of the hotel\'s accepted reasons for requesting a room change\.', lambda m: ["rc_reason"]),
    (r'The number of room changes for the guest "guest_name" must be \*\*less than\*\* (\d+)\.', lambda m: ["rc_count", int(m.group(1))]),
    (r'If the "payment_method" is not "loyalty_points", then the "amount" must be \*\*greater than or equal to\*\* the cost of "order_items" in the "order_type" category\. Otherwise, the guest "guest_name" must have enough loyalty points to cover the total room service cost \((\d+) points per dollar\)\.', lambda m: ["rs_payment", int(m.group(1))]),
    (r'The guest "guest_name" must have placed \*\*fewer than\*\* (\d+) room service orders for room "room_id" on the current interaction date\.', lambda m: ["rs_limit", int(m.group(1))]),
    (r'The current interaction time must be between "(\d+:\d+)" and "(\d+:\d+)" on the interaction date\.', lambda m: ["rs_window", m.group(1), m.group(2)]),
    (r'The guest "guest_name" \*\*must not\*\* be enrolled in the hotel\'s loyalty program\.', lambda m: ["not_member"]),
]


def parse_leaf(text):
    text = text.strip().lstrip("•").strip()
    for pat, mk in PATTERNS:
        m = re.fullmatch(pat + r".*", text) if pat.endswith("modifying") or pat.endswith("overlaps") or pat.endswith("additional fee") or pat.endswith("new date range") else re.fullmatch(pat, text)
        if m:
            return mk(m)
    raise ValueError("unparsed condition: %r" % text)


def parse_sop(sec):
    lines = sec.split("\n")[1:]
    if lines == ["None"] or not lines:
        return []
    if not lines[0].startswith("ALL of these"):
        assert len(lines) == 1, lines
        return [parse_leaf(lines[0])]
    conds, i = [], 1
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("• ANY ONE of these conditions must be met"):
            sub, i = [], i + 1
            while i < len(lines) and lines[i].startswith("  •"):
                sub.append(parse_leaf(lines[i]))
                i += 1
            conds.append(["any", sub])
            continue
        assert ln.startswith("• "), ln
        conds.append(parse_leaf(ln))
        i += 1
    return conds


def main():
    tasks = json.load(open(os.path.join(SPEC, "tasks.json")))
    index = json.load(open(os.path.join(SPEC, "pre_state_index.json")))
    out = {}
    for t in tasks:
        act = t["task_id"].split(":")[0]
        out[t["task_id"]] = {
            "action": act,
            "known": t["user_known_information"],
            "sop": parse_sop(section(t["assistant_instructions"], act)),
        }
    data = json.dumps(out, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    idx = json.dumps({k: os.path.basename(v) for k, v in index.items()}, sort_keys=True, separators=(",", ":"))
    for fname, marker, payload in (("verifier.py", "TASKS_JSON", data), ("env.py", "INDEX_JSON", idx)):
        path = os.path.join(HERE, fname)
        src = open(path).read()
        start = "# <%s>\n" % marker
        end = "# </%s>\n" % marker
        a, b = src.index(start) + len(start), src.index(end)
        chunks = [payload[i:i + 100] for i in range(0, len(payload), 100)]
        body = "_%s = (\n" % marker + "".join("    %r\n" % c for c in chunks) + ")\n"
        open(path, "w").write(src[:a] + body + src[b:])
        print("wrote", fname, len(payload))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "dump":
        tasks = json.load(open(os.path.join(SPEC, "tasks.json")))
        for t in tasks:
            act = t["task_id"].split(":")[0]
            print(t["task_id"], json.dumps(parse_sop(section(t["assistant_instructions"], act))))
    else:
        main()
