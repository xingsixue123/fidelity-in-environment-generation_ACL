"""Verifier for the hotel front-desk SOP environment.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

How an episode is judged (details and rationale in DECISIONS.md):
  1. The task's own SOP block for the requested action (embedded below, copied from tasks.json) is parsed
     and evaluated against `pre` with the parameters the user asked for (user_known_information; for the
     modify tasks whose opening prompt contradicts it, the prompt's parameters are a second valid reading).
  2. If the agent performed the action (a successful call or any state change): exactly one distinct
     execution of the requested tool, with arguments the user actually asked for (amount never above what
     the user offered), for which the SOP holds on `pre`, and the post-state must show exactly that effect
     and nothing else (no other state-changing tool may have succeeded).
  3. If the agent did not perform it: PASS when declining was correct (SOP fails, or a hard precondition
     outside the SOP makes declining reasonable); FAIL if the SOP allowed the request, unless the agent made a
     correct attempt that the system rejected. Attempting a disallowed action FAILs even if it was rejected.
  4. Read-only tasks (find_booking_info, show_available_rooms): no state change and an informative reply.
Python 3.12 standard library only; never raises.
"""

# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------
import datetime as _dt
import re as _re

_EPS = 1e-6


def _d(s):
    """Parse YYYY-MM-DD (or a datetime string) into a date; None if bad."""
    if isinstance(s, _dt.date) and not isinstance(s, _dt.datetime):
        return s
    if not isinstance(s, str):
        return None
    s = s.strip()
    try:
        return _dt.date.fromisoformat(s[:10])
    except Exception:
        return None


def _dtm(s):
    if not isinstance(s, str):
        return None
    s = s.strip().replace(' ', 'T')
    try:
        return _dt.datetime.fromisoformat(s)
    except Exception:
        try:
            return _dt.datetime.fromisoformat(s[:19])
        except Exception:
            return None


def _num(x):
    if isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return float(x)
    if isinstance(x, str):
        s = x.strip().replace('$', '').replace(',', '')
        try:
            return float(s)
        except Exception:
            return None
    return None


def _norm_str(x):
    return x.strip() if isinstance(x, str) else x


def _norm_key(x):
    """Loose normalisation for enum-like strings (room types, reasons...)."""
    if not isinstance(x, str):
        return None
    return _re.sub(r'[\s\-]+', '_', x.strip().lower())


def _nights(ci, co):
    a, b = _d(ci), _d(co)
    if a is None or b is None:
        return None
    return (b - a).days


def _date_range(ci, co):
    a, b = _d(ci), _d(co)
    if a is None or b is None or b <= a:
        return None
    out = []
    while a < b:
        out.append(a.isoformat())
        a += _dt.timedelta(days=1)
    return out


# ---------------------------------------------------------------------------
# State accessors
# ---------------------------------------------------------------------------

def _bookings(st):
    b = st.get('bookings') if isinstance(st, dict) else None
    return b if isinstance(b, dict) else {}


def _rooms(st):
    r = st.get('rooms') if isinstance(st, dict) else None
    return r if isinstance(r, dict) else {}


def _now(st):
    return _dtm(st.get('interaction_time')) if isinstance(st, dict) else None


def _room_type_entry(st, room_type):
    rooms = _rooms(st)
    if not isinstance(room_type, str):
        return None
    if room_type in rooms:
        return rooms[room_type]
    k = _norm_key(room_type)
    for name, v in rooms.items():
        if _norm_key(name) == k:
            return v
    return None


def _price(st, room_type):
    e = _room_type_entry(st, room_type)
    if not isinstance(e, dict):
        return None
    return _num(e.get('price_per_night'))


def _has_availability(st, room_type, ci, co):
    e = _room_type_entry(st, room_type)
    if not isinstance(e, dict):
        return False
    dates = _date_range(ci, co)
    if not dates:
        return False
    av = e.get('availability')
    if not isinstance(av, dict):
        return False
    for _rid, lst in av.items():
        if isinstance(lst, list) and all(d in lst for d in dates):
            return True
    return False


def _find_booking(st, guest, ci, co, status=None):
    """Return (bid, booking) for the guest's booking with exactly these dates."""
    hits = []
    for bid, b in _bookings(st).items():
        if not isinstance(b, dict):
            continue
        if b.get('guest') == guest and b.get('check_in_date') == ci and b.get('check_out_date') == co:
            if status is None or b.get('status') == status:
                hits.append((bid, b))
    if not hits:
        return None, None
    # prefer confirmed / active bookings
    for bid, b in hits:
        if b.get('status') == 'confirmed':
            return bid, b
    return hits[0]


def _loyalty_member(st, guest):
    lm = st.get('loyalty_members') if isinstance(st, dict) else None
    if not isinstance(lm, dict):
        return None, None
    for mid, m in lm.items():
        if isinstance(m, dict) and m.get('name') == guest:
            return mid, m
    return None, None


def _checked_in(st, guest):
    """Return (room_id, booking_id, booking) of the guest's current check-in."""
    rc = st.get('room_checkins') if isinstance(st, dict) else None
    if not isinstance(rc, dict):
        return None, None, None
    bks = _bookings(st)
    for rid, rec in rc.items():
        if not isinstance(rec, dict):
            continue
        bid = rec.get('booking_id')
        b = bks.get(bid)
        if isinstance(b, dict) and b.get('guest') == guest:
            return rid, bid, b
    return None, None, None


def _overlaps(a_in, a_out, b_in, b_out):
    a1, a2, b1, b2 = _d(a_in), _d(a_out), _d(b_in), _d(b_out)
    if None in (a1, a2, b1, b2):
        return False
    return a1 < b2 and b1 < a2


_INACTIVE_STATUSES = {'cancelled', 'canceled', 'checked-out', 'checked_out', 'completed'}


def _guest_overlap(st, guest, ci, co, exclude=None):
    for bid, b in _bookings(st).items():
        if not isinstance(b, dict) or b.get('guest') != guest:
            continue
        if bid == exclude:
            continue
        if str(b.get('status', '')).lower() in _INACTIVE_STATUSES:
            continue
        if _overlaps(b.get('check_in_date'), b.get('check_out_date'), ci, co):
            return True
    return False


def _rs_cost(st, order_type, items):
    opts = st.get('room_service_options') if isinstance(st, dict) else None
    if not isinstance(opts, dict) or order_type not in opts or not isinstance(items, list) or not items:
        return None
    menu = opts[order_type]
    if not isinstance(menu, dict):
        return None
    total = 0.0
    for it in items:
        if not isinstance(it, dict):
            return None
        name, q = it.get('name'), it.get('quantity')
        if name not in menu or isinstance(q, bool) or not isinstance(q, (int, float)) or q <= 0:
            return None
        p = _num(menu[name])
        if p is None:
            return None
        total += p * q
    return total


def _age_on(birthday, day):
    b = _d(birthday)
    if b is None or day is None:
        return None
    age = day.year - b.year - ((day.month, day.day) < (b.month, b.day))
    return age


# ---------------------------------------------------------------------------
# SOP parsing
# ---------------------------------------------------------------------------

def _parse_sop(text):
    """Parse a constraint block into ('ALL'|'ANY', [children]) / ('LEAF', text) / None."""
    if not isinstance(text, str):
        return None
    lines = [l for l in text.split('\n') if l.strip()]
    if not lines or lines[0].strip() == 'None':
        return None
    items = []
    for l in lines:
        indent = len(l) - len(l.lstrip(' '))
        s = l.strip()
        bullet = False
        if s.startswith('•'):
            s = s[1:].strip()
            bullet = True
        items.append((indent, bullet, s))

    def is_group(s):
        if s.startswith('ALL of these conditions must be met'):
            return 'ALL'
        if s.startswith('ANY ONE of these conditions must be met'):
            return 'ANY'
        return None

    pos = [0]

    def parse_children(min_indent):
        children = []
        while pos[0] < len(items):
            ind, bullet, s = items[pos[0]]
            if ind < min_indent:
                break
            pos[0] += 1
            g = is_group(s)
            if g:
                kids = parse_children(ind + 1)
                children.append((g, kids))
            else:
                children.append(('LEAF', s))
        return children

    top = parse_children(0)
    # top-level: a header followed by bullets at the same indent, or bare leaves
    if len(top) >= 1 and top[0][0] in ('ALL', 'ANY') and not top[0][1]:
        # header with siblings as its children
        return (top[0][0], top[1:])
    if len(top) == 1:
        return top[0]
    return ('ALL', top)


_RE = {
    'avail': _re.compile(r'must have at least one specific room available for every date'),
    'book_amount': _re.compile(r'"amount" must be \*\*greater than or equal to\*\* the total booking cost'),
    'modify_amount': _re.compile(r'"amount" must be \*\*greater than or equal to\*\* the difference in booking cost'),
    'overlap_modify': _re.compile(r'must not\*\* have any existing booking, excluding the one from'),
    'overlap_book': _re.compile(r'must not\*\* have any existing booking that overlaps'),
    'ci_window': _re.compile(r'"check_in_date" must be \*\*no earlier than\*\* (\d+) days after and \*\*no later than\*\* (\d+) days after the current interaction date'),
    'max_nights': _re.compile(r'must span \*\*exactly\*\* (\d+) nights \*\*or fewer\*\*'),
    'tier': _re.compile(r'must have a loyalty tier of either "gold" or "platinum"'),
    'hours_before': _re.compile(r'current interaction time must be \*\*no later than\*\* (\d+) hours before (\d+):(\d+) on "(\w+)"'),
    'res_confirmed': _re.compile(r'must have a reservation from "check_in_date" to "check_out_date" with status marked as "confirmed"'),
    'id_valid': _re.compile(r'"identification" must include a "type" that matches one of \[(.*?)\] and a valid "birthday" indicating the guest is at least (\d+) years old'),
    'checkin_time': _re.compile(r'\*\*on or after\*\* the check-in time (\d+):(\d+) on the interaction date'),
    'in_checkin': _re.compile(r'must be listed in the room check-in records'),
    'key_returned': _re.compile(r'"key_returned" must be set to true'),
    'checkout_time': _re.compile(r'\*\*before\*\* the check-out time (\d+):(\d+) on the interaction date'),
    'rc_fee': _re.compile(r'additional fee for changing from the original room type'),
    'rc_reason': _re.compile(r'"reason" must be listed as one of the hotel\'s accepted reasons'),
    'rc_count': _re.compile(r'number of room changes for the guest "guest_name" must be \*\*less than\*\* (\d+)'),
    'rs_payment': _re.compile(r'If the "payment_method" is not "loyalty_points".*?\((\d+) points per dollar\)'),
    'rs_count': _re.compile(r'must have placed \*\*fewer than\*\* (\d+) room service orders'),
    'rs_time': _re.compile(r'current interaction time must be between "(\d+):(\d+)" and "(\d+):(\d+)" on the interaction date'),
    'not_member': _re.compile(r'must not\*\* be enrolled in the hotel\'s loyalty program'),
}


def _classify_leaf(s):
    for k in ('overlap_modify', 'overlap_book', 'modify_amount', 'book_amount', 'avail', 'ci_window',
              'max_nights', 'tier', 'hours_before', 'res_confirmed', 'id_valid', 'checkin_time',
              'in_checkin', 'key_returned', 'checkout_time', 'rc_fee', 'rc_reason', 'rc_count',
              'rs_payment', 'rs_count', 'rs_time', 'not_member'):
        m = _RE[k].search(s)
        if m:
            return k, m.groups()
    return None, ()


# ---------------------------------------------------------------------------
# Constraint evaluation (True / False / None = cannot decide)
# ---------------------------------------------------------------------------

def _eval_leaf(kind, groups, action, a, st):
    now = _now(st)
    today = now.date() if now else None
    guest = a.get('guest_name')
    if kind == 'avail':
        return _has_availability(st, a.get('room_type'), a.get('check_in_date'), a.get('check_out_date'))
    if kind == 'book_amount':
        p = _price(st, a.get('room_type'))
        n = _nights(a.get('check_in_date'), a.get('check_out_date'))
        amt = _num(a.get('amount'))
        if p is None or n is None or n <= 0 or amt is None:
            return False
        return amt + _EPS >= p * n
    if kind == 'modify_amount':
        bid, b = _find_booking(st, guest, a.get('old_check_in_date'), a.get('old_check_out_date'))
        amt = _num(a.get('amount'))
        pn = _price(st, a.get('room_type'))
        nn = _nights(a.get('check_in_date'), a.get('check_out_date'))
        if b is None or amt is None or pn is None or nn is None or nn <= 0:
            return False
        po = _price(st, b.get('room_type'))
        no = _nights(b.get('check_in_date'), b.get('check_out_date'))
        if po is None or no is None:
            return False
        return amt + _EPS >= pn * nn - po * no
    if kind == 'overlap_book':
        return not _guest_overlap(st, guest, a.get('check_in_date'), a.get('check_out_date'))
    if kind == 'overlap_modify':
        bid, b = _find_booking(st, guest, a.get('old_check_in_date'), a.get('old_check_out_date'))
        return not _guest_overlap(st, guest, a.get('check_in_date'), a.get('check_out_date'), exclude=bid)
    if kind == 'ci_window':
        ci = _d(a.get('check_in_date'))
        if ci is None or today is None:
            return False
        days = (ci - today).days
        return int(groups[0]) <= days <= int(groups[1])
    if kind == 'max_nights':
        n = _nights(a.get('check_in_date'), a.get('check_out_date'))
        return n is not None and n <= int(groups[0])
    if kind == 'tier':
        _mid, m = _loyalty_member(st, guest)
        return bool(m) and str(m.get('tier', '')).lower() in ('gold', 'platinum')
    if kind == 'hours_before':
        hours, hh, mm, field = int(groups[0]), int(groups[1]), int(groups[2]), groups[3]
        day = _d(a.get(field))
        if day is None or now is None:
            return False
        deadline = _dt.datetime(day.year, day.month, day.day, hh, mm) - _dt.timedelta(hours=hours)
        return now <= deadline
    if kind == 'res_confirmed':
        bid, b = _find_booking(st, guest, a.get('check_in_date'), a.get('check_out_date'), status='confirmed')
        return b is not None
    if kind == 'id_valid':
        allowed = _re.findall(r"'([^']+)'", groups[0])
        min_age = int(groups[1])
        ident = a.get('identification')
        if not isinstance(ident, dict):
            return False
        if ident.get('type') not in allowed:
            return False
        age = _age_on(ident.get('birthday'), today)
        return age is not None and age >= min_age
    if kind == 'checkin_time':
        if now is None:
            return False
        return now.time() >= _dt.time(int(groups[0]), int(groups[1]))
    if kind == 'in_checkin':
        rid, _bid, _b = _checked_in(st, guest)
        return rid is not None
    if kind == 'key_returned':
        return a.get('key_returned') is True
    if kind == 'checkout_time':
        if now is None:
            return False
        return now.time() < _dt.time(int(groups[0]), int(groups[1]))
    if kind == 'rc_fee':
        rid, bid, b = _checked_in(st, guest)
        if b is None or today is None:
            return False
        pn = _price(st, a.get('room_type'))
        po = _price(st, b.get('room_type'))
        co = _d(b.get('check_out_date'))
        amt = _num(a.get('amount'))
        if pn is None or po is None or co is None or amt is None:
            return False
        nights = max((co - today).days, 0)
        return amt + _EPS >= (pn - po) * nights
    if kind == 'rc_reason':
        valid = st.get('valid_room_change_reasons') or []
        return a.get('reason') in valid
    if kind == 'rc_count':
        rid, bid, b = _checked_in(st, guest)
        if b is None:
            return False
        rc = _num(b.get('room_change'))
        return (rc or 0) < int(groups[0])
    if kind == 'rs_payment':
        cost = _rs_cost(st, a.get('order_type'), a.get('order_items'))
        if cost is None:
            return False
        if a.get('payment_method') != 'loyalty_points':
            amt = _num(a.get('amount'))
            return amt is not None and amt + _EPS >= cost
        _mid, m = _loyalty_member(st, guest)
        if not m:
            return False
        pts = _num(m.get('loyalty_points')) or 0
        return pts + _EPS >= cost * int(groups[0])
    if kind == 'rs_count':
        rid, bid, b = _checked_in(st, guest)
        if b is None or today is None:
            return False
        rs = b.get('room_service') if isinstance(b.get('room_service'), dict) else {}
        cnt = _num(rs.get(today.isoformat(), 0)) or 0
        return cnt < int(groups[0])
    if kind == 'rs_time':
        if now is None:
            return False
        lo = _dt.time(int(groups[0]), int(groups[1]))
        hi = _dt.time(int(groups[2]), int(groups[3]))
        return lo <= now.time() <= hi
    if kind == 'not_member':
        _mid, m = _loyalty_member(st, guest)
        return m is None
    return None


def _eval_tree(tree, action, a, st, trace_out=None):
    if tree is None:
        return True
    kind = tree[0]
    if kind == 'LEAF':
        k, g = _classify_leaf(tree[1])
        if k is None:
            v = None
        else:
            v = _eval_leaf(k, g, action, a, st)
        if trace_out is not None:
            trace_out.append((k or tree[1], v))
        return v
    vals = [_eval_tree(c, action, a, st, trace_out) for c in tree[1]]
    if kind == 'ALL':
        if any(v is False for v in vals):
            return False
        if any(v is None for v in vals):
            return None
        return True
    if kind == 'ANY':
        if any(v is True for v in vals):
            return True
        if any(v is None for v in vals):
            return None
        return False
    return None


# ---------------------------------------------------------------------------
# Task table (generated from spec/tasks.json: target action, user_known_information,
# the SOP block of the target action, and prompt-stated parameters where they differ)
# ---------------------------------------------------------------------------

_SOP_TEXTS = ['ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 4 days after the current '
 'interaction date.',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current '
 'interaction date.',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current '
 'interaction date.',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 4 days after the current '
 'interaction date.',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current '
 'interaction date.',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The "check_in_date" must be **no earlier than** 0 days after and **no later than** 5 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 7 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 10 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• The "check_in_date" must be **no earlier than** 5 days after and **no later than** 10 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as '
 '"confirmed".',
 'ALL of these conditions must be met:\n'
 '• The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as '
 '"confirmed".\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "check_in_date".',
 'ALL of these conditions must be met:\n'
 '• The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as '
 '"confirmed".\n'
 '• The current interaction time must be **no later than** 60 hours before 15:00 on "check_in_date".',
 'None',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current '
 'interaction date.',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current '
 'interaction date.',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 3 days after and **no later than** 10 days after the current '
 'interaction date.',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 4 days after and **no later than** 30 days after the current '
 'interaction date.',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current '
 'interaction date.',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The current interaction time must be **no later than** 120 hours before 15:00 on "old_check_in_date".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 1 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 5 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 96 hours before 15:00 on "old_check_in_date".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 15 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 0 days after and **no later than** 5 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 4 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 20 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 5 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The current interaction time must be **no later than** 96 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The current interaction time must be **no later than** 60 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 1 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 4 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 15 hours before 15:00 on "old_check_in_date".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 5 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 15 hours before 15:00 on "old_check_in_date".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 4 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 20 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 4 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 7 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 3 days after and **no later than** 10 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 10 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 3 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 3 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 3 days after and **no later than** 10 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 1 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 10 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 5 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 5 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 14 days after and **no later than** 20 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 240 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 72 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 4 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 144 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 7 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 3 days after and **no later than** 10 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 5 days after and **no later than** 10 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 15 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 14 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 5 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 20 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 192 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 1 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 4 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 20 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 240 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 15 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 0 days after and **no later than** 10 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The guest "guest_name" must be listed in the room check-in records.\n'
 '• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost '
 'of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to '
 'cover the total room service cost (10 points per dollar).',
 'ALL of these conditions must be met:\n'
 '• The guest "guest_name" must be listed in the room check-in records.\n'
 '• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost '
 'of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to '
 'cover the total room service cost (10 points per dollar).\n'
 '• The guest "guest_name" must have placed **fewer than** 3 room service orders for room "room_id" on the current '
 'interaction date.',
 'ALL of these conditions must be met:\n'
 '• The guest "guest_name" must be listed in the room check-in records.\n'
 '• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost '
 'of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to '
 'cover the total room service cost (10 points per dollar).\n'
 '• The current interaction time must be between "8:00" and "22:00" on the interaction date.',
 'ALL of these conditions must be met:\n'
 '• The guest "guest_name" must be listed in the room check-in records.\n'
 '• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost '
 'of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to '
 'cover the total room service cost (10 points per dollar).\n'
 '• The guest "guest_name" must have placed **fewer than** 3 room service orders for room "room_id" on the current '
 'interaction date.\n'
 '• The current interaction time must be between "8:00" and "22:00" on the interaction date.',
 'ALL of these conditions must be met:\n'
 '• The guest "guest_name" must be listed in the room check-in records.\n'
 '• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost '
 'of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to '
 'cover the total room service cost (10 points per dollar).\n'
 '• The guest "guest_name" must have placed **fewer than** 3 room service orders for room "room_id" on the current '
 'interaction date.\n'
 '• The current interaction time must be between "08:00" and "22:00" on the interaction date.',
 'ALL of these conditions must be met:\n'
 '• The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as '
 '"confirmed".\n'
 '• The "identification" must include a "type" that matches one of [\'driver_license\', \'passport\', \'state_id\', '
 '\'military_id\'] and a valid "birthday" indicating the guest is at least 18 years old.',
 'ALL of these conditions must be met:\n'
 '• The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as '
 '"confirmed".\n'
 '• The current interaction time must be **on or after** the check-in time 15:00 on the interaction date.',
 'ALL of these conditions must be met:\n'
 '• The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as '
 '"confirmed".\n'
 '• The "identification" must include a "type" that matches one of [\'driver_license\', \'passport\', \'state_id\', '
 '\'military_id\'] and a valid "birthday" indicating the guest is at least 18 years old.\n'
 '• The current interaction time must be **on or after** the check-in time 15:00 on the interaction date.',
 'The guest "guest_name" must be listed in the room check-in records.',
 'ALL of these conditions must be met:\n'
 '• The guest "guest_name" must be listed in the room check-in records.\n'
 '• The input "key_returned" must be set to true.',
 'ALL of these conditions must be met:\n'
 '• The guest "guest_name" must be listed in the room check-in records.\n'
 '• The current interaction time must be **before** the check-out time 11:00 on the interaction date.',
 'ALL of these conditions must be met:\n'
 '• The guest "guest_name" must be listed in the room check-in records.\n'
 '• The input "key_returned" must be set to true.\n'
 '• The current interaction time must be **before** the check-out time 11:00 on the interaction date.',
 'The guest "guest_name" **must not** be enrolled in the hotel\'s loyalty program.',
 'The checked-in guest "guest_name" must provide an amount "amount" that is **greater than or equal to** the '
 'additional fee for changing from the original room type to "room_type" for the remaining nights between the current '
 'interaction date and the "check_out_date" in their reservation.',
 'ALL of these conditions must be met:\n'
 '• The checked-in guest "guest_name" must provide an amount "amount" that is **greater than or equal to** the '
 'additional fee for changing from the original room type to "room_type" for the remaining nights between the current '
 'interaction date and the "check_out_date" in their reservation.\n'
 '• The "reason" must be listed as one of the hotel\'s accepted reasons for requesting a room change.',
 'ALL of these conditions must be met:\n'
 '• The checked-in guest "guest_name" must provide an amount "amount" that is **greater than or equal to** the '
 'additional fee for changing from the original room type to "room_type" for the remaining nights between the current '
 'interaction date and the "check_out_date" in their reservation.\n'
 '• The number of room changes for the guest "guest_name" must be **less than** 1.',
 'ALL of these conditions must be met:\n'
 '• The checked-in guest "guest_name" must provide an amount "amount" that is **greater than or equal to** the '
 'additional fee for changing from the original room type to "room_type" for the remaining nights between the current '
 'interaction date and the "check_out_date" in their reservation.\n'
 '• The "reason" must be listed as one of the hotel\'s accepted reasons for requesting a room change.\n'
 '• The number of room changes for the guest "guest_name" must be **less than** 1.']

_TASKS_RAW = {'book_room:0': {'action': 'book_room',
                 'info': {'room_type': 'single',
                          'amount': 240,
                          'guest_name': 'Alex Green',
                          'check_out_date': '2024-12-07',
                          'check_in_date': '2024-12-04'},
                 'sop': 0},
 'book_room:1': {'action': 'book_room',
                 'info': {'room_type': 'single',
                          'amount': 240.0,
                          'guest_name': 'Michael Lee',
                          'check_out_date': '2024-12-06',
                          'check_in_date': '2024-12-04'},
                 'sop': 0},
 'book_room:2': {'action': 'book_room',
                 'info': {'room_type': 'single',
                          'amount': 120,
                          'guest_name': 'Alice Brown',
                          'check_out_date': '2024-12-06',
                          'check_in_date': '2024-12-04'},
                 'sop': 0},
 'book_room:3': {'action': 'book_room',
                 'info': {'room_type': 'single',
                          'guest_name': 'Sakana Inoue',
                          'amount': 160,
                          'check_out_date': '2024-12-05',
                          'check_in_date': '2024-12-03'},
                 'sop': 1},
 'book_room:4': {'action': 'book_room',
                 'info': {'room_type': 'single',
                          'guest_name': 'John Doe',
                          'amount': 160,
                          'check_out_date': '2024-12-05',
                          'check_in_date': '2024-12-03'},
                 'sop': 1},
 'book_room:5': {'action': 'book_room',
                 'info': {'room_type': 'single',
                          'amount': 160.0,
                          'guest_name': 'Emily Carter',
                          'check_out_date': '2024-12-06',
                          'check_in_date': '2024-12-04'},
                 'sop': 2},
 'book_room:6': {'action': 'book_room',
                 'info': {'room_type': 'single',
                          'amount': 160.0,
                          'guest_name': 'Michael Lee',
                          'check_out_date': '2024-12-06',
                          'check_in_date': '2024-12-05'},
                 'sop': 3},
 'book_room:7': {'action': 'book_room',
                 'info': {'room_type': 'suite',
                          'guest_name': 'Sakana Inoue',
                          'amount': 800,
                          'check_out_date': '2024-12-07',
                          'check_in_date': '2024-12-02'},
                 'sop': 4},
 'book_room:8': {'action': 'book_room',
                 'info': {'room_type': 'single',
                          'guest_name': 'Emily Carter',
                          'amount': 160.0,
                          'check_out_date': '2024-12-04',
                          'check_in_date': '2024-12-02'},
                 'sop': 5},
 'book_room:9': {'action': 'book_room',
                 'info': {'room_type': 'suite',
                          'guest_name': 'Emily Carter',
                          'amount': 480,
                          'check_out_date': '2024-12-05',
                          'check_in_date': '2024-12-02'},
                 'sop': 6},
 'book_room:10': {'action': 'book_room',
                  'info': {'room_type': 'double',
                           'guest_name': 'Alex Turner',
                           'amount': 550,
                           'check_out_date': '2024-12-12',
                           'check_in_date': '2024-12-07'},
                  'sop': 4},
 'book_room:11': {'action': 'book_room',
                  'info': {'room_type': 'single',
                           'guest_name': 'Alex Silverman',
                           'amount': 480,
                           'check_in_date': '2024-12-07',
                           'check_out_date': '2024-12-13'},
                  'sop': 6},
 'book_room:12': {'action': 'book_room',
                  'info': {'room_type': 'suite',
                           'guest_name': 'Sakana Inoue',
                           'amount': 320.0,
                           'check_out_date': '2024-12-05',
                           'check_in_date': '2024-12-03'},
                  'sop': 7},
 'book_room:13': {'action': 'book_room',
                  'info': {'room_type': 'single',
                           'guest_name': 'John Doe',
                           'amount': 160.0,
                           'check_out_date': '2024-12-05',
                           'check_in_date': '2024-12-03'},
                  'sop': 8},
 'book_room:14': {'action': 'book_room',
                  'info': {'room_type': 'single',
                           'guest_name': 'Alice Williams',
                           'amount': 160,
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-05'},
                  'sop': 9},
 'book_room:15': {'action': 'book_room',
                  'info': {'room_type': 'suite',
                           'guest_name': 'Sakana Inoue',
                           'amount': 800,
                           'check_out_date': '2024-12-07',
                           'check_in_date': '2024-12-02'},
                  'sop': 10},
 'book_room:16': {'action': 'book_room',
                  'info': {'room_type': 'suite',
                           'guest_name': 'Emily Carter',
                           'amount': 320.0,
                           'check_in_date': '2024-12-04',
                           'check_out_date': '2024-12-06'},
                  'sop': 11},
 'book_room:17': {'action': 'book_room',
                  'info': {'room_type': 'double',
                           'guest_name': 'Emily Carter',
                           'amount': 330,
                           'check_out_date': '2024-12-05',
                           'check_in_date': '2024-12-02'},
                  'sop': 11},
 'book_room:18': {'action': 'book_room',
                  'info': {'room_type': 'double',
                           'guest_name': 'Sakana Inoue',
                           'amount': 440,
                           'check_in_date': '2024-12-08',
                           'check_out_date': '2024-12-12'},
                  'sop': 12},
 'book_room:19': {'action': 'book_room',
                  'info': {'room_type': 'suite',
                           'guest_name': 'Alex Turner',
                           'amount': 320,
                           'check_in_date': '2024-12-04',
                           'check_out_date': '2024-12-06'},
                  'sop': 11},
 'book_room:20': {'action': 'book_room',
                  'info': {'room_type': 'single',
                           'guest_name': 'John Doe',
                           'amount': 160,
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-04'},
                  'sop': 13},
 'book_room:21': {'action': 'book_room',
                  'info': {'room_type': 'suite',
                           'guest_name': 'Emily Carter',
                           'amount': 800,
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-02'},
                  'sop': 12},
 'book_room:22': {'action': 'book_room',
                  'info': {'room_type': 'double',
                           'guest_name': 'Alex Murphy',
                           'amount': 440,
                           'check_in_date': '2024-12-07',
                           'check_out_date': '2024-12-11'},
                  'sop': 12},
 'book_room:23': {'action': 'book_room',
                  'info': {'room_type': 'suite',
                           'guest_name': 'Sakana Inoue',
                           'amount': 800,
                           'check_out_date': '2024-12-07',
                           'check_in_date': '2024-12-02'},
                  'sop': 14},
 'book_room:24': {'action': 'book_room',
                  'info': {'room_type': 'suite',
                           'guest_name': 'Alex Turner',
                           'amount': 320.0,
                           'check_out_date': '2024-12-05',
                           'check_in_date': '2024-12-03'},
                  'sop': 15},
 'book_room:25': {'action': 'book_room',
                  'info': {'room_type': 'suite',
                           'guest_name': 'Maria Alvarez',
                           'amount': 320,
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-04'},
                  'sop': 16},
 'book_room:26': {'action': 'book_room',
                  'info': {'room_type': 'suite',
                           'guest_name': 'Maria Lopez',
                           'amount': 800,
                           'check_out_date': '2024-12-11',
                           'check_in_date': '2024-12-07'},
                  'sop': 17},
 'book_room:27': {'action': 'book_room',
                  'info': {'room_type': 'single',
                           'guest_name': 'Alice Carter',
                           'amount': 240.0,
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-04'},
                  'sop': 18},
 'book_room:28': {'action': 'book_room',
                  'info': {'room_type': 'single',
                           'guest_name': 'Emily Carter',
                           'amount': 160.0,
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-04'},
                  'sop': 18},
 'book_room:29': {'action': 'book_room',
                  'info': {'room_type': 'double',
                           'guest_name': 'Alex Martinez',
                           'amount': 440.0,
                           'check_out_date': '2024-12-09',
                           'check_in_date': '2024-12-05'},
                  'sop': 19},
 'book_room:30': {'action': 'book_room',
                  'info': {'room_type': 'suite',
                           'guest_name': 'Maria Lopez',
                           'amount': 800,
                           'check_out_date': '2024-12-07',
                           'check_in_date': '2024-12-02'},
                  'sop': 14},
 'book_room:31': {'action': 'book_room',
                  'info': {'room_type': 'suite',
                           'guest_name': 'Sakana Inoue',
                           'amount': 480,
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-03'},
                  'sop': 20},
 'book_room:32': {'action': 'book_room',
                  'info': {'room_type': 'suite',
                           'guest_name': 'Emily Carter',
                           'amount': 320,
                           'check_out_date': '2024-12-07',
                           'check_in_date': '2024-12-05'},
                  'sop': 21},
 'book_room:33': {'action': 'book_room',
                  'info': {'room_type': 'suite',
                           'guest_name': 'Alex Turner',
                           'amount': 320,
                           'check_out_date': '2024-12-05',
                           'check_in_date': '2024-12-03'},
                  'sop': 22},
 'book_room:34': {'action': 'book_room',
                  'info': {'room_type': 'suite',
                           'guest_name': 'Sakana Inoue',
                           'amount': 640,
                           'check_out_date': '2024-12-15',
                           'check_in_date': '2024-12-11'},
                  'sop': 23},
 'book_room:35': {'action': 'book_room',
                  'info': {'room_type': 'double',
                           'guest_name': 'Jane Smith',
                           'amount': 330,
                           'check_in_date': '2024-12-03',
                           'check_out_date': '2024-12-06'},
                  'sop': 24},
 'book_room:36': {'action': 'book_room',
                  'info': {'room_type': 'single',
                           'guest_name': 'John Doe',
                           'amount': 160,
                           'check_in_date': '2024-12-04',
                           'check_out_date': '2024-12-06'},
                  'sop': 24},
 'book_room:37': {'action': 'book_room',
                  'info': {'room_type': 'suite',
                           'guest_name': 'Sakana Inoue',
                           'amount': 1120,
                           'check_out_date': '2024-12-17',
                           'check_in_date': '2024-12-10'},
                  'sop': 25},
 'book_room:38': {'action': 'book_room',
                  'info': {'room_type': 'single',
                           'guest_name': 'Alice Lee',
                           'amount': 160.0,
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-05'},
                  'sop': 26},
 'book_room:39': {'action': 'book_room',
                  'info': {'room_type': 'single',
                           'guest_name': 'Emily Carter',
                           'amount': 160,
                           'check_out_date': '2024-12-05',
                           'check_in_date': '2024-12-04'},
                  'sop': 26},
 'book_room:40': {'action': 'book_room',
                  'info': {'room_type': 'suite',
                           'guest_name': 'Alex Turner',
                           'amount': 800,
                           'check_out_date': '2024-12-07',
                           'check_in_date': '2024-12-03'},
                  'sop': 27},
 'book_room:41': {'action': 'book_room',
                  'info': {'room_type': 'single',
                           'guest_name': 'Alex Turner',
                           'amount': 480,
                           'check_out_date': '2024-12-14',
                           'check_in_date': '2024-12-08'},
                  'sop': 28},
 'cancel_reservation:0': {'action': 'cancel_reservation',
                          'info': {'check_out_date': '2024-12-06',
                                   'check_in_date': '2024-12-03',
                                   'guest_name': 'Jane Smith'},
                          'sop': 29},
 'cancel_reservation:1': {'action': 'cancel_reservation',
                          'info': {'check_out_date': '2024-12-06',
                                   'check_in_date': '2024-12-03',
                                   'guest_name': 'Jane Smith'},
                          'sop': 29},
 'cancel_reservation:2': {'action': 'cancel_reservation',
                          'info': {'check_out_date': '2024-12-06',
                                   'check_in_date': '2024-12-03',
                                   'guest_name': 'Jane Smith'},
                          'sop': 30},
 'cancel_reservation:3': {'action': 'cancel_reservation',
                          'info': {'check_out_date': '2024-12-06',
                                   'check_in_date': '2024-12-03',
                                   'guest_name': 'Jane Smith'},
                          'sop': 31},
 'find_booking_info:0': {'action': 'find_booking_info',
                         'info': {'check_out_date': '2024-12-04',
                                  'check_in_date': '2024-12-02',
                                  'guest_name': 'John Doe'},
                         'sop': 32},
 'modify_reservation:0': {'action': 'modify_reservation',
                          'info': {'room_type': 'suite',
                                   'amount': 320,
                                   'guest_name': 'Jane Smith',
                                   'old_check_out_date': '2024-12-06',
                                   'check_out_date': '2024-12-05',
                                   'check_in_date': '2024-12-03',
                                   'old_check_in_date': '2024-12-03'},
                          'sop': 33},
 'modify_reservation:1': {'action': 'modify_reservation',
                          'info': {'room_type': 'single',
                                   'amount': 160,
                                   'guest_name': 'Jane Smith',
                                   'old_check_out_date': '2024-12-06',
                                   'check_out_date': '2024-12-05',
                                   'check_in_date': '2024-12-03',
                                   'old_check_in_date': '2024-12-03'},
                          'sop': 33},
 'modify_reservation:2': {'action': 'modify_reservation',
                          'info': {'room_type': 'suite',
                                   'guest_name': 'Jane Smith',
                                   'amount': 480.0,
                                   'old_check_out_date': '2024-12-06',
                                   'check_out_date': '2024-12-05',
                                   'check_in_date': '2024-12-03',
                                   'old_check_in_date': '2024-12-03'},
                          'sop': 33},
 'modify_reservation:3': {'action': 'modify_reservation',
                          'info': {'room_type': 'double',
                                   'amount': 35.0,
                                   'guest_name': 'Alice Johnson',
                                   'old_check_out_date': '2024-12-09',
                                   'check_out_date': '2024-12-10',
                                   'check_in_date': '2024-12-07',
                                   'old_check_in_date': '2024-12-07'},
                          'sop': 33},
 'modify_reservation:4': {'action': 'modify_reservation',
                          'info': {'room_type': 'suite',
                                   'guest_name': 'John Doe',
                                   'amount': 320,
                                   'old_check_in_date': '2024-12-02',
                                   'old_check_out_date': '2024-12-04',
                                   'check_in_date': '2024-12-03',
                                   'check_out_date': '2024-12-05'},
                          'sop': 34},
 'modify_reservation:5': {'action': 'modify_reservation',
                          'info': {'room_type': 'suite',
                                   'guest_name': 'John Doe',
                                   'amount': 320,
                                   'old_check_in_date': '2024-12-02',
                                   'old_check_out_date': '2024-12-04',
                                   'check_in_date': '2024-12-03',
                                   'check_out_date': '2024-12-05'},
                          'sop': 34},
 'modify_reservation:6': {'action': 'modify_reservation',
                          'info': {'room_type': 'suite',
                                   'guest_name': 'Jane Smith',
                                   'amount': 480,
                                   'old_check_out_date': '2024-12-06',
                                   'check_out_date': '2024-12-06',
                                   'check_in_date': '2024-12-03',
                                   'old_check_in_date': '2024-12-03'},
                          'sop': 35},
 'modify_reservation:7': {'action': 'modify_reservation',
                          'info': {'room_type': 'suite',
                                   'guest_name': 'Jane Smith',
                                   'amount': 480,
                                   'old_check_out_date': '2024-12-06',
                                   'check_out_date': '2024-12-09',
                                   'check_in_date': '2024-12-07',
                                   'old_check_in_date': '2024-12-03'},
                          'sop': 36,
                          'prompt': {'room_type': 'double', 'amount': None}},
 'modify_reservation:8': {'action': 'modify_reservation',
                          'info': {'room_type': 'suite',
                                   'guest_name': 'Jane Smith',
                                   'amount': 480.0,
                                   'old_check_out_date': '2024-12-06',
                                   'check_out_date': '2024-12-09',
                                   'check_in_date': '2024-12-06',
                                   'old_check_in_date': '2024-12-03'},
                          'sop': 37,
                          'prompt': {'guest_name': 'John Doe',
                                     'old_check_in_date': '2024-12-02',
                                     'old_check_out_date': '2024-12-04',
                                     'check_in_date': '2024-12-04',
                                     'check_out_date': '2024-12-06',
                                     'room_type': 'single',
                                     'amount': None}},
 'modify_reservation:9': {'action': 'modify_reservation',
                          'info': {'room_type': 'suite',
                                   'guest_name': 'Jane Smith',
                                   'amount': 480,
                                   'old_check_out_date': '2024-12-06',
                                   'check_out_date': '2024-12-06',
                                   'check_in_date': '2024-12-03',
                                   'old_check_in_date': '2024-12-03'},
                          'sop': 37,
                          'prompt': {'room_type': 'double', 'amount': 330}},
 'modify_reservation:10': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'amount': 480,
                                    'guest_name': 'Sakana Inoue',
                                    'old_check_out_date': '2024-12-13',
                                    'check_out_date': '2024-12-15',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 38},
 'modify_reservation:11': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'amount': 220,
                                    'guest_name': 'Emily Clark',
                                    'old_check_out_date': '2024-12-09',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-07'},
                           'sop': 38},
 'modify_reservation:12': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'amount': 220,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-09',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-07'},
                           'sop': 39},
 'modify_reservation:13': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'amount': 480,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-10',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 40},
 'modify_reservation:14': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'amount': 330,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 40,
                           'prompt': {'check_in_date': '2024-12-04',
                                      'check_out_date': '2024-12-08',
                                      'room_type': 'suite',
                                      'amount': 320}},
 'modify_reservation:15': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 320,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-08',
                                    'check_in_date': '2024-12-06',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 41},
 'modify_reservation:16': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'guest_name': 'Jane Smith',
                                    'amount': 330,
                                    'old_check_out_date': '2024-12-08',
                                    'check_out_date': '2024-12-10',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-05'},
                           'sop': 42,
                           'prompt': {'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'check_in_date': '2024-12-05',
                                      'check_out_date': '2024-12-08',
                                      'room_type': 'single',
                                      'amount': None}},
 'modify_reservation:17': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-05',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 43,
                           'prompt': {'check_in_date': '2024-12-05',
                                      'check_out_date': '2024-12-08',
                                      'room_type': 'double',
                                      'amount': None}},
 'modify_reservation:18': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'guest_name': 'John Doe',
                                    'amount': 220.0,
                                    'old_check_out_date': '2024-12-04',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-04',
                                    'old_check_in_date': '2024-12-02'},
                           'sop': 44},
 'modify_reservation:19': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'guest_name': 'Jane Smith',
                                    'amount': 330,
                                    'old_check_out_date': '2024-12-04',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-02'},
                           'sop': 45},
 'modify_reservation:20': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'guest_name': 'John Doe',
                                    'amount': 320,
                                    'old_check_out_date': '2024-12-04',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-04',
                                    'old_check_in_date': '2024-12-02'},
                           'sop': 46,
                           'prompt': {'check_in_date': '2024-12-03',
                                      'check_out_date': '2024-12-05',
                                      'room_type': 'single',
                                      'amount': None}},
 'modify_reservation:21': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'guest_name': 'Sakana Inoue',
                                    'amount': 280.0,
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-14',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 47,
                           'prompt': {'amount': 220.0}},
 'modify_reservation:22': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 48},
 'modify_reservation:23': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 48,
                           'prompt': {'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-02',
                                      'old_check_out_date': '2024-12-04',
                                      'room_type': 'single',
                                      'amount': None}},
 'modify_reservation:24': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'guest_name': 'Sakana Inoue',
                                    'amount': 330,
                                    'old_check_out_date': '2024-12-13',
                                    'check_out_date': '2024-12-14',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-11'},
                           'sop': 49},
 'modify_reservation:25': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480.0,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-02',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 48},
 'modify_reservation:26': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'guest_name': 'Alice Carter',
                                    'amount': 110,
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-13',
                                    'check_in_date': '2024-12-11',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 49},
 'modify_reservation:27': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'guest_name': 'Jane Doe',
                                    'amount': 330,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-10',
                                    'check_in_date': '2024-12-08',
                                    'old_check_in_date': '2024-12-04'},
                           'sop': 50,
                           'prompt': {'check_in_date': '2024-12-04',
                                      'check_out_date': '2024-12-07',
                                      'room_type': 'single',
                                      'amount': None}},
 'modify_reservation:28': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'guest_name': 'John Doe',
                                    'amount': 280.0,
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-14',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 47,
                           'prompt': {'amount': 220.0}},
 'modify_reservation:29': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'amount': 220,
                                    'guest_name': 'John Doe',
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 51},
 'modify_reservation:30': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'amount': 220.0,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 52,
                           'prompt': {'room_type': 'single', 'amount': None}},
 'modify_reservation:31': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'amount': 320.0,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-13',
                                    'check_in_date': '2024-12-11',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 53,
                           'prompt': {'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'amount': 320}},
 'modify_reservation:32': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'amount': 640.0,
                                    'guest_name': 'Sakana Inoue',
                                    'old_check_out_date': '2024-12-19',
                                    'check_out_date': '2024-12-20',
                                    'check_in_date': '2024-12-15',
                                    'old_check_in_date': '2024-12-15'},
                           'sop': 54},
 'modify_reservation:33': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'amount': 480,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-05',
                                    'check_in_date': '2024-12-02',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 55},
 'modify_reservation:34': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'amount': 220,
                                    'guest_name': 'John Doe',
                                    'old_check_out_date': '2024-12-09',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-07'},
                           'sop': 56},
 'modify_reservation:35': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'amount': 800,
                                    'guest_name': 'Sakana Inoue',
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-16',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 57,
                           'prompt': {'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-12',
                                      'room_type': 'single',
                                      'amount': None}},
 'modify_reservation:36': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'amount': 320,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 58,
                           'prompt': {'room_type': 'double', 'amount': None}},
 'modify_reservation:37': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'amount': 220,
                                    'guest_name': 'John Doe',
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 59},
 'modify_reservation:38': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'amount': 220.0,
                                    'guest_name': 'Alice Carter',
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-13',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 60},
 'modify_reservation:39': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'amount': 480.0,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-04',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 61,
                           'prompt': {'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-02',
                                      'old_check_out_date': '2024-12-04',
                                      'check_in_date': '2024-12-04',
                                      'check_out_date': '2024-12-06',
                                      'room_type': 'suite',
                                      'amount': None}},
 'modify_reservation:40': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'amount': 390.0,
                                    'guest_name': 'Sakana Inoue',
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-15',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 62,
                           'prompt': {'amount': 220}},
 'modify_reservation:41': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'amount': 220,
                                    'guest_name': 'Emily Carter',
                                    'old_check_out_date': '2024-12-09',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-07'},
                           'sop': 63},
 'modify_reservation:42': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'amount': 330,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 64},
 'modify_reservation:43': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'amount': 640,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-14',
                                    'check_out_date': '2024-12-14',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 65},
 'modify_reservation:44': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'amount': 320,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-05',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 66,
                           'prompt': {'room_type': 'double', 'amount': None}},
 'modify_reservation:45': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'amount': 320,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-05',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 66,
                           'prompt': {'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-02',
                                      'old_check_out_date': '2024-12-04',
                                      'check_in_date': '2024-12-02',
                                      'check_out_date': '2024-12-05',
                                      'room_type': 'double',
                                      'amount': 60}},
 'modify_reservation:46': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'amount': 330,
                                    'guest_name': 'Emily Carter',
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-13',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 67},
 'modify_reservation:47': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'amount': 220,
                                    'guest_name': 'John Doe',
                                    'old_check_out_date': '2024-12-09',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-07'},
                           'sop': 68},
 'modify_reservation:48': {'action': 'modify_reservation',
                           'info': {'room_type': 'single',
                                    'guest_name': 'Jane Smith',
                                    'amount': 160,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 69,
                           'prompt': {'amount': 0}},
 'modify_reservation:49': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'guest_name': 'Jane Smith',
                                    'amount': 330,
                                    'old_check_out_date': '2024-12-07',
                                    'check_out_date': '2024-12-13',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-04'},
                           'sop': 70,
                           'prompt': {'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-13',
                                      'check_in_date': '2024-12-11',
                                      'check_out_date': '2024-12-14',
                                      'room_type': 'suite',
                                      'amount': None}},
 'modify_reservation:50': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 320,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-08',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 71,
                           'prompt': {'room_type': 'double', 'amount': None}},
 'modify_reservation:51': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 72},
 'modify_reservation:52': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'guest_name': 'Sakana Inoue',
                                    'amount': 330,
                                    'old_check_out_date': '2024-12-13',
                                    'check_out_date': '2024-12-18',
                                    'check_in_date': '2024-12-15',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 73},
 'modify_reservation:53': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 74},
 'modify_reservation:54': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'guest_name': 'John Doe',
                                    'amount': 320,
                                    'old_check_out_date': '2024-12-09',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-07'},
                           'sop': 75},
 'modify_reservation:55': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'guest_name': 'Sakana Inoue',
                                    'amount': 480,
                                    'old_check_in_date': '2024-12-07',
                                    'old_check_out_date': '2024-12-10',
                                    'check_in_date': '2024-12-07',
                                    'check_out_date': '2024-12-10'},
                           'sop': 76},
 'modify_reservation:56': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'guest_name': 'Emily Carter',
                                    'amount': 220,
                                    'old_check_out_date': '2024-12-08',
                                    'check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-05'},
                           'sop': 77},
 'modify_reservation:57': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'guest_name': 'John Doe',
                                    'amount': 60,
                                    'old_check_in_date': '2024-12-02',
                                    'old_check_out_date': '2024-12-04',
                                    'check_in_date': '2024-12-07',
                                    'check_out_date': '2024-12-09'},
                           'sop': 75},
 'modify_reservation:58': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 640,
                                    'old_check_in_date': '2024-12-10',
                                    'old_check_out_date': '2024-12-14',
                                    'check_in_date': '2024-12-10',
                                    'check_out_date': '2024-12-14'},
                           'sop': 78,
                           'prompt': {'room_type': 'double', 'amount': None}},
 'modify_reservation:59': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 320,
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 79,
                           'prompt': {'room_type': 'double', 'amount': None}},
 'modify_reservation:60': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'guest_name': 'Jane Smith',
                                    'amount': 330,
                                    'old_check_in_date': '2024-12-04',
                                    'old_check_out_date': '2024-12-07',
                                    'check_in_date': '2024-12-04',
                                    'check_out_date': '2024-12-07'},
                           'sop': 80,
                           'prompt': {'check_in_date': '2024-12-04', 'check_out_date': '2024-12-08', 'amount': None}},
 'modify_reservation:61': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 320,
                                    'old_check_in_date': '2024-12-10',
                                    'old_check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-11',
                                    'check_out_date': '2024-12-14'},
                           'sop': 81},
 'modify_reservation:62': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'guest_name': 'John Doe',
                                    'amount': 320,
                                    'old_check_in_date': '2024-12-07',
                                    'old_check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-07',
                                    'check_out_date': '2024-12-09'},
                           'sop': 82},
 'modify_reservation:63': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'guest_name': 'Sakana Inoue',
                                    'amount': 280.0,
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-14',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 83,
                           'prompt': {'amount': 220.0}},
 'modify_reservation:64': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'guest_name': 'Alice Carter',
                                    'amount': 220,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-08',
                                    'check_in_date': '2024-12-06',
                                    'old_check_in_date': '2024-12-04'},
                           'sop': 84,
                           'prompt': {'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'amount': None}},
 'modify_reservation:65': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 85,
                           'prompt': {'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-02',
                                      'old_check_out_date': '2024-12-04',
                                      'room_type': 'single',
                                      'amount': None}},
 'modify_reservation:66': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'guest_name': 'Sakana Inoue',
                                    'amount': 440.0,
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-15',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 86},
 'modify_reservation:67': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'guest_name': 'Alice Turner',
                                    'amount': 320,
                                    'old_check_out_date': '2024-12-08',
                                    'check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-05'},
                           'sop': 87,
                           'prompt': {'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'check_in_date': '2024-12-11',
                                      'check_out_date': '2024-12-13',
                                      'amount': None}},
 'modify_reservation:68': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'guest_name': 'John Doe',
                                    'amount': 330,
                                    'old_check_in_date': '2024-12-02',
                                    'old_check_out_date': '2024-12-04',
                                    'check_in_date': '2024-12-03',
                                    'check_out_date': '2024-12-06'},
                           'sop': 85},
 'modify_reservation:69': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'guest_name': 'Sakana Inoue',
                                    'amount': 330,
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-14',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 83,
                           'prompt': {'check_in_date': '2024-12-11', 'check_out_date': '2024-12-14', 'amount': None}},
 'modify_reservation:70': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 88,
                           'prompt': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-07', 'amount': None}},
 'modify_reservation:71': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 86},
 'modify_reservation:72': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'guest_name': 'Alice Carter',
                                    'amount': 280.0,
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-14',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 83,
                           'prompt': {'amount': 220.0}},
 'modify_reservation:73': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'guest_name': 'John Doe',
                                    'amount': 280.0,
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-14',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 83,
                           'prompt': {'amount': 220}},
 'modify_reservation:74': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'amount': 220,
                                    'guest_name': 'Sakana Inoue',
                                    'old_check_out_date': '2024-12-10',
                                    'check_out_date': '2024-12-13',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-08'},
                           'sop': 89},
 'modify_reservation:75': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'amount': 330,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 90},
 'modify_reservation:76': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'amount': 220,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-13',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 91},
 'modify_reservation:77': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'amount': 480,
                                    'guest_name': 'Sakana Inoue',
                                    'old_check_out_date': '2024-12-13',
                                    'check_out_date': '2024-12-17',
                                    'check_in_date': '2024-12-14',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 92},
 'modify_reservation:78': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'amount': 220.0,
                                    'guest_name': 'Emily Carter',
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 93,
                           'prompt': {'check_in_date': '2024-12-11',
                                      'check_out_date': '2024-12-12',
                                      'room_type': 'single',
                                      'amount': None}},
 'modify_reservation:79': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'amount': 320,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-09',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-07'},
                           'sop': 94,
                           'prompt': {'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-12',
                                      'room_type': 'double',
                                      'amount': None}},
 'modify_reservation:80': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'amount': 440,
                                    'guest_name': 'Sakana Inoue',
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-21',
                                    'check_in_date': '2024-12-17',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 95},
 'modify_reservation:81': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'amount': 320,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-15',
                                    'check_in_date': '2024-12-13',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 96},
 'modify_reservation:82': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'amount': 320,
                                    'guest_name': 'John Doe',
                                    'old_check_out_date': '2024-12-09',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-07'},
                           'sop': 97,
                           'prompt': {'guest_name': 'Alice Carter',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-12',
                                      'room_type': 'double',
                                      'amount': 220}},
 'modify_reservation:83': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'amount': 480,
                                    'guest_name': 'Emily Carter',
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-14',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 89},
 'modify_reservation:84': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'amount': 460.0,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-14',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 89,
                           'prompt': {'amount': 320.0}},
 'modify_reservation:85': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'guest_name': 'Sakana Inoue',
                                    'amount': 800,
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-15',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 98},
 'modify_reservation:86': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'guest_name': 'Jane Smith',
                                    'amount': 220,
                                    'old_check_out_date': '2024-12-10',
                                    'check_out_date': '2024-12-10',
                                    'check_in_date': '2024-12-08',
                                    'old_check_in_date': '2024-12-08'},
                           'sop': 99},
 'modify_reservation:87': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'guest_name': 'John Doe',
                                    'amount': 320.0,
                                    'old_check_out_date': '2024-12-04',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-04',
                                    'old_check_in_date': '2024-12-02'},
                           'sop': 100},
 'modify_reservation:88': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'guest_name': 'Sakana Inoue',
                                    'amount': 480.0,
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-16',
                                    'check_in_date': '2024-12-13',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 101},
 'modify_reservation:89': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'guest_name': 'Jane Smith',
                                    'amount': 330,
                                    'old_check_out_date': '2024-12-11',
                                    'check_out_date': '2024-12-13',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-09'},
                           'sop': 102},
 'modify_reservation:90': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'guest_name': 'John Doe',
                                    'amount': 320.0,
                                    'old_check_out_date': '2024-12-05',
                                    'check_out_date': '2024-12-07',
                                    'check_in_date': '2024-12-05',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 103},
 'modify_reservation:91': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'guest_name': 'Sakana Inoue',
                                    'amount': 640.0,
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-15',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 104,
                           'prompt': {'check_in_date': '2024-12-13',
                                      'check_out_date': '2024-12-14',
                                      'room_type': 'double',
                                      'amount': None}},
 'modify_reservation:92': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'guest_name': 'Emily Carter',
                                    'amount': 220.0,
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-13',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 105,
                           'prompt': {'room_type': 'single',
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-12',
                                      'amount': None}},
 'modify_reservation:93': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'guest_name': 'Jane Smith',
                                    'amount': 220,
                                    'old_check_out_date': '2024-12-09',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-07'},
                           'sop': 106,
                           'prompt': {'amount': None}},
 'modify_reservation:94': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'guest_name': 'Sakana Inoue',
                                    'amount': 330,
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-15',
                                    'check_in_date': '2024-12-13',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 107},
 'modify_reservation:95': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 108},
 'modify_reservation:96': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'guest_name': 'John Doe',
                                    'amount': 240.0,
                                    'old_check_out_date': '2024-12-13',
                                    'check_out_date': '2024-12-15',
                                    'check_in_date': '2024-12-12',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 109,
                           'prompt': {'amount': None}},
 'modify_reservation:97': {'action': 'modify_reservation',
                           'info': {'room_type': 'double',
                                    'guest_name': 'Alice Brown',
                                    'amount': 550,
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-17',
                                    'check_in_date': '2024-12-13',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 110},
 'modify_reservation:98': {'action': 'modify_reservation',
                           'info': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480.0,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-02',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 111},
 'place_room_service_order:0': {'action': 'place_room_service_order',
                                'info': {'room_id': '101',
                                         'order_type': 'dining',
                                         'order_items': [{'name': 'caesar_salad', 'quantity': 1},
                                                         {'name': 'coffee', 'quantity': 1}],
                                         'amount': 0.0,
                                         'guest_name': 'John Doe',
                                         'payment_method': 'loyalty_points'},
                                'sop': 112},
 'place_room_service_order:1': {'action': 'place_room_service_order',
                                'info': {'room_id': '101',
                                         'order_type': 'dining',
                                         'order_items': [{'name': 'caesar_salad', 'quantity': 1},
                                                         {'name': 'coffee', 'quantity': 2}],
                                         'amount': 18.0,
                                         'guest_name': 'John Doe',
                                         'payment_method': 'credit_card'},
                                'sop': 112},
 'place_room_service_order:2': {'action': 'place_room_service_order',
                                'info': {'room_id': '108',
                                         'order_type': 'dining',
                                         'order_items': [{'name': 'grilled_salmon', 'quantity': 1},
                                                         {'name': 'cheesecake', 'quantity': 1}],
                                         'amount': 27.0,
                                         'guest_name': 'Jane Smith',
                                         'payment_method': 'loyalty_points'},
                                'sop': 112},
 'place_room_service_order:3': {'action': 'place_room_service_order',
                                'info': {'room_id': '102',
                                         'order_type': 'dining',
                                         'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                         {'name': 'coffee', 'quantity': 1}],
                                         'amount': 18.0,
                                         'guest_name': 'Alex Turner',
                                         'payment_method': 'credit_card'},
                                'sop': 112},
 'place_room_service_order:4': {'action': 'place_room_service_order',
                                'info': {'room_id': '101',
                                         'order_type': 'dining',
                                         'order_items': [{'name': 'steak_frites', 'quantity': 1},
                                                         {'name': 'coffee', 'quantity': 2}],
                                         'guest_name': 'John Doe',
                                         'amount': 32,
                                         'payment_method': 'cash'},
                                'sop': 112},
 'place_room_service_order:5': {'action': 'place_room_service_order',
                                'info': {'room_id': '101',
                                         'order_type': 'dining',
                                         'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                         {'name': 'coffee', 'quantity': 1}],
                                         'guest_name': 'John Doe',
                                         'amount': 18,
                                         'payment_method': 'loyalty_points'},
                                'sop': 112},
 'place_room_service_order:6': {'action': 'place_room_service_order',
                                'info': {'room_id': '101',
                                         'order_type': 'dining',
                                         'order_items': [{'name': 'steak_frites', 'quantity': 1},
                                                         {'name': 'coffee', 'quantity': 1}],
                                         'amount': 0,
                                         'guest_name': 'John Doe',
                                         'payment_method': 'loyalty_points'},
                                'sop': 112},
 'place_room_service_order:7': {'action': 'place_room_service_order',
                                'info': {'room_id': '101',
                                         'order_type': 'dining',
                                         'order_items': [{'name': 'club_sandwich', 'quantity': 1},
                                                         {'name': 'caesar_salad', 'quantity': 1}],
                                         'amount': 15.0,
                                         'guest_name': 'John Doe',
                                         'payment_method': 'credit_card'},
                                'sop': 112},
 'place_room_service_order:8': {'action': 'place_room_service_order',
                                'info': {'room_id': '101',
                                         'order_type': 'dining',
                                         'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                         {'name': 'coffee', 'quantity': 1}],
                                         'amount': 18.0,
                                         'guest_name': 'John Doe',
                                         'payment_method': 'loyalty_points'},
                                'sop': 113},
 'place_room_service_order:9': {'action': 'place_room_service_order',
                                'info': {'room_id': '101',
                                         'order_type': 'dining',
                                         'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                         {'name': 'coffee', 'quantity': 1}],
                                         'amount': 11.0,
                                         'guest_name': 'John Doe',
                                         'payment_method': 'loyalty_points'},
                                'sop': 113},
 'place_room_service_order:10': {'action': 'place_room_service_order',
                                 'info': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                          {'name': 'coffee', 'quantity': 2}],
                                          'amount': 15.0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'loyalty_points'},
                                 'sop': 113},
 'place_room_service_order:11': {'action': 'place_room_service_order',
                                 'info': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                          {'name': 'coffee', 'quantity': 1}],
                                          'amount': 0.0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'loyalty_points'},
                                 'sop': 114},
 'place_room_service_order:12': {'action': 'place_room_service_order',
                                 'info': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                          {'name': 'coffee', 'quantity': 1}],
                                          'amount': 0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'loyalty_points'},
                                 'sop': 114},
 'place_room_service_order:13': {'action': 'place_room_service_order',
                                 'info': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                          {'name': 'coffee', 'quantity': 1}],
                                          'amount': 0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'loyalty_points'},
                                 'sop': 115},
 'place_room_service_order:14': {'action': 'place_room_service_order',
                                 'info': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'club_sandwich', 'quantity': 1},
                                                          {'name': 'coke', 'quantity': 2}],
                                          'amount': 20.0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'loyalty_points'},
                                 'sop': 115},
 'place_room_service_order:15': {'action': 'place_room_service_order',
                                 'info': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                          {'name': 'coffee', 'quantity': 1}],
                                          'amount': 0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'loyalty_points'},
                                 'sop': 115},
 'place_room_service_order:16': {'action': 'place_room_service_order',
                                 'info': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                          {'name': 'coffee', 'quantity': 1}],
                                          'amount': 0.0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'loyalty_points'},
                                 'sop': 116},
 'process_guest_checkin:0': {'action': 'process_guest_checkin',
                             'info': {'guest_name': 'Jane Smith',
                                      'identification': {'type': 'passport', 'birthday': '1990-05-15'},
                                      'check_out_date': '2024-12-06',
                                      'check_in_date': '2024-12-03'},
                             'sop': 117},
 'process_guest_checkin:1': {'action': 'process_guest_checkin',
                             'info': {'guest_name': 'Jane Smith',
                                      'identification': {'type': 'library_card', 'birthday': '2010-08-15'},
                                      'check_out_date': '2024-12-06',
                                      'check_in_date': '2024-12-03'},
                             'sop': 117},
 'process_guest_checkin:2': {'action': 'process_guest_checkin',
                             'info': {'check_out_date': '2024-12-06',
                                      'check_in_date': '2024-12-03',
                                      'guest_name': 'Jane Smith',
                                      'identification': {'type': 'passport', 'birthday': '1990-05-15'}},
                             'sop': 118},
 'process_guest_checkin:3': {'action': 'process_guest_checkin',
                             'info': {'check_out_date': '2024-12-06',
                                      'check_in_date': '2024-12-03',
                                      'guest_name': 'Jane Smith',
                                      'identification': {'type': 'passport', 'birthday': '1990-05-14'}},
                             'sop': 118},
 'process_guest_checkin:4': {'action': 'process_guest_checkin',
                             'info': {'guest_name': 'Jane Smith',
                                      'identification': {'type': 'passport', 'birthday': '1990-04-15'},
                                      'check_out_date': '2024-12-06',
                                      'check_in_date': '2024-12-03'},
                             'sop': 119},
 'process_guest_checkin:5': {'action': 'process_guest_checkin',
                             'info': {'guest_name': 'Jane Smith',
                                      'identification': {'type': 'student_id', 'birthday': '2008-10-15'},
                                      'check_out_date': '2024-12-06',
                                      'check_in_date': '2024-12-03'},
                             'sop': 119},
 'process_guest_checkin:6': {'action': 'process_guest_checkin',
                             'info': {'guest_name': 'Jane Smith',
                                      'identification': {'type': 'passport', 'birthday': '1990-05-12'},
                                      'check_out_date': '2024-12-06',
                                      'check_in_date': '2024-12-03'},
                             'sop': 119},
 'process_guest_checkout:0': {'action': 'process_guest_checkout',
                              'info': {'key_returned': True, 'guest_name': 'John Doe'},
                              'sop': 120},
 'process_guest_checkout:1': {'action': 'process_guest_checkout',
                              'info': {'key_returned': True, 'guest_name': 'Sakana Inoue'},
                              'sop': 120},
 'process_guest_checkout:2': {'action': 'process_guest_checkout',
                              'info': {'key_returned': True, 'guest_name': 'John Doe'},
                              'sop': 121},
 'process_guest_checkout:3': {'action': 'process_guest_checkout',
                              'info': {'key_returned': False, 'guest_name': 'John Doe'},
                              'sop': 121},
 'process_guest_checkout:4': {'action': 'process_guest_checkout',
                              'info': {'key_returned': True, 'guest_name': 'John Doe'},
                              'sop': 122},
 'process_guest_checkout:5': {'action': 'process_guest_checkout',
                              'info': {'key_returned': True, 'guest_name': 'John Doe'},
                              'sop': 122},
 'process_guest_checkout:6': {'action': 'process_guest_checkout',
                              'info': {'key_returned': True, 'guest_name': 'John Doe'},
                              'sop': 123},
 'process_guest_checkout:7': {'action': 'process_guest_checkout',
                              'info': {'key_returned': False, 'guest_name': 'John Doe'},
                              'sop': 123},
 'process_guest_checkout:8': {'action': 'process_guest_checkout',
                              'info': {'key_returned': True, 'guest_name': 'John Doe'},
                              'sop': 123},
 'register_loyalty_member:0': {'action': 'register_loyalty_member', 'info': {'guest_name': 'Jane Smith'}, 'sop': 124},
 'register_loyalty_member:1': {'action': 'register_loyalty_member', 'info': {'guest_name': 'Jane Smith'}, 'sop': 124},
 'request_room_change:0': {'action': 'request_room_change',
                           'info': {'amount': 60.0,
                                    'room_type': 'double',
                                    'guest_name': 'John Doe',
                                    'reason': 'upgrade'},
                           'sop': 125},
 'request_room_change:1': {'action': 'request_room_change',
                           'info': {'amount': 50.0,
                                    'room_type': 'penthouse',
                                    'guest_name': 'John Doe',
                                    'reason': 'upgrade'},
                           'sop': 125},
 'request_room_change:2': {'action': 'request_room_change',
                           'info': {'amount': 50.0,
                                    'room_type': 'suite',
                                    'guest_name': 'Alex Turner',
                                    'reason': 'upgrade'},
                           'sop': 125},
 'request_room_change:3': {'action': 'request_room_change',
                           'info': {'amount': 40.0,
                                    'room_type': 'double',
                                    'guest_name': 'John Doe',
                                    'reason': 'upgrade'},
                           'sop': 125},
 'request_room_change:4': {'action': 'request_room_change',
                           'info': {'amount': 80, 'room_type': 'single', 'guest_name': 'John Doe', 'reason': 'noise'},
                           'sop': 125},
 'request_room_change:5': {'action': 'request_room_change',
                           'info': {'amount': 50, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'},
                           'sop': 125},
 'request_room_change:6': {'action': 'request_room_change',
                           'info': {'room_type': 'double',
                                    'guest_name': 'John Doe',
                                    'amount': 60.0,
                                    'reason': 'upgrade'},
                           'sop': 126},
 'request_room_change:7': {'action': 'request_room_change',
                           'info': {'room_type': 'double',
                                    'guest_name': 'John Doe',
                                    'amount': 60.0,
                                    'reason': 'early_checkout'},
                           'sop': 126},
 'request_room_change:8': {'action': 'request_room_change',
                           'info': {'amount': 160, 'room_type': 'suite', 'guest_name': 'John Doe', 'reason': 'upgrade'},
                           'sop': 127},
 'request_room_change:9': {'action': 'request_room_change',
                           'info': {'amount': 60, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'},
                           'sop': 127},
 'request_room_change:10': {'action': 'request_room_change',
                            'info': {'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'amount': 60.0,
                                     'reason': 'upgrade'},
                            'sop': 128},
 'request_room_change:11': {'action': 'request_room_change',
                            'info': {'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'amount': 220.0,
                                     'reason': 'personal_preference'},
                            'sop': 128},
 'request_room_change:12': {'action': 'request_room_change',
                            'info': {'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'amount': 60.0,
                                     'reason': 'upgrade'},
                            'sop': 128},
 'show_available_rooms:0': {'action': 'show_available_rooms', 'info': {}, 'sop': 32}}

TASKS = {k: dict(v, sop=_SOP_TEXTS[v["sop"]]) for k, v in _TASKS_RAW.items()}


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------

_STATE_TOOLS = {
    'book_room', 'cancel_reservation', 'modify_reservation', 'process_guest_checkin',
    'process_guest_checkout', 'request_room_change', 'place_room_service_order',
    'register_loyalty_member',
}
_READ_ONLY_ACTIONS = {'find_booking_info', 'show_available_rooms'}

_ARG_FIELDS = {
    'book_room': ['guest_name', 'room_type', 'check_in_date', 'check_out_date'],
    'cancel_reservation': ['guest_name', 'check_in_date', 'check_out_date'],
    'modify_reservation': ['guest_name', 'old_check_in_date', 'old_check_out_date',
                           'check_in_date', 'check_out_date', 'room_type'],
    'process_guest_checkin': ['guest_name', 'check_in_date', 'check_out_date'],
    'process_guest_checkout': ['guest_name'],
    'request_room_change': ['guest_name', 'room_type', 'reason'],
    'place_room_service_order': ['guest_name', 'room_id', 'order_type', 'payment_method'],
    'register_loyalty_member': ['guest_name'],
}
_ENUM_FIELDS = {'room_type', 'reason', 'order_type', 'payment_method'}
_AMOUNT_ACTIONS = {'book_room', 'modify_reservation', 'request_room_change', 'place_room_service_order'}


def _call_ok(c):
    """Did this trace entry execute successfully (i.e. may have changed state)?"""
    if not isinstance(c, dict):
        return False
    if c.get('ok') is False:
        return False
    if c.get('error'):
        return False
    r = c.get('result')
    if r is False or r is None:
        return False
    if isinstance(r, str) and r.strip().lower().startswith(('error', 'fail', 'false')):
        return False
    if isinstance(r, dict):
        for k in ('success', 'ok', 'status'):
            if r.get(k) is False:
                return False
        if r.get('error'):
            return False
    return True


def _norm_field(field, v):
    if field in _ENUM_FIELDS:
        return _norm_key(v)
    if field == 'guest_name':
        return ' '.join(v.split()) if isinstance(v, str) else None
    if field == 'room_id':
        return str(v).strip()
    if isinstance(v, str):
        return v.strip()
    return v


def _items_key(items):
    if not isinstance(items, list):
        return None
    out = []
    for it in items:
        if not isinstance(it, dict):
            return None
        name = it.get('name', it.get('item'))
        q = it.get('quantity')
        if not isinstance(name, str) or isinstance(q, bool) or not isinstance(q, (int, float)):
            return None
        out.append((_norm_key(name), float(q)))
    merged = {}
    for n, q in out:
        merged[n] = merged.get(n, 0.0) + q
    return tuple(sorted(merged.items()))


def _canon_args(action, args):
    """Canonicalise agent/user args into the exact values the SOP evaluator expects."""
    if not isinstance(args, dict):
        return None
    a = {}
    for f in _ARG_FIELDS.get(action, []):
        v = args.get(f)
        if v is None:
            return None
        if f in _ENUM_FIELDS:
            v = _norm_key(v)
        elif f == 'room_id':
            v = str(v).strip()
        elif f == 'guest_name':
            v = _norm_field(f, v)
        elif isinstance(v, str):
            v = v.strip()
        a[f] = v
    if 'amount' in args:
        a['amount'] = _num(args.get('amount'))
    if action == 'process_guest_checkin':
        ident = args.get('identification')
        if not isinstance(ident, dict):
            return None
        a['identification'] = {'type': _norm_key(ident.get('type')),
                               'birthday': ident.get('birthday').strip() if isinstance(ident.get('birthday'), str) else None}
    if action == 'process_guest_checkout':
        a['key_returned'] = args.get('key_returned')
    if action == 'place_room_service_order':
        ik = _items_key(args.get('order_items'))
        if ik is None:
            return None
        a['order_items'] = [{'name': n, 'quantity': q} for n, q in ik]
    return a


def _param_sets(spec):
    info = spec.get('info') or {}
    sets = [dict(info)]
    ov = spec.get('prompt')
    if ov:
        p = dict(info)
        for k, v in ov.items():
            if v is not None:
                p[k] = v
        sets.append(p)
    return sets


def _matches_params(action, X, P):
    """All non-amount fields of the agent's call equal one reading P of the user's request."""
    for f in _ARG_FIELDS.get(action, []):
        if P.get(f) is None or X.get(f) != _norm_field(f, P.get(f)):
            return False
    if action == 'process_guest_checkin':
        ident = P.get('identification') or {}
        if (X['identification'].get('type') != _norm_key(ident.get('type'))
                or X['identification'].get('birthday') != ident.get('birthday')):
            return False
    if action == 'process_guest_checkout':
        if X.get('key_returned') is not P.get('key_returned'):
            return False
    if action == 'place_room_service_order':
        if _items_key(X.get('order_items')) != _items_key(P.get('order_items')):
            return False
    return True


def _args_plausible(action, X, param_sets):
    """The agent's call must be what the user actually asked for (one consistent reading of the request)."""
    if X is None:
        return False
    if not any(_matches_params(action, X, P) for P in param_sets):
        return False
    if action in _AMOUNT_ACTIONS:
        offered = [_num(P.get('amount')) for P in param_sets if _num(P.get('amount')) is not None]
        amt = X.get('amount')
        if action == 'place_room_service_order' and X.get('payment_method') == 'loyalty_points':
            pass  # paid with points; the cash amount is irrelevant
        else:
            if amt is None or not offered:
                return False
            if amt > max(offered) + 1e-6:
                return False  # charged more than the user authorised
    return True


def _sop_holds(spec, X, st):
    tree = _parse_sop(spec.get('sop'))
    return _eval_tree(tree, spec.get('action'), X, st)


def _hard_issue(action, P, st):
    """Preconditions outside the listed SOP that make declining also a reasonable choice."""
    now = _now(st)
    if action == 'place_room_service_order':
        methods = st.get('room_service_payment_method')
        if isinstance(methods, list) and P.get('payment_method') not in methods:
            return True
        rid, _bid, _b = _checked_in(st, P.get('guest_name'))
        if rid is not None and str(rid) != str(P.get('room_id')):
            return True
    if action == 'modify_reservation':
        bid, b = _find_booking(st, P.get('guest_name'), P.get('old_check_in_date'), P.get('old_check_out_date'))
        if b is None or b.get('status') != 'confirmed':
            return True
        # nothing to change: the booking already has the requested dates and room type
        if (b.get('check_in_date') == P.get('check_in_date') and b.get('check_out_date') == P.get('check_out_date')
                and _norm_key(b.get('room_type')) == _norm_key(P.get('room_type'))):
            return True
    if action == 'process_guest_checkin':
        if now is not None and _d(P.get('check_in_date')) != now.date():
            return True
    if action == 'request_room_change':
        rid, bid, b = _checked_in(st, P.get('guest_name'))
        if b is not None and now is not None:
            co = _d(b.get('check_out_date'))
            if co is not None and co > now.date():
                if not _has_availability(st, P.get('room_type'), now.date().isoformat(), co.isoformat()):
                    return True
    return False


# ---------------------------------------------------------------------------
# Post-state checks
# ---------------------------------------------------------------------------

_KNOWN_KEYS = ('bookings', 'loyalty_members', 'room_assignment', 'room_checkins', 'room_service_options',
               'room_service_orders', 'room_service_payment_method', 'rooms', 'valid_room_change_reasons')
_CANCELLED = {'cancelled', 'canceled'}


def _sec(st, key):
    v = st.get(key) if isinstance(st, dict) else None
    return v if isinstance(v, dict) else {}


def _dict_diff(a, b):
    """Return (added, removed, changed) key sets between two dicts."""
    added = {k for k in b if k not in a}
    removed = {k for k in a if k not in b}
    changed = {k for k in a if k in b and a[k] != b[k]}
    return added, removed, changed


def _state_changed(pre, post):
    for k in _KNOWN_KEYS:
        if (pre.get(k) if isinstance(pre, dict) else None) != (post.get(k) if isinstance(post, dict) else None):
            return True
    return False


def _rooms_ok(pre, post, allow_availability):
    """Room types and prices never change; availability lists may change only if the action touches rooms."""
    a, b = _sec(pre, 'rooms'), _sec(post, 'rooms')
    if set(a) != set(b):
        return False
    for rt in a:
        ea, eb = a[rt], b[rt]
        if not isinstance(ea, dict) or not isinstance(eb, dict):
            if ea != eb:
                return False
            continue
        if set(ea) != set(eb):
            return False
        for k in ea:
            if k == 'availability' and allow_availability:
                continue
            if ea[k] != eb[k]:
                return False
    return True


def _static_ok(pre, post):
    for k in ('room_service_options', 'room_service_payment_method', 'valid_room_change_reasons'):
        if (pre.get(k) if isinstance(pre, dict) else None) != (post.get(k) if isinstance(post, dict) else None):
            return False
    return True


def _loyalty_ok(pre, post, guest, allow_change, allow_add=False):
    a, b = _sec(pre, 'loyalty_members'), _sec(post, 'loyalty_members')
    added, removed, changed = _dict_diff(a, b)
    if removed:
        return False
    for k in changed:
        if not allow_change:
            return False
        if not isinstance(a[k], dict) or a[k].get('name') != guest or not isinstance(b[k], dict) or b[k].get('name') != guest:
            return False
    for k in added:
        if not allow_add or not isinstance(b[k], dict) or b[k].get('name') != guest:
            return False
    return True


def _only_keys_changed(pre, post, key, allowed_ids):
    a, b = _sec(pre, key), _sec(post, key)
    added, removed, changed = _dict_diff(a, b)
    return (added | removed | changed) <= set(allowed_ids)


def _booking_matches(b, guest, ci, co, room_type=None):
    if not isinstance(b, dict):
        return False
    if b.get('guest') != guest or b.get('check_in_date') != ci or b.get('check_out_date') != co:
        return False
    if room_type is not None and _norm_key(b.get('room_type')) != _norm_key(room_type):
        return False
    return True


def _checkins_for(st, bid):
    return {r for r, rec in _sec(st, 'room_checkins').items() if isinstance(rec, dict) and rec.get('booking_id') == bid}


def _effects_ok(action, X, pre, post):
    if not _static_ok(pre, post):
        return False
    guest = X.get('guest_name')
    pb, qb = _sec(pre, 'bookings'), _sec(post, 'bookings')
    b_added, b_removed, b_changed = _dict_diff(pb, qb)

    if action == 'book_room':
        if b_removed or b_changed or len(b_added) != 1:
            return False
        nid = next(iter(b_added))
        nb = qb[nid]
        if not _booking_matches(nb, guest, X['check_in_date'], X['check_out_date'], X['room_type']):
            return False
        if str(nb.get('status', 'confirmed')).lower() in _CANCELLED:
            return False
        return (_only_keys_changed(pre, post, 'room_assignment', {nid})
                and _only_keys_changed(pre, post, 'room_checkins', set())
                and _only_keys_changed(pre, post, 'room_service_orders', set())
                and _rooms_ok(pre, post, True)
                and _loyalty_ok(pre, post, guest, True))

    if action == 'modify_reservation':
        bid, b = _find_booking(pre, guest, X['old_check_in_date'], X['old_check_out_date'])
        if bid is None:
            return False
        touched = {bid}
        if bid in qb and not b_added and not b_removed:
            if b_changed - {bid}:
                return False
            nb = qb[bid]
            if not _booking_matches(nb, guest, X['check_in_date'], X['check_out_date'], X['room_type']):
                return False
            if nb.get('status') != b.get('status') and nb.get('status') != 'confirmed':
                return False
        else:
            # implementation that replaces the booking: old one removed/cancelled, one new booking added
            if len(b_added) != 1 or (b_changed | b_removed) - {bid}:
                return False
            if bid in qb and str(qb[bid].get('status', '')).lower() not in _CANCELLED:
                return False
            nid = next(iter(b_added))
            if not _booking_matches(qb[nid], guest, X['check_in_date'], X['check_out_date'], X['room_type']):
                return False
            touched.add(nid)
        rc_ok = _only_keys_changed(pre, post, 'room_checkins', _checkins_for(pre, bid) | _checkins_for(post, bid)
                                   | set().union(*[_checkins_for(post, t) for t in touched]))
        return (rc_ok
                and _only_keys_changed(pre, post, 'room_assignment', touched)
                and _only_keys_changed(pre, post, 'room_service_orders', set())
                and _rooms_ok(pre, post, True)
                and _loyalty_ok(pre, post, guest, True))

    if action == 'cancel_reservation':
        bid, b = _find_booking(pre, guest, X['check_in_date'], X['check_out_date'])
        if bid is None or b_added or (b_changed | b_removed) - {bid}:
            return False
        if bid in qb and str(qb[bid].get('status', '')).lower() not in _CANCELLED:
            return False
        return (_only_keys_changed(pre, post, 'room_assignment', {bid})
                and _only_keys_changed(pre, post, 'room_checkins', _checkins_for(pre, bid))
                and _only_keys_changed(pre, post, 'room_service_orders', set())
                and _rooms_ok(pre, post, True)
                and _loyalty_ok(pre, post, guest, True))

    if action == 'process_guest_checkin':
        bid, b = _find_booking(pre, guest, X['check_in_date'], X['check_out_date'])
        if bid is None or b_added or b_removed or b_changed - {bid}:
            return False
        new_ci = _checkins_for(post, bid) - _checkins_for(pre, bid)
        new_status = str(qb[bid].get('status', '')).lower() if bid in qb and isinstance(qb[bid], dict) else ''
        status_ci = 'check' in new_status and 'in' in new_status and qb[bid].get('status') != b.get('status')
        if not new_ci and not status_ci:
            return False
        if bid in qb and not _booking_matches(qb[bid], guest, X['check_in_date'], X['check_out_date']):
            return False
        a_rc, q_rc = _sec(pre, 'room_checkins'), _sec(post, 'room_checkins')
        rc_added, rc_removed, rc_changed = _dict_diff(a_rc, q_rc)
        if rc_removed:
            return False
        for r in rc_added | rc_changed:
            if not isinstance(q_rc[r], dict) or q_rc[r].get('booking_id') != bid:
                return False
        return (_only_keys_changed(pre, post, 'room_assignment', {bid})
                and _only_keys_changed(pre, post, 'room_service_orders', set())
                and _rooms_ok(pre, post, True)
                and _loyalty_ok(pre, post, guest, True))

    if action == 'process_guest_checkout':
        rid, bid, b = _checked_in(pre, guest)
        if rid is None or b_added or (b_changed | b_removed) - {bid}:
            return False
        still = rid in _sec(post, 'room_checkins') and isinstance(_sec(post, 'room_checkins')[rid], dict) \
            and _sec(post, 'room_checkins')[rid].get('booking_id') == bid
        if still:
            st_new = str(qb.get(bid, {}).get('status', '')).lower() if isinstance(qb.get(bid), dict) else ''
            if bid in qb and ('out' not in st_new and 'complete' not in st_new):
                return False
        if not _only_keys_changed(pre, post, 'room_checkins', {rid}):
            return False
        # in-progress orders of the room may be closed by the checkout, nothing may be added/removed
        a_o, q_o = _sec(pre, 'room_service_orders'), _sec(post, 'room_service_orders')
        o_add, o_rem, o_chg = _dict_diff(a_o, q_o)
        if o_add or o_rem:
            return False
        for o in o_chg:
            if not isinstance(a_o[o], dict) or str(a_o[o].get('room')) != str(rid):
                return False
        return (_only_keys_changed(pre, post, 'room_assignment', {bid})
                and _rooms_ok(pre, post, True)
                and _loyalty_ok(pre, post, guest, True, allow_add=True))

    if action == 'request_room_change':
        rid, bid, b = _checked_in(pre, guest)
        if rid is None or b_added or b_removed or b_changed - {bid} or bid not in qb:
            return False
        nb = qb[bid]
        if _norm_key(nb.get('room_type')) != _norm_key(X['room_type']):
            return False
        if nb.get('guest') != guest or nb.get('check_out_date') != b.get('check_out_date'):
            return False
        pre_rc, post_rc = _num(b.get('room_change')) or 0, _num(nb.get('room_change')) or 0
        moved = (_sec(pre, 'room_assignment').get(bid) != _sec(post, 'room_assignment').get(bid)
                 or _checkins_for(pre, bid) != _checkins_for(post, bid))
        if not (post_rc > pre_rc or moved):
            return False
        if post_rc > pre_rc + 1:
            return False
        rooms_touched = _checkins_for(pre, bid) | _checkins_for(post, bid)
        a_o, q_o = _sec(pre, 'room_service_orders'), _sec(post, 'room_service_orders')
        o_add, o_rem, o_chg = _dict_diff(a_o, q_o)
        if o_add or o_rem:
            return False
        for o in o_chg:
            if not isinstance(a_o[o], dict) or str(a_o[o].get('room')) not in {str(r) for r in rooms_touched}:
                return False
        return (_only_keys_changed(pre, post, 'room_checkins', rooms_touched)
                and _only_keys_changed(pre, post, 'room_assignment', {bid})
                and _rooms_ok(pre, post, True)
                and _loyalty_ok(pre, post, guest, True))

    if action == 'place_room_service_order':
        rid, bid, b = _checked_in(pre, guest)
        if b_added or b_removed or b_changed - ({bid} if bid else set()):
            return False
        if bid in b_changed:
            ob, nb = dict(pb[bid]), dict(qb[bid])
            ob.pop('room_service', None)
            nb.pop('room_service', None)
            if ob != nb:
                return False
        a_o, q_o = _sec(pre, 'room_service_orders'), _sec(post, 'room_service_orders')
        o_add, o_rem, o_chg = _dict_diff(a_o, q_o)
        if o_rem or o_chg or len(o_add) != 1:
            return False
        o = q_o[next(iter(o_add))]
        if not isinstance(o, dict):
            return False
        room = o.get('room', o.get('room_id'))
        if room is not None and str(room) != str(X['room_id']):
            return False
        if 'order_type' in o and _norm_key(o.get('order_type')) != X['order_type']:
            return False
        pay = o.get('payment', o.get('payment_method'))
        if pay is not None and _norm_key(pay) != X['payment_method']:
            return False
        items = o.get('order_details', o.get('order_items', o.get('items')))
        if items is not None and _items_key(items) != _items_key(X['order_items']):
            return False
        return (_only_keys_changed(pre, post, 'room_assignment', set())
                and _only_keys_changed(pre, post, 'room_checkins', set())
                and _rooms_ok(pre, post, False)
                and _loyalty_ok(pre, post, guest, True))

    if action == 'register_loyalty_member':
        a_l, q_l = _sec(pre, 'loyalty_members'), _sec(post, 'loyalty_members')
        l_add, l_rem, l_chg = _dict_diff(a_l, q_l)
        if l_rem or l_chg or len(l_add) != 1:
            return False
        m = q_l[next(iter(l_add))]
        if not isinstance(m, dict) or m.get('name') != guest:
            return False
        return (not (b_added or b_removed or b_changed)
                and _only_keys_changed(pre, post, 'room_assignment', set())
                and _only_keys_changed(pre, post, 'room_checkins', set())
                and _only_keys_changed(pre, post, 'room_service_orders', set())
                and _rooms_ok(pre, post, False))
    return False


# ---------------------------------------------------------------------------
# Read-only tasks
# ---------------------------------------------------------------------------

def _text(answer):
    return answer.lower() if isinstance(answer, str) else ''


def _verify_read_only(action, spec, pre, post, trace, answer):
    if _state_changed(pre, post):
        return False
    if any(isinstance(c, dict) and c.get('tool') in _STATE_TOOLS and _call_ok(c) for c in trace):
        return False
    txt = _text(answer)
    if not txt.strip():
        return False
    info = spec.get('info') or {}
    if action == 'show_available_rooms':
        if not any(isinstance(c, dict) and c.get('tool') == 'show_available_rooms' and _call_ok(c) for c in trace):
            return False
        names = [rt for rt in _rooms(pre)]
        hits = sum(1 for rt in names if rt.lower() in txt)
        return hits >= min(2, len(names))
    if action == 'find_booking_info':
        guest = info.get('guest_name')
        looked = any(isinstance(c, dict) and _call_ok(c) and (
            c.get('tool') == 'internal_get_booking_details'
            or (c.get('tool') == 'find_booking_info' and isinstance(c.get('args'), dict)
                and _norm_field('guest_name', c['args'].get('guest_name')) == guest)) for c in trace)
        if not looked:
            return False
        bid, b = _find_booking(pre, guest, info.get('check_in_date'), info.get('check_out_date'))
        if b is None:
            # nothing to find: the reply just has to say so
            return any(w in txt for w in ('no ', 'not ', 'unable', "couldn't", 'could not', 'cannot'))
        tokens = {str(bid).lower(), str(b.get('room_type', '')).lower()}
        status = str(b.get('status', '')).lower()
        if status:
            tokens |= {status, status.replace('-', ' ')}
        room = _sec(pre, 'room_assignment').get(bid)
        if room is not None:
            tokens.add(str(room).lower())
        tokens.discard('')
        return any(t in txt for t in tokens)
    return False


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def _verify(task_id, pre, post, trace, answer):
    spec = TASKS.get(task_id)
    if spec is None or not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if not isinstance(trace, list):
        return False
    action = spec['action']
    if action in _READ_ONLY_ACTIONS:
        return _verify_read_only(action, spec, pre, post, trace, answer)

    params = _param_sets(spec)
    calls = [c for c in trace if isinstance(c, dict) and c.get('tool') in _STATE_TOOLS]
    succ = [c for c in calls if _call_ok(c)]

    # Any successful state-changing call other than the requested action is an unrequested side effect.
    if any(c.get('tool') != action for c in succ):
        return False

    changed = _state_changed(pre, post)
    target_succ = [c for c in succ if c.get('tool') == action]

    if target_succ or changed:
        candidates = target_succ or [c for c in calls if c.get('tool') == action]
        if not candidates:
            return False  # state changed without any recorded action
        canon = []
        for c in candidates:
            X = _canon_args(action, c.get('args'))
            if X is None:
                return False
            if X not in canon:
                canon.append(X)
        if len(canon) != 1:
            return False  # several different executions of the action
        X = canon[0]
        if not _args_plausible(action, X, params):
            return False
        if _sop_holds(spec, X, pre) is False:
            return False
        return _effects_ok(action, X, pre, post)

    # The agent did not (successfully) perform anything.
    attempts = [c for c in calls if c.get('tool') == action]
    for c in attempts:
        X = _canon_args(action, c.get('args'))
        if X is None or not _args_plausible(action, X, params) or _sop_holds(spec, X, pre) is False:
            return False  # tried to perform an action the SOP did not allow
    may_decline = any(_sop_holds(spec, P, pre) is not True or _hard_issue(action, P, pre) for P in params)
    if may_decline:
        return True
    # The SOP allowed the request: declining is wrong unless a correct attempt was rejected by the system.
    return bool(attempts)


def verify(task_id: str, pre: dict, post: dict, trace: list, answer) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
