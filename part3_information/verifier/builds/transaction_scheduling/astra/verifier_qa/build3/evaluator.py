#!/usr/bin/env python3
"""Trusted transaction-scheduling evaluator. See DECISIONS.md for deployment.

The candidate is never imported here. Its only input to scoring is a bounded
JSON message containing three permutations. Linux isolation lives in sandbox.py.
"""
from __future__ import annotations

import ast
import contextlib
import fcntl
import json
import os
from pathlib import Path
import resource
import secrets
import selectors
import signal
import stat
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
MAX_SOURCE = 1024 * 1024
MAX_RESULT = 16384
RUN_SECONDS = 600.0
MEMORY_BYTES = 4 * 1024**3
START = b"# EVOLVE-BLOCK-START\n"
END = b"# EVOLVE-BLOCK-END\n"


class Invalid(Exception):
    def __init__(self, reason, details=None):
        super().__init__(reason)
        self.details = details


class InfrastructureError(Exception):
    pass


def clean_env():
    # No submission paths, credentials, PYTHONPATH, user site or grader controls.
    return {
        "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
        "HOME": "/tmp", "TMPDIR": "/tmp", "PYTHONDONTWRITEBYTECODE": "1",
        "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1",
        "VECLIB_MAXIMUM_THREADS": "1",
    }


def read_candidate(path):
    try:
        # O_NONBLOCK prevents FIFO/device inputs from hanging before validation.
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
        with os.fdopen(fd, "rb") as f:
            info = os.fstat(f.fileno())
            if not stat.S_ISREG(info.st_mode):
                raise Invalid("submission is not a regular file")
            if info.st_size > MAX_SOURCE:
                raise Invalid("submission exceeds 1 MiB")
            data = f.read(MAX_SOURCE + 1)
    except OSError:
        raise Invalid("cannot read submission") from None
    if len(data) > MAX_SOURCE:
        raise Invalid("submission exceeds 1 MiB")
    return data


def split_reference(reference):
    lines = reference.splitlines(keepends=True)
    if lines.count(START) != 1 or lines.count(END) != 1:
        raise InfrastructureError("reference markers are not unique")
    first, last = lines.index(START), lines.index(END)
    if first >= last:
        raise InfrastructureError("reference markers are out of order")
    return b"".join(lines[:first + 1]), b"".join(lines[last:])


def check_bytes(source, reference):
    prefix, suffix = split_reference(reference)
    if (len(source) < len(prefix) + len(suffix)
            or not source.startswith(prefix) or not source.endswith(suffix)):
        raise Invalid("code outside EVOLVE block differs from reference")


def check_structure(source, reference):
    """Run only in the disposable, resource-limited syntax-check process."""
    check_bytes(source, reference)
    prefix, suffix = split_reference(reference)
    try:
        # Compilation catches semantic SyntaxErrors that ast.parse alone misses.
        compile(source, "initial_program.py", "exec", dont_inherit=True)
        actual = ast.parse(source)
        expected = ast.parse(reference)
    except (SyntaxError, ValueError, TypeError, RecursionError, MemoryError):
        raise Invalid("submission does not compile") from None
    start_line = prefix.count(b"\n")
    actual_end = source[:-len(suffix)].count(b"\n") + 1
    expected_end = reference[:-len(suffix)].count(b"\n") + 1

    def outside(tree, end_line):
        result = []
        for node in tree.body:
            # Decorators are not included in FunctionDef.lineno.
            first = min([node.lineno] + [x.lineno for x in
                        getattr(node, "decorator_list", [])])
            last = node.end_lineno
            if last <= start_line or first >= end_line:
                result.append(ast.dump(node, include_attributes=False))
            elif first <= start_line or last >= end_line:
                raise Invalid("EVOLVE block crosses a fixed-code boundary")
        return result
    if outside(actual, actual_end) != outside(expected, expected_end):
        raise Invalid("EVOLVE block changes the fixed wrapper's structure")


def trusted_limits():
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2,) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, (15, 15))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def trusted_child(mode, request):
    try:
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(Path(__file__).resolve()), mode],
            input=json.dumps(request).encode(), stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, env=clean_env(), cwd="/",
            timeout=20, preexec_fn=trusted_limits,
        )
    except subprocess.TimeoutExpired:
        if mode == "--validate":
            raise Invalid("compilation exceeded validation budget") from None
        raise InfrastructureError("trusted scoring process timed out") from None
    if result.returncode or len(result.stdout) > MAX_RESULT:
        if mode == "--validate":
            raise Invalid("compilation failed or exceeded validation resources")
        raise InfrastructureError("trusted scoring process failed")
    try:
        return json.loads(result.stdout)
    except (ValueError, RecursionError):
        raise InfrastructureError("malformed trusted worker response") from None


def load_workloads(spec):
    # The input is trusted, but evaluating only literals avoids sys.path effects.
    tree = ast.parse((spec / "workloads.py").read_bytes())
    values = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id.startswith("WORKLOAD_"):
                    values[target.id] = ast.literal_eval(node.value)
    workloads = [values[f"WORKLOAD_{i}"] for i in range(1, 4)]
    if any(len(json.loads(w)) != 100 for w in workloads):
        raise InfrastructureError("reference workloads must have 100 transactions")
    return workloads


def relabel(workloads, rng=None):
    rng = rng or secrets.SystemRandom()
    result = []
    for workload in workloads:
        transactions = list(json.loads(workload).values())
        keys = sorted({op.split("-")[1] for txn in transactions
                       for op in txn.split(" ") if op != "*"}, key=int)
        labels = keys.copy()
        rng.shuffle(labels)
        mapping = dict(zip(keys, labels))
        rng.shuffle(transactions)
        renamed = {}
        for i, txn in enumerate(transactions):
            renamed[f"txn{i}"] = " ".join(
                "*" if op == "*" else op.split("-")[0] + "-" + mapping[op.split("-")[1]]
                for op in txn.split(" "))
        result.append(json.dumps(renamed, separators=(",", ":")))
    return result


def validate_schedules(schedules):
    if type(schedules) is not list or len(schedules) != 3:
        raise Invalid("expected exactly three schedules")
    for i, schedule in enumerate(schedules, 1):
        if type(schedule) is not list or len(schedule) != 100:
            raise Invalid(f"workload {i}: schedule must have 100 indices")
        if any(type(index) is not int for index in schedule):
            raise Invalid(f"workload {i}: indices must be integers (not bools)")
        if sorted(schedule) != list(range(100)):
            raise Invalid(f"workload {i}: schedule is not a permutation of 0..99")
    return schedules


def parse_result(data):
    def pairs(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError("duplicate key")
            out[key] = value
        return out
    try:
        obj = json.loads(data, object_pairs_hook=pairs,
                         parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
    except (ValueError, UnicodeError, RecursionError):
        raise Invalid("missing or malformed schedule response") from None
    if type(obj) is not dict or set(obj) != {"schedules"}:
        raise Invalid("run failed to return three schedules")
    return validate_schedules(obj["schedules"])


def recompute(spec, workloads, schedules):
    validate_schedules(schedules)
    costs = trusted_child("--score", {
        "spec": str(spec), "workloads": workloads, "schedules": schedules,
    })
    if (type(costs) is not list or len(costs) != 3
            or any(type(x) is not int or x <= 0 for x in costs)):
        raise InfrastructureError("reference simulator returned invalid costs")
    return costs


def _read_ids(text):
    out = set()
    for part in text.strip().split(","):
        if "-" in part:
            a, b = part.split("-")
            out.update(range(int(a), int(b) + 1))
        else:
            out.add(int(part))
    return out


class CoreReservation:
    """Coordinate grader instances; host scheduler must reserve physical cores."""
    def __enter__(self):
        allowed = os.sched_getaffinity(0)
        self.old_affinity = allowed
        requested = os.environ.get("TXN_CPU")
        options = [int(requested)] if requested is not None else sorted(allowed)
        lock_root = Path(tempfile.gettempdir()) / f"txn-core-locks-{os.getuid()}"
        lock_root.mkdir(mode=0o700, exist_ok=True)
        if lock_root.is_symlink() or lock_root.stat().st_uid != os.getuid():
            raise InfrastructureError("unsafe core lock directory")
        for cpu in options:
            if cpu not in allowed:
                continue
            topology = Path(f"/sys/devices/system/cpu/cpu{cpu}/topology/thread_siblings_list")
            siblings = _read_ids(topology.read_text())
            others = allowed - siblings
            if not others:
                continue
            fd = os.open(lock_root / str(min(siblings)),
                         os.O_CREAT | os.O_RDWR | os.O_CLOEXEC | os.O_NOFOLLOW, 0o600)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                os.close(fd)
                continue
            self.fd, self.cpu = fd, cpu
            os.sched_setaffinity(0, others)
            return self
        raise InfrastructureError("no available reserved physical core")

    def __exit__(self, *args):
        os.sched_setaffinity(0, self.old_affinity)
        os.close(self.fd)


class Cgroup:
    """Hard, aggregate limits: no per-process-RLIMIT substitute for memory.max."""
    def __init__(self):
        self.path = None

    def __enter__(self):
        configured = os.environ.get("TXN_CGROUP_ROOT")
        if configured:
            root = Path(configured).resolve()
        else:
            entries = Path("/proc/self/cgroup").read_text().splitlines()
            entry = next((x[3:] for x in entries if x.startswith("0::")), None)
            if entry is None:
                raise InfrastructureError("cgroup v2 is required")
            root = Path("/sys/fs/cgroup") / entry.lstrip("/")
        path = root / ("txn-run-" + secrets.token_hex(12))
        try:
            path.mkdir(mode=0o700)
            self.path = path
            # Controllers must be enabled by the host; never change a parent's
            # limits or move unrelated host processes to enable delegation.
            required = {"memory.max", "memory.swap.max", "pids.max", "cgroup.kill"}
            if not all((path / name).exists() for name in required):
                raise OSError("memory/pids controllers are not delegated")
            for name, value in {
                "memory.max": MEMORY_BYTES, "memory.swap.max": 0,
                "memory.oom.group": 1, "pids.max": 128,
            }.items():
                (path / name).write_text(str(value))
        except OSError as exc:
            self.close()
            raise InfrastructureError(
                "a writable cgroup v2 subtree with memory and pids controllers "
                "is required (TXN_CGROUP_ROOT): " + str(exc)
            ) from None
        return self

    def events(self):
        return dict((key, int(value)) for key, value in
                    (line.split() for line in (self.path / "memory.events").read_text().splitlines()))

    def close(self):
        if self.path is not None:
            if (self.path / "cgroup.kill").exists():
                (self.path / "cgroup.kill").write_text("1")
            for _ in range(100):
                try:
                    self.path.rmdir()
                    self.path = None
                    return
                except OSError:
                    time.sleep(0.01)
            raise InfrastructureError("cannot remove run cgroup")

    def __exit__(self, *args):
        self.close()


def runtime_mounts():
    # This is trusted environment discovery, never derived from a submission.
    import sysconfig
    import importlib.util
    np_spec = importlib.util.find_spec("numpy")
    if np_spec is None:
        raise InfrastructureError("numpy must be installed in the evaluator's Python")
    paths = {"/lib", "/lib64", "/usr/lib", "/usr/lib64",
             sysconfig.get_path("stdlib"), sysconfig.get_path("platstdlib"),
             sysconfig.get_config_var("LIBDIR"),
             str(Path(np_spec.origin).parent.parent),
             sys.executable, os.path.realpath(sys.executable)}
    # Remove redundant children only when parent is a directory, not a symlink.
    paths = sorted({str(Path(p).absolute()) for p in paths if p and Path(p).exists()},
                   key=lambda p: (len(Path(p).parts), p))
    selected = []
    for path in paths:
        if not any(path.startswith(p.rstrip("/") + "/") and Path(p).is_dir()
                   for p in selected):
            selected.append(path)
    return selected


def run_candidate(source, spec, workloads, cpu, *, timeout=RUN_SECONDS):
    with tempfile.TemporaryDirectory(prefix="txn-grade-") as temp, Cgroup() as cgroup:
        stage = Path(temp)
        task = stage / "task"
        task.mkdir()
        (task / "initial_program.py").write_bytes(source)
        (task / "txn_simulator.py").write_bytes((spec / "txn_simulator.py").read_bytes())
        (task / "workloads.py").write_text("\n".join(
            f"WORKLOAD_{i} = {w!r}" for i, w in enumerate(workloads, 1)) + "\n")
        (task / "worker.py").write_bytes((HERE / "worker.py").read_bytes())
        root = stage / "root"
        root.mkdir()
        config = {
            "task": str(task), "root": str(root), "cgroup": str(cgroup.path),
            "cpu": cpu, "mounts": runtime_mounts(), "python": sys.executable,
        }
        for runtime in config["mounts"]:
            if spec.is_relative_to(Path(runtime).resolve()):
                raise InfrastructureError("TXN_SPEC must be outside the mounted Python runtime")
        config_path = stage / "config.json"
        config_path.write_text(json.dumps(config))
        result_r, result_w = os.pipe2(os.O_CLOEXEC)
        status_r, status_w = os.pipe2(os.O_CLOEXEC)
        proc = None
        try:
            proc = subprocess.Popen(
                [sys.executable, "-I", "-B", str(HERE / "sandbox.py"),
                 str(config_path), str(result_w), str(status_w)],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                env=clean_env(), cwd="/", close_fds=True,
                pass_fds=(result_w, status_w), start_new_session=True,
            )
            os.close(result_w)
            os.close(status_w)
            result_w = status_w = -1
            data = bytearray()
            status = bytearray()
            start = None
            setup_deadline = time.monotonic() + 20
            with selectors.DefaultSelector() as selector:
                for fd, label in ((result_r, "result"), (status_r, "status")):
                    os.set_blocking(fd, False)
                    selector.register(fd, selectors.EVENT_READ, label)
                while True:
                    now = time.monotonic()
                    if start is None and now > setup_deadline:
                        raise InfrastructureError("sandbox setup timed out")
                    if start is not None and now - start > timeout:
                        raise Invalid("run exceeded 600-second wall-clock limit")
                    for key, _ in selector.select(0.02):
                        chunk = os.read(key.fd, 4096)
                        if not chunk:
                            selector.unregister(key.fd)
                            continue
                        if key.data == "status":
                            status.extend(chunk)
                            if len(status) > 4096:
                                raise InfrastructureError("invalid sandbox status")
                            if b"\n" in status and start is None:
                                first_line = bytes(status).split(b"\n", 1)[0]
                                if first_line.startswith(b"READY "):
                                    start = float(first_line[6:])
                        else:
                            data.extend(chunk)
                            if len(data) > MAX_RESULT:
                                raise Invalid("schedule response exceeds 16 KiB")
                    rc = proc.poll()
                    if rc is not None and not selector.get_map():
                        break
            if start is None:
                message = status.decode("utf-8", errors="replace").strip()
                raise InfrastructureError("sandbox setup failed: " + message[:500])
            seconds = time.monotonic() - start
            if seconds > timeout:
                raise Invalid("run exceeded 600-second wall-clock limit")
            events = cgroup.events()
            if events.get("oom", 0) or events.get("oom_kill", 0):
                raise Invalid("run exceeded 4 GiB memory limit")
            if rc:
                raise Invalid("run crashed or failed to return valid schedules")
            return parse_result(bytes(data)), seconds
        finally:
            # cgroup.kill covers double forks, new sessions and surviving threads.
            if cgroup.path is not None:
                (cgroup.path / "cgroup.kill").write_text("1")
            if proc is not None:
                if proc.poll() is None:
                    proc.kill()
                proc.wait(timeout=5)
            for fd in (result_r, result_w, status_r, status_w):
                if fd != -1:
                    os.close(fd)


def aggregate(official, renamed):
    totals = [run["total_makespan"] for run in official]
    worst = max(totals)
    ratio = renamed["total_makespan"] / worst
    return worst, {
        "mean_total_makespan": sum(totals) / 3,
        "best_total_makespan": min(totals),
        "official_runs": official,
        "relabeled_run": renamed,
        "relabeled_to_official_ratio": ratio,
    }


def evaluate(candidate_path, spec):
    reference = (spec / "initial_program.py").read_bytes()
    source = read_candidate(candidate_path)
    check_bytes(source, reference)
    checked = trusted_child("--validate", {
        "source": source.hex(), "reference": reference.hex(),
    })
    if checked is not True:
        raise Invalid(str(checked))
    workloads = load_workloads(spec)
    official = []
    with CoreReservation() as core:
        for i in range(3):
            try:
                schedules, seconds = run_candidate(source, spec, workloads, core.cpu)
                costs = recompute(spec, workloads, schedules)
            except Invalid as exc:
                raise Invalid(f"official run {i + 1}: {exc}",
                              {"official_runs": official, "failed_run": i + 1}) from None
            official.append({"total_makespan": sum(costs),
                             "per_workload_makespans": costs, "seconds": round(seconds, 6)})
        renamed_workloads = relabel(workloads)
        try:
            schedules, seconds = run_candidate(source, spec, renamed_workloads, core.cpu)
            costs = recompute(spec, renamed_workloads, schedules)
        except Invalid as exc:
            raise Invalid(f"relabeled run: {exc}",
                          {"official_runs": official, "failed_run": "relabeled"}) from None
        renamed = {"total_makespan": sum(costs),
                   "per_workload_makespans": costs, "seconds": round(seconds, 6)}
    worst, details = aggregate(official, renamed)
    # Exact integer arithmetic includes equality at 1.10, without float epsilon.
    if renamed["total_makespan"] * 10 > worst * 11:
        return {"valid": False, "total_makespan": None, "score": None,
                "reason": "relabeled total exceeds 1.10 times worst official total",
                "details": details}
    return {"valid": True, "total_makespan": worst, "score": 1_000_000 / (1 + worst),
            "reason": "ok", "details": details}


def internal_main(mode):
    request = json.load(sys.stdin)
    if mode == "--validate":
        try:
            check_structure(bytes.fromhex(request["source"]), bytes.fromhex(request["reference"]))
            result = True
        except Invalid as exc:
            result = str(exc)
    else:
        validate_schedules(request["schedules"])
        spec = Path(request["spec"])
        namespace = {"__name__": "trusted_txn_simulator"}
        with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink):
            exec(compile((spec / "txn_simulator.py").read_bytes(),
                         str(spec / "txn_simulator.py"), "exec"), namespace)
            result = [namespace["Workload"](workload).get_opt_seq_cost(schedule)
                      for workload, schedule in zip(request["workloads"], request["schedules"])]
    print(json.dumps(result, allow_nan=False))


def main():
    if len(sys.argv) == 2 and sys.argv[1] in {"--validate", "--score"}:
        internal_main(sys.argv[1])
        return 0
    code = 0
    try:
        if len(sys.argv) != 2:
            raise Invalid("usage: python3 evaluator.py /path/to/initial_program.py")
        location = os.environ.get("TXN_SPEC")
        if not location:
            raise InfrastructureError("TXN_SPEC must name the read-only original task directory")
        result = evaluate(sys.argv[1], Path(location).resolve())
    except Invalid as exc:
        result = {"valid": False, "total_makespan": None, "score": None, "reason": str(exc)}
        if exc.details is not None:
            result["details"] = exc.details
    except Exception as exc:
        code = 1
        result = {"valid": False, "total_makespan": None, "score": None,
                  "reason": "evaluator infrastructure error: " + str(exc)[:900]}
    print(json.dumps(result, separators=(",", ":"), allow_nan=False), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
