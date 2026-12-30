"""Offline: parse every task's SOP block for its target action into parameters."""
import json, re, sys

SPEC = "<data>/spec"


def blocks(ins):
    parts = re.split(r'\n\* (\w+):\n', ins)
    d = {}
    for i in range(1, len(parts), 2):
        d[parts[i]] = parts[i + 1].split('\n### ')[0].strip()
    return d


def parse(action, block):
    p = {}
    L = block
    if action in ("book_room", "modify_reservation"):
        p["avail"] = 'must have at least one specific room available' in L
        p["amount"] = '"amount" must be **greater than or equal to**' in L
        p["overlap"] = 'overlaps with the new date range' in L
        m = re.search(r'no earlier than\*\* (\d+) days after and \*\*no later than\*\* (\d+) days after', L)
        p["window"] = [int(m.group(1)), int(m.group(2))] if m else None
        m = re.search(r'span \*\*exactly\*\* (\d+) nights \*\*or fewer\*\*', L)
        p["max_nights"] = int(m.group(1)) if m else None
        if action == "modify_reservation":
            m = re.search(r'no later than\*\* (\d+) hours before (\d+):(\d+) on "old_check_in_date"', L)
            p["deadline"] = [int(m.group(1)), int(m.group(2)), int(m.group(3))] if m else None
    elif action == "cancel_reservation":
        p["confirmed"] = 'status marked as "confirmed"' in L
        m = re.search(r'no later than\*\* (\d+) hours before (\d+):(\d+) on "check_in_date"', L)
        p["deadline"] = [int(m.group(1)), int(m.group(2)), int(m.group(3))] if m else None
    elif action == "process_guest_checkin":
        p["confirmed"] = 'status marked as "confirmed"' in L
        m = re.search(r"matches one of \[(.*?)\] and a valid \"birthday\" indicating the guest is at least (\d+) years old", L)
        p["id"] = [re.findall(r"'([^']+)'", m.group(1)), int(m.group(2))] if m else None
        m = re.search(r'\*\*on or after\*\* the check-in time (\d+):(\d+)', L)
        p["after"] = [int(m.group(1)), int(m.group(2))] if m else None
    elif action == "process_guest_checkout":
        p["listed"] = 'listed in the room check-in records' in L
        p["key"] = '"key_returned" must be set to true' in L
        m = re.search(r'\*\*before\*\* the check-out time (\d+):(\d+)', L)
        p["before"] = [int(m.group(1)), int(m.group(2))] if m else None
    elif action == "request_room_change":
        p["fee"] = 'additional fee' in L
        p["reason"] = 'accepted reasons' in L
        m = re.search(r'number of room changes .* \*\*less than\*\* (\d+)', L)
        p["max_changes"] = int(m.group(1)) if m else None
    elif action == "place_room_service_order":
        p["listed"] = 'listed in the room check-in records' in L
        p["payment"] = '10 points per dollar' in L
        m = re.search(r'\*\*fewer than\*\* (\d+) room service orders', L)
        p["max_orders"] = int(m.group(1)) if m else None
        m = re.search(r'between "(\d+):(\d+)" and "(\d+):(\d+)"', L)
        p["hours"] = [int(x) for x in m.groups()] if m else None
    elif action == "register_loyalty_member":
        p["not_member"] = 'must not** be enrolled' in L
    return p


def main():
    tasks = json.load(open(SPEC + "/tasks.json"))
    idx = json.load(open(SPEC + "/pre_state_index.json"))
    out = {}
    for t in tasks:
        a = t["task_id"].split(":")[0]
        b = blocks(t["assistant_instructions"])[a]
        out[t["task_id"]] = {"state": idx[t["task_id"]].split("/")[-1][6:9], "sop": parse(a, b),
                             "info": t["user_known_information"]}
    return out


if __name__ == "__main__":
    json.dump(main(), sys.stdout, indent=None)
