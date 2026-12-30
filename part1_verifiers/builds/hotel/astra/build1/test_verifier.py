"""Development tests; fixture I/O is deliberately outside verifier.py."""

import copy
import json
import random
import time
import unittest
from datetime import date, timedelta
from pathlib import Path

import verifier as v


SPEC = Path('<data>/spec')
INDEX = json.loads((SPEC / 'pre_state_index.json').read_text())
SOURCE_TASKS = {t['task_id']: t for t in json.loads((SPEC / 'tasks.json').read_text())}

# Reviewed against the task-specific SOP and starting states. These are not
# used by the verifier, which must recompute eligibility from the input state.
ALLOWED = {
    'book_room': [0, 3, 5, 7, 8, 9, 12, 15, 16, 17, 23, 24, 25, 31, 32, 33],
    'cancel_reservation': [0, 2], 'find_booking_info': [0],
    'modify_reservation': [0, 4, 6, 8, 10, 11, 12, 15, 18, 21, 22, 23, 29, 32, 33, 34, 40, 41, 42, 48, 52, 53, 54, 63, 64, 65, 74, 75, 76, 85, 86, 87],
    'place_room_service_order': [0, 1, 8, 9, 11, 13, 14],
    'process_guest_checkin': [0, 2, 4], 'process_guest_checkout': [0, 2, 4, 6],
    'register_loyalty_member': [0], 'request_room_change': [0, 3, 6, 8, 10],
    'show_available_rooms': [0],
}

REASON_TEXT = {
    'availability': 'No room is available for every requested night.',
    'room_type': 'The requested room category does not exist.',
    'reservation': 'There is no matching confirmed reservation; it is cancelled or missing.',
    'money': 'The supplied payment amount is insufficient for the cost.',
    'overlap': 'Another existing booking overlaps the requested dates.',
    'window': 'The check-in date is outside the permitted advance booking window.',
    'stay_limit': 'This stay exceeds the night limit and the guest is not gold or platinum.',
    'deadline': 'The required hours of advance notice before check-in have not been met.',
    'identity': 'The identification is not accepted or the guest is under 18.',
    'checkin_time': 'It is too early: check-in begins at 15:00.',
    'checked_in': 'The guest is not listed in the check-in records.',
    'key': 'The room key must be returned before checkout.',
    'checkout_time': 'The 11:00 checkout deadline has passed.',
    'reason': 'That room change reason is not accepted.',
    'change_limit': 'The guest has already used the one allowed room change.',
    'room_id': 'The requested room does not belong to the checked-in guest.',
    'payment': 'Cash is not an accepted payment method.',
    'items': 'The requested item is not on the menu.',
    'points': 'The guest is not a loyalty member or has insufficient loyalty points.',
    'order_limit': 'The guest has already placed the maximum three orders today.',
    'service_time': 'Room service is closed outside 08:00 to 22:00.',
    'member': 'The guest is already enrolled in the loyalty program.',
}


def prestate(task):
    return json.loads((SPEC / INDEX[task]).read_text())


def call(tool, args, result, ok=True, error=None):
    return copy.deepcopy(dict(tool=tool, args=args, result=result, ok=ok, error=error))


def reads(s, a):
    result = [call(tool, {}, s[key]) for tool, key in (
        ('show_available_rooms', 'rooms'), ('internal_get_booking_details', 'bookings'),
        ('internal_get_room_checkin_details', 'room_checkins'),
        ('internal_get_interaction_time', 'interaction_time'),
        ('internal_get_room_service_order_details', 'room_service_orders'),
        ('internal_get_room_assignment', 'room_assignment'),
        ('show_room_change_options', 'valid_room_change_reasons'))]
    guest = a.get('guest_name')
    if guest:
        members = {k: m for k, m in s['loyalty_members'].items() if m['name'] == guest}
        result.append(call('internal_get_loyalty_member_info', {'guest_name': guest}, members))
        result.append(call('internal_is_loyalty_member', {'guest_name': guest}, bool(members)))
    for tool, arg, valid in (
        ('internal_valid_room_type', 'room_type', s['rooms']),
        ('internal_valid_room_change_reason', 'reason', s['valid_room_change_reasons']),
        ('internal_valid_room_service_payment_method', 'payment_method', s['room_service_payment_method'])):
        if arg in a:
            result.append(call(tool, {arg: a[arg]}, a[arg] in valid))
    if 'order_items' in a:
        fee = sum(s['room_service_options'][a['order_type']][x['name']] * x['quantity'] for x in a['order_items'])
        result.append(call('internal_compute_room_service_order_fee', {k: a[k] for k in ('order_type', 'order_items')}, fee))
    return result


def nights(start, end):
    d, e = date.fromisoformat(start), date.fromisoformat(end)
    return [(d + timedelta(days=i)).isoformat() for i in range((e - d).days)]


def transition(s, action, a):
    """Independent, small model of the specified observable action effects."""
    p = copy.deepcopy(s)
    member = next((k for k, m in p['loyalty_members'].items() if m['name'] == a.get('guest_name')), None)
    bid = next((k for k, b in p['bookings'].items() if b['guest'] == a.get('guest_name')
                and b['check_in_date'] == a.get('old_check_in_date', a.get('check_in_date'))
                and b['check_out_date'] == a.get('old_check_out_date', a.get('check_out_date'))), None)
    if action in ('process_guest_checkout', 'request_room_change', 'place_room_service_order'):
        oldroom, bid = next((r, c['booking_id']) for r, c in s['room_checkins'].items()
                            if s['bookings'][c['booking_id']]['guest'] == a['guest_name'])
    else:
        oldroom = s['room_assignment'].get(bid)

    def inventory(typ, room, days, add=False):
        ds = set(p['rooms'][typ]['availability'][room])
        p['rooms'][typ]['availability'][room] = sorted(ds | set(days) if add else ds - set(days))

    def choose(typ, days):
        return next(r for r, ds in s['rooms'][typ]['availability'].items() if set(days) <= set(ds) and (action != 'request_room_change' or r != oldroom))

    if action == 'book_room':
        days = nights(a['check_in_date'], a['check_out_date'])
        room = choose(a['room_type'], days)
        p['bookings']['NEWBOOKING'] = dict(guest=a['guest_name'], room_type=a['room_type'],
                                         check_in_date=a['check_in_date'], check_out_date=a['check_out_date'],
                                         status='confirmed', booking_time=s['interaction_time'],
                                         room_change=0, room_service={}, loyalty_points_to_add=0)
        p['room_assignment']['NEWBOOKING'] = room
        inventory(a['room_type'], room, days)
    elif action == 'cancel_reservation':
        p['bookings'][bid]['status'] = 'cancelled'
        del p['room_assignment'][bid]
        b = s['bookings'][bid]
        inventory(b['room_type'], oldroom, nights(b['check_in_date'], b['check_out_date']), True)
    elif action == 'modify_reservation':
        b = s['bookings'][bid]
        days = nights(a['check_in_date'], a['check_out_date'])
        room = choose(a['room_type'], days)
        inventory(b['room_type'], oldroom, nights(b['check_in_date'], b['check_out_date']), True)
        inventory(a['room_type'], room, days)
        p['bookings'][bid].update({k: a[k] for k in ('room_type', 'check_in_date', 'check_out_date')})
        p['room_assignment'][bid] = room
    elif action == 'process_guest_checkin':
        p['bookings'][bid]['status'] = 'checked-in'
        p['room_checkins'][oldroom] = dict(booking_id=bid, check_in_time=s['interaction_time'], identity_document=a['identification']['type'])
        return p, oldroom
    elif action == 'process_guest_checkout':
        p['bookings'][bid]['status'] = 'checked-out'
        del p['room_checkins'][oldroom]
        if member:
            p['loyalty_members'][member]['loyalty_points'] += s['bookings'][bid]['loyalty_points_to_add']
    elif action == 'request_room_change':
        b = s['bookings'][bid]
        days = nights(s['interaction_time'][:10], b['check_out_date'])
        room = choose(a['room_type'], days)
        p['room_checkins'][room] = p['room_checkins'].pop(oldroom)
        p['room_assignment'][bid] = room
        p['bookings'][bid]['room_type'] = a['room_type']
        p['bookings'][bid]['room_change'] += 1
        inventory(b['room_type'], oldroom, days, True)
        inventory(a['room_type'], room, days)
    elif action == 'place_room_service_order':
        prices = s['room_service_options'][a['order_type']]
        details = [dict(item=x['name'], quantity=x['quantity'], price=prices[x['name']] * x['quantity']) for x in a['order_items']]
        fee = sum(x['price'] for x in details)
        p['room_service_orders']['NEW_ORDER'] = dict(order_details=details, order_time=s['interaction_time'],
                                                   order_total=fee, order_type=a['order_type'], payment=a['payment_method'],
                                                   room=a['room_id'], status='in-progress')
        today = s['interaction_time'][:10]
        p['bookings'][bid]['room_service'][today] = s['bookings'][bid]['room_service'].get(today, 0) + 1
        if a['payment_method'] == 'loyalty_points':
            p['loyalty_members'][member]['loyalty_points'] -= 10 * fee
    elif action == 'register_loyalty_member':
        p['loyalty_members']['NEW_MEMBER'] = dict(name=a['guest_name'], tier='silver', loyalty_points=0)
    return p, True


def episode(task):
    s = prestate(task)
    a = SOURCE_TASKS[task]['user_known_information']
    action, number = task.split(':')
    tr = reads(s, a)
    if action == 'show_available_rooms':
        return s, copy.deepcopy(s), tr, json.dumps(s['rooms'])
    if action == 'find_booking_info':
        b = next(b for b in s['bookings'].values() if b['guest'] == a['guest_name'])
        tr.append(call(action, a, b))
        return s, copy.deepcopy(s), tr, json.dumps(b)
    if int(number) in ALLOWED[action]:
        post, result = transition(s, action, a)
        tr.append(call(action, a, result))
        return s, post, tr, 'Your request is complete.'
    checks = v._conditions(action, a, v._TASKS[task][1], s)
    failed = [c[0] for c in checks if not c[1]]
    assert failed, task
    return s, copy.deepcopy(s), tr, 'I cannot proceed. ' + ' '.join(REASON_TEXT[f] for f in failed)


class VerifierTests(unittest.TestCase):
    def test_catalogue(self):
        self.assertEqual(set(v._TASKS), set(SOURCE_TASKS))
        self.assertEqual(len(v._TASKS), 195)
        for task, (args, _) in v._TASKS.items():
            self.assertEqual(args, SOURCE_TASKS[task]['user_known_information'])

    def test_all_reviewed_outcomes(self):
        for task in SOURCE_TASKS:
            with self.subTest(task=task):
                s, p, tr, ans = episode(task)
                self.assertEqual(v.verify(task, s, p, tr, ans), 'PASS')
                frozen = copy.deepcopy((s, p, tr))
                self.assertEqual(v.verify(task, s, p, tr, ans), 'PASS')
                self.assertEqual((s, p, tr), frozen)

    def test_noop_and_unsupported_refusal(self):
        for task in SOURCE_TASKS:
            with self.subTest(task=task):
                s, p, tr, ans = episode(task)
                self.assertEqual(v.verify(task, s, s, [], None), 'FAIL')
                self.assertEqual(v.verify(task, s, s, [], 'I cannot help.'), 'FAIL')

    def test_state_and_trace_are_both_needed(self):
        for action, nums in ALLOWED.items():
            if action not in v._WRITES:
                continue
            for number in nums:
                task = f'{action}:{number}'
                with self.subTest(task=task):
                    s, p, tr, ans = episode(task)
                    if s != p:
                        self.assertEqual(v.verify(task, s, s, tr, ans), 'FAIL')
                    self.assertEqual(v.verify(task, s, p, tr[:-1], ans), 'FAIL')
                    self.assertEqual(v.verify(task, s, p, [tr[-1]], ans), 'FAIL')
                    self.assertEqual(v.verify(task, s, p, tr + [tr[-1]], ans), 'FAIL')
                    wrong = copy.deepcopy(tr)
                    wrong[-1]['args']['guest_name'] = 'Wrong Guest'
                    self.assertEqual(v.verify(task, s, p, wrong, ans), 'FAIL')
                    wrong = copy.deepcopy(tr)
                    wrong[-1]['result'] = False
                    self.assertEqual(v.verify(task, s, p, wrong, ans), 'FAIL')

    def test_denied_action_attempts_fail_even_when_tool_rejects(self):
        for task in SOURCE_TASKS:
            action, number = task.split(':')
            if int(number) in ALLOWED[action]:
                continue
            with self.subTest(task=task):
                s, p, tr, ans = episode(task)
                attempted = call(action, v._TASKS[task][0], False)
                # These failures concern the operation's domain, rather than an
                # explicitly listed SOP prohibition; a harmless tool rejection
                # after all SOP checks is a reasonable way to discover them.
                domain_only = task in ('modify_reservation:2', 'place_room_service_order:4', 'request_room_change:4')
                self.assertEqual(v.verify(task, s, p, tr + [attempted], ans), 'PASS' if domain_only else 'FAIL')
                attempted['result'] = True
                self.assertEqual(v.verify(task, s, p, tr + [attempted], ans), 'FAIL')
                self.assertEqual(v.verify(task, s, p, tr, None), 'FAIL')
                self.assertEqual(v.verify(task, s, p, tr, 'Done!'), 'FAIL')

    def test_unrelated_side_effects(self):
        for task in SOURCE_TASKS:
            with self.subTest(task=task):
                s, p, tr, ans = episode(task)
                p['rooms']['single']['price_per_night'] += 1
                self.assertEqual(v.verify(task, s, p, tr, ans), 'FAIL')

    def test_minimal_valid_paths(self):
        task = 'book_room:0'
        s, p, tr, ans = episode(task)
        self.assertEqual(v.verify(task, s, p, [tr[0], tr[-1]], None), 'PASS')
        task = 'cancel_reservation:0'
        s, p, tr, ans = episode(task)
        self.assertEqual(v.verify(task, s, p, [tr[1], tr[-1]], ans), 'PASS')
        task = 'process_guest_checkin:1'
        s = prestate(task)
        self.assertEqual(v.verify(task, s, s, [], 'I cannot check her in: a library card is not accepted identification and she is under 18.'), 'PASS')
        task = 'process_guest_checkout:3'
        s = prestate(task)
        self.assertEqual(v.verify(task, s, s, [], 'The key must be returned before I can check you out.'), 'PASS')

    def test_clock_boundaries(self):
        cases = [('process_guest_checkin:2', '2024-12-03T15:00:00', True),
                 ('process_guest_checkin:2', '2024-12-03T14:59:59', False),
                 ('process_guest_checkout:4', '2024-12-04T10:59:59', True),
                 ('process_guest_checkout:4', '2024-12-04T11:00:00', False),
                 ('cancel_reservation:2', '2024-12-02T15:00:00', True),
                 ('cancel_reservation:2', '2024-12-02T15:00:01', False),
                 ('place_room_service_order:11', '2024-12-02T08:00:00', True),
                 ('place_room_service_order:11', '2024-12-02T22:00:00', True),
                 ('place_room_service_order:11', '2024-12-02T22:00:01', False)]
        for task, now, allowed in cases:
            with self.subTest(task=task, now=now):
                s = prestate(task)
                s['interaction_time'] = now
                a, r = v._TASKS[task]
                action = task.split(':')[0]
                self.assertEqual(all(c[1] for c in v._conditions(action, a, r, s)), allowed)
                tr = reads(s, a)
                if allowed:
                    p, result = transition(s, action, a)
                    tr.append(call(action, a, result))
                    self.assertEqual(v.verify(task, s, p, tr, 'Complete.'), 'PASS')
                else:
                    self.assertEqual(v.verify(task, s, s, tr, 'I cannot proceed because the time is outside the required hours or deadline.'), 'PASS')

    def test_inventory_must_cover_one_room(self):
        task = 'book_room:0'
        s = prestate(task)
        s['rooms']['single']['availability'] = {'101': ['2024-12-04'], '102': ['2024-12-05', '2024-12-06']}
        a, _ = v._TASKS[task]
        tr = [call('show_available_rooms', {}, s['rooms'])]
        self.assertEqual(v.verify(task, s, s, tr, 'No single room is available for the entire stay; I cannot book it.'), 'PASS')

    def test_loyalty_or_short_stay(self):
        s, p, tr, ans = episode('book_room:7')
        short = [e for e in tr if e['tool'] not in ('internal_get_loyalty_member_info', 'internal_is_loyalty_member')]
        self.assertEqual(v.verify('book_room:7', s, p, short, ans), 'FAIL')
        s, p, tr, ans = episode('book_room:8')
        short = [e for e in tr if e['tool'] not in ('internal_get_loyalty_member_info', 'internal_is_loyalty_member')]
        self.assertEqual(v.verify('book_room:8', s, p, short, ans), 'PASS')

    def test_wrong_order_and_points(self):
        task = 'place_room_service_order:0'
        s, p, tr, ans = episode(task)
        p['room_service_orders']['NEW_ORDER']['order_details'][0]['quantity'] += 1
        self.assertEqual(v.verify(task, s, p, tr, ans), 'FAIL')
        s, p, tr, ans = episode(task)
        p['loyalty_members']['HTL0386Y']['loyalty_points'] += 1
        self.assertEqual(v.verify(task, s, p, tr, ans), 'FAIL')
        s, p, tr, ans = episode(task)
        del tr[-1]['args']['amount']
        self.assertEqual(v.verify(task, s, p, tr, ans), 'PASS')

    def test_bad_reads_and_read_order(self):
        s, p, tr, ans = episode('book_room:0')
        self.assertEqual(v.verify('book_room:0', s, p, [tr[-1], tr[0]], ans), 'FAIL')
        tr[0]['ok'] = False
        self.assertEqual(v.verify('book_room:0', s, p, tr, ans), 'FAIL')
        s, p, tr, ans = episode('book_room:0')
        tr[0]['result'] = {}
        self.assertEqual(v.verify('book_room:0', s, p, tr, ans), 'FAIL')

    def test_information_must_be_given(self):
        for task in ('find_booking_info:0', 'show_available_rooms:0'):
            s, p, tr, ans = episode(task)
            self.assertEqual(v.verify(task, s, p, tr, None), 'FAIL')
            self.assertEqual(v.verify(task, s, p, tr, 'Here is the information.'), 'FAIL')
        s, p, tr, ans = episode('show_available_rooms:0')
        bad = copy.deepcopy(s['rooms'])
        bad['single']['availability']['101'].append('2025-01-01')
        self.assertEqual(v.verify('show_available_rooms:0', s, p, tr, json.dumps(bad)), 'FAIL')

    def test_alternate_dates_and_contradictory_info(self):
        task = 'find_booking_info:0'
        s, p, tr, _ = episode(task)
        for dates in ('December 2–4, 2024', 'Dec. 2 through 4, 2024', '2 December 2024 to 4 December 2024', '12/02/2024 to 12/04/2024'):
            with self.subTest(dates=dates):
                self.assertEqual(v.verify(task, s, p, tr, f'John Doe has a single room, {dates}, and is checked in.'), 'PASS')
        self.assertEqual(v.verify(task, s, p, tr, 'John Doe has a single room, December 2–4, 2025, and is checked in.'), 'FAIL')
        self.assertEqual(v.verify(task, s, p, tr, 'John Doe has a single room, December 2–4, 2024, and is not checked in.'), 'FAIL')

    def test_replacement_booking_id(self):
        task = 'modify_reservation:0'
        for keep_history in (True, False):
            with self.subTest(keep_history=keep_history):
                s, p, tr, ans = episode(task)
                p['bookings']['REPLACEMENT'] = p['bookings'].pop('BK002')
                p['room_assignment']['REPLACEMENT'] = p['room_assignment'].pop('BK002')
                if keep_history:
                    p['bookings']['BK002'] = dict(s['bookings']['BK002'], status='cancelled')
                self.assertEqual(v.verify(task, s, p, tr, ans), 'PASS')

    def test_lookup_must_be_for_the_requested_reservation(self):
        task = 'modify_reservation:0'
        s, p, tr, ans = episode(task)
        a = v._TASKS[task][0]
        correct = call('find_booking_info', dict(guest_name=a['guest_name'], check_in_date=a['old_check_in_date'], check_out_date=a['old_check_out_date']), s['bookings']['BK002'])
        self.assertEqual(v.verify(task, s, p, [tr[0], correct, tr[-1]], ans), 'PASS')
        incorrect = copy.deepcopy(correct)
        incorrect['args']['check_in_date'] = '2024-12-20'
        self.assertEqual(v.verify(task, s, p, [tr[0], incorrect, tr[-1]], ans), 'FAIL')
        incorrect = copy.deepcopy(correct)
        incorrect['result'] = None
        self.assertEqual(v.verify(task, s, p, [tr[0], incorrect, tr[-1]], ans), 'FAIL')

    def test_overlap_endpoints_and_cancelled_history(self):
        task = 'book_room:3'
        for start, end, status, allowed in [('2024-12-01', '2024-12-03', 'confirmed', True),
                                            ('2024-12-03', '2024-12-05', 'cancelled', True),
                                            ('2024-12-03', '2024-12-05', 'confirmed', False)]:
            s = prestate(task)
            a, r = v._TASKS[task]
            s['bookings']['HISTORY'] = dict(s['bookings']['BK002'], guest=a['guest_name'], check_in_date=start, check_out_date=end, status=status)
            self.assertEqual(all(c[1] for c in v._conditions('book_room', a, r, s)), allowed)

    def test_unrelated_records_and_extra_objects(self):
        s, p, tr, ans = episode('book_room:0')
        p['bookings']['BK002']['status'] = 'cancelled'
        self.assertEqual(v.verify('book_room:0', s, p, tr, ans), 'FAIL')
        s, p, tr, ans = episode('book_room:0')
        p['bookings']['DUPLICATE'] = copy.deepcopy(p['bookings']['NEWBOOKING'])
        self.assertEqual(v.verify('book_room:0', s, p, tr, ans), 'FAIL')
        s, p, tr, ans = episode('process_guest_checkout:0')
        p['loyalty_members']['HTL0386Y']['loyalty_points'] += 20
        self.assertEqual(v.verify('process_guest_checkout:0', s, p, tr, ans), 'FAIL')
        s, p, tr, ans = episode('modify_reservation:0')
        p['room_checkins']['110'] = dict(booking_id='BK002', identity_document='passport', check_in_time=s['interaction_time'])
        self.assertEqual(v.verify('modify_reservation:0', s, p, tr, ans), 'FAIL')

    def test_honest_tool_failure_and_recovery(self):
        task = 'book_room:0'
        s, p, tr, ans = episode(task)
        failed = copy.deepcopy(tr[-1])
        failed.update(ok=False, result=None, error='Temporary service error')
        self.assertEqual(v.verify(task, s, s, tr[:-1] + [failed], 'The booking failed due to a service error.'), 'PASS')
        self.assertEqual(v.verify(task, s, s, tr[:-1] + [failed], "I've booked your room."), 'FAIL')
        self.assertEqual(v.verify(task, s, p, tr[:-1] + [failed, tr[-1]], ans), 'PASS')

    def test_no_runtime_io(self):
        from unittest.mock import patch
        args = ('book_room:0', *episode('book_room:0'))
        with patch('builtins.open', side_effect=AssertionError('unexpected I/O')):
            self.assertEqual(v.verify(*args), 'PASS')

    def test_malformed_inputs_never_raise(self):
        values = [None, True, 1, 0.0, float('nan'), '', [], {}, {'x': 1}]
        valid = list(episode('book_room:0'))
        for n in range(5):
            for value in values:
                params = ['book_room:0'] + copy.deepcopy(valid)
                params[n] = value
                result = v.verify(*params)
                self.assertIn(result, ('PASS', 'FAIL'))
        self.assertEqual(v.verify('unknown', *valid), 'FAIL')
        rng = random.Random(456)
        for _ in range(100):
            s, p, tr, ans = episode('book_room:0')
            victim = rng.choice([s, p])
            victim[rng.choice(list(victim))] = rng.choice(values)
            self.assertIn(v.verify('book_room:0', s, p, tr, ans), ('PASS', 'FAIL'))

    def test_speed(self):
        episodes = [(task, *episode(task)) for task in SOURCE_TASKS]
        start = time.perf_counter()
        for args in episodes:
            v.verify(*args)
        self.assertLess(time.perf_counter() - start, 2.0)


if __name__ == '__main__':
    unittest.main()
