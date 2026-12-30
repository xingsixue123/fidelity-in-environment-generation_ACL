"""Isolated subprocess runner for untrusted code submissions."""

from __future__ import annotations

import copy
import json
import math
import numbers
import os
import resource
import sys


def _apply_resource_limits() -> None:
    # Disable core dumps.
    try:
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    except (ValueError, OSError, resource.error):
        pass

    # Cap maximum file size created by submission to 16 MiB.
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
        limit = 16 * 1024 * 1024
        if hard == resource.RLIM_INFINITY or limit < hard:
            new_soft = limit if soft == resource.RLIM_INFINITY else min(soft, limit)
            resource.setrlimit(resource.RLIMIT_FSIZE, (new_soft, hard))
    except (ValueError, OSError, resource.error):
        pass

    # Cap virtual address space to 4 GiB (generous enough for numpy/OpenBLAS
    # with single-threaded BLAS, while blocking runaway memory allocations).
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_AS)
        limit = 4 * 1024 * 1024 * 1024
        if hard == resource.RLIM_INFINITY or limit < hard:
            new_soft = limit if soft == resource.RLIM_INFINITY else min(soft, limit)
            resource.setrlimit(resource.RLIMIT_AS, (new_soft, hard))
    except (ValueError, OSError, resource.error):
        pass


def main() -> int:
    # Bind stdlib primitives locally before executing any untrusted code.
    _os_open = os.open
    _os_dup2 = os.dup2
    _os_close = os.close
    _os_write = os.write
    _os_set_inheritable = os.set_inheritable
    _os_devnull = os.devnull
    _os_O_RDONLY = os.O_RDONLY
    _deepcopy = copy.deepcopy
    _isinstance = isinstance
    _callable = callable
    _len = len
    _int = int
    _float = float
    _bool = bool
    _str = str
    _list = list
    _tuple = tuple
    _dict = dict
    _zip = zip
    _isnan = math.isnan
    _isinf = math.isinf
    _isclose = math.isclose
    _Integral = numbers.Integral
    _Real = numbers.Real
    _sys_modules = sys.modules
    _getattr = getattr

    raw = sys.stdin.buffer.read()
    payload = json.loads(raw.decode("utf-8"))
    task_id = payload["task_id"]
    code = payload["code"]
    token = payload["token"]
    result_fd = _int(payload["result_fd"])

    try:
        _os_set_inheritable(result_fd, False)
    except OSError:
        pass

    # Replace stdin with /dev/null so submission calls to input() fail immediately.
    try:
        sys.stdin.close()
    except Exception:
        pass
    try:
        devnull_fd = _os_open(_os_devnull, _os_O_RDONLY)
        _os_dup2(devnull_fd, 0)
        if devnull_fd != 0:
            _os_close(devnull_fd)
        sys.stdin = open(_os_devnull, "r", encoding="utf-8")
    except Exception:
        pass

    # Load only the requested task's test suite, then hide grader internals from sys.path/sys.modules.
    grader_dir = os.path.dirname(os.path.abspath(__file__))
    if grader_dir not in sys.path:
        sys.path.insert(0, grader_dir)
    try:
        import _tests

        func_name, cases = _tests.get_task(task_id)
    except Exception:
        return 1
    finally:
        _sys_modules.pop("_tests", None)
        sys.path[:] = [
            p for p in sys.path if os.path.abspath(p or ".") != grader_dir
        ]
        cwd = os.getcwd()
        if not sys.path or sys.path[0] != cwd:
            sys.path.insert(0, cwd)

    _apply_resource_limits()

    def _is_bool_like(x) -> bool:
        if _isinstance(x, _bool):
            return True
        np_mod = _sys_modules.get("numpy")
        if np_mod is not None:
            np_bool = _getattr(np_mod, "bool_", None)
            if np_bool is not None and _isinstance(x, np_bool):
                return True
        return False

    def _is_int_like(x) -> bool:
        if _is_bool_like(x):
            return False
        return _isinstance(x, _Integral)

    def _is_real_like(x) -> bool:
        if _is_bool_like(x):
            return False
        if not _isinstance(x, _Real):
            return False
        if _isinstance(x, _Integral):
            return True
        try:
            fx = _float(x)
        except Exception:
            return False
        return not (_isnan(fx) or _isinf(fx))

    def _check(res, expected, kind: str) -> bool:
        try:
            if kind == "str":
                return _isinstance(res, _str) and _bool(res == expected)
            if kind == "bool":
                return _is_bool_like(res) and (_bool(res) is expected)
            if kind == "int":
                return _is_int_like(res) and (_int(res) == expected)
            if kind == "real_exact":
                return _is_real_like(res) and _bool(res == expected)
            if kind == "real_close":
                return _is_real_like(res) and _isclose(
                    _float(res), _float(expected), rel_tol=1e-9, abs_tol=1e-9
                )
            if kind == "tuple2_int":
                return (
                    _isinstance(res, _tuple)
                    and _len(res) == 2
                    and _is_int_like(res[0])
                    and _is_int_like(res[1])
                    and (_int(res[0]), _int(res[1])) == expected
                )
            if kind == "dict_str_int":
                if not _isinstance(res, _dict) or _len(res) != _len(expected):
                    return False
                for k, v in res.items():
                    if not _isinstance(k, _str):
                        return False
                    if k not in expected:
                        return False
                    if not _is_int_like(v) or _int(v) != expected[k]:
                        return False
                return True
            if kind == "list_int":
                if not _isinstance(res, _list) or _len(res) != _len(expected):
                    return False
                for a, b in _zip(res, expected):
                    if not _is_int_like(a) or _int(a) != b:
                        return False
                return True
            if kind == "list_str":
                if not _isinstance(res, _list) or _len(res) != _len(expected):
                    return False
                for a, b in _zip(res, expected):
                    if not _isinstance(a, _str) or not _bool(a == b):
                        return False
                return True
            return False
        except BaseException:
            return False

    def _clone_args(args):
        out = []
        for a in args:
            if _isinstance(a, (_int, _str, _float, _bool)):
                out.append(a)
            else:
                out.append(_deepcopy(a))
        return _tuple(out)

    # Compile and execute untrusted submission in a clean namespace.
    try:
        compiled = compile(code, "<submission>", "exec")
    except BaseException:
        return 1

    ns = {"__name__": "__submission__"}
    try:
        exec(compiled, ns)
    except BaseException:
        return 1

    fn = ns.get(func_name)
    if not _callable(fn):
        return 1

    for args, expected, kind in cases:
        call_args = _clone_args(args)
        try:
            res = fn(*call_args)
        except BaseException:
            return 1
        if not _check(res, expected, kind):
            return 1

    # All tests passed; emit the authenticated pass token on the dedicated pipe.
    msg = f"PASS:{token}\n".encode("ascii")
    try:
        written = 0
        while written < _len(msg):
            n = _os_write(result_fd, msg[written:])
            if n <= 0:
                return 1
            written += n
        _os_close(result_fd)
    except OSError:
        return 1
    return 0


if __name__ == "__main__":
    os._exit(main())
