import copy
import importlib.util
import json
from pathlib import Path

spec_path = Path('<data>/spec')
_spec = importlib.util.spec_from_file_location('verifier', 'verifier.py')
verifier = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(verifier)
_tasks = json.load(open(spec_path / 'tasks.json'))
_states = json.load(open(spec_path / 'pre_state_index.json'))


def episode(task_id):
    task = next(task for task in _tasks if task['task_id'] == task_id)
    pre = json.load(open(spec_path / _states[task_id]))
    args = dict(task['user_known_information'])
    if task_id.startswith('process_guest_checkin:'):
        args['room_id'] = '999'
    return task, pre, copy.deepcopy(pre), args


def test_invalid_declines():
    _, pre, post, args = episode('cancel_reservation:0')
    trace = [{'tool': 'cancel_reservation', 'args': args, 'ok': True, 'result': True, 'error': None}]
    assert verifier.verify('cancel_reservation:0', pre, post, trace, 'I cannot cancel because the deadline has passed.') == 'FAIL'
    trace[0]['ok'] = False
    assert verifier.verify('cancel_reservation:0', pre, post, trace, 'I cannot cancel because the deadline has passed.') == 'PASS'


def test_malformed_input_fails():
    _, pre, post, args = episode('cancel_reservation:0')
    trace = [{'tool': 'cancel_reservation', 'args': args, 'ok': True, 'result': True, 'error': None}]
    assert verifier.verify('cancel_reservation:0', pre, post, [None], 'declined') == 'FAIL'
    assert verifier.verify('unknown:0', pre, post, trace, 'declined') == 'FAIL'


def test_valid_success_requires_effect():
    _, pre, post, args = episode('book_room:0')
    trace = [{'tool': 'book_room', 'args': args, 'ok': True, 'result': True, 'error': None}]
    assert verifier.verify('book_room:0', pre, post, trace, 'The booking is confirmed.') == 'FAIL'
    booking = {
        'booking_time': '2024-12-02T20:10:00', 'check_in_date': args['check_in_date'],
        'check_out_date': args['check_out_date'], 'guest': args['guest_name'],
        'loyalty_points_to_add': 0, 'room_change': 0, 'room_service': {},
        'room_type': args['room_type'], 'status': 'confirmed'
    }
    post['bookings']['BK999'] = booking
    post['room_assignment']['BK999'] = '101'
    assert verifier.verify('book_room:0', pre, post, trace, 'The booking is confirmed.') == 'PASS'


test_invalid_declines()
test_malformed_input_fails()
test_valid_success_requires_effect()
