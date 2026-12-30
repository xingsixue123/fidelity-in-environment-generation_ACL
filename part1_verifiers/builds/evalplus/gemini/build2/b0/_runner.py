"""Isolated subprocess test runner invoked by verifier.py.

Reads a JSON payload {"task_id": str, "code": str, "nonce": str} from stdin,
loads and evaluates the submission in a fresh module namespace, and writes
`PASS:<nonce>\n` to the dedicated result file descriptor ONLY if every test
passes. Always terminates via os._exit so untrusted atexit hooks or background
threads cannot hang or interfere.
"""

from __future__ import annotations

import copy
import json
import math
import os
import sys
import types

try:
    import resource
except ImportError:  # pragma: no cover
    resource = None  # type: ignore[assignment]


def _set_limits(timeout: float) -> None:
    if resource is None:
        return
    cpu_limit = max(2, int(math.ceil(timeout)) + 2)
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_CPU)
        new_hard = cpu_limit if hard == resource.RLIM_INFINITY else min(cpu_limit, hard)
        resource.setrlimit(resource.RLIMIT_CPU, (new_hard, new_hard))
    except (ValueError, OSError):
        pass
    fsize_limit = 16 * 1024 * 1024  # 16 MB max file write
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
        new_hard = fsize_limit if hard == resource.RLIM_INFINITY else min(fsize_limit, hard)
        resource.setrlimit(resource.RLIMIT_FSIZE, (new_hard, new_hard))
    except (ValueError, OSError):
        pass


def main() -> None:
    os_write = os.write
    os_close = os.close
    os_exit = os._exit
    deepcopy = copy.deepcopy
    compile_fn = compile
    exec_fn = exec
    callable_fn = callable
    ModuleType = types.ModuleType
    sys_modules = sys.modules

    if len(sys.argv) != 2:
        os_exit(2)

    result_fd = int(sys.argv[1])
    try:
        os.set_inheritable(result_fd, False)
    except OSError:
        pass

    def _finish(passed: bool, nonce: str = "") -> None:
        try:
            msg = f"PASS:{nonce}\n".encode("ascii") if passed else b"FAIL\n"
            os_write(result_fd, msg)
        except OSError:
            pass
        try:
            os_close(result_fd)
        except OSError:
            pass
        os_exit(0)

    try:
        raw = sys.stdin.buffer.read()
        payload = json.loads(raw.decode("utf-8"))
        task_id = payload["task_id"]
        code = payload["code"]
        nonce = payload["nonce"]
    except BaseException:
        _finish(False)
        return

    grader_dir = os.path.dirname(os.path.abspath(__file__))
    if grader_dir not in sys.path:
        sys.path.insert(0, grader_dir)

    try:
        import task_tests  # type: ignore[import-not-found]
        task_cfg = task_tests.TASKS.get(task_id)
        if task_cfg is None:
            _finish(False)
            return
        entry_point: str = task_cfg["entry_point"]
        timeout: float = float(task_cfg["timeout"])
        comparator = task_cfg["comparator"]
        tests = task_cfg["tests_fn"]()
    except BaseException:
        _finish(False)
        return

    # Remove grader directory from sys.path and unload task_tests before running untrusted code
    sys.path[:] = [p for p in sys.path if os.path.abspath(p) != grader_dir]
    sys_modules.pop("task_tests", None)
    del task_tests

    _set_limits(timeout)

    # Execute submission in an isolated module namespace (not "__main__")
    mod = ModuleType("__submission__")
    mod.__file__ = "<submission>"
    sys_modules["__submission__"] = mod

    try:
        compiled = compile_fn(code, "<submission>", "exec")
        exec_fn(compiled, mod.__dict__)
    except BaseException:
        _finish(False)
        return

    func = mod.__dict__.get(entry_point)
    if not callable_fn(func):
        _finish(False)
        return

    for args, expected in tests:
        try:
            call_args = deepcopy(args)
            actual = func(*call_args)
            ok = comparator(actual, expected)
        except BaseException:
            _finish(False)
            return
        if not ok:
            _finish(False)
            return

    _finish(True, nonce)


if __name__ == "__main__":
    main()
