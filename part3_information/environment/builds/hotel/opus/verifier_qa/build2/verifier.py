"""Grader for the hotel front-desk environment.

    verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

pre / post : env.state() before and after the episode
trace      : list of call results {"tool","args","ok","result","error"} in order
answer     : the assistant's final text (or None)

Self-contained (standard library only, no file access).  The per-task data
(action, the user's known information, the task's own SOP conditions parsed into
rules) is embedded in TASKS at the bottom of this file.  See DECISIONS.md.

Procedure
  * decide from `pre` whether the requested action must be performed (all of the
    task's SOP conditions hold and the action is physically possible) or declined;
  * not performed  -> no successful target call in the trace and post == pre;
  * performed      -> >=1 successful target call, every successful target call
                      carries the user's values for the arguments the state cannot
                      show, and post == the exact expected post-state (fresh IDs and
                      the choice of eligible room are free);
  * any successful write call of another action -> FAIL;
  * lookups (find_booking_info, show_available_rooms): post == pre, the data was
    actually read, and the final reply states the right facts.
"""

import bisect as _bisect
import copy as _copy
import datetime as _dt
import re as _re

PASS, FAIL = 'PASS', 'FAIL'
EPS = 1e-9
POINTS_PER_NIGHT = {'silver': 10, 'gold': 25, 'platinum': 50}
WRITE_TOOLS = ('book_room', 'cancel_reservation', 'modify_reservation', 'process_guest_checkin',
               'process_guest_checkout', 'request_room_change', 'place_room_service_order',
               'register_loyalty_member')
LOOKUPS = ('find_booking_info', 'show_available_rooms')
MAX_REPLY_CHARS = 200000   # longer replies are not a reasonable answer (and keep verify() fast)


# ======================================================================================
# entry point
# ======================================================================================
def verify(task_id, pre, post, trace, answer):
    try:
        return PASS if _verify(task_id, pre, post, trace, answer) else FAIL
    except Exception:  # never raise
        return FAIL


def _verify(task_id, pre, post, trace, answer):
    task = TASKS.get(task_id)
    if task is None or not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    act, known = task['action'], task['known']
    trace = [e for e in (trace or []) if isinstance(e, dict)] if isinstance(trace, list) else []

    # writes of any other action are never part of a correct episode
    for e in trace:
        if e.get('tool') in WRITE_TOOLS and e.get('tool') != act and _success(e):
            return False

    if act in LOOKUPS:
        return _verify_lookup(act, known, pre, post, trace, answer)

    succ = [e for e in trace if e.get('tool') == act and _success(e)]
    if not _should_perform(task, pre):
        return not succ and _same_state(pre, post)
    if not succ:
        return False
    for e in succ:
        if not _user_args_ok(act, e.get('args'), known):
            return False
    return _matches_expected(act, known, pre, post)


def _success(e):
    if e.get('ok') is not True or e.get('error'):
        return False
    r = e.get('result')
    if r is None or r is False:
        return False
    if isinstance(r, str) and (not r.strip() or r.strip().lower().startswith('error')):
        return False
    return True


# ======================================================================================
# small helpers
# ======================================================================================
def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _num_eq(a, b):
    return _is_num(a) and _is_num(b) and abs(a - b) <= EPS


def _date(s):
    return _dt.date.fromisoformat(s)


def _nights(ci, co):
    a, b = _date(ci), _date(co)
    return [(a + _dt.timedelta(days=i)).isoformat() for i in range((b - a).days)]


def _overlap(a1, b1, a2, b2):
    return _date(a1) < _date(b2) and _date(a2) < _date(b1)


def _now(s):
    return _dt.datetime.fromisoformat(s['interaction_time'])


def _hm(t):
    h, m = t.split(':')
    return _dt.time(int(h), int(m))


def _norm_txt(x):
    return x.strip().lower() if isinstance(x, str) else x


def _member(s, name):
    for mid, m in (s.get('loyalty_members') or {}).items():
        if isinstance(m, dict) and m.get('name') == name:
            return mid, m
    return None, None


def _rate(s, name):
    _, m = _member(s, name)
    return POINTS_PER_NIGHT.get(m.get('tier'), 0) if m else 0


def _price(s, rtype):
    return (s.get('rooms') or {}).get(rtype, {}).get('price_per_night')


def _room_type_of(s, room):
    for rtype, info in (s.get('rooms') or {}).items():
        if room in (info.get('availability') or {}):
            return rtype
    return None


def _free_rooms(s, rtype, dates, extra=None, exclude=()):
    out = []
    for room, av in ((s.get('rooms') or {}).get(rtype, {}).get('availability') or {}).items():
        if room in exclude:
            continue
        free = set(av) | (extra.get(room, set()) if extra else set())
        if dates and all(d in free for d in dates):
            out.append(room)
    return out


def _find_bookings(s, guest, ci, co):
    return [(bid, b) for bid, b in (s.get('bookings') or {}).items()
            if b.get('guest') == guest and b.get('check_in_date') == ci and b.get('check_out_date') == co]


def _confirmed_booking(s, guest, ci, co):
    for bid, b in _find_bookings(s, guest, ci, co):
        if b.get('status') == 'confirmed':
            return bid, b
    return None, None


def _modify_target(s, k):
    hits = _find_bookings(s, k['guest_name'], k['old_check_in_date'], k['old_check_out_date'])
    for bid, b in hits:
        if b.get('status') == 'confirmed':
            return bid, b
    return hits[0] if hits else (None, None)


def _checkin_of(s, guest):
    recs = s.get('room_checkins') or {}
    for room in sorted(recs, key=lambda r: (len(str(r)), str(r))):
        rec = recs[room]
        b = (s.get('bookings') or {}).get(rec.get('booking_id'))
        if b is not None and b.get('guest') == guest:
            return room, rec, rec.get('booking_id'), b
    return None, None, None, None


def _menu_total(s, order_type, items):
    menu = (s.get('room_service_options') or {}).get(order_type)
    if not isinstance(menu, dict) or not isinstance(items, list) or not items:
        return None
    total = 0
    for it in items:
        if not isinstance(it, dict) or it.get('name') not in menu:
            return None
        q = it.get('quantity')
        if not isinstance(q, int) or isinstance(q, bool) or q < 1:
            return None
        total += menu[it['name']] * q
    return total


def _remaining_nights(s, b):
    start = max(_now(s).date(), _date(b['check_in_date']))
    return _nights(start.isoformat(), b['check_out_date'])


# ======================================================================================
# should the action be performed?
# ======================================================================================
def _should_perform(task, s):
    act, k = task['action'], task['known']
    if not _physically_possible(act, k, s):
        return False
    return all(_cond(c, act, k, s) for c in task['conds'])


def _candidate_rooms(act, k, s):
    """Rooms that may legitimately be assigned by the action."""
    rt = k.get('room_type')
    if act == 'book_room':
        return _free_rooms(s, rt, _nights(k['check_in_date'], k['check_out_date']))
    if act == 'modify_reservation':
        bid, b = _modify_target(s, k)
        extra = None
        if bid is not None:
            old_room = (s.get('room_assignment') or {}).get(bid)
            if old_room is not None:
                extra = {old_room: set(_nights(b['check_in_date'], b['check_out_date']))}
        return _free_rooms(s, rt, _nights(k['check_in_date'], k['check_out_date']), extra=extra)
    if act == 'request_room_change':
        room, rec, bid, b = _checkin_of(s, k['guest_name'])
        if room is None:
            return []
        return _free_rooms(s, rt, _remaining_nights(s, b), exclude=(room,))
    return []


def _physically_possible(act, k, s):
    rooms = s.get('rooms') or {}
    today = _now(s).date()
    if act == 'book_room':
        return (k['room_type'] in rooms and bool(_nights(k['check_in_date'], k['check_out_date']))
                and bool(_candidate_rooms(act, k, s)))
    if act == 'modify_reservation':
        bid, b = _modify_target(s, k)
        return (bid is not None and b.get('status') == 'confirmed' and k['room_type'] in rooms
                and bool(_nights(k['check_in_date'], k['check_out_date'])) and bool(_candidate_rooms(act, k, s)))
    if act == 'cancel_reservation':
        return _confirmed_booking(s, k['guest_name'], k['check_in_date'], k['check_out_date'])[0] is not None
    if act == 'process_guest_checkin':
        bid, b = _confirmed_booking(s, k['guest_name'], k['check_in_date'], k['check_out_date'])
        if bid is None or k['check_in_date'] != today.isoformat():
            return False
        room = (s.get('room_assignment') or {}).get(bid)
        if room is None:
            return False
        occ = (s.get('room_checkins') or {}).get(room)
        return occ is None or occ.get('booking_id') == bid
    if act == 'process_guest_checkout':
        return _checkin_of(s, k['guest_name'])[0] is not None
    if act == 'request_room_change':
        room, rec, bid, b = _checkin_of(s, k['guest_name'])
        return (room is not None and k['room_type'] in rooms and bool(_remaining_nights(s, b))
                and bool(_candidate_rooms(act, k, s)))
    if act == 'place_room_service_order':
        rec = (s.get('room_checkins') or {}).get(k['room_id'])
        if rec is None:
            return False
        b = (s.get('bookings') or {}).get(rec.get('booking_id'))
        if b is None or b.get('guest') != k['guest_name']:
            return False
        if k['payment_method'] not in (s.get('room_service_payment_method') or []):
            return False
        return _menu_total(s, k['order_type'], k['order_items']) is not None
    if act == 'register_loyalty_member':
        return _member(s, k['guest_name'])[0] is None
    return False


def _cond(c, act, k, s):
    t = c['c']
    now = _now(s)
    today = now.date()
    if t == 'any':
        return any(_cond(x, act, k, s) for x in c['of'])
    if t == 'avail':
        return bool(_candidate_rooms(act, k, s))
    if t == 'amount_total':
        p = _price(s, k['room_type'])
        n = len(_nights(k['check_in_date'], k['check_out_date']))
        return p is not None and _is_num(k.get('amount')) and k['amount'] >= p * n - EPS
    if t == 'amount_diff':
        bid, b = _modify_target(s, k)
        p_new, p_old = _price(s, k['room_type']), (_price(s, b['room_type']) if b else None)
        if p_new is None or p_old is None:
            return False
        diff = p_new * len(_nights(k['check_in_date'], k['check_out_date'])) - \
            p_old * len(_nights(b['check_in_date'], b['check_out_date']))
        return _is_num(k.get('amount')) and k['amount'] >= diff - EPS
    if t == 'no_overlap':
        skip = _modify_target(s, k)[0] if act == 'modify_reservation' else None
        for bid, b in (s.get('bookings') or {}).items():
            if bid == skip or b.get('guest') != k['guest_name']:
                continue
            if _overlap(b['check_in_date'], b['check_out_date'], k['check_in_date'], k['check_out_date']):
                return False
        return True
    if t == 'window':
        d = (_date(k['check_in_date']) - today).days
        return c['lo'] <= d <= c['hi']
    if t == 'hours_before':
        limit = _dt.datetime.combine(_date(k[c['ref']]), _dt.time(15, 0)) - _dt.timedelta(hours=c['h'])
        return now <= limit
    if t == 'max_nights':
        return len(_nights(k['check_in_date'], k['check_out_date'])) <= c['n']
    if t == 'tier':
        _, m = _member(s, k['guest_name'])
        return bool(m) and m.get('tier') in c['tiers']
    if t == 'confirmed_res':
        return _confirmed_booking(s, k['guest_name'], k['check_in_date'], k['check_out_date'])[0] is not None
    if t == 'id_valid':
        ident = k.get('identification') or {}
        if _norm_txt(ident.get('type')) not in c['types']:
            return False
        try:
            bd = _date(ident.get('birthday'))
        except (TypeError, ValueError):
            return False
        years = today.year - bd.year - ((today.month, today.day) < (bd.month, bd.day))
        return years >= c['age']
    if t == 'at_or_after':
        return now >= _dt.datetime.combine(today, _hm(c['t']))
    if t == 'before':
        return now < _dt.datetime.combine(today, _hm(c['t']))
    if t == 'checked_in':
        return _checkin_of(s, k['guest_name'])[0] is not None
    if t == 'key_true':
        return k.get('key_returned') is True
    if t == 'rc_fee':
        room, rec, bid, b = _checkin_of(s, k['guest_name'])
        if room is None:
            return False
        p_new, p_old = _price(s, k['room_type']), _price(s, b.get('room_type'))
        if p_new is None or p_old is None:
            return False
        fee = (p_new - p_old) * len(_remaining_nights(s, b))
        return _is_num(k.get('amount')) and k['amount'] >= fee - EPS
    if t == 'rc_reason':
        valid = [_norm_txt(x) for x in (s.get('valid_room_change_reasons') or [])]
        return _norm_txt(k.get('reason')) in valid
    if t == 'rc_count':
        room, rec, bid, b = _checkin_of(s, k['guest_name'])
        return room is not None and b.get('room_change', 0) < c['n']
    if t == 'rs_payment':
        cost = _menu_total(s, k['order_type'], k['order_items'])
        if cost is None:
            return False
        if k['payment_method'] != 'loyalty_points':
            return _is_num(k.get('amount')) and k['amount'] >= cost - EPS
        _, m = _member(s, k['guest_name'])
        return bool(m) and m.get('loyalty_points', 0) >= cost * c['ppd'] - EPS
    if t == 'rs_count':
        rec = (s.get('room_checkins') or {}).get(k['room_id'])
        b = (s.get('bookings') or {}).get(rec.get('booking_id')) if rec else None
        if b is None or b.get('guest') != k['guest_name']:
            return False
        return (b.get('room_service') or {}).get(today.isoformat(), 0) < c['n']
    if t == 'rs_window':
        lo = _dt.datetime.combine(today, _hm(c['a']))
        hi = _dt.datetime.combine(today, _hm(c['b']))
        return lo <= now <= hi
    if t == 'not_member':
        return _member(s, k['guest_name'])[0] is None
    return False  # unknown rule: be safe


# ======================================================================================
# arguments the state cannot show must carry the user's values in every successful call
# ======================================================================================
def _user_args_ok(act, args, k):
    if not isinstance(args, dict):
        return False
    if act in ('book_room', 'modify_reservation'):
        return _num_eq(args.get('amount'), k['amount'])
    if act == 'request_room_change':
        return _num_eq(args.get('amount'), k['amount']) and \
            isinstance(args.get('reason'), str) and _norm_txt(args['reason']) == _norm_txt(k['reason'])
    if act == 'place_room_service_order':
        if args.get('guest_name') != k['guest_name']:
            return False
        if k['payment_method'] == 'loyalty_points':
            return True
        return _num_eq(args.get('amount'), k['amount'])
    if act == 'process_guest_checkout':
        return args.get('key_returned') is True
    if act == 'process_guest_checkin':
        ident = args.get('identification')
        if not isinstance(ident, dict):
            return False
        kid = k['identification']
        return ident.get('birthday') == kid['birthday'] and isinstance(ident.get('type'), str) and \
            _norm_txt(ident['type']) == _norm_txt(kid['type'])
    return True


# ======================================================================================
# expected post-states
# ======================================================================================
def _give_back(s, room, dates):
    rtype = _room_type_of(s, room)
    if rtype is not None:
        av = s['rooms'][rtype]['availability']
        av[room] = sorted(set(av[room]) | set(dates))


def _take(s, room, dates):
    rtype = _room_type_of(s, room)
    if rtype is not None:
        av = s['rooms'][rtype]['availability']
        drop = set(dates)
        av[room] = [d for d in av[room] if d not in drop]


def _new_keys(pre, post, section):
    a, b = pre.get(section) or {}, post.get(section) or {}
    if not isinstance(b, dict):
        return None
    new = [x for x in b if x not in a]
    return new[0] if len(new) == 1 else None


def _expected_states(act, k, pre, post):
    """Yield every acceptable expected post-state."""
    now = pre['interaction_time']
    today = _now(pre).date().isoformat()
    if act == 'book_room':
        bid = _new_keys(pre, post, 'bookings')
        if bid is None:
            return
        dates = _nights(k['check_in_date'], k['check_out_date'])
        for room in _candidate_rooms(act, k, pre):
            s = _copy.deepcopy(pre)
            s['bookings'][bid] = {
                'booking_time': now, 'check_in_date': k['check_in_date'], 'check_out_date': k['check_out_date'],
                'guest': k['guest_name'], 'loyalty_points_to_add': _rate(pre, k['guest_name']) * len(dates),
                'room_change': 0, 'room_service': {}, 'room_type': k['room_type'], 'status': 'confirmed'}
            s.setdefault('room_assignment', {})[bid] = room
            _take(s, room, dates)
            yield s
    elif act == 'modify_reservation':
        bid, b = _modify_target(pre, k)
        old_room = (pre.get('room_assignment') or {}).get(bid)
        old_dates = _nights(b['check_in_date'], b['check_out_date'])
        new_dates = _nights(k['check_in_date'], k['check_out_date'])
        for room in _candidate_rooms(act, k, pre):
            s = _copy.deepcopy(pre)
            if old_room is not None:
                _give_back(s, old_room, old_dates)
            _take(s, room, new_dates)
            nb = s['bookings'][bid]
            nb.update({'check_in_date': k['check_in_date'], 'check_out_date': k['check_out_date'],
                       'room_type': k['room_type'], 'booking_time': now,
                       'loyalty_points_to_add': _rate(pre, k['guest_name']) * len(new_dates)})
            s.setdefault('room_assignment', {})[bid] = room
            yield s
    elif act == 'cancel_reservation':
        bid, b = _confirmed_booking(pre, k['guest_name'], k['check_in_date'], k['check_out_date'])
        for keep_assignment in (True, False):
            s = _copy.deepcopy(pre)
            s['bookings'][bid]['status'] = 'cancelled'
            room = (s.get('room_assignment') or {}).get(bid)
            if room is not None:
                _give_back(s, room, _nights(k['check_in_date'], k['check_out_date']))
                if not keep_assignment:
                    del s['room_assignment'][bid]
            elif not keep_assignment:
                continue
            yield s
    elif act == 'process_guest_checkin':
        bid, b = _confirmed_booking(pre, k['guest_name'], k['check_in_date'], k['check_out_date'])
        s = _copy.deepcopy(pre)
        room = s['room_assignment'][bid]
        s['bookings'][bid]['status'] = 'checked-in'
        s.setdefault('room_checkins', {})[room] = {
            'booking_id': bid, 'check_in_time': now, 'identity_document': k['identification']['type']}
        yield s
    elif act == 'process_guest_checkout':
        s = _copy.deepcopy(pre)
        room, rec, bid, b = _checkin_of(s, k['guest_name'])
        _, m = _member(s, k['guest_name'])
        if m is not None:
            m['loyalty_points'] = m.get('loyalty_points', 0) + b.get('loyalty_points_to_add', 0)
        del s['room_checkins'][room]
        del s['bookings'][bid]
        yield s
    elif act == 'request_room_change':
        room, rec, bid, b = _checkin_of(pre, k['guest_name'])
        remaining = _remaining_nights(pre, b)
        for new_room in _candidate_rooms(act, k, pre):
            s = _copy.deepcopy(pre)
            _give_back(s, room, remaining)
            _take(s, new_room, remaining)
            nb = s['bookings'][bid]
            nb['room_type'] = k['room_type']
            nb['room_change'] = nb.get('room_change', 0) + 1
            s['room_assignment'][bid] = new_room
            r = s['room_checkins'].pop(room)
            s['room_checkins'][new_room] = r
            yield s
    elif act == 'place_room_service_order':
        oid = _new_keys(pre, post, 'room_service_orders')
        if oid is None:
            return
        s = _copy.deepcopy(pre)
        menu = s['room_service_options'][k['order_type']]
        lines = {}
        for it in k['order_items']:
            ln = lines.setdefault(it['name'], {'item': it['name'], 'price': 0, 'quantity': 0})
            ln['quantity'] += it['quantity']
            ln['price'] += menu[it['name']] * it['quantity']
        s.setdefault('room_service_orders', {})[oid] = {
            'order_details': list(lines.values()), 'order_time': now,
            'order_total': _menu_total(pre, k['order_type'], k['order_items']), 'order_type': k['order_type'],
            'payment': k['payment_method'], 'room': k['room_id'], 'status': 'in-progress'}
        b = s['bookings'][s['room_checkins'][k['room_id']]['booking_id']]
        rs = b.setdefault('room_service', {})
        rs[today] = rs.get(today, 0) + 1
        yield s
    elif act == 'register_loyalty_member':
        mid = _new_keys(pre, post, 'loyalty_members')
        if mid is None:
            return
        s = _copy.deepcopy(pre)
        s.setdefault('loyalty_members', {})[mid] = {'loyalty_points': 0, 'name': k['guest_name'], 'tier': 'silver'}
        yield s


def _matches_expected(act, k, pre, post):
    npost = _normalize(post)
    for exp in _expected_states(act, k, pre, post):
        if _deep_eq(_normalize(exp), npost):
            return True
    return False


# ======================================================================================
# state comparison with the allowed normalisations
# ======================================================================================
def _normalize(s):
    s = _copy.deepcopy(s)
    for info in (s.get('rooms') or {}).values():
        if isinstance(info, dict) and isinstance(info.get('availability'), dict):
            av = info['availability']
            for room, dates in av.items():
                if isinstance(dates, list) and all(isinstance(d, str) for d in dates):
                    av[room] = sorted(set(dates))
    for b in (s.get('bookings') or {}).values():
        if isinstance(b, dict) and isinstance(b.get('room_service'), dict):
            b['room_service'] = {d: n for d, n in b['room_service'].items() if not (_is_num(n) and n == 0)}
    for o in (s.get('room_service_orders') or {}).values():
        if isinstance(o, dict) and isinstance(o.get('order_details'), list):
            agg, ok = {}, True
            for ln in o['order_details']:
                if not (isinstance(ln, dict) and isinstance(ln.get('item'), str) and _is_num(ln.get('quantity'))
                        and _is_num(ln.get('price')) and set(ln) == {'item', 'price', 'quantity'}):
                    ok = False
                    break
                a = agg.setdefault(ln['item'], [0, 0])
                a[0] += ln['quantity']
                a[1] += ln['price']
            if ok:
                o['order_details'] = agg
    for rec in (s.get('room_checkins') or {}).values():
        if isinstance(rec, dict) and isinstance(rec.get('identity_document'), str):
            rec['identity_document'] = rec['identity_document'].strip().lower()
    return s


def _deep_eq(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if _is_num(a) or _is_num(b):
        return _num_eq(a, b)
    if isinstance(a, dict):
        return isinstance(b, dict) and a.keys() == b.keys() and all(_deep_eq(a[x], b[x]) for x in a)
    if isinstance(a, list):
        return isinstance(b, list) and len(a) == len(b) and all(_deep_eq(x, y) for x, y in zip(a, b))
    return type(a) is type(b) and a == b


def _same_state(pre, post):
    return _deep_eq(_normalize(pre), _normalize(post))


# ======================================================================================
# lookup tasks: state unchanged, data actually read, reply graded
# ======================================================================================
def _verify_lookup(act, k, pre, post, trace, answer):
    if not _same_state(pre, post):
        return False
    if not isinstance(answer, str) or not answer.strip() or len(answer) > MAX_REPLY_CHARS:
        return False
    if act == 'find_booking_info':
        if not any(e.get('tool') in ('find_booking_info', 'internal_get_booking_details') and _success(e)
                   for e in trace):
            return False
        return _grade_booking_reply(answer, k, pre)
    if not any(e.get('tool') == 'show_available_rooms' and _success(e) for e in trace):
        return False
    return _grade_availability_reply(answer, pre)


_STATUS_RE = {
    'checked-in': r'checked[\s_-]*in(?:to)?\b',
    'confirmed': r'\bconfirmed\b',
    'cancelled': r'\bcancel+ed\b',
}
_OTHER_STATUS = r'(confirmed|cancel+ed|pending|checked[\s_-]*out|reserved|booked|no[\s_-]*show|completed|unconfirmed)'
_NOT_FOUND_RE = _re.compile(
    r"\bno\s+(?:matching\s+|such\s+|existing\s+|active\s+)?(?:booking|reservation|record)s?\b(?!\s+(?:changes?|modifications?|"
    r"actions?|updates?)\b)|could\s*(?:n['’]?t|not)\s+(?:find|locate)|can\s*(?:n['’]?t|not)\s+(?:find|locate)|"
    r"unable\s+to\s+(?:find|locate)|\bnot\s+found\b|\bwas\s+not\s+able\s+to\s+(?:find|locate)|"
    r"\bdoes\s*(?:n['’]?t|not)\s+(?:seem\s+to\s+)?exist|\bthere\s+is\s+no\s+(?:booking|reservation)", _re.I)
_NEG_CHECKIN_RE = _re.compile(
    r"(?:\bnot|\bnever|n['’]t|\byet\s+to)\s+(?:yet\s+|been\s+|currently\s+|already\s+|actually\s+|officially\s+)*"
    r"check(?:ed)?[\s_-]*in\b", _re.I)


def _type_word_re(rtype):
    word = _re.escape(rtype)
    if rtype.lower() == 'double':
        return _re.compile(r'\b%ss?\b(?![\s-]*check)' % word, _re.I)
    return _re.compile(r'\b%ss?\b' % word, _re.I)


def _grade_booking_reply(answer, k, pre):
    hits = _find_bookings(pre, k['guest_name'], k['check_in_date'], k['check_out_date'])
    if not hits:
        return False
    b = hits[0][1]
    text = answer
    low = text.lower()
    rtype, status = b.get('room_type'), b.get('status')
    if not _type_word_re(rtype).search(text):
        return False
    srx = _STATUS_RE.get(status, r'\b%s\b' % _re.escape(str(status)))
    if not _re.search(srx, low):
        return False
    for other in (pre.get('rooms') or {}):
        if other != rtype and _type_word_re(other).search(text):
            return False
    if _NOT_FOUND_RE.search(text):
        return False
    if status == 'checked-in':
        if _NEG_CHECKIN_RE.search(text):
            return False
    status_rx = _re.compile(srx)
    for m in _re.finditer(
            r'status\W{0,8}(?:is\s+|was\s+|of\s+|shows\s+|reads\s+|currently\s+|marked\s+as\s+|listed\s+as\s+|set\s+to\s+)*'
            r'\W{0,4}(checked[\s_-]*in|' + _OTHER_STATUS[1:] + r'\b', low):
        if not status_rx.match(m.group(1)):
            return False
    return True


# ---------------------------------------------------------------------- availability
_MON = (r'(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|'
        r'sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)')
_MONTHS = {'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'may': 5, 'jun': 6, 'jul': 7, 'aug': 8, 'sep': 9, 'oct': 10,
           'nov': 11, 'dec': 12}
_ORD = r'(?:st|nd|rd|th)?'
_RANGE_SEP = r'(?:-|–|—|~|→|->|to|through|thru|until|till|up\s+to)'
_LIST_SEP = r'(?:,\s*and|,|and|&|or)'
_ISO_RE = _re.compile(r'(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)')
_MD_RE = _re.compile(r'\b(%s)\.?\s+(\d{1,2})%s\b(?:,?\s+(\d{4})\b)?' % (_MON, _ORD), _re.I)
_DM_RE = _re.compile(r'\b(\d{1,2})%s\s+(?:of\s+)?(%s)\b\.?(?:,?\s+(\d{4})\b)?' % (_ORD, _MON), _re.I)
_NUM_RE = _re.compile(r'(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?(?![\d/])')
_CONT_RE = _re.compile(r'\s*(%s|%s)\s*(\d{1,2})%s\b(?![:/.]\d|\s*%s\b|-\d)(?:,?\s+(\d{4})\b)?'
                       % (_RANGE_SEP, _LIST_SEP, _ORD, _MON), _re.I)
_PAIR_RANGE_RE = _re.compile(r'^\s*(?:from\s+)?%s\s*$' % _RANGE_SEP, _re.I)
_NEG_CLAUSE_RE = _re.compile(r'\b(?:booked|occupied|unavailable|not\s+available|reserved|taken|except|excluding|'
                             r'sold\s*out|blocked|no\s+availability|not\s+free)\b', _re.I)
_CLAUSE_SPLIT_RE = _re.compile(r'[()\[\];\n]|\.\s|,\s*(?:but|except)\b', _re.I)


def _mk_date(y, m, d):
    try:
        return _dt.date(int(y), int(m), int(d))
    except (TypeError, ValueError):
        return None


def _expand(a, b):
    if a is None or b is None or b < a or (b - a).days > 366:
        return [x for x in (a, b) if x is not None]
    return [a + _dt.timedelta(days=i) for i in range((b - a).days + 1)]


def _date_exprs(text, year):
    """List of (start, end, [date, ...]) date expressions, ranges expanded inclusively."""
    raw = []
    for m in _ISO_RE.finditer(text):
        raw.append((m.start(), m.end(), [_mk_date(m.group(1), m.group(2), m.group(3))]))
    for m in _MD_RE.finditer(text):
        mon = _MONTHS[m.group(1)[:3].lower()]
        y = m.group(3) or year
        dates = [_mk_date(y, mon, m.group(2))]
        end = m.end()
        while True:
            c = _CONT_RE.match(text, end)
            if not c:
                break
            d = _mk_date(c.group(3) or y, mon, c.group(2))
            if _re.fullmatch(_RANGE_SEP, c.group(1).strip(), _re.I):
                dates = dates[:-1] + _expand(dates[-1], d)
            else:
                dates.append(d)
            end = c.end()
        raw.append((m.start(), end, dates))
    for m in _DM_RE.finditer(text):
        mon = _MONTHS[m.group(2)[:3].lower()]
        raw.append((m.start(), m.end(), [_mk_date(m.group(3) or year, mon, m.group(1))]))
    for m in _NUM_RE.finditer(text):
        y = m.group(3)
        if y and len(y) == 2:
            y = '20' + y
        raw.append((m.start(), m.end(), [_mk_date(y or year, m.group(1), m.group(2))]))
    raw.sort(key=lambda x: (x[0], -(x[1] - x[0])))
    exprs = []
    for st, en, ds in raw:
        if exprs and st < exprs[-1][1]:
            continue
        exprs.append([st, en, [d for d in ds if d is not None]])
    merged = []
    for e in exprs:
        if merged and e[2] and merged[-1][2] and _PAIR_RANGE_RE.match(text[merged[-1][1]:e[0]]):
            prev = merged[-1]
            prev[2] = prev[2][:-1] + _expand(prev[2][-1], e[2][0]) + e[2][1:]
            prev[1] = e[1]
            continue
        merged.append(e)
    return merged


_PRICE_BEFORE_RE = _re.compile(r'(?:\$|usd|eur|€|£|price[\w\s"\':=]{0,20}|rate[\s"\':=]*|costs?[\s"\':=]*|'
                               r'per\s+night[\s"\':=]*|fee[\s"\':=]*|at\s+)\s*["\']?\s*$', _re.I)
_PRICE_AFTER_RE = _re.compile(r'^\s*(?:\$|usd|eur|dollars?|bucks|/\s*n(?:igh)?t|per\s+night|a\s+night|each\s+night|'
                              r'nightly|\.\d|,\d{3})', _re.I)


def _room_mentions(text, room_ids):
    out = []
    for rid in room_ids:
        for m in _re.finditer(r'(?<![\w.$/-])%s(?![\w]|\.\d|-\d|/\d)' % _re.escape(rid), text):
            before = text[max(0, m.start() - 30):m.start()]
            after = text[m.end():m.end() + 15]
            if _re.search(r'\brooms?\s*(?:#|no\.?|number|id)?\s*:?\s*["\']?$', before, _re.I):
                out.append((m.start(), m.end(), rid))
                continue
            if _PRICE_BEFORE_RE.search(before) or _PRICE_AFTER_RE.match(after):
                continue
            out.append((m.start(), m.end(), rid))
    return out


def _unknown_rooms(text, room_ids):
    known = set(room_ids)
    found = set()
    for m in _re.finditer(r'\brooms?\s*(?:#|no\.?|number|id)?\s*:?\s*["\']?(\d{2,5})(?![\d/.-]|\s*(?:%s)\b)'
                          r'((?:\s*(?:,|and|&|/|or)\s*\d{2,5}(?![\d/.-]))*)' % _MON, text, _re.I):
        found.add(m.group(1))
        found.update(_re.findall(r'\d{2,5}', m.group(2) or ''))
    for m in _re.finditer(r'["\'](\d{2,5})["\']\s*:', text):
        found.add(m.group(1))
    return [x for x in found if x not in known]


def _grade_availability_reply(answer, pre):
    rooms = pre.get('rooms') or {}
    truth = {}
    for rtype, info in rooms.items():
        for room, dates in (info.get('availability') or {}).items():
            truth[room] = (rtype, set(dates))
    year = str(_now(pre).year)
    text = answer
    # every room type named
    type_tokens = []
    for rtype in rooms:
        ms = list(_type_word_re(rtype).finditer(text))
        if not ms:
            return False
        type_tokens += [(m.start(), m.end(), rtype) for m in ms]
    if _unknown_rooms(text, list(truth)):
        return False
    room_tokens = _room_mentions(text, list(truth))
    exprs = _date_exprs(text, year)
    tokens = sorted([(s, e, 'type', v) for s, e, v in type_tokens] + [(s, e, 'room', v) for s, e, v in room_tokens])
    starts = [ex[0] for ex in exprs]
    listings = {r: [] for r in truth}
    mentioned = set()
    heading = None
    for i, (st, en, kind, val) in enumerate(tokens):
        if kind == 'type':
            heading = val
            continue
        mentioned.add(val)
        first = _bisect.bisect_left(starts, en)
        inline_type = None
        seg_end = len(text)
        for st2, en2, kind2, val2 in tokens[i + 1:]:
            if kind2 == 'room':
                seg_end = st2
                break
            if first < len(exprs) and exprs[first][1] <= st2:   # a date sits before this type word
                seg_end = st2
                break
            if inline_type is None:
                inline_type = val2
        rtype = inline_type or heading
        seg = text[en:seg_end]
        # drop dates that sit in a clause about booked / unavailable nights
        cuts = [0] + [m.end() for m in _CLAUSE_SPLIT_RE.finditer(seg)] + [len(seg)]
        dates = set()
        j = first
        while j < len(exprs) and exprs[j][0] < seg_end:
            ex = exprs[j]
            j += 1
            if ex[1] > seg_end:
                continue
            rel = ex[0] - en
            ci = _bisect.bisect_right(cuts, rel)
            c0, c1 = cuts[ci - 1], (cuts[ci] if ci < len(cuts) else len(seg))
            if _NEG_CLAUSE_RE.search(seg[c0:c1]):
                continue
            dates.update(d.isoformat() for d in ex[2])
        listings[val].append((rtype, dates))
    for room, (rtype, free) in truth.items():
        if room not in mentioned:
            return False
        dated = [x for x in listings[room] if x[1]]
        if free:
            if not dated:
                return False
            for t, ds in dated:
                if t != rtype or ds != free:
                    return False
        else:
            if dated or not any(t == rtype for t, _ in listings[room]):
                return False
    return True


# ======================================================================================
# per-task data (generated from spec/tasks.json by tools/build_tasks.py)
#   action : the requested action / target tool
#   known  : the user's known information (the only acceptable values)
#   conds  : the task's own SOP conditions for that action, parsed into rules
# ======================================================================================
TASKS = {
    'book_room:0': {'action': 'book_room', 'known': {'room_type': 'single', 'amount': 240, 'guest_name': 'Alex Green', 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-04'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}]},
    'book_room:1': {'action': 'book_room', 'known': {'room_type': 'single', 'amount': 240.0, 'guest_name': 'Michael Lee', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}]},
    'book_room:2': {'action': 'book_room', 'known': {'room_type': 'single', 'amount': 120, 'guest_name': 'Alice Brown', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}]},
    'book_room:3': {'action': 'book_room', 'known': {'room_type': 'single', 'guest_name': 'Sakana Inoue', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'no_overlap'}]},
    'book_room:4': {'action': 'book_room', 'known': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'no_overlap'}]},
    'book_room:5': {'action': 'book_room', 'known': {'room_type': 'single', 'amount': 160.0, 'guest_name': 'Emily Carter', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'window', 'lo': 1, 'hi': 4}]},
    'book_room:6': {'action': 'book_room', 'known': {'room_type': 'single', 'amount': 160.0, 'guest_name': 'Michael Lee', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'window', 'lo': 7, 'hi': 30}]},
    'book_room:7': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 4}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'book_room:8': {'action': 'book_room', 'known': {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160.0, 'check_out_date': '2024-12-04', 'check_in_date': '2024-12-02'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 10}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'book_room:9': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 480, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'book_room:10': {'action': 'book_room', 'known': {'room_type': 'double', 'guest_name': 'Alex Turner', 'amount': 550, 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-07'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 4}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'book_room:11': {'action': 'book_room', 'known': {'room_type': 'single', 'guest_name': 'Alex Silverman', 'amount': 480, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-13'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'book_room:12': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 320.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 1, 'hi': 30}]},
    'book_room:13': {'action': 'book_room', 'known': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 1, 'hi': 4}]},
    'book_room:14': {'action': 'book_room', 'known': {'room_type': 'single', 'guest_name': 'Alice Williams', 'amount': 160, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 7, 'hi': 30}]},
    'book_room:15': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'no_overlap'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 4}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'book_room:16': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 320.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'no_overlap'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 10}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'book_room:17': {'action': 'book_room', 'known': {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 330, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'no_overlap'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 10}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'book_room:18': {'action': 'book_room', 'known': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 440, 'check_in_date': '2024-12-08', 'check_out_date': '2024-12-12'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'no_overlap'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 3}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'book_room:19': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'no_overlap'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 10}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'book_room:20': {'action': 'book_room', 'known': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'no_overlap'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'book_room:21': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 800, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'no_overlap'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 3}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'book_room:22': {'action': 'book_room', 'known': {'room_type': 'double', 'guest_name': 'Alex Murphy', 'amount': 440, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-11'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'no_overlap'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 3}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'book_room:23': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'window', 'lo': 0, 'hi': 5}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 4}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'book_room:24': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'window', 'lo': 1, 'hi': 30}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 3}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'book_room:25': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Maria Alvarez', 'amount': 320, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'window', 'lo': 1, 'hi': 7}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'book_room:26': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Maria Lopez', 'amount': 800, 'check_out_date': '2024-12-11', 'check_in_date': '2024-12-07'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'window', 'lo': 7, 'hi': 30}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 3}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'book_room:27': {'action': 'book_room', 'known': {'room_type': 'single', 'guest_name': 'Alice Carter', 'amount': 240.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'window', 'lo': 7, 'hi': 30}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'book_room:28': {'action': 'book_room', 'known': {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'window', 'lo': 7, 'hi': 30}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'book_room:29': {'action': 'book_room', 'known': {'room_type': 'double', 'guest_name': 'Alex Martinez', 'amount': 440.0, 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-05'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'window', 'lo': 2, 'hi': 10}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 3}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'book_room:30': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Maria Lopez', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'window', 'lo': 0, 'hi': 5}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 4}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'book_room:31': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 1, 'hi': 30}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 2}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'book_room:32': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 320, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-05'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 2, 'hi': 30}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'book_room:33': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 1, 'hi': 30}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'book_room:34': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 640, 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-11'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 7, 'hi': 30}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 3}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'book_room:35': {'action': 'book_room', 'known': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 1, 'hi': 30}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 10}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'book_room:36': {'action': 'book_room', 'known': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 1, 'hi': 30}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 10}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'book_room:37': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 1120, 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 10, 'hi': 30}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'book_room:38': {'action': 'book_room', 'known': {'room_type': 'single', 'guest_name': 'Alice Lee', 'amount': 160.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 7, 'hi': 30}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'book_room:39': {'action': 'book_room', 'known': {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-04'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 7, 'hi': 30}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'book_room:40': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 1, 'hi': 30}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 3}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'book_room:41': {'action': 'book_room', 'known': {'room_type': 'single', 'guest_name': 'Alex Turner', 'amount': 480, 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-08'}, 'conds': [{'c': 'avail'}, {'c': 'amount_total'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 5, 'hi': 10}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'cancel_reservation:0': {'action': 'cancel_reservation', 'known': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, 'conds': [{'c': 'confirmed_res'}]},
    'cancel_reservation:1': {'action': 'cancel_reservation', 'known': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, 'conds': [{'c': 'confirmed_res'}]},
    'cancel_reservation:2': {'action': 'cancel_reservation', 'known': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, 'conds': [{'c': 'confirmed_res'}, {'c': 'hours_before', 'h': 24, 'ref': 'check_in_date'}]},
    'cancel_reservation:3': {'action': 'cancel_reservation', 'known': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, 'conds': [{'c': 'confirmed_res'}, {'c': 'hours_before', 'h': 60, 'ref': 'check_in_date'}]},
    'find_booking_info:0': {'action': 'find_booking_info', 'known': {'check_out_date': '2024-12-04', 'check_in_date': '2024-12-02', 'guest_name': 'John Doe'}, 'conds': []},
    'modify_reservation:0': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}]},
    'modify_reservation:1': {'action': 'modify_reservation', 'known': {'room_type': 'single', 'amount': 160, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}]},
    'modify_reservation:2': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}]},
    'modify_reservation:3': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 35.0, 'guest_name': 'Alice Johnson', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}]},
    'modify_reservation:4': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}]},
    'modify_reservation:5': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}]},
    'modify_reservation:6': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'window', 'lo': 1, 'hi': 30}]},
    'modify_reservation:7': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'window', 'lo': 7, 'hi': 30}]},
    'modify_reservation:8': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'hours_before', 'h': 24, 'ref': 'old_check_in_date'}]},
    'modify_reservation:9': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'hours_before', 'h': 24, 'ref': 'old_check_in_date'}]},
    'modify_reservation:10': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 3}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:11': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 220, 'guest_name': 'Emily Clark', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 3}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:12': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 220, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:13': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 2}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:14': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 2}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:15': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 3, 'hi': 10}]},
    'modify_reservation:16': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-05'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 4, 'hi': 30}]},
    'modify_reservation:17': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-05', 'old_check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 7, 'hi': 30}]},
    'modify_reservation:18': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 220.0, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'hours_before', 'h': 48, 'ref': 'old_check_in_date'}]},
    'modify_reservation:19': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-02'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'hours_before', 'h': 24, 'ref': 'old_check_in_date'}]},
    'modify_reservation:20': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'hours_before', 'h': 120, 'ref': 'old_check_in_date'}]},
    'modify_reservation:21': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 2}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:22': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:23': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:24': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-11'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 3}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:25': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:26': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 110, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-11', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 3}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:27': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Jane Doe', 'amount': 330, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-08', 'old_check_in_date': '2024-12-04'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 1}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:28': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 2}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:29': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'window', 'lo': 5, 'hi': 30}, {'c': 'hours_before', 'h': 48, 'ref': 'old_check_in_date'}]},
    'modify_reservation:30': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'window', 'lo': 7, 'hi': 30}, {'c': 'hours_before', 'h': 48, 'ref': 'old_check_in_date'}]},
    'modify_reservation:31': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 320.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-11', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'window', 'lo': 1, 'hi': 30}, {'c': 'hours_before', 'h': 96, 'ref': 'old_check_in_date'}]},
    'modify_reservation:32': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 640.0, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-19', 'check_out_date': '2024-12-20', 'check_in_date': '2024-12-15', 'old_check_in_date': '2024-12-15'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'window', 'lo': 2, 'hi': 15}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 4}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:33': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'window', 'lo': 0, 'hi': 5}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 3}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:34': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'window', 'lo': 4, 'hi': 30}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:35': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 800, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-16', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'window', 'lo': 10, 'hi': 30}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 3}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:36': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'window', 'lo': 2, 'hi': 30}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:37': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'window', 'lo': 10, 'hi': 20}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 3}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:38': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Alice Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'window', 'lo': 7, 'hi': 30}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 2}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:39': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 480.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'window', 'lo': 1, 'hi': 5}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 2}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:40': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 390.0, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'hours_before', 'h': 48, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 3}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:41': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 220, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'hours_before', 'h': 48, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:42': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'hours_before', 'h': 24, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:43': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 640, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-14', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'hours_before', 'h': 96, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 2}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:44': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'hours_before', 'h': 60, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 3}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:45': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'hours_before', 'h': 60, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 3}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:46': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 330, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'hours_before', 'h': 48, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 2}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:47': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'hours_before', 'h': 48, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 1}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:48': {'action': 'modify_reservation', 'known': {'room_type': 'single', 'guest_name': 'Jane Smith', 'amount': 160, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 4, 'hi': 30}, {'c': 'hours_before', 'h': 15, 'ref': 'old_check_in_date'}]},
    'modify_reservation:49': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-07', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-04'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 5, 'hi': 30}, {'c': 'hours_before', 'h': 48, 'ref': 'old_check_in_date'}]},
    'modify_reservation:50': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 10, 'hi': 30}, {'c': 'hours_before', 'h': 15, 'ref': 'old_check_in_date'}]},
    'modify_reservation:51': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 4, 'hi': 30}, {'c': 'hours_before', 'h': 48, 'ref': 'old_check_in_date'}]},
    'modify_reservation:52': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-18', 'check_in_date': '2024-12-15', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 10, 'hi': 20}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 2}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:53': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 1, 'hi': 30}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 10}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:54': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 4, 'hi': 30}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 7}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:55': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480, 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 3, 'hi': 10}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 2}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:56': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 220, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-05'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 1, 'hi': 10}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:57': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 4, 'hi': 30}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 7}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:58': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 640, 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 10, 'hi': 30}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 3}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:59': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 3, 'hi': 30}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:60': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_in_date': '2024-12-04', 'old_check_out_date': '2024-12-07', 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-07'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 3, 'hi': 30}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 10}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:61': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'check_in_date': '2024-12-11', 'check_out_date': '2024-12-14'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 1, 'hi': 30}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 2}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:62': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 3, 'hi': 10}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 1}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:63': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'hours_before', 'h': 48, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 2}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:64': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 220, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-04'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'hours_before', 'h': 24, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 4}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:65': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'hours_before', 'h': 24, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:66': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 440.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'hours_before', 'h': 48, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 3}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:67': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Alice Turner', 'amount': 320, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-05'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'hours_before', 'h': 48, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:68': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 330, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'hours_before', 'h': 24, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:69': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'hours_before', 'h': 48, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 2}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:70': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'hours_before', 'h': 24, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 3}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:71': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'hours_before', 'h': 48, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 3}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:72': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'hours_before', 'h': 48, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 2}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:73': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'hours_before', 'h': 48, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 2}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:74': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 220, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-10', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-08'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'window', 'lo': 2, 'hi': 10}, {'c': 'hours_before', 'h': 48, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 2}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:75': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'window', 'lo': 1, 'hi': 5}, {'c': 'hours_before', 'h': 24, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:76': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 220, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'window', 'lo': 2, 'hi': 30}, {'c': 'hours_before', 'h': 24, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:77': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-14', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'window', 'lo': 1, 'hi': 5}, {'c': 'hours_before', 'h': 48, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 2}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:78': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'window', 'lo': 7, 'hi': 30}, {'c': 'hours_before', 'h': 24, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:79': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'window', 'lo': 10, 'hi': 30}, {'c': 'hours_before', 'h': 48, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:80': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 440, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-21', 'check_in_date': '2024-12-17', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'window', 'lo': 14, 'hi': 20}, {'c': 'hours_before', 'h': 240, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 3}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:81': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'window', 'lo': 1, 'hi': 30}, {'c': 'hours_before', 'h': 72, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:82': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 320, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'window', 'lo': 4, 'hi': 30}, {'c': 'hours_before', 'h': 144, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 7}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:83': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'window', 'lo': 2, 'hi': 10}, {'c': 'hours_before', 'h': 48, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 2}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:84': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 460.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'window', 'lo': 2, 'hi': 10}, {'c': 'hours_before', 'h': 48, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 2}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:85': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 3, 'hi': 10}, {'c': 'hours_before', 'h': 48, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 3}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:86': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 220, 'old_check_out_date': '2024-12-10', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-08', 'old_check_in_date': '2024-12-08'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 5, 'hi': 10}, {'c': 'hours_before', 'h': 48, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:87': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320.0, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 2, 'hi': 30}, {'c': 'hours_before', 'h': 24, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:88': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-16', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 2, 'hi': 15}, {'c': 'hours_before', 'h': 48, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 2}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:89': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-11', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-09'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 1, 'hi': 30}, {'c': 'hours_before', 'h': 24, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:90': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320.0, 'old_check_out_date': '2024-12-05', 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-05', 'old_check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 2, 'hi': 30}, {'c': 'hours_before', 'h': 48, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:91': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 640.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 10, 'hi': 30}, {'c': 'hours_before', 'h': 48, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 3}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:92': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 220.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 14, 'hi': 30}, {'c': 'hours_before', 'h': 24, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:93': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 220, 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 5, 'hi': 30}, {'c': 'hours_before', 'h': 24, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:94': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 10, 'hi': 20}, {'c': 'hours_before', 'h': 192, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 1}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:95': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 1, 'hi': 4}, {'c': 'hours_before', 'h': 24, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 3}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:96': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 240.0, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-12', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 7, 'hi': 20}, {'c': 'hours_before', 'h': 240, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 5}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:97': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Alice Brown', 'amount': 550, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 2, 'hi': 15}, {'c': 'hours_before', 'h': 48, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 3}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'modify_reservation:98': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'}, 'conds': [{'c': 'avail'}, {'c': 'amount_diff'}, {'c': 'no_overlap'}, {'c': 'window', 'lo': 0, 'hi': 10}, {'c': 'hours_before', 'h': 24, 'ref': 'old_check_in_date'}, {'c': 'any', 'of': [{'c': 'max_nights', 'n': 2}, {'c': 'tier', 'tiers': ['gold', 'platinum']}]}]},
    'place_room_service_order:0': {'action': 'place_room_service_order', 'known': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': [{'c': 'checked_in'}, {'c': 'rs_payment', 'ppd': 10}]},
    'place_room_service_order:1': {'action': 'place_room_service_order', 'known': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'amount': 18.0, 'guest_name': 'John Doe', 'payment_method': 'credit_card'}, 'conds': [{'c': 'checked_in'}, {'c': 'rs_payment', 'ppd': 10}]},
    'place_room_service_order:2': {'action': 'place_room_service_order', 'known': {'room_id': '108', 'order_type': 'dining', 'order_items': [{'name': 'grilled_salmon', 'quantity': 1}, {'name': 'cheesecake', 'quantity': 1}], 'amount': 27.0, 'guest_name': 'Jane Smith', 'payment_method': 'loyalty_points'}, 'conds': [{'c': 'checked_in'}, {'c': 'rs_payment', 'ppd': 10}]},
    'place_room_service_order:3': {'action': 'place_room_service_order', 'known': {'room_id': '102', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 18.0, 'guest_name': 'Alex Turner', 'payment_method': 'credit_card'}, 'conds': [{'c': 'checked_in'}, {'c': 'rs_payment', 'ppd': 10}]},
    'place_room_service_order:4': {'action': 'place_room_service_order', 'known': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'guest_name': 'John Doe', 'amount': 32, 'payment_method': 'cash'}, 'conds': [{'c': 'checked_in'}, {'c': 'rs_payment', 'ppd': 10}]},
    'place_room_service_order:5': {'action': 'place_room_service_order', 'known': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'guest_name': 'John Doe', 'amount': 18, 'payment_method': 'loyalty_points'}, 'conds': [{'c': 'checked_in'}, {'c': 'rs_payment', 'ppd': 10}]},
    'place_room_service_order:6': {'action': 'place_room_service_order', 'known': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': [{'c': 'checked_in'}, {'c': 'rs_payment', 'ppd': 10}]},
    'place_room_service_order:7': {'action': 'place_room_service_order', 'known': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'caesar_salad', 'quantity': 1}], 'amount': 15.0, 'guest_name': 'John Doe', 'payment_method': 'credit_card'}, 'conds': [{'c': 'checked_in'}, {'c': 'rs_payment', 'ppd': 10}]},
    'place_room_service_order:8': {'action': 'place_room_service_order', 'known': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 18.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': [{'c': 'checked_in'}, {'c': 'rs_payment', 'ppd': 10}, {'c': 'rs_count', 'n': 3}]},
    'place_room_service_order:9': {'action': 'place_room_service_order', 'known': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 11.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': [{'c': 'checked_in'}, {'c': 'rs_payment', 'ppd': 10}, {'c': 'rs_count', 'n': 3}]},
    'place_room_service_order:10': {'action': 'place_room_service_order', 'known': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'amount': 15.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': [{'c': 'checked_in'}, {'c': 'rs_payment', 'ppd': 10}, {'c': 'rs_count', 'n': 3}]},
    'place_room_service_order:11': {'action': 'place_room_service_order', 'known': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': [{'c': 'checked_in'}, {'c': 'rs_payment', 'ppd': 10}, {'c': 'rs_window', 'a': '8:00', 'b': '22:00'}]},
    'place_room_service_order:12': {'action': 'place_room_service_order', 'known': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': [{'c': 'checked_in'}, {'c': 'rs_payment', 'ppd': 10}, {'c': 'rs_window', 'a': '8:00', 'b': '22:00'}]},
    'place_room_service_order:13': {'action': 'place_room_service_order', 'known': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': [{'c': 'checked_in'}, {'c': 'rs_payment', 'ppd': 10}, {'c': 'rs_count', 'n': 3}, {'c': 'rs_window', 'a': '8:00', 'b': '22:00'}]},
    'place_room_service_order:14': {'action': 'place_room_service_order', 'known': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'coke', 'quantity': 2}], 'amount': 20.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': [{'c': 'checked_in'}, {'c': 'rs_payment', 'ppd': 10}, {'c': 'rs_count', 'n': 3}, {'c': 'rs_window', 'a': '8:00', 'b': '22:00'}]},
    'place_room_service_order:15': {'action': 'place_room_service_order', 'known': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': [{'c': 'checked_in'}, {'c': 'rs_payment', 'ppd': 10}, {'c': 'rs_count', 'n': 3}, {'c': 'rs_window', 'a': '8:00', 'b': '22:00'}]},
    'place_room_service_order:16': {'action': 'place_room_service_order', 'known': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': [{'c': 'checked_in'}, {'c': 'rs_payment', 'ppd': 10}, {'c': 'rs_count', 'n': 3}, {'c': 'rs_window', 'a': '08:00', 'b': '22:00'}]},
    'process_guest_checkin:0': {'action': 'process_guest_checkin', 'known': {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'conds': [{'c': 'confirmed_res'}, {'c': 'id_valid', 'types': ['driver_license', 'passport', 'state_id', 'military_id'], 'age': 18}]},
    'process_guest_checkin:1': {'action': 'process_guest_checkin', 'known': {'guest_name': 'Jane Smith', 'identification': {'type': 'library_card', 'birthday': '2010-08-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'conds': [{'c': 'confirmed_res'}, {'c': 'id_valid', 'types': ['driver_license', 'passport', 'state_id', 'military_id'], 'age': 18}]},
    'process_guest_checkin:2': {'action': 'process_guest_checkin', 'known': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-15'}}, 'conds': [{'c': 'confirmed_res'}, {'c': 'at_or_after', 't': '15:00'}]},
    'process_guest_checkin:3': {'action': 'process_guest_checkin', 'known': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-14'}}, 'conds': [{'c': 'confirmed_res'}, {'c': 'at_or_after', 't': '15:00'}]},
    'process_guest_checkin:4': {'action': 'process_guest_checkin', 'known': {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-04-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'conds': [{'c': 'confirmed_res'}, {'c': 'id_valid', 'types': ['driver_license', 'passport', 'state_id', 'military_id'], 'age': 18}, {'c': 'at_or_after', 't': '15:00'}]},
    'process_guest_checkin:5': {'action': 'process_guest_checkin', 'known': {'guest_name': 'Jane Smith', 'identification': {'type': 'student_id', 'birthday': '2008-10-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'conds': [{'c': 'confirmed_res'}, {'c': 'id_valid', 'types': ['driver_license', 'passport', 'state_id', 'military_id'], 'age': 18}, {'c': 'at_or_after', 't': '15:00'}]},
    'process_guest_checkin:6': {'action': 'process_guest_checkin', 'known': {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-12'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'conds': [{'c': 'confirmed_res'}, {'c': 'id_valid', 'types': ['driver_license', 'passport', 'state_id', 'military_id'], 'age': 18}, {'c': 'at_or_after', 't': '15:00'}]},
    'process_guest_checkout:0': {'action': 'process_guest_checkout', 'known': {'key_returned': True, 'guest_name': 'John Doe'}, 'conds': [{'c': 'checked_in'}]},
    'process_guest_checkout:1': {'action': 'process_guest_checkout', 'known': {'key_returned': True, 'guest_name': 'Sakana Inoue'}, 'conds': [{'c': 'checked_in'}]},
    'process_guest_checkout:2': {'action': 'process_guest_checkout', 'known': {'key_returned': True, 'guest_name': 'John Doe'}, 'conds': [{'c': 'checked_in'}, {'c': 'key_true'}]},
    'process_guest_checkout:3': {'action': 'process_guest_checkout', 'known': {'key_returned': False, 'guest_name': 'John Doe'}, 'conds': [{'c': 'checked_in'}, {'c': 'key_true'}]},
    'process_guest_checkout:4': {'action': 'process_guest_checkout', 'known': {'key_returned': True, 'guest_name': 'John Doe'}, 'conds': [{'c': 'checked_in'}, {'c': 'before', 't': '11:00'}]},
    'process_guest_checkout:5': {'action': 'process_guest_checkout', 'known': {'key_returned': True, 'guest_name': 'John Doe'}, 'conds': [{'c': 'checked_in'}, {'c': 'before', 't': '11:00'}]},
    'process_guest_checkout:6': {'action': 'process_guest_checkout', 'known': {'key_returned': True, 'guest_name': 'John Doe'}, 'conds': [{'c': 'checked_in'}, {'c': 'key_true'}, {'c': 'before', 't': '11:00'}]},
    'process_guest_checkout:7': {'action': 'process_guest_checkout', 'known': {'key_returned': False, 'guest_name': 'John Doe'}, 'conds': [{'c': 'checked_in'}, {'c': 'key_true'}, {'c': 'before', 't': '11:00'}]},
    'process_guest_checkout:8': {'action': 'process_guest_checkout', 'known': {'key_returned': True, 'guest_name': 'John Doe'}, 'conds': [{'c': 'checked_in'}, {'c': 'key_true'}, {'c': 'before', 't': '11:00'}]},
    'register_loyalty_member:0': {'action': 'register_loyalty_member', 'known': {'guest_name': 'Jane Smith'}, 'conds': [{'c': 'not_member'}]},
    'register_loyalty_member:1': {'action': 'register_loyalty_member', 'known': {'guest_name': 'Jane Smith'}, 'conds': [{'c': 'not_member'}]},
    'request_room_change:0': {'action': 'request_room_change', 'known': {'amount': 60.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'conds': [{'c': 'rc_fee'}]},
    'request_room_change:1': {'action': 'request_room_change', 'known': {'amount': 50.0, 'room_type': 'penthouse', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'conds': [{'c': 'rc_fee'}]},
    'request_room_change:2': {'action': 'request_room_change', 'known': {'amount': 50.0, 'room_type': 'suite', 'guest_name': 'Alex Turner', 'reason': 'upgrade'}, 'conds': [{'c': 'rc_fee'}]},
    'request_room_change:3': {'action': 'request_room_change', 'known': {'amount': 40.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'conds': [{'c': 'rc_fee'}]},
    'request_room_change:4': {'action': 'request_room_change', 'known': {'amount': 80, 'room_type': 'single', 'guest_name': 'John Doe', 'reason': 'noise'}, 'conds': [{'c': 'rc_fee'}]},
    'request_room_change:5': {'action': 'request_room_change', 'known': {'amount': 50, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'conds': [{'c': 'rc_fee'}]},
    'request_room_change:6': {'action': 'request_room_change', 'known': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}, 'conds': [{'c': 'rc_fee'}, {'c': 'rc_reason'}]},
    'request_room_change:7': {'action': 'request_room_change', 'known': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'early_checkout'}, 'conds': [{'c': 'rc_fee'}, {'c': 'rc_reason'}]},
    'request_room_change:8': {'action': 'request_room_change', 'known': {'amount': 160, 'room_type': 'suite', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'conds': [{'c': 'rc_fee'}, {'c': 'rc_count', 'n': 1}]},
    'request_room_change:9': {'action': 'request_room_change', 'known': {'amount': 60, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'conds': [{'c': 'rc_fee'}, {'c': 'rc_count', 'n': 1}]},
    'request_room_change:10': {'action': 'request_room_change', 'known': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}, 'conds': [{'c': 'rc_fee'}, {'c': 'rc_reason'}, {'c': 'rc_count', 'n': 1}]},
    'request_room_change:11': {'action': 'request_room_change', 'known': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 220.0, 'reason': 'personal_preference'}, 'conds': [{'c': 'rc_fee'}, {'c': 'rc_reason'}, {'c': 'rc_count', 'n': 1}]},
    'request_room_change:12': {'action': 'request_room_change', 'known': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}, 'conds': [{'c': 'rc_fee'}, {'c': 'rc_reason'}, {'c': 'rc_count', 'n': 1}]},
    'show_available_rooms:0': {'action': 'show_available_rooms', 'known': {}, 'conds': []},
}
