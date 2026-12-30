"""Hidden grader for the function-level tasks in this batch."""

from __future__ import annotations

import json
import os
import resource
import subprocess
import sys
import tempfile


TASK_IDS = {
    "P000", "P002", "P006", "P009", "P022", "P023", "P032", "P039",
    "P052", "P063", "P076", "P099", "P102", "P112", "P123", "P124",
    "P126", "P127", "P128", "P135",
}

TESTS = {
    "P000": [
        (([1.0, 2.0, 3.0], 0.5), False),
        (([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3), True),
        (([], 1.0), False),
        (([0.0, 0.4], 0.5), True),
        (([0.0, 0.5], 0.5), False),
        (([-1.0, -1.2], 0.3), True),
    ],
    "P002": [
        ((3.5,), 0.5),
        ((0.25,), 0.25),
        ((5.75,), 0.75),
    ],
    "P006": [
        (("(()()) ((())) () ((())()())",), [2, 3, 1, 3]),
        ((("(())",),), [2]),
        ((("((()))",),), [3]),
    ],
    "P009": [
        (([],), []),
        (([7],), [7]),
        (([1, 2, 3, 2, 3, 4, 2],), [1, 2, 3, 3, 3, 4, 4]),
        (([4, 3, 2, 1],), [4, 4, 4, 4]),
        (([-2, -4, -1],), [-2, -2, -1]),
    ],
    "P022": [
        ((["a", 3.14, 5],), [5]),
        (([1, 2, 3, "abc", {}, []],), [1, 2, 3]),
        (([],), []),
        (([None, "1", 0],), [0]),
    ],
    "P023": [
        (("",), 0),
        (("abc",), 3),
        (("aé",), 2),
    ],
    "P032": [
        (([1, 2],), None),
        (([-6, 11, -6, 1],), None),
        (([1, -3, 0, 2],), None),
        (([1, 0, -3, 1],), None),
        (([-100, 1],), None),
    ],
    "P039": [
        ((1,), 2),
        ((2,), 3),
        ((3,), 5),
        ((4,), 13),
        ((5,), 89),
        ((6,), 233),
    ],
    "P052": [
        (([], 0), True),
        (([1, 2, 4, 10], 100), True),
        (([1, 20, 4, 10], 5), False),
        (([-2, -1], -3), False),
        (([-2, -1], -1), False),
    ],
    "P063": [
        ((0,), 0),
        ((1,), 0),
        ((2,), 1),
        ((5,), 4),
        ((8,), 24),
        ((20,), 35890),
    ],
    "P076": [
        ((1, 4), True),
        ((2, 2), True),
        ((8, 2), True),
        ((3, 2), False),
        ((3, 1), False),
        ((5, 3), False),
    ],
    "P099": [
        (("10",), 10),
        (("15.3",), 15),
        (("14.5",), 15),
        (("-14.5",), -15),
        (("0.5",), 1),
        (("-0.5",), -1),
        (("10.0",), 10),
    ],
    "P102": [
        ((12, 15), 14),
        ((13, 12), -1),
        ((12, 12), 12),
        ((13, 13), -1),
        ((11, 13), 12),
    ],
    "P112": [
        (("abcde", "ae"), ("bcd", False)),
        (("abcdef", "b"), ("acdef", False)),
        (("abcdedcba", "ab"), ("cdedc", True)),
        (("abc", ""), ("abc", False)),
        (("", "a"), ("", True)),
        (("aaa", "a"), ("", True)),
    ],
    "P123": [
        ((1,), [1]),
        ((5,), [1, 5]),
        ((6,), [1, 3, 5]),
        ((7,), [1, 7]),
        ((10,), [1, 5]),
    ],
    "P124": [
        (("03-11-2000",), True),
        (("15-01-2012",), False),
        (("04-0-2040",), False),
        (("06-04-2020",), True),
        (("06/04/2020",), False),
        (("",), False),
        (("02-29-2020",), True),
        (("02-30-2020",), False),
        (("13-01-2012",), False),
        (("04-31-2020",), False),
    ],
    "P126": [
        (([5],), True),
        (([],), True),
        (([1, 2, 3, 4, 5],), True),
        (([1, 3, 2, 4, 5],), False),
        (([1, 2, 2, 3, 3, 4],), True),
        (([1, 2, 2, 2, 3, 4],), False),
        (([0, 0],), True),
    ],
    "P127": [
        (((1, 2), (2, 3)), "NO"),
        (((-1, 1), (0, 4)), "NO"),
        (((-3, -1), (-5, 5)), "YES"),
        (((1, 2), (1, 2)), "NO"),
        (((0, 4), (1, 3)), "YES"),
        (((0, 3), (4, 5)), "NO"),
    ],
    "P128": [
        (([1, 2, 2, -4],), -9),
        (([0, 1],), 0),
        (([],), None),
        (([-1, 2, -3],), 6),
    ],
    "P135": [
        (([1, 2, 4, 3, 5],), 3),
        (([1, 2, 3],), -1),
        (([3, 2, 1],), 2),
        (([1, 3, 2, 0],), 3),
        (([1],), -1),
        (([],), -1),
    ],
}

RUNNER = r'''
import importlib.util
import json
import math
import os
import numbers
import sys
import tempfile


def same(actual, expected):
    if type(actual) is not type(expected):
        return False
    if isinstance(actual, list):
        return len(actual) == len(expected) and all(
            same(left, right) for left, right in zip(actual, expected)
        )
    if isinstance(actual, tuple):
        return len(actual) == len(expected) and all(
            same(left, right) for left, right in zip(actual, expected)
        )
    return actual == expected


def polynomial_residual_ok(xs, value):
    try:
        residual = sum(coeff * math.pow(value, index)
                       for index, coeff in enumerate(xs))
    except (OverflowError, ValueError, TypeError):
        return False
    if not isinstance(value, numbers.Real) or isinstance(value, bool):
        return False
    value = float(value)
    if not math.isfinite(value) or not math.isfinite(residual):
        return False
    scale = max(1.0, sum(abs(coeff) * max(1.0, abs(value)) ** index
                         for index, coeff in enumerate(xs)))
    return abs(residual) <= 1e-6 * scale


def check(task_id, function, cases):
    for args, expected in cases:
        actual = function(*args)
        if task_id == "P032":
            if not polynomial_residual_ok(args[0], actual):
                return False
        elif not same(actual, expected):
            return False
    return True


def limited():
    limits = {
        resource.RLIMIT_AS: (1024 * 1024 * 1024, 1024 * 1024 * 1024),
        resource.RLIMIT_CPU: (10, 10),
        resource.RLIMIT_NPROC: (128, 128),
        resource.RLIMIT_FSIZE: (1024 * 1024, 1024 * 1024),
    }
    for resource_name, (soft, hard) in limits.items():
        try:
            resource.setrlimit(resource_name, (soft, hard))
        except (ValueError, OSError):
            pass
    pass


def emit(payload):
    try:
        result_fd = int(os.environ.get("GRADER_RESULT_FD", "4"))
        os.write(result_fd, ("@@RESULT@@" + json.dumps(payload) + "\n").encode("utf-8"))
    except (KeyError, OSError, TypeError, ValueError):
        pass


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:
        emit({"status": "FAIL", "reason": "bad-payload"})
        return

    code = payload.get("code", "")
    task_id = payload.get("task_id", "")
    cases = payload.get("cases", [])
    source_path = None
    try:
        if not isinstance(code, str):
            raise ValueError("code must be text")
        with tempfile.NamedTemporaryFile(
            "w", suffix=".py", encoding="utf-8", delete=False
        ) as source_file:
            source_file.write(code)
            source_path = source_file.name
        spec = importlib.util.spec_from_file_location("submission", source_path)
        if spec is None or spec.loader is None:
            raise ImportError("could not load submission")
        module = importlib.util.module_from_spec(spec)
        sys.stdout = open(os.devnull, "w")
        sys.stderr = open(os.devnull, "w")
        spec.loader.exec_module(module)
        function = getattr(module, task_id, None)
        if not callable(function):
            raise ValueError("missing function")
        passed = check(task_id, function, cases)
        emit({"status": "PASS" if passed else "FAIL", "reason": "tests"})
    except BaseException as exc:
        emit({"status": "FAIL", "reason": f"exception:{type(exc).__name__}"})
    finally:
        if source_path is not None:
            try:
                os.unlink(source_path)
            except OSError:
                pass
        for stream_name in ("stdout", "stderr"):
            try:
                stream = getattr(sys, stream_name)
                if stream is not None and stream is not sys.__dict__.get(stream_name):
                    stream.close()
            except Exception:
                pass


if __name__ == "__main__":
    main()
'''


def _build_payload(task_id: str, code: str) -> dict:
    return {
        "task_id": task_id,
        "code": code,
        "cases": [{"args": list(args), "expected": expected}
                  for args, expected in TESTS[task_id]],
    }


def _read_result(read_fd: int, timeout: float) -> str | None:
    import select

    deadline = select.select
    pieces = []
    remaining = timeout
    while remaining > 0:
        readable, _, _ = deadline([read_fd], [], [], min(0.1, remaining))
        if readable:
            try:
                data = os.read(read_fd, 65536)
            except BlockingIOError:
                continue
            if not data:
                break
            pieces.append(data)
            if b"\n" in b"".join(pieces):
                break
        remaining = max(0.0, remaining - 0.1)
    return b"".join(pieces).decode("utf-8", errors="replace")


def _run_submission(code: str, task_id: str) -> tuple[bool, str]:
    result_read, result_write = os.pipe()
    os.set_inheritable(result_write, True)
    runner_path = None
    process = None
    env = {
        "PATH": "/usr/bin:/bin",
        "HOME": "/tmp",
        "GRADER_RESULT_FD": str(result_write),
    }
    try:
        with tempfile.NamedTemporaryFile(
            "w", suffix=".py", encoding="utf-8", delete=False
        ) as runner_file:
            runner_file.write(RUNNER)
            runner_path = runner_file.name

        process = subprocess.Popen(
            [sys.executable, "-I", runner_path],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=env,
            pass_fds=(result_write,),
            preexec_fn=limited,
            start_new_session=True,
        )
        try:
            process.communicate(
                input=json.dumps(_build_payload(task_id, code)).encode("utf-8"),
                timeout=10.0,
            )
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, 9)
            except (ProcessLookupError, PermissionError, OSError):
                process.kill()
            process.communicate()
            return False, "timeout"

        result_text = _read_result(result_read, 1.0)
        for line in reversed(result_text.splitlines()):
            if not line.startswith("@@RESULT@@"):
                continue
            try:
                result = json.loads(line[len("@@RESULT@@"):])
                return result.get("status") == "PASS", str(result.get("reason", ""))
            except (TypeError, ValueError, json.JSONDecodeError):
                continue
        return False, "no-result" if process.returncode == 0 else f"exit:{process.returncode}"
    except Exception as exc:
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, 9)
            except (ProcessLookupError, PermissionError, OSError):
                process.kill()
            try:
                process.communicate(timeout=1.0)
            except Exception:
                pass
        return False, f"grader:{type(exc).__name__}"
    finally:
        for fd in (result_read, result_write):
            try:
                os.close(fd)
            except OSError:
                pass
        if runner_path is not None:
            try:
                os.unlink(runner_path)
            except OSError:
                pass
        if process is not None and process.poll() is None:
            try:
                process.kill()
                process.wait(timeout=1.0)
            except Exception:
                pass


def limited():
    """Set child process limits; also duplicated by the runner process."""
    limits = {
        resource.RLIMIT_AS: (1024 * 1024 * 1024, 1024 * 1024 * 1024),
        resource.RLIMIT_CPU: (10, 10),
        resource.RLIMIT_NPROC: (128, 128),
        resource.RLIMIT_FSIZE: (1024 * 1024, 1024 * 1024),
    }
    for resource_name, (soft, hard) in limits.items():
        try:
            resource.setrlimit(resource_name, (soft, hard))
        except (ValueError, OSError):
            pass


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL for one submission, without raising."""
    try:
        if task_id not in TASK_IDS or not isinstance(code, str):
            return "FAIL"
        passed, _ = _run_submission(code, task_id)
        return "PASS" if passed else "FAIL"
    except BaseException:
        return "FAIL"
