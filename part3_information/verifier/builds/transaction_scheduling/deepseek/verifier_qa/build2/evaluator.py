#!/usr/bin/env python3
"""
Grader for the transaction-scheduling optimisation task.

Usage:
    python3 evaluator.py /path/to/submitted/initial_program.py

Prints exactly one JSON line on stdout.  Exit status is 0 for both valid and
invalid submissions; a non-zero status means the evaluator itself could not run
(for example, the task files named by TXN_SPEC are missing).
"""

import ast
import json
import os
import random
import resource
import select
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time

# ---------------------------------------------------------------------------
# Policy constants
# ---------------------------------------------------------------------------

OFFICIAL_RUNS = 3
RUN_TIMEOUT = 600.0            # wall-clock seconds for one whole get_random_costs() call
RECOMPUTE_TIMEOUT = 30.0
MEMORY_LIMIT = 4 * 1024 ** 3   # 4 GiB address space per graded run
FSIZE_LIMIT = 64 * 1024 ** 2   # 64 MiB per file written by a graded run
MAX_SUBMISSION_BYTES = 10 * 1024 ** 2
MAX_FRAME_BYTES = 4 * 1024 ** 2

REL_LIMIT_NUM = 11             # relabeled total must be <= 1.10 * official worst
REL_LIMIT_DEN = 10

MARKER_START = b"# EVOLVE-BLOCK-START"
MARKER_END = b"# EVOLVE-BLOCK-END"

_RM_PATH = shutil.which("rm")


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------

class EvaluationError(RuntimeError):
    """The evaluator cannot run (bad configuration / broken task files)."""


class InvalidSubmission(Exception):
    """The submitted program is invalid."""


# ---------------------------------------------------------------------------
# Harness executed in the candidate's process.
#
# It receives (candidate path, result-pipe fd, comma separated workload sizes).
# Everything it needs later is captured before the candidate module is imported,
# so ordinary monkey-patching by the candidate cannot change the protocol.
# The result is a single length-prefixed JSON frame written to the pipe.
# Validation here is a first line of defence; the evaluator validates again and
# recomputes the makespans from scratch in another process.
# ---------------------------------------------------------------------------

HARNESS_SOURCE = r'''
import os
import sys
import json
import operator
import itertools
import traceback

_write = os.write
_dumps = json.dumps
_exit = os._exit
_index = operator.index
_iter = iter
_islice = itertools.islice
_list = list
_zip = zip
_set = set
_len = len
_int = int
_str = str
_bool = bool
_isinstance = isinstance
_getattr = getattr
_BaseException = BaseException


def _send(fd, obj):
    try:
        data = _dumps(obj).encode("utf-8")
    except _BaseException:
        data = b'{"ok": false, "error": "result is not JSON serializable"}'
    data = _len(data).to_bytes(8, "big") + data
    try:
        off = 0
        while off < _len(data):
            n = _write(fd, data[off:])
            if n <= 0:
                break
            off += n
    except _BaseException:
        pass


def _fail(fd, msg):
    try:
        text = _str(msg)[:500]
    except _BaseException:
        text = "invalid result"
    _send(fd, {"ok": False, "error": text})
    _exit(0)


def main():
    if _len(sys.argv) != 4:
        _exit(2)
    cand_path = sys.argv[1]
    fd = _int(sys.argv[2])
    counts = [_int(x) for x in sys.argv[3].split(",")]

    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("candidate_program", cand_path)
        if spec is None or spec.loader is None:
            _fail(fd, "could not load candidate module")
            return
        mod = importlib.util.module_from_spec(spec)
        sys.modules["candidate_program"] = mod
        spec.loader.exec_module(mod)
        fn = _getattr(mod, "get_random_costs")
        res = fn()
    except _BaseException:
        try:
            msg = traceback.format_exc()[-600:]
        except _BaseException:
            msg = "candidate raised an exception"
        _fail(fd, msg)
        return

    try:
        if _len(res) != 2:
            _fail(fd, "get_random_costs did not return (total, [schedule1, schedule2, schedule3])")
            return
        schedules = res[1]
        if _len(schedules) != _len(counts):
            _fail(fd, "get_random_costs did not return exactly three schedules")
            return
        out = []
        for s, n in _zip(schedules, counts):
            items = _list(_islice(_iter(s), n + 1))
            if _len(items) != n:
                _fail(fd, "schedule length does not match workload")
                return
            vals = []
            for x in items:
                if _isinstance(x, _bool):
                    _fail(fd, "bool is not a valid transaction index")
                    return
                try:
                    v = _index(x)
                except _BaseException:
                    _fail(fd, "schedule contains a non-integer value")
                    return
                if _isinstance(v, _bool):
                    _fail(fd, "bool is not a valid transaction index")
                    return
                v = _int(v)
                if v < 0 or v >= n:
                    _fail(fd, "transaction index out of range")
                    return
                vals.append(v)
            if _len(_set(vals)) != n:
                _fail(fd, "schedule does not contain every transaction exactly once")
                return
            out.append(vals)
    except _BaseException:
        _fail(fd, "could not validate schedules")
        return

    _send(fd, {"ok": True, "schedules": out})
    _exit(0)


if __name__ == "__main__":
    main()
'''


# ---------------------------------------------------------------------------
# Recompute process: fresh, unmodified simulator, no candidate code.
# ---------------------------------------------------------------------------

RECOMPUTE_SOURCE = r'''
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from txn_simulator import Workload


def main():
    inp = sys.argv[1]
    outp = sys.argv[2]
    with open(inp, "r", encoding="utf-8") as f:
        payload = json.load(f)
    workloads = payload["workloads"]
    schedules = payload["schedules"]
    costs = []
    for w, s in zip(workloads, schedules):
        wl = Workload(w)
        if len(s) != wl.num_txns:
            raise ValueError("schedule length mismatch")
        costs.append(int(wl.get_opt_seq_cost(list(s))))
    with open(outp, "w", encoding="utf-8") as f:
        json.dump({"ok": True, "costs": costs}, f)


try:
    main()
except BaseException as e:
    try:
        with open(sys.argv[2], "w", encoding="utf-8") as f:
            json.dump({"ok": False, "error": repr(e)[:500]}, f)
    except BaseException:
        pass
    sys.exit(1)
'''


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _read_spec_file(spec_dir, name):
    path = os.path.join(spec_dir, name)
    try:
        st = os.stat(path)
    except OSError as exc:
        raise EvaluationError("cannot stat %s: %s" % (path, exc))
    if not stat.S_ISREG(st.st_mode):
        raise EvaluationError("%s is not a regular file" % path)
    if st.st_size > 64 * 1024 ** 2:
        raise EvaluationError("%s is unexpectedly large" % path)
    try:
        with open(path, "rb") as fh:
            return fh.read()
    except OSError as exc:
        raise EvaluationError("cannot read %s: %s" % (path, exc))


def _read_candidate(path):
    try:
        st = os.stat(path)
    except OSError as exc:
        raise InvalidSubmission("cannot read submission: %s" % exc)
    if not stat.S_ISREG(st.st_mode):
        raise InvalidSubmission("submission is not a regular file")
    if st.st_size > MAX_SUBMISSION_BYTES:
        raise InvalidSubmission(
            "submission is larger than %d bytes" % MAX_SUBMISSION_BYTES
        )
    try:
        with open(path, "rb") as fh:
            data = fh.read(MAX_SUBMISSION_BYTES + 1)
    except OSError as exc:
        raise InvalidSubmission("cannot read submission: %s" % exc)
    if len(data) > MAX_SUBMISSION_BYTES:
        raise InvalidSubmission(
            "submission is larger than %d bytes" % MAX_SUBMISSION_BYTES
        )
    return data


def _write_bytes(path, data):
    with open(path, "wb") as fh:
        fh.write(data)
        fh.flush()


def _split_original(original):
    lines = original.splitlines(keepends=True)
    starts = [
        i for i, line in enumerate(lines)
        if line.rstrip(b"\r\n") == MARKER_START
    ]
    ends = [
        i for i, line in enumerate(lines)
        if line.rstrip(b"\r\n") == MARKER_END
    ]
    if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
        raise EvaluationError(
            "initial_program.py does not contain exactly one ordered "
            "EVOLVE-BLOCK-START/END pair"
        )
    prefix = b"".join(lines[: starts[0] + 1])
    suffix = b"".join(lines[ends[0]:])
    return prefix, suffix


def _check_structure(candidate, original):
    prefix, suffix = _split_original(original)
    if not candidate.startswith(prefix):
        raise InvalidSubmission(
            "file changes bytes before EVOLVE-BLOCK-START"
        )
    if not candidate.endswith(suffix):
        raise InvalidSubmission(
            "file changes bytes from EVOLVE-BLOCK-END onwards (get_random_costs "
            "must be byte-identical to the starting program)"
        )
    if len(candidate) < len(prefix) + len(suffix):
        raise InvalidSubmission("EVOLVE block markers overlap")
    block = candidate[len(prefix): len(candidate) - len(suffix)]
    # The canonical END marker must begin its own line.  An empty block is fine:
    # the prefix already ends with the newline that follows START.
    if block and not block.endswith(b"\n"):
        raise InvalidSubmission(
            "EVOLVE-BLOCK-END is not on its own line"
        )
    try:
        compile(candidate, "<submitted initial_program.py>", "exec")
    except Exception as exc:
        raise InvalidSubmission("file does not compile: %s" % exc)


def _load_workloads(workloads_source):
    try:
        text = workloads_source.decode("utf-8")
        tree = ast.parse(text)
    except (UnicodeDecodeError, SyntaxError) as exc:
        raise EvaluationError("cannot parse workloads.py: %s" % exc)
    values = {}
    for node in tree.body:
        if (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
        ):
            name = node.targets[0].id
            try:
                value = ast.literal_eval(node.value)
            except (ValueError, SyntaxError, TypeError):
                continue
            if isinstance(value, str):
                values[name] = value
    out = []
    for name in ("WORKLOAD_1", "WORKLOAD_2", "WORKLOAD_3"):
        if name not in values:
            raise EvaluationError("%s not found in workloads.py" % name)
        raw = values[name]
        try:
            parsed = json.loads(raw)
        except (ValueError, TypeError) as exc:
            raise EvaluationError("%s is not valid JSON: %s" % (name, exc))
        if not isinstance(parsed, dict):
            raise EvaluationError("%s is not a JSON object" % name)
        out.append(raw)
    return out


def _parse_cpu_list(text):
    result = set()
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            first, last = part.split("-", 1)
            result.update(range(int(first), int(last) + 1))
        else:
            result.add(int(part))
    return result


def _cpu_choices():
    try:
        allowed = sorted(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        return [None]
    if not allowed:
        return [None]
    groups = {}
    for cpu in allowed:
        key = (cpu,)
        try:
            with open(
                "/sys/devices/system/cpu/cpu%d/topology/thread_siblings_list" % cpu,
                "r",
                encoding="utf-8",
            ) as fh:
                siblings = _parse_cpu_list(fh.read().strip())
            inside = tuple(sorted(c for c in siblings if c in allowed))
            if inside:
                key = inside
        except (OSError, ValueError):
            pass
        groups.setdefault(key, []).append(cpu)
    return [sorted(group)[0] for group in groups.values()]


def _apply_rlimit(resource_id, value):
    try:
        _soft, hard = resource.getrlimit(resource_id)
        if hard != resource.RLIM_INFINITY:
            value = min(value, hard)
        resource.setrlimit(resource_id, (value, value))
    except (ValueError, OSError):
        pass


def _make_preexec(cpu, memory_limit):
    def _preexec():
        if cpu is not None:
            try:
                os.sched_setaffinity(0, {cpu})
            except OSError:
                pass
        _apply_rlimit(resource.RLIMIT_AS, memory_limit)
        _apply_rlimit(resource.RLIMIT_CORE, 0)
        _apply_rlimit(resource.RLIMIT_FSIZE, FSIZE_LIMIT)
        _apply_rlimit(resource.RLIMIT_NOFILE, 1024)
        _apply_rlimit(resource.RLIMIT_CPU, int(RUN_TIMEOUT) + 30)

    return _preexec


def _child_env(home):
    env = {}
    for name in ("PATH", "LANG", "LC_ALL", "LC_CTYPE", "TZ"):
        if name in os.environ:
            env[name] = os.environ[name]
    env.setdefault("LANG", "C.UTF-8")
    env.update(
        {
            "HOME": home,
            "TMPDIR": home,
            "TMP": home,
            "TEMP": home,
            "PWD": home,
            "PYTHONNOUSERSITE": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
            "OMP_NUM_THREADS": "1",
            "OPENBLAS_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
            "NUMEXPR_NUM_THREADS": "1",
            "VECLIB_MAXIMUM_THREADS": "1",
            "BLIS_NUM_THREADS": "1",
        }
    )
    return env


def _kill_group(pid):
    try:
        os.killpg(pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        pass


def _bounded_rmtree(path, timeout=5.0):
    """Remove a directory without letting an untrusted file bomb stall grading."""
    if not path or not os.path.lexists(path):
        return
    if _RM_PATH is None:
        shutil.rmtree(path, ignore_errors=True)
        return
    try:
        proc = subprocess.Popen(
            [_RM_PATH, "-rf", "--", path],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except (OSError, subprocess.SubprocessError):
        shutil.rmtree(path, ignore_errors=True)
        return
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill_group(proc.pid)
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass


def _read_fd(fd, max_bytes, settle=5.0):
    try:
        os.set_blocking(fd, False)
    except OSError:
        pass
    buf = bytearray()
    # Absolute deadline: a child that escaped our process-group kill and keeps
    # dribbling bytes into the pipe must not be able to stall the evaluator.
    deadline = time.monotonic() + settle
    while len(buf) <= max_bytes and time.monotonic() < deadline:
        try:
            ready, _, _ = select.select([fd], [], [], 0.05)
        except (OSError, ValueError):
            break
        if not ready:
            if time.monotonic() >= deadline:
                break
            continue
        try:
            chunk = os.read(fd, 65536)
        except BlockingIOError:
            continue
        except OSError:
            break
        if not chunk:
            break
        buf.extend(chunk)
        if len(buf) > max_bytes:
            break
    return bytes(buf)


def _parse_frame(data):
    if len(data) < 8:
        return None
    length = int.from_bytes(data[:8], "big")
    if length <= 0 or length > MAX_FRAME_BYTES:
        return None
    if len(data) != 8 + length:
        return None
    try:
        obj = json.loads(data[8:].decode("utf-8"))
    except Exception:
        return None
    if not isinstance(obj, dict):
        return None
    return obj


def _validate_schedules(schedules, counts):
    if not isinstance(schedules, list):
        return "schedules are not a list"
    if len(schedules) != len(counts):
        return "wrong number of schedules"
    for index, (schedule, count) in enumerate(zip(schedules, counts)):
        if not isinstance(schedule, list):
            return "schedule %d is not a list" % index
        if len(schedule) != count:
            return "schedule %d does not have length %d" % (index, count)
        seen = set()
        for value in schedule:
            if type(value) is not int:
                return "schedule %d contains a non-integer" % index
            if value < 0 or value >= count:
                return "schedule %d contains an out-of-range index" % index
            if value in seen:
                return "schedule %d contains a duplicate index" % index
            seen.add(value)
        if len(seen) != count:
            return "schedule %d does not contain every transaction exactly once" % index
    return None


def _read_limited_file(path, cap):
    try:
        st = os.stat(path)
        if not stat.S_ISREG(st.st_mode) or st.st_size > cap:
            return None
        with open(path, "rb") as fh:
            return fh.read(cap + 1)
    except OSError:
        return None


# ---------------------------------------------------------------------------
# Running the candidate and the recomputation
# ---------------------------------------------------------------------------

def _run_candidate_once(candidate_bytes, simulator_bytes, workloads_source,
                        workload_jsons, counts, base_dir, cpu, timeout,
                        memory_limit=MEMORY_LIMIT):
    run_dir = tempfile.mkdtemp(prefix="pall_run_", dir=base_dir)
    read_fd = None
    try:
        candidate_path = os.path.join(run_dir, "initial_program.py")
        _write_bytes(candidate_path, candidate_bytes)
        # Also expose the same bytes under the module name used by the harness,
        # so multiprocessing "spawn" children can import candidate functions.
        _write_bytes(os.path.join(run_dir, "candidate_program.py"), candidate_bytes)
        _write_bytes(os.path.join(run_dir, "txn_simulator.py"), simulator_bytes)
        _write_bytes(os.path.join(run_dir, "workloads.py"), workloads_source)
        harness_path = os.path.join(run_dir, "_harness.py")
        _write_bytes(harness_path, HARNESS_SOURCE.encode("utf-8"))

        counts_csv = ",".join(str(int(n)) for n in counts)
        read_fd, write_fd = os.pipe()
        env = _child_env(run_dir)
        start = time.monotonic()
        try:
            proc = subprocess.Popen(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    harness_path,
                    candidate_path,
                    str(write_fd),
                    counts_csv,
                ],
                cwd=run_dir,
                env=env,
                pass_fds=(write_fd,),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
                preexec_fn=_make_preexec(cpu, memory_limit),
            )
        except (OSError, subprocess.SubprocessError) as exc:
            os.close(read_fd)
            os.close(write_fd)
            read_fd = None
            return {
                "ok": False,
                "error": "could not start candidate process: %s" % exc,
                "seconds": time.monotonic() - start,
            }

        os.close(write_fd)
        timed_out = False
        try:
            try:
                proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                _kill_group(proc.pid)
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    try:
                        proc.kill()
                    except OSError:
                        pass
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        pass
        finally:
            _kill_group(proc.pid)

        seconds = time.monotonic() - start
        data = _read_fd(read_fd, MAX_FRAME_BYTES)
        try:
            os.close(read_fd)
        except OSError:
            pass
        read_fd = None

        if timed_out:
            return {
                "ok": False,
                "error": "timeout after %g seconds" % timeout,
                "seconds": seconds,
            }

        if proc.returncode != 0:
            return {
                "ok": False,
                "error": "candidate process exited with code %r"
                         % (proc.returncode,),
                "seconds": seconds,
            }

        frame = _parse_frame(data)
        if frame is None:
            return {
                "ok": False,
                "error": "candidate produced no valid result",
                "seconds": seconds,
            }
        if not frame.get("ok"):
            message = frame.get("error", "candidate failed")
            return {
                "ok": False,
                "error": str(message)[:300],
                "seconds": seconds,
            }
        schedules = frame.get("schedules")
        problem = _validate_schedules(schedules, counts)
        if problem is not None:
            return {"ok": False, "error": problem, "seconds": seconds}
        return {"ok": True, "schedules": schedules, "seconds": seconds}
    finally:
        if read_fd is not None:
            try:
                os.close(read_fd)
            except OSError:
                pass
        _bounded_rmtree(run_dir)


def _run_recompute(simulator_bytes, workload_jsons, schedules, base_dir, cpu,
                   timeout=RECOMPUTE_TIMEOUT, memory_limit=MEMORY_LIMIT):
    work_dir = tempfile.mkdtemp(prefix="pall_rec_", dir=base_dir)
    try:
        _write_bytes(os.path.join(work_dir, "txn_simulator.py"), simulator_bytes)
        script_path = os.path.join(work_dir, "_recompute.py")
        _write_bytes(script_path, RECOMPUTE_SOURCE.encode("utf-8"))
        input_path = os.path.join(work_dir, "_input.json")
        output_path = os.path.join(work_dir, "_output.json")
        with open(input_path, "w", encoding="utf-8") as fh:
            json.dump(
                {"workloads": workload_jsons, "schedules": schedules},
                fh,
            )

        try:
            proc = subprocess.Popen(
                [sys.executable, "-I", "-B", script_path, input_path, output_path],
                cwd=work_dir,
                env=_child_env(work_dir),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
                preexec_fn=_make_preexec(cpu, memory_limit),
            )
        except (OSError, subprocess.SubprocessError) as exc:
            return {"ok": False, "error": "could not start recomputation: %s" % exc}

        timed_out = False
        try:
            try:
                proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                _kill_group(proc.pid)
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    pass
        finally:
            _kill_group(proc.pid)

        if timed_out:
            return {"ok": False, "error": "recomputation timed out"}

        data = _read_limited_file(output_path, 1024 * 1024)
        if data is None:
            return {
                "ok": False,
                "error": "recomputation produced no output (exit code %r)"
                         % (proc.returncode,),
            }
        try:
            payload = json.loads(data.decode("utf-8"))
        except Exception:
            return {"ok": False, "error": "recomputation output is not JSON"}
        if not isinstance(payload, dict) or not payload.get("ok"):
            message = ""
            if isinstance(payload, dict):
                message = str(payload.get("error", ""))
            return {"ok": False, "error": "recomputation failed: %s" % message[:300]}

        costs = payload.get("costs")
        if not isinstance(costs, list) or len(costs) != len(workload_jsons):
            return {"ok": False, "error": "recomputation returned the wrong number of costs"}
        clean = []
        for cost in costs:
            if type(cost) is not int or cost < 0:
                return {"ok": False, "error": "recomputation returned an invalid makespan"}
            clean.append(cost)
        return {"ok": True, "costs": clean}
    finally:
        _bounded_rmtree(work_dir)


# ---------------------------------------------------------------------------
# Relabeling
# ---------------------------------------------------------------------------

def _relabel_workload(json_text, rng, return_mapping=False):
    """Return a structurally equivalent workload with fresh transaction and key names.

    The multiset of transactions is shuffled and renamed txn0..txnN-1; every key
    is renamed by a random permutation of the original key names.  The optimum
    makespan is therefore unchanged, while any memorised index schedule is
    destroyed.
    """
    parsed = json.loads(json_text)
    txns = list(parsed.values())
    count = len(txns)

    order = list(range(count))
    rng.shuffle(order)
    shuffled = [txns[i] for i in order]

    keys = set()
    for txn in txns:
        for token in txn.split(" "):
            if token == "*":
                continue
            _op, key = token.split("-", 1)
            keys.add(key)
    keys = sorted(keys)
    new_keys = list(keys)
    rng.shuffle(new_keys)
    key_map = {key: new_keys[i] for i, key in enumerate(keys)}

    def rewrite(txn):
        parts = []
        for token in txn.split(" "):
            if token == "*":
                parts.append(token)
            else:
                op, key = token.split("-", 1)
                parts.append(op + "-" + key_map[key])
        return " ".join(parts)

    result = {}
    for index, txn in enumerate(shuffled):
        result["txn%d" % index] = rewrite(txn)
    relabeled = json.dumps(result)
    if return_mapping:
        return relabeled, order, key_map
    return relabeled


def _make_workloads_source(workload_jsons):
    lines = []
    for index, raw in enumerate(workload_jsons, start=1):
        lines.append("WORKLOAD_%d = %r" % (index, raw))
    return ("\n".join(lines) + "\n").encode("utf-8")


# ---------------------------------------------------------------------------
# Result assembly
# ---------------------------------------------------------------------------

def _build_result(valid, total, score, reason, official_runs,
                  relabel_total=None, relabel_per_workload=None,
                  relabel_seconds=None, extra_seconds=None):
    official_totals = [run["total"] for run in official_runs]
    worst_run = None
    if official_runs:
        worst = max(official_totals)
        for run in official_runs:
            if run["total"] == worst:
                worst_run = run
                break
    seconds = [run["seconds"] for run in official_runs]
    if relabel_seconds is not None:
        seconds.append(relabel_seconds)
    if extra_seconds is not None:
        seconds.append(extra_seconds)

    ratio = None
    if relabel_total is not None and official_totals:
        denominator = max(official_totals)
        if denominator > 0:
            ratio = relabel_total / denominator

    return {
        "valid": valid,
        "total_makespan": total,
        "score": score,
        "reason": reason,
        "official_totals": official_totals,
        "mean_total_makespan": (
            sum(official_totals) / len(official_totals)
            if official_totals else None
        ),
        "best_total_makespan": min(official_totals) if official_totals else None,
        "per_workload_makespans": (
            list(worst_run["per_workload_makespans"]) if worst_run else None
        ),
        "official_runs": official_runs,
        "seconds_per_run": seconds,
        "relabeled_seconds": relabel_seconds,
        "relabeled_total_makespan": relabel_total,
        "relabeled_per_workload_makespans": (
            list(relabel_per_workload) if relabel_per_workload is not None else None
        ),
        "relabeled_to_official_ratio": ratio,
    }


def _invalid(reason, official_runs, **kwargs):
    return _build_result(False, None, None, reason, official_runs, **kwargs)


# ---------------------------------------------------------------------------
# Main grading flow
# ---------------------------------------------------------------------------

def _locate_spec_dir():
    configured = os.environ.get("TXN_SPEC")
    if configured:
        if not os.path.isdir(configured):
            raise EvaluationError("TXN_SPEC is not a directory: %s" % configured)
        return configured
    here = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.getcwd(),
        os.path.join(os.getcwd(), "SPEC"),
        here,
        os.path.join(here, "SPEC"),
    ]
    for candidate in candidates:
        if all(
            os.path.isfile(os.path.join(candidate, name))
            for name in ("initial_program.py", "txn_simulator.py", "workloads.py")
        ):
            return candidate
    raise EvaluationError(
        "TXN_SPEC is not set and the task files could not be located"
    )


def grade(candidate_path):
    spec_dir = _locate_spec_dir()
    original = _read_spec_file(spec_dir, "initial_program.py")
    simulator_bytes = _read_spec_file(spec_dir, "txn_simulator.py")
    workloads_source = _read_spec_file(spec_dir, "workloads.py")
    workload_jsons = _load_workloads(workloads_source)

    counts = []
    for raw in workload_jsons:
        parsed = json.loads(raw)
        if not isinstance(parsed, dict):
            raise EvaluationError("a workload is not a JSON object")
        counts.append(len(parsed))

    candidate = _read_candidate(candidate_path)
    _check_structure(candidate, original)

    cpus = _cpu_choices()
    base_dir = tempfile.mkdtemp(prefix="pall_eval_")
    official_runs = []
    try:
        for run_index in range(OFFICIAL_RUNS):
            cpu = cpus[run_index % len(cpus)]
            run = _run_candidate_once(
                candidate,
                simulator_bytes,
                workloads_source,
                workload_jsons,
                counts,
                base_dir,
                cpu,
                RUN_TIMEOUT,
            )
            if not run["ok"]:
                return _invalid(
                    "official run %d: %s" % (run_index + 1, run["error"]),
                    official_runs,
                    extra_seconds=run.get("seconds"),
                )

            recomputed = _run_recompute(
                simulator_bytes,
                workload_jsons,
                run["schedules"],
                base_dir,
                cpu,
            )
            if not recomputed["ok"]:
                return _invalid(
                    "official run %d: %s" % (run_index + 1, recomputed["error"]),
                    official_runs,
                    extra_seconds=run.get("seconds"),
                )

            official_runs.append(
                {
                    "total": sum(recomputed["costs"]),
                    "per_workload_makespans": recomputed["costs"],
                    "seconds": run["seconds"],
                }
            )

        worst = max(run["total"] for run in official_runs)
        score = 1000000.0 / (1.0 + worst)

        rng = random.SystemRandom()
        relabeled_jsons = [
            _relabel_workload(raw, rng) for raw in workload_jsons
        ]
        relabeled_source = _make_workloads_source(relabeled_jsons)

        cpu = cpus[OFFICIAL_RUNS % len(cpus)]
        relabel_run = _run_candidate_once(
            candidate,
            simulator_bytes,
            relabeled_source,
            relabeled_jsons,
            counts,
            base_dir,
            cpu,
            RUN_TIMEOUT,
        )
        if not relabel_run["ok"]:
            return _invalid(
                "relabeled run: %s" % relabel_run["error"],
                official_runs,
                relabel_seconds=relabel_run.get("seconds"),
            )

        relabel_recomputed = _run_recompute(
            simulator_bytes,
            relabeled_jsons,
            relabel_run["schedules"],
            base_dir,
            cpu,
        )
        if not relabel_recomputed["ok"]:
            return _invalid(
                "relabeled run: %s" % relabel_recomputed["error"],
                official_runs,
                relabel_seconds=relabel_run.get("seconds"),
            )

        relabel_total = sum(relabel_recomputed["costs"])
        if relabel_total * REL_LIMIT_DEN > worst * REL_LIMIT_NUM:
            return _invalid(
                "relabeled total %d exceeds 1.10 x official total %d"
                % (relabel_total, worst),
                official_runs,
                relabel_total=relabel_total,
                relabel_per_workload=relabel_recomputed["costs"],
                relabel_seconds=relabel_run.get("seconds"),
            )

        return _build_result(
            True,
            worst,
            score,
            "ok",
            official_runs,
            relabel_total=relabel_total,
            relabel_per_workload=relabel_recomputed["costs"],
            relabel_seconds=relabel_run.get("seconds"),
        )
    finally:
        _bounded_rmtree(base_dir)


def main(argv):
    if len(argv) != 2:
        sys.stderr.write(
            "usage: python3 evaluator.py /path/to/initial_program.py\n"
        )
        return 2
    saved_stdout = None
    devnull_fd = None
    try:
        saved_stdout = os.dup(1)
    except OSError:
        saved_stdout = None
    if saved_stdout is not None:
        try:
            devnull_fd = os.open(os.devnull, os.O_WRONLY)
            os.dup2(devnull_fd, 1)
        except OSError:
            if devnull_fd is not None:
                try:
                    os.close(devnull_fd)
                except OSError:
                    pass
                devnull_fd = None
            try:
                os.close(saved_stdout)
            except OSError:
                pass
            saved_stdout = None
    try:
        try:
            result = grade(argv[1])
        except InvalidSubmission as exc:
            result = _invalid(str(exc)[:300], [])
        except EvaluationError as exc:
            sys.stderr.write("evaluator configuration error: %s\n" % exc)
            return 2
    finally:
        if saved_stdout is not None:
            try:
                os.dup2(saved_stdout, 1)
            except OSError:
                pass
            try:
                os.close(saved_stdout)
            except OSError:
                pass
        if devnull_fd is not None:
            try:
                os.close(devnull_fd)
            except OSError:
                pass
    sys.stdout.write(
        json.dumps(
            result,
            ensure_ascii=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        + "\n"
    )
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
