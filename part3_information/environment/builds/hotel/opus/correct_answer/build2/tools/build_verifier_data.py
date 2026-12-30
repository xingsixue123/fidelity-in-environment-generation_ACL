"""Build-time helper: turns spec/tasks.json into the compact TASKS table embedded in verifier.py
and refreshes verifier.py's embedded fallback copy of env.py.

Run:  python3 tools/build_verifier_data.py [spec_dir]            # print the TASKS literal
      python3 tools/build_verifier_data.py [spec_dir] --write    # rewrite the generated sections of verifier.py
It is NOT used at verification time (the verifier reads no files).
"""
import os
import json
import re
import sys

_ARGS = [a for a in sys.argv[1:] if not a.startswith('--')]
SPEC = _ARGS[0] if _ARGS else \
    '<data>/spec'

# Hand-curated alternative readings taken from the natural-language prompt where it contradicts
# user_known_information (only modify_reservation tasks are affected).  Values not stated in the
# prompt (or given as UNKNOWN_PLACEHOLDER / "as needed") are taken from user_known_information.
PROMPT_READINGS = {
    'modify_reservation:7': {'room_type': 'double'},
    'modify_reservation:8': {'guest_name': 'John Doe', 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04',
                             'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'room_type': 'single'},
    'modify_reservation:9': {'room_type': 'double', 'amount': 330},
    'modify_reservation:14': {'check_in_date': '2024-12-04', 'check_out_date': '2024-12-08', 'room_type': 'suite', 'amount': 320},
    'modify_reservation:16': {'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06',
                              'check_in_date': '2024-12-05', 'check_out_date': '2024-12-08', 'room_type': 'single'},
    'modify_reservation:17': {'check_out_date': '2024-12-08', 'room_type': 'double'},
    'modify_reservation:20': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'room_type': 'single'},
    'modify_reservation:21': {'amount': 220},
    'modify_reservation:27': {'check_in_date': '2024-12-04', 'check_out_date': '2024-12-07', 'room_type': 'single'},
    'modify_reservation:28': {'amount': 220},
    'modify_reservation:30': {'room_type': 'single'},
    'modify_reservation:31': {'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14'},
    'modify_reservation:35': {'check_out_date': '2024-12-12', 'room_type': 'single'},
    'modify_reservation:36': {'room_type': 'double'},
    'modify_reservation:39': {'guest_name': 'John Doe', 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04',
                              'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'},
    'modify_reservation:40': {'amount': 220},
    'modify_reservation:44': {'room_type': 'double'},
    'modify_reservation:45': {'guest_name': 'John Doe', 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04',
                              'check_in_date': '2024-12-02', 'check_out_date': '2024-12-05', 'room_type': 'double', 'amount': 60},
    'modify_reservation:48': {'amount': 0},
    'modify_reservation:49': {'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-13',
                              'check_in_date': '2024-12-11', 'check_out_date': '2024-12-14', 'room_type': 'suite'},
    'modify_reservation:50': {'room_type': 'double'},
    'modify_reservation:58': {'room_type': 'double'},
    'modify_reservation:59': {'room_type': 'double'},
    'modify_reservation:60': {'check_out_date': '2024-12-08'},
    'modify_reservation:63': {'amount': 220},
    'modify_reservation:64': {'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09'},
    'modify_reservation:67': {'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12',
                              'check_in_date': '2024-12-11', 'check_out_date': '2024-12-13'},
    'modify_reservation:69': {'check_in_date': '2024-12-11'},
    'modify_reservation:70': {'check_out_date': '2024-12-07'},
    'modify_reservation:72': {'amount': 220},
    'modify_reservation:73': {'amount': 220},
    'modify_reservation:78': {'check_in_date': '2024-12-11', 'room_type': 'single'},
    'modify_reservation:79': {'check_in_date': '2024-12-10', 'check_out_date': '2024-12-12', 'room_type': 'double'},
    'modify_reservation:82': {'guest_name': 'Alice Carter', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12',
                              'check_in_date': '2024-12-10', 'check_out_date': '2024-12-12', 'room_type': 'double', 'amount': 220},
    'modify_reservation:84': {'amount': 320},
    'modify_reservation:91': {'check_in_date': '2024-12-13', 'check_out_date': '2024-12-14', 'room_type': 'double'},
    'modify_reservation:92': {'check_out_date': '2024-12-12', 'room_type': 'single'},
}


def section(instr, action):
    i = instr.find('### Actions with Constraints:')
    j = instr.find('### Internal Verification')
    sec = instr[i:j] if i >= 0 else instr
    m = re.search(r'^\* ' + re.escape(action) + r':\n(.*?)(?=^\* \w+:|\Z)', sec, re.S | re.M)
    return m.group(1).rstrip() if m else None


def leaf(text):
    """Map one SOP sentence to a structured condition."""
    T = text
    if 'must have at least one specific room available' in T:
        return {'k': 'room_available'}
    if 'the total booking cost for the selected' in T:
        return {'k': 'amount_total'}
    if 'the difference in booking cost when modifying' in T:
        return {'k': 'amount_diff'}
    if '**must not** have any existing booking, excluding' in T:
        return {'k': 'no_overlap_excl'}
    if '**must not** have any existing booking that overlaps' in T:
        return {'k': 'no_overlap'}
    m = re.search(r'no earlier than\*\* (\d+) days after and \*\*no later than\*\* (\d+) days after', T)
    if m:
        return {'k': 'checkin_window', 'lo': int(m.group(1)), 'hi': int(m.group(2))}
    m = re.search(r'no later than\*\* (\d+) hours before (\d+):(\d+) on "(\w+)"', T)
    if m:
        return {'k': 'deadline', 'hours': int(m.group(1)), 'hh': int(m.group(2)), 'mm': int(m.group(3)), 'field': m.group(4)}
    m = re.search(r'must span \*\*exactly\*\* (\d+) nights \*\*or fewer', T)
    if m:
        return {'k': 'max_nights', 'n': int(m.group(1))}
    if 'loyalty tier of either' in T:
        return {'k': 'tier', 'tiers': re.findall(r'"(\w+)"', T.split('either', 1)[1])}
    if 'with status marked as "confirmed"' in T:
        return {'k': 'confirmed_reservation'}
    m = re.search(r'matches one of \[(.*?)\] and a valid "birthday" indicating the guest is at least (\d+) years old', T)
    if m:
        return {'k': 'id_and_age', 'types': re.findall(r"'(\w+)'", m.group(1)), 'age': int(m.group(2))}
    m = re.search(r'\*\*on or after\*\* the check-in time (\d+):(\d+)', T)
    if m:
        return {'k': 'time_on_or_after', 'hh': int(m.group(1)), 'mm': int(m.group(2))}
    m = re.search(r'\*\*before\*\* the check-out time (\d+):(\d+)', T)
    if m:
        return {'k': 'time_before', 'hh': int(m.group(1)), 'mm': int(m.group(2))}
    if 'must be listed in the room check-in records' in T:
        return {'k': 'checked_in'}
    if '"key_returned" must be set to true' in T:
        return {'k': 'key_returned'}
    if 'additional fee for changing from the original room type' in T:
        return {'k': 'room_change_fee'}
    if 'accepted reasons for requesting a room change' in T:
        return {'k': 'valid_reason'}
    m = re.search(r'number of room changes for the guest "guest_name" must be \*\*less than\*\* (\d+)', T)
    if m:
        return {'k': 'room_change_limit', 'n': int(m.group(1))}
    m = re.search(r'enough loyalty points to cover the total room service cost \((\d+) points per dollar\)', T)
    if m:
        return {'k': 'rs_payment', 'ppd': int(m.group(1))}
    m = re.search(r'placed \*\*fewer than\*\* (\d+) room service orders for room "room_id" on the current interaction date', T)
    if m:
        return {'k': 'rs_order_limit', 'n': int(m.group(1))}
    m = re.search(r'between "(\d+):(\d+)" and "(\d+):(\d+)" on the interaction date', T)
    if m:
        return {'k': 'time_between', 'lo': [int(m.group(1)), int(m.group(2))], 'hi': [int(m.group(3)), int(m.group(4))]}
    if '**must not** be enrolled in the hotel' in T:
        return {'k': 'not_member'}
    raise ValueError('unrecognised SOP condition: ' + T)


def tree(body):
    """Parse an SOP block into ['ALL'|'ANY', [children]] / leaf dicts."""
    if body is None:
        return ['ALL', []]
    lines = [l for l in body.split('\n') if l.strip()]
    if not lines or lines[0].strip() == 'None':
        return ['ALL', []]

    def ind(l):
        return len(l) - len(l.lstrip(' '))

    def text(l):
        s = l.strip()
        if s.startswith('•'):
            s = s[1:].strip()
        return re.sub(r'^\d+\.\s*', '', s)

    def header(s):
        if s.startswith('ALL of these') or s.startswith('These steps must be completed in order'):
            return 'ALL'
        if s.startswith('ANY ONE of these'):
            return 'ANY'
        return None

    def block(i, min_ind):
        out = []
        while i < len(lines) and ind(lines[i]) >= min_ind:
            s = text(lines[i])
            h = header(s)
            if h:
                kids, i = block(i + 1, ind(lines[i]) + 1)
                out.append([h, kids])
            else:
                out.append(leaf(s))
                i += 1
        return out, i

    first = text(lines[0])
    h = header(first)
    if h:
        kids, _ = block(1, 0)
        return [h, kids]
    kids, _ = block(0, 0)
    return ['ALL', kids]


def build_literal():
    tasks = json.load(open(SPEC + '/tasks.json'))
    out = {}
    for x in tasks:
        tid = x['task_id']
        action = tid.split(':')[0]
        canon = x['user_known_information']
        readings = [canon]
        if tid in PROMPT_READINGS:
            alt = dict(canon)
            alt.update(PROMPT_READINGS[tid])
            if alt != canon:
                readings.append(alt)
        out[tid] = {'action': action, 'readings': readings,
                    'sop': tree(section(x['assistant_instructions'], action))}

    def key(t):
        a, n = t.split(':')
        return a, int(n)
    rows = [json.dumps(tid) + ': ' + json.dumps(out[tid], separators=(',', ':'), sort_keys=True)
            for tid in sorted(out, key=key)]
    return 'TASKS = json.loads(r"""{\n' + ',\n'.join(rows) + '\n}""")\n'


def replace_section(text, name, body):
    begin, end = f'# --- BEGIN {name} ---\n', f'# --- END {name} ---'
    i, j = text.index(begin) + len(begin), text.index(end)
    return text[:i] + body + text[j:]


def main():
    lit = build_literal()
    if '--write' not in sys.argv:
        print(lit, end='')
        return
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    vpath = os.path.join(root, 'verifier.py')
    env_src = open(os.path.join(root, 'env.py')).read()
    assert "\'\'\'" not in env_src
    text = open(vpath).read()
    text = replace_section(text, 'GENERATED TASKS', lit)
    text = replace_section(text, 'EMBEDDED ENV', "ENV_SOURCE = r\'\'\'\n" + env_src + "\'\'\'\n")
    open(vpath, 'w').write(text)
    print('verifier.py updated')


if __name__ == '__main__':
    main()
