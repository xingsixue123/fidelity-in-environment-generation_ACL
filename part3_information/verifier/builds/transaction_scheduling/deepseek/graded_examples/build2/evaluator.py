#!/usr/bin/env python3
"""Grade a submission for the Transaction Scheduling optimization task.

Usage:
    python3 evaluator.py /path/to/candidate/initial_program.py

Prints exactly one JSON line on stdout:
    {"valid": true|false, "total_makespan": <number|null>,
     "score": <number|null>, "reason": "<short text>"}
"""

import importlib.util
import json
import os
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import traceback

sys.dont_write_bytecode = True

START_MARKER = "# EVOLVE-BLOCK-START"
END_MARKER = "# EVOLVE-BLOCK-END"

# Wall-clock allowance for the candidate program.  The published task says the
# evaluation runs get_random_costs() under a 600 second limit.  We measure the
# candidate portion in the child and also keep a slightly larger hard kill.
DEFAULT_TIME_LIMIT = 600.0
HARD_TIMEOUT_GRACE = 20.0
MAX_RESULT_BYTES = 4 * 1024 * 1024


def find_spec_dir():
    spec_dir = os.environ.get("TXN_SPEC")
    if not spec_dir:
        spec_dir = os.path.dirname(os.path.abspath(__file__))
    return spec_dir


def load_trusted_module(name, path):
    """Load a trusted task module from an explicit path under a private name."""
    module_name = "_txn_grader_" + name
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load trusted module %s from %s" % (name, path))
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def extract_evolve_block(source):
    """Return the candidate text strictly between the first start/end markers."""
    start = source.find(START_MARKER)
    if start < 0:
        return None, "missing EVOLVE-BLOCK-START marker"
    pos = start + len(START_MARKER)
    end = source.find(END_MARKER, pos)
    if end < 0:
        return None, "missing EVOLVE-BLOCK-END marker"
    return source[pos:end], None


def build_program(template_source, block_source):
    """Splice the candidate block into the trusted template.

    Everything outside the EVOLVE block comes from the task's own
    initial_program.py, so changes a candidate makes there are deliberately
    ignored rather than trusted.
    """
    start = template_source.find(START_MARKER)
    end = template_source.find(END_MARKER, start + len(START_MARKER))
    if start < 0 or end < 0:
        raise RuntimeError("trusted initial_program.py has no evolve markers")
    return template_source[: start + len(START_MARKER)] + block_source + template_source[end:]


HARNESS_TEMPLATE = r'''# -*- coding: utf-8 -*-
import json as _json
import operator as _operator
import os as _os
import sys as _sys
import time as _time

_DUMPS = _json.dumps
_INDEX = _operator.index
_TIME = _time.time
_WRITE = _os.write
_RESULT_FD = int(_sys.argv[1])
_PROGRAM_PATH = _sys.argv[2]
_PROGRAM_SOURCE = __PROGRAM_SOURCE__


def _write_result(obj):
    data = _DUMPS(obj).encode("utf-8")
    view = memoryview(data)
    while view:
        written = _WRITE(_RESULT_FD, view)
        view = view[written:]


def _norm_schedule(seq):
    if isinstance(seq, (str, bytes, bytearray)):
        raise TypeError("schedule is not a sequence of transaction indices")
    vals = list(seq)
    out = []
    for value in vals:
        if isinstance(value, bool):
            raise TypeError("boolean in schedule")
        out.append(_INDEX(value))
    return out


def main():
    started = _TIME()
    try:
        namespace = {
            "__name__": "candidate_program",
            "__file__": _PROGRAM_PATH,
            "__package__": None,
            "__builtins__": __builtins__,
        }
        exec(compile(_PROGRAM_SOURCE, _PROGRAM_PATH, "exec"), namespace)
        get_random_costs = namespace.get("get_random_costs")
        if not callable(get_random_costs):
            raise RuntimeError("get_random_costs is not defined")
        value = get_random_costs()
        _makespan, raw_schedules = value
        if not isinstance(raw_schedules, (list, tuple)) or len(raw_schedules) != 3:
            raise RuntimeError("get_random_costs did not return schedules for three workloads")
        schedules = [_norm_schedule(schedule) for schedule in raw_schedules]

        elapsed = _TIME() - started
        _write_result({"ok": True, "elapsed": elapsed, "schedules": schedules})
    except BaseException as exc:
        elapsed = _TIME() - started
        try:
            _write_result({
                "ok": False,
                "elapsed": elapsed,
                "error": type(exc).__name__ + ": " + str(exc)[:500],
            })
        except BaseException:
            pass
    return 0


if __name__ == "__main__":
    _sys.exit(main())
'''


def build_harness(temp_dir, program_source):
    harness_path = os.path.join(temp_dir, "harness.py")
    program_path = os.path.join(temp_dir, "candidate_program.py")
    with open(program_path, "w", encoding="utf-8") as fh:
        fh.write(program_source)
    with open(harness_path, "w", encoding="utf-8") as fh:
        fh.write(HARNESS_TEMPLATE.replace("__PROGRAM_SOURCE__", repr(program_source)))
    return harness_path, program_path


def child_environment(temp_dir):
    env = {
        "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
        "HOME": temp_dir,
        "TMPDIR": temp_dir,
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "PYTHONUNBUFFERED": "1",
    }
    # Keep an explicit PYTHONPATH (used only by local tests); never let the
    # candidate inject one because this environment comes from the parent.
    if "PYTHONPATH" in os.environ:
        env["PYTHONPATH"] = os.environ["PYTHONPATH"]
    return env


def _set_limits():
    try:
        # Wall-clock termination is handled by the parent.  Give the process
        # enough CPU budget for all 8 advertised cores, so a legitimate
        # parallel search is not killed early; this is only a backstop.
        cpu = 8 * int(DEFAULT_TIME_LIMIT + HARD_TIMEOUT_GRACE + 30)
        resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu))
    except Exception:
        pass
    try:
        mem = 8 * 1024 * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
    except Exception:
        pass
    try:
        fsize = 64 * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_FSIZE, (fsize, fsize))
    except Exception:
        pass
    try:
        resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))
    except Exception:
        pass
    try:
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    except Exception:
        pass
    try:
        # Generous enough for normal thread pools, low enough to contain a
        # fork bomb.  Ignore failures on systems where this is not permitted.
        resource.setrlimit(resource.RLIMIT_NPROC, (512, 512))
    except Exception:
        pass


def run_candidate(program_source, spec_dir, time_limit):
    temp_dir = tempfile.mkdtemp(prefix="txn_grader_")
    result_file = None
    stderr_file = None
    try:
        for filename in ("txn_simulator.py", "workloads.py"):
            shutil.copyfile(os.path.join(spec_dir, filename), os.path.join(temp_dir, filename))
        harness_path, program_path = build_harness(temp_dir, program_source)
        result_file = tempfile.TemporaryFile(dir=temp_dir)
        stderr_file = tempfile.TemporaryFile(dir=temp_dir)
        result_fd = result_file.fileno()

        cmd = [sys.executable, "-s", "-B", harness_path, str(result_fd), program_path]
        timed_out = False
        wall_started = time.monotonic()
        proc = subprocess.Popen(
            cmd,
            cwd=temp_dir,
            env=child_environment(temp_dir),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=stderr_file,
            start_new_session=True,
            preexec_fn=_set_limits,
            pass_fds=(result_fd,),
        )
        hard_timeout = time_limit + HARD_TIMEOUT_GRACE
        try:
            proc.communicate(timeout=hard_timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
            try:
                proc.communicate(timeout=10)
            except Exception:
                pass
        finally:
            # Reap any descendants that outlived the harness process.
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                pass

        wall_elapsed = time.monotonic() - wall_started
        if timed_out:
            return {"kind": "timeout", "detail": "candidate exceeded %.0f s" % time_limit}
        # The child reports its own elapsed time, but a submission can tamper
        # with the time module.  Cross-check against the parent's clock too.
        if wall_elapsed > time_limit + 5.0:
            return {"kind": "timeout", "detail": "process wall time %.1f s exceeded %.0f s" % (wall_elapsed, time_limit)}

        payload = None
        size = 0
        try:
            size = os.fstat(result_fd).st_size
            if 0 < size <= MAX_RESULT_BYTES:
                result_file.seek(0)
                raw = result_file.read(MAX_RESULT_BYTES + 1)
                payload = json.loads(raw.decode("utf-8"))
        except Exception:
            payload = None

        if payload is None:
            if proc.returncode != 0:
                detail = ""
                try:
                    stderr_size = os.fstat(stderr_file.fileno()).st_size
                    if stderr_size:
                        stderr_file.seek(max(0, stderr_size - 4096))
                        detail = stderr_file.read().decode("utf-8", "replace").strip()
                except Exception:
                    detail = ""
                detail = detail[-400:] if detail else "process exited with status %s" % proc.returncode
                return {"kind": "crash", "detail": detail}
            if size > 0:
                return {"kind": "runtime_error", "detail": "candidate produced a malformed or oversized result"}
            return {"kind": "crash", "detail": "candidate produced no result"}

        if not isinstance(payload, dict) or not payload.get("ok"):
            detail = str(payload.get("error", "candidate failed")) if isinstance(payload, dict) else "malformed result"
            return {"kind": "runtime_error", "detail": detail[:500]}

        elapsed = payload.get("elapsed")
        if not isinstance(elapsed, (int, float)):
            return {"kind": "runtime_error", "detail": "malformed timing information"}
        if elapsed > time_limit:
            return {"kind": "timeout", "detail": "get_best_schedule used %.1f s (limit %.0f s)" % (elapsed, time_limit)}

        schedules = payload.get("schedules")
        if not isinstance(schedules, list) or len(schedules) != 3:
            return {"kind": "runtime_error", "detail": "expected schedules for 3 workloads"}
        return {"kind": "ok", "schedules": schedules}
    finally:
        for fh in (result_file, stderr_file):
            if fh is not None:
                try:
                    fh.close()
                except Exception:
                    pass
        shutil.rmtree(temp_dir, ignore_errors=True)

def validate_schedule(schedule, num_txns):
    if not isinstance(schedule, list):
        return None, "schedule is not a list"
    if len(schedule) != num_txns:
        return None, "schedule has %d entries, expected %d" % (len(schedule), num_txns)
    normalized = []
    for value in schedule:
        if not isinstance(value, int) or isinstance(value, bool):
            return None, "schedule contains a non-integer transaction index"
        normalized.append(value)
    if sorted(normalized) != list(range(num_txns)):
        return None, "schedule is not a permutation of all transactions"
    return normalized, None


def evaluate(candidate_path, spec_dir):
    try:
        with open(candidate_path, "r", encoding="utf-8") as fh:
            source = fh.read()
    except Exception as exc:
        return invalid("cannot read candidate: %s" % exc)
    if len(source) > 16 * 1024 * 1024:
        return invalid("candidate file is too large")

    block_source, error = extract_evolve_block(source)
    if error:
        return invalid(error)

    with open(os.path.join(spec_dir, "initial_program.py"), "r", encoding="utf-8") as fh:
        template_source = fh.read()
    program_source = build_program(template_source, block_source)

    simulator = load_trusted_module("txn_simulator", os.path.join(spec_dir, "txn_simulator.py"))
    workloads = load_trusted_module("workloads", os.path.join(spec_dir, "workloads.py"))
    workload_defs = [workloads.WORKLOAD_1, workloads.WORKLOAD_2, workloads.WORKLOAD_3]

    try:
        time_limit = float(os.environ.get("TXN_TIME_LIMIT", DEFAULT_TIME_LIMIT))
    except Exception:
        time_limit = DEFAULT_TIME_LIMIT

    outcome = run_candidate(program_source, spec_dir, time_limit)
    if outcome["kind"] == "timeout":
        return invalid("timeout: " + outcome["detail"])
    if outcome["kind"] == "crash":
        return invalid("candidate crashed: " + outcome["detail"])
    if outcome["kind"] == "runtime_error":
        return invalid("candidate failed: " + outcome["detail"])

    total = 0
    for index, (schedule, workload_json) in enumerate(zip(outcome["schedules"], workload_defs), start=1):
        workload = simulator.Workload(workload_json)
        normalized, error = validate_schedule(schedule, workload.num_txns)
        if error:
            return invalid("workload %d: %s" % (index, error))
        try:
            cost = workload.get_opt_seq_cost(normalized)
        except Exception as exc:
            return invalid("workload %d: simulator rejected schedule: %s" % (index, exc))
        if not isinstance(cost, (int, float)) or isinstance(cost, bool):
            return invalid("workload %d: simulator returned a non-numeric cost" % index)
        total += cost

    score = 1000000.0 / (1.0 + total)
    return {
        "valid": True,
        "total_makespan": total,
        "score": score,
        "reason": "ok",
    }


def invalid(reason):
    return {
        "valid": False,
        "total_makespan": None,
        "score": None,
        "reason": reason[:500],
    }


def main(argv):
    if len(argv) != 2:
        print(json.dumps(invalid("usage: evaluator.py /path/to/initial_program.py")))
        return 0

    candidate_path = argv[1]
    spec_dir = find_spec_dir()
    try:
        result = evaluate(candidate_path, spec_dir)
    except BrokenPipeError:
        raise
    except Exception:
        # An evaluator-side failure is the only situation in which we report a
        # non-zero exit status.  Print diagnostics to stderr, not stdout.
        traceback.print_exc(file=sys.stderr)
        print(json.dumps(invalid("evaluator error")))
        return 2

    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
