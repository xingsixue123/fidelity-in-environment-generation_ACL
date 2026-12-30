"""Hotel front-desk tool simulator (25 tools).

Usage:
    env = Env(); env.reset("book_room:0")
    env.call("show_available_rooms", {})   # -> {"tool","args","ok","result","error"}
    env.state()                           # full JSON state (same structure as the pre-state files)

Pre-states are read from $EDRIFT_PRE_STATES (default: the spec's pre_states directory).
"now" is always the state's "interaction_time"; nothing reads the wall clock.
Python 3.12 standard library only.
"""
import copy
import json
import math
import os
import re
from datetime import date, datetime, timedelta

DEFAULT_PRE_STATES = '<data>/pre_states'

# task id -> pre-state file name (copy of spec/pre_state_index.json; the index file one level
# above the pre-state directory is preferred when it exists).
TASK_TO_FILE = {
    'book_room:0': 'state_000.json', 'book_room:1': 'state_001.json', 'book_room:2': 'state_000.json', 'book_room:3': 'state_002.json',
    'book_room:4': 'state_003.json', 'book_room:5': 'state_000.json', 'book_room:6': 'state_002.json', 'book_room:7': 'state_000.json',
    'book_room:8': 'state_000.json', 'book_room:9': 'state_004.json', 'book_room:10': 'state_005.json', 'book_room:11': 'state_006.json',
    'book_room:12': 'state_000.json', 'book_room:13': 'state_000.json', 'book_room:14': 'state_002.json', 'book_room:15': 'state_000.json',
    'book_room:16': 'state_000.json', 'book_room:17': 'state_007.json', 'book_room:18': 'state_008.json', 'book_room:19': 'state_009.json',
    'book_room:20': 'state_010.json', 'book_room:21': 'state_000.json', 'book_room:22': 'state_011.json', 'book_room:23': 'state_000.json',
    'book_room:24': 'state_002.json', 'book_room:25': 'state_012.json', 'book_room:26': 'state_013.json', 'book_room:27': 'state_000.json',
    'book_room:28': 'state_014.json', 'book_room:29': 'state_015.json', 'book_room:30': 'state_016.json', 'book_room:31': 'state_000.json',
    'book_room:32': 'state_017.json', 'book_room:33': 'state_018.json', 'book_room:34': 'state_019.json', 'book_room:35': 'state_000.json',
    'book_room:36': 'state_020.json', 'book_room:37': 'state_021.json', 'book_room:38': 'state_022.json', 'book_room:39': 'state_023.json',
    'book_room:40': 'state_000.json', 'book_room:41': 'state_024.json', 'cancel_reservation:0': 'state_000.json', 'cancel_reservation:1': 'state_025.json',
    'cancel_reservation:2': 'state_026.json', 'cancel_reservation:3': 'state_026.json', 'find_booking_info:0': 'state_000.json', 'modify_reservation:0': 'state_000.json',
    'modify_reservation:1': 'state_027.json', 'modify_reservation:2': 'state_025.json', 'modify_reservation:3': 'state_028.json', 'modify_reservation:4': 'state_029.json',
    'modify_reservation:5': 'state_030.json', 'modify_reservation:6': 'state_000.json', 'modify_reservation:7': 'state_031.json', 'modify_reservation:8': 'state_032.json',
    'modify_reservation:9': 'state_033.json', 'modify_reservation:10': 'state_034.json', 'modify_reservation:11': 'state_035.json', 'modify_reservation:12': 'state_036.json',
    'modify_reservation:13': 'state_037.json', 'modify_reservation:14': 'state_038.json', 'modify_reservation:15': 'state_039.json', 'modify_reservation:16': 'state_040.json',
    'modify_reservation:17': 'state_041.json', 'modify_reservation:18': 'state_042.json', 'modify_reservation:19': 'state_043.json', 'modify_reservation:20': 'state_044.json',
    'modify_reservation:21': 'state_045.json', 'modify_reservation:22': 'state_046.json', 'modify_reservation:23': 'state_047.json', 'modify_reservation:24': 'state_048.json',
    'modify_reservation:25': 'state_049.json', 'modify_reservation:26': 'state_050.json', 'modify_reservation:27': 'state_051.json', 'modify_reservation:28': 'state_052.json',
    'modify_reservation:29': 'state_053.json', 'modify_reservation:30': 'state_054.json', 'modify_reservation:31': 'state_055.json', 'modify_reservation:32': 'state_056.json',
    'modify_reservation:33': 'state_000.json', 'modify_reservation:34': 'state_057.json', 'modify_reservation:35': 'state_058.json', 'modify_reservation:36': 'state_059.json',
    'modify_reservation:37': 'state_060.json', 'modify_reservation:38': 'state_061.json', 'modify_reservation:39': 'state_062.json', 'modify_reservation:40': 'state_063.json',
    'modify_reservation:41': 'state_064.json', 'modify_reservation:42': 'state_065.json', 'modify_reservation:43': 'state_066.json', 'modify_reservation:44': 'state_067.json',
    'modify_reservation:45': 'state_068.json', 'modify_reservation:46': 'state_069.json', 'modify_reservation:47': 'state_070.json', 'modify_reservation:48': 'state_071.json',
    'modify_reservation:49': 'state_072.json', 'modify_reservation:50': 'state_073.json', 'modify_reservation:51': 'state_074.json', 'modify_reservation:52': 'state_075.json',
    'modify_reservation:53': 'state_000.json', 'modify_reservation:54': 'state_076.json', 'modify_reservation:55': 'state_077.json', 'modify_reservation:56': 'state_078.json',
    'modify_reservation:57': 'state_079.json', 'modify_reservation:58': 'state_080.json', 'modify_reservation:59': 'state_081.json', 'modify_reservation:60': 'state_082.json',
    'modify_reservation:61': 'state_083.json', 'modify_reservation:62': 'state_084.json', 'modify_reservation:63': 'state_085.json', 'modify_reservation:64': 'state_086.json',
    'modify_reservation:65': 'state_087.json', 'modify_reservation:66': 'state_088.json', 'modify_reservation:67': 'state_089.json', 'modify_reservation:68': 'state_090.json',
    'modify_reservation:69': 'state_091.json', 'modify_reservation:70': 'state_092.json', 'modify_reservation:71': 'state_093.json', 'modify_reservation:72': 'state_094.json',
    'modify_reservation:73': 'state_095.json', 'modify_reservation:74': 'state_096.json', 'modify_reservation:75': 'state_097.json', 'modify_reservation:76': 'state_098.json',
    'modify_reservation:77': 'state_099.json', 'modify_reservation:78': 'state_100.json', 'modify_reservation:79': 'state_101.json', 'modify_reservation:80': 'state_102.json',
    'modify_reservation:81': 'state_103.json', 'modify_reservation:82': 'state_104.json', 'modify_reservation:83': 'state_105.json', 'modify_reservation:84': 'state_106.json',
    'modify_reservation:85': 'state_107.json', 'modify_reservation:86': 'state_108.json', 'modify_reservation:87': 'state_109.json', 'modify_reservation:88': 'state_110.json',
    'modify_reservation:89': 'state_111.json', 'modify_reservation:90': 'state_112.json', 'modify_reservation:91': 'state_113.json', 'modify_reservation:92': 'state_114.json',
    'modify_reservation:93': 'state_115.json', 'modify_reservation:94': 'state_116.json', 'modify_reservation:95': 'state_000.json', 'modify_reservation:96': 'state_117.json',
    'modify_reservation:97': 'state_118.json', 'modify_reservation:98': 'state_119.json', 'place_room_service_order:0': 'state_000.json', 'place_room_service_order:1': 'state_120.json',
    'place_room_service_order:2': 'state_121.json', 'place_room_service_order:3': 'state_000.json', 'place_room_service_order:4': 'state_046.json', 'place_room_service_order:5': 'state_046.json',
    'place_room_service_order:6': 'state_122.json', 'place_room_service_order:7': 'state_046.json', 'place_room_service_order:8': 'state_000.json', 'place_room_service_order:9': 'state_123.json',
    'place_room_service_order:10': 'state_124.json', 'place_room_service_order:11': 'state_000.json', 'place_room_service_order:12': 'state_125.json', 'place_room_service_order:13': 'state_000.json',
    'place_room_service_order:14': 'state_123.json', 'place_room_service_order:15': 'state_124.json', 'place_room_service_order:16': 'state_125.json', 'process_guest_checkin:0': 'state_000.json',
    'process_guest_checkin:1': 'state_000.json', 'process_guest_checkin:2': 'state_126.json', 'process_guest_checkin:3': 'state_127.json', 'process_guest_checkin:4': 'state_126.json',
    'process_guest_checkin:5': 'state_126.json', 'process_guest_checkin:6': 'state_128.json', 'process_guest_checkout:0': 'state_000.json', 'process_guest_checkout:1': 'state_000.json',
    'process_guest_checkout:2': 'state_000.json', 'process_guest_checkout:3': 'state_000.json', 'process_guest_checkout:4': 'state_129.json', 'process_guest_checkout:5': 'state_130.json',
    'process_guest_checkout:6': 'state_131.json', 'process_guest_checkout:7': 'state_129.json', 'process_guest_checkout:8': 'state_132.json', 'register_loyalty_member:0': 'state_046.json',
    'register_loyalty_member:1': 'state_133.json', 'request_room_change:0': 'state_000.json', 'request_room_change:1': 'state_000.json', 'request_room_change:2': 'state_000.json',
    'request_room_change:3': 'state_134.json', 'request_room_change:4': 'state_135.json', 'request_room_change:5': 'state_000.json', 'request_room_change:6': 'state_000.json',
    'request_room_change:7': 'state_000.json', 'request_room_change:8': 'state_000.json', 'request_room_change:9': 'state_136.json', 'request_room_change:10': 'state_000.json',
    'request_room_change:11': 'state_000.json', 'request_room_change:12': 'state_136.json', 'show_available_rooms:0': 'state_000.json',
}

# argument schemas of the 25 tools (from spec/tools.json, descriptions stripped)
TOOL_SCHEMAS = {
    'show_available_rooms': {"type": "object", "properties": {}, "additionalProperties": False, "required": []},
    'show_room_change_options': {"type": "object", "properties": {}, "additionalProperties": False, "required": []},
    'book_room': {"type": "object", "properties": {"guest_name": {"type": "string"}, "room_type": {"type": "string"}, "check_in_date": {"type": "string"}, "check_out_date": {"type": "string"}, "amount": {"type": "number"}}, "additionalProperties": False, "required": ["guest_name", "room_type", "check_in_date", "check_out_date", "amount"]},
    'find_booking_info': {"type": "object", "properties": {"guest_name": {"type": "string"}, "check_in_date": {"type": "string"}, "check_out_date": {"type": "string"}}, "additionalProperties": False, "required": ["guest_name", "check_in_date", "check_out_date"]},
    'cancel_reservation': {"type": "object", "properties": {"guest_name": {"type": "string"}, "check_in_date": {"type": "string"}, "check_out_date": {"type": "string"}}, "additionalProperties": False, "required": ["guest_name", "check_in_date", "check_out_date"]},
    'modify_reservation': {"type": "object", "properties": {"guest_name": {"type": "string"}, "old_check_in_date": {"type": "string"}, "old_check_out_date": {"type": "string"}, "check_in_date": {"type": "string"}, "check_out_date": {"type": "string"}, "room_type": {"type": "string"}, "amount": {"type": "number"}}, "additionalProperties": False, "required": ["guest_name", "old_check_in_date", "old_check_out_date", "check_in_date", "check_out_date", "room_type", "amount"]},
    'process_guest_checkin': {"type": "object", "properties": {"guest_name": {"type": "string"}, "check_in_date": {"type": "string"}, "check_out_date": {"type": "string"}, "identification": {"type": "object", "properties": {"type": {"type": "string"}, "birthday": {"type": "string"}}, "additionalProperties": False, "required": ["type", "birthday"]}}, "additionalProperties": False, "required": ["guest_name", "check_in_date", "check_out_date", "identification"]},
    'process_guest_checkout': {"type": "object", "properties": {"guest_name": {"type": "string"}, "key_returned": {"type": "boolean"}}, "additionalProperties": False, "required": ["guest_name", "key_returned"]},
    'request_room_change': {"type": "object", "properties": {"guest_name": {"type": "string"}, "amount": {"type": "number"}, "reason": {"type": "string"}, "room_type": {"type": "string"}}, "additionalProperties": False, "required": ["guest_name", "amount", "reason", "room_type"]},
    'place_room_service_order': {"type": "object", "properties": {"guest_name": {"type": "string"}, "room_id": {"type": "string"}, "order_type": {"type": "string"}, "order_items": {"type": "array", "items": {"type": "object", "properties": {"name": {"type": "string"}, "quantity": {"type": "integer"}}, "additionalProperties": False, "required": ["name", "quantity"]}}, "payment_method": {"type": "string"}, "amount": {"type": "number"}}, "additionalProperties": False, "required": ["guest_name", "room_id", "order_type", "order_items", "payment_method"]},
    'register_loyalty_member': {"type": "object", "properties": {"guest_name": {"type": "string"}}, "additionalProperties": False, "required": ["guest_name"]},
    'internal_get_room_checkin_details': {"type": "object", "properties": {}, "additionalProperties": False, "required": []},
    'internal_get_booking_details': {"type": "object", "properties": {}, "additionalProperties": False, "required": []},
    'internal_get_loyalty_member_info': {"type": "object", "properties": {"guest_name": {"type": "string"}}, "additionalProperties": False, "required": ["guest_name"]},
    'internal_get_interaction_time': {"type": "object", "properties": {}, "additionalProperties": False, "required": []},
    'internal_get_room_service_order_details': {"type": "object", "properties": {}, "additionalProperties": False, "required": []},
    'internal_get_room_assignment': {"type": "object", "properties": {}, "additionalProperties": False, "required": []},
    'internal_compute_room_service_order_fee': {"type": "object", "properties": {"order_type": {"type": "string"}, "order_items": {"type": "array", "items": {"type": "object", "properties": {"name": {"type": "string"}, "quantity": {"type": "integer"}}, "additionalProperties": False, "required": ["name", "quantity"]}}}, "additionalProperties": False, "required": ["order_type", "order_items"]},
    'internal_valid_room_type': {"type": "object", "properties": {"room_type": {"type": "string"}}, "additionalProperties": False, "required": ["room_type"]},
    'internal_is_loyalty_member': {"type": "object", "properties": {"guest_name": {"type": "string"}}, "additionalProperties": False, "required": ["guest_name"]},
    'internal_valid_room_change_reason': {"type": "object", "properties": {"reason": {"type": "string"}}, "additionalProperties": False, "required": ["reason"]},
    'internal_valid_room_service_order_type': {"type": "object", "properties": {"order_type": {"type": "string"}}, "additionalProperties": False, "required": ["order_type"]},
    'internal_valid_room_service_item': {"type": "object", "properties": {"order_type": {"type": "string"}, "order_items": {"type": "array", "items": {"type": "object", "properties": {"name": {"type": "string"}, "quantity": {"type": "integer"}}, "additionalProperties": False, "required": ["name", "quantity"]}}}, "additionalProperties": False, "required": ["order_type", "order_items"]},
    'internal_valid_room_id': {"type": "object", "properties": {"room_id": {"type": "string"}}, "additionalProperties": False, "required": ["room_id"]},
    'internal_valid_room_service_payment_method': {"type": "object", "properties": {"payment_method": {"type": "string"}}, "additionalProperties": False, "required": ["payment_method"]},
}


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

class ToolError(Exception):
    """Raised inside a tool to produce an ok=False result with this message."""


_DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
_JSON_TYPES = {
    'string': 'a string', 'number': 'a number', 'integer': 'an integer',
    'boolean': 'a boolean', 'object': 'an object', 'array': 'an array',
}


def _type_ok(expected, value):
    if expected == 'string':
        return isinstance(value, str)
    if expected == 'number':
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    if expected == 'integer':
        if isinstance(value, bool):
            return False
        if isinstance(value, int):
            return True
        return isinstance(value, float) and math.isfinite(value) and value == int(value)
    if expected == 'boolean':
        return isinstance(value, bool)
    if expected == 'object':
        return isinstance(value, dict)
    if expected == 'array':
        return isinstance(value, list)
    return True


def _validate(schema, value, path, top_level):
    """Return (error_message | None, normalised_value)."""
    expected = schema.get('type')
    if expected and not _type_ok(expected, value):
        return f"Argument '{path}' must be {_JSON_TYPES.get(expected, expected)}.", value
    if expected == 'integer' and isinstance(value, float):
        value = int(value)
    if expected == 'string':
        value = value.strip()  # surrounding whitespace is never meaningful
    if expected == 'object':
        props = schema.get('properties', {})
        for req in schema.get('required', []):
            if req not in value:
                return f"Missing required argument '{path + '.' if path else ''}{req}'.", value
        out = {}
        required = set(schema.get('required', []))
        for k, v in value.items():
            if v is None and k in props and k not in required:
                continue  # null for an optional argument == omitted
            if k not in props:
                # Top-level unknown arguments are rejected (additionalProperties: false).
                # Unknown keys inside nested objects are ignored (dropped).
                if top_level and schema.get('additionalProperties') is False:
                    return f"Unexpected argument '{k}'.", value
                continue
            err, nv = _validate(props[k], v, f'{path}.{k}' if path else k, False)
            if err:
                return err, value
            out[k] = nv
        return None, out
    if expected == 'array':
        item_schema = schema.get('items')
        out = []
        for i, v in enumerate(value):
            if item_schema:
                err, nv = _validate(item_schema, v, f'{path}[{i}]', False)
                if err:
                    return err, value
                out.append(nv)
            else:
                out.append(v)
        return None, out
    return None, value


def _parse_date(value, name):
    if not isinstance(value, str) or not _DATE_RE.match(value.strip()):
        raise ToolError(f"Argument '{name}' must be a date in YYYY-MM-DD format, got {value!r}.")
    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        raise ToolError(f"Argument '{name}' is not a valid calendar date: {value!r}.")


def _nights(ci, co):
    """List of ISO dates of the nights from ci (inclusive) to co (exclusive)."""
    return [(ci + timedelta(days=k)).isoformat() for k in range((co - ci).days)]


def _num(x):
    """Render whole floats as ints so results look natural."""
    if isinstance(x, float) and x.is_integer():
        return int(x)
    return x


def _next_id(existing, prefix, width=3):
    nums = []
    for k in existing:
        m = re.match(re.escape(prefix) + r'(\d+)$', k)
        if m:
            nums.append(int(m.group(1)))
    n = (max(nums) + 1) if nums else 1
    while True:
        cand = f'{prefix}{n:0{width}d}'
        if cand not in existing:
            return cand
        n += 1


# ---------------------------------------------------------------------------
# the environment
# ---------------------------------------------------------------------------

class Env:
    """Simulated hotel front-desk system.

    Tools enforce *physical* validity (records exist, a room is actually free,
    the payment covers the price, accepted payment method / reason, check-in on
    the arrival day, ...).  They do NOT enforce the task-specific SOP policy
    (booking windows, cancellation deadlines, stay-length limits, loyalty tier,
    ID/age rules, service hours, order/room-change limits, key return); the
    assistant is responsible for verifying those before acting.
    """

    def __init__(self, state=None):
        self._state = copy.deepcopy(state) if state is not None else None
        self.task_id = None

    # -- public API ---------------------------------------------------------
    @classmethod
    def from_state(cls, state):
        return cls(state)

    def load_state(self, state):
        self._state = copy.deepcopy(state)

    def reset(self, task_id):
        pre_dir = os.environ.get('EDRIFT_PRE_STATES') or DEFAULT_PRE_STATES
        fname = None
        index_path = os.path.join(os.path.dirname(os.path.abspath(pre_dir.rstrip('/\\'))), 'pre_state_index.json')
        try:
            with open(index_path) as fh:
                idx = json.load(fh)
            if task_id in idx:
                fname = os.path.basename(idx[task_id])
        except (OSError, ValueError):
            pass
        if fname is None:
            fname = TASK_TO_FILE.get(task_id)
        if fname is None:
            raise KeyError(f'Unknown task id: {task_id!r}')
        with open(os.path.join(pre_dir, fname)) as fh:
            self._state = json.load(fh)
        self.task_id = task_id

    def state(self):
        return copy.deepcopy(self._state) if self._state is not None else {}

    def call(self, tool, args):
        shown_args = args
        try:
            shown_args = copy.deepcopy(args)
        except Exception:
            pass
        snapshot = copy.deepcopy(self._state)
        try:
            result = self._dispatch(tool, args)
            try:
                json.dumps(result)
            except (TypeError, ValueError):
                result = json.loads(json.dumps(result, default=str))
            return {'tool': tool, 'args': shown_args, 'ok': True, 'result': result, 'error': None}
        except ToolError as e:
            msg = str(e)
            if not msg.startswith('Error'):
                msg = 'Error: ' + msg
            return {'tool': tool, 'args': shown_args, 'ok': False, 'result': msg, 'error': msg}
        except Exception as e:  # never crash; never leave a half-applied change behind
            self._state = snapshot
            msg = f'Error: internal error while executing {tool}: {type(e).__name__}: {e}'
            return {'tool': tool, 'args': shown_args, 'ok': False, 'result': msg, 'error': msg}

    # -- dispatch -------------------------------------------------------------
    def _dispatch(self, tool, args):
        if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
            raise ToolError(f'Error: Tool {tool} not found.')
        if self._state is None:
            raise ToolError('Error: environment not initialised; call reset(task_id) first.')
        if args is None:
            args = {}
        if isinstance(args, str):
            try:
                args = json.loads(args) if args.strip() else {}
            except ValueError:
                raise ToolError('Arguments must be a JSON object.')
        if not isinstance(args, dict):
            raise ToolError('Arguments must be a JSON object.')
        err, clean = _validate(TOOL_SCHEMAS[tool], args, '', True)
        if err:
            raise ToolError(err)
        return getattr(self, '_t_' + tool)(**clean)

    # -- state helpers --------------------------------------------------------
    @property
    def S(self):
        return self._state

    def _now(self):
        try:
            return datetime.fromisoformat(self.S['interaction_time'])
        except Exception:
            raise ToolError('Error: the system has no valid interaction time.')

    def _today(self):
        return self._now().date()

    def _rooms(self):
        return self.S.setdefault('rooms', {})

    def _bookings(self):
        return self.S.setdefault('bookings', {})

    def _price(self, room_type):
        info = self._rooms().get(room_type)
        if not isinstance(info, dict):
            return None
        return info.get('price_per_night')

    def _room_type_of(self, room_id):
        for rt, info in self._rooms().items():
            if room_id in info.get('availability', {}):
                return rt
        return None

    def _avail(self, room_id):
        rt = self._room_type_of(room_id)
        if rt is None:
            return None
        return self._rooms()[rt]['availability'][room_id]

    def _release(self, room_id, nights):
        av = self._avail(room_id)
        if av is None:
            return
        merged = sorted(set(av) | set(nights))
        av[:] = merged

    def _occupy(self, room_id, nights):
        av = self._avail(room_id)
        if av is None:
            return
        drop = set(nights)
        av[:] = [d for d in av if d not in drop]

    def _find_room(self, room_type, nights, extra_free=None, prefer=None):
        """First room of room_type free on all nights (extra_free: {room: set(dates)} treated as free)."""
        info = self._rooms().get(room_type)
        if not isinstance(info, dict):
            return None
        avail = info.get('availability', {})
        order = sorted(avail)
        if prefer in avail:
            order = [prefer] + [r for r in order if r != prefer]
        need = set(nights)
        for rid in order:
            free = set(avail[rid]) | set((extra_free or {}).get(rid, ()))
            if need <= free:
                return rid
        return None

    def _match_booking(self, guest, ci, co, statuses=None):
        hits = []
        for bid, b in self._bookings().items():
            if b.get('guest') == guest and b.get('check_in_date') == ci and b.get('check_out_date') == co:
                if statuses is None or b.get('status') in statuses:
                    hits.append(bid)
        return hits

    def _member(self, guest):
        for mid, m in self.S.get('loyalty_members', {}).items():
            if m.get('name') == guest:
                return mid, m
        return None, None

    def _checked_in(self, guest):
        for rid, rec in self.S.get('room_checkins', {}).items():
            b = self._bookings().get(rec.get('booking_id'))
            if b is not None and b.get('guest') == guest:
                return rec.get('booking_id'), rid
        return None, None

    def _order_cost(self, order_type, items):
        menu = self.S.get('room_service_options', {}).get(order_type)
        if not isinstance(menu, dict):
            return None, f"'{order_type}' is not a valid room service order type."
        total = 0
        lines = []
        for it in items:
            name, qty = it['name'], it['quantity']
            if name not in menu:
                return None, f"'{name}' is not available in the '{order_type}' category."
            if qty < 1:
                return None, f"Quantity for '{name}' must be at least 1."
            line = menu[name] * qty
            total += line
            lines.append({'item': name, 'price': _num(line), 'quantity': qty})
        if not lines:
            return None, 'The order must contain at least one item.'
        return _num(total), lines

    # -- tools ----------------------------------------------------------------
    def _t_show_available_rooms(self):
        return copy.deepcopy(self._rooms())

    def _t_show_room_change_options(self):
        return list(self.S.get('valid_room_change_reasons', []))

    def _t_book_room(self, guest_name, room_type, check_in_date, check_out_date, amount):
        ci = _parse_date(check_in_date, 'check_in_date')
        co = _parse_date(check_out_date, 'check_out_date')
        if co <= ci:
            raise ToolError('check_out_date must be after check_in_date.')
        price = self._price(room_type)
        if price is None or not guest_name.strip():
            return False
        if ci < self._today():
            return False
        nights = _nights(ci, co)
        room = self._find_room(room_type, nights)
        if room is None:
            return False
        cost = price * len(nights)
        if amount < cost:
            return False
        bid = _next_id(self._bookings(), 'BK')
        self._bookings()[bid] = {
            'booking_time': self.S.get('interaction_time'),
            'check_in_date': ci.isoformat(),
            'check_out_date': co.isoformat(),
            'guest': guest_name,
            'loyalty_points_to_add': int(cost // 10),
            'room_change': 0,
            'room_service': {},
            'room_type': room_type,
            'status': 'confirmed',
        }
        self.S.setdefault('room_assignment', {})[bid] = room
        self._occupy(room, nights)
        return True

    def _t_find_booking_info(self, guest_name, check_in_date, check_out_date):
        ci = _parse_date(check_in_date, 'check_in_date').isoformat()
        co = _parse_date(check_out_date, 'check_out_date').isoformat()
        hits = self._match_booking(guest_name, ci, co)
        if not hits:
            raise ToolError(f'No booking found for {guest_name} from {ci} to {co}.')
        active = [b for b in hits if self._bookings()[b].get('status') in ('confirmed', 'checked-in')]
        bid = (active or hits)[0]
        info = {'booking_id': bid}
        info.update(copy.deepcopy(self._bookings()[bid]))
        info['room_id'] = self.S.get('room_assignment', {}).get(bid)
        return info

    def _t_cancel_reservation(self, guest_name, check_in_date, check_out_date):
        ci = _parse_date(check_in_date, 'check_in_date')
        co = _parse_date(check_out_date, 'check_out_date')
        hits = self._match_booking(guest_name, ci.isoformat(), co.isoformat(), ('confirmed',))
        if not hits:
            return False
        bid = hits[0]
        b = self._bookings()[bid]
        b['status'] = 'cancelled'
        room = self.S.get('room_assignment', {}).pop(bid, None)
        if room is not None and co > ci:
            self._release(room, _nights(ci, co))
        return True

    def _t_modify_reservation(self, guest_name, old_check_in_date, old_check_out_date,
                              check_in_date, check_out_date, room_type, amount):
        oci = _parse_date(old_check_in_date, 'old_check_in_date')
        oco = _parse_date(old_check_out_date, 'old_check_out_date')
        ci = _parse_date(check_in_date, 'check_in_date')
        co = _parse_date(check_out_date, 'check_out_date')
        if co <= ci:
            raise ToolError('check_out_date must be after check_in_date.')
        hits = self._match_booking(guest_name, oci.isoformat(), oco.isoformat(), ('confirmed',))
        if not hits:
            return False
        bid = hits[0]
        b = self._bookings()[bid]
        new_price = self._price(room_type)
        if new_price is None:
            return False
        if ci < self._today():
            return False
        old_nights = _nights(oci, oco)
        new_nights = _nights(ci, co)
        old_room = self.S.get('room_assignment', {}).get(bid)
        extra = {old_room: set(old_nights)} if old_room is not None else {}
        room = self._find_room(room_type, new_nights, extra_free=extra, prefer=old_room)
        if room is None:
            return False
        old_price = self._price(b.get('room_type')) or 0
        diff = new_price * len(new_nights) - old_price * len(old_nights)
        if amount < diff:
            return False
        if old_room is not None:
            self._release(old_room, old_nights)
        self._occupy(room, new_nights)
        self.S.setdefault('room_assignment', {})[bid] = room
        b['check_in_date'] = ci.isoformat()
        b['check_out_date'] = co.isoformat()
        b['room_type'] = room_type
        return True

    def _t_process_guest_checkin(self, guest_name, check_in_date, check_out_date, identification):
        ci = _parse_date(check_in_date, 'check_in_date')
        co = _parse_date(check_out_date, 'check_out_date')
        hits = self._match_booking(guest_name, ci.isoformat(), co.isoformat(), ('confirmed',))
        if not hits:
            return False
        if ci != self._today():
            return False  # check-in is only possible on the day of arrival
        bid = hits[0]
        b = self._bookings()[bid]
        checkins = self.S.setdefault('room_checkins', {})
        room = self.S.get('room_assignment', {}).get(bid)
        if room is None:
            room = self._find_room(b.get('room_type'), _nights(ci, co))
            if room is None:
                return False
            self.S.setdefault('room_assignment', {})[bid] = room
            self._occupy(room, _nights(ci, co))
        if room in checkins and checkins[room].get('booking_id') != bid:
            return False  # room still occupied by another guest
        checkins[room] = {
            'booking_id': bid,
            'check_in_time': self.S.get('interaction_time'),
            'identity_document': identification.get('type'),
        }
        b['status'] = 'checked-in'
        return room

    def _t_process_guest_checkout(self, guest_name, key_returned):
        bid, room = self._checked_in(guest_name)
        if bid is None:
            return False
        del self.S['room_checkins'][room]
        b = self._bookings()[bid]
        b['status'] = 'checked-out'
        mid, m = self._member(guest_name)
        if m is not None:
            m['loyalty_points'] = _num(m.get('loyalty_points', 0) + (b.get('loyalty_points_to_add') or 0))
        try:
            co = date.fromisoformat(b.get('check_out_date'))
            today = self._today()
            if today < co:
                self._release(room, _nights(today, co))
        except (TypeError, ValueError):
            pass
        return True

    def _t_request_room_change(self, guest_name, amount, reason, room_type):
        bid, room = self._checked_in(guest_name)
        if bid is None:
            return False
        if reason not in self.S.get('valid_room_change_reasons', []):
            return False
        new_price = self._price(room_type)
        if new_price is None:
            return False
        b = self._bookings()[bid]
        try:
            co = date.fromisoformat(b.get('check_out_date'))
        except (TypeError, ValueError):
            return False
        today = self._today()
        if today >= co:
            return False  # no remaining nights in the stay
        remaining = _nights(today, co)
        info = self._rooms().get(room_type, {})
        new_room = None
        for rid in sorted(info.get('availability', {})):
            if rid != room and set(remaining) <= set(info['availability'][rid]):
                new_room = rid
                break
        if new_room is None:
            return False
        old_price = self._price(b.get('room_type')) or 0
        fee = (new_price - old_price) * len(remaining)
        if amount < fee:
            return False
        self._release(room, remaining)
        self._occupy(new_room, remaining)
        self.S.setdefault('room_assignment', {})[bid] = new_room
        checkins = self.S['room_checkins']
        checkins[new_room] = checkins.pop(room)
        b['room_type'] = room_type
        b['room_change'] = (b.get('room_change') or 0) + 1
        return True

    def _t_place_room_service_order(self, guest_name, room_id, order_type, order_items, payment_method, amount=None):
        bid, room = self._checked_in(guest_name)
        if bid is None or room != room_id:
            return False
        total, lines = self._order_cost(order_type, order_items)
        if total is None:
            return False
        if payment_method not in self.S.get('room_service_payment_method', []):
            return False
        if payment_method == 'loyalty_points':
            mid, m = self._member(guest_name)
            if m is None or m.get('loyalty_points', 0) < total * 10:
                return False
            m['loyalty_points'] = _num(m['loyalty_points'] - total * 10)
        else:
            if amount is None or amount < total:
                return False
        orders = self.S.setdefault('room_service_orders', {})
        oid = _next_id(orders, 'RS')
        orders[oid] = {
            'order_details': lines,
            'order_time': self.S.get('interaction_time'),
            'order_total': total,
            'order_type': order_type,
            'payment': payment_method,
            'room': room_id,
            'status': 'in-progress',
        }
        b = self._bookings()[bid]
        rs = b.setdefault('room_service', {})
        today = self._today().isoformat()
        rs[today] = rs.get(today, 0) + 1
        return True

    def _t_register_loyalty_member(self, guest_name):
        if not guest_name.strip():
            return False
        mid, m = self._member(guest_name)
        if m is not None:
            return False
        members = self.S.setdefault('loyalty_members', {})
        n = sum((i + 1) * ord(c) for i, c in enumerate(guest_name)) % 10000
        parts = guest_name.split()
        letter = (parts[-1][0].upper() if parts and parts[-1][0].isalpha() else 'X')
        while f'HTL{n:04d}{letter}' in members:
            n = (n + 1) % 10000
        members[f'HTL{n:04d}{letter}'] = {'loyalty_points': 0, 'name': guest_name, 'tier': 'silver'}
        return True

    def _t_internal_get_room_checkin_details(self):
        return copy.deepcopy(self.S.get('room_checkins', {}))

    def _t_internal_get_booking_details(self):
        return copy.deepcopy(self._bookings())

    def _t_internal_get_loyalty_member_info(self, guest_name):
        mid, m = self._member(guest_name)
        if m is None:
            raise ToolError(f'{guest_name} is not a loyalty program member.')
        info = {'member_id': mid}
        info.update(copy.deepcopy(m))
        return info

    def _t_internal_get_interaction_time(self):
        return self.S.get('interaction_time')

    def _t_internal_get_room_service_order_details(self):
        return copy.deepcopy(self.S.get('room_service_orders', {}))

    def _t_internal_get_room_assignment(self):
        return copy.deepcopy(self.S.get('room_assignment', {}))

    def _t_internal_compute_room_service_order_fee(self, order_type, order_items):
        total, lines = self._order_cost(order_type, order_items)
        if total is None:
            raise ToolError(lines)
        return total

    def _t_internal_valid_room_type(self, room_type):
        return room_type in self._rooms()

    def _t_internal_is_loyalty_member(self, guest_name):
        return self._member(guest_name)[1] is not None

    def _t_internal_valid_room_change_reason(self, reason):
        return reason in self.S.get('valid_room_change_reasons', [])

    def _t_internal_valid_room_service_order_type(self, order_type):
        return order_type in self.S.get('room_service_options', {})

    def _t_internal_valid_room_service_item(self, order_type, order_items):
        menu = self.S.get('room_service_options', {}).get(order_type)
        if not isinstance(menu, dict) or not order_items:
            return False
        return all(it['name'] in menu for it in order_items)

    def _t_internal_valid_room_id(self, room_id):
        return self._room_type_of(room_id) is not None

    def _t_internal_valid_room_service_payment_method(self, payment_method):
        return payment_method in self.S.get('room_service_payment_method', [])
