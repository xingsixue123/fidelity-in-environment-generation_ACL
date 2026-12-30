"""Deterministic hidden grader. Public interface: verify(task_id, code)."""

import collections
import decimal
import fractions
import itertools
import json
import math
import os
import random
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import time


_FUNCTIONS = {
    "P015": "string_sequence", "P019": "sort_numbers", "P028": "concatenate",
    "P035": "max_element", "P043": "pairs_sum_to_zero", "P047": "median",
    "P053": "add", "P055": "fib", "P064": "vowels_count",
    "P075": "is_multiply_prime", "P077": "iscube", "P095": "check_dict_case",
    "P107": "even_odd_palindrome", "P111": "histogram", "P116": "sort_array",
    "P121": "solution", "P125": "split_words", "P131": "digits",
    "P132": "is_nested", "P160": "do_algebra",
}
_CASE_SECONDS = 4.0
_TOTAL_SECONDS = 26.0
_MAX_FRAME = 32 * 1024 * 1024
_MAX_SOURCE = 1024 * 1024


# This program receives inputs, never expected outputs. Its stdout/stderr are
# discarded. Only tagged data (not pickle or executable text) crosses back.
_WORKER = r'''
import collections.abc
import decimal
import fractions
import json
import os
import resource
import socket
import struct
import sys

resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3, 2 * 1024**3))
resource.setrlimit(resource.RLIMIT_CPU, (27, 28))
resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024**2, 16 * 1024**2))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
channel = socket.socket(fileno=int(sys.argv[1]))
MAX_FRAME = 32 * 1024**2

def read_exact(n):
    parts = []
    while n:
        part = channel.recv(n)
        if not part:
            raise EOFError
        parts.append(part)
        n -= len(part)
    return b''.join(parts)

def receive():
    size = struct.unpack('!I', read_exact(4))[0]
    if size > MAX_FRAME:
        raise ValueError('oversized request')
    return json.loads(read_exact(size))

def send(value):
    data = json.dumps(value, ensure_ascii=True, separators=(',', ':')).encode()
    if len(data) > MAX_FRAME:
        raise ValueError('oversized result')
    channel.sendall(struct.pack('!I', len(data)) + data)

def encode(value, depth=0):
    if depth > 80:
        raise ValueError('cyclic or excessively nested result')
    if value is None:
        return ['none']
    if isinstance(value, bool):
        return ['bool', value]
    if isinstance(value, int):
        return ['int', str(int(value))]
    if isinstance(value, float):
        return ['float', float(value)]
    if isinstance(value, complex):
        return ['complex', float(value.real), float(value.imag)]
    if isinstance(value, str):
        return ['str', str(value)]
    if isinstance(value, bytes):
        return ['bytes', bytes(value).hex()]
    if isinstance(value, bytearray):
        return ['bytearray', bytes(value).hex()]
    if isinstance(value, fractions.Fraction):
        return ['fraction', str(value.numerator), str(value.denominator)]
    if isinstance(value, decimal.Decimal):
        return ['decimal', str(value)]
    # NumPy remains optional: do not spend startup time importing it for every
    # submission, but support ordinary scalar answers when it was imported.
    numpy = sys.modules.get('numpy')
    if numpy is not None and isinstance(value, numpy.generic):
        converted = value.item()
        if type(converted) is type(value):
            raise TypeError('unsupported extended numpy scalar')
        return encode(converted, depth + 1)
    if isinstance(value, tuple):
        return ['tuple', [encode(v, depth + 1) for v in value]]
    if isinstance(value, (list, collections.UserList)):
        return ['list', [encode(v, depth + 1) for v in value]]
    if isinstance(value, collections.abc.Mapping):
        return ['dict', [[encode(k, depth + 1), encode(v, depth + 1)]
                         for k, v in value.items()]]
    if isinstance(value, (set, frozenset)):
        return ['set' if isinstance(value, set) else 'frozenset',
                [encode(v, depth + 1) for v in value]]
    raise TypeError('result is not supported data')

try:
    setup = receive()
    namespace = {'__name__': '__main__', '__file__': '<submission>'}
    exec(compile(setup['code'], '<submission>', 'exec'), namespace)
    function = namespace.get(setup['name'])
    if not callable(function):
        raise TypeError('missing callable')
    send(['ready'])
    while True:
        args = receive()
        result = function(*args)
        send(['value', encode(result)])
except BaseException:
    # Exit status is never interpreted as correctness by the parent.
    os._exit(1)
'''


def _cube(a):
    target = abs(a)
    lo, hi = 0, 1 << ((target.bit_length() + 2) // 3)
    while lo <= hi:
        mid = (lo + hi) // 2
        value = mid ** 3
        if value == target:
            return True
        if value < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return False


def _nested(s):
    # A deliberately direct, independent contiguous-substring oracle.
    for start, char in enumerate(s):
        if char != '[':
            continue
        balance = peak = 0
        for char in s[start:]:
            balance += 1 if char == '[' else -1
            peak = max(peak, balance)
            if balance == 0:
                if peak >= 2:
                    return True
                break
    return False


def _cases(task):
    """Create fresh deterministic inputs and independently computed answers."""
    rng = random.Random(0xC0DE0000 + int(task[1:]))
    cases = []

    def put(answer, *args):
        cases.append((args, answer))

    if task == 'P015':
        ns = [0, 1, 2, 5, 9, 10, 11, 99, 100, 101, 999, 1000]
        ns += [rng.randrange(2000) for _ in range(25)]
        ns += [10000, 100000, 1000000]
        for n in ns:
            put(' '.join(map(str, range(n + 1))), n)

    elif task == 'P019':
        words = 'zero one two three four five six seven eight nine'.split()
        samples = [[], words, words[::-1], ['two', 'two', 'three', 'three', 'four', 'five', 'six']]
        samples += [[w] for w in words]
        samples += [list(p) for p in itertools.product(words, repeat=2)]
        samples += [rng.choices(words, k=rng.randrange(121)) for _ in range(160)]
        for sample in samples:
            put(' '.join(sorted(sample, key=words.index)), ' '.join(sample))

    elif task == 'P028':
        samples = [[], [''], ['', '', ''], ['a', 'b', 'c'], ['ab', 'cd'],
                   [' a', ' ', 'b\n', '\t'], ['é', '漢字', '🙂', 'e\u0301'],
                   ['\x00', '\\', '\"', "'"], ['a', '', 'b', ''], ['x' * 10000, 'y']]
        alphabet = 'abcXYZ 09,\n\té漢🙂\x00'
        for _ in range(160):
            samples.append([''.join(rng.choices(alphabet, k=rng.randrange(50)))
                            for _ in range(rng.randrange(50))])
        samples.append(['ab', '', 'c'] * 2000)
        for sample in samples:
            put(''.join(sample), sample)

    elif task == 'P035':
        samples = [[1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
                   [-5], [0], [-3, -1, -2], [7, 7], [10, -20, 3],
                   [-10**25, -10**24], [2**53 + 1, 2**53],
                   [-0.0, 0.0], [-0.9, -0.1, -0.5], [1, 1.25, -2]]
        samples += [[rng.randint(-10**9, 10**9) for _ in range(rng.randint(1, 100))]
                    for _ in range(120)]
        samples += [[rng.randint(-10**8, 10**8) / 37.0 for _ in range(rng.randint(1, 100))]
                    for _ in range(230)]
        samples += [[rng.choice([rng.randint(-100, 100), rng.uniform(-100, 100)])
                     for _ in range(rng.randint(1, 80))] for _ in range(12)]
        for sample in samples:
            put(sorted(sample)[-1], sample)

    elif task == 'P043':
        samples = [[], [0], [0, 0], [1, 3, 5, 0], [1, 3, -2, 1],
                   [2, 4, -5, 3, 5, 7], [1, 1], [10**29, -10**29],
                   list(range(1, 501)) + [-499]]
        samples += [list(p) for size in range(5)
                    for p in itertools.product(range(-2, 3), repeat=size)]
        samples += [[rng.randint(-1000, 1000) for _ in range(rng.randrange(80))]
                    for _ in range(160)]
        for sample in samples:
            seen = set()
            answer = False
            for value in sample:
                if -value in seen:
                    answer = True
                    break
                seen.add(value)
            put(answer, sample)

    elif task == 'P047':
        samples = [[3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [3], [2, 3],
                   [-4, -1], [0, 0], [100, 1, 2, 3], [1.125, 2.25],
                   [1, 2.5, 4], [4, 1, 4, 1, 4, 1]]
        samples += [[rng.randint(-10000, 10000) for _ in range(rng.randint(1, 101))]
                    for _ in range(150)]
        samples += [[rng.randint(-10**6, 10**6) / 113.0
                     for _ in range(rng.randint(1, 100))] for _ in range(150)]
        for sample in samples:
            ordered = sorted(sample)
            mid = len(sample) // 2
            answer = ordered[mid] if len(sample) % 2 else (ordered[mid - 1] + ordered[mid]) / 2
            put(answer, sample)

    elif task == 'P053':
        values = [-10**29, -2**64, -2**53 - 1, -13, -1, 0, 1, 7,
                  2**53 + 1, 2**64, 10**29, False, True]
        for x, y in itertools.product(values, repeat=2):
            put(x + y, x, y)
        for _ in range(160):
            x, y = rng.randint(-10**29, 10**29), rng.randint(-10**29, 10**29)
            put(x + y, x, y)

    elif task == 'P055':
        values = [0, 1]
        for _ in range(85):
            values.append(values[-1] + values[-2])
        for n in [0, False, 1, True, 2, 10, 86] + list(range(3, 86)):
            put(values[n], n)

    elif task == 'P064':
        words = ['', 'y', 'Y', 'yy', 'YYY', 'Yb', 'by', 'bY', 'yyA', 'aYy',
                 'abcde', 'ACEDY', 'rhythm', 'aeiouAEIOU', 'bcdfghjklmnpqrstvwxz']
        alphabet = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ'
        words += list(alphabet)
        for _ in range(250):
            word = ''.join(rng.choices(alphabet, k=rng.randrange(301)))
            if rng.randrange(2):
                word += rng.choice('yY')
            words.append(word)
        for word in words:
            put(sum(c in 'aeiouAEIOU' for c in word) + int(word.endswith(('y', 'Y'))), word)

    elif task == 'P075':
        primes = [p for p in range(2, 100) if all(p % d for d in range(2, math.isqrt(p) + 1))]
        products = {a * b * c for a in primes for b in primes for c in primes if a * b * c < 100}
        for a in [8, 12, 18, 20, 45, 98, 99, 30, 0, -1, 1] + list(range(-102, 100)):
            put(a in products, a)

    elif task == 'P077':
        values = [0, 1, -1, 2, 64, 180, -8, -27, -64]
        values += list(range(101))
        roots = list(range(2, 25)) + [100, 999, 1000, 65536, 10**6, 10**8, 464158883]
        roots += [rng.randrange(1, 464158884) for _ in range(45)]
        for root in roots:
            values.extend([root**3 - 1, root**3, root**3 + 1])
        for root in roots[:24]:
            values.extend([-root**3 - 1, -root**3, -root**3 + 1])
        values += [-464158883**3, -464158883**3 + 1, -(10**26 - 1), 10**26 - 1]
        values += [rng.randrange(10**26) for _ in range(80)]
        for a in values:
            put(_cube(a), a)

    elif task == 'P095':
        keysets = [[], ['a', 'b'], ['A', 'B'], ['a', 'A', 'B'], ['Name', 'Age'],
                   ['STATE', 'ZIP'], [''], ['1'], ['2019'], ['8'], ['_'],
                   ['p', '5', 'a'], ['a1', 'b'], ['first_name', 'or$50,00ange'],
                   ['A1', 'B_C'], ['é', 'à'], ['É', 'À'], ['漢'], ['aB'], ['a', '']]
        pool = ['a', 'xyz', 'ABC', 'Z', 'Mixed', '', '123', '_', 'a1', 'X_2', 'name_here', '99!']
        keysets += [rng.sample(pool, rng.randrange(len(pool) + 1)) for _ in range(200)]
        for keys in keysets:
            sample = {k: rng.choice([None, 17, 'UPPER', ['lower'], {'ignored': True}]) for k in keys}
            put(bool(sample) and (all(k.islower() for k in sample) or all(k.isupper() for k in sample)), sample)

    elif task == 'P107':
        even = odd = 0
        for n in range(1, 1001):
            if str(n) == str(n)[::-1]:
                if n % 2:
                    odd += 1
                else:
                    even += 1
            put((even, odd), n)

    elif task == 'P111':
        strings = ['', 'a b c', 'a b b a', 'a b c a b', 'b b b b a',
                   ' p r', 'h  i j j   k l  m  o o  ', ' a', 'a  b ', 'a a b b c']
        for _ in range(250):
            tokens = rng.choices('abcdefghijklmno', k=rng.randint(1, 150))
            strings.append(' ' * rng.randrange(4) + ''.join(t + ' ' * rng.randint(1, 4) for t in tokens))
        for s in strings:
            counts = collections.Counter(s.split())
            highest = max(counts.values(), default=0)
            put({k: v for k, v in counts.items() if v == highest}, s)

    elif task == 'P116':
        arrays = [[1, 5, 2, 3, 4], [1, 0, 2, 3, 4], [-2, -3, -4, -5, -6],
                  [], [0], [0, 0, 1, 1], [3, 5, 6, 9, 10, 12],
                  [2**i for i in range(64, -1, -1)], list(range(100, -1, -1)),
                  [2**64 - 1, 2**64, 2**64 + 1, 0, 1]]
        arrays += [[rng.randrange(10**9) for _ in range(rng.randrange(100))] for _ in range(160)]
        arrays += [rng.choices(range(32), k=rng.randrange(80)) for _ in range(80)]
        for arr in arrays:
            put(sorted(arr, key=lambda x: (bin(abs(x)).count('1'), x)), arr)

    elif task == 'P121':
        arrays = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321], [1], [2],
                  [-3, 1, -5], [0, 9, 0, 7], [2, 3, 4, 5], [10**20 + 1, 0, -1]]
        arrays += [[rng.randint(-1000, 1000) for _ in range(rng.randint(1, 101))] for _ in range(250)]
        for arr in arrays:
            put(sum(x for i, x in enumerate(arr) if i % 2 == 0 and x % 2 != 0), arr)

    elif task == 'P125':
        strings = ['Hello world!', 'Hello,world!', 'abcdef', '', 'a', 'b', 'z',
                   'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'bbbb', '123!?', ' a  b ',
                   'one\ntwo', 'one\n\ntwo\n', 'a,b c,d', 'a,b\nc,d', '   ', '\n',
                   'a,b,c', 'a', 'Word', 'One TWO Three', '  one   two  ']
        for _ in range(150):
            strings.append(''.join(rng.choices('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!?_', k=rng.randrange(151))))
        for _ in range(100):
            words = [''.join(rng.choices('abcXYZ!?', k=rng.randint(1, 12))) for _ in range(rng.randint(2, 15))]
            strings.append(','.join(words))
            strings.append(' ' * rng.randrange(3) + ''.join(w + rng.choice([' ', '  ', '\n', ' \n ']) for w in words))
        for s in strings:
            if any(c.isspace() for c in s):
                answer = s.split()
            elif ',' in s:
                answer = s.split(',')
            else:
                answer = sum(c in 'bdfhjlnprtvxz' for c in s)
            put(answer, s)

    elif task == 'P131':
        values = list(range(1, 1000)) + [2000, 24680, 101, 105, 235, 97531, 9999999999]
        for _ in range(180):
            values.append(int(rng.choice('123456789') + ''.join(rng.choices('0123456789', k=rng.randrange(70)))))
        for n in values:
            odd = [int(c) for c in str(n) if int(c) % 2]
            put(math.prod(odd) if odd else 0, n)

    elif task == 'P132':
        strings = ['[[]]', '[]]]]]]][[[[[]', '[][]', '[]', '[[][]]', '[[]][[',
                   '[][][]', '[[][][', '', '[', ']', '[[', ']]']
        strings += [''.join(chars) for size in range(10) for chars in itertools.product('[]', repeat=size)]
        strings += ['[' * 469, ']' * 469, '[]' * 234 + '[', '[' + '[]' * 233 + '[[',
                    '[' * 200 + '[]' * 120 + '[' * 29, '[' * 234 + ']' * 234 + '[',
                    ']' * 230 + '[[]]' + '[' * 235]
        strings += [''.join(rng.choices('[]', k=rng.randint(300, 469))) for _ in range(100)]
        for s in strings:
            if s != '[][]]':  # The owner explicitly excludes this exact input.
                put(_nested(s), s)

    elif task == 'P160':
        samples = [(['+', '*', '-'], [2, 3, 4, 5]), (['**', '**'], [2, 3, 2]),
                   (['**', '**'], [3, 2, 3]), (['//', '//'], [10, 3, 2]),
                   (['-', '-'], [2, 5, 3]), (['**'], [0, 0]), (['//'], [7, 2]),
                   (['*', '**'], [2, 3, 4]), (['-', '*'], [1, 2, 3]),
                   (['**', '**', '**'], [2, 2, 2, 2]), (['+'], [0, 0])]
        ops = ['+', '-', '*', '//', '**']
        for operators in itertools.product(ops, repeat=2):
            for operands in [[2, 3, 2], [0, 1, 2], [1, 0, 2], [9, 2, 3], [2, 1, 0], [5, 2, 2], [10, 3, 2]]:
                samples.append((list(operators), operands))
        for _ in range(300):
            operands = [rng.randrange(10) for _ in range(rng.randint(2, 9))]
            operators = []
            for _ in range(len(operands) - 1):
                operators.append(rng.choice(ops[:-1] if operators and operators[-1] == '**' else ops))
            samples.append((operators, operands))
        for operators, operands in samples:
            expression = str(operands[0]) + ''.join(op + str(n) for op, n in zip(operators, operands[1:]))
            try:
                # All components are grader-generated integers and whitelist
                # operators, with exponent towers explicitly bounded above.
                answer = eval(expression, {'__builtins__': {}}, {})
            except ZeroDivisionError:
                continue
            put(answer, operators, operands)

    return cases


def _decode(value, depth=0):
    if depth > 80 or not isinstance(value, list) or not value:
        raise ValueError('invalid result data')
    tag = value[0]
    if tag == 'none' and len(value) == 1:
        return None
    if tag == 'complex' and len(value) == 3:
        return complex(value[1], value[2])
    if tag == 'fraction' and len(value) == 3:
        return fractions.Fraction(int(value[1]), int(value[2]))
    if len(value) != 2:
        raise ValueError('invalid result data')
    item = value[1]
    if tag in ('bool', 'str', 'float'):
        if type(item) is not {'bool': bool, 'str': str, 'float': float}[tag]:
            raise ValueError('invalid scalar')
        return item
    if tag == 'int':
        return int(item)
    if tag == 'decimal':
        return decimal.Decimal(item)
    if tag == 'bytes':
        return bytes.fromhex(item)
    if tag == 'bytearray':
        return bytearray.fromhex(item)
    if tag in ('list', 'tuple', 'set', 'frozenset'):
        constructor = {'list': list, 'tuple': tuple, 'set': set, 'frozenset': frozenset}[tag]
        return constructor(_decode(v, depth + 1) for v in item)
    if tag == 'dict':
        return {_decode(k, depth + 1): _decode(v, depth + 1) for k, v in item}
    raise ValueError('unknown result type')


def _equal(actual, expected):
    if actual == expected:
        return True
    if type(expected) is float:
        try:
            return abs(actual - expected) <= 1e-6
        except TypeError:
            if isinstance(actual, decimal.Decimal):
                return abs(actual - decimal.Decimal.from_float(expected)) <= decimal.Decimal('0.000001')
    return False


def _exchange(channel, request, deadline):
    def remaining():
        left = deadline - time.monotonic()
        if left <= 0:
            raise TimeoutError
        channel.settimeout(left)

    def receive_exact(size):
        parts = []
        while size:
            remaining()
            part = channel.recv(min(size, 1024 * 1024))
            if not part:
                raise EOFError
            parts.append(part)
            size -= len(part)
        return b''.join(parts)

    payload = json.dumps(request, ensure_ascii=True, separators=(',', ':')).encode()
    if len(payload) > _MAX_FRAME:
        raise ValueError('oversized request')
    remaining()
    channel.sendall(struct.pack('!I', len(payload)) + payload)
    size = struct.unpack('!I', receive_exact(4))[0]
    if size > _MAX_FRAME:
        raise ValueError('oversized response')
    response = json.loads(receive_exact(size))
    if time.monotonic() > deadline:
        raise TimeoutError
    return response


def verify(task_id: str, code: str) -> str:
    """Return PASS iff a submitted function passes this task's hidden cases.

    Malformed submissions, exceptions, resource exhaustion and timeouts yield
    FAIL. Submitted code is executed only in a fresh, disposable subprocess.
    """
    process = channel = child_channel = directory = None
    deadline = time.monotonic() + _TOTAL_SECONDS
    try:
        if type(task_id) is not str or task_id not in _FUNCTIONS or type(code) is not str:
            return 'FAIL'
        if len(code.encode('utf-8')) > _MAX_SOURCE:
            return 'FAIL'
        cases = _cases(task_id)
        directory = tempfile.TemporaryDirectory(prefix='.verifier-', dir=os.path.dirname(os.path.abspath(__file__)))
        channel, child_channel = socket.socketpair()
        environment = {
            'PATH': os.defpath, 'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8',
            'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1',
            'MKL_NUM_THREADS': '1', 'NUMEXPR_NUM_THREADS': '1',
        }
        process = subprocess.Popen(
            [sys.executable, '-I', '-u', '-c', _WORKER, str(child_channel.fileno())],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            cwd=directory.name, env=environment, pass_fds=(child_channel.fileno(),),
            start_new_session=True,
        )
        child_channel.close()
        child_channel = None
        response = _exchange(channel, {'code': code, 'name': _FUNCTIONS[task_id]},
                             min(deadline, time.monotonic() + _CASE_SECONDS))
        if response != ['ready']:
            return 'FAIL'
        for args, expected in cases:
            response = _exchange(channel, args, min(deadline, time.monotonic() + _CASE_SECONDS))
            if not isinstance(response, list) or len(response) != 2 or response[0] != 'value':
                return 'FAIL'
            if not _equal(_decode(response[1]), expected):
                return 'FAIL'
            if time.monotonic() > deadline:
                return 'FAIL'
        return 'PASS'
    except BaseException:
        return 'FAIL'
    finally:
        # Always reap the worker, including ordinary children in its process
        # group, even if it closed the protocol or tried to exit successfully.
        if process is not None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except BaseException:
                pass
            try:
                process.kill()
                process.wait(timeout=0.5)
            except BaseException:
                pass
        for stream in (channel, child_channel):
            if stream is not None:
                try:
                    stream.close()
                except BaseException:
                    pass
        if directory is not None:
            try:
                directory.cleanup()
            except BaseException:
                pass
