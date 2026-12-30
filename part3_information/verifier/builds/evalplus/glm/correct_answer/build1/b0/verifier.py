import base64
import json
import math
import os
import signal
import subprocess
import sys


_TIMEOUT_SECONDS = 10.0


_RUNNER = r'''
import base64
import json
import math
import os
import sys


def same(actual, expected):
    if type(actual) is not type(expected):
        return False
    if isinstance(actual, float) and isinstance(expected, float):
        return math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-9)
    if isinstance(actual, list):
        return len(actual) == len(expected) and all(
            same(left, right) for left, right in zip(actual, expected)
        )
    if isinstance(actual, tuple):
        return len(actual) == len(expected) and all(
            same(left, right) for left, right in zip(actual, expected)
        )
    return actual == expected


def main():
    task_id = sys.argv[1]
    encoded_code, encoded_cases = sys.stdin.buffer.read().split(b"\n", 1)
    source = base64.b64decode(encoded_code).decode("utf-8")
    cases = json.loads(encoded_cases.decode("utf-8"))
    function_name = sys.argv[2]
    namespace = {}
    sys.stdout.flush()
    saved_stdout = os.dup(1)
    devnull_fd = os.open(os.devnull, os.O_WRONLY)
    os.dup2(devnull_fd, 1)
    null_stdout = open(os.devnull, "w")
    original_stdout = sys.stdout
    sys.stdout = null_stdout
    result = "FAIL"
    if task_id == "P148":
        cases = [
            {**case, "output": tuple(case["output"])} for case in cases
        ]
    elif task_id == "P087":
        cases = [
            {**case, "output": [tuple(coordinate) for coordinate in case["output"]]}
            for case in cases
        ]
    try:
        exec(compile(source, "<submission>", "exec"), namespace)
        function = namespace.get(function_name)
        if not callable(function):
            raise ValueError("missing function")
        results = []
        for case in cases:
            actual = function(*case["input"])
            results.append(same(actual, case["output"]))
        result = "PASS" if all(results) else "FAIL"
    except BaseException:
        result = "FAIL"
    finally:
        sys.stdout = original_stdout
        null_stdout.close()
        os.dup2(saved_stdout, 1)
        os.close(saved_stdout)
        os.close(devnull_fd)
    print(result)


main()
'''


def _load_cases():
    path = os.path.join(os.path.dirname(__file__), "tests.json")
    with open(path, "r", encoding="utf-8") as file_handle:
        return json.load(file_handle)


_CASES = _load_cases()


_FUNCTION_NAMES = {
    "P001": "separate_paren_groups",
    "P003": "below_zero",
    "P021": "rescale_to_unit",
    "P044": "change_base",
    "P045": "triangle_area",
    "P049": "modp",
    "P051": "remove_vowels",
    "P068": "pluck",
    "P079": "decimal_to_binary",
    "P087": "get_row",
    "P091": "is_bored",
    "P097": "multiply",
    "P108": "count_nums",
    "P117": "select_words",
    "P122": "add_elements",
    "P129": "minPath",
    "P140": "fix_spaces",
    "P142": "sum_squares",
    "P148": "bf",
    "P150": "x_or_y",
}


def _run_submission(task_id, source):
    cases = _CASES[task_id]
    payload = base64.b64encode(source.encode("utf-8")) + b"\n" + json.dumps(
        cases, separators=(",", ":"), ensure_ascii=True
    ).encode("ascii")
    process = subprocess.Popen(
        [sys.executable, "-I", "-c", _RUNNER, task_id, _FUNCTION_NAMES[task_id]],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
        close_fds=True,
    )
    try:
        stdout, _ = process.communicate(payload, timeout=_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.communicate()
        return "FAIL"
    return "PASS" if stdout.strip() == b"PASS" else "FAIL"


def verify(task_id: str, code: str) -> str:
    try:
        if task_id not in _CASES or not isinstance(code, str):
            return "FAIL"
        return _run_submission(task_id, code)
    except BaseException:
        return "FAIL"
