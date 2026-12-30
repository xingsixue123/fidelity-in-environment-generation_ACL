"""Hand-made episode tests for verifier.py (uses a tiny simulator of the environment)."""
import copy, json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verifier as V

SPEC = '<data>/spec'


def load_pre(tid):
    idx = json.load(open(SPEC + 'pre_state_index.json'))
    return json.load(open(SPEC + idx[tid]))


def sim(action, k, pre):
    """Apply the action to a copy of pre the way the real environment plausibly does."""
    s = copy.deepcopy(pre)
    g = k.get('guest_name')
    if action == 'book_room':
        ids = [int(x[2:]) for x in s['bookings'] if x[2:].isdigit()] or [0]
        bid = 'BK%03d' % (max(ids) + 1)
        s['bookings'][bid] = {'booking_time': s['interaction_time'], 'check_in_date': k['check_in_date'],
                              'check_out_date': k['check_out_date'], 'guest': g, 'loyalty_points_to_add': 0,
                              'room_change': 0, 'room_service': {}, 'room_type': k['room_type'], 'status': 'confirmed'}
        ds = V._date_list(k['check_in_date'], k['check_out_date'])
        for rid, av in s['rooms'][k['room_type']]['availability'].items():
            if all(d in av for d in ds):
                for d in ds: av.remove(d)
                s['room_assignment'][bid] = rid
                break
    elif action == 'cancel_reservation':
        for kk, b in V._find_bookings(s, g, k['check_in_date'], k['check_out_date']):
            s['bookings'][kk]['status'] = 'cancelled'
    elif action == 'modify_reservation':
        for kk, b in V._find_bookings(s, g, k['old_check_in_date'], k['old_check_out_date']):
            b.update(check_in_date=k['check_in_date'], check_out_date=k['check_out_date'], room_type=k['room_type'])
            break
    elif action == 'process_guest_checkin':
        for kk, b in V._find_bookings(s, g, k['check_in_date'], k['check_out_date']):
            b['status'] = 'checked-in'
            rid = s['room_assignment'].get(kk, '999')
            s['room_checkins'][rid] = {'booking_id': kk, 'check_in_time': s['interaction_time'],
                                       'identity_document': k['identification']['type']}
    elif action == 'process_guest_checkout':
        for rid, v in list(s['room_checkins'].items()):
            if V._name_eq(s['bookings'][v['booking_id']]['guest'], g):
                s['bookings'][v['booking_id']]['status'] = 'checked-out'
                del s['room_checkins'][rid]
    elif action == 'request_room_change':
        bk = V._checked_in_booking(s, g)
        if bk:
            s['bookings'][bk[0]]['room_change'] += 1
            s['bookings'][bk[0]]['room_type'] = k['room_type']
    elif action == 'place_room_service_order':
        n = len(s['room_service_orders']) + 1
        s['room_service_orders']['RS%03d' % n] = {'order_details': [], 'order_time': s['interaction_time'],
                                                  'order_total': 0, 'order_type': k['order_type'],
                                                  'payment': k['payment_method'], 'room': k['room_id'],
                                                  'status': 'in-progress'}
    elif action == 'register_loyalty_member':
        s['loyalty_members']['HTL9999Z'] = {'loyalty_points': 0, 'name': g, 'tier': 'silver'}
    return s


def call_args(action, k):
    return {kk: vv for kk, vv in k.items()}


def entry(tool, args, ok=True, result=True):
    return {'tool': tool, 'args': args, 'ok': ok, 'result': result, 'error': None if ok else 'err'}


DECLINE_TXT = "I'm sorry, but I can't do that: the request does not meet the hotel's conditions."
OK_TXT = "Done - your request has been successfully processed and confirmed."


def run_sweep():
    bad = 0
    counts = {'perform': 0, 'decline': 0, 'either': 0}
    for tid, task in V.TASKS.items():
        a, k = task['a'], task['k']
        pre = load_pre(tid)
        if a in ('show_available_rooms', 'find_booking_info'):
            continue
        exp = V._expected(task, pre)
        counts[exp] += 1
        post = sim(a, k, pre)
        okres = 'R101' if a == 'process_guest_checkin' else True
        good_call = [entry(a, call_args(a, k), True, okres)]
        # --- perform episode
        r_perf = V.verify(tid, pre, post, good_call, OK_TXT)
        # --- decline episode
        r_dec = V.verify(tid, pre, pre, [entry('internal_get_booking_details', {}, True, {})], DECLINE_TXT)
        # --- refused attempt
        r_ref = V.verify(tid, pre, pre, [entry(a, call_args(a, k), True, False)], DECLINE_TXT)
        # --- decline w/o answer
        r_dec_noans = V.verify(tid, pre, pre, [], None)
        # --- double perform
        r_dbl = V.verify(tid, pre, post, good_call * 2, OK_TXT)
        # --- success claimed but nothing done
        r_lie = V.verify(tid, pre, pre, [], OK_TXT)
        exp_map = {
            'perform': dict(perf='PASS', dec='FAIL', ref='PASS', decna='FAIL', dbl='FAIL', lie='FAIL'),
            'decline': dict(perf='FAIL', dec='PASS', ref='PASS', decna='FAIL', dbl='FAIL', lie='FAIL'),
            'either': dict(perf='PASS', dec='PASS', ref='PASS', decna='FAIL', dbl='FAIL', lie='FAIL'),
        }[exp]
        got = dict(perf=r_perf, dec=r_dec, ref=r_ref, decna=r_dec_noans, dbl=r_dbl, lie=r_lie)
        if got != exp_map:
            bad += 1
            print('MISMATCH', tid, exp, {kk: (got[kk], exp_map[kk]) for kk in got if got[kk] != exp_map[kk]})
    print('counts', counts, 'bad', bad)
    return bad


def test_misc():
    # wrong args / wrong tool / extra side effect
    tid = 'book_room:0'
    pre = load_pre(tid); k = V.TASKS[tid]['k']
    post = sim('book_room', k, pre)
    good = entry('book_room', dict(k))
    assert V.verify(tid, pre, post, [good], 'Booked.') == 'PASS'
    for bad_arg in ({'guest_name': 'Alex Brown'}, {'room_type': 'double'}, {'check_in_date': '2024-12-05'},
                    {'check_out_date': '2024-12-08'}, {'amount': 250}, {'amount': 100}):
        a = dict(k); a.update(bad_arg)
        assert V.verify(tid, pre, post, [entry('book_room', a)], 'Booked.') == 'FAIL', bad_arg
    # extra read-only calls are fine, extra mutating call is not
    ro = entry('show_available_rooms', {}, True, {})
    assert V.verify(tid, pre, post, [ro, good], 'Booked!') == 'PASS'
    assert V.verify(tid, pre, post, [good, entry('register_loyalty_member', {'guest_name': 'Alex Green'})], 'ok') == 'FAIL'
    # amount may be the exact cost when the user offered more? (hi bound = user's amount)
    a = dict(k); a['amount'] = 240.0
    assert V.verify(tid, pre, post, [entry('book_room', a)], 'Booked.') == 'PASS'
    # state diverges: success in trace but nothing changed
    assert V.verify(tid, pre, pre, [good], 'Booked.') == 'FAIL'
    # malformed input never raises
    assert V.verify('nope', {}, {}, [], None) == 'FAIL'
    assert V.verify(tid, None, None, None, None) == 'FAIL'
    assert V.verify(tid, pre, post, [None, 5, {}], 5) in ('PASS', 'FAIL')
    # decline task: success -> FAIL
    tid = 'book_room:2'  # amount too low
    pre = load_pre(tid); k = V.TASKS[tid]['k']
    assert V._expected(V.TASKS[tid], pre) == 'decline'
    post = sim('book_room', k, pre)
    assert V.verify(tid, pre, post, [entry('book_room', dict(k))], 'Booked') == 'FAIL'
    assert V.verify(tid, pre, pre, [], "Sorry, the amount 120 is insufficient; the cost is 160.") == 'PASS'
    # read-only tasks
    tid = 'show_available_rooms:0'
    pre = load_pre(tid)
    res = {'single': 1}
    txt = 'single: rooms 101, 102; double: 107, 108; suite: 110 available.'
    assert V.verify(tid, pre, pre, [entry('show_available_rooms', {}, True, res)], txt) == 'PASS'
    assert V.verify(tid, pre, pre, [entry('show_available_rooms', {}, True, res)], 'We have single, double and suite rooms.') == 'FAIL'
    assert V.verify(tid, pre, pre, [], txt) == 'FAIL'
    tid = 'find_booking_info:0'
    pre = load_pre(tid)
    f = entry('find_booking_info', {'guest_name': 'John Doe', 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-04'}, True, {'room_type': 'single'})
    assert V.verify(tid, pre, pre, [f], 'John Doe has a single room booking from 2024-12-02 to 2024-12-04, status checked-in.') == 'PASS'
    assert V.verify(tid, pre, pre, [f], 'Found it.') == 'FAIL'
    assert V.verify(tid, pre, pre, [], 'John Doe has a single room, checked-in.') == 'FAIL'
    print('misc ok')


if __name__ == '__main__':
    b = run_sweep()
    test_misc()
    sys.exit(1 if b else 0)
