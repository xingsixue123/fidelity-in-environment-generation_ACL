import ast
import base64
import copy
import math
import numbers
import os
import signal
import subprocess
import sys
import time
import zlib


_TIMEOUT = 4.0
_PASS_EXIT = 37


def _deep_collatz_expected():
    packed = """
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
8N//AwpA3mY=
"""
    return ast.literal_eval(zlib.decompress(base64.b64decode(packed)).decode())


_FIBFIB = [
    0, 0, 1, 1, 2, 4, 7, 13, 24, 44, 81, 149, 274, 504, 927, 1705,
    3136, 5768, 10609, 19513, 35890, 66012, 121415, 223317, 410744,
    755476, 1389537, 2555757, 4700770, 8646064, 15902591, 29249425,
    53798080, 98950096, 181997601, 334745777, 615693474, 1132436852,
    2082876103, 3831006429, 7046319384, 12960201916, 23837527729,
    43844049029, 80641778674, 148323355432, 272809183135, 501774317241,
    922906855808, 1697490356184, 3122171529233, 5742568741225,
    10562230626642, 19426970897100, 35731770264967, 65720971788709,
    120879712950776, 222332455004452, 408933139743937, 752145307699165,
    1383410902447554, 2544489349890656, 4680045560037375,
    8607945812375585, 15832480722303616, 29120472094716576,
    53560898629395777, 98513851446415969, 181195222170528322,
    333269972246340068, 612979045863284359, 1127444240280152749,
    2073693258389777176, 3814116544533214284, 7015254043203144209,
    12903063846126135669, 23732434433862494162, 43650752323191774040,
    80286250603180403871, 147669437360234672073, 271606440286606849984,
    499562128250021925928, 918838005896863447985, 1690006574433492223897,
    3108406708580377597810, 5717251288910733269692,
    10515664571924603091399, 19341322569415713958901,
    35574238430251050319992, 65431225571591367370292,
    120346786571258131649185, 221352250573100549339469,
    407130262715950048358946, 748829299860308729347600,
    1377311813149359327046015, 2533271375725618104752561,
    4659412488735286161146176, 8569995677610263592944752,
    15762679542071167858843489, 28992087708416717612934417,
    53324762928098149064722658, 98079530178586034536500564,
    180396380815100901214157639,
]


_PRIME_FIB = [2, 3, 5, 13, 89, 233, 1597, 28657, 514229, 433494437,
              2971215073, 99194853094755497]


TESTS = {
    "P000": [
        (([], 0.5), False),
        (([1.0], 0.1), False),
        (([1.0, 2.0, 3.0], 0.5), False),
        (([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3), True),
        (([1.0, 2.0, 3.0, 4.0, 5.0], 1.0), False),
        (([1.0, 2.0, 3.0, 2.9, 5.0, 6.0], 0.1), False),
        (([0.1, 0.5, 1.0, 1.5, 2.0], 0.4), False),
        (([0.0, 0.2, 0.3], 0.1), True),
        (([1.0, 5.0, 1.05], 0.1), True),
        (([-5.0, -4.0, -4.25, 0.0], 0.3), True),
        (([-5.0, -4.0, -4.5, 0.0], 0.5), False),
        (([2.0, 2.0, 9.0], 1e-12), True),
        (([1e16, 1e16 + 2.0], 2.0), False),
        (([100.0, -100.0, 50.0, 50.4], 0.5), True),
    ],
    "P002": [
        ((3.5,), 0.5),
        ((1.0,), 0.0),
        ((1000000000.0,), 0.0),
        ((123.456,), 123.456 - 123.0),
        ((0.999999999,), 0.999999999),
        ((0.125,), 0.125),
        ((2900000000.75,), 0.75),
        ((2899999999.125,), 0.125),
        ((1e-13,), 1e-13),
        ((1e-100,), 1e-100),
        ((1e-323,), 1e-323),
        ((5e-324,), 5e-324),
        ((42.0000000001,), 42.0000000001 - 42.0),
        ((7.999999999999999,), 7.999999999999999 - 7.0),
    ],
    "P006": [
        (("",), []),
        (( "()",), [1]),
        (("(()()) ((())) () ((())()())",), [2, 3, 1, 3]),
        (("(((())))",), [4]),
        (("() () () ()",), [1, 1, 1, 1]),
        (("(()()) (()) ((()))",), [2, 2, 3]),
        (("()(()())",), [2]),
        (("((())(()))",), [3]),
        (("((((())))) (()(()))",), [5, 3]),
        (("() (()) ((())) (((()))) (((((())))))",), [1, 2, 3, 4, 6]),
        (("(()()()) ((()())()) (()(())())",), [2, 3, 3]),
    ],
    "P009": [
        (([],), []),
        (([1],), [1]),
        (([1, 2, 3, 2, 3, 4, 2],), [1, 2, 3, 3, 3, 4, 4]),
        (([3, 2, 1, 0, -1],), [3, 3, 3, 3, 3]),
        (([-5, -2, -9, -1, -10],), [-5, -2, -2, -1, -1]),
        (([0, 0, -1, 0, 0],), [0, 0, 0, 0, 0]),
        (([2, 1, 2, 3, 3, 2, 4],), [2, 2, 2, 3, 3, 3, 4]),
        ((list(range(40)),), list(range(40))),
        ((list(range(39, -1, -1)),), [39] * 40),
        (([10**30, -(10**30), 10**30 + 1],), [10**30, 10**30, 10**30 + 1]),
    ],
    "P022": [
        (([],), []),
        ((["a", 3.14, 5],), [5]),
        (([1, 2, 3, "abc", {}, []],), [1, 2, 3]),
        (([True, False, None, 0, -10, "test", [], {}, 3.14],), [0, -10]),
        (([False, 1, True, 2],), [1, 2]),
        (([3.0, 4, 5.0, -6, -0.0],), [4, -6]),
        (([[1, 2], (3,), {"x": 4}, {5}, 6],), [6]),
        ((["7", b"8", 9 + 0j, None, 10],), [10]),
        (([True, 1.0, False, 0.0],), []),
        ((list(range(-20, 21)) + [True, 2.0, False],), list(range(-20, 21))),
    ],
    "P023": [
        (("",), 0),
        (("abc",), 3),
        (("hello world",), 11),
        (("àèìòùáéíóúýâêîôûãñõäëïöüÿç",), 26),
        (("e\u0301",), 2),
        (("é",), 1),
        (("🙂🙃🙂",), 3),
        (("汉字とかなカナ",), 7),
        (("a\nb\x00c",), 5),
        (("αβγδεζηθ",), 8),
        (("a" * 300,), 300),
        (("🙂" * 100 + "é" * 50,), 150),
    ],
    "P032": [
        (([1, 2],), None),
        (([2, -4],), None),
        (([0, 5],), None),
        (([1, 1900000000],), None),
        (([1900000000, 1],), None),
        (([1000000000, 2000000000],), None),
        (([1999999999, -1999999997],), None),
        (([6, -13, 1, 2],), None),
        (([-2, 5, -4, 1],), None),
        (([600000000, -1300000000, 100000000, 200000000],), None),
        (([1, 2, 0],), None),
        (([-2, 1, 1, 0],), None),
        (([-1, 0, 1, 0],), None),
        (([0, 1, 0, 0],), None),
        (([0, 0, 1, 0],), None),
        (([0, 0, 0, 1],), None),
        (([0, 0],), None),
        (([0, 0, 0, 0, 0, 0, 0, 0],), None),
        (([1900000000, -1, 0, 0, 1, -1900000000],), None),
        (([-2] + [0] * 18 + [1],), None),
        (([-1] + [0] * 18 + [1],), None),
        (([-2] + [0] * 17 + [1, 0],), None),
    ],
    "P039": [((n,), value) for n, value in enumerate(_PRIME_FIB, 1)],
    "P052": [
        (([1, 2, 4, 10], 100), True),
        (([1, 20, 4, 10], 5), False),
        (([1, 8, 4, 10], 10), False),
        (([], 5), True),
        (([], 0), True),
        (([], -1), True),
        (([-5, -2, -1], 0), True),
        (([-5, 0, -1], 0), False),
        (([1.5, 2.5, 3.5], 4), True),
        (([1.5, 4.0], 4), False),
        (([10**20, -(10**20)], 10**20 + 1), True),
        (([5], 5), False),
        (([4], 5), True),
    ],
    "P063": [((n,), value) for n, value in enumerate(_FIBFIB)],
    "P076": [
        ((1, 4), True),
        ((2, 2), True),
        ((8, 2), True),
        ((3, 2), False),
        ((3, 1), False),
        ((5, 3), False),
        ((0, 0), True),
        ((0, 2), False),
        ((0, -2), False),
        ((1, 0), True),
        ((1, -100), True),
        ((-1, 0), False),
        ((-1, 1), False),
        ((-1, -1), True),
        ((16, -2), True),
        ((-2, -2), True),
        ((-8, -2), True),
        ((-8, 2), False),
        ((16, 2), True),
        ((-16, -2), False),
        ((125, 5), True),
        ((126, 5), False),
        ((81, 3), True),
        ((-81, -3), False),
        ((-27, -3), True),
        ((27, -3), False),
        ((984770902183611232881, 3), True),
        ((984770902183611232882, 3), False),
        ((984770902183611232881, -3), True),
        ((-328256967394537077627, -3), True),
        ((4722366482869645213696, 2), True),
        ((4722366482869645213697, 2), False),
        ((4700000000000000000000, 4700000000000000000000), True),
        ((4699999999999999999999, 4700000000000000000000), False),
    ],
    "P099": [
        (("10",), 10),
        (("15.3",), 15),
        (("14.5",), 15),
        (("-14.5",), -15),
        (("2.5",), 3),
        (("-2.5",), -3),
        (("0.5",), 1),
        (("-0.5",), -1),
        (("-6.00",), -6),
        (("0900",), 900),
        (("09.999",), 10),
        (("11.",), 11),
        ((".5",), 1),
        ((("-.27859"),), 0),
        (("-0",), 0),
        (("0.49999999999999999",), 1),
        (("-0.49999999999999999",), -1),
        (("1.4999999999999999",), 2),
        (("39456789009000000001",), 39456789008999997440),
        (("-39456789009000000001",), -39456789008999997440),
        (("1234567890123456789012345678901234567890",),
         1234567890123456846996462118072609669120),
        (("0000000000000000000000000000000000000015.5000",), 16),
        (("99999999999999999999999999999999999999.49",),
         99999999999999997748809823456034029568),
    ],
    "P102": [
        ((12, 15), 14),
        ((13, 12), -1),
        ((1, 1), -1),
        ((1, 2), 2),
        ((2, 2), 2),
        ((3, 3), -1),
        ((3, 4), 4),
        ((4, 9), 8),
        ((9, 10), 10),
        ((11, 11), -1),
        ((20, 10), -1),
        ((999999, 1000001), 1000000),
        ((999999, 1000000), 1000000),
        ((1000001, 1000001), -1),
        ((999999, 999999), -1),
        ((987654, 999999), 999998),
        ((888889, 900889), 900888),
        ((2, 1000001), 1000000),
    ],
    "P112": [
        (("abcde", "ae"), ("bcd", False)),
        (("abcdef", "b"), ("acdef", False)),
        (("abcdedcba", "ab"), ("cdedc", True)),
        (("", ""), ("", True)),
        (("", "abc"), ("", True)),
        (("abc", ""), ("abc", False)),
        (("aba", ""), ("aba", True)),
        (("abc", "abc"), ("", True)),
        (("aabbcc", "ac"), ("bb", True)),
        (("RaceCar", "r"), ("RaceCa", False)),
        (("àbçbà", "ç"), ("àbbà", True)),
        (("🙂a🙂", "a"), ("🙂🙂", True)),
        (("abacaba", "xyz"), ("abacaba", True)),
        (("abcdefg", "aceg"), ("bdf", False)),
    ],
    "P123": [
        ((1,), [1]),
        ((2,), [1]),
        ((3,), [1, 3, 5]),
        ((4,), [1]),
        ((5,), [1, 5]),
        ((6,), [1, 3, 5]),
        ((7,), [1, 5, 7, 11, 13, 17]),
        ((12,), [1, 3, 5]),
        ((27,), [1, 5, 23, 27, 31, 35, 41, 47, 53, 61, 71, 91, 103,
                  107, 121, 137, 155, 161, 167, 175, 233, 251, 263, 283,
                  319, 325, 377, 395, 425, 433, 445, 479, 577, 593, 719,
                  911, 1079, 1367, 1619, 2051, 2429, 3077]),
        ((97,), [1, 5, 23, 35, 47, 53, 55, 61, 71, 73, 83, 91, 97, 103,
                  107, 121, 125, 137, 155, 161, 167, 175, 233, 251, 263,
                  283, 319, 325, 377, 395, 425, 433, 445, 479, 577, 593,
                  719, 911, 1079, 1367, 1619, 2051, 2429, 3077]),
        ((2**100,), [1]),
        ((10**34 - 1,), _deep_collatz_expected()),
    ],
    "P124": [
        (("03-11-2000",), True),
        (("15-01-2012",), False),
        (("04-0-2040",), False),
        (("06-04-2020",), True),
        (("06/04/2020",), False),
        (("",), False),
        (("2-29-2001",), False),
        (("02-29-2021",), True),
        (("02-29-0000",), True),
        (("02-30-2020",), False),
        (("02-00-2020",), False),
        (("01-31-2020",), True),
        (("04-31-2020",), False),
        (("04-30-2020",), True),
        (("12-31-9999",), True),
        (("11-31-2020",), False),
        (("00-10-2020",), False),
        (("13-10-2020",), False),
        (("06-00-2020",), False),
        (("06-32-2020",), False),
        (("06-04-202",), False),
        (("06-04-20200",), False),
        (("6-04-2020",), False),
        (("06-4-2020",), False),
        (("06-04-2020 ",), False),
        ((" 06-04-2020",), False),
        (("06-04-2020\n",), False),
        (("06-04--2020",), False),
        (("06--04-2020",), False),
        (("+6-04-2020",), False),
        (("０６-０４-２０２０",), False),
        (("06-04-20a0",), False),
    ],
    "P126": [
        (([],), True),
        (([5],), True),
        (([1, 2, 3, 4, 5],), True),
        (([1, 3, 2, 4, 5],), False),
        (([1, 2, 2, 3, 3, 4],), True),
        (([1, 2, 2, 2, 3, 4],), False),
        (([0, 0],), True),
        (([0, 0, 0],), False),
        (([1, 1, 1],), False),
        (([5, 4, 3, 2, 1],), False),
        (([1, 2, 3, 3, 3, 4],), False),
        (([1, 2, 3, 4, 4, 5, 5],), True),
        (([1, 2, 2, 1],), False),
        (([0, 1, 1, 2, 3, 5, 8, 13],), True),
        (([10**30, 10**30, 10**30 + 1],), True),
        ((list(range(40)),), True),
        ((list(range(40)) + [40, 40, 40],), False),
    ],
    "P127": [
        (([1, 3], [2, 4]), "NO"),
        (([1, 2], [2, 3]), "NO"),
        (([-1, 1], [0, 4]), "NO"),
        (([-3, -1], [-5, 5]), "YES"),
        (([1, 2], [3, 4]), "NO"),
        (([0, 2], [1, 5]), "NO"),
        (([0, 3], [1, 5]), "YES"),
        (([0, 4], [1, 5]), "YES"),
        (([0, 5], [1, 5]), "NO"),
        (([-10, -5], [-7, -1]), "YES"),
        (([-10, -6], [-7, -1]), "NO"),
        (([5, 10], [5, 10]), "YES"),
        (([0, 1000000007], [0, 1100000000]), "YES"),
        (([0, 1000000008], [0, 1100000000]), "NO"),
        (([100000000, 1100000000], [0, 1100000007]), "NO"),
        (([-100, 1099998937], [-200, 1099999037]), "YES"),
        (([-100, 1099998938], [-200, 1099999038]), "NO"),
    ],
    "P128": [
        (([],), None),
        (([1, 2, 2, -4],), -9),
        (([0, 1],), 0),
        (([5],), 5),
        (([-5],), -5),
        (([0],), 0),
        (([-1, -2, 3],), 6),
        (([-1, 2, 3],), -6),
        (([1, -1, 1, -1],), 4),
        (([2, 0, -3],), 0),
        ((list(range(1, 12)),), 66),
        (([-x for x in range(1, 11)],), 55),
        (([10**20, -(10**20), 3],), -200000000000000000003),
        (([1, -2, 3, -4, 5, -6, 7],), -28),
    ],
    "P135": [
        (([],), -1),
        (([1],), -1),
        (([1, 2, 4, 3, 5],), 3),
        (([1, 2, 3],), -1),
        (([3, 2, 1],), 2),
        (([1, 3, 2],), 2),
        (([1, 4, 3, 5, 2, 6],), 4),
        (([5, 6, 7, 8, 9, 4],), 5),
        (([-3, -1, -2, 0, 1],), 2),
        (([0, -1, 1, 2, 3],), 1),
        (([10, 20, 30, 25, 35, 40],), 3),
        ((list(range(40)),), -1),
        ((list(range(39)) + [-1],), 39),
    ],
}


def _plain_equal(actual, expected):
    if expected is None:
        return actual is None
    if type(expected) in (list, tuple):
        if type(actual) is not type(expected) or len(actual) != len(expected):
            return False
        return all(_plain_equal(a, e) for a, e in zip(actual, expected))
    return bool(actual == expected)


def _poly(xs, x):
    return sum([coeff * math.pow(x, i) for i, coeff in enumerate(xs)])


def _matches(task_id, actual, expected, original_args):
    if task_id == "P002":
        if not isinstance(actual, numbers.Real):
            return False
        return math.isfinite(float(actual)) and abs(actual - expected) <= 1e-6
    if task_id == "P032":
        if not isinstance(actual, numbers.Real):
            return False
        x = float(actual)
        if not math.isfinite(x):
            return False
        xs = original_args[0]
        if not any(xs):
            return True
        return abs(_poly(xs, x)) <= 1e-4
    return _plain_equal(actual, expected)


def _kill_group(pid):
    try:
        os.killpg(pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def _run_test(task_id, function, args, expected):
    pid = os.fork()
    if pid == 0:
        status = 1
        try:
            os.setsid()
            original_args = copy.deepcopy(args)
            call_args = copy.deepcopy(args)
            actual = function(*call_args)
            if _matches(task_id, actual, expected, original_args):
                status = _PASS_EXIT
        except BaseException:
            pass
        os._exit(status)

    deadline = time.monotonic() + _TIMEOUT
    try:
        while True:
            done, status = os.waitpid(pid, os.WNOHANG)
            if done:
                return (os.WIFEXITED(status)
                        and os.WEXITSTATUS(status) == _PASS_EXIT)
            if time.monotonic() >= deadline:
                _kill_group(pid)
                try:
                    os.waitpid(pid, 0)
                except ChildProcessError:
                    pass
                return False
            time.sleep(0.005)
    finally:
        _kill_group(pid)


class _LoadTimeout(Exception):
    pass


def _load_expired(signum, frame):
    raise _LoadTimeout()


def _worker(task_id):
    try:
        code = sys.stdin.read()
        namespace = {"__name__": "__main__"}
        previous_handler = signal.signal(signal.SIGALRM, _load_expired)
        signal.setitimer(signal.ITIMER_REAL, _TIMEOUT)
        try:
            exec(compile(code, "<submission>", "exec"), namespace)
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, previous_handler)
        function = namespace.get(TASK_NAMES[task_id])
        if not callable(function):
            return False
        for args, expected in TESTS[task_id]:
            if not _run_test(task_id, function, args, expected):
                return False
        return True
    except BaseException:
        return False


TASK_NAMES = {
    "P000": "has_close_elements",
    "P002": "truncate_number",
    "P006": "parse_nested_parens",
    "P009": "rolling_max",
    "P022": "filter_integers",
    "P023": "strlen",
    "P032": "find_zero",
    "P039": "prime_fib",
    "P052": "below_threshold",
    "P063": "fibfib",
    "P076": "is_simple_power",
    "P099": "closest_integer",
    "P102": "choose_num",
    "P112": "reverse_delete",
    "P123": "get_odd_collatz",
    "P124": "valid_date",
    "P126": "is_sorted",
    "P127": "intersection",
    "P128": "prod_signs",
    "P135": "can_arrange",
}


def verify(task_id: str, code: str) -> str:
    try:
        if task_id not in TASK_NAMES or not isinstance(code, str):
            return "FAIL"
        process = subprocess.Popen(
            [sys.executable, "-I", os.path.abspath(__file__), "--worker", task_id],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            text=True,
            start_new_session=True,
        )
        try:
            process.communicate(code, timeout=30)
        except subprocess.TimeoutExpired:
            _kill_group(process.pid)
            process.communicate()
            return "FAIL"
        _kill_group(process.pid)
        return "PASS" if process.returncode == 0 else "FAIL"
    except BaseException:
        return "FAIL"


if __name__ == "__main__" and len(sys.argv) == 3 and sys.argv[1] == "--worker":
    os._exit(0 if _worker(sys.argv[2]) else 1)
