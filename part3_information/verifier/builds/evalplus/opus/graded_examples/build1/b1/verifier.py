"""Hidden grader for the function-level tasks of batch_1.

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

The submission is executed in a separate child process (``_runner.py`` run with
``sys.executable``); this process only reads the child's progress messages from a private
pipe, enforces the time limits and kills the child (whole process group) when needed.
Test data lives in ``tests.json`` next to this file (produced by ``build_tests.py``).
See DECISIONS.md for the per-task choices.
"""
import json
import os
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_RUNNER = os.path.join(_HERE, "_runner.py")
_TESTS_PATH = os.path.join(_HERE, "tests.json")

CALL_CPU_LIMIT = 4.0      # CPU seconds allowed per test call (reference grader: 4.0 s per call)
CALL_WALL_LIMIT = 12.0    # wall-clock backstop per call (sleeping / blocked submissions, loaded host)
LOAD_CPU_LIMIT = 8.0      # CPU seconds allowed to execute the module-level code of the submission
LOAD_WALL_LIMIT = 15.0
TOTAL_WALL_LIMIT = 25.0   # hard cap for one verify() call

_TESTS = None


def _load_tests():
    global _TESTS
    if _TESTS is None:
        with open(_TESTS_PATH, "r", encoding="utf-8") as f:
            _TESTS = json.load(f)
    return _TESTS


_CLK_TCK = None


def _cpu_seconds(pid):
    """user+system CPU time of a live process (Linux /proc); None if unavailable."""
    global _CLK_TCK
    try:
        if _CLK_TCK is None:
            _CLK_TCK = os.sysconf("SC_CLK_TCK")
        with open("/proc/%d/stat" % pid, "rb") as f:
            data = f.read().decode("ascii", "replace")
        rest = data[data.rindex(")") + 2:].split()
        return (int(rest[11]) + int(rest[12])) / float(_CLK_TCK)
    except Exception:
        return None


def _kill(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        pass
    try:
        proc.kill()
    except Exception:
        pass
    try:
        proc.wait(timeout=5)
    except Exception:
        pass


def _child_env():
    env = dict(os.environ)
    for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
              "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        env[k] = "1"
    env["PYTHONHASHSEED"] = "0"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.pop("PYTHONSTARTUP", None)
    env.pop("PYTHONINSPECT", None)
    return env


def _run(task_id, code):
    """Returns (verdict, detail)."""
    tests = _load_tests()
    if not isinstance(task_id, str) or task_id not in tests:
        return "FAIL", "unknown task id %r" % (task_id,)
    if not isinstance(code, str):
        return "FAIL", "code is not a string"
    spec = tests[task_id]
    n_tests = len(spec["tests"])

    tmpdir = tempfile.mkdtemp(prefix="fnverify_")
    proc = None
    rfd = wfd = None
    try:
        payload_path = os.path.join(tmpdir, "payload.json")
        with open(payload_path, "w", encoding="utf-8") as f:
            json.dump({"code": code, "entry": spec["entry"], "check": spec["check"],
                       "tests": spec["tests"]}, f)
        workdir = os.path.join(tmpdir, "work")
        os.mkdir(workdir)

        rfd, wfd = os.pipe()
        start = time.monotonic()
        proc = subprocess.Popen(
            [sys.executable, _RUNNER, payload_path, str(wfd)],
            pass_fds=(wfd,), cwd=workdir, env=_child_env(),
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True, close_fds=True)
        os.close(wfd)
        wfd = None

        phase = "load"            # load -> idle <-> call -> done
        phase_wall = time.monotonic()
        phase_cpu = _cpu_seconds(proc.pid) or 0.0
        cur = None
        passed = 0
        buf = b""
        while True:
            now = time.monotonic()
            if now - start > TOTAL_WALL_LIMIT:
                return "FAIL", "total time limit exceeded (phase %s, test %s)" % (phase, cur)
            if phase in ("load", "call"):
                cpu_lim = LOAD_CPU_LIMIT if phase == "load" else CALL_CPU_LIMIT
                wall_lim = LOAD_WALL_LIMIT if phase == "load" else CALL_WALL_LIMIT
                if now - phase_wall > wall_lim:
                    return "FAIL", "wall time limit exceeded (phase %s, test %s)" % (phase, cur)
                cpu = _cpu_seconds(proc.pid)
                if cpu is None:
                    if now - phase_wall > cpu_lim:   # no /proc: fall back to wall clock
                        return "FAIL", "time limit exceeded (phase %s, test %s)" % (phase, cur)
                elif cpu - phase_cpu > cpu_lim:
                    return "FAIL", "time limit exceeded (phase %s, test %s)" % (phase, cur)
            r, _, _ = select.select([rfd], [], [], 0.05)
            if not r:
                continue
            chunk = os.read(rfd, 65536)
            if not chunk:
                return "FAIL", "child exited without finishing (phase %s, test %s)" % (phase, cur)
            buf += chunk
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                msg = line.decode("utf-8", "replace")
                kind = msg[:1]
                if kind == "L":
                    phase = "idle"
                elif kind == "S":
                    cur = msg[2:]
                    phase = "call"
                    phase_wall = time.monotonic()
                    c = _cpu_seconds(proc.pid)
                    phase_cpu = c if c is not None else 0.0
                elif kind == "P":
                    passed += 1
                    phase = "idle"
                elif kind == "F":
                    return "FAIL", "test " + msg[2:]
                elif kind == "X":
                    return "FAIL", msg[2:]
                elif kind == "E":
                    if passed == n_tests:
                        return "PASS", "%d/%d tests passed" % (passed, n_tests)
                    return "FAIL", "protocol error (%d/%d)" % (passed, n_tests)
                else:
                    return "FAIL", "protocol error: %r" % msg[:100]
    finally:
        if wfd is not None:
            try:
                os.close(wfd)
            except Exception:
                pass
        if rfd is not None:
            try:
                os.close(rfd)
            except Exception:
                pass
        if proc is not None:
            _kill(proc)
        shutil.rmtree(tmpdir, ignore_errors=True)


def verify_detailed(task_id, code):
    try:
        return _run(task_id, code)
    except Exception as e:  # the grader must never raise
        return "FAIL", "grader error: %r" % (e,)


def verify(task_id: str, code: str) -> str:
    try:
        verdict, _ = verify_detailed(task_id, code)
        return "PASS" if verdict == "PASS" else "FAIL"
    except BaseException:
        return "FAIL"


if __name__ == "__main__":
    # usage: python verifier.py <task_id> <file.py>
    if len(sys.argv) == 3:
        with open(sys.argv[2], "r", encoding="utf-8") as fh:
            src = fh.read()
        print(*verify_detailed(sys.argv[1], src))
    else:
        print(__doc__)
