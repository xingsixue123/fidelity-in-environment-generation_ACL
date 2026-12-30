"""Build-time helper: parse tasks.json into the TASKS table embedded in verifier.py.

Rebuild verifier.py (from the deliverable directory):
    python3 tools/build_tasks.py > tools/tasks_literal.py
    cat tools/verifier_body.py tools/tasks_literal.py > verifier.py
"""
import json, os, re, sys

SPEC = os.environ.get('EDRIFT_SPEC', '<data>/spec')


def sections(s):
    m = s.split('### Actions with Constraints:')[1].split('### Internal Verification Functions:')[0]
    parts = re.split(r'\n\* (\w+):\n', m)
    return {parts[k]: parts[k + 1].strip() for k in range(1, len(parts), 2)}


def parse_line(l, act):
    if l == 'None':
        return None
    if 'must have at least one specific room available' in l:
        return {'c': 'avail'}
    if 'total booking cost' in l:
        return {'c': 'amount_total'}
    if 'difference in booking cost' in l:
        return {'c': 'amount_diff'}
    if 'overlaps with the new date range' in l:
        return {'c': 'no_overlap'}
    m = re.search(r'"check_in_date" must be \*\*no earlier than\*\* (\d+) days after and \*\*no later than\*\* (\d+) days after the current interaction date', l)
    if m:
        return {'c': 'window', 'lo': int(m.group(1)), 'hi': int(m.group(2))}
    m = re.search(r'current interaction time must be \*\*no later than\*\* (\d+) hours before 15:00 on "(\w+)"', l)
    if m:
        return {'c': 'hours_before', 'h': int(m.group(1)), 'ref': m.group(2)}
    m = re.search(r'must span \*\*exactly\*\* (\d+) nights \*\*or fewer\*\*', l)
    if m:
        return {'c': 'max_nights', 'n': int(m.group(1))}
    if 'must have a loyalty tier of either "gold" or "platinum"' in l:
        return {'c': 'tier', 'tiers': ['gold', 'platinum']}
    if 'must have a reservation from "check_in_date" to "check_out_date" with status marked as "confirmed"' in l:
        return {'c': 'confirmed_res'}
    m = re.search(r'"identification" must include a "type" that matches one of (\[.*?\]) and a valid "birthday" indicating the guest is at least (\d+) years old', l)
    if m:
        return {'c': 'id_valid', 'types': json.loads(m.group(1).replace("'", '"')), 'age': int(m.group(2))}
    m = re.search(r'\*\*on or after\*\* the check-in time (\d{1,2}:\d{2}) on the interaction date', l)
    if m:
        return {'c': 'at_or_after', 't': m.group(1)}
    m = re.search(r'\*\*before\*\* the check-out time (\d{1,2}:\d{2}) on the interaction date', l)
    if m:
        return {'c': 'before', 't': m.group(1)}
    if 'must be listed in the room check-in records' in l:
        return {'c': 'checked_in'}
    if 'input "key_returned" must be set to true' in l:
        return {'c': 'key_true'}
    if 'additional fee for changing from the original room type' in l:
        return {'c': 'rc_fee'}
    if '"reason" must be listed as one of the hotel\'s accepted reasons' in l:
        return {'c': 'rc_reason'}
    m = re.search(r'number of room changes for the guest "guest_name" must be \*\*less than\*\* (\d+)', l)
    if m:
        return {'c': 'rc_count', 'n': int(m.group(1))}
    if 'If the "payment_method" is not "loyalty_points"' in l and '10 points per dollar' in l:
        return {'c': 'rs_payment', 'ppd': 10}
    m = re.search(r'placed \*\*fewer than\*\* (\d+) room service orders for room "room_id" on the current interaction date', l)
    if m:
        return {'c': 'rs_count', 'n': int(m.group(1))}
    m = re.search(r'current interaction time must be between "(\d{1,2}:\d{2})" and "(\d{1,2}:\d{2})" on the interaction date', l)
    if m:
        return {'c': 'rs_window', 'a': m.group(1), 'b': m.group(2)}
    if '**must not** be enrolled in the hotel\'s loyalty program' in l:
        return {'c': 'not_member'}
    raise ValueError('UNPARSED [%s] %s' % (act, l))


def parse_section(txt, act):
    conds = []
    any_group = None
    for raw in txt.split('\n'):
        if not raw.strip():
            continue
        stripped = raw.strip()
        indented = raw.startswith('  ')
        body = stripped[1:].strip() if stripped.startswith('•') else stripped
        if body.startswith('ALL of these conditions must be met'):
            any_group = None
            continue
        if body.startswith('ANY ONE of these conditions must be met'):
            any_group = {'c': 'any', 'of': []}
            conds.append(any_group)
            continue
        c = parse_line(body, act)
        if c is None:
            continue
        if indented and any_group is not None:
            any_group['of'].append(c)
        else:
            any_group = None
            conds.append(c)
    return conds


def main():
    tasks = json.load(open(os.path.join(SPEC, 'tasks.json')))
    out = {}
    for t in tasks:
        tid = t['task_id']
        act = tid.split(':')[0]
        sec = sections(t['assistant_instructions'])[act]
        out[tid] = {'action': act, 'known': t['user_known_information'], 'conds': parse_section(sec, act)}
    def key(x):
        a, b = x.split(':')
        return a, int(b)
    lines = ['TASKS = {']
    for tid in sorted(out, key=key):
        lines.append('    %r: %r,' % (tid, out[tid]))
    lines.append('}')
    sys.stdout.write('\n'.join(lines) + '\n')


if __name__ == '__main__':
    main()
