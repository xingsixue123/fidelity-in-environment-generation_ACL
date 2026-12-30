from __future__ import annotations

import importlib.util
import json
import os
import resource
import shutil
import subprocess
import sys
import tempfile
import traceback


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


RUNNER = r'''
import importlib.util
import json
import os
import sys


def main() -> int:
    submission_path, tests_path, result_path = sys.argv[1:4]
    with open(tests_path, encoding="utf-8") as handle:
        tests = json.load(handle)

    try:
        with open(os.devnull, "w") as devnull:
            old_stdout = sys.stdout
            old_stderr = sys.stderr
            sys.stdout = devnull
            sys.stderr = devnull
            try:
                spec = importlib.util.spec_from_file_location("submission", submission_path)
                if spec is None or spec.loader is None:
                    raise ImportError("could not load submission")
                module = importlib.util.module_from_spec(spec)
                sys.modules["submission"] = module
                spec.loader.exec_module(module)
            finally:
                sys.stdout = old_stdout
                sys.stderr = old_stderr

        function = getattr(module, sys.argv[4] if len(sys.argv) > 4 else None)
    except BaseException:
        with open(result_path, "w", encoding="utf-8") as handle:
            json.dump({"status": "error", "passed": False, "total": len(tests)}, handle)
        return 0

    failures = []
    for index, test in enumerate(tests):
        args = test["args"]
        expected = test["expected"]
        if test.get("expected_type") == "tuple":
            expected = tuple(expected)
        try:
            actual = function(*args)
            if not _matches(actual, expected):
                failures.append({"index": index, "actual": repr(actual)})
        except BaseException as exc:
            failures.append({"index": index, "error": type(exc).__name__})

    result = {
        "status": "ok",
        "passed": not failures,
        "total": len(tests),
        "failures": failures[:5],
    }
    with open(result_path, "w", encoding="utf-8") as handle:
        json.dump(result, handle)
    return 0


def _matches(actual, expected) -> bool:
    if isinstance(expected, bool):
        return type(actual) is bool and actual == expected
    if isinstance(expected, (int, float)):
        return (not isinstance(actual, bool) and isinstance(actual, (int, float))
                and actual == expected)
    if isinstance(expected, str):
        return type(actual) is str and actual == expected
    if isinstance(expected, list):
        return type(actual) is list and actual == expected
    if isinstance(expected, tuple):
        return type(actual) is tuple and actual == expected
    if isinstance(expected, dict):
        return type(actual) is dict and actual == expected
    return actual == expected


if __name__ == "__main__":
    raise SystemExit(main())
'''


def _child_limits() -> None:
    try:
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024, 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_CPU, (9, 9))
        resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
    except (OSError, ValueError):
        pass


def _verify(task_id: str, code: str) -> str:
    if not isinstance(task_id, str) or not isinstance(code, str):
        return "FAIL"

    module_dir = os.path.dirname(os.path.abspath(__file__))
    spec = importlib.util.spec_from_file_location(
        "verifier_tests", os.path.join(module_dir, "tests.py")
    )
    if spec is None or spec.loader is None:
        return "FAIL"
    tests_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tests_module)
    cases = getattr(tests_module, "TEST_CASES", None)
    if not isinstance(cases, dict):
        return "FAIL"

    tests = cases.get(task_id)
    if not isinstance(tests, list) or not tests:
        return "FAIL"

    seen = set()
    normalized_tests = []
    for test in tests:
        if not isinstance(test, tuple) or len(test) != 2 or not isinstance(test[0], tuple):
            return "FAIL"
        key = repr(test)
        if key in seen:
            return "FAIL"
        seen.add(key)
        expected = test[1]
        normalized_test = {"args": list(test[0]), "expected": expected}
        if isinstance(expected, tuple):
            normalized_test["expected"] = list(expected)
            normalized_test["expected_type"] = "tuple"
        normalized_tests.append(normalized_test)

    runner_name = FUNCTION_NAMES.get(task_id)
    if not isinstance(runner_name, str):
        return "FAIL"
    temporary_directory = tempfile.mkdtemp(prefix="verifier_")
    try:
        runner_path = os.path.join(temporary_directory, "runner.py")
        submission_path = os.path.join(temporary_directory, "submission.py")
        tests_path = os.path.join(temporary_directory, "tests.json")
        result_path = os.path.join(temporary_directory, "result.json")

        with open(runner_path, "w", encoding="utf-8") as handle:
            handle.write(RUNNER)
        with open(submission_path, "w", encoding="utf-8") as handle:
            handle.write(code)
        with open(tests_path, "w", encoding="utf-8") as handle:
            json.dump(normalized_tests, handle)

        completed = subprocess.run(
            [
                sys.executable,
                runner_path,
                submission_path,
                tests_path,
                result_path,
                runner_name,
            ],
            cwd=temporary_directory,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=10.0,
            preexec_fn=_child_limits,
            check=False,
        )
        if completed.returncode != 0:
            return "FAIL"

        try:
            with open(result_path, encoding="utf-8") as handle:
                result = json.load(handle)
        except (OSError, ValueError, UnicodeError):
            return "FAIL"

        if (isinstance(result, dict) and result.get("status") == "ok"
                and result.get("passed") is True):
            return "PASS"
        return "FAIL"
    except (OSError, subprocess.SubprocessError, ValueError, TypeError):
        return "FAIL"
    finally:
        shutil.rmtree(temporary_directory, ignore_errors=True)


def verify(task_id: str, code: str) -> str:
    try:
        return _verify(task_id, code)
    except BaseException:
        try:
            traceback.print_exc(file=sys.stderr)
        except BaseException:
            pass
        return "FAIL"
