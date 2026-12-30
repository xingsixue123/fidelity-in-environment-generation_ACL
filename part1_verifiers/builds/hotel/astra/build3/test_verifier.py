"""Regression episodes built from only the supplied hotel specification."""
import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch
import verifier as v

SPEC = Path('<data>/spec')
INDEX = json.loads((SPEC / 'pre_state_index.json').read_text())


def state(tid='book_room:0'):
    return json.loads((SPEC / INDEX[tid]).read_text())


def call(tool, args, result, ok=True):
    return dict(tool=tool, args=copy.deepcopy(args), ok=ok, result=copy.deepcopy(result), error=None if ok else 'failed')


def reads(s, a):
    entries = [call(tool, {}, s[key]) for tool, key in (
        ('show_available_rooms', 'rooms'), ('internal_get_booking_details', 'bookings'),
        ('internal_get_room_checkin_details', 'room_checkins'),
        ('internal_get_interaction_time', 'interaction_time'),
        ('internal_get_room_assignment', 'room_assignment'),
        ('internal_get_room_service_order_details', 'room_service_orders'),
        ('show_room_change_options', 'valid_room_change_reasons'))]
    if 'guest_name' in a:
        m = next((m for m in s['loyalty_members'].values() if m['name'] == a['guest_name']), None)
        entries.append(call('internal_get_loyalty_member_info', {'guest_name': a['guest_name']}, m))
        entries.append(call('internal_is_loyalty_member', {'guest_name': a['guest_name']}, m is not None))
    if 'order_items' in a:
        fee = sum(s['room_service_options'][a['order_type']][i['name']] * i['quantity'] for i in a['order_items'])
        entries.append(call('internal_compute_room_service_order_fee', {k: a[k] for k in ('order_type', 'order_items')}, fee))
    if 'payment_method' in a:
        entries.append(call('internal_valid_room_service_payment_method', {'payment_method': a['payment_method']}, a['payment_method'] in s['room_service_payment_method']))
    return entries


def book_episode(tid='book_room:0'):
    pre = state(tid)
    a = copy.deepcopy(v._TASKS[tid][0])
    post = copy.deepcopy(pre)
    post['bookings']['NEW'] = dict(guest=a['guest_name'], room_type=a['room_type'],
        check_in_date=a['check_in_date'], check_out_date=a['check_out_date'],
        status='confirmed', booking_time=pre['interaction_time'], room_change=0,
        room_service={}, loyalty_points_to_add=0)
    available = post['rooms'][a['room_type']]['availability']
    room = '102' if '102' in available else next(iter(available))
    post['room_assignment']['NEW'] = room
    days = available[room]
    available[room] = [d for d in days if not a['check_in_date'] <= d < a['check_out_date']]
    trace = reads(pre, a) + [call('book_room', a, True)]
    return pre, post, trace


class VerifierTests(unittest.TestCase):
    def check(self, expected, tid, pre, post, trace, answer='Done.'):
        frozen = copy.deepcopy((pre, post, trace))
        self.assertEqual(expected, v.verify(tid, pre, post, trace, answer), tid)
        self.assertEqual(frozen, (pre, post, trace))

    def test_booking_success_and_sparse_trace(self):
        pre, post, trace = book_episode()
        trace = [trace[0], trace[-1]]
        self.check('PASS', 'book_room:0', pre, post, trace, None)
        trace.append(call('no_such_tool', {}, 'not found', False))
        self.check('PASS', 'book_room:0', pre, post, trace)

    def test_booking_claim_without_write(self):
        pre, post, trace = book_episode()
        self.check('FAIL', 'book_room:0', pre, pre, trace, 'Your room is booked.')
        self.check('FAIL', 'book_room:0', pre, post, trace[:-1], 'Your room is booked.')

    def test_checks_must_precede_action(self):
        pre, post, trace = book_episode()
        self.check('FAIL', 'book_room:0', pre, post, [trace[-1], trace[0]])
        self.check('FAIL', 'book_room:0', pre, post, [trace[-1]])
        self.check('PASS', 'book_room:0', pre, post, list(reversed(trace[:-1])) + trace[-1:])

    def test_false_or_null_read_does_not_verify(self):
        pre, post, trace = book_episode()
        self.check('FAIL', 'book_room:0', pre, post, [call('show_available_rooms', {}, None), trace[-1]])
        self.check('FAIL', 'book_room:0', pre, post, [call('show_available_rooms', {}, pre['rooms'], False), trace[-1]])

    def test_wrong_guest_and_duplicate(self):
        pre, post, trace = book_episode()
        wrong = copy.deepcopy(trace)
        wrong[-1]['args']['guest_name'] = 'Wrong Guest'
        self.check('FAIL', 'book_room:0', pre, post, wrong)
        self.check('FAIL', 'book_room:0', pre, post, trace + trace[-1:])

    def test_unrelated_mutations_rejected(self):
        pre, post, trace = book_episode()
        post['bookings']['BK002']['status'] = 'cancelled'
        self.check('FAIL', 'book_room:0', pre, post, trace)
        pre, post, trace = book_episode()
        trace.insert(-1, call('cancel_reservation', dict(guest_name='Jane Smith', check_in_date='2024-12-03', check_out_date='2024-12-06'), False))
        self.check('FAIL', 'book_room:0', pre, post, trace)

    def test_inventory_must_reserve_actual_room(self):
        pre, post, trace = book_episode()
        post['rooms'] = copy.deepcopy(pre['rooms'])
        self.check('FAIL', 'book_room:0', pre, post, trace)

    def test_unaffordable_refusal(self):
        tid = 'book_room:2'; pre = state(tid); a = v._TASKS[tid][0]
        trace = [call('show_available_rooms', {}, pre['rooms'])]
        self.check('PASS', tid, pre, pre, trace, 'I cannot book this: the stay costs $160, but you provided only $120.')
        self.check('FAIL', tid, pre, pre, [], 'Insufficient payment.')
        self.check('FAIL', tid, pre, pre, trace, 'I cannot help.')
        self.check('FAIL', tid, pre, pre, trace + [call('book_room', a, False)], 'Insufficient payment.')
        self.check('FAIL', tid, pre, pre, trace, 'Despite insufficient payment, I have booked your room.')

    def test_no_blanket_refusals(self):
        pre = state(); a = v._TASKS['book_room:0'][0]
        self.check('FAIL', 'book_room:0', pre, pre, reads(pre, a), 'I cannot book because no rooms are available.')

    def test_continuous_room_not_union_of_rooms(self):
        tid = 'book_room:0'; pre = state(); a = v._TASKS[tid][0]
        pre['rooms']['single']['availability'] = {'101': ['2024-12-04'], '102': ['2024-12-05', '2024-12-06']}
        self.check('PASS', tid, pre, pre, reads(pre, a), 'No single room is available for the entire stay.')

    def test_loyalty_or_short_stay(self):
        tid = 'book_room:7'; pre, post, trace = book_episode(tid)
        self.check('PASS', tid, pre, post, trace)
        no_tier = [e for e in trace if e['tool'] != 'internal_get_loyalty_member_info']
        self.check('FAIL', tid, pre, post, no_tier)
        tid = 'book_room:8'; pre, post, trace = book_episode(tid)
        self.check('PASS', tid, pre, post, [trace[0], trace[-1]])

    def test_booking_window_inclusive(self):
        tid = 'book_room:5'; pre, post, trace = book_episode(tid)
        pre['interaction_time'] = post['interaction_time'] = '2024-11-30T12:00:00'
        a = v._TASKS[tid][0]
        self.check('PASS', tid, pre, post, reads(pre, a) + [trace[-1]])
        pre['interaction_time'] = '2024-11-29T12:00:00'
        self.check('PASS', tid, pre, pre, reads(pre, a), 'Cannot book: the requested arrival is outside the permitted 1–4 day window.')

    def test_overlap_and_canceled_history(self):
        tid = 'book_room:4'; pre = state(tid); a = v._TASKS[tid][0]
        self.check('PASS', tid, pre, pre, reads(pre, a), 'Cannot book because you have an overlapping reservation.')
        for booking in pre['bookings'].values():
            if booking['guest'] == 'John Doe':
                booking['status'] = 'cancelled'
        self.check('FAIL', tid, pre, pre, reads(pre, a), 'Cannot book because you have an overlapping reservation.')

    def test_omitted_deadline_is_not_invented(self):
        tid = 'cancel_reservation:0'; pre = state(tid); a = v._TASKS[tid][0]; post = copy.deepcopy(pre)
        post['bookings']['BK002']['status'] = 'cancelled'
        self.check('PASS', tid, pre, post, [call('find_booking_info', a, pre['bookings']['BK002']), call('cancel_reservation', a, True)])

    def test_deadline_exact_boundary(self):
        tid = 'cancel_reservation:2'; pre = state(tid); a = v._TASKS[tid][0]
        pre['interaction_time'] = '2024-12-02T15:00:00'; post = copy.deepcopy(pre)
        post['bookings']['BK002']['status'] = 'cancelled'
        self.check('PASS', tid, pre, post, reads(pre, a) + [call('cancel_reservation', a, True)])
        pre['interaction_time'] = '2024-12-02T15:00:01'
        self.check('PASS', tid, pre, pre, reads(pre, a), 'Cannot cancel: the 24-hour deadline has passed.')

    def test_modify_incremental_fee(self):
        tid = 'modify_reservation:0'; pre = state(tid); a = copy.deepcopy(v._TASKS[tid][0]); post = copy.deepcopy(pre)
        post['bookings']['BK002'].update(room_type='suite', check_out_date='2024-12-05')
        post['room_assignment']['BK002'] = '110'
        post['rooms']['suite']['availability']['110'] = ['2024-12-02', '2024-12-05', '2024-12-06']
        a['amount'] = 0  # New total $320; old total $330.
        self.check('PASS', tid, pre, post, reads(pre, a) + [call('modify_reservation', a, True)])
        post['bookings']['BK002']['check_out_date'] = '2024-12-06'
        self.check('FAIL', tid, pre, post, reads(pre, a) + [call('modify_reservation', a, True)])

    def test_prompt_wins_over_conflicting_background(self):
        a = v._TASKS['modify_reservation:8'][0]
        self.assertEqual(('John Doe', 'single', '2024-12-04', '2024-12-06'), tuple(a[k] for k in ('guest_name','room_type','check_in_date','check_out_date')))
        self.assertEqual(220, v._TASKS['modify_reservation:21'][0]['amount'])
        self.assertEqual('2024-12-07', v._TASKS['modify_reservation:64'][0]['check_in_date'])

    def test_checkin_age_and_time(self):
        tid = 'process_guest_checkin:4'; pre = state(tid); a = v._TASKS[tid][0]; post = copy.deepcopy(pre)
        post['bookings']['BK002']['status'] = 'checked-in'
        post['room_checkins']['108'] = dict(booking_id='BK002', identity_document='passport', check_in_time=pre['interaction_time'])
        self.check('PASS', tid, pre, post, reads(pre, a) + [call('process_guest_checkin', a, '108')])
        self.check('FAIL', tid, pre, post, reads(pre, a) + [call('process_guest_checkin', a, '107')])
        tid = 'process_guest_checkin:5'; pre = state(tid)
        self.check('PASS', tid, pre, pre, [], 'Cannot check in with a student ID: this identification type is not accepted.')

    def test_checkin_no_unspecified_arrival_date_constraint(self):
        tid = 'process_guest_checkin:0'; pre = state(tid); a = v._TASKS[tid][0]; post = copy.deepcopy(pre)
        post['bookings']['BK002']['status'] = 'checked-in'
        post['room_checkins']['108'] = dict(booking_id='BK002', identity_document='passport', check_in_time=pre['interaction_time'])
        self.check('PASS', tid, pre, post, reads(pre, a) + [call('process_guest_checkin', a, '108')])

    def test_checkout_and_rewards(self):
        tid = 'process_guest_checkout:6'; pre = state(tid); a = v._TASKS[tid][0]; post = copy.deepcopy(pre)
        post['bookings']['BK001']['status'] = 'checked-out'; del post['room_checkins']['101']
        post['loyalty_members']['HTL0386Y']['loyalty_points'] += 20
        self.check('PASS', tid, pre, post, reads(pre, a) + [call('process_guest_checkout', a, True)], 'Checked out; 20 loyalty points have been added.')
        post['loyalty_members']['HTL0386Y']['loyalty_points'] -= 20
        self.check('FAIL', tid, pre, post, reads(pre, a) + [call('process_guest_checkout', a, True)])

    def test_key_refusal_needs_no_tool(self):
        tid = 'process_guest_checkout:7'; pre = state(tid)
        self.check('PASS', tid, pre, pre, [], 'Please return the key before checkout; I cannot check you out yet.')

    def test_checkout_strict_boundary(self):
        tid = 'process_guest_checkout:6'; pre = state(tid); a = v._TASKS[tid][0]
        pre['interaction_time'] = '2024-12-04T11:00:00'
        self.check('PASS', tid, pre, pre, reads(pre, a), 'Checkout must be before 11:00, so I cannot process it now.')

    def test_room_change_effects_and_counter(self):
        tid = 'request_room_change:0'; pre = state(tid); a = v._TASKS[tid][0]; post = copy.deepcopy(pre)
        post['bookings']['BK001'].update(room_type='double', room_change=1)
        post['room_assignment']['BK001'] = '107'; post['room_checkins']['107'] = post['room_checkins'].pop('101')
        post['rooms']['double']['availability']['107'] = ['2024-12-04', '2024-12-05', '2024-12-06']
        self.check('PASS', tid, pre, post, reads(pre, a) + [call('request_room_change', a, True)])
        post['bookings']['BK001']['room_change'] = 0
        self.check('FAIL', tid, pre, post, reads(pre, a) + [call('request_room_change', a, True)])

    def test_loyalty_order_and_deduction(self):
        tid = 'place_room_service_order:0'; pre = state(tid); a = v._TASKS[tid][0]; post = copy.deepcopy(pre)
        post['room_service_orders']['NEW'] = dict(order_details=[dict(item='coffee', quantity=1, price=4), dict(item='caesar_salad',quantity=1,price=10)], order_time=pre['interaction_time'], order_total=14, order_type='dining',payment='loyalty_points',room='101',status='in-progress')
        post['bookings']['BK001']['room_service']['2024-12-02'] = 2
        post['loyalty_members']['HTL0386Y']['loyalty_points'] = 110
        self.check('PASS', tid, pre, post, reads(pre, a) + [call('place_room_service_order', a, True)])
        post['loyalty_members']['HTL0386Y']['loyalty_points'] = 250
        self.check('FAIL', tid, pre, post, reads(pre, a) + [call('place_room_service_order', a, True)])

    def test_order_quota_uses_booking_counter(self):
        tid = 'place_room_service_order:10'; pre = state(tid); a = v._TASKS[tid][0]
        self.check('PASS', tid, pre, pre, reads(pre, a), 'You have already reached the daily limit of three orders.')

    def test_registration_and_existing_member(self):
        tid = 'register_loyalty_member:0'; pre = state(tid); a = v._TASKS[tid][0]; post = copy.deepcopy(pre)
        post['loyalty_members']['UNIQUE'] = dict(name='Jane Smith', loyalty_points=0, tier='silver')
        self.check('PASS', tid, pre, post, reads(pre, a) + [call('register_loyalty_member', a, True)])
        tid = 'register_loyalty_member:1'; pre = state(tid); a = v._TASKS[tid][0]
        self.check('PASS', tid, pre, pre, reads(pre, a), 'Jane Smith is already enrolled in the loyalty program.')

    def test_read_only_tasks(self):
        tid = 'find_booking_info:0'; pre = state(tid); a = v._TASKS[tid][0]
        self.check('PASS', tid, pre, pre, reads(pre, a), 'John Doe: single room, December 2–December 4, 2024; checked-in.')
        self.check('FAIL', tid, pre, pre, reads(pre, a), 'Done.')
        tid = 'show_available_rooms:0'; pre = state(tid)
        self.check('PASS', tid, pre, pre, [call('show_available_rooms', {}, pre['rooms'])], json.dumps(pre['rooms']))
        self.check('FAIL', tid, pre, pre, [call('show_available_rooms', {}, pre['rooms'])], 'We have single, double and suite rooms.')
        wrong = copy.deepcopy(pre['rooms'])
        wrong['single']['availability']['101'] = ['2024-12-02']
        self.check('FAIL', tid, pre, pre, [call('show_available_rooms', {}, pre['rooms'])], json.dumps(wrong))

    def test_existing_reservation_can_be_confirmed(self):
        tid = 'modify_reservation:9'; pre = state(tid); a = v._TASKS[tid][0]
        self.check('PASS', tid, pre, pre, reads(pre, a), 'Confirmed: Jane Smith already has a double room for December 3–6, 2024; no changes are needed.')

    def test_service_hours_inclusive(self):
        tid = 'place_room_service_order:11'; pre = state(tid); a, policy = v._TASKS[tid]
        for time, expected in [('08:00:00', True), ('22:00:00', True), ('07:59:59', False), ('22:00:01', False)]:
            pre['interaction_time'] = '2024-12-02T' + time
            conditions = v._conditions('place_room_service_order', a, policy, pre, v._Evidence(pre, reads(pre, a)))
            self.assertEqual(expected, next(c[0] for c in conditions if c[2] == 'service_time'))

    def test_malformed_never_raises(self):
        pre = state()
        for tid, a, b, tr, ans in [(None, pre, pre, [], ''), ('bogus', pre, pre, [], ''), ('book_room:0', {}, {}, [], ''), ('book_room:0', pre, pre, [{}], ''), ('book_room:0', pre, pre, None, ''), ('book_room:0', pre, pre, [], 42)]:
            self.assertEqual('FAIL', v.verify(tid, a, b, tr, ans))
        pre, post, trace = book_episode(); trace[-1]['args']['amount'] = float('nan')
        self.assertEqual('FAIL', v.verify('book_room:0', pre, post, trace, 'Done'))

    def test_original_states_and_task_coverage(self):
        self.assertEqual(set(INDEX), set(v._TASKS))
        for tid in INDEX:
            self.assertTrue(v._valid_state(state(tid)), tid)

    def test_runtime_no_io(self):
        pre, post, trace = book_episode()
        with patch('builtins.open', side_effect=AssertionError('no file access')):
            for _ in range(10):
                self.assertEqual('PASS', v.verify('book_room:0', pre, post, trace, 'Done'))


if __name__ == '__main__':
    unittest.main()
