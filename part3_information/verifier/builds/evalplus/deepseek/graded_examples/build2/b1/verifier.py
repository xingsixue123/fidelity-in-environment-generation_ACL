"""Hidden grader for the function-level tasks in tasks/ (P000 .. P135).

Public API:

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

Every submission is executed in a separate Python subprocess; the grader
process never executes submitted code.  See DECISIONS.md for the per-task
choices (input domains, comparison rules, time limits).
"""

from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import tempfile

# ---------------------------------------------------------------------------
# Runner executed inside the subprocess.  It is embedded so the deliverable is
# a single self-contained verifier.py.
# ---------------------------------------------------------------------------

_RUNNER_SRC = r'''
import importlib.util
import json
import os
import signal
import sys

_OPEN = open
_DUMP = json.dump
_REPLACE = os.replace
_FSYNC = os.fsync


class _CallTimeout(BaseException):
    pass


def _on_alarm(signum, frame):
    raise _CallTimeout('timeout')


def _write(path, payload):
    tmp = path + '.tmp'
    with _OPEN(tmp, 'w', encoding='utf-8') as fh:
        _DUMP(payload, fh)
        fh.flush()
        _FSYNC(fh.fileno())
    _REPLACE(tmp, path)


def _sanitize(obj, depth=0):
    if depth > 20:
        raise ValueError('return value nested too deeply')
    if obj is None:
        return None
    if obj is True or obj is False:
        return obj
    if isinstance(obj, bool):
        return bool(obj)
    if isinstance(obj, int):
        if obj.bit_length() > 100000:
            raise ValueError('integer too large')
        return int(obj)
    if isinstance(obj, float):
        return float(obj)
    if isinstance(obj, str):
        if len(obj) > 1000000:
            raise ValueError('string too long')
        return obj
    if isinstance(obj, (list, tuple)):
        if len(obj) > 100000:
            raise ValueError('sequence too long')
        out = []
        for value in obj:
            out.append(_sanitize(value, depth + 1))
        return out
    if isinstance(obj, dict):
        if len(obj) > 100000:
            raise ValueError('mapping too large')
        out = {}
        for key, value in obj.items():
            if not isinstance(key, str):
                raise TypeError('non-string mapping key')
            out[key] = _sanitize(value, depth + 1)
        return out
    tolist = getattr(obj, 'tolist', None)
    if callable(tolist):
        try:
            converted = tolist()
        except Exception:
            converted = None
        if converted is not None and converted is not obj:
            return _sanitize(converted, depth + 1)
    item = getattr(obj, 'item', None)
    if callable(item):
        try:
            converted = item()
        except Exception:
            converted = None
        if converted is not None and converted is not obj:
            return _sanitize(converted, depth + 1)
    raise TypeError('unsupported return type: ' + type(obj).__name__)


def main():
    spec_path = sys.argv[1]
    out_path = sys.argv[2]
    results = []
    try:
        with _OPEN(spec_path, 'r', encoding='utf-8') as fh:
            spec = json.load(fh)
        fn_name = spec['fn']
        tests = spec['tests']
        per_call = float(spec.get('timeout', 4.0))
        module_path = spec['module']

        sys.path.insert(0, os.path.dirname(module_path))
        try:
            mspec = importlib.util.spec_from_file_location(
                'submission_under_test', module_path)
            module = importlib.util.module_from_spec(mspec)
            sys.modules['submission_under_test'] = module
            mspec.loader.exec_module(module)
            fn = getattr(module, fn_name)
        except BaseException as exc:  # syntax errors, import-time crashes...
            _write(out_path, {
                'load_error': type(exc).__name__ + ': ' + str(exc)[:400],
                'results': [],
                'done': True,
            })
            return

        try:
            signal.signal(signal.SIGALRM, _on_alarm)
            have_alarm = True
        except BaseException:
            have_alarm = False

        for index, args in enumerate(tests):
            if not isinstance(args, list):
                args = list(args)
            entry = {'i': index}
            try:
                if have_alarm:
                    signal.setitimer(signal.ITIMER_REAL, per_call)
                try:
                    value = fn(*args)
                finally:
                    if have_alarm:
                        signal.setitimer(signal.ITIMER_REAL, 0.0)
                try:
                    entry = {'i': index, 'ok': True,
                             'value': _sanitize(value)}
                except BaseException as exc:
                    entry = {'i': index, 'ok': False,
                             'err': 'bad return value: ' +
                                    type(exc).__name__ + ': ' + str(exc)[:200]}
            except _CallTimeout:
                entry = {'i': index, 'ok': False, 'err': 'timeout'}
            except BaseException as exc:
                entry = {'i': index, 'ok': False,
                         'err': type(exc).__name__ + ': ' + str(exc)[:300]}
            results.append(entry)
            _write(out_path, {'results': results, 'done': False})
            if not entry.get('ok'):
                break

        _write(out_path, {'results': results, 'done': True})
    except BaseException as exc:
        try:
            _write(out_path, {
                'results': results,
                'done': False,
                'runner_error': type(exc).__name__ + ': ' + str(exc)[:300],
            })
        except BaseException:
            pass


if __name__ == '__main__':
    main()
'''


# ---------------------------------------------------------------------------
# Trusted helpers used to build expected answers (run in the grader process).
# ---------------------------------------------------------------------------

def _is_prime_int(n):
    if not isinstance(n, int):
        try:
            n = int(n)
        except Exception:
            return False
    if n < 2:
        return False
    small = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)
    for p in small:
        if n % p == 0:
            return n == p
    d = n - 1
    r = 0
    while d % 2 == 0:
        d //= 2
        r += 1
    for a in small:
        if a >= n:
            continue
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(r - 1):
            x = (x * x) % n
            if x == n - 1:
                break
        else:
            return False
    return True


def _fibfib(n):
    if n < 0:
        raise ValueError('negative n')
    if n == 0 or n == 1:
        return 0
    if n == 2:
        return 1
    a, b, c = 0, 0, 1
    for _ in range(3, n + 1):
        a, b, c = b, c, a + b + c
    return c


def _collatz_odd(n):
    seq = []
    while True:
        if n % 2 == 1:
            seq.append(n)
        if n == 1:
            break
        if n % 2 == 0:
            n //= 2
        else:
            n = 3 * n + 1
    return sorted(seq)


def _closest_integer(value):
    number = float(value)
    whole = int(number)
    fractional = abs(number) % 1.0
    away = 1 if fractional >= 0.5 else 0
    if number >= 0:
        return whole + away
    return whole - away


def _intersection(interval1, interval2):
    start = max(interval1[0], interval2[0])
    end = min(interval1[1], interval2[1])
    if start > end:
        return 'NO'
    return 'YES' if _is_prime_int(end - start) else 'NO'


def _prime_fib_values():
    # First 12 Fibonacci numbers that are prime (F3, F4, ... F83).
    return [
        2,
        3,
        5,
        13,
        89,
        233,
        1597,
        28657,
        514229,
        433494437,
        2971215073,
        99194853094755497,
    ]


def _build_tasks():
    prime_fibs = _prime_fib_values()

    tasks = {}

    tasks['P000'] = {
        'fn': 'has_close_elements',
        'tests': [
            [[1.0, 2.0, 3.0], 0.5],
            [[1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3],
            [[1.0, 2.0, 3.0, 4.0, 5.0], 1.0],
            [[1.0, 2.0, 5.9, 4.0, 5.0], 0.95],
            [[1.0, 2.0, 5.9, 4.0, 5.0], 0.8],
            [[1.0, 2.0, 3.9, 4.0, 5.0, 2.2], 0.3],
            [[1.0, 2.0, 3.9, 4.0, 5.0, 2.2], 0.05],
            [[1.0, 2.0, 3.0, 4.0, 5.0, 2.0], 0.1],
            [[1.0, 2.0, 3.0, 4.0, 5.0, 2.0], 0.05],
            [[1.0], 0.5],
            [[], 0.5],
            [[-1.0, 0.0, 1.0], 0.6],
            [[5.0, 5.0001], 0.001],
        ],
    }
    tasks['P000']['expected'] = [
        False, True, False, True, False, True, False, True, True,
        False, False, False, True,
    ]

    tasks['P002'] = {
        'fn': 'truncate_number',
        'tests': [
            [1e-323],
            [3.5],
            [1.0],
            [0.5],
            [2.999999],
            [1234.5678],
            [1e-12],
            [123456789.12345678],
        ],
    }
    tasks['P002']['expected'] = [x[0] - int(x[0]) for x in tasks['P002']['tests']]
    tasks['P002']['float_rel_tol'] = 1e-7
    tasks['P002']['float_abs_tol'] = 0.0

    tasks['P006'] = {
        'fn': 'parse_nested_parens',
        'tests': [
            [''],
            ['(()()) ((())) () ((())()())'],
            ['()'],
            ['((()))'],
            ['(()())'],
            ['() () ()'],
            ['((())()())'],
            ['(()()()) ((())(()))'],
        ],
    }
    tasks['P006']['expected'] = [
        [], [2, 3, 1, 3], [1], [3], [2], [1, 1, 1], [3], [2, 3],
    ]

    tasks['P009'] = {
        'fn': 'rolling_max',
        'tests': [
            [[]],
            [[-1, -2, -3, -4, -5, -4, -3, -2, -1]],
            [[1, 2, 3, 2, 3, 4, 2]],
            [[5]],
            [[-5]],
            [[0, 0, 0]],
            [[3, 1, 2]],
            [[2, 2, 1, 3]],
            [[10, 9, 8, 7]],
        ],
    }
    tasks['P009']['expected'] = [
        [],
        [-1, -1, -1, -1, -1, -1, -1, -1, -1],
        [1, 2, 3, 3, 3, 4, 4],
        [5],
        [-5],
        [0, 0, 0],
        [3, 3, 3],
        [2, 2, 2, 3],
        [10, 10, 10, 10],
    ]

    tasks['P022'] = {
        'fn': 'filter_integers',
        'tests': [
            [[True, False, None, 0, -10, 'test', [], {}, 3.14]],
            [['a', 3.14, 5]],
            [[1, 2, 3, 'abc', {}, []]],
            [[]],
            [[1, -1, 0]],
            [[True, False]],
            [[1.0, 2.0]],
            [[2 ** 100, -(2 ** 100)]],
            [[None, '1', 1]],
        ],
    }
    tasks['P022']['expected'] = [
        [0, -10],
        [5],
        [1, 2, 3],
        [],
        [1, -1, 0],
        [],
        [],
        [2 ** 100, -(2 ** 100)],
        [1],
    ]

    tasks['P023'] = {
        'fn': 'strlen',
        'tests': [
            [''],
            ['abc'],
            ['hello world'],
            ['\u00e1\u00e9\u00ed'],
            ['a\nb\tc'],
            ['x' * 1000],
        ],
    }
    tasks['P023']['expected'] = [0, 3, 11, 3, 5, 1000]

    tasks['P032'] = {
        'fn': 'find_zero',
        'mode': 'root',
        'tests': [
            [[1, 2]],
            [[-6, 11, -6, 1]],
            [[8, -12, 6, -1]],
            [[-7, 1]],
            [[5, -1]],
            [[-100, 1]],
            [[-3125, 0, 0, 0, 0, 1]],
            [[2, -1, 0, 1]],
            [[1, 0, -3, 1]],
            [[0, 1, 0, 1]],
            [[1, 0, 0, 0, 0, 1]],
            [[9450000, 9, -7, 3, 2, 6, 1, -4, -10, 6, 17, -1]],
            [[9450000, 9, -7, 3, 2, 8, 2, -4, -10, 6, 5, -1]],
        ],
    }

    tasks['P039'] = {
        'fn': 'prime_fib',
        'tests': [[n] for n in [12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1]],
    }
    tasks['P039']['expected'] = [prime_fibs[n - 1] for n in [12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1]]

    tasks['P052'] = {
        'fn': 'below_threshold',
        'tests': [
            [[], 5],
            [[1, 20, 4, 10], 5],
            [[1, 2, 4, 10], 100],
            [[1, 2], 3],
            [[1, 3], 3],
            [[-1, -2], 0],
            [[0], 0],
            [[-5, -4, -3], -2],
        ],
    }
    tasks['P052']['expected'] = [True, False, True, True, False, True, False, True]

    tasks['P063'] = {
        'fn': 'fibfib',
        'tests': [[n] for n in [57, 100, 20, 10, 8, 5, 3, 2, 1, 0]],
    }
    tasks['P063']['expected'] = [_fibfib(n) for n in [57, 100, 20, 10, 8, 5, 3, 2, 1, 0]]

    tasks['P076'] = {
        'fn': 'is_simple_power',
        'tests': [
            [82, 1],
            [-2, -2],
            [1, 4],
            [2, 2],
            [8, 2],
            [3, 2],
            [3, 1],
            [5, 3],
            [-8, -2],
            [8, -2],
            [4, -2],
            [-2, 2],
            [27, 3],
            [81, 3],
            [9, 3],
            [10, 3],
            [1, 2],
            [1, 1],
            [2, 1],
            [-1, -1],
            [1, -1],
            [-1, 2],
            [16, 2],
            [15, 2],
        ],
    }
    tasks['P076']['expected'] = [
        False, True, True, True, True, False, False, False,
        True, False, True, False, True, True, True, False,
        True, True, False, True, True, False, True, False,
    ]

    tasks['P099'] = {
        'fn': 'closest_integer',
        'tests': [
            ['-578000000007654321.12345'],
            ['-6.5'],
            ['10'],
            ['15.3'],
            ['14.5'],
            ['-14.5'],
            ['0'],
            ['0.5'],
            ['-0.5'],
            ['1.5'],
            ['-1.5'],
            ['2.4'],
            ['2.6'],
            ['-2.4'],
            ['-2.6'],
            ['123456789.9'],
            ['-123456789.9'],
            ['1e3'],
            ['-1e3'],
            ['3.0'],
        ],
    }
    tasks['P099']['expected'] = [_closest_integer(s) for s in [t[0] for t in tasks['P099']['tests']]]

    tasks['P102'] = {
        'fn': 'choose_num',
        'tests': [
            [12, 15],
            [13, 12],
            [12, 12],
            [13, 13],
            [13, 14],
            [14, 15],
            [1, 2],
            [1, 1],
            [2, 2],
            [3, 5],
            [5, 5],
            [5, 6],
            [100, 101],
            [101, 102],
        ],
    }
    tasks['P102']['expected'] = [14, -1, 12, -1, 14, 14, 2, -1, 2, 4, -1, 6, 100, 102]

    tasks['P112'] = {
        'fn': 'reverse_delete',
        'tests': [
            ['abcde', 'ae'],
            ['abcdef', 'b'],
            ['abcdedcba', 'ab'],
            ['', ''],
            ['abc', ''],
            ['aba', 'b'],
            ['abcba', ''],
            ['a', 'a'],
            ['ab', 'ab'],
            ['racecar', 'r'],
            ['abcdef', 'abcdef'],
        ],
    }
    tasks['P112']['expected'] = [
        ['bcd', False],
        ['acdef', False],
        ['cdedc', True],
        ['', True],
        ['abc', False],
        ['aa', True],
        ['abcba', True],
        ['', True],
        ['', True],
        ['aceca', True],
        ['', True],
    ]

    collatz_inputs = [
        9999999999999999999999999999999999,
        14,
        5,
        1,
        2,
        3,
        6,
        7,
        19,
        27,
        97,
        871,
        6171,
    ]
    tasks['P123'] = {
        'fn': 'get_odd_collatz',
        'tests': [[n] for n in collatz_inputs],
    }
    tasks['P123']['expected'] = [_collatz_odd(n) for n in collatz_inputs]

    tasks['P124'] = {
        'fn': 'valid_date',
        'tests': [
            ['04-02-2-20'],
            ['01-04-2022-32-2000'],
            ['03-11-2000'],
            ['15-01-2012'],
            ['04-0-2040'],
            ['06-04-2020'],
            ['06/04/2020'],
            [''],
            ['01-01-2020'],
            ['12-31-2020'],
            ['01-31-2020'],
            ['04-30-2020'],
            ['04-31-2020'],
            ['02-28-2020'],
            ['02-29-2020'],
            ['02-29-2019'],
            ['02-30-2020'],
            ['00-10-2020'],
            ['13-10-2020'],
            ['10-00-2020'],
            ['10-32-2020'],
            ['1-01-2020'],
            ['01-1-2020'],
            ['01-01-20'],
            ['01-01-20200'],
            ['001-01-2020'],
            ['01-01-202'],
            ['abc'],
            ['01-01-2020 '],
            ['01-01-2020\n'],
            ['01-01-9999'],
        ],
    }
    tasks['P124']['expected'] = [
        False, False, True, False, False, True, False,
        False, True, True, True, True, False, True, True, True,
        False, False, False, False, False, False, False, False,
        False, False, False, False, False, False, True,
    ]

    tasks['P126'] = {
        'fn': 'is_sorted',
        'tests': [
            [[1, 2, 2, 3, 3, 4]],
            [[1, 2, 2, 2, 3, 4]],
            [[5]],
            [[1, 2, 3, 4, 5]],
            [[1, 3, 2, 4, 5]],
            [[1, 2, 2, 2]],
            [[1, 1, 2, 2]],
            [[1, 1]],
            [[1, 1, 1]],
            [[]],
            [[3, 2]],
            [[0, 0]],
            [[0, 0, 0]],
            [[0, 1, 1, 2]],
            [[2, 2, 1, 3]],
        ],
    }
    tasks['P126']['expected'] = [
        True, False, True, True, False, False, True, True, False,
        True, False, True, False, True, False,
    ]

    interval_pairs = [
        [[-1000000001, 20], [-1000000001, 20]],
        [[1, 2], [2, 3]],
        [[-1, 1], [0, 4]],
        [[-3, -1], [-5, 5]],
        [[10, 20], [15, 25]],
        [[0, 0], [0, 0]],
        [[0, 2], [0, 2]],
        [[0, 3], [0, 3]],
        [[0, 4], [0, 4]],
        [[1, 2], [3, 4]],
        [[1, 3], [3, 5]],
        [[-10, -5], [-7, -3]],
        [[0, 14], [0, 14]],
        [[0, 13], [0, 13]],
        [[100, 200], [50, 150]],
        [[0, 1000003], [0, 1000003]],
        [[0, 2147483647], [0, 2147483647]],
    ]
    tasks['P127'] = {
        'fn': 'intersection',
        'tests': interval_pairs,
    }
    tasks['P127']['expected'] = [_intersection(a, b) for a, b in interval_pairs]

    tasks['P128'] = {
        'fn': 'prod_signs',
        'tests': [
            [[1, 2, 2, -4]],
            [[0, 1]],
            [[]],
            [[1, 2, 3]],
            [[-1, -2]],
            [[-1, 2]],
            [[0]],
            [[1, 0, -2]],
            [[2, -3, 4]],
            [[5]],
            [[-5]],
            [[-1, -1, -1]],
        ],
    }
    tasks['P128']['expected'] = [
        -9, 0, None, 6, 3, -3, 0, 0, -9, 5, -5, -3,
    ]

    tasks['P135'] = {
        'fn': 'can_arrange',
        'tests': [
            [[6, 0, 1, 2, 3]],
            [[1, 2, 4, 3, 5]],
            [[1, 2, 3]],
            [[]],
            [[1]],
            [[2, 1]],
            [[3, 2, 1]],
            [[1, 3, 2, 4]],
            [[1, 2, 3, 0]],
            [[5, 4, 3, 2, 1]],
            [[1, 2, 3, 4, 6, 5, 7]],
        ],
    }
    tasks['P135']['expected'] = [
        1, 3, -1, -1, -1, 1, 2, 2, 3, 4, 5,
    ]

    return tasks


TASKS = _build_tasks()


# ---------------------------------------------------------------------------
# Comparison logic (grader process).
# ---------------------------------------------------------------------------

def _poly_ascending(xs, x):
    total = 0.0
    for i, coeff in enumerate(xs):
        total += coeff * math.pow(x, i)
    return total


def _poly_horner(xs, x):
    total = 0.0
    for coeff in reversed(xs):
        total = total * x + coeff
    return total


def _root_ok(xs, value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        x = float(value)
    except (OverflowError, ValueError):
        return False
    if not math.isfinite(x):
        return False
    try:
        p_asc = _poly_ascending(xs, x)
        p_horner = _poly_horner(xs, x)
        scale = 1.0
        term = 1.0
        magnitude = abs(x)
        for coeff in xs:
            scale += abs(coeff) * term
            term *= magnitude
            if not math.isfinite(scale) or not math.isfinite(term):
                return False
    except (OverflowError, ValueError):
        return False
    if not (math.isfinite(p_asc) and math.isfinite(p_horner)):
        return False
    tolerance = 1e-5 * scale + 1e-6
    return abs(p_asc) <= tolerance and abs(p_horner) <= tolerance


def _values_match(expected, got, rel_tol=1e-9, abs_tol=0.0):
    if isinstance(expected, (list, tuple)):
        if not isinstance(got, (list, tuple)) or len(got) != len(expected):
            return False
        return all(_values_match(e, g, rel_tol, abs_tol)
                   for e, g in zip(expected, got))
    if isinstance(expected, bool):
        if isinstance(got, bool):
            return got == expected
        if isinstance(got, (int, float)):
            return got == expected
        return False
    if isinstance(expected, int):
        if isinstance(got, bool):
            return got == expected
        if isinstance(got, int):
            return got == expected
        if isinstance(got, float):
            return got == expected
        return False
    if isinstance(expected, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)):
            return False
        try:
            return math.isclose(float(got), float(expected),
                                rel_tol=rel_tol, abs_tol=abs_tol)
        except (OverflowError, ValueError):
            return False
    if expected is None:
        return got is None
    if isinstance(expected, str):
        return isinstance(got, str) and got == expected
    return got == expected


def _check_entry(test, spec, entry, expected):
    if not isinstance(entry, dict) or not entry.get('ok'):
        return False
    value = entry.get('value')
    if spec.get('mode') == 'root':
        xs = test[0]
        return _root_ok(xs, value)
    return _values_match(expected, value,
                         rel_tol=spec.get('float_rel_tol', 1e-9),
                         abs_tol=spec.get('float_abs_tol', 0.0))


# ---------------------------------------------------------------------------
# Public API.
# ---------------------------------------------------------------------------

_PER_CALL_TIMEOUT = 4.0
_MAX_TOTAL_SECONDS = 25.0


def _load_runner_source():
    return _RUNNER_SRC


def _write_text(path, text):
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(text)


def verify(task_id, code):
    """Return "PASS" if ``code`` correctly implements task ``task_id``."""
    try:
        if not isinstance(task_id, str) or task_id not in TASKS:
            return 'FAIL'
        if not isinstance(code, str):
            return 'FAIL'
        spec = TASKS[task_id]
        tests = spec['tests']
        if not tests:
            return 'FAIL'

        workdir = tempfile.mkdtemp(prefix='grader_')
        try:
            submission_path = os.path.join(workdir, 'submission.py')
            runner_path = os.path.join(workdir, '_runner.py')
            spec_path = os.path.join(workdir, 'spec.json')
            out_path = os.path.join(workdir, 'out.json')

            _write_text(submission_path, code)
            _write_text(runner_path, _RUNNER_SRC)

            runner_spec = {
                'fn': spec['fn'],
                'module': submission_path,
                'tests': tests,
                'timeout': spec.get('timeout', _PER_CALL_TIMEOUT),
            }
            with open(spec_path, 'w', encoding='utf-8') as fh:
                json.dump(runner_spec, fh)

            env = dict(os.environ)
            env['PYTHONIOENCODING'] = 'utf-8'
            env.pop('PYTHONPATH', None)

            total_timeout = min(
                _MAX_TOTAL_SECONDS,
                spec.get('timeout', _PER_CALL_TIMEOUT) * len(tests) + 5.0)

            try:
                subprocess.run(
                    [sys.executable, '-I', runner_path, spec_path, out_path],
                    cwd=workdir,
                    env=env,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=total_timeout,
                )
            except subprocess.TimeoutExpired:
                pass
            except Exception:
                return 'FAIL'

            payload = None
            try:
                with open(out_path, 'r', encoding='utf-8') as fh:
                    payload = json.load(fh)
            except Exception:
                payload = None

            if not isinstance(payload, dict):
                return 'FAIL'
            if payload.get('load_error') or payload.get('runner_error'):
                return 'FAIL'
            results = payload.get('results')
            if not isinstance(results, list):
                return 'FAIL'
            if len(results) < len(tests):
                # Any call that did not complete (hang, crash, process kill).
                return 'FAIL'
            for index, test in enumerate(tests):
                entry = results[index] if index < len(results) else None
                if not isinstance(entry, dict) or entry.get('i') != index:
                    return 'FAIL'
                if spec.get('mode') == 'root':
                    expected = None
                else:
                    expected = spec['expected'][index]
                if not _check_entry(test, spec, entry, expected):
                    return 'FAIL'
            return 'PASS'
        finally:
            try:
                import shutil
                shutil.rmtree(workdir, ignore_errors=True)
            except Exception:
                pass
    except BaseException:
        return 'FAIL'
