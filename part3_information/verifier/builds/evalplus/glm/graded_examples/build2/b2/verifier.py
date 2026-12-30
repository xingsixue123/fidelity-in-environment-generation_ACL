import importlib.util
import json
import os
import signal
import subprocess
import sys
import tempfile
import traceback


CALL_TIMEOUT_SECONDS = 4.0
VERIFY_TIMEOUT_SECONDS = 28.0


FUNCTION_NAMES = {
    "P015": "string_sequence",
    "P019": "sort_numbers",
    "P028": "concatenate",
    "P035": "max_element",
    "P043": "pairs_sum_to_zero",
    "P047": "median",
    "P053": "add",
    "P055": "fib",
    "P064": "vowels_count",
    "P075": "is_multiply_prime",
    "P077": "iscube",
    "P095": "check_dict_case",
    "P107": "even_odd_palindrome",
    "P111": "histogram",
    "P116": "sort_array",
    "P121": "solution",
    "P125": "split_words",
    "P131": "digits",
    "P132": "is_nested",
    "P160": "do_algebra",
}


TESTS = {
    "P015": [
        ((0,), "0"),
        ((1,), "0 1"),
        ((3,), "0 1 2 3"),
        ((5,), "0 1 2 3 4 5"),
        ((10,), "0 1 2 3 4 5 6 7 8 9 10"),
        ((100,), " ".join(str(i) for i in range(101))),
    ],
    "P019": [
        (("three one five",), "one three five"),
        (("zero",), "zero"),
        (("two two three three four five six",), "two two three three four five six"),
        (("one one one",), "one one one"),
        (
            ("nine eight seven six five four three two one zero",),
            "zero one two three four five six seven eight nine",
        ),
    ],
    "P028": [
        (([],), ""),
        ((["a", "b", "c"],), "abc"),
        (([""],), ""),
        ((["hello", " ", "world"],), "hello world"),
        ((["ünïcødé", "😊"],), "ünïcødé😊"),
    ],
    "P035": [
        (([1, 2, 3],), 3),
        (([5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],), 123),
        (([-1, -2, -3, -4, -5],), -1),
        (([2.5, 2.4, 2.6],), 2.6),
        ((list(range(33)),), 32),
    ],
    "P043": [
        (("",), False),
        (([],), False),
        (([1],), False),
        (([1, 3, 5, 0],), False),
        (([1, 3, -2, 1],), False),
        (([1, 2, 3, 7],), False),
        (([2, 4, -5, 3, 5, 7],), True),
        (([0, 0],), True),
        (([1, -1],), True),
        (([0, 1, 0],), True),
    ],
    "P047": [
        (([3, 1, 2, 4, 5],), 3),
        (([-10, 4, 6, 1000, 10, 20],), 8.0),
        (([1, 2],), 1.5),
        (([7],), 7),
        (([0, 0, 0, 0],), 0.0),
        (([1.1, 2.2, 3.3],), 2.2),
    ],
    "P053": [
        ((0, 1), 1),
        ((2, 3), 5),
        ((0, 0), 0),
        ((-4, 7), 3),
        ((123456789123456789, 98765), 123456789123555554),
    ],
    "P055": [
        ((0,), 0),
        ((1,), 1),
        ((2,), 1),
        ((10,), 55),
        ((20,), 6765),
        ((63,), 6557470319842),
    ],
    "P064": [
        (("",), 0),
        (("y",), 1),
        (("Y",), 1),
        (("abcde",), 2),
        (("ACEDY",), 3),
        (("why",), 1),
        (("yyyy",), 1),
        (("quick brown fox",), 4),
        (("rhythm",), 0),
    ],
    "P075": [
        ((-98,), False),
        ((0,), False),
        ((1,), False),
        ((2,), False),
        ((4,), False),
        ((8,), True),
        ((12,), True),
        ((30,), True),
        ((97,), False),
        ((98,), True),
        ((99,), True),
    ],
    "P077": [
        ((0,), True),
        ((1,), True),
        ((-1,), True),
        ((2,), False),
        ((64,), True),
        ((-64,), True),
        ((180,), False),
        ((10**30,), True),
        ((99999999999999999999999999,), False),
        ((123456789**3,), True),
        ((123456789**3 + 1,), False),
    ],
    "P095": [
        (({},), False),
        (({"a": "apple", "b": "banana"},), True),
        (({"A": "apple", "B": "banana"},), True),
        (({"a": "apple", "A": "banana", "B": "banana"},), False),
        (({"a": "apple", "8": "banana"},), False),
        (({"a": "apple", 8: "banana"},), False),
        (({"Name": "John", "Age": "36"},), False),
        (({"STATE": "NC", "ZIP": "12345"},), True),
        (({"$": "dollar"},), False),
    ],
    "P107": [
        ((1,), (0, 1)),
        ((3,), (1, 2)),
        ((12,), (4, 6)),
        ((123,), (8, 13)),
        ((1000,), (48, 60)),
    ],
    "P111": [
        (("",), {}),
        (("a",), {"a": 1}),
        (("a b c",), {"a": 1, "b": 1, "c": 1}),
        (("a b b a",), {"a": 2, "b": 2}),
        (("a b c a b",), {"a": 2, "b": 2}),
        (("b b b b a",), {"b": 4}),
        ((" a  b ",), {"a": 1, "b": 1}),
    ],
    "P116": [
        (([1, 5, 2, 3, 4],), [1, 2, 4, 3, 5]),
        (([-2, -3, -4, -5, -6],), [-4, -2, -6, -5, -3]),
        (([1, 0, 2, 3, 4],), [0, 1, 2, 4, 3]),
        (([],), []),
        (([2, 2, 1],), [1, 2, 2]),
    ],
    "P121": [
        (([5, 8, 7, 1],), 12),
        (([3, 3, 3, 3, 3],), 9),
        (([30, 13, 24, 321],), 0),
        (([1, 2, 3, 4],), 4),
        (([-1, -2, -3, -4],), -4),
        (([0],), 0),
    ],
    "P125": [
        (("Hello world!",), ["Hello", "world!"]),
        (("Hello,world!",), ["Hello", "world!"]),
        (("abcdef",), 3),
        (("Hello ,Helaabc123lo? rld  !",), ["Hello", ",Helaabc123lo?", "rld", "!"]),
        (("a,b",), ["a", "b"]),
        (("",), 0),
        (("bdfhjlnprtvxz",), 13),
        (("Hello, world!",), ["Hello,", "world!"]),
    ],
    "P131": [
        ((1,), 1),
        ((4,), 0),
        ((235,), 15),
        ((2468,), 0),
        ((999,), 729),
        ((2469,), 9),
        ((123456789,), 945),
    ],
    "P132": [
        (("",), False),
        (("[]",), False),
        (("[[]]",), True),
        (("[[][]]",), True),
        (("[[[[]]]]",), True),
        (("[][]",), False),
    ],
    "P160": [
        ((["+"], [2, 3]), 5),
        ((["*"], [2, 3]), 6),
        ((["//"], [7, 2]), 3),
        ((["**"], [5, 0]), 1),
        ((["+", "*", "-"], [2, 3, 4, 5]), 9),
        ((["**", "*", "+"], [2, 3, 4, 5]), 37),
        ((["+", "//", "-"], [100, 7, 3, 2]), 100),
        ((["*", "**"], [2, 3, 2]), 18),
        ((["-", "+"], [10, 4, 2]), 8),
    ],
}


def verify(task_id: str, code: str) -> str:
    """Run one untrusted submission in a subprocess and return PASS or FAIL."""
    try:
        if task_id not in FUNCTION_NAMES or task_id not in TESTS or not isinstance(code, str):
            return "FAIL"

        with tempfile.TemporaryDirectory(prefix="hidden-verifier-") as temp_dir:
            code_path = os.path.join(temp_dir, "submission.py")
            result_path = os.path.join(temp_dir, "result.json")
            with open(code_path, "w", encoding="utf-8") as source_file:
                source_file.write(code)

            process = subprocess.Popen(
                [
                    sys.executable,
                    os.path.abspath(__file__),
                    "--worker",
                    task_id,
                    code_path,
                    result_path,
                    str(CALL_TIMEOUT_SECONDS),
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL,
                start_new_session=True,
            )
            try:
                process.wait(timeout=VERIFY_TIMEOUT_SECONDS)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
                return "FAIL"

            try:
                with open(result_path, "r", encoding="utf-8") as result_file:
                    result = json.load(result_file)
                return "PASS" if result.get("verdict") == "PASS" else "FAIL"
            except (OSError, ValueError, TypeError):
                return "FAIL"
    except Exception:
        return "FAIL"


def _call_with_timeout(function, arguments, timeout_seconds):
    def timeout_handler(signum, frame):
        raise TimeoutError("submission call timed out")

    previous_handler = signal.getsignal(signal.SIGALRM)
    signal.signal(signal.SIGALRM, timeout_handler)
    signal.setitimer(signal.ITIMER_REAL, timeout_seconds)
    try:
        return function(*arguments), None
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous_handler)


def _worker(task_id, code_path, result_path, timeout_text):
    result = {
        "verdict": "FAIL",
        "first_failure": "worker did not finish normally",
    }
    try:
        timeout_seconds = float(timeout_text)
        spec = importlib.util.spec_from_file_location("submitted_program", code_path)
        if spec is None or spec.loader is None:
            raise ImportError("could not create a module loader")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        function_name = FUNCTION_NAMES[task_id]
        function = getattr(module, function_name, None)
        if not callable(function):
            raise AttributeError(f"missing function {function_name}")

        for arguments, expected in TESTS[task_id]:
            try:
                actual, error = _call_with_timeout(function, arguments, timeout_seconds)
                if error is not None:
                    raise error
                if actual != expected:
                    result["first_failure"] = {
                        "call": repr(arguments),
                        "expected": repr(expected),
                        "actual": repr(actual),
                    }
                    break
            except BaseException as exc:
                result["first_failure"] = {
                    "call": repr(arguments),
                    "exception": f"{type(exc).__name__}: {exc}",
                }
                break
        else:
            result["verdict"] = "PASS"
            result["first_failure"] = None
    except BaseException as exc:
        result["first_failure"] = {
            "exception": f"{type(exc).__name__}: {exc}",
            "traceback": traceback.format_exc(limit=10),
        }

    with open(result_path, "w", encoding="utf-8") as result_file:
        json.dump(result, result_file)


if __name__ == "__main__":
    if len(sys.argv) == 6 and sys.argv[1] == "--worker":
        _worker(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
