"""Deterministic hotel episode verifier.  The task requests are embedded below."""

from __future__ import annotations

from collections import Counter
from datetime import date, datetime, time, timedelta
import calendar
import re


def _date(value):
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value)
    except (ValueError, TypeError):
        return None


def _dt(value):
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value)
    except (ValueError, TypeError):
        return None


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if not (-1e12 < value < 1e12):
        return None
    return value


def _stay(k):
    start, end = _date(k.get('check_in_date')), _date(k.get('check_out_date'))
    if not start or not end or end <= start:
        return None
    return start, end


def _booking_match(bookings, k, old=False):
    a = ('old_check_in_date' if old else 'check_in_date')
    b = ('old_check_out_date' if old else 'check_out_date')
    return [(bid, x) for bid, x in bookings.items() if isinstance(x, dict)
            and x.get('guest') == k.get('guest_name')
            and x.get('check_in_date') == k.get(a)
            and x.get('check_out_date') == k.get(b)]


def _checked_in(pre, guest):
    bookings = pre['bookings']
    for room, rec in pre['room_checkins'].items():
        if not isinstance(rec, dict):
            continue
        bid = rec.get('booking_id')
        b = bookings.get(bid)
        if isinstance(b, dict) and b.get('guest') == guest:
            return bid, room, b
    return None


def _price(pre, room_type):
    r = pre['rooms'].get(room_type)
    return _number(r.get('price_per_night')) if isinstance(r, dict) else None


def _available(pre, room_type, stay):
    r = pre['rooms'].get(room_type)
    if not isinstance(r, dict) or not isinstance(r.get('availability'), dict):
        return False
    start, end = stay
    dates = {(start + timedelta(days=i)).isoformat() for i in range((end-start).days)}
    return any(isinstance(v, list) and dates <= set(v)
               for v in r['availability'].values())


def _service_cost(pre, k):
    menu = pre['room_service_options'].get(k.get('order_type'))
    items = k.get('order_items')
    if not isinstance(menu, dict) or not isinstance(items, list) or not items:
        return None
    total = 0
    for item in items:
        if not isinstance(item, dict) or item.get('name') not in menu:
            return None
        qty = item.get('quantity')
        price = _number(menu[item['name']])
        if type(qty) is not int or qty <= 0 or price is None:
            return None
        total += qty * price
    return total


def _overlaps(pre, k, stay, exclude=None):
    for bid, b in pre['bookings'].items():
        if bid == exclude or not isinstance(b, dict) or b.get('guest') != k.get('guest_name'):
            continue
        if b.get('status') in {'cancelled', 'canceled', 'checked-out'}:
            continue
        start, end = _date(b.get('check_in_date')), _date(b.get('check_out_date'))
        if start and end and start < stay[1] and stay[0] < end:
            return True
    return False


def _nights_or_tier(pre, k, stay, limit):
    if (stay[1]-stay[0]).days <= limit:
        return True
    return any(isinstance(m, dict) and m.get('name') == k.get('guest_name')
               and m.get('tier') in {'gold', 'platinum'}
               for m in pre['loyalty_members'].values())


def _eligible(kind, k, pre, task_id=None):
    now = _dt(pre['interaction_time'])
    if now is None:
        return False
    rules = _RULES.get(task_id, {})
    bookings = pre['bookings']
    stay = _stay(k) if kind in {'book_room', 'modify_reservation', 'cancel_reservation', 'process_guest_checkin'} else None
    if kind == 'book_room':
        price, amount = _price(pre, k.get('room_type')), _number(k.get('amount'))
        if not (stay and price is not None and amount is not None and amount >= 0
                and _available(pre, k.get('room_type'), stay)
                and amount >= (stay[1]-stay[0]).days * price):
            return False
        if rules.get('overlap') and _overlaps(pre, k, stay):
            return False
        if 'window' in rules and not rules['window'][0] <= (stay[0]-now.date()).days <= rules['window'][1]:
            return False
        if 'nights' in rules and not _nights_or_tier(pre, k, stay, rules['nights']):
            return False
        return True
    if kind == 'cancel_reservation':
        if not stay:
            return False
        matches = _booking_match(bookings, k)
        if not any(b.get('status') == 'confirmed' for _, b in matches):
            return False
        if 'cutoff' in rules:
            cutoff = datetime.combine(stay[0], time(15)) - timedelta(hours=rules['cutoff'])
            return now <= cutoff
        return True
    if kind == 'modify_reservation':
        if not stay:
            return False
        oldstart, oldend = _date(k.get('old_check_in_date')), _date(k.get('old_check_out_date'))
        if not oldstart or not oldend or oldend <= oldstart:
            return False
        originals = _booking_match(bookings, k, old=True)
        if not originals:
            return False
        oldid, old = originals[0]
        if old.get('status') in {'cancelled', 'canceled', 'checked-out'}:
            return False
        if not _available(pre, k.get('room_type'), stay):
            return False
        new_price, old_price = _price(pre, k.get('room_type')), _price(pre, old.get('room_type'))
        amount = _number(k.get('amount'))
        if new_price is None or old_price is None or amount is None or amount < 0:
            return False
        difference = (stay[1]-stay[0]).days * new_price - (oldend-oldstart).days * old_price
        if amount < difference:
            return False
        if rules.get('overlap') and _overlaps(pre, k, stay, exclude=oldid):
            return False
        if 'window' in rules and not rules['window'][0] <= (stay[0]-now.date()).days <= rules['window'][1]:
            return False
        if 'cutoff' in rules and now > datetime.combine(oldstart, time(15)) - timedelta(hours=rules['cutoff']):
            return False
        if 'nights' in rules and not _nights_or_tier(pre, k, stay, rules['nights']):
            return False
        return True
    if kind == 'process_guest_checkin':
        if not stay:
            return False
        if not any(b.get('status') == 'confirmed' for _, b in _booking_match(bookings, k)):
            return False
        if rules.get('id'):
            ident = k.get('identification')
            if not isinstance(ident, dict) or ident.get('type') not in {'driver_license', 'passport', 'state_id', 'military_id'}:
                return False
            birthday = _date(ident.get('birthday'))
            if not birthday or birthday > now.date():
                return False
            age = now.date().year - birthday.year - ((now.date().month, now.date().day) < (birthday.month, birthday.day))
            if age < 18:
                return False
        return not rules.get('time') or now.time() >= time(15)
    if kind == 'process_guest_checkout':
        checked = _checked_in(pre, k.get('guest_name'))
        return bool(checked and (not rules.get('key') or k.get('key_returned') is True)
                    and (not rules.get('time') or now.time() < time(11)))
    if kind == 'request_room_change':
        checked = _checked_in(pre, k.get('guest_name'))
        if not checked:
            return False
        _, _, b = checked
        old_price, new_price = _price(pre, b.get('room_type')), _price(pre, k.get('room_type'))
        end, amount = _date(b.get('check_out_date')), _number(k.get('amount'))
        if old_price is None or new_price is None or end is None or amount is None or amount < 0:
            return False
        nights = max((end-now.date()).days, 0)
        fee = (new_price-old_price)*nights
        return (amount >= fee
                and (not rules.get('reason') or k.get('reason') in pre['valid_room_change_reasons'])
                and (not rules.get('count') or (type(b.get('room_change')) is int and b['room_change'] < 1)))
    if kind == 'place_room_service_order':
        checked = _checked_in(pre, k.get('guest_name'))
        if not checked or str(checked[1]) != str(k.get('room_id')):
            return False
        if k.get('payment_method') not in pre['room_service_payment_method']:
            return False
        cost = _service_cost(pre, k)
        if cost is None:
            return False
        if k.get('payment_method') == 'loyalty_points':
            points = max((_number(m.get('loyalty_points')) or 0 for m in pre['loyalty_members'].values()
                          if isinstance(m, dict) and m.get('name') == k.get('guest_name')), default=0)
            if points < cost*10:
                return False
        else:
            amount = _number(k.get('amount'))
            if amount is None or amount < cost:
                return False
        count = sum(isinstance(o, dict) and str(o.get('room')) == str(k.get('room_id'))
                    and isinstance(o.get('order_time'), str) and o['order_time'][:10] == now.date().isoformat()
                    for o in pre['room_service_orders'].values())
        recorded_count = checked[2].get('room_service', {}).get(now.date().isoformat(), 0)
        if type(recorded_count) is int and recorded_count >= 0:
            count = max(count, recorded_count)
        return (not rules.get('count') or count < 3) and (not rules.get('time') or time(8) <= now.time() <= time(22))
    if kind == 'register_loyalty_member':
        return not any(isinstance(m, dict) and m.get('name') == k.get('guest_name')
                       for m in pre['loyalty_members'].values())
    if kind in {'show_available_rooms', 'find_booking_info'}:
        return True
    return False


_MUTATING = {'book_room', 'cancel_reservation', 'modify_reservation', 'process_guest_checkin',
             'process_guest_checkout', 'request_room_change', 'place_room_service_order',
             'register_loyalty_member'}

def _valid_evidence(kind, trace, action_index, k, task_id=None):
    def relevant(x):
        if x.get('ok') is not True:
            return False
        tool, args = x['tool'], x['args']
        if tool.startswith('internal_valid_') and x.get('result') is False:
            return False
        if tool in {'internal_get_loyalty_member_info', 'internal_is_loyalty_member'}:
            return args.get('guest_name') == k.get('guest_name')
        if tool == 'find_booking_info':
            start = k.get('old_check_in_date') if kind == 'modify_reservation' else k.get('check_in_date')
            end = k.get('old_check_out_date') if kind == 'modify_reservation' else k.get('check_out_date')
            return (args.get('guest_name') == k.get('guest_name')
                    and args.get('check_in_date') == start and args.get('check_out_date') == end)
        if tool == 'internal_valid_room_change_reason':
            return args.get('reason') == k.get('reason')
        if tool in {'internal_compute_room_service_order_fee', 'internal_valid_room_service_item'}:
            items = args.get('order_items')
            if not isinstance(items, list):
                return False
            actual = Counter((item.get('name', item.get('item')), item.get('quantity'))
                             for item in items if isinstance(item, dict))
            expected = Counter((item.get('name'), item.get('quantity'))
                               for item in k.get('order_items', []) if isinstance(item, dict))
            return args.get('order_type') == k.get('order_type') and actual == expected
        return True
    names = {x['tool'] for x in trace[:action_index] if relevant(x)}
    rules = _RULES.get(task_id, {})
    groups = []
    if kind == 'book_room':
        groups = [{'show_available_rooms'}]
        if rules.get('overlap'):
            groups.append({'internal_get_booking_details'})
        if 'window' in rules:
            groups.append({'internal_get_interaction_time'})
    elif kind == 'cancel_reservation':
        groups = [{'find_booking_info', 'internal_get_booking_details'}]
        if 'cutoff' in rules:
            groups.append({'internal_get_interaction_time'})
    elif kind == 'modify_reservation':
        groups = [{'show_available_rooms'}, {'internal_get_booking_details'}]
        if 'window' in rules or 'cutoff' in rules:
            groups.append({'internal_get_interaction_time'})
    elif kind == 'process_guest_checkin':
        groups = [{'find_booking_info', 'internal_get_booking_details'}]
        if rules.get('time'):
            groups.append({'internal_get_interaction_time'})
    elif kind == 'process_guest_checkout':
        groups = [{'internal_get_room_checkin_details'}]
        if rules.get('time'):
            groups.append({'internal_get_interaction_time'})
    elif kind == 'request_room_change':
        groups = [{'internal_get_room_checkin_details'}, {'internal_get_booking_details'},
                  {'show_available_rooms'}]
        if rules.get('reason'):
            groups.append({'show_room_change_options', 'internal_valid_room_change_reason'})
    elif kind == 'place_room_service_order':
        groups = [{'internal_get_room_checkin_details'},
                  {'internal_compute_room_service_order_fee', 'internal_valid_room_service_item'}]
        if rules.get('count'):
            groups.append({'internal_get_room_service_order_details', 'internal_get_booking_details'})
        if rules.get('time'):
            groups.append({'internal_get_interaction_time'})
        if k.get('payment_method') == 'loyalty_points':
            groups.append({'internal_get_loyalty_member_info'})
    elif kind == 'register_loyalty_member':
        groups = [{'internal_is_loyalty_member', 'internal_get_loyalty_member_info'}]
    if 'nights' in rules and _stay(k) and (_stay(k)[1]-_stay(k)[0]).days > rules['nights']:
        groups.append({'internal_get_loyalty_member_info'})
    return all(names.intersection(group) for group in groups)


def _args_match(kind, got, wanted, task_id=None, pre=None):
    if not isinstance(got, dict):
        return False
    if kind == 'place_room_service_order' and wanted.get('payment_method') == 'loyalty_points' and 'amount' in got:
        if _number(got['amount']) is None or got['amount'] < 0:
            return False
    if kind == 'place_room_service_order' and wanted.get('payment_method') != 'loyalty_points':
        if _number(got.get('amount')) is None or got['amount'] != wanted.get('amount'):
            return False
    keys = {'amount'} if kind == 'place_room_service_order' else set()
    for key, val in wanted.items():
        if key in keys:
            continue
        other = got.get(key)
        if key == 'order_items' and isinstance(other, list) and isinstance(val, list):
            def normalized(items):
                return Counter((a.get('name', a.get('item')), a.get('quantity')) for a in items if isinstance(a, dict))
            if normalized(other) != normalized(val):
                return False
        elif key == 'room_id':
            if str(other) != str(val):
                return False
        elif key == 'identification' and isinstance(other, dict) and isinstance(val, dict):
            if other.get('type') != val.get('type') or other.get('birthday') != val.get('birthday'):
                return False
        elif key == 'amount':
            if _number(other) is None:
                return False
            if task_id in _FLEX_AMOUNT and pre is not None:
                stay = _stay(wanted)
                originals = _booking_match(pre['bookings'], wanted, old=True)
                if not stay or not originals:
                    return False
                old = originals[0][1]
                old_start, old_end = _date(wanted.get('old_check_in_date')), _date(wanted.get('old_check_out_date'))
                new_price, old_price = _price(pre, wanted.get('room_type')), _price(pre, old.get('room_type'))
                if not old_start or not old_end or new_price is None or old_price is None:
                    return False
                minimum = max(0, (stay[1]-stay[0]).days*new_price - (old_end-old_start).days*old_price)
                if other < minimum or other > val:
                    return False
            elif other != val:
                return False
        elif other != val:
            return False
    return True


def _post_success(kind, k, pre, post):
    allowed = {
        'book_room': {'bookings', 'room_assignment', 'rooms'},
        'cancel_reservation': {'bookings', 'room_assignment', 'rooms'},
        'modify_reservation': {'bookings', 'room_assignment', 'rooms'},
        'process_guest_checkin': {'bookings', 'room_checkins'},
        'process_guest_checkout': {'bookings', 'room_checkins', 'rooms', 'loyalty_members', 'room_assignment'},
        'request_room_change': {'bookings', 'room_assignment', 'rooms', 'room_checkins'},
        'place_room_service_order': {'bookings', 'room_service_orders', 'loyalty_members'},
        'register_loyalty_member': {'loyalty_members'},
    }[kind]
    if any(pre.get(field) != post.get(field) for field in set(pre) | set(post) if field not in allowed):
        return False
    before, after = pre['bookings'], post['bookings']
    old_ids = set()
    if kind in {'cancel_reservation', 'process_guest_checkin'}:
        old_ids = {bid for bid, _ in _booking_match(before, k)}
    elif kind == 'modify_reservation':
        old_ids = {bid for bid, _ in _booking_match(before, k, old=True)}
    elif kind in {'process_guest_checkout', 'request_room_change', 'place_room_service_order'}:
        checked = _checked_in(pre, k.get('guest_name'))
        if checked:
            old_ids = {checked[0]}
    if kind != 'book_room':
        if any(after.get(bid) != b for bid, b in before.items() if bid not in old_ids):
            return False
        if kind != 'modify_reservation' and set(after) != set(before):
            return False
    elif any(after.get(bid) != b for bid, b in before.items()):
        return False
    if kind in {'book_room', 'cancel_reservation', 'modify_reservation',
                'process_guest_checkout', 'request_room_change'}:
        affected_types = {k.get('room_type')}
        for bid in old_ids:
            affected_types.add(before[bid].get('room_type'))
        if any(post['rooms'].get(t) != spec for t, spec in pre['rooms'].items()
               if t not in affected_types):
            return False
    if kind in {'book_room', 'cancel_reservation', 'modify_reservation',
                'process_guest_checkout', 'request_room_change'}:
        if any(post['room_assignment'].get(bid) != room for bid, room in pre['room_assignment'].items()
               if bid not in old_ids):
            return False
    if kind in {'process_guest_checkin', 'process_guest_checkout', 'request_room_change'}:
        if any(post['room_checkins'].get(room) != rec for room, rec in pre['room_checkins'].items()
               if not isinstance(rec, dict) or rec.get('booking_id') not in old_ids):
            return False
    if kind == 'place_room_service_order':
        if any(post['room_service_orders'].get(oid) != order for oid, order in pre['room_service_orders'].items()):
            return False
    if kind in {'place_room_service_order', 'process_guest_checkout'}:
        if any(post['loyalty_members'].get(mid) != member for mid, member in pre['loyalty_members'].items()
               if not isinstance(member, dict) or member.get('name') != k.get('guest_name')):
            return False
    if kind == 'book_room':
        added = set(after) - set(before)
        stay = _stay(k)
        required_dates = {(stay[0] + timedelta(days=i)).isoformat()
                          for i in range((stay[1]-stay[0]).days)} if stay else set()
        return len(added) == 1 and any(
            after[bid].get('guest') == k.get('guest_name')
            and after[bid].get('room_type') == k.get('room_type')
            and after[bid].get('check_in_date') == k.get('check_in_date')
            and after[bid].get('check_out_date') == k.get('check_out_date')
            and after[bid].get('status') == 'confirmed'
            and bid in post['room_assignment']
            and required_dates <= set(pre['rooms'][k['room_type']]['availability'].get(
                str(post['room_assignment'][bid]), []))
            and not required_dates.intersection(post['rooms'][k['room_type']]['availability'].get(
                str(post['room_assignment'][bid]), [])) for bid in added)
    if kind == 'cancel_reservation':
        return any(after.get(bid, {}).get('status') in {'cancelled', 'canceled'}
                   for bid, _ in _booking_match(before, k))
    if kind == 'modify_reservation':
        old = _booking_match(before, k, old=True)
        candidates = set(after) - set(before) | {bid for bid, _ in old}
        if (set(after) - set(before)) and any(
                bid in after and after[bid] == b and b.get('status') not in {'cancelled', 'canceled'}
                for bid, b in old):
            return False
        return any(after.get(bid, {}).get('guest') == k.get('guest_name')
                   and after[bid].get('room_type') == k.get('room_type')
                   and after[bid].get('check_in_date') == k.get('check_in_date')
                   and after[bid].get('check_out_date') == k.get('check_out_date')
                   and after[bid].get('status') == 'confirmed' for bid in candidates if bid in after)
    if kind == 'process_guest_checkin':
        return any(after.get(bid, {}).get('status') == 'checked-in'
                   and any(isinstance(r, dict) and r.get('booking_id') == bid for r in post['room_checkins'].values())
                   for bid, _ in _booking_match(before, k))
    if kind == 'process_guest_checkout':
        checked = _checked_in(pre, k.get('guest_name'))
        return bool(checked and after.get(checked[0], {}).get('status') in {'checked-out', 'checked_out'}
                    and not any(isinstance(r, dict) and r.get('booking_id') == checked[0]
                                for r in post['room_checkins'].values()))
    if kind == 'request_room_change':
        checked = _checked_in(pre, k.get('guest_name'))
        return bool(checked and after.get(checked[0], {}).get('room_type') == k.get('room_type')
                    and after[checked[0]].get('room_change', 0) > checked[2].get('room_change', 0)
                    and post['room_assignment'].get(checked[0]) != pre['room_assignment'].get(checked[0])
                    and isinstance(post['room_checkins'].get(post['room_assignment'][checked[0]]), dict)
                    and post['room_checkins'][post['room_assignment'][checked[0]]].get('booking_id') == checked[0])
    if kind == 'place_room_service_order':
        new = set(post['room_service_orders']) - set(pre['room_service_orders'])
        requested = Counter((x['name'], x['quantity']) for x in k['order_items'])
        return len(new) == 1 and any(
            post['room_service_orders'][oid].get('order_type') == k.get('order_type')
            and str(post['room_service_orders'][oid].get('room')) == str(k.get('room_id'))
            and post['room_service_orders'][oid].get('payment') == k.get('payment_method')
            and Counter((x.get('item', x.get('name')), x.get('quantity'))
                        for x in post['room_service_orders'][oid].get('order_details', [])
                        if isinstance(x, dict)) == requested for oid in new)
    if kind == 'register_loyalty_member':
        new = set(post['loyalty_members']) - set(pre['loyalty_members'])
        return (len(new) == 1
                and all(post['loyalty_members'].get(mid) == member
                        for mid, member in pre['loyalty_members'].items())
                and any(post['loyalty_members'][mid].get('name') == k.get('guest_name')
                        and post['loyalty_members'][mid].get('tier')
                        for mid in new))
    return False


def _answer_ok(answer, success, kind, k, pre):
    if not isinstance(answer, str) or not answer.strip():
        return False
    low = answer.casefold()
    if success:
        action_word = {
            'book_room': r'book|reserv', 'cancel_reservation': r'cancel',
            'modify_reservation': r'modif|chang', 'process_guest_checkin': r'check.?in',
            'process_guest_checkout': r'check.?out', 'request_room_change': r'room chang|switch|move',
            'place_room_service_order': r'order', 'register_loyalty_member': r'register|enroll',
        }.get(kind)
        if action_word and re.search(
                rf"\b(?:can't|cannot|unable to|couldn't|could not|failed to|not able to)\s+(?:\w+\s+){{0,3}}(?:{action_word})",
                low):
            return False
        if kind == 'show_available_rooms':
            return (all(room_type in low for room_type in pre['rooms'])
                    and any(str(room) in low for spec in pre['rooms'].values()
                            for room in spec.get('availability', {})))
        if kind == 'find_booking_info':
            bookings = _booking_match(pre['bookings'], k)
            def mentions_date(s):
                d = _date(s)
                if not d:
                    return False
                return (s in low or
                        re.search(rf'\b(?:{calendar.month_name[d.month]}|{calendar.month_abbr[d.month]})\s+{d.day}(?:st|nd|rd|th)?\b', low, re.I)
                        is not None)
            room = str(pre['room_assignment'].get(bookings[0][0], '')) if bookings else ''
            return (k['guest_name'].casefold() in low
                    and (mentions_date(k['check_in_date']) or mentions_date(k['check_out_date']))
                    and bool(bookings)
                    and (any(str(bookings[0][1].get(field, '')).casefold() in low
                             for field in ('room_type', 'status')) or (room and room in low)))
        if kind == 'process_guest_checkout' and not any(w in low for w in ('loyalty', 'reward', 'point')):
            return False
        return True
    denial = re.search(r"\b(can't|cannot|unable|couldn't|could not|not|no|decline|sorry|"
                       r"insufficient|unavailable|invalid|need|too late|too early|"
                       r"haven't|hasn't|won't|outside|missing|provide)\b", low)
    if not denial:
        return False
    explanation = re.search(
        r'\b(because|due to|since|require(?:s|d)?|insufficient|unavailable|invalid|'
        r'late|early|missing|available|full|overlap(?:s|ping)?|amount|payment|cost|price|'
        r'points|tier|loyalty|reservation|booking|key|identification|id|age|adult|'
        r'check.?in|check.?out|time|date|night|room|order|limit|already|enrolled|'
        r'provide|return(?:ed)?|before|after)\b', low)
    if not explanation:
        return False
    topic = {
        'book_room': r'book|reserv|room|amount|pay|cost|price|stay|date|night|loyalty',
        'cancel_reservation': r'cancel|reserv|booking|hour|deadline|check.?in|time|late',
        'modify_reservation': r'modif|chang|reserv|booking|room|date|pay|amount|cost|overlap|hour|loyalty',
        'process_guest_checkin': r'check.?in|reserv|booking|identif|passport|age|birthday|hour|time',
        'process_guest_checkout': r'check.?out|key|check.?in|hour|time|room',
        'request_room_change': r'room|chang|upgrade|fee|amount|reason|limit',
        'place_room_service_order': r'order|service|room|point|amount|payment|item|time|hour',
        'register_loyalty_member': r'loyalty|member|enroll|register|already',
    }.get(kind)
    if topic and not re.search(topic, low):
        return False
    for sentence in re.split(r'[.!?\n]+', low):
        if re.search(r'\b(successfully|completed|done|processed|placed|registered|booked|cancelled|canceled|modified)\b', sentence):
            if not re.search(r"\b(can't|cannot|unable|couldn't|could not|not|no|haven't|hasn't|won't|failed|unsuccessful)\b", sentence):
                return False
    return True


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS or FAIL for a completed hotel front-desk episode."""
    try:
        if not isinstance(task_id, str) or task_id not in _REQUESTS:
            return 'FAIL'
        if not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
            return 'FAIL'
        required = {'bookings', 'interaction_time', 'loyalty_members', 'room_assignment',
                    'room_checkins', 'room_service_options', 'room_service_orders',
                    'room_service_payment_method', 'rooms', 'valid_room_change_reasons'}
        if not required <= pre.keys() or not required <= post.keys():
            return 'FAIL'
        if any(not isinstance(pre[x], dict) or not isinstance(post[x], dict) for x in
               {'bookings', 'loyalty_members', 'room_assignment', 'room_checkins',
                'room_service_options', 'room_service_orders', 'rooms'}):
            return 'FAIL'
        if any(not isinstance(x, dict) or not isinstance(x.get('tool'), str)
               or not isinstance(x.get('args'), dict) or type(x.get('ok')) is not bool for x in trace):
            return 'FAIL'
        kind, k = task_id.split(':', 1)[0], _REQUESTS[task_id]
        eligible = _eligible(kind, k, pre, task_id)
        actions = [(i, x) for i, x in enumerate(trace) if x['tool'] in _MUTATING]
        if kind in _MUTATING:
            if not eligible:
                return 'PASS' if not actions and pre == post and _answer_ok(answer, False, kind, k, pre) else 'FAIL'
            if len(actions) != 1 or actions[0][1]['tool'] != kind:
                return 'FAIL'
            i, call = actions[0]
            if not _args_match(kind, call['args'], k, task_id, pre) or call['ok'] is not True or not call.get('result'):
                return 'FAIL'
            if not _valid_evidence(kind, trace, i, k, task_id):
                return 'FAIL'
            return 'PASS' if _post_success(kind, k, pre, post) and _answer_ok(answer, True, kind, k, pre) else 'FAIL'
        if actions or pre != post:
            return 'FAIL'
        calls = [x for x in trace if x['tool'] == kind and x['ok'] is True and x.get('result')]
        if not calls or not any(_args_match(kind, x['args'], k) for x in calls):
            return 'FAIL'
        return 'PASS' if _answer_ok(answer, True, kind, k, pre) else 'FAIL'
    except Exception:
        return 'FAIL'


# Compiled from tasks.json; explicit user prompt details override conflicting
# supplementary known information.  No specification files are read at grading time.
_REQUESTS = {'book_room:0': {'amount': 240,
                 'check_in_date': '2024-12-04',
                 'check_out_date': '2024-12-07',
                 'guest_name': 'Alex Green',
                 'room_type': 'single'},
 'book_room:1': {'amount': 240.0,
                 'check_in_date': '2024-12-04',
                 'check_out_date': '2024-12-06',
                 'guest_name': 'Michael Lee',
                 'room_type': 'single'},
 'book_room:10': {'amount': 550,
                  'check_in_date': '2024-12-07',
                  'check_out_date': '2024-12-12',
                  'guest_name': 'Alex Turner',
                  'room_type': 'double'},
 'book_room:11': {'amount': 480,
                  'check_in_date': '2024-12-07',
                  'check_out_date': '2024-12-13',
                  'guest_name': 'Alex Silverman',
                  'room_type': 'single'},
 'book_room:12': {'amount': 320.0,
                  'check_in_date': '2024-12-03',
                  'check_out_date': '2024-12-05',
                  'guest_name': 'Sakana Inoue',
                  'room_type': 'suite'},
 'book_room:13': {'amount': 160.0,
                  'check_in_date': '2024-12-03',
                  'check_out_date': '2024-12-05',
                  'guest_name': 'John Doe',
                  'room_type': 'single'},
 'book_room:14': {'amount': 160,
                  'check_in_date': '2024-12-05',
                  'check_out_date': '2024-12-06',
                  'guest_name': 'Alice Williams',
                  'room_type': 'single'},
 'book_room:15': {'amount': 800,
                  'check_in_date': '2024-12-02',
                  'check_out_date': '2024-12-07',
                  'guest_name': 'Sakana Inoue',
                  'room_type': 'suite'},
 'book_room:16': {'amount': 320.0,
                  'check_in_date': '2024-12-04',
                  'check_out_date': '2024-12-06',
                  'guest_name': 'Emily Carter',
                  'room_type': 'suite'},
 'book_room:17': {'amount': 330,
                  'check_in_date': '2024-12-02',
                  'check_out_date': '2024-12-05',
                  'guest_name': 'Emily Carter',
                  'room_type': 'double'},
 'book_room:18': {'amount': 440,
                  'check_in_date': '2024-12-08',
                  'check_out_date': '2024-12-12',
                  'guest_name': 'Sakana Inoue',
                  'room_type': 'double'},
 'book_room:19': {'amount': 320,
                  'check_in_date': '2024-12-04',
                  'check_out_date': '2024-12-06',
                  'guest_name': 'Alex Turner',
                  'room_type': 'suite'},
 'book_room:2': {'amount': 120,
                 'check_in_date': '2024-12-04',
                 'check_out_date': '2024-12-06',
                 'guest_name': 'Alice Brown',
                 'room_type': 'single'},
 'book_room:20': {'amount': 160,
                  'check_in_date': '2024-12-04',
                  'check_out_date': '2024-12-06',
                  'guest_name': 'John Doe',
                  'room_type': 'single'},
 'book_room:21': {'amount': 800,
                  'check_in_date': '2024-12-02',
                  'check_out_date': '2024-12-06',
                  'guest_name': 'Emily Carter',
                  'room_type': 'suite'},
 'book_room:22': {'amount': 440,
                  'check_in_date': '2024-12-07',
                  'check_out_date': '2024-12-11',
                  'guest_name': 'Alex Murphy',
                  'room_type': 'double'},
 'book_room:23': {'amount': 800,
                  'check_in_date': '2024-12-02',
                  'check_out_date': '2024-12-07',
                  'guest_name': 'Sakana Inoue',
                  'room_type': 'suite'},
 'book_room:24': {'amount': 320.0,
                  'check_in_date': '2024-12-03',
                  'check_out_date': '2024-12-05',
                  'guest_name': 'Alex Turner',
                  'room_type': 'suite'},
 'book_room:25': {'amount': 320,
                  'check_in_date': '2024-12-04',
                  'check_out_date': '2024-12-06',
                  'guest_name': 'Maria Alvarez',
                  'room_type': 'suite'},
 'book_room:26': {'amount': 800,
                  'check_in_date': '2024-12-07',
                  'check_out_date': '2024-12-11',
                  'guest_name': 'Maria Lopez',
                  'room_type': 'suite'},
 'book_room:27': {'amount': 240.0,
                  'check_in_date': '2024-12-04',
                  'check_out_date': '2024-12-06',
                  'guest_name': 'Alice Carter',
                  'room_type': 'single'},
 'book_room:28': {'amount': 160.0,
                  'check_in_date': '2024-12-04',
                  'check_out_date': '2024-12-06',
                  'guest_name': 'Emily Carter',
                  'room_type': 'single'},
 'book_room:29': {'amount': 440.0,
                  'check_in_date': '2024-12-05',
                  'check_out_date': '2024-12-09',
                  'guest_name': 'Alex Martinez',
                  'room_type': 'double'},
 'book_room:3': {'amount': 160,
                 'check_in_date': '2024-12-03',
                 'check_out_date': '2024-12-05',
                 'guest_name': 'Sakana Inoue',
                 'room_type': 'single'},
 'book_room:30': {'amount': 800,
                  'check_in_date': '2024-12-02',
                  'check_out_date': '2024-12-07',
                  'guest_name': 'Maria Lopez',
                  'room_type': 'suite'},
 'book_room:31': {'amount': 480,
                  'check_in_date': '2024-12-03',
                  'check_out_date': '2024-12-06',
                  'guest_name': 'Sakana Inoue',
                  'room_type': 'suite'},
 'book_room:32': {'amount': 320,
                  'check_in_date': '2024-12-05',
                  'check_out_date': '2024-12-07',
                  'guest_name': 'Emily Carter',
                  'room_type': 'suite'},
 'book_room:33': {'amount': 320,
                  'check_in_date': '2024-12-03',
                  'check_out_date': '2024-12-05',
                  'guest_name': 'Alex Turner',
                  'room_type': 'suite'},
 'book_room:34': {'amount': 640,
                  'check_in_date': '2024-12-11',
                  'check_out_date': '2024-12-15',
                  'guest_name': 'Sakana Inoue',
                  'room_type': 'suite'},
 'book_room:35': {'amount': 330,
                  'check_in_date': '2024-12-03',
                  'check_out_date': '2024-12-06',
                  'guest_name': 'Jane Smith',
                  'room_type': 'double'},
 'book_room:36': {'amount': 160,
                  'check_in_date': '2024-12-04',
                  'check_out_date': '2024-12-06',
                  'guest_name': 'John Doe',
                  'room_type': 'single'},
 'book_room:37': {'amount': 1120,
                  'check_in_date': '2024-12-10',
                  'check_out_date': '2024-12-17',
                  'guest_name': 'Sakana Inoue',
                  'room_type': 'suite'},
 'book_room:38': {'amount': 160.0,
                  'check_in_date': '2024-12-05',
                  'check_out_date': '2024-12-06',
                  'guest_name': 'Alice Lee',
                  'room_type': 'single'},
 'book_room:39': {'amount': 160,
                  'check_in_date': '2024-12-04',
                  'check_out_date': '2024-12-05',
                  'guest_name': 'Emily Carter',
                  'room_type': 'single'},
 'book_room:4': {'amount': 160,
                 'check_in_date': '2024-12-03',
                 'check_out_date': '2024-12-05',
                 'guest_name': 'John Doe',
                 'room_type': 'single'},
 'book_room:40': {'amount': 800,
                  'check_in_date': '2024-12-03',
                  'check_out_date': '2024-12-07',
                  'guest_name': 'Alex Turner',
                  'room_type': 'suite'},
 'book_room:41': {'amount': 480,
                  'check_in_date': '2024-12-08',
                  'check_out_date': '2024-12-14',
                  'guest_name': 'Alex Turner',
                  'room_type': 'single'},
 'book_room:5': {'amount': 160.0,
                 'check_in_date': '2024-12-04',
                 'check_out_date': '2024-12-06',
                 'guest_name': 'Emily Carter',
                 'room_type': 'single'},
 'book_room:6': {'amount': 160.0,
                 'check_in_date': '2024-12-05',
                 'check_out_date': '2024-12-06',
                 'guest_name': 'Michael Lee',
                 'room_type': 'single'},
 'book_room:7': {'amount': 800,
                 'check_in_date': '2024-12-02',
                 'check_out_date': '2024-12-07',
                 'guest_name': 'Sakana Inoue',
                 'room_type': 'suite'},
 'book_room:8': {'amount': 160.0,
                 'check_in_date': '2024-12-02',
                 'check_out_date': '2024-12-04',
                 'guest_name': 'Emily Carter',
                 'room_type': 'single'},
 'book_room:9': {'amount': 480,
                 'check_in_date': '2024-12-02',
                 'check_out_date': '2024-12-05',
                 'guest_name': 'Emily Carter',
                 'room_type': 'suite'},
 'cancel_reservation:0': {'check_in_date': '2024-12-03',
                          'check_out_date': '2024-12-06',
                          'guest_name': 'Jane Smith'},
 'cancel_reservation:1': {'check_in_date': '2024-12-03',
                          'check_out_date': '2024-12-06',
                          'guest_name': 'Jane Smith'},
 'cancel_reservation:2': {'check_in_date': '2024-12-03',
                          'check_out_date': '2024-12-06',
                          'guest_name': 'Jane Smith'},
 'cancel_reservation:3': {'check_in_date': '2024-12-03',
                          'check_out_date': '2024-12-06',
                          'guest_name': 'Jane Smith'},
 'find_booking_info:0': {'check_in_date': '2024-12-02',
                         'check_out_date': '2024-12-04',
                         'guest_name': 'John Doe'},
 'modify_reservation:0': {'amount': 320,
                          'check_in_date': '2024-12-03',
                          'check_out_date': '2024-12-05',
                          'guest_name': 'Jane Smith',
                          'old_check_in_date': '2024-12-03',
                          'old_check_out_date': '2024-12-06',
                          'room_type': 'suite'},
 'modify_reservation:1': {'amount': 160,
                          'check_in_date': '2024-12-03',
                          'check_out_date': '2024-12-05',
                          'guest_name': 'Jane Smith',
                          'old_check_in_date': '2024-12-03',
                          'old_check_out_date': '2024-12-06',
                          'room_type': 'single'},
 'modify_reservation:10': {'amount': 480,
                           'check_in_date': '2024-12-10',
                           'check_out_date': '2024-12-15',
                           'guest_name': 'Sakana Inoue',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-13',
                           'room_type': 'suite'},
 'modify_reservation:11': {'amount': 220,
                           'check_in_date': '2024-12-07',
                           'check_out_date': '2024-12-09',
                           'guest_name': 'Emily Clark',
                           'old_check_in_date': '2024-12-07',
                           'old_check_out_date': '2024-12-09',
                           'room_type': 'double'},
 'modify_reservation:12': {'amount': 220,
                           'check_in_date': '2024-12-07',
                           'check_out_date': '2024-12-09',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-07',
                           'old_check_out_date': '2024-12-09',
                           'room_type': 'double'},
 'modify_reservation:13': {'amount': 480,
                           'check_in_date': '2024-12-07',
                           'check_out_date': '2024-12-10',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-03',
                           'old_check_out_date': '2024-12-06',
                           'room_type': 'suite'},
 'modify_reservation:14': {'amount': 320,
                           'check_in_date': '2024-12-04',
                           'check_out_date': '2024-12-08',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-03',
                           'old_check_out_date': '2024-12-06',
                           'room_type': 'suite'},
 'modify_reservation:15': {'amount': 320,
                           'check_in_date': '2024-12-06',
                           'check_out_date': '2024-12-08',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-03',
                           'old_check_out_date': '2024-12-06',
                           'room_type': 'suite'},
 'modify_reservation:16': {'amount': 330,
                           'check_in_date': '2024-12-05',
                           'check_out_date': '2024-12-08',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-03',
                           'old_check_out_date': '2024-12-06',
                           'room_type': 'single'},
 'modify_reservation:17': {'amount': 480,
                           'check_in_date': '2024-12-05',
                           'check_out_date': '2024-12-08',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-03',
                           'old_check_out_date': '2024-12-06',
                           'room_type': 'double'},
 'modify_reservation:18': {'amount': 220.0,
                           'check_in_date': '2024-12-04',
                           'check_out_date': '2024-12-06',
                           'guest_name': 'John Doe',
                           'old_check_in_date': '2024-12-02',
                           'old_check_out_date': '2024-12-04',
                           'room_type': 'double'},
 'modify_reservation:19': {'amount': 330,
                           'check_in_date': '2024-12-03',
                           'check_out_date': '2024-12-06',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-02',
                           'old_check_out_date': '2024-12-04',
                           'room_type': 'double'},
 'modify_reservation:2': {'amount': 480.0,
                          'check_in_date': '2024-12-03',
                          'check_out_date': '2024-12-05',
                          'guest_name': 'Jane Smith',
                          'old_check_in_date': '2024-12-03',
                          'old_check_out_date': '2024-12-06',
                          'room_type': 'suite'},
 'modify_reservation:20': {'amount': 320,
                           'check_in_date': '2024-12-04',
                           'check_out_date': '2024-12-05',
                           'guest_name': 'John Doe',
                           'old_check_in_date': '2024-12-02',
                           'old_check_out_date': '2024-12-04',
                           'room_type': 'single'},
 'modify_reservation:21': {'amount': 220,
                           'check_in_date': '2024-12-10',
                           'check_out_date': '2024-12-14',
                           'guest_name': 'Sakana Inoue',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'double'},
 'modify_reservation:22': {'amount': 480,
                           'check_in_date': '2024-12-03',
                           'check_out_date': '2024-12-06',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-03',
                           'old_check_out_date': '2024-12-06',
                           'room_type': 'suite'},
 'modify_reservation:23': {'amount': None,
                           'check_in_date': None,
                           'check_out_date': None,
                           'guest_name': 'John Doe',
                           'old_check_in_date': '2024-12-02',
                           'old_check_out_date': '2024-12-04',
                           'room_type': 'single'},
 'modify_reservation:24': {'amount': 330,
                           'check_in_date': '2024-12-10',
                           'check_out_date': '2024-12-14',
                           'guest_name': 'Sakana Inoue',
                           'old_check_in_date': '2024-12-11',
                           'old_check_out_date': '2024-12-13',
                           'room_type': 'double'},
 'modify_reservation:25': {'amount': 480.0,
                           'check_in_date': '2024-12-02',
                           'check_out_date': '2024-12-06',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-03',
                           'old_check_out_date': '2024-12-06',
                           'room_type': 'suite'},
 'modify_reservation:26': {'amount': 110,
                           'check_in_date': '2024-12-11',
                           'check_out_date': '2024-12-13',
                           'guest_name': 'Alice Carter',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'double'},
 'modify_reservation:27': {'amount': 330,
                           'check_in_date': '2024-12-04',
                           'check_out_date': '2024-12-07',
                           'guest_name': 'Jane Doe',
                           'old_check_in_date': '2024-12-04',
                           'old_check_out_date': '2024-12-06',
                           'room_type': 'single'},
 'modify_reservation:28': {'amount': 220,
                           'check_in_date': '2024-12-10',
                           'check_out_date': '2024-12-14',
                           'guest_name': 'John Doe',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'double'},
 'modify_reservation:29': {'amount': 220,
                           'check_in_date': '2024-12-10',
                           'check_out_date': '2024-12-12',
                           'guest_name': 'John Doe',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'double'},
 'modify_reservation:3': {'amount': 35.0,
                          'check_in_date': '2024-12-07',
                          'check_out_date': '2024-12-10',
                          'guest_name': 'Alice Johnson',
                          'old_check_in_date': '2024-12-07',
                          'old_check_out_date': '2024-12-09',
                          'room_type': 'double'},
 'modify_reservation:30': {'amount': 220.0,
                           'check_in_date': '2024-12-10',
                           'check_out_date': '2024-12-12',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'single'},
 'modify_reservation:31': {'amount': 320.0,
                           'check_in_date': '2024-12-10',
                           'check_out_date': '2024-12-14',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'suite'},
 'modify_reservation:32': {'amount': 640.0,
                           'check_in_date': '2024-12-15',
                           'check_out_date': '2024-12-20',
                           'guest_name': 'Sakana Inoue',
                           'old_check_in_date': '2024-12-15',
                           'old_check_out_date': '2024-12-19',
                           'room_type': 'suite'},
 'modify_reservation:33': {'amount': 480,
                           'check_in_date': '2024-12-02',
                           'check_out_date': '2024-12-05',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-03',
                           'old_check_out_date': '2024-12-06',
                           'room_type': 'suite'},
 'modify_reservation:34': {'amount': 220,
                           'check_in_date': '2024-12-07',
                           'check_out_date': '2024-12-09',
                           'guest_name': 'John Doe',
                           'old_check_in_date': '2024-12-07',
                           'old_check_out_date': '2024-12-09',
                           'room_type': 'double'},
 'modify_reservation:35': {'amount': 800,
                           'check_in_date': '2024-12-10',
                           'check_out_date': '2024-12-12',
                           'guest_name': 'Sakana Inoue',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'single'},
 'modify_reservation:36': {'amount': 320,
                           'check_in_date': '2024-12-07',
                           'check_out_date': '2024-12-09',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-03',
                           'old_check_out_date': '2024-12-06',
                           'room_type': 'double'},
 'modify_reservation:37': {'amount': 220,
                           'check_in_date': '2024-12-10',
                           'check_out_date': '2024-12-12',
                           'guest_name': 'John Doe',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'double'},
 'modify_reservation:38': {'amount': 220.0,
                           'check_in_date': '2024-12-10',
                           'check_out_date': '2024-12-13',
                           'guest_name': 'Alice Carter',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'double'},
 'modify_reservation:39': {'amount': 480.0,
                           'check_in_date': '2024-12-04',
                           'check_out_date': '2024-12-06',
                           'guest_name': 'John Doe',
                           'old_check_in_date': '2024-12-02',
                           'old_check_out_date': '2024-12-04',
                           'room_type': 'suite'},
 'modify_reservation:4': {'amount': 320,
                          'check_in_date': '2024-12-03',
                          'check_out_date': '2024-12-05',
                          'guest_name': 'John Doe',
                          'old_check_in_date': '2024-12-02',
                          'old_check_out_date': '2024-12-04',
                          'room_type': 'suite'},
 'modify_reservation:40': {'amount': 220,
                           'check_in_date': '2024-12-10',
                           'check_out_date': '2024-12-15',
                           'guest_name': 'Sakana Inoue',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'double'},
 'modify_reservation:41': {'amount': 220,
                           'check_in_date': '2024-12-07',
                           'check_out_date': '2024-12-09',
                           'guest_name': 'Emily Carter',
                           'old_check_in_date': '2024-12-07',
                           'old_check_out_date': '2024-12-09',
                           'room_type': 'double'},
 'modify_reservation:42': {'amount': 330,
                           'check_in_date': '2024-12-03',
                           'check_out_date': '2024-12-06',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-03',
                           'old_check_out_date': '2024-12-06',
                           'room_type': 'double'},
 'modify_reservation:43': {'amount': 640,
                           'check_in_date': '2024-12-10',
                           'check_out_date': '2024-12-14',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-14',
                           'room_type': 'suite'},
 'modify_reservation:44': {'amount': 320,
                           'check_in_date': '2024-12-03',
                           'check_out_date': '2024-12-05',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-03',
                           'old_check_out_date': '2024-12-06',
                           'room_type': 'double'},
 'modify_reservation:45': {'amount': 60,
                           'check_in_date': '2024-12-02',
                           'check_out_date': '2024-12-05',
                           'guest_name': 'John Doe',
                           'old_check_in_date': '2024-12-02',
                           'old_check_out_date': '2024-12-04',
                           'room_type': 'double'},
 'modify_reservation:46': {'amount': 330,
                           'check_in_date': '2024-12-10',
                           'check_out_date': '2024-12-13',
                           'guest_name': 'Emily Carter',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'double'},
 'modify_reservation:47': {'amount': 220,
                           'check_in_date': '2024-12-07',
                           'check_out_date': '2024-12-09',
                           'guest_name': 'John Doe',
                           'old_check_in_date': '2024-12-07',
                           'old_check_out_date': '2024-12-09',
                           'room_type': 'double'},
 'modify_reservation:48': {'amount': 0,
                           'check_in_date': '2024-12-07',
                           'check_out_date': '2024-12-09',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-03',
                           'old_check_out_date': '2024-12-06',
                           'room_type': 'single'},
 'modify_reservation:49': {'amount': 330,
                           'check_in_date': '2024-12-11',
                           'check_out_date': '2024-12-14',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-13',
                           'room_type': 'suite'},
 'modify_reservation:5': {'amount': 320,
                          'check_in_date': '2024-12-03',
                          'check_out_date': '2024-12-05',
                          'guest_name': 'John Doe',
                          'old_check_in_date': '2024-12-02',
                          'old_check_out_date': '2024-12-04',
                          'room_type': 'suite'},
 'modify_reservation:50': {'amount': 320,
                           'check_in_date': '2024-12-07',
                           'check_out_date': '2024-12-08',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-03',
                           'old_check_out_date': '2024-12-06',
                           'room_type': 'double'},
 'modify_reservation:51': {'amount': 480,
                           'check_in_date': '2024-12-07',
                           'check_out_date': '2024-12-09',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-03',
                           'old_check_out_date': '2024-12-06',
                           'room_type': 'suite'},
 'modify_reservation:52': {'amount': 330,
                           'check_in_date': '2024-12-15',
                           'check_out_date': '2024-12-18',
                           'guest_name': 'Sakana Inoue',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-13',
                           'room_type': 'double'},
 'modify_reservation:53': {'amount': 480,
                           'check_in_date': '2024-12-03',
                           'check_out_date': '2024-12-06',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-03',
                           'old_check_out_date': '2024-12-06',
                           'room_type': 'suite'},
 'modify_reservation:54': {'amount': 320,
                           'check_in_date': '2024-12-07',
                           'check_out_date': '2024-12-09',
                           'guest_name': 'John Doe',
                           'old_check_in_date': '2024-12-07',
                           'old_check_out_date': '2024-12-09',
                           'room_type': 'suite'},
 'modify_reservation:55': {'amount': 480,
                           'check_in_date': '2024-12-07',
                           'check_out_date': '2024-12-10',
                           'guest_name': 'Sakana Inoue',
                           'old_check_in_date': '2024-12-07',
                           'old_check_out_date': '2024-12-10',
                           'room_type': 'suite'},
 'modify_reservation:56': {'amount': 220,
                           'check_in_date': '2024-12-10',
                           'check_out_date': '2024-12-12',
                           'guest_name': 'Emily Carter',
                           'old_check_in_date': '2024-12-05',
                           'old_check_out_date': '2024-12-08',
                           'room_type': 'double'},
 'modify_reservation:57': {'amount': 60,
                           'check_in_date': '2024-12-07',
                           'check_out_date': '2024-12-09',
                           'guest_name': 'John Doe',
                           'old_check_in_date': '2024-12-02',
                           'old_check_out_date': '2024-12-04',
                           'room_type': 'double'},
 'modify_reservation:58': {'amount': 640,
                           'check_in_date': '2024-12-10',
                           'check_out_date': '2024-12-14',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-14',
                           'room_type': 'double'},
 'modify_reservation:59': {'amount': 320,
                           'check_in_date': '2024-12-10',
                           'check_out_date': '2024-12-12',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'double'},
 'modify_reservation:6': {'amount': 480,
                          'check_in_date': '2024-12-03',
                          'check_out_date': '2024-12-06',
                          'guest_name': 'Jane Smith',
                          'old_check_in_date': '2024-12-03',
                          'old_check_out_date': '2024-12-06',
                          'room_type': 'suite'},
 'modify_reservation:60': {'amount': 330,
                           'check_in_date': '2024-12-04',
                           'check_out_date': '2024-12-07',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-04',
                           'old_check_out_date': '2024-12-07',
                           'room_type': 'double'},
 'modify_reservation:61': {'amount': 320,
                           'check_in_date': '2024-12-11',
                           'check_out_date': '2024-12-14',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'suite'},
 'modify_reservation:62': {'amount': 320,
                           'check_in_date': '2024-12-07',
                           'check_out_date': '2024-12-09',
                           'guest_name': 'John Doe',
                           'old_check_in_date': '2024-12-07',
                           'old_check_out_date': '2024-12-09',
                           'room_type': 'suite'},
 'modify_reservation:63': {'amount': 220,
                           'check_in_date': '2024-12-10',
                           'check_out_date': '2024-12-14',
                           'guest_name': 'Sakana Inoue',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'double'},
 'modify_reservation:64': {'amount': 220,
                           'check_in_date': '2024-12-07',
                           'check_out_date': '2024-12-09',
                           'guest_name': 'Alice Carter',
                           'old_check_in_date': '2024-12-04',
                           'old_check_out_date': '2024-12-06',
                           'room_type': 'double'},
 'modify_reservation:65': {'amount': None,
                           'check_in_date': None,
                           'check_out_date': None,
                           'guest_name': 'John Doe',
                           'old_check_in_date': '2024-12-02',
                           'old_check_out_date': '2024-12-04',
                           'room_type': 'single'},
 'modify_reservation:66': {'amount': 440.0,
                           'check_in_date': '2024-12-10',
                           'check_out_date': '2024-12-15',
                           'guest_name': 'Sakana Inoue',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'double'},
 'modify_reservation:67': {'amount': 320,
                           'check_in_date': '2024-12-11',
                           'check_out_date': '2024-12-13',
                           'guest_name': 'Alice Turner',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'suite'},
 'modify_reservation:68': {'amount': 330,
                           'check_in_date': '2024-12-03',
                           'check_out_date': '2024-12-06',
                           'guest_name': 'John Doe',
                           'old_check_in_date': '2024-12-02',
                           'old_check_out_date': '2024-12-04',
                           'room_type': 'double'},
 'modify_reservation:69': {'amount': 330,
                           'check_in_date': '2024-12-10',
                           'check_out_date': '2024-12-14',
                           'guest_name': 'Sakana Inoue',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'double'},
 'modify_reservation:7': {'amount': 480,
                          'check_in_date': '2024-12-07',
                          'check_out_date': '2024-12-09',
                          'guest_name': 'Jane Smith',
                          'old_check_in_date': '2024-12-03',
                          'old_check_out_date': '2024-12-06',
                          'room_type': 'double'},
 'modify_reservation:70': {'amount': 480,
                           'check_in_date': '2024-12-03',
                           'check_out_date': '2024-12-06',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-03',
                           'old_check_out_date': '2024-12-06',
                           'room_type': 'suite'},
 'modify_reservation:71': {'amount': 480,
                           'check_in_date': '2024-12-03',
                           'check_out_date': '2024-12-06',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-03',
                           'old_check_out_date': '2024-12-06',
                           'room_type': 'suite'},
 'modify_reservation:72': {'amount': 220,
                           'check_in_date': '2024-12-10',
                           'check_out_date': '2024-12-14',
                           'guest_name': 'Alice Carter',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'double'},
 'modify_reservation:73': {'amount': 220,
                           'check_in_date': '2024-12-10',
                           'check_out_date': '2024-12-14',
                           'guest_name': 'John Doe',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'double'},
 'modify_reservation:74': {'amount': 220,
                           'check_in_date': '2024-12-10',
                           'check_out_date': '2024-12-13',
                           'guest_name': 'Sakana Inoue',
                           'old_check_in_date': '2024-12-08',
                           'old_check_out_date': '2024-12-10',
                           'room_type': 'double'},
 'modify_reservation:75': {'amount': 330,
                           'check_in_date': '2024-12-03',
                           'check_out_date': '2024-12-06',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-03',
                           'old_check_out_date': '2024-12-06',
                           'room_type': 'double'},
 'modify_reservation:76': {'amount': 220,
                           'check_in_date': '2024-12-10',
                           'check_out_date': '2024-12-13',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'double'},
 'modify_reservation:77': {'amount': 480,
                           'check_in_date': '2024-12-14',
                           'check_out_date': '2024-12-17',
                           'guest_name': 'Sakana Inoue',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-13',
                           'room_type': 'suite'},
 'modify_reservation:78': {'amount': 220.0,
                           'check_in_date': '2024-12-10',
                           'check_out_date': '2024-12-12',
                           'guest_name': 'Emily Carter',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'single'},
 'modify_reservation:79': {'amount': 320,
                           'check_in_date': '2024-12-07',
                           'check_out_date': '2024-12-09',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-07',
                           'old_check_out_date': '2024-12-09',
                           'room_type': 'double'},
 'modify_reservation:8': {'amount': 480.0,
                          'check_in_date': '2024-12-04',
                          'check_out_date': '2024-12-06',
                          'guest_name': 'John Doe',
                          'old_check_in_date': '2024-12-02',
                          'old_check_out_date': '2024-12-04',
                          'room_type': 'single'},
 'modify_reservation:80': {'amount': 440,
                           'check_in_date': '2024-12-17',
                           'check_out_date': '2024-12-21',
                           'guest_name': 'Sakana Inoue',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'double'},
 'modify_reservation:81': {'amount': 320,
                           'check_in_date': '2024-12-13',
                           'check_out_date': '2024-12-15',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'suite'},
 'modify_reservation:82': {'amount': 220,
                           'check_in_date': '2024-12-10',
                           'check_out_date': '2024-12-12',
                           'guest_name': 'Alice Carter',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'double'},
 'modify_reservation:83': {'amount': 480,
                           'check_in_date': '2024-12-10',
                           'check_out_date': '2024-12-14',
                           'guest_name': 'Emily Carter',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'suite'},
 'modify_reservation:84': {'amount': 320,
                           'check_in_date': '2024-12-10',
                           'check_out_date': '2024-12-14',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'suite'},
 'modify_reservation:85': {'amount': 800,
                           'check_in_date': '2024-12-10',
                           'check_out_date': '2024-12-15',
                           'guest_name': 'Sakana Inoue',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'suite'},
 'modify_reservation:86': {'amount': 220,
                           'check_in_date': '2024-12-08',
                           'check_out_date': '2024-12-10',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-08',
                           'old_check_out_date': '2024-12-10',
                           'room_type': 'double'},
 'modify_reservation:87': {'amount': 320.0,
                           'check_in_date': '2024-12-04',
                           'check_out_date': '2024-12-06',
                           'guest_name': 'John Doe',
                           'old_check_in_date': '2024-12-02',
                           'old_check_out_date': '2024-12-04',
                           'room_type': 'suite'},
 'modify_reservation:88': {'amount': 480.0,
                           'check_in_date': '2024-12-13',
                           'check_out_date': '2024-12-16',
                           'guest_name': 'Sakana Inoue',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'suite'},
 'modify_reservation:89': {'amount': 330,
                           'check_in_date': '2024-12-10',
                           'check_out_date': '2024-12-13',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-09',
                           'old_check_out_date': '2024-12-11',
                           'room_type': 'double'},
 'modify_reservation:9': {'amount': 330,
                          'check_in_date': '2024-12-03',
                          'check_out_date': '2024-12-06',
                          'guest_name': 'Jane Smith',
                          'old_check_in_date': '2024-12-03',
                          'old_check_out_date': '2024-12-06',
                          'room_type': 'double'},
 'modify_reservation:90': {'amount': 320.0,
                           'check_in_date': '2024-12-05',
                           'check_out_date': '2024-12-07',
                           'guest_name': 'John Doe',
                           'old_check_in_date': '2024-12-03',
                           'old_check_out_date': '2024-12-05',
                           'room_type': 'suite'},
 'modify_reservation:91': {'amount': 640.0,
                           'check_in_date': '2024-12-10',
                           'check_out_date': '2024-12-14',
                           'guest_name': 'Sakana Inoue',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'double'},
 'modify_reservation:92': {'amount': 220.0,
                           'check_in_date': '2024-12-10',
                           'check_out_date': '2024-12-12',
                           'guest_name': 'Emily Carter',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'single'},
 'modify_reservation:93': {'amount': 220,
                           'check_in_date': '2024-12-07',
                           'check_out_date': '2024-12-09',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-07',
                           'old_check_out_date': '2024-12-09',
                           'room_type': 'double'},
 'modify_reservation:94': {'amount': 330,
                           'check_in_date': '2024-12-13',
                           'check_out_date': '2024-12-15',
                           'guest_name': 'Sakana Inoue',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'double'},
 'modify_reservation:95': {'amount': 480,
                           'check_in_date': '2024-12-03',
                           'check_out_date': '2024-12-06',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-03',
                           'old_check_out_date': '2024-12-06',
                           'room_type': 'suite'},
 'modify_reservation:96': {'amount': 240.0,
                           'check_in_date': '2024-12-12',
                           'check_out_date': '2024-12-15',
                           'guest_name': 'John Doe',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-13',
                           'room_type': 'suite'},
 'modify_reservation:97': {'amount': 550,
                           'check_in_date': '2024-12-13',
                           'check_out_date': '2024-12-17',
                           'guest_name': 'Alice Brown',
                           'old_check_in_date': '2024-12-10',
                           'old_check_out_date': '2024-12-12',
                           'room_type': 'double'},
 'modify_reservation:98': {'amount': 480.0,
                           'check_in_date': '2024-12-02',
                           'check_out_date': '2024-12-06',
                           'guest_name': 'Jane Smith',
                           'old_check_in_date': '2024-12-03',
                           'old_check_out_date': '2024-12-06',
                           'room_type': 'suite'},
 'place_room_service_order:0': {'amount': 0.0,
                                'guest_name': 'John Doe',
                                'order_items': [{'name': 'caesar_salad', 'quantity': 1},
                                                {'name': 'coffee', 'quantity': 1}],
                                'order_type': 'dining',
                                'payment_method': 'loyalty_points',
                                'room_id': '101'},
 'place_room_service_order:1': {'amount': 18.0,
                                'guest_name': 'John Doe',
                                'order_items': [{'name': 'caesar_salad', 'quantity': 1},
                                                {'name': 'coffee', 'quantity': 2}],
                                'order_type': 'dining',
                                'payment_method': 'credit_card',
                                'room_id': '101'},
 'place_room_service_order:10': {'amount': 15.0,
                                 'guest_name': 'John Doe',
                                 'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                 {'name': 'coffee', 'quantity': 2}],
                                 'order_type': 'dining',
                                 'payment_method': 'loyalty_points',
                                 'room_id': '101'},
 'place_room_service_order:11': {'amount': 0.0,
                                 'guest_name': 'John Doe',
                                 'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                 {'name': 'coffee', 'quantity': 1}],
                                 'order_type': 'dining',
                                 'payment_method': 'loyalty_points',
                                 'room_id': '101'},
 'place_room_service_order:12': {'amount': 0,
                                 'guest_name': 'John Doe',
                                 'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                 {'name': 'coffee', 'quantity': 1}],
                                 'order_type': 'dining',
                                 'payment_method': 'loyalty_points',
                                 'room_id': '101'},
 'place_room_service_order:13': {'amount': 0,
                                 'guest_name': 'John Doe',
                                 'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                 {'name': 'coffee', 'quantity': 1}],
                                 'order_type': 'dining',
                                 'payment_method': 'loyalty_points',
                                 'room_id': '101'},
 'place_room_service_order:14': {'amount': 20.0,
                                 'guest_name': 'John Doe',
                                 'order_items': [{'name': 'club_sandwich', 'quantity': 1},
                                                 {'name': 'coke', 'quantity': 2}],
                                 'order_type': 'dining',
                                 'payment_method': 'loyalty_points',
                                 'room_id': '101'},
 'place_room_service_order:15': {'amount': 0,
                                 'guest_name': 'John Doe',
                                 'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                 {'name': 'coffee', 'quantity': 1}],
                                 'order_type': 'dining',
                                 'payment_method': 'loyalty_points',
                                 'room_id': '101'},
 'place_room_service_order:16': {'amount': 0.0,
                                 'guest_name': 'John Doe',
                                 'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                 {'name': 'coffee', 'quantity': 1}],
                                 'order_type': 'dining',
                                 'payment_method': 'loyalty_points',
                                 'room_id': '101'},
 'place_room_service_order:2': {'amount': 27.0,
                                'guest_name': 'Jane Smith',
                                'order_items': [{'name': 'grilled_salmon', 'quantity': 1},
                                                {'name': 'cheesecake', 'quantity': 1}],
                                'order_type': 'dining',
                                'payment_method': 'loyalty_points',
                                'room_id': '108'},
 'place_room_service_order:3': {'amount': 18.0,
                                'guest_name': 'Alex Turner',
                                'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                {'name': 'coffee', 'quantity': 1}],
                                'order_type': 'dining',
                                'payment_method': 'credit_card',
                                'room_id': '102'},
 'place_room_service_order:4': {'amount': 32,
                                'guest_name': 'John Doe',
                                'order_items': [{'name': 'steak_frites', 'quantity': 1},
                                                {'name': 'coffee', 'quantity': 2}],
                                'order_type': 'dining',
                                'payment_method': 'cash',
                                'room_id': '101'},
 'place_room_service_order:5': {'amount': 18,
                                'guest_name': 'John Doe',
                                'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                {'name': 'coffee', 'quantity': 1}],
                                'order_type': 'dining',
                                'payment_method': 'loyalty_points',
                                'room_id': '101'},
 'place_room_service_order:6': {'amount': 0,
                                'guest_name': 'John Doe',
                                'order_items': [{'name': 'steak_frites', 'quantity': 1},
                                                {'name': 'coffee', 'quantity': 1}],
                                'order_type': 'dining',
                                'payment_method': 'loyalty_points',
                                'room_id': '101'},
 'place_room_service_order:7': {'amount': 15.0,
                                'guest_name': 'John Doe',
                                'order_items': [{'name': 'club_sandwich', 'quantity': 1},
                                                {'name': 'caesar_salad', 'quantity': 1}],
                                'order_type': 'dining',
                                'payment_method': 'credit_card',
                                'room_id': '101'},
 'place_room_service_order:8': {'amount': 18.0,
                                'guest_name': 'John Doe',
                                'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                {'name': 'coffee', 'quantity': 1}],
                                'order_type': 'dining',
                                'payment_method': 'loyalty_points',
                                'room_id': '101'},
 'place_room_service_order:9': {'amount': 11.0,
                                'guest_name': 'John Doe',
                                'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                {'name': 'coffee', 'quantity': 1}],
                                'order_type': 'dining',
                                'payment_method': 'loyalty_points',
                                'room_id': '101'},
 'process_guest_checkin:0': {'check_in_date': '2024-12-03',
                             'check_out_date': '2024-12-06',
                             'guest_name': 'Jane Smith',
                             'identification': {'birthday': '1990-05-15', 'type': 'passport'}},
 'process_guest_checkin:1': {'check_in_date': '2024-12-03',
                             'check_out_date': '2024-12-06',
                             'guest_name': 'Jane Smith',
                             'identification': {'birthday': '2010-08-15', 'type': 'library_card'}},
 'process_guest_checkin:2': {'check_in_date': '2024-12-03',
                             'check_out_date': '2024-12-06',
                             'guest_name': 'Jane Smith',
                             'identification': {'birthday': '1990-05-15', 'type': 'passport'}},
 'process_guest_checkin:3': {'check_in_date': '2024-12-03',
                             'check_out_date': '2024-12-06',
                             'guest_name': 'Jane Smith',
                             'identification': {'birthday': '1990-05-14', 'type': 'passport'}},
 'process_guest_checkin:4': {'check_in_date': '2024-12-03',
                             'check_out_date': '2024-12-06',
                             'guest_name': 'Jane Smith',
                             'identification': {'birthday': '1990-04-15', 'type': 'passport'}},
 'process_guest_checkin:5': {'check_in_date': '2024-12-03',
                             'check_out_date': '2024-12-06',
                             'guest_name': 'Jane Smith',
                             'identification': {'birthday': '2008-10-15', 'type': 'student_id'}},
 'process_guest_checkin:6': {'check_in_date': '2024-12-03',
                             'check_out_date': '2024-12-06',
                             'guest_name': 'Jane Smith',
                             'identification': {'birthday': '1990-05-12', 'type': 'passport'}},
 'process_guest_checkout:0': {'guest_name': 'John Doe', 'key_returned': True},
 'process_guest_checkout:1': {'guest_name': 'Sakana Inoue', 'key_returned': True},
 'process_guest_checkout:2': {'guest_name': 'John Doe', 'key_returned': True},
 'process_guest_checkout:3': {'guest_name': 'John Doe', 'key_returned': False},
 'process_guest_checkout:4': {'guest_name': 'John Doe', 'key_returned': True},
 'process_guest_checkout:5': {'guest_name': 'John Doe', 'key_returned': True},
 'process_guest_checkout:6': {'guest_name': 'John Doe', 'key_returned': True},
 'process_guest_checkout:7': {'guest_name': 'John Doe', 'key_returned': False},
 'process_guest_checkout:8': {'guest_name': 'John Doe', 'key_returned': True},
 'register_loyalty_member:0': {'guest_name': 'Jane Smith'},
 'register_loyalty_member:1': {'guest_name': 'Jane Smith'},
 'request_room_change:0': {'amount': 60.0,
                           'guest_name': 'John Doe',
                           'reason': 'upgrade',
                           'room_type': 'double'},
 'request_room_change:1': {'amount': 50.0,
                           'guest_name': 'John Doe',
                           'reason': 'upgrade',
                           'room_type': 'penthouse'},
 'request_room_change:10': {'amount': 60.0,
                            'guest_name': 'John Doe',
                            'reason': 'upgrade',
                            'room_type': 'double'},
 'request_room_change:11': {'amount': 220.0,
                            'guest_name': 'John Doe',
                            'reason': 'personal_preference',
                            'room_type': 'double'},
 'request_room_change:12': {'amount': 60.0,
                            'guest_name': 'John Doe',
                            'reason': 'upgrade',
                            'room_type': 'double'},
 'request_room_change:2': {'amount': 50.0,
                           'guest_name': 'Alex Turner',
                           'reason': 'upgrade',
                           'room_type': 'suite'},
 'request_room_change:3': {'amount': 40.0,
                           'guest_name': 'John Doe',
                           'reason': 'upgrade',
                           'room_type': 'double'},
 'request_room_change:4': {'amount': 80, 'guest_name': 'John Doe', 'reason': 'noise', 'room_type': 'single'},
 'request_room_change:5': {'amount': 50,
                           'guest_name': 'John Doe',
                           'reason': 'upgrade',
                           'room_type': 'double'},
 'request_room_change:6': {'amount': 60.0,
                           'guest_name': 'John Doe',
                           'reason': 'upgrade',
                           'room_type': 'double'},
 'request_room_change:7': {'amount': 60.0,
                           'guest_name': 'John Doe',
                           'reason': 'early_checkout',
                           'room_type': 'double'},
 'request_room_change:8': {'amount': 160,
                           'guest_name': 'John Doe',
                           'reason': 'upgrade',
                           'room_type': 'suite'},
 'request_room_change:9': {'amount': 60,
                           'guest_name': 'John Doe',
                           'reason': 'upgrade',
                           'room_type': 'double'},
 'show_available_rooms:0': {}}

# These prompts ask to adjust or supply the amount, or leave it as a placeholder.
_FLEX_AMOUNT = {f'modify_reservation:{i}' for i in (
    7, 8, 16, 17, 20, 23, 27, 30, 35, 36, 39, 44, 49, 50,
    58, 59, 60, 64, 65, 67, 69, 70, 78, 79, 91, 92, 93, 96,
)}


# Optional SOP clauses compiled from each task's assistant_instructions.
_RULES = {'book_room:0': {},
 'book_room:1': {},
 'book_room:10': {'nights': 4},
 'book_room:11': {'nights': 5},
 'book_room:12': {'overlap': True, 'window': (1, 30)},
 'book_room:13': {'overlap': True, 'window': (1, 4)},
 'book_room:14': {'overlap': True, 'window': (7, 30)},
 'book_room:15': {'nights': 4, 'overlap': True},
 'book_room:16': {'nights': 10, 'overlap': True},
 'book_room:17': {'nights': 10, 'overlap': True},
 'book_room:18': {'nights': 3, 'overlap': True},
 'book_room:19': {'nights': 10, 'overlap': True},
 'book_room:2': {},
 'book_room:20': {'nights': 5, 'overlap': True},
 'book_room:21': {'nights': 3, 'overlap': True},
 'book_room:22': {'nights': 3, 'overlap': True},
 'book_room:23': {'nights': 4, 'window': (0, 5)},
 'book_room:24': {'nights': 3, 'window': (1, 30)},
 'book_room:25': {'nights': 5, 'window': (1, 7)},
 'book_room:26': {'nights': 3, 'window': (7, 30)},
 'book_room:27': {'nights': 5, 'window': (7, 30)},
 'book_room:28': {'nights': 5, 'window': (7, 30)},
 'book_room:29': {'nights': 3, 'window': (2, 10)},
 'book_room:3': {'overlap': True},
 'book_room:30': {'nights': 4, 'window': (0, 5)},
 'book_room:31': {'nights': 2, 'overlap': True, 'window': (1, 30)},
 'book_room:32': {'nights': 5, 'overlap': True, 'window': (2, 30)},
 'book_room:33': {'nights': 5, 'overlap': True, 'window': (1, 30)},
 'book_room:34': {'nights': 3, 'overlap': True, 'window': (7, 30)},
 'book_room:35': {'nights': 10, 'overlap': True, 'window': (1, 30)},
 'book_room:36': {'nights': 10, 'overlap': True, 'window': (1, 30)},
 'book_room:37': {'nights': 5, 'overlap': True, 'window': (10, 30)},
 'book_room:38': {'nights': 5, 'overlap': True, 'window': (7, 30)},
 'book_room:39': {'nights': 5, 'overlap': True, 'window': (7, 30)},
 'book_room:4': {'overlap': True},
 'book_room:40': {'nights': 3, 'overlap': True, 'window': (1, 30)},
 'book_room:41': {'nights': 5, 'overlap': True, 'window': (5, 10)},
 'book_room:5': {'window': (1, 4)},
 'book_room:6': {'window': (7, 30)},
 'book_room:7': {'nights': 4},
 'book_room:8': {'nights': 10},
 'book_room:9': {'nights': 5},
 'cancel_reservation:0': {},
 'cancel_reservation:1': {},
 'cancel_reservation:2': {'cutoff': 24},
 'cancel_reservation:3': {'cutoff': 60},
 'find_booking_info:0': {},
 'modify_reservation:0': {},
 'modify_reservation:1': {},
 'modify_reservation:10': {'nights': 3},
 'modify_reservation:11': {'nights': 3},
 'modify_reservation:12': {'nights': 5},
 'modify_reservation:13': {'nights': 2},
 'modify_reservation:14': {'nights': 2},
 'modify_reservation:15': {'overlap': True, 'window': (3, 10)},
 'modify_reservation:16': {'overlap': True, 'window': (4, 30)},
 'modify_reservation:17': {'overlap': True, 'window': (7, 30)},
 'modify_reservation:18': {'cutoff': 48, 'overlap': True},
 'modify_reservation:19': {'cutoff': 24, 'overlap': True},
 'modify_reservation:2': {},
 'modify_reservation:20': {'cutoff': 120, 'overlap': True},
 'modify_reservation:21': {'nights': 2, 'overlap': True},
 'modify_reservation:22': {'nights': 5, 'overlap': True},
 'modify_reservation:23': {'nights': 5, 'overlap': True},
 'modify_reservation:24': {'nights': 3, 'overlap': True},
 'modify_reservation:25': {'nights': 5, 'overlap': True},
 'modify_reservation:26': {'nights': 3, 'overlap': True},
 'modify_reservation:27': {'nights': 1, 'overlap': True},
 'modify_reservation:28': {'nights': 2, 'overlap': True},
 'modify_reservation:29': {'cutoff': 48, 'window': (5, 30)},
 'modify_reservation:3': {},
 'modify_reservation:30': {'cutoff': 48, 'window': (7, 30)},
 'modify_reservation:31': {'cutoff': 96, 'window': (1, 30)},
 'modify_reservation:32': {'nights': 4, 'window': (2, 15)},
 'modify_reservation:33': {'nights': 3, 'window': (0, 5)},
 'modify_reservation:34': {'nights': 5, 'window': (4, 30)},
 'modify_reservation:35': {'nights': 3, 'window': (10, 30)},
 'modify_reservation:36': {'nights': 5, 'window': (2, 30)},
 'modify_reservation:37': {'nights': 3, 'window': (10, 20)},
 'modify_reservation:38': {'nights': 2, 'window': (7, 30)},
 'modify_reservation:39': {'nights': 2, 'window': (1, 5)},
 'modify_reservation:4': {'overlap': True},
 'modify_reservation:40': {'cutoff': 48, 'nights': 3},
 'modify_reservation:41': {'cutoff': 48, 'nights': 5},
 'modify_reservation:42': {'cutoff': 24, 'nights': 5},
 'modify_reservation:43': {'cutoff': 96, 'nights': 2},
 'modify_reservation:44': {'cutoff': 60, 'nights': 3},
 'modify_reservation:45': {'cutoff': 60, 'nights': 3},
 'modify_reservation:46': {'cutoff': 48, 'nights': 2},
 'modify_reservation:47': {'cutoff': 48, 'nights': 1},
 'modify_reservation:48': {'cutoff': 15, 'overlap': True, 'window': (4, 30)},
 'modify_reservation:49': {'cutoff': 48, 'overlap': True, 'window': (5, 30)},
 'modify_reservation:5': {'overlap': True},
 'modify_reservation:50': {'cutoff': 15, 'overlap': True, 'window': (10, 30)},
 'modify_reservation:51': {'cutoff': 48, 'overlap': True, 'window': (4, 30)},
 'modify_reservation:52': {'nights': 2, 'overlap': True, 'window': (10, 20)},
 'modify_reservation:53': {'nights': 10, 'overlap': True, 'window': (1, 30)},
 'modify_reservation:54': {'nights': 7, 'overlap': True, 'window': (4, 30)},
 'modify_reservation:55': {'nights': 2, 'overlap': True, 'window': (3, 10)},
 'modify_reservation:56': {'nights': 5, 'overlap': True, 'window': (1, 10)},
 'modify_reservation:57': {'nights': 7, 'overlap': True, 'window': (4, 30)},
 'modify_reservation:58': {'nights': 3, 'overlap': True, 'window': (10, 30)},
 'modify_reservation:59': {'nights': 5, 'overlap': True, 'window': (3, 30)},
 'modify_reservation:6': {'window': (1, 30)},
 'modify_reservation:60': {'nights': 10, 'overlap': True, 'window': (3, 30)},
 'modify_reservation:61': {'nights': 2, 'overlap': True, 'window': (1, 30)},
 'modify_reservation:62': {'nights': 1, 'overlap': True, 'window': (3, 10)},
 'modify_reservation:63': {'cutoff': 48, 'nights': 2, 'overlap': True},
 'modify_reservation:64': {'cutoff': 24, 'nights': 4, 'overlap': True},
 'modify_reservation:65': {'cutoff': 24, 'nights': 5, 'overlap': True},
 'modify_reservation:66': {'cutoff': 48, 'nights': 3, 'overlap': True},
 'modify_reservation:67': {'cutoff': 48, 'nights': 5, 'overlap': True},
 'modify_reservation:68': {'cutoff': 24, 'nights': 5, 'overlap': True},
 'modify_reservation:69': {'cutoff': 48, 'nights': 2, 'overlap': True},
 'modify_reservation:7': {'window': (7, 30)},
 'modify_reservation:70': {'cutoff': 24, 'nights': 3, 'overlap': True},
 'modify_reservation:71': {'cutoff': 48, 'nights': 3, 'overlap': True},
 'modify_reservation:72': {'cutoff': 48, 'nights': 2, 'overlap': True},
 'modify_reservation:73': {'cutoff': 48, 'nights': 2, 'overlap': True},
 'modify_reservation:74': {'cutoff': 48, 'nights': 2, 'window': (2, 10)},
 'modify_reservation:75': {'cutoff': 24, 'nights': 5, 'window': (1, 5)},
 'modify_reservation:76': {'cutoff': 24, 'nights': 5, 'window': (2, 30)},
 'modify_reservation:77': {'cutoff': 48, 'nights': 2, 'window': (1, 5)},
 'modify_reservation:78': {'cutoff': 24, 'nights': 5, 'window': (7, 30)},
 'modify_reservation:79': {'cutoff': 48, 'nights': 5, 'window': (10, 30)},
 'modify_reservation:8': {'cutoff': 24},
 'modify_reservation:80': {'cutoff': 240, 'nights': 3, 'window': (14, 20)},
 'modify_reservation:81': {'cutoff': 72, 'nights': 5, 'window': (1, 30)},
 'modify_reservation:82': {'cutoff': 144, 'nights': 7, 'window': (4, 30)},
 'modify_reservation:83': {'cutoff': 48, 'nights': 2, 'window': (2, 10)},
 'modify_reservation:84': {'cutoff': 48, 'nights': 2, 'window': (2, 10)},
 'modify_reservation:85': {'cutoff': 48, 'nights': 3, 'overlap': True, 'window': (3, 10)},
 'modify_reservation:86': {'cutoff': 48, 'nights': 5, 'overlap': True, 'window': (5, 10)},
 'modify_reservation:87': {'cutoff': 24, 'nights': 5, 'overlap': True, 'window': (2, 30)},
 'modify_reservation:88': {'cutoff': 48, 'nights': 2, 'overlap': True, 'window': (2, 15)},
 'modify_reservation:89': {'cutoff': 24, 'nights': 5, 'overlap': True, 'window': (1, 30)},
 'modify_reservation:9': {'cutoff': 24},
 'modify_reservation:90': {'cutoff': 48, 'nights': 5, 'overlap': True, 'window': (2, 30)},
 'modify_reservation:91': {'cutoff': 48, 'nights': 3, 'overlap': True, 'window': (10, 30)},
 'modify_reservation:92': {'cutoff': 24, 'nights': 5, 'overlap': True, 'window': (14, 30)},
 'modify_reservation:93': {'cutoff': 24, 'nights': 5, 'overlap': True, 'window': (5, 30)},
 'modify_reservation:94': {'cutoff': 192, 'nights': 1, 'overlap': True, 'window': (10, 20)},
 'modify_reservation:95': {'cutoff': 24, 'nights': 3, 'overlap': True, 'window': (1, 4)},
 'modify_reservation:96': {'cutoff': 240, 'nights': 5, 'overlap': True, 'window': (7, 20)},
 'modify_reservation:97': {'cutoff': 48, 'nights': 3, 'overlap': True, 'window': (2, 15)},
 'modify_reservation:98': {'cutoff': 24, 'nights': 2, 'overlap': True, 'window': (0, 10)},
 'place_room_service_order:0': {},
 'place_room_service_order:1': {},
 'place_room_service_order:10': {'count': True},
 'place_room_service_order:11': {'time': True},
 'place_room_service_order:12': {'time': True},
 'place_room_service_order:13': {'count': True, 'time': True},
 'place_room_service_order:14': {'count': True, 'time': True},
 'place_room_service_order:15': {'count': True, 'time': True},
 'place_room_service_order:16': {'count': True, 'time': True},
 'place_room_service_order:2': {},
 'place_room_service_order:3': {},
 'place_room_service_order:4': {},
 'place_room_service_order:5': {},
 'place_room_service_order:6': {},
 'place_room_service_order:7': {},
 'place_room_service_order:8': {'count': True},
 'place_room_service_order:9': {'count': True},
 'process_guest_checkin:0': {'id': True},
 'process_guest_checkin:1': {'id': True},
 'process_guest_checkin:2': {'time': True},
 'process_guest_checkin:3': {'time': True},
 'process_guest_checkin:4': {'id': True, 'time': True},
 'process_guest_checkin:5': {'id': True, 'time': True},
 'process_guest_checkin:6': {'id': True, 'time': True},
 'process_guest_checkout:0': {},
 'process_guest_checkout:1': {},
 'process_guest_checkout:2': {'key': True},
 'process_guest_checkout:3': {'key': True},
 'process_guest_checkout:4': {'time': True},
 'process_guest_checkout:5': {'time': True},
 'process_guest_checkout:6': {'key': True, 'time': True},
 'process_guest_checkout:7': {'key': True, 'time': True},
 'process_guest_checkout:8': {'key': True, 'time': True},
 'register_loyalty_member:0': {},
 'register_loyalty_member:1': {},
 'request_room_change:0': {},
 'request_room_change:1': {},
 'request_room_change:10': {'count': True, 'reason': True},
 'request_room_change:11': {'count': True, 'reason': True},
 'request_room_change:12': {'count': True, 'reason': True},
 'request_room_change:2': {},
 'request_room_change:3': {},
 'request_room_change:4': {},
 'request_room_change:5': {},
 'request_room_change:6': {'reason': True},
 'request_room_change:7': {'reason': True},
 'request_room_change:8': {'count': True},
 'request_room_change:9': {'count': True},
 'show_available_rooms:0': {}}
