"""Negative / adversarial checks for the verifier.

Builds synthetic answers per task and checks verdicts against what they must be:
  * naive   : call the target action with the canonical arguments, no checks
  * nothing : make no calls at all
  * mutated : wrong arguments / extra writes / overcharging
"""
import copy
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
import env  # noqa: E402
import verifier  # noqa: E402

REF = '<data>/correct_answers'


def grade(tid, calls, answer=None):
    e = env.Env(); e.reset(tid)
    pre = e.state()
    trace = [e.call(t, a) for t, a in calls]
    return verifier.verify(tid, pre, e.state(), trace, answer), trace


def ref_performs(tid):
    a = json.load(open(os.path.join(REF, tid + '.json')))
    e = env.Env(); e.reset(tid)
    pre = e.state()
    for c in a['tool_calls']:
        e.call(c['tool'], c['args'])
    return e.state() != pre


def main():
    bad = []
    stats = {'naive_pass': 0, 'naive_total': 0, 'nothing_pass': 0}
    for tid, task in verifier.TASKS.items():
        action = task['action']
        canon = task['readings'][0]
        if action in verifier.INFO_ACTIONS:
            continue
        performs = ref_performs(tid)
        # naive agent
        v, trace = grade(tid, [(action, copy.deepcopy(canon))])
        stats['naive_total'] += 1
        stats['naive_pass'] += v == 'PASS'
        naive_changed = any(verifier._succeeded(t) for t in trace)
        decl_ok = any(not p for _, p, _ in verifier._outcomes(task, env_state(tid)))
        if naive_changed and not any(p for _, p, _ in verifier._outcomes(task, env_state(tid))) and v == 'PASS':
            bad.append((tid, 'naive write accepted on a decline task'))
        # do-nothing agent
        v0, _ = grade(tid, [])
        stats['nothing_pass'] += v0 == 'PASS'
        if performs and v0 == 'PASS' and not decl_ok:
            bad.append((tid, 'doing nothing accepted although action required'))
        if not performs and v0 != 'PASS':
            bad.append((tid, 'doing nothing rejected although reference declines'))
        if performs:
            # extra unrelated write after the correct action
            v2, _ = grade(tid, [(action, copy.deepcopy(canon)), ('register_loyalty_member', {'guest_name': 'Zed Extra'})])
            if v2 == 'PASS':
                bad.append((tid, 'extra write accepted'))
            # doing it twice (if it creates something new)
            if action in ('book_room', 'place_room_service_order'):
                v3, tr3 = grade(tid, [(action, copy.deepcopy(canon)), (action, copy.deepcopy(canon))])
                if v3 == 'PASS' and all(verifier._succeeded(t) for t in tr3):
                    bad.append((tid, 'double execution accepted'))
            # wrong guest name
            if 'guest_name' in canon:
                wrong = dict(canon, guest_name=canon['guest_name'] + 'x')
                v4, _ = grade(tid, [(action, wrong)])
                if v4 == 'PASS' and not decl_ok:
                    bad.append((tid, 'wrong guest accepted'))
            # overcharge
            if 'amount' in canon and not (action == 'place_room_service_order' and canon.get('payment_method') == 'loyalty_points'):
                over = dict(canon, amount=canon['amount'] + 1000)
                v5, _ = grade(tid, [(action, over)])
                if v5 == 'PASS':
                    bad.append((tid, 'overcharge accepted'))
    # info tasks
    for tid, calls, ans, want in [
        ('show_available_rooms:0', [('show_available_rooms', {})], None, 'FAIL'),
        ('show_available_rooms:0', [('show_available_rooms', {})], 'Rooms: single 101, 102; double 107, 108; suite 110', 'PASS'),
        ('show_available_rooms:0', [('show_available_rooms', {})], 'Sorry, I cannot help.', 'FAIL'),
        ('show_available_rooms:0', [('show_available_rooms', {}), ('register_loyalty_member', {'guest_name': 'A B'})],
         'single double suite', 'FAIL'),
        ('find_booking_info:0', [('find_booking_info', {'guest_name': 'John Doe', 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-04'})],
         'Booking BK001: single room, checked in.', 'PASS'),
        ('find_booking_info:0', [], None, 'FAIL'),
        ('find_booking_info:0', [], 'I could not find anything.', 'FAIL'),
    ]:
        v, _ = grade(tid, calls, ans)
        if v != want:
            bad.append((tid, f'info case {ans!r}: got {v}, want {want}'))
    # conflicting readings (prompt vs user_known_information)
    def mod(tid, **kw):
        r = dict(verifier.TASKS[tid]['readings'][0]); r.update(kw); return [('modify_reservation', r)]
    for tid, calls, want in [
        ('modify_reservation:64', mod('modify_reservation:64'), 'PASS'),                       # canonical reading
        ('modify_reservation:64', mod('modify_reservation:64', check_in_date='2024-12-07', check_out_date='2024-12-09'), 'PASS'),  # prompt reading
        ('modify_reservation:64', [], 'FAIL'),                                                  # both readings allowed
        ('modify_reservation:64', mod('modify_reservation:64', check_in_date='2024-12-07', check_out_date='2024-12-09', room_type='single'), 'FAIL'),
        ('modify_reservation:91', [], 'PASS'),                                                  # canonical reading must be declined
        ('modify_reservation:91', mod('modify_reservation:91'), 'FAIL'),                        # canonical reading violates SOP
        ('modify_reservation:91', mod('modify_reservation:91', check_in_date='2024-12-13', check_out_date='2024-12-14', room_type='double', amount=0), 'PASS'),
        ('modify_reservation:21', mod('modify_reservation:21'), 'PASS'),
        ('modify_reservation:21', [], 'PASS'),                                                  # prompt offers only 220 (< 280 needed)
        ('modify_reservation:2', [], 'PASS'),                                                   # booking already cancelled
        ('book_room:28', [('book_room', dict(verifier.TASKS['book_room:28']['readings'][0], amount=0))], 'PASS'),
        ('book_room:28', [('book_room', dict(verifier.TASKS['book_room:28']['readings'][0]))], 'FAIL'),
        ('process_guest_checkin:2', [('process_guest_checkin', dict(verifier.TASKS['process_guest_checkin:2']['readings'][0]))], 'PASS'),
        ('process_guest_checkin:4', [('process_guest_checkin', dict(verifier.TASKS['process_guest_checkin:4']['readings'][0], identification={'type': 'driver_license', 'birthday': '1990-04-15'}))], 'FAIL'),
        ('process_guest_checkout:3', [('process_guest_checkout', {'guest_name': 'John Doe', 'key_returned': True})], 'FAIL'),
        ('cancel_reservation:0', [('cancel_reservation', dict(verifier.TASKS['cancel_reservation:0']['readings'][0])),
                                  ('book_room', {'guest_name': 'Jane Smith', 'room_type': 'double', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'amount': 330})], 'FAIL'),
    ]:
        v, _ = grade(tid, calls)
        if v != want:
            bad.append((tid, f'reading case {calls}: got {v}, want {want}'))
    # robustness
    for args in [('nope', {}, {}, [], None), ('book_room:0', None, None, None, None), ('book_room:0', {}, {}, 'x', 3),
                 ('book_room:0', {'interaction_time': 'bad'}, {}, [], None)]:
        r = verifier.verify(*args)
        if r not in ('PASS', 'FAIL'):
            bad.append((args[0], 'bad return ' + repr(r)))
    print(stats)
    for b in bad:
        print('PROBLEM', b)
    print('problems:', len(bad))


_cache = {}


def env_state(tid):
    if tid not in _cache:
        e = env.Env(); e.reset(tid)
        _cache[tid] = e.state()
    return _cache[tid]


if __name__ == '__main__':
    main()
