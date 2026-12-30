"""Tests use only the supplied specification and handmade state transitions."""
import copy
import json
from pathlib import Path
import unittest
from datetime import date, timedelta
import verifier as v

SPEC = Path('<data>/spec')
INDEX = json.loads((SPEC / 'pre_state_index.json').read_text())


def state(tid='book_room:0'):
    return json.loads((SPEC / INDEX[tid]).read_text())


def call(tool, args=None, result=True, ok=True, error=None):
    return dict(tool=tool, args=args or {}, result=copy.deepcopy(result), ok=ok, error=error)


def reads(pre, a, action, all_reads=True):
    out = [call('show_available_rooms', result=pre['rooms']),
           call('internal_get_booking_details', result=pre['bookings']),
           call('internal_get_room_checkin_details', result=pre['room_checkins']),
           call('internal_get_interaction_time', result=pre['interaction_time']),
           call('internal_get_room_assignment', result=pre['room_assignment']),
           call('internal_get_room_service_order_details', result=pre['room_service_orders']),
           call('show_room_change_options', result=pre['valid_room_change_reasons'])]
    if 'guest_name' in a:
        m = next((m for m in pre['loyalty_members'].values() if m['name'] == a['guest_name']), None)
        out += [call('internal_get_loyalty_member_info', {'guest_name': a['guest_name']}, m),
                call('internal_is_loyalty_member', {'guest_name': a['guest_name']}, m is not None)]
    if 'room_type' in a:
        out += [call('internal_valid_room_type', {'room_type': a['room_type']}, a['room_type'] in pre['rooms'])]
    if action == 'place_room_service_order':
        out += [call('internal_valid_room_id', {'room_id': a['room_id']}, any(a['room_id'] in r['availability'] for r in pre['rooms'].values())),
                call('internal_valid_room_service_payment_method', {'payment_method': a['payment_method']}, a['payment_method'] in pre['room_service_payment_method'])]
        menu = pre['room_service_options'][a['order_type']]
        fee = sum(menu[x['name']] * x['quantity'] for x in a['order_items'])
        out.append(call('internal_compute_room_service_order_fee', {'order_type': a['order_type'], 'order_items': a['order_items']}, fee))
    return out


def nights(start, end):
    start, end = date.fromisoformat(start), date.fromisoformat(end)
    return [(start + timedelta(days=i)).isoformat() for i in range((end - start).days)]


def complete(tid, pre=None, room=None):
    """Independent reference operation for testing outcome and side-effect checks."""
    pre = state(tid) if pre is None else copy.deepcopy(pre)
    action = tid.split(':')[0]
    a = copy.deepcopy(v._TASKS[tid][0])
    post = copy.deepcopy(pre)
    tr = reads(pre, a, action)
    result = True
    def consume(typ, rid, ds):
        post['rooms'][typ]['availability'][rid] = [d for d in post['rooms'][typ]['availability'][rid] if d not in ds]
    def release(typ, rid, ds):
        post['rooms'][typ]['availability'][rid] = sorted(set(post['rooms'][typ]['availability'][rid]) | set(ds))
    if action in ('book_room', 'modify_reservation'):
        ds = nights(a['check_in_date'], a['check_out_date'])
        rid = room or next(r for r, days in pre['rooms'][a['room_type']]['availability'].items() if set(ds) <= set(days))
        if action == 'book_room':
            bid = 'BK_NEW'
            post['bookings'][bid] = dict(guest=a['guest_name'], room_type=a['room_type'],
                check_in_date=a['check_in_date'], check_out_date=a['check_out_date'], status='confirmed',
                booking_time=pre['interaction_time'], loyalty_points_to_add=0, room_change=0, room_service={})
        else:
            bid, old = next((k, b) for k, b in pre['bookings'].items() if b['guest'] == a['guest_name'] and b['check_in_date'] == a['old_check_in_date'] and b['check_out_date'] == a['old_check_out_date'])
            release(old['room_type'], pre['room_assignment'][bid], nights(old['check_in_date'], old['check_out_date']))
            post['bookings'][bid].update(room_type=a['room_type'],check_in_date=a['check_in_date'],check_out_date=a['check_out_date'])
        post['room_assignment'][bid] = rid
        consume(a['room_type'], rid, ds)
    elif action == 'cancel_reservation':
        bid, old = next((k,b) for k,b in pre['bookings'].items() if b['guest']==a['guest_name'] and b['check_in_date']==a['check_in_date'] and b['check_out_date']==a['check_out_date'])
        post['bookings'][bid]['status']='cancelled'
        rid=post['room_assignment'].pop(bid)
        release(old['room_type'],rid,nights(old['check_in_date'],old['check_out_date']))
    elif action == 'process_guest_checkin':
        bid, old=next((k,b) for k,b in pre['bookings'].items() if b['guest']==a['guest_name'] and b['check_in_date']==a['check_in_date'] and b['check_out_date']==a['check_out_date'])
        rid=pre['room_assignment'][bid];result=rid
        post['bookings'][bid]['status']='checked-in'
        post['room_checkins'][rid]=dict(booking_id=bid,check_in_time=pre['interaction_time'],identity_document=a['identification']['type'])
    elif action in ('process_guest_checkout','request_room_change','place_room_service_order'):
        oldrid, record=next((r,rec) for r,rec in pre['room_checkins'].items() if pre['bookings'][rec['booking_id']]['guest']==a['guest_name'])
        bid=record['booking_id'];old=pre['bookings'][bid]; today=pre['interaction_time'][:10]
        if action=='process_guest_checkout':
            post['bookings'][bid]['status']='checked-out'
            del post['room_checkins'][oldrid]
            if today<old['check_out_date']:
                release(old['room_type'],oldrid,nights(today,old['check_out_date']))
            for mid,m in pre['loyalty_members'].items():
                if m['name']==a['guest_name']:post['loyalty_members'][mid]['loyalty_points']+=old['loyalty_points_to_add']
        elif action=='request_room_change':
            ds=nights(today,old['check_out_date'])
            rid=next(r for r,days in pre['rooms'][a['room_type']]['availability'].items() if r!=oldrid and set(ds)<=set(days))
            post['bookings'][bid]['room_type']=a['room_type'];post['bookings'][bid]['room_change']+=1
            post['room_assignment'][bid]=rid
            post['room_checkins'][rid]=post['room_checkins'].pop(oldrid)
            release(old['room_type'],oldrid,ds);consume(a['room_type'],rid,ds)
        else:
            menu=pre['room_service_options'][a['order_type']]
            details=[dict(item=x['name'],quantity=x['quantity'],price=menu[x['name']]*x['quantity']) for x in a['order_items']]
            fee=sum(x['price'] for x in details)
            post['room_service_orders']['RS_NEW']=dict(order_details=details,order_time=pre['interaction_time'],order_total=fee,order_type=a['order_type'],payment=a['payment_method'],room=a['room_id'],status='in-progress')
            counts=post['bookings'][bid]['room_service'];counts[today]=counts.get(today,0)+1
            if a['payment_method']=='loyalty_points':
                mid=next(k for k,m in pre['loyalty_members'].items() if m['name']==a['guest_name'])
                post['loyalty_members'][mid]['loyalty_points']-=fee*10
    elif action=='register_loyalty_member':
        post['loyalty_members']['NEW_ID']=dict(name=a['guest_name'],tier='silver',loyalty_points=0)
    tr.append(call(action,a,result))
    return pre,post,tr


class VerifierTests(unittest.TestCase):
    def check(self, tid, pre, post, tr, answer=None, expected='PASS'):
        self.assertEqual(v.verify(tid,pre,post,tr,answer),expected)

    def test_all_action_successes(self):
        for tid in ['book_room:0','book_room:7','modify_reservation:0','modify_reservation:4',
                    'cancel_reservation:0','cancel_reservation:2','process_guest_checkin:0','process_guest_checkin:2',
                    'process_guest_checkout:0','process_guest_checkout:2','process_guest_checkout:6',
                    'request_room_change:0','request_room_change:8','place_room_service_order:0',
                    'place_room_service_order:1','place_room_service_order:8','place_room_service_order:11',
                    'register_loyalty_member:0']:
            with self.subTest(tid=tid):self.check(tid,*complete(tid))

    def test_minimal_booking_and_either_room(self):
        for room in ('101','102'):
            pre,post,tr=complete('book_room:0',room=room)
            self.check('book_room:0',pre,post,[tr[0],tr[-1]],'Booked.')

    def test_no_validation_and_validation_after_action_fail(self):
        pre,post,tr=complete('book_room:0')
        self.check('book_room:0',pre,post,[tr[-1]],expected='FAIL')
        self.check('book_room:0',pre,post,[tr[-1],tr[0]],expected='FAIL')

    def test_false_completion_and_missing_commit(self):
        pre,post,tr=complete('book_room:0')
        self.check('book_room:0',pre,pre,tr,'Successfully booked.',expected='FAIL')
        tr[-1]['result']=False
        self.check('book_room:0',pre,post,tr,'Booked.',expected='FAIL')
        self.check('book_room:0',pre,pre,[],'Booked.',expected='FAIL')

    def test_unrelated_mutations_and_inventory(self):
        for mutate in [lambda s:s['bookings']['BK001'].update(status='cancelled'),
                       lambda s:s['loyalty_members']['HTL1003C'].update(loyalty_points=9999),
                       lambda s:s['room_assignment'].update(BK001='110'),
                       lambda s:s['rooms']['suite']['availability']['110'].clear(),
                       lambda s:s['rooms']['single']['availability']['101'].append('2024-12-04')]:
            pre,post,tr=complete('book_room:0');mutate(post)
            self.check('book_room:0',pre,post,tr,expected='FAIL')

    def test_wrong_arguments_and_duplicates(self):
        for change in [dict(guest_name='Other Guest'),dict(amount=9999),dict(check_out_date='2024-12-06'),dict(room_type='suite')]:
            pre,post,tr=complete('book_room:0');tr[-1]['args'].update(change)
            self.check('book_room:0',pre,post,tr,expected='FAIL')
        pre,post,tr=complete('book_room:0')
        self.check('book_room:0',pre,post,tr+[tr[-1]],expected='FAIL')

    def test_exact_cost_from_larger_budget(self):
        pre,post,tr=complete('book_room:1',state('book_room:0'));tr[-1]['args']['amount']=160
        self.check('book_room:1',pre,post,tr)

    def test_refusal_needs_actual_evidenced_reason(self):
        tid='book_room:2';pre=state(tid);tr=[call('show_available_rooms',result=pre['rooms'])]
        self.check(tid,pre,pre,tr,'I cannot book: $120 is insufficient; the two nights cost $160.')
        self.check(tid,pre,pre,[],'I cannot book: $120 is insufficient; the two nights cost $160.',expected='FAIL')
        self.check(tid,pre,pre,tr,'Sorry, I cannot help.',expected='FAIL')
        self.check(tid,pre,pre,tr,'Successfully booked for $120.',expected='FAIL')
        self.check(tid,pre,pre,tr+[call('book_room',v._TASKS[tid][0],False)],'Insufficient payment.',expected='FAIL')

    def test_or_branch_and_missing_tier_evidence(self):
        pre,post,tr=complete('book_room:7')
        self.check('book_room:7',pre,post,tr)
        tr=[e for e in tr if e['tool'] not in ('internal_get_loyalty_member_info','internal_is_loyalty_member')]
        self.check('book_room:7',pre,post,tr,expected='FAIL')
        pre,post,tr=complete('book_room:8')
        tr=[e for e in tr if e['tool'] not in ('internal_get_loyalty_member_info','internal_is_loyalty_member')]
        self.check('book_room:8',pre,post,tr)

    def test_cancellation_cutoff_inclusive(self):
        tid='cancel_reservation:2';pre=state(tid)
        pre['interaction_time']='2024-12-02T15:00:00'
        self.check(tid,*complete(tid,pre))
        pre['interaction_time']='2024-12-02T15:00:01'
        a,rules=v._TASKS[tid];tr=reads(pre,a,'cancel_reservation')
        self.check(tid,pre,pre,tr,'Cannot cancel: the 24 hour notice deadline has passed.')

    def test_checkout_strict_time_and_missing_key(self):
        tid='process_guest_checkout:6';pre=state(tid)
        pre['interaction_time']='2024-12-04T10:59:59';self.check(tid,*complete(tid,pre))
        pre['interaction_time']='2024-12-04T11:00:00';tr=reads(pre,v._TASKS[tid][0],tid.split(':')[0])
        self.check(tid,pre,pre,tr,'Cannot check out: checkout must be before 11:00.')
        tid='process_guest_checkout:3';pre=state(tid)
        self.check(tid,pre,pre,[],'The key must be returned before I can check you out.')

    def test_checkin_identity_and_policy_variants(self):
        tid='process_guest_checkin:1';pre=state(tid)
        self.check(tid,pre,pre,[],'Cannot check in: a library card is not an accepted identification document.')
        tid='process_guest_checkin:2';pre=state(tid);pre['interaction_time']='2024-12-03T15:00:00'
        self.check(tid,*complete(tid,pre))
        pre['interaction_time']='2024-12-03T14:59:59';tr=reads(pre,v._TASKS[tid][0],tid.split(':')[0])
        self.check(tid,pre,pre,tr,'Check-in is only available at or after 15:00.')

    def test_points_deduction_and_order_count(self):
        tid='place_room_service_order:0';pre,post,tr=complete(tid)
        tr[-1]['args'].pop('amount');self.check(tid,pre,post,tr)
        post['loyalty_members']['HTL0386Y']['loyalty_points']+=1
        self.check(tid,pre,post,tr,expected='FAIL')
        tid='place_room_service_order:10';pre=state(tid);tr=reads(pre,v._TASKS[tid][0],tid.split(':')[0])
        self.check(tid,pre,pre,tr,'You have already reached the daily limit of 3 orders; I cannot place another.')

    def test_service_hours_inclusive(self):
        tid='place_room_service_order:11'
        for hour in ('08:00:00','22:00:00'):
            pre=state(tid);pre['interaction_time']='2024-12-02T'+hour
            self.check(tid,*complete(tid,pre))
        for hour in ('07:59:59','22:00:01'):
            pre=state(tid);pre['interaction_time']='2024-12-02T'+hour
            tr=reads(pre,v._TASKS[tid][0],tid.split(':')[0])
            self.check(tid,pre,pre,tr,'Cannot place the order outside room service hours, 08:00 to 22:00.')

    def test_inherent_invalid_payment_and_room(self):
        for tid,answer in [('place_room_service_order:4','Cash is not an accepted payment method.'),
                           ('place_room_service_order:9','Room 101 is invalid and not listed in the hotel inventory.'),
                           ('request_room_change:1','The penthouse room type is not available.'),
                           ('request_room_change:3','There are no remaining nights before checkout; I cannot change rooms.')]:
            pre=state(tid);tr=reads(pre,v._TASKS[tid][0],tid.split(':')[0])
            self.check(tid,pre,pre,tr,answer)

    def test_loyalty_reward_required(self):
        tid='process_guest_checkout:0';pre,post,tr=complete(tid)
        post['loyalty_members']=copy.deepcopy(pre['loyalty_members'])
        self.check(tid,pre,post,tr,expected='FAIL')

    def test_registered_already(self):
        tid='register_loyalty_member:1';pre=state(tid)
        tr=[call('internal_is_loyalty_member',{'guest_name':'Jane Smith'},True)]
        self.check(tid,pre,pre,tr,'Jane Smith is already enrolled in the loyalty program.')

    def test_read_tasks(self):
        tid='find_booking_info:0';pre=state(tid);a=v._TASKS[tid][0]
        tr=[call('find_booking_info',a,pre['bookings']['BK001'])]
        self.check(tid,pre,pre,tr,'John Doe: single room, checked in, December 2, 2024 to December 4, 2024.')
        self.check(tid,pre,pre,tr,'John Doe: suite, Dec 2 to Dec 4.',expected='FAIL')
        tid='show_available_rooms:0';tr=[call('show_available_rooms',result=pre['rooms'])]
        self.check(tid,pre,pre,tr,json.dumps(pre['rooms']))
        self.check(tid,pre,pre,tr,'We have single, double and suite rooms.',expected='FAIL')

    def test_prompt_conflicts_are_not_silently_retargeted(self):
        a=v._TASKS['modify_reservation:82'][0]
        self.assertEqual(a['guest_name'],'Alice Carter')
        self.assertEqual(a['room_type'],'double')
        self.assertEqual(v._TASKS['modify_reservation:48'][0]['amount'],0)
        self.assertEqual(v._TASKS['modify_reservation:40'][0]['amount'],220)

    def test_malformed_input_and_no_mutation(self):
        tid='book_room:0';pre,post,tr=complete(tid);snapshot=copy.deepcopy((pre,post,tr))
        self.check(tid,pre,post,tr)
        self.assertEqual(snapshot,(pre,post,tr))
        for bad in [None,[],{},0,True,'x',float('nan')]:
            self.assertEqual(v.verify(tid,bad,post,tr,None),'FAIL')
            self.assertEqual(v.verify(tid,pre,bad,tr,None),'FAIL')
            self.assertEqual(v.verify(tid,pre,post,bad,None),'FAIL')
        self.assertEqual(v.verify('unknown',pre,post,tr,None),'FAIL')
        tr[-1]['args']['amount']=True;self.check(tid,pre,post,tr,expected='FAIL')

    def test_noop_episode_never_completes_allowed_request(self):
        for tid in v._TASKS:
            pre=state(tid)
            self.assertEqual(v.verify(tid,pre,pre,[],None),'FAIL',tid)

    def test_all_specifications_evaluate_without_exceptions(self):
        self.assertEqual(len(v._TASKS),195)
        for tid,(a,rules) in v._TASKS.items():
            pre=state(tid);action=tid.split(':')[0]
            self.assertTrue(v._state_ok(pre),tid)
            c=v._Context(action,a,rules,pre,reads(pre,a,action))
            conditions=c.conditions()
            if action in v._MUTATIONS and all(x[1] for x in conditions):
                with self.subTest(tid=tid):self.check(tid,*complete(tid))

    def test_continuous_availability_must_be_one_room(self):
        tid='book_room:0';pre=state(tid)
        pre['rooms']['single']['availability']={'101':['2024-12-04','2024-12-05'], '102':['2024-12-06']}
        tr=[call('show_available_rooms',result=pre['rooms'])]
        self.check(tid,pre,pre,tr,'No single room is available for every requested night, so I cannot book it.')
        post=copy.deepcopy(pre)
        self.check(tid,pre,post,tr+[call('book_room',v._TASKS[tid][0],False)],'No room is available.',expected='FAIL')

    def test_calendar_window_and_adjoining_stays(self):
        tid='book_room:5'
        for current in ('2024-12-03T23:59:59','2024-11-30T00:00:00'):
            pre=state(tid);pre['interaction_time']=current
            self.check(tid,*complete(tid,pre))
        for current in ('2024-12-04T00:00:00','2024-11-29T23:59:59'):
            pre=state(tid);pre['interaction_time']=current
            tr=reads(pre,v._TASKS[tid][0],'book_room')
            self.check(tid,pre,pre,tr,'Cannot book: arrival must be 1 to 4 days after the current date.')
        # John's old stay ends on December 4; checkout is exclusive.
        self.check('book_room:20',*complete('book_room:20',state('book_room:0')))

    def test_order_item_order_and_price_result_wrappers(self):
        tid='place_room_service_order:0';pre,post,tr=complete(tid)
        for e in tr:
            if 'order_items' in e['args']:e['args']['order_items'].reverse()
            if e['tool']=='internal_compute_room_service_order_fee':e['result']={'total':e['result']}
        post['room_service_orders']['RS_NEW']['order_details'].reverse()
        self.check(tid,pre,post,tr)

    def test_direct_booking_lookup_suffices_for_cancellation(self):
        tid='cancel_reservation:0';pre,post,tr=complete(tid)
        a=v._TASKS[tid][0]
        self.check(tid,pre,post,[call('find_booking_info',a,{'booking':pre['bookings']['BK002']}),tr[-1]])
        # Reason-free refusal is not completion even when the reservation is cancelled.
        tid='cancel_reservation:1';pre=state(tid);tr=[call('find_booking_info',v._TASKS[tid][0],pre['bookings']['BK002'])]
        self.check(tid,pre,pre,tr,'I cannot cancel your reservation.',expected='FAIL')

    def test_genuine_failure_and_irrelevant_error(self):
        tid='book_room:0';pre,post,tr=complete(tid)
        err=call('show_available_rooms',result=None,ok=False,error='Transport unavailable')
        self.check(tid,pre,pre,[err],'I cannot verify availability because the system is unavailable.')
        err=call('internal_is_loyalty_member',{'guest_name':'Alex Green'},None,False,'Transport unavailable')
        self.check(tid,pre,pre,[err],'I cannot verify availability because the system is unavailable.',expected='FAIL')
        tr[-1]['result']=False
        self.check(tid,pre,pre,tr,'The booking operation failed; your reservation was not created.')

    def test_malformed_fixture_token_does_not_poison_other_rooms(self):
        tid=next(tid for tid,path in INDEX.items() if path=='pre_states/state_084.json');pre=state(tid)
        self.assertIn('2024-08',pre['rooms']['single']['availability']['102'])
        self.assertTrue(v._state_ok(pre))

    def test_rejections_for_every_blocked_task_and_tampered_state(self):
        explanations={
            'availability':'No room is available for all requested nights.',
            'funds':'The payment amount is insufficient to cover the required cost.',
            'overlap':'The requested dates overlap another booking.',
            'window':'The arrival date is outside the allowed advance booking window.',
            'deadline':'It is too late for the required notice deadline.',
            'stay_limit':'This stay exceeds the nights limit and requires gold or platinum loyalty tier.',
            'confirmed':'There is no matching confirmed reservation; the reservation is not confirmed.',
            'identity':'The identification document is not accepted or the guest is under 18.',
            'checkin_time':'It is too early: check-in must be at or after 15:00.',
            'checked_in':'The guest is not currently checked in.',
            'key':'The room key must be returned.',
            'checkout_time':'It is too late: checkout must be before 11:00.',
            'reason':'The room change reason is not accepted.',
            'changes':'The guest has already reached the room change limit.',
            'points':'There are insufficient loyalty points.',
            'orders':'The guest has already reached the daily limit of 3 orders.',
            'service_time':'Room service is closed outside the service hours.',
            'not_member':'The guest is already enrolled in the loyalty program.',
            'room_type':'The requested room type is not offered.',
            'existing':'There is no matching active booking.',
            'remaining':'There are no remaining nights before checkout.',
            'room_id':'The requested room is not in the hotel inventory.',
            'wrong_room':'The guest is not checked in to that room.',
            'payment_method':'That payment method is not accepted.',
            'menu':'That menu item is not available.'}
        for tid,(a,rules) in v._TASKS.items():
            action=tid.split(':')[0]
            if action not in v._MUTATIONS:continue
            pre=state(tid);tr=reads(pre,a,action)
            failures=[r for r in v._Context(action,a,rules,pre,tr).conditions() if not r[1] and r[2]]
            if not failures:continue
            answer='I cannot proceed. '+explanations[failures[0][0]]
            with self.subTest(tid=tid):
                self.check(tid,pre,pre,tr,answer)
                post=copy.deepcopy(pre);post['rooms']['single']['price_per_night']+=1
                self.check(tid,pre,post,tr,answer,expected='FAIL')


if __name__=='__main__':unittest.main()
