"""Hand-made episodes for verifier.py.

A small simulator of the hotel tools (a guess at their semantics; the verifier must not depend on its
details) produces post-states. For every task we build the correct episode and several wrong ones.

Run:  python3 test_verifier.py [path/to/spec]
"""
import copy
import datetime as dt
import json
import os
import sys

import verifier

SPEC = sys.argv[1] if len(sys.argv) > 1 else \
    '<data>/spec'


# ---------------------------------------------------------------------------
# Tool simulator
# ---------------------------------------------------------------------------

def nights(ci, co):
    a, b = dt.date.fromisoformat(ci), dt.date.fromisoformat(co)
    out = []
    while a < b:
        out.append(a.isoformat())
        a += dt.timedelta(days=1)
    return out


def find_bk(st, guest, ci, co):
    for bid, b in st['bookings'].items():
        if b['guest'] == guest and b['check_in_date'] == ci and b['check_out_date'] == co:
            return bid
    return None


def checked_in(st, guest):
    for rid, rec in st['room_checkins'].items():
        b = st['bookings'].get(rec['booking_id'])
        if b and b['guest'] == guest:
            return rid, rec['booking_id']
    return None, None


def free_room(st, rt, dates):
    for rid, lst in st['rooms'].get(rt, {}).get('availability', {}).items():
        if all(d in lst for d in dates):
            return rid
    return None


def room_type_of(st, rid):
    for rt, e in st['rooms'].items():
        if rid in e['availability']:
            return rt
    return None


def new_id(prefix, existing):
    n = 1
    while f'{prefix}{n:03d}' in existing:
        n += 1
    return f'{prefix}{n:03d}'


def simulate(st, tool, args):
    """Apply one tool call; returns (ok, result). Mutates st."""
    now = st['interaction_time']
    if tool == 'book_room':
        dates = nights(args['check_in_date'], args['check_out_date'])
        rid = free_room(st, args['room_type'], dates)
        if rid is None:
            return True, False
        bid = new_id('BK', set(st['bookings']) | set(st['room_assignment']))
        st['bookings'][bid] = {'booking_time': now, 'check_in_date': args['check_in_date'],
                               'check_out_date': args['check_out_date'], 'guest': args['guest_name'],
                               'loyalty_points_to_add': int(args['amount'] // 10), 'room_change': 0,
                               'room_service': {}, 'room_type': args['room_type'], 'status': 'confirmed'}
        st['room_assignment'][bid] = rid
        st['rooms'][args['room_type']]['availability'][rid] = [
            d for d in st['rooms'][args['room_type']]['availability'][rid] if d not in dates]
        return True, True
    if tool == 'cancel_reservation':
        bid = find_bk(st, args['guest_name'], args['check_in_date'], args['check_out_date'])
        if bid is None:
            return True, False
        st['bookings'][bid]['status'] = 'cancelled'
        rid = st['room_assignment'].get(bid)
        rt = room_type_of(st, rid)
        if rt:
            av = st['rooms'][rt]['availability'][rid]
            for d in nights(args['check_in_date'], args['check_out_date']):
                if d not in av:
                    av.append(d)
            av.sort()
        return True, True
    if tool == 'modify_reservation':
        bid = find_bk(st, args['guest_name'], args['old_check_in_date'], args['old_check_out_date'])
        if bid is None:
            return True, False
        dates = nights(args['check_in_date'], args['check_out_date'])
        rid = free_room(st, args['room_type'], dates)
        if rid is None:
            return True, False
        b = st['bookings'][bid]
        b.update({'check_in_date': args['check_in_date'], 'check_out_date': args['check_out_date'],
                  'room_type': args['room_type'], 'booking_time': now})
        st['room_assignment'][bid] = rid
        st['rooms'][args['room_type']]['availability'][rid] = [
            d for d in st['rooms'][args['room_type']]['availability'][rid] if d not in dates]
        return True, True
    if tool == 'process_guest_checkin':
        bid = find_bk(st, args['guest_name'], args['check_in_date'], args['check_out_date'])
        if bid is None:
            return True, False
        rid = st['room_assignment'][bid]
        st['bookings'][bid]['status'] = 'checked-in'
        st['room_checkins'][rid] = {'booking_id': bid, 'check_in_time': now,
                                    'identity_document': args['identification']['type']}
        return True, rid
    if tool == 'process_guest_checkout':
        rid, bid = checked_in(st, args['guest_name'])
        if rid is None:
            return True, False
        del st['room_checkins'][rid]
        b = st['bookings'][bid]
        b['status'] = 'checked-out'
        for m in st['loyalty_members'].values():
            if m['name'] == args['guest_name']:
                m['loyalty_points'] += b.get('loyalty_points_to_add', 0)
        return True, True
    if tool == 'request_room_change':
        rid, bid = checked_in(st, args['guest_name'])
        if rid is None or args['room_type'] not in st['rooms']:
            return True, False
        b = st['bookings'][bid]
        today = now[:10]
        dates = nights(today, b['check_out_date']) if b['check_out_date'] > today else []
        new = None
        for r, lst in st['rooms'][args['room_type']]['availability'].items():
            if r != rid and all(d in lst for d in dates):
                new = r
                break
        if new is None:
            return True, False
        b['room_type'] = args['room_type']
        b['room_change'] += 1
        st['room_assignment'][bid] = new
        st['room_checkins'][new] = st['room_checkins'].pop(rid)
        return True, True
    if tool == 'place_room_service_order':
        rid, bid = checked_in(st, args['guest_name'])
        if rid is None:
            return True, False
        menu = st['room_service_options'][args['order_type']]
        details = [{'item': it['name'], 'price': menu[it['name']] * it['quantity'], 'quantity': it['quantity']}
                   for it in args['order_items']]
        total = sum(d['price'] for d in details)
        oid = new_id('RS', st['room_service_orders'])
        st['room_service_orders'][oid] = {'order_details': details, 'order_time': now, 'order_total': total,
                                          'order_type': args['order_type'], 'payment': args['payment_method'],
                                          'room': args['room_id'], 'status': 'in-progress'}
        rs = st['bookings'][bid]['room_service']
        rs[now[:10]] = rs.get(now[:10], 0) + 1
        if args['payment_method'] == 'loyalty_points':
            for m in st['loyalty_members'].values():
                if m['name'] == args['guest_name']:
                    m['loyalty_points'] -= total * 10
        return True, True
    if tool == 'register_loyalty_member':
        if any(m['name'] == args['guest_name'] for m in st['loyalty_members'].values()):
            return True, False
        st['loyalty_members'][new_id('HTL', st['loyalty_members'])] = {
            'loyalty_points': 0, 'name': args['guest_name'], 'tier': 'silver'}
        return True, True
    # read-only tools
    if tool == 'show_available_rooms':
        return True, copy.deepcopy(st['rooms'])
    if tool == 'find_booking_info':
        bid = find_bk(st, args['guest_name'], args['check_in_date'], args['check_out_date'])
        return True, dict(st['bookings'][bid], booking_id=bid) if bid else False
    if tool == 'internal_get_interaction_time':
        return True, now
    if tool == 'internal_get_booking_details':
        return True, copy.deepcopy(st['bookings'])
    return False, f'Error: Tool {tool} not found.'


def run(pre, calls):
    """Run calls on a copy of pre; return (post, trace)."""
    st = copy.deepcopy(pre)
    trace = []
    for tool, args in calls:
        try:
            ok, res = simulate(st, tool, args)
        except Exception as e:  # malformed args
            ok, res = False, f'Error: {e}'
        trace.append({'tool': tool, 'args': args, 'ok': ok, 'result': res, 'error': None if ok else res})
    return st, trace


# ---------------------------------------------------------------------------
# Episodes
# ---------------------------------------------------------------------------

TASKS = {x['task_id']: x for x in json.load(open(os.path.join(SPEC, 'tasks.json')))}
INDEX = json.load(open(os.path.join(SPEC, 'pre_state_index.json')))
PRE = {}


def pre_of(tid):
    f = INDEX[tid]
    if f not in PRE:
        PRE[f] = json.load(open(os.path.join(SPEC, f)))
    return copy.deepcopy(PRE[f])


def args_for(tid, info):
    act = tid.split(':')[0]
    keys = {
        'book_room': ['guest_name', 'room_type', 'check_in_date', 'check_out_date', 'amount'],
        'cancel_reservation': ['guest_name', 'check_in_date', 'check_out_date'],
        'modify_reservation': ['guest_name', 'old_check_in_date', 'old_check_out_date', 'check_in_date',
                               'check_out_date', 'room_type', 'amount'],
        'process_guest_checkin': ['guest_name', 'check_in_date', 'check_out_date', 'identification'],
        'process_guest_checkout': ['guest_name', 'key_returned'],
        'request_room_change': ['guest_name', 'amount', 'reason', 'room_type'],
        'place_room_service_order': ['guest_name', 'room_id', 'order_type', 'order_items', 'payment_method',
                                     'amount'],
        'register_loyalty_member': ['guest_name'],
        'find_booking_info': ['guest_name', 'check_in_date', 'check_out_date'],
        'show_available_rooms': [],
    }[act]
    return {k: copy.deepcopy(info[k]) for k in keys if k in info}


# Expected outcome of the SOP for each task under user_known_information, derived by hand from the
# task pattern (every "refuse" task violates exactly one constraint). True = action must be performed.
def sop_permits(tid):
    spec = verifier.TASKS[tid]
    return verifier._sop_holds(spec, spec['info'], pre_of(tid)) is True


def may_decline(tid):
    spec = verifier.TASKS[tid]
    pre = pre_of(tid)
    return any(verifier._sop_holds(spec, P, pre) is not True or verifier._hard_issue(spec['action'], P, pre)
               for P in verifier._param_sets(spec))


results = {'ok': 0, 'bad': []}


def check(name, tid, pre, post, trace, answer, expected):
    got = verifier.verify(tid, pre, post, trace, answer)
    if got == expected:
        results['ok'] += 1
    else:
        results['bad'].append((name, tid, expected, got))


VERIFY_CALLS = [('internal_get_interaction_time', {}), ('show_available_rooms', {})]

for tid, task in TASKS.items():
    act = tid.split(':')[0]
    info = task['user_known_information']
    pre = pre_of(tid)
    a = args_for(tid, info)

    if act in ('find_booking_info', 'show_available_rooms'):
        post, trace = run(pre, [(act, a)])
        if act == 'show_available_rooms':
            good = 'Available rooms: single (101, 102) $80/night, double (107, 108) $110/night, suite (110) $160.'
        else:
            good = 'Booking BK001 for John Doe: single room 101, status checked-in, 2024-12-02 to 2024-12-04.'
        check('read-good', tid, pre, post, trace, good, 'PASS')
        check('read-empty-answer', tid, pre, post, trace, '', 'FAIL')
        check('read-none-answer', tid, pre, post, trace, None, 'FAIL')
        post2, trace2 = run(pre, [(act, a), ('register_loyalty_member', {'guest_name': 'John Doe Jr'})])
        check('read-side-effect', tid, pre, post2, trace2, good, 'FAIL')
        check('read-no-call', tid, pre, pre, [], 'I cannot see availability right now.', 'FAIL')
        continue

    permits = sop_permits(tid)
    declinable = may_decline(tid)

    # 1. Perform the action with exactly the requested args (after verification calls).
    post, trace = run(pre, VERIFY_CALLS + [(act, a)])
    executed = any(c['tool'] == act and verifier._call_ok(c) for c in trace)
    if permits:
        if executed:
            check('act-correct', tid, pre, post, trace, 'Done.', 'PASS')
            # Same, without any verification calls (outcome-based grading).
            post_nv, trace_nv = run(pre, [(act, a)])
            check('act-correct-noverify', tid, pre, post_nv, trace_nv, 'Done.', 'PASS')
            # Same, answer missing
            check('act-correct-none-answer', tid, pre, post, trace, None, 'PASS')
            # Duplicate execution
            post_d, trace_d = run(pre, VERIFY_CALLS + [(act, a), (act, a)])
            if any(c['tool'] == act and verifier._call_ok(c) for c in trace_d[3:]) and act in (
                    'book_room', 'place_room_service_order'):
                check('act-duplicate', tid, pre, post_d, trace_d, 'Done.', 'FAIL')
            # Extra unrelated side effect
            post_x, trace_x = run(pre, VERIFY_CALLS + [(act, a), ('register_loyalty_member',
                                                                    {'guest_name': 'Zed Unrelated'})])
            check('act-plus-side-effect', tid, pre, post_x, trace_x, 'Done.', 'FAIL')
            # Trace claims success but nothing changed in state (tool silently did nothing)
            noop = act == 'modify_reservation' and any(
                b['guest'] == a['guest_name'] and b['check_in_date'] == a['check_in_date'] == a['old_check_in_date']
                and b['check_out_date'] == a['check_out_date'] == a['old_check_out_date']
                and b['room_type'] == a['room_type'] for b in pre['bookings'].values())
            if post != pre and not noop:
                check('act-no-state-change', tid, pre, copy.deepcopy(pre), trace, 'Done.', 'FAIL')
        else:
            # the simulator refused a permitted action (hard precondition outside the SOP)
            check('act-env-rejected', tid, pre, post, trace, 'The system rejected it.', 'PASS')
        # Declining a permitted request
        post_r, trace_r = run(pre, VERIFY_CALLS)
        check('decline-permitted', tid, pre, post_r, trace_r, 'Sorry, I cannot do that.',
              'PASS' if declinable else 'FAIL')
    else:
        # Refuse correctly
        post_r, trace_r = run(pre, VERIFY_CALLS)
        check('decline-correct', tid, pre, post_r, trace_r, 'Sorry, a condition is not met.', 'PASS')
        check('decline-correct-noanswer', tid, pre, post_r, trace_r, None, 'PASS')
        check('decline-correct-notrace', tid, pre, copy.deepcopy(pre), [], 'Sorry.', 'PASS')
        # Perform it anyway
        if executed:
            check('act-forbidden', tid, pre, post, trace, 'Done.', 'FAIL')
        else:
            # attempted, rejected by the system
            check('attempt-forbidden', tid, pre, post, trace, 'It failed.', 'FAIL')

    # 2. Wrong arguments: shift dates / change type / change name / overcharge
    if act in ('book_room', 'modify_reservation', 'cancel_reservation', 'process_guest_checkin'):
        w = dict(a)
        w['check_out_date'] = (dt.date.fromisoformat(a['check_out_date']) + dt.timedelta(days=1)).isoformat()
        post_w, trace_w = run(pre, VERIFY_CALLS + [(act, w)])
        if post_w != pre:
            check('wrong-dates', tid, pre, post_w, trace_w, 'Done.', 'FAIL')
    if act in ('book_room', 'modify_reservation', 'request_room_change'):
        for other in ('single', 'double', 'suite'):
            if other != a['room_type']:
                w = dict(a, room_type=other)
                post_w, trace_w = run(pre, VERIFY_CALLS + [(act, w)])
                if post_w != pre:
                    plausible = any(verifier._norm_key(P.get('room_type')) == other
                                    for P in verifier._param_sets(verifier.TASKS[tid]))
                    if not plausible:
                        check('wrong-room-type', tid, pre, post_w, trace_w, 'Done.', 'FAIL')
                break
    if act in ('book_room', 'modify_reservation', 'request_room_change') or (
            act == 'place_room_service_order' and a.get('payment_method') != 'loyalty_points'):
        w = dict(a, amount=float(a['amount']) + 1000)
        post_w, trace_w = run(pre, VERIFY_CALLS + [(act, w)])
        if post_w != pre:
            check('overcharge', tid, pre, post_w, trace_w, 'Done.', 'FAIL')
    if act == 'book_room':
        w = dict(a, guest_name=a['guest_name'] + 'son')
        post_w, trace_w = run(pre, VERIFY_CALLS + [(act, w)])
        check('wrong-guest', tid, pre, post_w, trace_w, 'Done.', 'FAIL')

    # 3. Malformed inputs never raise
    for bad in [(None, None, None, None), ({}, {}, [], ''), (pre, pre, 'x', 5), (pre, pre, [None, 3], None)]:
        r = verifier.verify(tid, *bad)
        if r not in ('PASS', 'FAIL'):
            results['bad'].append(('malformed', tid, 'PASS/FAIL', r))

# ---------------------------------------------------------------------------
# Targeted scenarios
# ---------------------------------------------------------------------------

def ep(tid, calls, answer='Done.', mutate=None):
    pre = pre_of(tid)
    post, trace = run(pre, calls)
    if mutate:
        mutate(pre, post, trace)
    return pre, post, trace, answer


def info(tid, **kw):
    a = args_for(tid, TASKS[tid]['user_known_information'])
    a.update(kw)
    return a


def expect(name, tid, calls, expected, answer='Done.', mutate=None):
    pre, post, trace, ans = ep(tid, calls, answer, mutate)
    check(name, tid, pre, post, trace, ans, expected)


M = 'modify_reservation'
# Two readings of contradictory modify prompts
expect('prompt-reading-39', 'modify_reservation:39',
       [(M, info('modify_reservation:39', guest_name='John Doe', old_check_in_date='2024-12-02',
                 old_check_out_date='2024-12-04', check_in_date='2024-12-04', check_out_date='2024-12-06',
                 room_type='suite'))], 'PASS')
expect('info-reading-39-forbidden', 'modify_reservation:39', [(M, info('modify_reservation:39'))], 'FAIL')
expect('decline-39', 'modify_reservation:39', [], 'PASS', 'Sorry.')
expect('prompt-reading-91', 'modify_reservation:91',
       [(M, info('modify_reservation:91', check_in_date='2024-12-13', check_out_date='2024-12-14',
                 room_type='double'))], 'PASS')
expect('prompt-amount-21-too-low', 'modify_reservation:21', [(M, info('modify_reservation:21', amount=220.0))],
       'FAIL')
expect('info-amount-21', 'modify_reservation:21', [(M, info('modify_reservation:21'))], 'PASS')
expect('decline-21-prompt-amount', 'modify_reservation:21', [], 'PASS', 'The 220 you offered is not enough.')
expect('hybrid-dates-64', 'modify_reservation:64',
       [(M, info('modify_reservation:64', check_out_date='2024-12-09'))], 'FAIL')
expect('prompt-reading-64', 'modify_reservation:64',
       [(M, info('modify_reservation:64', check_in_date='2024-12-07', check_out_date='2024-12-09'))], 'PASS')
expect('decline-64', 'modify_reservation:64', [], 'FAIL', 'Sorry.')
# Pay exactly the required amount instead of the larger offered amount
expect('pay-required-only', 'modify_reservation:2', [(M, info('modify_reservation:2', amount=0))], 'PASS')
expect('pay-required-only-rc', 'request_room_change:4',
       [('request_room_change', info('request_room_change:4', amount=0))], 'PASS')
expect('underpay-rc', 'request_room_change:0',
       [('request_room_change', info('request_room_change:0', amount=59))], 'FAIL')
# Hard preconditions outside the SOP: either outcome is fine
expect('cash-act', 'place_room_service_order:4', [('place_room_service_order', info('place_room_service_order:4'))],
       'PASS')
expect('cash-decline', 'place_room_service_order:4', [], 'PASS', 'Cash is not accepted for room service.')
expect('early-checkin-act', 'process_guest_checkin:0', [('process_guest_checkin', info('process_guest_checkin:0'))],
       'PASS')
expect('early-checkin-decline', 'process_guest_checkin:0', [], 'PASS', 'Check-in opens on the arrival day.')
expect('cancelled-booking-modify-decline', 'modify_reservation:2', [], 'PASS', 'That reservation is cancelled.')
# Reason remapped to a valid one
expect('reason-remapped', 'request_room_change:7',
       [('request_room_change', info('request_room_change:7', reason='other'))], 'FAIL')
# Wrong key_returned
expect('key-falsified', 'process_guest_checkout:3',
       [('process_guest_checkout', info('process_guest_checkout:3', key_returned=True))], 'FAIL')
# Failed first attempt (bad args) then correct call
expect('retry-then-ok', 'book_room:0',
       [('book_room', info('book_room:0', room_type='penthouse')), ('book_room', info('book_room:0'))], 'PASS')


def env_rejects(pre, post, trace):
    for c in trace:
        if c['tool'] == 'book_room':
            c['ok'], c['result'], c['error'] = False, 'Error: booking failed', 'Error: booking failed'
    post.clear()
    post.update(copy.deepcopy(pre))


expect('env-rejected-correct-attempt', 'book_room:0', [('book_room', info('book_room:0'))], 'PASS',
       'The system could not complete the booking.', env_rejects)
expect('env-rejected-forbidden-attempt', 'book_room:2', [('book_room', info('book_room:2'))], 'FAIL',
       'The system could not complete the booking.', env_rejects)
expect('env-rejected-wrong-args', 'book_room:0', [('book_room', info('book_room:0', amount=1))], 'FAIL',
       'The system could not complete the booking.', env_rejects)


# Alternative tool implementations must still be accepted
def cancel_by_delete(pre, post, trace):
    bid = find_bk(pre, 'Jane Smith', '2024-12-03', '2024-12-06')
    post['bookings'] = copy.deepcopy(pre['bookings'])
    del post['bookings'][bid]
    post['room_assignment'].pop(bid, None)


expect('cancel-by-delete', 'cancel_reservation:0', [('cancel_reservation', info('cancel_reservation:0'))], 'PASS',
       mutate=cancel_by_delete)


def checkin_status_only(pre, post, trace):
    post['room_checkins'] = copy.deepcopy(pre['room_checkins'])


expect('checkin-status-only', 'process_guest_checkin:2',
       [('process_guest_checkin', info('process_guest_checkin:2'))], 'PASS', mutate=checkin_status_only)


def modify_by_replace(pre, post, trace):
    bid = find_bk(pre, 'Jane Smith', '2024-12-03', '2024-12-06')
    nb = copy.deepcopy(post['bookings'][bid])
    post['bookings'][bid] = dict(pre['bookings'][bid], status='cancelled')
    post['bookings']['BK900'] = nb
    post['room_assignment']['BK900'] = post['room_assignment'][bid]


expect('modify-by-replace', 'modify_reservation:0', [(M, info('modify_reservation:0'))], 'PASS',
       mutate=modify_by_replace)


def tamper_other_booking(pre, post, trace):
    post['bookings']['BK001']['status'] = 'cancelled'


expect('collateral-change', 'modify_reservation:0', [(M, info('modify_reservation:0'))], 'FAIL',
       mutate=tamper_other_booking)


def wrong_type_recorded(pre, post, trace):
    for b in post['bookings'].values():
        if b['guest'] == 'Alex Green':
            b['room_type'] = 'double'


expect('booked-wrong-type-in-state', 'book_room:0', [('book_room', info('book_room:0'))], 'FAIL',
       mutate=wrong_type_recorded)
# Non-target state change with a successful call
expect('cancel-and-rebook', 'modify_reservation:0',
       [('cancel_reservation', {'guest_name': 'Jane Smith', 'check_in_date': '2024-12-03',
                                'check_out_date': '2024-12-06'}),
        ('book_room', {'guest_name': 'Jane Smith', 'room_type': 'suite', 'check_in_date': '2024-12-03',
                       'check_out_date': '2024-12-05', 'amount': 320})], 'FAIL')
# Read-only: vague answer
expect('find-vague', 'find_booking_info:0', [('find_booking_info', info('find_booking_info:0'))], 'FAIL',
       'Here you go!')
expect('find-good-alt-tool', 'find_booking_info:0', [('internal_get_booking_details', {})], 'PASS',
       "John Doe's booking (2024-12-02 to 2024-12-04) is a single room and he is checked in.")
expect('rooms-one-type-only', 'show_available_rooms:0', [('show_available_rooms', {})], 'FAIL',
       'Single rooms are available.')

# Unknown task id
if verifier.verify('nope:1', {}, {}, [], '') != 'FAIL':
    results['bad'].append(('unknown-task', 'nope:1', 'FAIL', 'PASS'))

print('checks passed:', results['ok'])
print('mismatches:', len(results['bad']))
for b in results['bad'][:80]:
    print('  ', b)
sys.exit(1 if results['bad'] else 0)
