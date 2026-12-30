import json
import os
import signal
import subprocess
import sys
import tempfile


def _pack(value):
    if isinstance(value, tuple):
        return {"__tuple__": [_pack(item) for item in value]}
    if isinstance(value, list):
        return [_pack(item) for item in value]
    return value


def _cases():
    planets = (
        "Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune"
    )
    planet_cases = []
    for first in planets:
        for second in planets:
            lo = min(planets.index(first), planets.index(second))
            hi = max(planets.index(first), planets.index(second))
            planet_cases.append([[first, second], list(planets[lo + 1:hi])])

    return {
        "P001": [
            [[""], []],
            [["()"], ["()"]],
            [["(())"], ["(())"]],
            [["()()"], ["()", "()"]],
            [["( ) (( )) (( )( ))"], ["()", "(())", "(()())"]],
            [["((())) (()()) ()"], ["((()))", "(()())", "()"]],
            [["( ( ) ) ( ) ( ( ) ( ) )"], ["(())", "()", "(()())"]],
            [["() (()) ((())) (((())))"], ["()", "(())", "((()))", "(((())))"]],
            [["( () () ) ( (()) )"], ["(()())", "((()))"]],
            [["  (  )   ( ( ) )  "], ["()", "(())"]],
            [["(()())(())()(((())))"], ["(()())", "(())", "()", "(((())))"]],
            [["(" * 60 + ")" * 60 + " " + "()" * 12],
             ["(" * 60 + ")" * 60] + ["()"] * 12],
        ],
        "P003": [
            [[[]], False],
            [[[0]], False],
            [[[1, 2, 3]], False],
            [[[1, 2, -4, 5]], True],
            [[[-1]], True],
            [[[0, 0, 0]], False],
            [[[5, -5]], False],
            [[[5, -5, -1]], True],
            [[[10, -3, -2, -5, 100]], False],
            [[[10, -3, -2, -6, 100]], True],
            [[[10**30, -(10**30), -1]], True],
            [[[1, -2, 3, -4, 5, -6, 7]], True],
            [[[2, -1, -1, -1, -1, 4, -1]], True],
            [[[3] * 100 + [-300]], False],
        ],
        "P021": [
            [[[1.0, 2.0, 3.0, 4.0, 5.0]], [0.0, 0.25, 0.5, 0.75, 1.0]],
            [[[2, 4]], [0.0, 1.0]],
            [[[5, 1, 3]], [1.0, 0.0, 0.5]],
            [[[-5, 0, 5]], [0.0, 0.5, 1.0]],
            [[[2.5, 2.5, 2.5]], [0.0, 0.0, 0.0]],
            [[[-10, -20, -15]], [1.0, 0.0, 0.5]],
            [[[3, 7, 5, 11]], [0.0, 0.5, 0.25, 1.0]],
            [[[0.1, 0.2, 0.3]], [0.0, 0.5, 1.0]],
            [[[1e12, 1e12 + 1, 1e12 + 2]], [0.0, 0.5, 1.0]],
            [[[-1e-9, 0.0, 1e-9]], [0.0, 0.5, 1.0]],
            [[[10, 0, 20, 5, 20]], [0.5, 0.0, 1.0, 0.25, 1.0]],
            [[[-3, -3, 9, 0]], [0.0, 0.0, 1.0, 0.25]],
        ],
        "P044": [
            [[0, 2], "0"], [[0, 9], "0"], [[1, 2], "1"],
            [[8, 3], "22"], [[8, 2], "1000"], [[7, 2], "111"],
            [[7, 8], "7"], [[8, 8], "10"], [[9, 8], "11"],
            [[10, 3], "101"], [[31, 2], "11111"],
            [[100, 2], "1100100"], [[100, 3], "10201"],
            [[100, 7], "202"], [[100, 9], "121"],
            [[255, 2], "11111111"], [[255, 8], "377"],
            [[999, 9], "1330"], [[1000000, 2], "11110100001001000000"],
            [[1000000, 9], "1783661"],
        ],
        "P045": [
            [[5, 3], 7.5], [[4, 2], 4.0], [[0, 10], 0.0],
            [[10, 0], 0.0], [[2.5, 4], 5.0], [[1.5, 2.5], 1.875],
            [[7, 9], 31.5], [[0.1, 0.2], 0.01],
            [[1000000, 3], 1500000.0], [[3, 5], 7.5],
        ],
        "P049": [
        ] + [[[n, p], pow(2, n, p)] for n, p in [
            (0, 101), (0, 1), (1, 2), (1, 5), (2, 5), (3, 5),
            (3, 11), (100, 101), (1101, 101), (10, 1000), (20, 97),
            (50, 64), (63, 127), (127, 257), (1000, 1000000007),
            (10000, 1000000007), (100000, 1000000007), (12345, 99991),
        ]],
        "P051": [
            [[""], ""], [["abcdef"], "bcdf"], [["aaaaa"], ""],
            [["aaBAA"], "B"], [["zbcd"], "zbcd"],
            [["abcdef\nghijklm"], "bcdf\nghjklm"],
            [["AEIOUaeiou"], ""], [["Hello, World!"], "Hll, Wrld!"],
            [["Rhythm MYTH"], "Rhythm MYTH"],
            [["  Keep\ttabs\nand spaces  "], "  Kp\ttbs\nnd spcs  "],
            [["12345 !@#$%"], "12345 !@#$%"],
            [["Ünicödé"], "Üncödé"],
            [["The quick brown fox jumps over the lazy dog"],
             "Th qck brwn fx jmps vr th lzy dg"],
        ],
        "P068": [
            [[[]], []], [[[1, 3, 5]], []], [[[4, 2, 3]], [2, 1]],
            [[[1, 2, 3]], [2, 1]], [[[5, 0, 3, 0, 4, 2]], [0, 1]],
            [[[0]], [0, 0]], [[[2, 0, 2]], [0, 1]],
            [[[8, 6, 4, 2]], [2, 3]], [[[2, 4, 2, 0, 0]], [0, 3]],
            [[[11, 13, 17, 19, 20]], [20, 4]],
            [[[10**12, 4, 10**12 + 2]], [4, 1]],
            [[[3, 5, 7, 9, 11, 12, 10]], [10, 6]],
            [[list(range(9999, -1, -1))], [0, 9999]],
            [[[1] * 9999 + [2]], [2, 9999]],
        ],
        "P079": [
            [[0], "db0db"], [[1], "db1db"], [[2], "db10db"],
            [[3], "db11db"], [[15], "db1111db"], [[32], "db100000db"],
            [[31], "db11111db"], [[33], "db100001db"],
            [[255], "db11111111db"], [[256], "db100000000db"],
            [[1023], "db1111111111db"], [[1024], "db10000000000db"],
            [[123456789], "db111010110111100110100010101db"],
            [[2 ** 100], "db1" + "0" * 100 + "db"],
            [[2 ** 100 - 1], "db" + "1" * 100 + "db"],
        ],
        "P087": [
            [[[[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1],
             [(0, 0), (1, 4), (1, 0), (2, 5), (2, 0)]],
            [[[], 1], []], [[[[], [1], [1, 2, 3]], 3], [(2, 2)]],
            [[[[], [], []], 0], []],
            [[[[1, 1, 1]], 1], [(0, 2), (0, 1), (0, 0)]],
            [[[[0, -1, 0], [-1], [0, -1, 0]], -1],
             [(0, 1), (1, 0), (2, 1)]],
            [[[[5], [4, 5], [3, 5, 5], [2]], 5],
             [(0, 0), (1, 1), (2, 2), (2, 1)]],
            [[[[1, 2], [3, 4]], 9], []],
            [[[[7, 8, 7], [], [7], [9, 7, 8, 7]], 7],
             [(0, 2), (0, 0), (2, 0), (3, 3), (3, 1)]],
        ],
        "P091": [
            [["Hello world"], 0],
            [["The sky is blue. The sun is shining. I love this weather"], 1],
            [["I am bored."], 1], [["I am bored"], 1],
            [["I am bored! Are you? I am."], 2],
            [["I think so. You do not. I agree!"], 2],
            [["I'm bored. Island life is nice. Igloo is cold."], 0],
            [["i am lowercase. I AM UPPERCASE."], 1],
            [["  I lead.   You follow.  I finish.  "], 2],
            [["Hello.\nI start after a newline.\tI do too!"], 2],
            [["Wait... I count! Really?! I count again?"], 2],
            [["This is not it.  I'll go.  I've gone.  I'd stay."], 0],
            [["One. Two? Three! Four"], 0],
        ],
        "P097": [
            [[148, 412], 16], [[19, 28], 72], [[2020, 1851], 0],
            [[14, -15], 20], [[0, 0], 0], [[0, -9], 0],
            [[-1, -1], 1], [[-12, -34], 8], [[-101, 99], 9],
            [[123456789, 987654321], 9],
            [[10**100 + 7, -(10**80 + 3)], 21],
            [[-7, 6], 42], [[111, 110], 0],
        ],
        "P108": [
            [[[]], 0], [[[-1, 11, -11]], 1], [[[1, 1, 2]], 3],
            [[[0, -1, -10, -11, 10, 11]], 2],
            [[[-12, -21, -100, -101, -109]], 2],
            [[[-909, -919, -900, -901]], 1],
            [[[100, 101, 110, 1000, -1000]], 4],
            [[[-123, 123, -321, 321]], 3],
            [[[-9, -99, -999, 9, 99, 999]], 4],
            [[[10**50, -(10**50), 10**50 + 1]], 2],
            [[list(range(-20, 21))], 28],
        ],
        "P117": [
            [["Mary had a little lamb", 4], ["little"]],
            [["Mary had a little lamb", 3], ["Mary", "lamb"]],
            [["simple white space", 2], []],
            [["Hello world", 4], ["world"]],
            [["Uncle sam", 3], ["Uncle"]],
            [["", 0], []], [["   ", 0], []],
            [["a e i o u", 0], ["a", "e", "i", "o", "u"]],
            [["AEIOU y Y rhythm", 0], ["AEIOU"]],
            [["AEIOU y Y rhythm", 1], ["y", "Y"]],
            [["bcd fgh jkl", 3], ["bcd", "fgh", "jkl"]],
            [["One  two   three four", 2], ["two", "four"]],
            [["Strengths and queues", 6], []],
        ],
        "P122": [
            [[[111, 21, 3, 4000, 5, 6, 7, 8, 9], 4], 24],
            [[[1, 2, 3], 1], 1], [[[100, 2, 3], 1], 0],
            [[[99, 100, -99, -100, 0], 5], 0],
            [[[-1, -2, -3, -4], 4], -10],
            [[[10, 20, 30, 40], 2], 30],
            [[[10, 20, 30, 40], 4], 100],
            [[[111, 222, 333], 3], 0],
            [[[-111, 11, -99, 100, 99, 1], 6], 12],
            [[[5, 500, 50, 5000, -5, -50], 3], 55],
            [[[98, -98, 100, -100, 101, -101], 2], 0],
            [[[1] * 100, 100], 100],
        ],
        "P129": [
            [[[[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3], [1, 2, 1]],
            [[[[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1], [1]],
            [[[[5, 9, 3], [4, 1, 6], [7, 8, 2]], 2], [1, 4]],
            [[[[5, 9, 3], [4, 1, 6], [7, 8, 2]], 4], [1, 4, 1, 4]],
            [[[[1, 2], [3, 4]], 6], [1, 2, 1, 2, 1, 2]],
            [[[[4, 3], [2, 1]], 5], [1, 2, 1, 2, 1]],
            [[[[2, 1, 4], [3, 6, 5], [7, 8, 9]], 5], [1, 2, 1, 2, 1]],
            [[[[9, 8, 7], [6, 1, 2], [5, 4, 3]], 7], [1, 2, 1, 2, 1, 2, 1]],
            [[[[16, 15, 14, 13], [12, 1, 2, 11], [10, 3, 4, 9], [8, 7, 6, 5]], 8],
             [1, 2, 1, 2, 1, 2, 1, 2]],
            [[[[1, 16, 15, 14], [2, 13, 12, 11], [3, 10, 9, 8], [4, 5, 6, 7]], 6],
             [1, 2, 1, 2, 1, 2]],
            [[[[6, 5, 4], [7, 2, 1], [8, 9, 3]], 9],
             [1, 2, 1, 2, 1, 2, 1, 2, 1]],
            [[[[25, 24, 23, 22, 21], [20, 7, 6, 5, 4], [19, 8, 1, 2, 3],
               [18, 9, 10, 11, 12], [17, 16, 15, 14, 13]], 10],
             [1, 2, 1, 2, 1, 2, 1, 2, 1, 2]],
            [[[list(range(row * 10 + 1, row * 10 + 11)) for row in range(10)], 60],
             [1, 2] * 30],
        ],
        "P140": [
            [[""], ""], [["Example"], "Example"], [["Example 1"], "Example_1"],
            [[" Example 2"], "_Example_2"], [[" Example   3"], "_Example-3"],
            [["a  b"], "a__b"], [["a   b"], "a-b"], [["a    b"], "a-b"],
            [[" "], "_"], [["  "], "__"], [["   "], "-"],
            [["a b  c   d    e"], "a_b__c-d-e"],
            [["a\tb\nc"], "a\tb\nc"], [["a\u00a0b"], "a\u00a0b"],
            [["  leading and trailing  "], "__leading_and_trailing__"],
        ],
        "P142": [
            [[[]], 0], [[[1, 2, 3]], 6], [[[-1, -5, 2, -1, -5]], -126],
            [[[0, 0, 0, 0, 0]], 0], [[[1]], 1], [[[2, 3, 4, 5, 6]], 252],
            [[[1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1]], 13],
            [[[-2, -3, -4, -5, -6]], -194],
            [[[2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14]], 1674],
            [[[10, -10, 10, -10, 10, -10, 10]], 1290],
            [[list(range(20))], 5590],
        ],
        "P148": planet_cases + [
            [["Mercury", "Pluto"], []], [["Pluto", "Earth"], []],
            [["mercury", "Venus"], []], [["Earth", "earth"], []],
            [["", "Mars"], []], [["Mars", ""], []],
        ],
        "P150": [
            [[7, 34, 12], 34], [[15, 8, 5], 5],
            [[-7, "prime", "not"], "not"], [[0, "prime", "not"], "not"],
            [[1, "prime", "not"], "not"], [[2, "prime", "not"], "prime"],
            [[3, 1, 0], 1], [[4, 1, 0], 0], [[5, 1, 0], 1],
            [[9, 1, 0], 0], [[11, 1, 0], 1], [[21, 1, 0], 0],
            [[25, 1, 0], 0], [[49, 1, 0], 0], [[91, 1, 0], 0],
            [[97, 1, 0], 1], [[561, 1, 0], 0],
            [[1024, 1, 0], 0], [[7919, 1, 0], 1],
            [[7920, 1, 0], 0], [[99991, 1, 0], 1],
            [[99992, 1, 0], 0], [[104729, "yes", "no"], "yes"],
            [[104728, "yes", "no"], "no"], [[2, [1], [2]], [1]],
            [[1, [1], [2]], [2]], [[13, None, 0], None],
        ],
    }


_WORKER = r'''
import json
import math
import os
import resource
import signal
import sys


def unpack(value):
    if isinstance(value, dict) and set(value) == {"__tuple__"}:
        return tuple(unpack(item) for item in value["__tuple__"])
    if isinstance(value, list):
        return [unpack(item) for item in value]
    return value


def equal(actual, expected):
    if isinstance(expected, bool) or isinstance(actual, bool):
        return type(actual) is type(expected) and actual == expected
    if isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
        if isinstance(expected, float) or isinstance(actual, float):
            return math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-12)
        return actual == expected
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, (list, tuple)):
        return len(actual) == len(expected) and all(
            equal(a, e) for a, e in zip(actual, expected)
        )
    return actual == expected


def expired(signum, frame):
    raise TimeoutError()


try:
    resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
    resource.setrlimit(resource.RLIMIT_AS, (1024 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024, 1024 * 1024))
    signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, 5.5)
    payload = json.load(sys.stdin)
    payload["cases"] = unpack(payload["cases"])
    namespace = {"__name__": "__submission__"}
    exec(compile(payload["code"], "<submission>", "exec"), namespace)
    function = namespace.get(payload["function"])
    if not callable(function):
        raise TypeError()
    for args, expected in payload["cases"]:
        actual = function(*args)
        if not equal(actual, expected):
            raise AssertionError()
    signal.setitimer(signal.ITIMER_REAL, 0)
    os.write(int(sys.argv[1]), b"PASS")
    os._exit(0)
except BaseException:
    os._exit(1)
'''


_FUNCTIONS = {
    "P001": "separate_paren_groups", "P003": "below_zero",
    "P021": "rescale_to_unit", "P044": "change_base",
    "P045": "triangle_area", "P049": "modp", "P051": "remove_vowels",
    "P068": "pluck", "P079": "decimal_to_binary", "P087": "get_row",
    "P091": "is_bored", "P097": "multiply", "P108": "count_nums",
    "P117": "select_words", "P122": "add_elements", "P129": "minPath",
    "P140": "fix_spaces", "P142": "sum_squares", "P148": "bf",
    "P150": "x_or_y",
}


def verify(task_id: str, code: str) -> str:
    try:
        if task_id not in _FUNCTIONS or not isinstance(code, str) or len(code) > 2_000_000:
            return "FAIL"
        cases = _cases()[task_id]
        for index, (args, expected) in enumerate(cases):
            if task_id == "P148":
                cases[index][1] = tuple(expected)
        payload = json.dumps({
            "function": _FUNCTIONS[task_id], "code": code, "cases": _pack(cases),
        }, ensure_ascii=True).encode("utf-8")
        with tempfile.TemporaryFile() as result_file:
            process = subprocess.Popen(
                [sys.executable, "-I", "-B", "-c", _WORKER, str(result_file.fileno())],
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                pass_fds=(result_file.fileno(),), start_new_session=True,
            )
            try:
                process.communicate(payload, timeout=7.0)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except BaseException:
                    process.kill()
                process.communicate()
                return "FAIL"
            finally:
                if process.poll() is None:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except BaseException:
                        process.kill()
                    process.communicate()
            result_file.seek(0)
            passed = result_file.read() == b"PASS"
            return "PASS" if process.returncode == 0 and passed else "FAIL"
    except BaseException:
        return "FAIL"
