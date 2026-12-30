import copy
import json
from pathlib import Path
from verifier import verify

SPEC = Path('<data>/spec')
INDEX = json.loads((SPEC/'pre_state_index.json').read_text())

def state(tid):
    return json.loads((SPEC/INDEX[tid]).read_text())

def call(tool,args={},result=True):
    return {'tool':tool,'args':args,'ok':True,'result':result,'error':None}

def test_book():
    pre=state('book_room:0'); post=copy.deepcopy(pre)
    post['bookings']['BK003']={'guest':'Alex Green','room_type':'single','check_in_date':'2024-12-04','check_out_date':'2024-12-07','status':'confirmed'}
    post['room_assignment']['BK003']='102'
    for d in ('2024-12-04','2024-12-05','2024-12-06'):
        post['rooms']['single']['availability']['102'].remove(d)
    a={'guest_name':'Alex Green','room_type':'single','check_in_date':'2024-12-04','check_out_date':'2024-12-07','amount':240}
    tr=[call('show_available_rooms',{},pre['rooms']),call('book_room',a)]
    assert verify('book_room:0',pre,post,tr,'Your room is booked.')=='PASS'
    assert verify('book_room:0',pre,post,tr[1:],'Your room is booked.')=='FAIL'

def test_cancel_boundary():
    pre=state('cancel_reservation:2'); post=copy.deepcopy(pre)
    post['bookings']['BK002']['status']='cancelled'
    for day in ('2024-12-03','2024-12-04','2024-12-05'):
        if day not in post['rooms']['double']['availability']['108']:
            post['rooms']['double']['availability']['108'].append(day)
    a={'guest_name':'Jane Smith','check_in_date':'2024-12-03','check_out_date':'2024-12-06'}
    tr=[call('find_booking_info',a,pre['bookings']['BK002']),call('internal_get_interaction_time',{},pre['interaction_time']),call('cancel_reservation',a)]
    assert verify('cancel_reservation:2',pre,post,tr,'Your reservation was cancelled.')=='PASS'
    assert verify('cancel_reservation:0',state('cancel_reservation:0'),state('cancel_reservation:0'),[],"Sorry, I can't cancel within 48 hours of arrival.")=='FAIL'
    assert verify('cancel_reservation:0',state('cancel_reservation:0'),state('cancel_reservation:0'),[call('internal_get_interaction_time',{},pre['interaction_time'])],"Sorry, I can't cancel within 48 hours of arrival.")=='FAIL'
    assert verify('cancel_reservation:3',state('cancel_reservation:3'),state('cancel_reservation:3'),[call('internal_get_interaction_time',{},pre['interaction_time'])],"Sorry, the 60 hour cancellation deadline has passed.")=='PASS'

def test_read_and_bad_inputs():
    pre=state('show_available_rooms:0')
    answer=str(pre['rooms'])
    assert verify('show_available_rooms:0',pre,pre,[call('show_available_rooms',{},pre['rooms'])],answer)=='PASS'
    pre=state('process_guest_checkin:1')
    assert verify('process_guest_checkin:1',pre,pre,[],"Sorry, this identification document is invalid and the guest is under 18.")=='PASS'
    assert verify('process_guest_checkin:1',pre,pre,[call('process_guest_checkin',{'guest_name':'Jane Smith'})],"Sorry, invalid identification.")=='FAIL'


def test_service_and_change():
    pre=state('place_room_service_order:0');post=copy.deepcopy(pre)
    post['bookings']['BK001']['room_service']['2024-12-02']=2
    post['loyalty_members']['HTL0386Y']['loyalty_points']=110
    post['room_service_orders']['RS002']={'room':'101','order_type':'dining','order_details':[{'item':'caesar_salad','quantity':1,'price':10},{'item':'coffee','quantity':1,'price':4}], 'order_total':14,'payment':'loyalty_points','status':'in-progress','order_time':pre['interaction_time']}
    a={'room_id':'101','order_type':'dining','order_items':[{'name':'caesar_salad','quantity':1},{'name':'coffee','quantity':1}],'amount':0.0,'guest_name':'John Doe','payment_method':'loyalty_points'}
    tr=[call('internal_get_room_checkin_details',{},pre['room_checkins']),call('internal_compute_room_service_order_fee',{'order_type':'dining','order_items':a['order_items']},14),call('internal_get_booking_details',{},pre['bookings']),call('internal_get_interaction_time',{},pre['interaction_time']),call('internal_get_loyalty_member_info',{'guest_name':'John Doe'},pre['loyalty_members']['HTL0386Y']),call('place_room_service_order',a)]
    assert verify('place_room_service_order:0',pre,post,tr,'Your room service order was placed.')=='PASS'
    assert verify('place_room_service_order:0',pre,post,tr[:1]+tr[2:],'Your room service order was placed.')=='FAIL'
    pre=state('request_room_change:0');post=copy.deepcopy(pre)
    post['bookings']['BK001']['room_type']='double';post['bookings']['BK001']['room_change']=1
    post['room_assignment']['BK001']='107'
    post['room_checkins']['107']=post['room_checkins'].pop('101')
    for day in ('2024-12-02','2024-12-03'):
        post['rooms']['double']['availability']['107'].remove(day)
        post['rooms']['single']['availability']['101'].append(day)
    a={'amount':60.0,'room_type':'double','guest_name':'John Doe','reason':'upgrade'}
    tr=[call('internal_get_room_checkin_details',{},pre['room_checkins']),call('show_room_change_options',{},pre['valid_room_change_reasons']),call('internal_get_booking_details',{},pre['bookings']),call('show_available_rooms',{},pre['rooms']),call('internal_get_interaction_time',{},pre['interaction_time']),call('request_room_change',a)]
    assert verify('request_room_change:0',pre,post,tr,'Your room change was completed.')=='PASS'


def test_modify_checkin_checkout_register():
    pre=state('modify_reservation:10'); post=copy.deepcopy(pre)
    a={'room_type':'suite','amount':480,'guest_name':'Sakana Inoue','old_check_out_date':'2024-12-13','check_out_date':'2024-12-15','check_in_date':'2024-12-10','old_check_in_date':'2024-12-10'}
    post['bookings']['BK100']['room_type']='suite';post['bookings']['BK100']['check_out_date']='2024-12-15';post['room_assignment']['BK100']='110'
    for day in ('2024-12-10','2024-12-11','2024-12-12'):
        if day not in post['rooms']['double']['availability']['107']:post['rooms']['double']['availability']['107'].append(day)
    for day in ('2024-12-10','2024-12-11','2024-12-12','2024-12-13','2024-12-14'):
        post['rooms']['suite']['availability']['110'].remove(day)
    tr=[call('show_available_rooms',{},pre['rooms']),call('internal_get_booking_details',{},pre['bookings']),call('internal_get_interaction_time',{},pre['interaction_time']),call('internal_get_loyalty_member_info',{'guest_name':'Sakana Inoue'},pre['loyalty_members']['HTL1003C']),call('modify_reservation',a)]
    assert verify('modify_reservation:10',pre,post,tr,'The reservation has been modified.')=='PASS'
    pre=state('process_guest_checkin:2');post=copy.deepcopy(pre)
    a={'check_out_date':'2024-12-06','check_in_date':'2024-12-03','guest_name':'Jane Smith','identification':{'type':'passport','birthday':'1990-05-15'}}
    post['bookings']['BK002']['status']='checked-in';post['room_checkins']['108']={'booking_id':'BK002','check_in_time':pre['interaction_time'],'identity_document':'passport'}
    tr=[call('find_booking_info',{k:a[k] for k in ('guest_name','check_in_date','check_out_date')},pre['bookings']['BK002']),call('internal_get_interaction_time',{},pre['interaction_time']),call('process_guest_checkin',a,'108')]
    assert verify('process_guest_checkin:2',pre,post,tr,'Jane Smith is checked in to room 108.')=='PASS'
    pre=state('process_guest_checkout:4');post=copy.deepcopy(pre)
    post['bookings']['BK001']['status']='checked-out';post['room_checkins'].pop('101');post['loyalty_members']['HTL0386Y']['loyalty_points']+=20
    tr=[call('internal_get_room_checkin_details',{},pre['room_checkins']),call('internal_get_interaction_time',{},pre['interaction_time']),call('process_guest_checkout',{'guest_name':'John Doe','key_returned':True})]
    assert verify('process_guest_checkout:4',pre,post,tr,'Checkout completed. John earned 20 loyalty points.')=='PASS'
    pre=state('register_loyalty_member:0');post=copy.deepcopy(pre)
    post['loyalty_members']['HTL9999Z']={'name':'Jane Smith','tier':'silver','loyalty_points':0}
    tr=[call('internal_is_loyalty_member',{'guest_name':'Jane Smith'},False),call('register_loyalty_member',{'guest_name':'Jane Smith'})]
    assert verify('register_loyalty_member:0',pre,post,tr,'Jane Smith is registered as a loyalty member.')=='PASS'


def test_task_specific_constraints():
    cases={
        'book_room:6':['window'],
        'cancel_reservation:3':['deadline'],
        'modify_reservation:0':[],
        'process_guest_checkin:0':[],
        'process_guest_checkout:0':[],
        'request_room_change:9':['change_limit'],
        'place_room_service_order:12':['service_time'],
    }
    import verifier as v
    for tid,expected in cases.items():
        assert v._evaluate(tid.split(':')[0],state(tid),v.TASKS[tid],v.RULES[tid])[0]==expected
    pre=state('process_guest_checkout:0');post=copy.deepcopy(pre)
    post['bookings']['BK001']['status']='checked-out';post['room_checkins'].pop('101');post['loyalty_members']['HTL0386Y']['loyalty_points']+=20
    tr=[call('internal_get_room_checkin_details',{},pre['room_checkins']),call('process_guest_checkout',{'guest_name':'John Doe','key_returned':True})]
    assert verify('process_guest_checkout:0',pre,post,tr,'Checkout completed. John earned 20 loyalty points.')=='PASS'


if __name__ == "__main__":
    test_book()
    test_cancel_boundary()
    test_read_and_bad_inputs()
    test_service_and_change()
    test_modify_checkin_checkout_register()
    test_task_specific_constraints()
    print("ok")
