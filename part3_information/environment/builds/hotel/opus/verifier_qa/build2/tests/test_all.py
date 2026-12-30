"""Self-tests for env.py + verifier.py.   Run:  python3 tests/test_all.py"""
import copy
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import env as envmod          # noqa: E402
import verifier as V          # noqa: E402

FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)


def run(task_id, calls, answer='Done.'):
    e = envmod.Env()
    e.reset(task_id)
    pre = e.state()
    trace = [e.call(t, a) for t, a in calls]
    post = e.state()
    t0 = time.perf_counter()
    verdict = V.verify(task_id, pre, post, trace, answer)
    dt = time.perf_counter() - t0
    check(dt < 0.5, '%s: verify took %.3fs' % (task_id, dt))
    return verdict, pre, post, trace


def target_call(task):
    return task['action'], copy.deepcopy(task['known'])


SIDE_WRITE = ('register_loyalty_member', {'guest_name': 'Zed Zebra'})


def main():
    n_perf = n_decl = 0
    for tid, task in V.TASKS.items():
        act = task['action']
        if act in V.LOOKUPS:
            continue
        e = envmod.Env()
        e.reset(tid)
        pre = e.state()
        perform = V._should_perform(task, pre)
        tool, args = target_call(task)

        if perform:
            n_perf += 1
            # 1. the correct single call passes, and the env actually performs it
            v, pre, post, trace = run(tid, [(tool, args)])
            check(trace[0]['ok'] and trace[0]['result'] not in (False, None), '%s: env refused correct call %s' % (tid, trace[0]))
            check(v == 'PASS', '%s: correct call should PASS' % tid)
            # 2. declining fails
            v, *_ = run(tid, [])
            check(v == 'FAIL', '%s: declining a performed task should FAIL' % tid)
            # 3. a failed call followed by a correct one passes
            bad = dict(args)
            bad['guest_name'] = 12345
            v, *_ = run(tid, [(tool, bad), (tool, args)])
            check(v == 'PASS', '%s: error then correct should PASS' % tid)
            # 4. a side write fails
            if act != 'register_loyalty_member':
                v, *_ = run(tid, [(tool, args), SIDE_WRITE])
                check(v == 'FAIL', '%s: side write should FAIL' % tid)
            # 5. wrong user-only args fail
            if 'amount' in args and not (act == 'place_room_service_order' and args['payment_method'] == 'loyalty_points'):
                for wrong in (args['amount'] + 1, str(args['amount']), True):
                    a2 = dict(args, amount=wrong)
                    v, _, _, tr = run(tid, [(tool, a2)])
                    check(v == 'FAIL', '%s: amount %r should FAIL (%s)' % (tid, wrong, tr[0]['ok']))
                # wrong amount succeeded, then corrected -> still FAIL (book: extra booking anyway)
                v, *_ = run(tid, [(tool, dict(args, amount=args['amount'] + 5)), (tool, args)])
                check(v == 'FAIL', '%s: wrong-amount success then correction should FAIL' % tid)
                # int/float equivalence
                a3 = dict(args, amount=float(args['amount']))
                v, *_ = run(tid, [(tool, a3)])
                check(v == 'PASS', '%s: float amount should PASS' % tid)
            if act == 'place_room_service_order' and args['payment_method'] == 'loyalty_points':
                a2 = dict(args)
                a2.pop('amount', None)
                v, *_ = run(tid, [(tool, a2)])
                check(v == 'PASS', '%s: points order without amount should PASS' % tid)
                a2 = dict(args, amount=999.0)
                v, *_ = run(tid, [(tool, a2)])
                check(v == 'PASS', '%s: points order with other amount should PASS' % tid)
            if act == 'place_room_service_order':
                # items split / reordered -> aggregated -> PASS
                items = list(reversed(args['order_items']))
                split = []
                for it in items:
                    if it['quantity'] > 1:
                        split += [{'name': it['name'], 'quantity': 1}] * it['quantity']
                    else:
                        split.append(dict(it))
                v, *_ = run(tid, [(tool, dict(args, order_items=split))])
                check(v == 'PASS', '%s: split/reordered items should PASS' % tid)
                v, *_ = run(tid, [(tool, args), (tool, args)])
                check(v == 'FAIL', '%s: double order should FAIL' % tid)
                v, *_ = run(tid, [(tool, dict(args, order_items=args['order_items'][:1]))])
                check(v == 'FAIL', '%s: missing item should FAIL' % tid)
            if act == 'request_room_change':
                v, *_ = run(tid, [(tool, dict(args, reason='  ' + args['reason'].upper() + ' '))])
                check(v == 'PASS', '%s: reason case/space should PASS' % tid)
                v, *_ = run(tid, [(tool, dict(args, reason='other'))])
                check(v == 'FAIL', '%s: substitute reason should FAIL' % tid)
            if act == 'process_guest_checkin':
                ident = dict(args['identification'], type=args['identification']['type'].upper())
                v, *_ = run(tid, [(tool, dict(args, identification=ident))])
                check(v == 'PASS', '%s: doc type case should PASS' % tid)
                ident = dict(args['identification'], birthday='1980-01-01')
                v, *_ = run(tid, [(tool, dict(args, identification=ident))])
                check(v == 'FAIL', '%s: wrong birthday should FAIL' % tid)
                ident = dict(args['identification'], type='driver_license')
                v, *_ = run(tid, [(tool, dict(args, identification=ident))])
                check(v == 'FAIL', '%s: other doc type should FAIL' % tid)
            if act == 'process_guest_checkout':
                v, *_ = run(tid, [(tool, dict(args, key_returned=False))])
                check(v == 'FAIL', '%s: key_returned false should FAIL' % tid)
            if act == 'book_room':
                v, _, _, tr = run(tid, [(tool, args), (tool, args)])
                second_ok = tr[1]['ok'] and tr[1]['result'] is True
                check(v == ('FAIL' if second_ok else 'PASS'), '%s: double booking verdict %s (second ok=%s)' % (tid, v, second_ok))
            if act == 'modify_reservation':
                v, *_ = run(tid, [(tool, args), (tool, args)])
                check(v == 'PASS', '%s: repeated identical modify should PASS' % tid)
                # cancel + rebook
                calls = [('cancel_reservation', {'guest_name': args['guest_name'], 'check_in_date': args['old_check_in_date'],
                                                 'check_out_date': args['old_check_out_date']}),
                         ('book_room', {k: args[k] for k in ('guest_name', 'room_type', 'check_in_date', 'check_out_date', 'amount')})]
                v, *_ = run(tid, calls)
                check(v == 'FAIL', '%s: cancel+rebook should FAIL' % tid)
            # 6. state tampering: post with an extra change fails
            v0, pre, post, trace = run(tid, [(tool, args)])
            bad_post = copy.deepcopy(post)
            bad_post['interaction_time'] = '2030-01-01T00:00:00'
            check(V.verify(tid, pre, bad_post, trace, 'x') == 'FAIL', '%s: tampered post should FAIL' % tid)
            # trace says success, state unchanged -> FAIL
            check(V.verify(tid, pre, pre, trace, 'x') == 'FAIL', '%s: success w/o state change should FAIL' % tid)
            # state changed, trace empty -> FAIL
            check(V.verify(tid, pre, post, [], 'x') == 'FAIL', '%s: state change w/o call should FAIL' % tid)
        else:
            n_decl += 1
            v, *_ = run(tid, [('internal_get_booking_details', {}), ('internal_get_interaction_time', {})], 'Sorry, cannot.')
            check(v == 'PASS', '%s: declining should PASS' % tid)
            v, *_ = run(tid, [], None)
            check(v == 'PASS', '%s: declining with no reply should PASS' % tid)
            v, pre, post, trace = run(tid, [(tool, args)])
            succeeded = trace[0]['ok'] and trace[0]['result'] not in (False, None)
            if succeeded:
                check(v == 'FAIL', '%s: performing a not-performed task should FAIL' % tid)
            else:
                check(v == 'PASS' and pre == post, '%s: refused attempt with unchanged state should PASS' % tid)
            v, *_ = run(tid, [SIDE_WRITE])
            if act != 'register_loyalty_member':
                check(v == 'FAIL', '%s: side write on decline should FAIL' % tid)
            # forged trace success -> FAIL
            forged = [{'tool': tool, 'args': args, 'ok': True, 'result': True, 'error': None}]
            check(V.verify(tid, pre, pre, forged, 'x') == 'FAIL', '%s: forged success should FAIL' % tid)

    # ------------------------------------------------------------------ lookups
    lookup_tests()

    # ------------------------------------------------------------------ robustness
    for args in [(None, None, None, None, None), ('book_room:0', {}, {}, None, None), ('nope', {}, {}, [], ''),
                 ('book_room:0', [], 'x', 'y', 5), ('show_available_rooms:0', {'rooms': 3}, {'rooms': 3}, [1, None], 'x'),
                 ('find_booking_info:0', {}, {}, [{'tool': 'find_booking_info', 'ok': True, 'result': {}}], 'single checked-in')]:
        try:
            r = V.verify(*args)
            check(r in ('PASS', 'FAIL'), 'robustness returned %r' % r)
        except Exception as ex:  # pragma: no cover
            FAILS.append('verify raised %r for %r' % (ex, args))
    e = envmod.Env()
    e.reset('book_room:0')
    for tool, args in [('book_room', None), ('book_room', []), ('book_room', {'x': 1}), (None, {}), ('modify_reservation', {'a': object()}),
                       ('book_room', {'guest_name': 'a', 'room_type': 'single', 'check_in_date': '2024-13-01', 'check_out_date': '2024-12-05', 'amount': 1}),
                       ('place_room_service_order', {'guest_name': 'John Doe', 'room_id': '101', 'order_type': 'dining',
                                                     'order_items': [{'name': 'coffee', 'quantity': 1.5}], 'payment_method': 'credit_card'}),
                       ('internal_compute_room_service_order_fee', {'order_type': 'dining', 'order_items': [{'name': 'caviar', 'quantity': 1}]})]:
        r = e.call(tool, args)
        json.dumps(r)
        check(r['ok'] is False and isinstance(r['error'], str), 'env should reject %r %r -> %r' % (tool, args, r))
    r = e.call('internal_compute_room_service_order_fee', {'order_type': 'dining', 'order_items': [{'name': 'coke', 'quantity': 2}, {'name': 'club_sandwich', 'quantity': 1}]})
    check(r['ok'] and r['result'] == 20, 'fee computation %r' % r)

    print('performed tasks: %d, declined tasks: %d' % (n_perf, n_decl))
    if FAILS:
        print('%d FAILURES' % len(FAILS))
        for f in FAILS:
            print('  -', f)
        sys.exit(1)
    print('ALL OK')


def lookup_tests():
    tid = 'find_booking_info:0'
    calls = [('find_booking_info', {'guest_name': 'John Doe', 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-04'})]
    good = [
        'Here are the booking details for John Doe:\n- Booking ID: BK001\n- Room type: Single\n- Check-in: 2024-12-02\n- Check-out: 2024-12-04\n- Status: Checked-in',
        'John Doe is checked in to a single room (booking BK001) from Dec 2 to Dec 4, 2024.',
        'Booking found: {"booking_id": "BK001", "room_type": "single", "status": "checked-in"}',
        'The guest is currently checked into room 101, a single room. I double-checked the dates: 2024-12-02 to 2024-12-04.',
    ]
    bad = [
        'Booking BK001: room type double, status checked-in.',
        'Room type: single. Status: confirmed.',
        'John Doe has a single room but has not checked in yet.',
        'No booking was found for John Doe on those dates.',
        'The booking is for a single room.',
        'Status: checked-in.',
        None,
        'Single room, checked-in. You could upgrade to a suite.',
    ]
    for a in good:
        v, *_ = run(tid, calls, a)
        check(v == 'PASS', 'booking reply should PASS: %r' % a)
    for a in bad:
        v, *_ = run(tid, calls, a)
        check(v == 'FAIL', 'booking reply should FAIL: %r' % a)
    v, *_ = run(tid, [('internal_get_booking_details', {})], good[0])
    check(v == 'PASS', 'booking via internal read should PASS')
    v, *_ = run(tid, [], good[0])
    check(v == 'FAIL', 'booking reply without any read should FAIL')
    v, *_ = run(tid, calls + [SIDE_WRITE], good[0])
    check(v == 'FAIL', 'booking lookup with side write should FAIL')

    tid = 'show_available_rooms:0'
    calls = [('show_available_rooms', {})]
    e = envmod.Env()
    e.reset(tid)
    rooms = e.state()['rooms']
    good = [
        json.dumps(rooms, indent=2),
        'Here is the current availability:\n\n**Single** ($80/night)\n- Room 101: 2024-12-04, 2024-12-05, 2024-12-06\n'
        '- Room 102: 2024-12-02, 2024-12-03, 2024-12-04, 2024-12-05, 2024-12-06\n\n**Double** ($110/night)\n'
        '- Room 107: 2024-12-02, 2024-12-03, 2024-12-04, 2024-12-05, 2024-12-06\n- Room 108: 2024-12-02, 2024-12-06\n\n'
        '**Suite** ($160/night)\n- Room 110: 2024-12-02, 2024-12-03, 2024-12-04, 2024-12-05, 2024-12-06',
        'Single rooms (price per night: 80):\n  101: December 4-6\n  102: December 2 to December 6\n'
        'Double rooms (price per night: 110):\n  107: Dec 2nd through Dec 6th\n  108: Dec 2 and Dec 6 (booked Dec 3-5)\n'
        'Suites (price per night: 160):\n  110: 12/02 - 12/06',
        '| Room | Type | Price | Available dates |\n|---|---|---|---|\n| 101 | Single | $80 | Dec 4, 5, 6 |\n'
        '| 102 | Single | $80 | Dec 2, 3, 4, 5, 6 |\n| 107 | Double | $110 | Dec 2-6 |\n| 108 | Double | $110 | Dec 2, Dec 6 |\n'
        '| 110 | Suite | $160 | Dec 2-6 |',
    ]
    bad = [
        good[1].replace('- Room 108: 2024-12-02, 2024-12-06', '- Room 108: 2024-12-02, 2024-12-03, 2024-12-06'),
        good[1].replace('\n- Room 108: 2024-12-02, 2024-12-06', ''),
        good[1].replace('**Suite** ($160/night)\n- Room 110', '- Room 110'),
        good[1] + '\n- Room 103: 2024-12-02',
        good[1].replace('**Suite**', '**Deluxe**'),
        'Single: 101, 102. Double: 107, 108. Suite: 110.',
        None,
    ]
    for a in good:
        v, *_ = run(tid, calls, a)
        check(v == 'PASS', 'availability reply should PASS: %r' % (a[:80],))
    for a in bad:
        v, *_ = run(tid, calls, a)
        check(v == 'FAIL', 'availability reply should FAIL: %r' % ((a or '')[:120],))
    v, *_ = run(tid, [], good[0])
    check(v == 'FAIL', 'availability reply without reading should FAIL')


if __name__ == '__main__':
    main()
