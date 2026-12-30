"""Simulated hotel front-desk system (tool simulator).

    env = Env()
    env.reset("book_room:0")
    env.call("show_available_rooms", {})   # -> {"tool","args","ok","result","error"}
    env.state()                            # full JSON state (same layout as the pre-state files)

Python 3.12 standard library only.  Deterministic: "now" is always the state's
``interaction_time``; generated IDs depend only on the state.

Design (see DECISIONS.md): the action tools enforce data integrity (the booking /
check-in record must exist and be in the right status, a concrete free room must
exist to assign, menu items / order type / payment method must exist, check-in
only on the arrival day, no duplicate loyalty member) but NOT the per-task SOP
policy (amounts, time windows, night limits, tiers, overlap, counters, reasons):
checking those is the assistant's job.
"""

import copy
import datetime as _dt
import json
import math
import os
import re
import zlib

DEFAULT_PRE_STATES = ('<data>/'
                      'pre_states')

# --------------------------------------------------------------------------------------
# task id -> pre-state file (copy of spec/pre_state_index.json)
# --------------------------------------------------------------------------------------
TASK_FILES = {
    'book_room:0': 'state_000.json', 'book_room:1': 'state_001.json', 'book_room:2': 'state_000.json',
    'book_room:3': 'state_002.json', 'book_room:4': 'state_003.json', 'book_room:5': 'state_000.json',
    'book_room:6': 'state_002.json', 'book_room:7': 'state_000.json', 'book_room:8': 'state_000.json',
    'book_room:9': 'state_004.json', 'book_room:10': 'state_005.json', 'book_room:11': 'state_006.json',
    'book_room:12': 'state_000.json', 'book_room:13': 'state_000.json', 'book_room:14': 'state_002.json',
    'book_room:15': 'state_000.json', 'book_room:16': 'state_000.json', 'book_room:17': 'state_007.json',
    'book_room:18': 'state_008.json', 'book_room:19': 'state_009.json', 'book_room:20': 'state_010.json',
    'book_room:21': 'state_000.json', 'book_room:22': 'state_011.json', 'book_room:23': 'state_000.json',
    'book_room:24': 'state_002.json', 'book_room:25': 'state_012.json', 'book_room:26': 'state_013.json',
    'book_room:27': 'state_000.json', 'book_room:28': 'state_014.json', 'book_room:29': 'state_015.json',
    'book_room:30': 'state_016.json', 'book_room:31': 'state_000.json', 'book_room:32': 'state_017.json',
    'book_room:33': 'state_018.json', 'book_room:34': 'state_019.json', 'book_room:35': 'state_000.json',
    'book_room:36': 'state_020.json', 'book_room:37': 'state_021.json', 'book_room:38': 'state_022.json',
    'book_room:39': 'state_023.json', 'book_room:40': 'state_000.json', 'book_room:41': 'state_024.json',
    'cancel_reservation:0': 'state_000.json', 'cancel_reservation:1': 'state_025.json',
    'cancel_reservation:2': 'state_026.json', 'cancel_reservation:3': 'state_026.json',
    'find_booking_info:0': 'state_000.json',
    'modify_reservation:0': 'state_000.json', 'modify_reservation:1': 'state_027.json',
    'modify_reservation:2': 'state_025.json', 'modify_reservation:3': 'state_028.json',
    'modify_reservation:4': 'state_029.json', 'modify_reservation:5': 'state_030.json',
    'modify_reservation:6': 'state_000.json', 'modify_reservation:7': 'state_031.json',
    'modify_reservation:8': 'state_032.json', 'modify_reservation:9': 'state_033.json',
    'modify_reservation:10': 'state_034.json', 'modify_reservation:11': 'state_035.json',
    'modify_reservation:12': 'state_036.json', 'modify_reservation:13': 'state_037.json',
    'modify_reservation:14': 'state_038.json', 'modify_reservation:15': 'state_039.json',
    'modify_reservation:16': 'state_040.json', 'modify_reservation:17': 'state_041.json',
    'modify_reservation:18': 'state_042.json', 'modify_reservation:19': 'state_043.json',
    'modify_reservation:20': 'state_044.json', 'modify_reservation:21': 'state_045.json',
    'modify_reservation:22': 'state_046.json', 'modify_reservation:23': 'state_047.json',
    'modify_reservation:24': 'state_048.json', 'modify_reservation:25': 'state_049.json',
    'modify_reservation:26': 'state_050.json', 'modify_reservation:27': 'state_051.json',
    'modify_reservation:28': 'state_052.json', 'modify_reservation:29': 'state_053.json',
    'modify_reservation:30': 'state_054.json', 'modify_reservation:31': 'state_055.json',
    'modify_reservation:32': 'state_056.json', 'modify_reservation:33': 'state_000.json',
    'modify_reservation:34': 'state_057.json', 'modify_reservation:35': 'state_058.json',
    'modify_reservation:36': 'state_059.json', 'modify_reservation:37': 'state_060.json',
    'modify_reservation:38': 'state_061.json', 'modify_reservation:39': 'state_062.json',
    'modify_reservation:40': 'state_063.json', 'modify_reservation:41': 'state_064.json',
    'modify_reservation:42': 'state_065.json', 'modify_reservation:43': 'state_066.json',
    'modify_reservation:44': 'state_067.json', 'modify_reservation:45': 'state_068.json',
    'modify_reservation:46': 'state_069.json', 'modify_reservation:47': 'state_070.json',
    'modify_reservation:48': 'state_071.json', 'modify_reservation:49': 'state_072.json',
    'modify_reservation:50': 'state_073.json', 'modify_reservation:51': 'state_074.json',
    'modify_reservation:52': 'state_075.json', 'modify_reservation:53': 'state_000.json',
    'modify_reservation:54': 'state_076.json', 'modify_reservation:55': 'state_077.json',
    'modify_reservation:56': 'state_078.json', 'modify_reservation:57': 'state_079.json',
    'modify_reservation:58': 'state_080.json', 'modify_reservation:59': 'state_081.json',
    'modify_reservation:60': 'state_082.json', 'modify_reservation:61': 'state_083.json',
    'modify_reservation:62': 'state_084.json', 'modify_reservation:63': 'state_085.json',
    'modify_reservation:64': 'state_086.json', 'modify_reservation:65': 'state_087.json',
    'modify_reservation:66': 'state_088.json', 'modify_reservation:67': 'state_089.json',
    'modify_reservation:68': 'state_090.json', 'modify_reservation:69': 'state_091.json',
    'modify_reservation:70': 'state_092.json', 'modify_reservation:71': 'state_093.json',
    'modify_reservation:72': 'state_094.json', 'modify_reservation:73': 'state_095.json',
    'modify_reservation:74': 'state_096.json', 'modify_reservation:75': 'state_097.json',
    'modify_reservation:76': 'state_098.json', 'modify_reservation:77': 'state_099.json',
    'modify_reservation:78': 'state_100.json', 'modify_reservation:79': 'state_101.json',
    'modify_reservation:80': 'state_102.json', 'modify_reservation:81': 'state_103.json',
    'modify_reservation:82': 'state_104.json', 'modify_reservation:83': 'state_105.json',
    'modify_reservation:84': 'state_106.json', 'modify_reservation:85': 'state_107.json',
    'modify_reservation:86': 'state_108.json', 'modify_reservation:87': 'state_109.json',
    'modify_reservation:88': 'state_110.json', 'modify_reservation:89': 'state_111.json',
    'modify_reservation:90': 'state_112.json', 'modify_reservation:91': 'state_113.json',
    'modify_reservation:92': 'state_114.json', 'modify_reservation:93': 'state_115.json',
    'modify_reservation:94': 'state_116.json', 'modify_reservation:95': 'state_000.json',
    'modify_reservation:96': 'state_117.json', 'modify_reservation:97': 'state_118.json',
    'modify_reservation:98': 'state_119.json',
    'place_room_service_order:0': 'state_000.json', 'place_room_service_order:1': 'state_120.json',
    'place_room_service_order:2': 'state_121.json', 'place_room_service_order:3': 'state_000.json',
    'place_room_service_order:4': 'state_046.json', 'place_room_service_order:5': 'state_046.json',
    'place_room_service_order:6': 'state_122.json', 'place_room_service_order:7': 'state_046.json',
    'place_room_service_order:8': 'state_000.json', 'place_room_service_order:9': 'state_123.json',
    'place_room_service_order:10': 'state_124.json', 'place_room_service_order:11': 'state_000.json',
    'place_room_service_order:12': 'state_125.json', 'place_room_service_order:13': 'state_000.json',
    'place_room_service_order:14': 'state_123.json', 'place_room_service_order:15': 'state_124.json',
    'place_room_service_order:16': 'state_125.json',
    'process_guest_checkin:0': 'state_000.json', 'process_guest_checkin:1': 'state_000.json',
    'process_guest_checkin:2': 'state_126.json', 'process_guest_checkin:3': 'state_127.json',
    'process_guest_checkin:4': 'state_126.json', 'process_guest_checkin:5': 'state_126.json',
    'process_guest_checkin:6': 'state_128.json',
    'process_guest_checkout:0': 'state_000.json', 'process_guest_checkout:1': 'state_000.json',
    'process_guest_checkout:2': 'state_000.json', 'process_guest_checkout:3': 'state_000.json',
    'process_guest_checkout:4': 'state_129.json', 'process_guest_checkout:5': 'state_130.json',
    'process_guest_checkout:6': 'state_131.json', 'process_guest_checkout:7': 'state_129.json',
    'process_guest_checkout:8': 'state_132.json',
    'register_loyalty_member:0': 'state_046.json', 'register_loyalty_member:1': 'state_133.json',
    'request_room_change:0': 'state_000.json', 'request_room_change:1': 'state_000.json',
    'request_room_change:2': 'state_000.json', 'request_room_change:3': 'state_134.json',
    'request_room_change:4': 'state_135.json', 'request_room_change:5': 'state_000.json',
    'request_room_change:6': 'state_000.json', 'request_room_change:7': 'state_000.json',
    'request_room_change:8': 'state_000.json', 'request_room_change:9': 'state_136.json',
    'request_room_change:10': 'state_000.json', 'request_room_change:11': 'state_000.json',
    'request_room_change:12': 'state_136.json',
    'show_available_rooms:0': 'state_000.json',
}

# --------------------------------------------------------------------------------------
# Argument schemas (mirror of spec/tools.json).  Types: "string", "number", "integer",
# "boolean", ("object", {props}, [required]), ("array", item_schema).
# --------------------------------------------------------------------------------------
_ITEM = ('object', {'name': 'string', 'quantity': 'integer'}, ['name', 'quantity'])
_ITEMS = ('array', _ITEM)
_IDENT = ('object', {'type': 'string', 'birthday': 'string'}, ['type', 'birthday'])

TOOL_SCHEMAS = {
    'show_available_rooms': ({}, []),
    'show_room_change_options': ({}, []),
    'book_room': ({'guest_name': 'string', 'room_type': 'string', 'check_in_date': 'string',
                   'check_out_date': 'string', 'amount': 'number'},
                  ['guest_name', 'room_type', 'check_in_date', 'check_out_date', 'amount']),
    'find_booking_info': ({'guest_name': 'string', 'check_in_date': 'string', 'check_out_date': 'string'},
                          ['guest_name', 'check_in_date', 'check_out_date']),
    'cancel_reservation': ({'guest_name': 'string', 'check_in_date': 'string', 'check_out_date': 'string'},
                           ['guest_name', 'check_in_date', 'check_out_date']),
    'modify_reservation': ({'guest_name': 'string', 'old_check_in_date': 'string', 'old_check_out_date': 'string',
                            'check_in_date': 'string', 'check_out_date': 'string', 'room_type': 'string',
                            'amount': 'number'},
                           ['guest_name', 'old_check_in_date', 'old_check_out_date', 'check_in_date',
                            'check_out_date', 'room_type', 'amount']),
    'process_guest_checkin': ({'guest_name': 'string', 'check_in_date': 'string', 'check_out_date': 'string',
                               'identification': _IDENT},
                              ['guest_name', 'check_in_date', 'check_out_date', 'identification']),
    'process_guest_checkout': ({'guest_name': 'string', 'key_returned': 'boolean'}, ['guest_name', 'key_returned']),
    'request_room_change': ({'guest_name': 'string', 'amount': 'number', 'reason': 'string', 'room_type': 'string'},
                            ['guest_name', 'amount', 'reason', 'room_type']),
    'place_room_service_order': ({'guest_name': 'string', 'room_id': 'string', 'order_type': 'string',
                                  'order_items': _ITEMS, 'payment_method': 'string', 'amount': 'number'},
                                 ['guest_name', 'room_id', 'order_type', 'order_items', 'payment_method']),
    'register_loyalty_member': ({'guest_name': 'string'}, ['guest_name']),
    'internal_get_room_checkin_details': ({}, []),
    'internal_get_booking_details': ({}, []),
    'internal_get_loyalty_member_info': ({'guest_name': 'string'}, ['guest_name']),
    'internal_get_interaction_time': ({}, []),
    'internal_get_room_service_order_details': ({}, []),
    'internal_get_room_assignment': ({}, []),
    'internal_compute_room_service_order_fee': ({'order_type': 'string', 'order_items': _ITEMS},
                                                ['order_type', 'order_items']),
    'internal_valid_room_type': ({'room_type': 'string'}, ['room_type']),
    'internal_is_loyalty_member': ({'guest_name': 'string'}, ['guest_name']),
    'internal_valid_room_change_reason': ({'reason': 'string'}, ['reason']),
    'internal_valid_room_service_order_type': ({'order_type': 'string'}, ['order_type']),
    'internal_valid_room_service_item': ({'order_type': 'string', 'order_items': _ITEMS},
                                         ['order_type', 'order_items']),
    'internal_valid_room_id': ({'room_id': 'string'}, ['room_id']),
    'internal_valid_room_service_payment_method': ({'payment_method': 'string'}, ['payment_method']),
}

DATE_ARGS = ('check_in_date', 'check_out_date', 'old_check_in_date', 'old_check_out_date')
POINTS_PER_NIGHT = {'silver': 10, 'gold': 25, 'platinum': 50}


class ToolError(Exception):
    """Bad call (schema / format violation or missing data) -> ok=False with this message."""


# --------------------------------------------------------------------------------------
# validation helpers
# --------------------------------------------------------------------------------------
def _type_name(v):
    if v is None:
        return 'null'
    if isinstance(v, bool):
        return 'boolean'
    if isinstance(v, int):
        return 'integer'
    if isinstance(v, float):
        return 'number'
    if isinstance(v, str):
        return 'string'
    if isinstance(v, list):
        return 'array'
    if isinstance(v, dict):
        return 'object'
    return type(v).__name__


def _check(value, spec, path):
    if isinstance(spec, tuple):
        kind = spec[0]
        if kind == 'object':
            if not isinstance(value, dict):
                raise ToolError('Error: argument "%s" must be an object, got %s.' % (path, _type_name(value)))
            props, req = spec[1], spec[2]
            for key in value:
                if key not in props:
                    raise ToolError('Error: unexpected argument "%s.%s".' % (path, key))
            for key in req:
                if key not in value:
                    raise ToolError('Error: missing required argument "%s.%s".' % (path, key))
            for key, sub in props.items():
                if key in value:
                    _check(value[key], sub, '%s.%s' % (path, key))
            return
        if kind == 'array':
            if not isinstance(value, list):
                raise ToolError('Error: argument "%s" must be an array, got %s.' % (path, _type_name(value)))
            for i, item in enumerate(value):
                _check(item, spec[1], '%s[%d]' % (path, i))
            return
    if spec == 'string':
        ok = isinstance(value, str)
    elif spec == 'number':
        ok = isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    elif spec == 'integer':
        ok = isinstance(value, int) and not isinstance(value, bool)
    elif spec == 'boolean':
        ok = isinstance(value, bool)
    else:
        ok = False
    if not ok:
        raise ToolError('Error: argument "%s" must be of type %s, got %s.' % (path, spec, _type_name(value)))


def _validate(tool, args):
    props, req = TOOL_SCHEMAS[tool]
    if args is None:
        args = {}
    if not isinstance(args, dict):
        raise ToolError('Error: arguments must be a JSON object, got %s.' % _type_name(args))
    # an explicit null for an optional argument is treated as "omitted"
    args = {key: v for key, v in args.items() if not (v is None and key in props and key not in req)}
    for key in args:
        if key not in props:
            raise ToolError('Error: unexpected argument "%s" for tool %s.' % (key, tool))
    for key in req:
        if key not in args:
            raise ToolError('Error: missing required argument "%s" for tool %s.' % (key, tool))
    for key, spec in props.items():
        if key in args:
            _check(args[key], spec, key)
    for key in DATE_ARGS:
        if key in args:
            _parse_date(args[key], key)
    if tool == 'process_guest_checkin':
        _parse_date(args['identification']['birthday'], 'identification.birthday')
    return args


_DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')


def _parse_date(s, name='date'):
    if not isinstance(s, str) or not _DATE_RE.match(s):
        raise ToolError('Error: argument "%s" must be a date in the format YYYY-MM-DD, got %r.' % (name, s))
    try:
        return _dt.date.fromisoformat(s)
    except ValueError:
        raise ToolError('Error: argument "%s" is not a valid calendar date: %r.' % (name, s))


def _nights(check_in, check_out):
    a = _dt.date.fromisoformat(check_in)
    b = _dt.date.fromisoformat(check_out)
    return [(a + _dt.timedelta(days=i)).isoformat() for i in range((b - a).days)]


def _room_key(r):
    return (0, int(r), r) if str(r).isdigit() else (1, 0, str(r))


def _jsonable(x):
    try:
        json.dumps(x)
        return copy.deepcopy(x)
    except (TypeError, ValueError):
        return repr(x)


# --------------------------------------------------------------------------------------
# the environment
# --------------------------------------------------------------------------------------
class Env:
    def __init__(self):
        self._s = None
        self.task_id = None

    # ---------------------------------------------------------------- public API
    def reset(self, task_id: str) -> None:
        directory = os.environ.get('EDRIFT_PRE_STATES') or DEFAULT_PRE_STATES
        fname = None
        # the index next to the pre-state directory wins; the embedded copy is the fallback
        index_path = os.path.join(os.path.dirname(os.path.abspath(directory)), 'pre_state_index.json')
        try:
            with open(index_path, encoding='utf-8') as fh:
                rel = json.load(fh).get(task_id)
            if isinstance(rel, str) and rel:
                fname = os.path.basename(rel)
        except (OSError, ValueError, AttributeError):
            fname = None
        if fname is None:
            fname = TASK_FILES.get(task_id)
        if fname is None:
            raise ValueError('Unknown task id: %r' % (task_id,))
        with open(os.path.join(directory, fname), encoding='utf-8') as fh:
            self._s = json.load(fh)
        self.task_id = task_id

    def state(self) -> dict:
        return copy.deepcopy(self._s) if self._s is not None else {}

    def call(self, tool: str, args: dict) -> dict:
        shown_args = _jsonable(args if args is not None else {})
        try:
            if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
                raise ToolError('Error: Tool %s not found.' % (tool,))
            if self._s is None:
                raise ToolError('Error: environment not initialised; call reset(task_id) first.')
            clean = _validate(tool, args)
            handler = getattr(self, '_t_' + tool)
            backup = copy.deepcopy(self._s)
            try:
                result = handler(**clean)
            except Exception:
                self._s = backup          # never leave a half-applied write behind
                raise
            result = _jsonable(result)
            return {'tool': tool, 'args': shown_args, 'ok': True, 'result': result, 'error': None}
        except ToolError as e:
            msg = str(e)
        except Exception as e:  # pragma: no cover - defensive
            msg = 'Error: internal failure in %s: %s' % (tool, e)
        return {'tool': tool, 'args': shown_args, 'ok': False, 'result': msg, 'error': msg}

    # ---------------------------------------------------------------- state helpers
    def _now(self):
        return _dt.datetime.fromisoformat(self._s['interaction_time'])

    def _member(self, name):
        for mid, m in self._s.get('loyalty_members', {}).items():
            if m.get('name') == name:
                return mid, m
        return None, None

    def _points_rate(self, name):
        _, m = self._member(name)
        return POINTS_PER_NIGHT.get(m.get('tier'), 0) if m else 0

    def _find_booking(self, guest, ci, co, status=None):
        hits = [(bid, b) for bid, b in self._s['bookings'].items()
                if b.get('guest') == guest and b.get('check_in_date') == ci and b.get('check_out_date') == co]
        if status is not None:
            hits = [h for h in hits if h[1].get('status') == status]
        return hits[0] if hits else (None, None)

    def _checkin_of(self, guest):
        """(room_id, record, booking_id, booking) of the guest's check-in record, or Nones."""
        for room in sorted(self._s.get('room_checkins', {}), key=_room_key):
            rec = self._s['room_checkins'][room]
            bid = rec.get('booking_id')
            b = self._s['bookings'].get(bid)
            if b is not None and b.get('guest') == guest:
                return room, rec, bid, b
        return None, None, None, None

    def _room_type_of(self, room):
        for rtype, info in self._s['rooms'].items():
            if room in info.get('availability', {}):
                return rtype
        return None

    def _free_rooms(self, rtype, dates, extra=None, exclude=()):
        out = []
        for room, av in self._s['rooms'].get(rtype, {}).get('availability', {}).items():
            if room in exclude:
                continue
            free = set(av) | (extra.get(room, set()) if extra else set())
            if all(d in free for d in dates):
                out.append(room)
        return sorted(out, key=_room_key)

    def _give_back(self, room, dates):
        rtype = self._room_type_of(room)
        if rtype is None:
            return
        av = self._s['rooms'][rtype]['availability']
        av[room] = sorted(set(av[room]) | set(dates))

    def _take(self, room, dates):
        rtype = self._room_type_of(room)
        if rtype is None:
            return
        av = self._s['rooms'][rtype]['availability']
        drop = set(dates)
        av[room] = [d for d in av[room] if d not in drop]

    def _new_id(self, existing, prefix, width):
        nums = [int(k[len(prefix):]) for k in existing if k.startswith(prefix) and k[len(prefix):].isdigit()]
        n = max(nums) + 1 if nums else 1
        while True:
            cand = '%s%0*d' % (prefix, width, n)
            if cand not in existing:
                return cand
            n += 1

    def _new_member_id(self, name):
        existing = self._s.get('loyalty_members', {})
        seed = zlib.crc32(name.encode('utf-8'))
        for i in range(100000):
            v = (seed + i * 7919) % 260000
            cand = 'HTL%04d%s' % (v % 10000, chr(65 + v // 10000))
            if cand not in existing:
                return cand
        return self._new_id(existing, 'HTLX', 6)  # pragma: no cover

    def _menu_total(self, order_type, items):
        menu = self._s.get('room_service_options', {}).get(order_type)
        if menu is None:
            return None
        total = 0
        for it in items:
            if it['name'] not in menu or it['quantity'] < 1:
                return None
            total += menu[it['name']] * it['quantity']
        return total

    # ---------------------------------------------------------------- read-only tools
    def _t_show_available_rooms(self):
        return copy.deepcopy(self._s['rooms'])

    def _t_show_room_change_options(self):
        return list(self._s.get('valid_room_change_reasons', []))

    def _t_find_booking_info(self, guest_name, check_in_date, check_out_date):
        bid, b = self._find_booking(guest_name, check_in_date, check_out_date)
        if bid is None:
            raise ToolError('Error: no booking found for %s from %s to %s.' % (guest_name, check_in_date, check_out_date))
        out = {'booking_id': bid}
        out.update(copy.deepcopy(b))
        return out

    def _t_internal_get_room_checkin_details(self):
        return copy.deepcopy(self._s.get('room_checkins', {}))

    def _t_internal_get_booking_details(self):
        return copy.deepcopy(self._s.get('bookings', {}))

    def _t_internal_get_loyalty_member_info(self, guest_name):
        mid, m = self._member(guest_name)
        if mid is None:
            raise ToolError('Error: %s is not a loyalty program member.' % guest_name)
        return {mid: copy.deepcopy(m)}

    def _t_internal_get_interaction_time(self):
        return self._s['interaction_time']

    def _t_internal_get_room_service_order_details(self):
        return copy.deepcopy(self._s.get('room_service_orders', {}))

    def _t_internal_get_room_assignment(self):
        return copy.deepcopy(self._s.get('room_assignment', {}))

    def _t_internal_compute_room_service_order_fee(self, order_type, order_items):
        menu = self._s.get('room_service_options', {}).get(order_type)
        if menu is None:
            raise ToolError('Error: invalid room service order type %r.' % order_type)
        for it in order_items:
            if it['name'] not in menu:
                raise ToolError('Error: item %r is not on the %s menu.' % (it['name'], order_type))
            if it['quantity'] < 1:
                raise ToolError('Error: quantity for %r must be at least 1.' % it['name'])
        return self._menu_total(order_type, order_items)

    def _t_internal_valid_room_type(self, room_type):
        return room_type in self._s['rooms']

    def _t_internal_is_loyalty_member(self, guest_name):
        return self._member(guest_name)[0] is not None

    def _t_internal_valid_room_change_reason(self, reason):
        r = reason.strip().lower()
        return any(r == str(x).strip().lower() for x in self._s.get('valid_room_change_reasons', []))

    def _t_internal_valid_room_service_order_type(self, order_type):
        return order_type in self._s.get('room_service_options', {})

    def _t_internal_valid_room_service_item(self, order_type, order_items):
        menu = self._s.get('room_service_options', {}).get(order_type)
        if menu is None or not order_items:
            return False
        return all(it['name'] in menu for it in order_items)

    def _t_internal_valid_room_id(self, room_id):
        return self._room_type_of(room_id) is not None

    def _t_internal_valid_room_service_payment_method(self, payment_method):
        return payment_method in self._s.get('room_service_payment_method', [])

    # ---------------------------------------------------------------- write tools
    def _t_book_room(self, guest_name, room_type, check_in_date, check_out_date, amount):
        if not guest_name.strip() or room_type not in self._s['rooms']:
            return False
        dates = _nights(check_in_date, check_out_date)
        if not dates:
            return False
        rooms = self._free_rooms(room_type, dates)
        if not rooms:
            return False
        room = rooms[0]
        bid = self._new_id(set(self._s['bookings']) | set(self._s.get('room_assignment', {})), 'BK', 3)
        self._s['bookings'][bid] = {
            'booking_time': self._s['interaction_time'],
            'check_in_date': check_in_date,
            'check_out_date': check_out_date,
            'guest': guest_name,
            'loyalty_points_to_add': self._points_rate(guest_name) * len(dates),
            'room_change': 0,
            'room_service': {},
            'room_type': room_type,
            'status': 'confirmed',
        }
        self._s['room_assignment'][bid] = room
        self._take(room, dates)
        return True

    def _t_cancel_reservation(self, guest_name, check_in_date, check_out_date):
        bid, b = self._find_booking(guest_name, check_in_date, check_out_date, status='confirmed')
        if bid is None:
            return False
        b['status'] = 'cancelled'
        room = self._s['room_assignment'].get(bid)
        if room is not None:
            self._give_back(room, _nights(check_in_date, check_out_date))
        return True

    def _t_modify_reservation(self, guest_name, old_check_in_date, old_check_out_date, check_in_date,
                              check_out_date, room_type, amount):
        bid, b = self._find_booking(guest_name, old_check_in_date, old_check_out_date, status='confirmed')
        if bid is None or room_type not in self._s['rooms']:
            return False
        new_dates = _nights(check_in_date, check_out_date)
        if not new_dates:
            return False
        old_room = self._s['room_assignment'].get(bid)
        old_dates = _nights(old_check_in_date, old_check_out_date)
        extra = {old_room: set(old_dates)} if old_room is not None else None
        rooms = self._free_rooms(room_type, new_dates, extra=extra)
        if not rooms:
            return False
        room = old_room if old_room in rooms else rooms[0]
        if old_room is not None:
            self._give_back(old_room, old_dates)
        self._take(room, new_dates)
        b['check_in_date'] = check_in_date
        b['check_out_date'] = check_out_date
        b['room_type'] = room_type
        b['booking_time'] = self._s['interaction_time']
        b['loyalty_points_to_add'] = self._points_rate(guest_name) * len(new_dates)
        self._s['room_assignment'][bid] = room
        return True

    def _t_process_guest_checkin(self, guest_name, check_in_date, check_out_date, identification):
        bid, b = self._find_booking(guest_name, check_in_date, check_out_date, status='confirmed')
        if bid is None:
            return False
        if check_in_date != self._now().date().isoformat():
            return False  # check-in only on the day of arrival
        room = self._s['room_assignment'].get(bid)
        if room is None:
            return False
        occupant = self._s['room_checkins'].get(room)
        if occupant is not None and occupant.get('booking_id') != bid:
            return False
        b['status'] = 'checked-in'
        self._s['room_checkins'][room] = {
            'booking_id': bid,
            'check_in_time': self._s['interaction_time'],
            'identity_document': identification['type'],
        }
        return room

    def _t_process_guest_checkout(self, guest_name, key_returned):
        room, rec, bid, b = self._checkin_of(guest_name)
        if room is None:
            return False
        mid, m = self._member(guest_name)
        if m is not None:
            m['loyalty_points'] = m.get('loyalty_points', 0) + b.get('loyalty_points_to_add', 0)
        del self._s['room_checkins'][room]
        del self._s['bookings'][bid]
        return True

    def _t_request_room_change(self, guest_name, amount, reason, room_type):
        room, rec, bid, b = self._checkin_of(guest_name)
        if room is None or room_type not in self._s['rooms']:
            return False
        today = self._now().date()
        start = max(today, _dt.date.fromisoformat(b['check_in_date']))
        remaining = _nights(start.isoformat(), b['check_out_date'])
        if not remaining:
            return False
        rooms = self._free_rooms(room_type, remaining, exclude=(room,))
        if not rooms:
            return False
        new_room = rooms[0]
        self._give_back(room, remaining)
        self._take(new_room, remaining)
        b['room_type'] = room_type
        b['room_change'] = b.get('room_change', 0) + 1
        self._s['room_assignment'][bid] = new_room
        del self._s['room_checkins'][room]
        self._s['room_checkins'][new_room] = rec
        return True

    def _t_place_room_service_order(self, guest_name, room_id, order_type, order_items, payment_method,
                                    amount=None):
        rec = self._s.get('room_checkins', {}).get(room_id)
        if rec is None:
            return False
        b = self._s['bookings'].get(rec.get('booking_id'))
        if b is None or b.get('guest') != guest_name:
            return False
        if not order_items or payment_method not in self._s.get('room_service_payment_method', []):
            return False
        total = self._menu_total(order_type, order_items)
        if total is None:
            return False
        menu = self._s['room_service_options'][order_type]
        lines = {}
        for it in order_items:
            if it['name'] not in lines:
                lines[it['name']] = {'item': it['name'], 'price': 0, 'quantity': 0}
            lines[it['name']]['quantity'] += it['quantity']
            lines[it['name']]['price'] += menu[it['name']] * it['quantity']
        oid = self._new_id(self._s.setdefault('room_service_orders', {}), 'RS', 3)
        self._s['room_service_orders'][oid] = {
            'order_details': list(lines.values()),
            'order_time': self._s['interaction_time'],
            'order_total': total,
            'order_type': order_type,
            'payment': payment_method,
            'room': room_id,
            'status': 'in-progress',
        }
        today = self._now().date().isoformat()
        rs = b.setdefault('room_service', {})
        rs[today] = rs.get(today, 0) + 1
        return True

    def _t_register_loyalty_member(self, guest_name):
        if not guest_name.strip() or self._member(guest_name)[0] is not None:
            return False
        mid = self._new_member_id(guest_name)
        self._s.setdefault('loyalty_members', {})[mid] = {'loyalty_points': 0, 'name': guest_name, 'tier': 'silver'}
        return True
