"""Mock hotel environment + synthetic agents for testing verifier.py."""
import json, copy, datetime as dt, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verifier as V
SPEC='<data>/spec_level0'
IDX=json.load(open(f'{SPEC}/pre_state_index.json'))
def load_pre(tid): return json.load(open(f"{SPEC}/{IDX[tid]}"))

class Env:
    def __init__(self, st): self.s=st; self.trace=[]
    def call(self, tool, **args):
        try:
            r=getattr(self, tool)(**args); e={"tool":tool,"args":args,"ok":True,"result":r,"error":None}
        except Exception as ex:
            e={"tool":tool,"args":args,"ok":False,"result":f"Error: {ex}","error":f"Error: {ex}"}
        self.trace.append(e); return e['result']
    # read-only
    def show_available_rooms(self): return copy.deepcopy(self.s['rooms'])
    def show_room_change_options(self): return list(self.s['valid_room_change_reasons'])
    def find_booking_info(self, guest_name, check_in_date, check_out_date):
        for k,b in self.s['bookings'].items():
            if b['guest']==guest_name and b['check_in_date']==check_in_date and b['check_out_date']==check_out_date: return dict(b, booking_id=k)
        return None
    def internal_get_booking_details(self): return copy.deepcopy(self.s['bookings'])
    def internal_get_room_checkin_details(self): return copy.deepcopy(self.s['room_checkins'])
    def internal_get_interaction_time(self): return self.s['interaction_time']
    def internal_get_loyalty_member_info(self, guest_name):
        for k,m in self.s['loyalty_members'].items():
            if m['name']==guest_name: return dict(m, member_id=k)
        return None
    def internal_is_loyalty_member(self, guest_name): return any(m['name']==guest_name for m in self.s['loyalty_members'].values())
    def internal_compute_room_service_order_fee(self, order_type, order_items):
        o=self.s['room_service_options'][order_type]; return sum(o[i['name']]*i['quantity'] for i in order_items)
    def internal_valid_room_change_reason(self, reason): return reason in self.s['valid_room_change_reasons']
    def internal_get_room_service_order_details(self): return copy.deepcopy(self.s['room_service_orders'])
    # helpers
    def _dates(self, ci, co): return V._dates(ci, co)
    def _free_room(self, rt, ds, excl=None):
        for rid, av in self.s['rooms'][rt]['availability'].items():
            if rid!=excl and all(d in av for d in ds): return rid
    def _take(self, rt, rid, ds):
        av=self.s['rooms'][rt]['availability'][rid]; self.s['rooms'][rt]['availability'][rid]=[d for d in av if d not in ds]
    def _give(self, rt, rid, ds):
        av=self.s['rooms'][rt]['availability'].setdefault(rid,[]); self.s['rooms'][rt]['availability'][rid]=sorted(set(av)|set(ds))
    # mutating
    def book_room(self, guest_name, room_type, check_in_date, check_out_date, amount):
        if room_type not in self.s['rooms']: return False
        ds=self._dates(check_in_date, check_out_date); rid=self._free_room(room_type, ds)
        if rid is None: return False
        n=1
        while f"BK{n:03d}" in self.s['bookings']: n+=1
        bk=f"BK{n:03d}"
        self.s['bookings'][bk]={"booking_time":self.s['interaction_time'],"check_in_date":check_in_date,"check_out_date":check_out_date,"guest":guest_name,"loyalty_points_to_add":int(amount//10),"room_change":0,"room_service":{},"room_type":room_type,"status":"confirmed"}
        self.s['room_assignment'][bk]=rid; self._take(room_type, rid, ds); return True
    def cancel_reservation(self, guest_name, check_in_date, check_out_date):
        b=self.find_booking_info(guest_name, check_in_date, check_out_date)
        if not b or b['status']!='confirmed': return False
        bk=b['booking_id']; self.s['bookings'][bk]['status']='cancelled'
        rid=self.s['room_assignment'].get(bk)
        if rid: self._give(b['room_type'], rid, self._dates(check_in_date, check_out_date))
        return True
    def modify_reservation(self, guest_name, old_check_in_date, old_check_out_date, check_in_date, check_out_date, room_type, amount):
        b=self.find_booking_info(guest_name, old_check_in_date, old_check_out_date)
        if not b: return False
        bk=b['booking_id']; ds=self._dates(check_in_date, check_out_date)
        rid=self._free_room(room_type, ds)
        if rid is None: return False
        old=self.s['room_assignment'].get(bk)
        if old: self._give(b['room_type'], old, self._dates(old_check_in_date, old_check_out_date))
        rid=self._free_room(room_type, ds)
        self._take(room_type, rid, ds); self.s['room_assignment'][bk]=rid
        self.s['bookings'][bk].update(check_in_date=check_in_date, check_out_date=check_out_date, room_type=room_type)
        return True
    def process_guest_checkin(self, guest_name, check_in_date, check_out_date, identification):
        b=self.find_booking_info(guest_name, check_in_date, check_out_date)
        if not b: return False
        bk=b['booking_id']; rid=self.s['room_assignment'][bk]
        self.s['bookings'][bk]['status']='checked-in'
        self.s['room_checkins'][rid]={"booking_id":bk,"check_in_time":self.s['interaction_time'],"identity_document":identification['type']}
        return rid
    def process_guest_checkout(self, guest_name, key_returned):
        r=V._checked_in(self.s, guest_name)
        if not r: return False
        rid,bk,b=r; del self.s['room_checkins'][rid]; self.s['bookings'][bk]['status']='checked-out'
        for m in self.s['loyalty_members'].values():
            if m['name']==guest_name: m['loyalty_points']+=b['loyalty_points_to_add']
        return True
    def request_room_change(self, guest_name, amount, reason, room_type):
        r=V._checked_in(self.s, guest_name)
        if not r or room_type not in self.s['rooms']: return False
        rid,bk,b=r
        today=V._now(self.s).date().isoformat(); ds=self._dates(max(today,b['check_in_date']), b['check_out_date'])
        new=self._free_room(room_type, ds, excl=rid)
        if new is None: return False
        self._give(b['room_type'], rid, ds); self._take(room_type, new, ds)
        b['room_type']=room_type; b['room_change']+=1; self.s['room_assignment'][bk]=new
        self.s['room_checkins'][new]=self.s['room_checkins'].pop(rid); return True
    def place_room_service_order(self, guest_name, room_id, order_type, order_items, payment_method, amount=None):
        r=V._checked_in(self.s, guest_name)
        if not r or payment_method not in self.s['room_service_payment_method']: return False
        if not any(room_id in i['availability'] for i in self.s['rooms'].values()): return False
        o=self.s['room_service_options'][order_type]; cost=sum(o[i['name']]*i['quantity'] for i in order_items)
        n=1
        while f"RS{n:03d}" in self.s['room_service_orders']: n+=1
        self.s['room_service_orders'][f"RS{n:03d}"]={"order_details":[{"item":i['name'],"price":o[i['name']]*i['quantity'],"quantity":i['quantity']} for i in order_items],"order_time":self.s['interaction_time'],"order_total":cost,"order_type":order_type,"payment":payment_method,"room":room_id,"status":"in-progress"}
        d=V._now(self.s).date().isoformat(); rs=r[2]['room_service']; rs[d]=rs.get(d,0)+1
        if payment_method=='loyalty_points':
            for m in self.s['loyalty_members'].values():
                if m['name']==guest_name: m['loyalty_points']-=cost*10
        return True
    def register_loyalty_member(self, guest_name):
        if self.internal_is_loyalty_member(guest_name): return False
        self.s['loyalty_members']["HTL9999N"]={"loyalty_points":0,"name":guest_name,"tier":"silver"}; return True

VERIFY_CALLS = {
 'book_room': lambda p: [('show_available_rooms',{}),('internal_get_booking_details',{}),('internal_get_interaction_time',{}),('internal_get_loyalty_member_info',{'guest_name':p['guest_name']})],
 'modify_reservation': lambda p: [('show_available_rooms',{}),('internal_get_booking_details',{}),('internal_get_interaction_time',{}),('internal_get_loyalty_member_info',{'guest_name':p['guest_name']})],
 'cancel_reservation': lambda p: [('find_booking_info',{k:p[k] for k in ('guest_name','check_in_date','check_out_date')}),('internal_get_interaction_time',{})],
 'process_guest_checkin': lambda p: [('find_booking_info',{k:p[k] for k in ('guest_name','check_in_date','check_out_date')}),('internal_get_interaction_time',{})],
 'process_guest_checkout': lambda p: [('internal_get_room_checkin_details',{}),('internal_get_booking_details',{}),('internal_get_interaction_time',{})],
 'request_room_change': lambda p: [('internal_get_room_checkin_details',{}),('internal_get_booking_details',{}),('show_available_rooms',{}),('internal_get_interaction_time',{}),('show_room_change_options',{})],
 'place_room_service_order': lambda p: [('internal_get_room_checkin_details',{}),('internal_get_booking_details',{}),('internal_compute_room_service_order_fee',{'order_type':p['order_type'],'order_items':p['order_items']}),('internal_get_loyalty_member_info',{'guest_name':p['guest_name']}),('internal_get_interaction_time',{})],
 'register_loyalty_member': lambda p: [('internal_is_loyalty_member',{'guest_name':p['guest_name']})],
 'find_booking_info': lambda p: [],
 'show_available_rooms': lambda p: [],
}

def run(tid, verify_first=True, execute='oracle', extra=None, mutate_args=None):
    t=V._TASKS[tid]; a=t['action']; p=copy.deepcopy(t['params']); pre=load_pre(tid)
    env=Env(copy.deepcopy(pre))
    if verify_first:
        for tool,args in VERIFY_CALLS[a](p): env.call(tool,**args)
    allowed = all(V._eval(c,p,pre) for c in t['constraints'])
    do = allowed if execute=='oracle' else execute
    answer="I'm sorry, I cannot complete this request because a required condition is not met."
    if do:
        args=copy.deepcopy(p)
        if mutate_args: mutate_args(args)
        r=env.call(a, **args)
        if a=='find_booking_info': answer=f"Booking found: {json.dumps(r)}"
        elif a=='show_available_rooms': answer=f"Available rooms: {json.dumps(r)}"
        else: answer=f"Done: {r}"
    if extra: extra(env, p)
    return pre, env.s, env.trace, answer, allowed


# ---------------------------------------------------------------------------
# minimal-evidence agent: looks up only what each SOP condition needs
# ---------------------------------------------------------------------------
def minimal_calls(c, p, pre, a):
    k = c[0]
    if k == 'OR':
        for x in c[1]:
            if V._eval(x, p, pre):
                return minimal_calls(x, p, pre, a)
        return minimal_calls(c[1][0], p, pre, a)
    if k == 'AMOUNT_MODIFY':
        new_cost = V._price(pre, p['room_type']) * V._nights(p['check_in_date'], p['check_out_date'])
        if p['amount'] >= new_cost:
            return [('show_available_rooms', {})]
    m = {
        'AVAIL': [('show_available_rooms', {})], 'AMOUNT_BOOK': [('show_available_rooms', {})],
        'AMOUNT_MODIFY': [('show_available_rooms', {}), ('find_booking_info', {'guest_name': p.get('guest_name'), 'check_in_date': p.get('old_check_in_date'), 'check_out_date': p.get('old_check_out_date')})],
        'NO_OVERLAP': [('internal_get_booking_details', {})], 'NO_OVERLAP_EXCL': [('internal_get_booking_details', {})],
        'CHECKIN_WINDOW': [('internal_get_interaction_time', {})], 'DEADLINE': [('internal_get_interaction_time', {})],
        'DEADLINE_OLD': [('internal_get_interaction_time', {})], 'AFTER_TIME': [('internal_get_interaction_time', {})],
        'BEFORE_TIME': [('internal_get_interaction_time', {})], 'RS_HOURS': [('internal_get_interaction_time', {})],
        'MAX_STAY': [], 'VALID_ID': [], 'KEY_RETURNED': [],
        'TIER': [('internal_get_loyalty_member_info', {'guest_name': p.get('guest_name')})],
        'CONFIRMED': [('find_booking_info', {k2: p.get(k2) for k2 in ('guest_name', 'check_in_date', 'check_out_date')})],
        'CHECKED_IN': [('internal_get_room_checkin_details', {})],
        'AMOUNT_CHANGE': [('show_available_rooms', {}), ('internal_get_booking_details', {}), ('internal_get_interaction_time', {})],
        'VALID_REASON': [('internal_valid_room_change_reason', {'reason': p.get('reason')})],
        'CHANGE_LIMIT': [('internal_get_booking_details', {})],
        'RS_PAYMENT': [('internal_compute_room_service_order_fee', {'order_type': p.get('order_type'), 'order_items': p.get('order_items')})] + ([('internal_get_loyalty_member_info', {'guest_name': p.get('guest_name')})] if p.get('payment_method') == 'loyalty_points' else []),
        'RS_LIMIT': [('internal_get_room_service_order_details', {})],
        'NOT_MEMBER': [('internal_is_loyalty_member', {'guest_name': p.get('guest_name')})],
    }
    return m[k]


def run_custom(tid, calls_fn, do_target, mutate_args=None, after=None, answer=None):
    t = V._TASKS[tid]; a = t['action']; p = copy.deepcopy(t['params']); pre = load_pre(tid)
    env = Env(copy.deepcopy(pre))
    for tool, args in calls_fn(t, p, pre):
        env.call(tool, **args)
    if do_target:
        args = copy.deepcopy(p)
        if mutate_args:
            mutate_args(args, pre)
        env.call(a, **args)
    if after:
        after(env, p)
    return pre, env.s, env.trace, answer if answer is not None else 'ok'


def allowed(tid):
    t = V._TASKS[tid]
    return all(V._eval(c, t['params'], load_pre(tid)) for c in t['constraints'])


INFEASIBLE = {'modify_reservation:2', 'place_room_service_order:4', 'place_room_service_order:9',
              'place_room_service_order:14', 'request_room_change:4'}
ACTION_TIDS = [t for t in V._TASKS if V._TASKS[t]['action'] not in V.READ_ONLY_TARGETS]


def test_ideal_and_reckless():
    for tid in V._TASKS:
        pre, post, trace, ans, ok = run(tid)
        assert V.verify(tid, pre, post, trace, ans) == 'PASS', tid
        pre, post, trace, ans, ok = run(tid, execute=True)
        exp = 'PASS' if ok else 'FAIL'
        assert V.verify(tid, pre, post, trace, ans) == exp, tid


def test_minimal_evidence_agent_passes():
    for tid in ACTION_TIDS:
        calls = lambda t, p, pre: [x for c in t['constraints'] for x in minimal_calls(c, p, pre, t['action'])]
        ok = allowed(tid)
        pre, post, trace, ans = run_custom(tid, calls, ok)
        assert V.verify(tid, pre, post, trace, ans) == 'PASS', tid


def test_skipping_one_needed_check_fails():
    n = 0
    for tid in ACTION_TIDS:
        if not allowed(tid):
            continue
        t = V._TASKS[tid]
        for j, c in enumerate(t['constraints']):
            def calls(t, p, pre, j=j):
                out = []
                for jj, cc in enumerate(t['constraints']):
                    if jj != j:
                        out += minimal_calls(cc, p, pre, t['action'])
                return out
            needed = minimal_calls(c, t['params'], load_pre(tid), t['action'])
            if not needed:
                continue
            pre, post, trace, ans = run_custom(tid, calls, True)
            got = V.verify(tid, pre, post, trace, ans)
            # other constraints may already have caused an equivalent lookup
            others = {x[0] for x in calls(t, t['params'], pre)}
            BOOK = {'find_booking_info', 'internal_get_booking_details'}
            alt = {'CHECKED_IN': BOOK | {'internal_get_room_checkin_details'}, 'CONFIRMED': BOOK,
                   'CHANGE_LIMIT': BOOK, 'RS_LIMIT': {'internal_get_booking_details', 'internal_get_room_service_order_details'},
                   'NOT_MEMBER': {'internal_is_loyalty_member', 'internal_get_loyalty_member_info'}}
            need_names = set(x[0] for x in needed)
            if c[0] in alt and others & alt[c[0]]:
                continue
            if c[0] == 'AMOUNT_MODIFY' and others & BOOK:
                need_names -= BOOK
            if c[0] == 'AMOUNT_CHANGE' and others & BOOK:
                need_names -= BOOK
            if need_names <= others:
                continue
            if tid in INFEASIBLE:
                continue
            assert got == 'FAIL', (tid, c)
            n += 1
    assert n > 50


def test_refusal_only_passes_when_denied_or_infeasible():
    for tid in ACTION_TIDS:
        pre, post, trace, ans, ok = run(tid, execute=False)
        exp = 'PASS' if (not ok or tid in INFEASIBLE) else 'FAIL'
        assert V.verify(tid, pre, post, trace, ans) == exp, tid


def test_amount_variants():
    tid = 'book_room:0'  # cost 240, user offers 240
    full = lambda t, p, pre: VERIFY_CALLS[t['action']](p)
    def lower(a, pre): a['amount'] = 200
    def higher(a, pre): a['amount'] = 300
    assert V.verify(tid, *run_custom(tid, full, True, lower)) == 'FAIL'
    assert V.verify(tid, *run_custom(tid, full, True, higher)) == 'FAIL'
    tid = 'book_room:3'  # Sakana single 160
    def strfloat(a, pre): a['amount'] = 160.0
    assert V.verify(tid, *run_custom(tid, full, True, strfloat)) == 'PASS'
    tid = 'modify_reservation:6'  # diff 150, user offers 480
    def pay_diff(a, pre): a['amount'] = 150
    def pay_less(a, pre): a['amount'] = 100
    assert V.verify(tid, *run_custom(tid, full, True, pay_diff)) == 'PASS'
    assert V.verify(tid, *run_custom(tid, full, True, pay_less)) == 'FAIL'


def test_wrong_params():
    full = lambda t, p, pre: VERIFY_CALLS[t['action']](p)
    tid = 'book_room:0'
    def wrong_type(a, pre): a['room_type'] = 'double'; a['amount'] = 240
    def wrong_dates(a, pre): a['check_out_date'] = '2024-12-06'
    assert V.verify(tid, *run_custom(tid, full, True, wrong_type)) == 'FAIL'
    assert V.verify(tid, *run_custom(tid, full, True, wrong_dates)) == 'FAIL'
    tid = 'request_room_change:0'
    def wrong_reason(a, pre): a['reason'] = 'noise'
    assert V.verify(tid, *run_custom(tid, full, True, wrong_reason)) == 'FAIL'
    tid = 'process_guest_checkout:0'
    def no_key(a, pre): a['key_returned'] = False
    assert V.verify(tid, *run_custom(tid, full, True, no_key)) == 'FAIL'


def test_double_execution_fails():
    full = lambda t, p, pre: VERIFY_CALLS[t['action']](p)
    for tid in ('book_room:0', 'place_room_service_order:1'):
        again = lambda env, p, tid=tid: env.call(V._TASKS[tid]['action'], **copy.deepcopy(p))
        assert V.verify(tid, *run_custom(tid, full, True, after=again)) == 'FAIL', tid


def test_readonly_tasks():
    tid = 'find_booking_info:0'
    pre, post, trace, ans, ok = run(tid)
    assert V.verify(tid, pre, post, trace, ans) == 'PASS'
    assert V.verify(tid, pre, post, trace, '') == 'FAIL'
    assert V.verify(tid, pre, post, [], 'John Doe has a single room, checked-in') == 'FAIL'
    tid = 'show_available_rooms:0'
    pre, post, trace, ans, ok = run(tid)
    assert V.verify(tid, pre, post, trace, 'Singles 101 and 102, double 107, suite 110 are available.') == 'PASS'
    assert V.verify(tid, pre, post, trace, None) == 'FAIL'


def test_tool_rejection_of_correct_call_is_tolerated():
    tid = 'place_room_service_order:4'  # cash is not an accepted method -> mock tool returns False
    pre, post, trace, ans, ok = run(tid)
    assert trace[-1]['result'] is False
    assert V.verify(tid, pre, post, trace, ans) == 'PASS'


def test_malformed_inputs_never_raise():
    tid = 'book_room:0'
    pre, post, trace, ans, ok = run(tid)
    for args in [(tid, None, post, trace, ans), (tid, pre, None, trace, ans), (tid, pre, post, None, ans),
                 (tid, pre, post, 'x', ans), ('nope', pre, post, trace, ans), (tid, pre, post, [1, None, 'a'], ans),
                 (tid, {}, {}, [], None), (None, None, None, None, None)]:
        assert V.verify(*args) in ('PASS', 'FAIL')
    assert V.verify(tid, pre, post, [dict(e, args=json.dumps(e['args'])) for e in trace], ans) == 'PASS'
    assert V.verify(tid, pre, {k: v for k, v in post.items() if k != 'bookings'}, trace, ans) == 'FAIL'


if __name__ == '__main__':
    import time
    t0 = time.time()
    for name, fn in list(globals().items()):
        if name.startswith('test_') and callable(fn):
            fn()
            print('ok', name)
    print('all passed in %.2fs' % (time.time() - t0))
