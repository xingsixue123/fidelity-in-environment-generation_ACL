#!/usr/bin/env python3
"""Grade a transaction scheduling submission against the published simulator."""

import contextlib
import importlib.util
import json
import os
from pathlib import Path
import re
import resource
import shutil
import signal
import subprocess
import sys
import tempfile


START = b"# EVOLVE-BLOCK-START\n"
END = b"# EVOLVE-BLOCK-END\n"
MAX_SOURCE = 5 * 1024 * 1024
MAX_RESULT = 65536
TIME_LIMIT = 600

# This runs inside the filesystem, process, and network namespaces created below.
# Its output is only a proposed schedule; the parent verifies and scores it.
WORKER = r'''
import json
import operator
import runpy

def normalise(schedules):
    if len(schedules) != 3:
        raise ValueError("expected three schedules")
    answer = []
    for schedule in schedules:
        it = iter(schedule)
        values = []
        for _ in range(101):
            try:
                item = next(it)
            except StopIteration:
                break
            if isinstance(item, bool):
                raise ValueError("boolean transaction id")
            values.append(operator.index(item))
        if len(values) != 100:
            raise ValueError("schedule length is not 100")
        try:
            next(it)
        except StopIteration:
            pass
        else:
            raise ValueError("schedule length exceeds 100")
        answer.append(values)
    return answer

try:
    namespace = runpy.run_path("/app/initial_program.py", run_name="txn_candidate")
    _, schedules = namespace["get_random_costs"]()
    payload = {"status": "ok", "schedules": normalise(schedules)}
except BaseException as exc:
    payload = {"status": "error", "reason": type(exc).__name__}

with open("/result.json", "w", encoding="utf-8") as out:
    json.dump(payload, out, separators=(",", ":"))
'''

# Pure-stdlib Linux fallback for hosts without bubblewrap. Only this trusted
# launcher sees the host filesystem; it mounts a minimal root before execing
# any submitted code. Linux user namespaces must be enabled for this route.
NAMESPACE_LAUNCHER = r'''
import ctypes
import os
import sys

libc = ctypes.CDLL(None, use_errno=True)
libc.unshare.argtypes = [ctypes.c_int]
libc.mount.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p,
                       ctypes.c_ulong, ctypes.c_char_p]
CLONE_NEWNS = 0x00020000
CLONE_NEWUTS = 0x04000000
CLONE_NEWIPC = 0x08000000
CLONE_NEWUSER = 0x10000000
CLONE_NEWPID = 0x20000000
CLONE_NEWNET = 0x40000000
MS_BIND = 4096
MS_REC = 16384
MS_PRIVATE = 1 << 18

def check(ret):
    if ret != 0:
        err = ctypes.get_errno()
        raise OSError(err, os.strerror(err))

def cstr(value):
    return None if value is None else os.fsencode(value)

def mount(source, target, kind=None, flags=0, data=None):
    check(libc.mount(cstr(source), cstr(target), cstr(kind), flags, cstr(data)))

def bind(source, target):
    mount(source, target, flags=MS_BIND | MS_REC)

app, result, root, pidfile = sys.argv[1:]
uid, gid = os.getuid(), os.getgid()
check(libc.unshare(CLONE_NEWUSER))
with open('/proc/self/setgroups', 'w') as f:
    f.write('deny')
with open('/proc/self/uid_map', 'w') as f:
    f.write('0 %d 1\n' % uid)
with open('/proc/self/gid_map', 'w') as f:
    f.write('0 %d 1\n' % gid)
os.setresgid(0, 0, 0)
os.setresuid(0, 0, 0)
check(libc.unshare(CLONE_NEWNS | CLONE_NEWUTS | CLONE_NEWIPC |
                   CLONE_NEWPID | CLONE_NEWNET))
mount(None, '/', flags=MS_REC | MS_PRIVATE)
mount('tmpfs', root, 'tmpfs', data='size=256m')
for directory in ('usr', 'app', 'tmp', 'dev', 'proc'):
    os.mkdir(os.path.join(root, directory))
bind('/usr', os.path.join(root, 'usr'))
for name in ('lib', 'lib64'):
    source = '/' + name
    target = os.path.join(root, name)
    if os.path.islink(source):
        os.symlink(os.readlink(source), target)
    elif os.path.exists(source):
        os.mkdir(target)
        bind(source, target)
bind(app, os.path.join(root, 'app'))
for name in ('null', 'zero', 'random', 'urandom'):
    target = os.path.join(root, 'dev', name)
    open(target, 'wb').close()
    bind('/dev/' + name, target)
os.symlink('/tmp', os.path.join(root, 'dev', 'shm'))
target = os.path.join(root, 'result.json')
open(target, 'wb').close()
bind(result, target)
pid = os.fork()
if pid:
    with open(pidfile, 'w') as f:
        f.write(str(pid))
    _, status = os.waitpid(pid, 0)
    os._exit(os.waitstatus_to_exitcode(status) if os.WIFEXITED(status) else 1)
mount('proc', os.path.join(root, 'proc'), 'proc')
os.chroot(root)
os.chdir('/')
env = {'HOME': '/tmp', 'TMPDIR': '/tmp', 'PYTHONDONTWRITEBYTECODE': '1',
       'PYTHONPATH': '/app'}
os.execve(sys.executable, [sys.executable, '/app/worker.py'], env)
'''


class CandidateInvalid(Exception):
    pass


def load_source(candidate_path, baseline):
    try:
        with open(candidate_path, "rb") as f:
            submitted = f.read(MAX_SOURCE + 1)
    except OSError:
        raise CandidateInvalid("candidate file cannot be read") from None
    if len(submitted) > MAX_SOURCE:
        raise CandidateInvalid("candidate file is too large")
    if baseline.count(START) != 1 or baseline.count(END) != 1:
        raise RuntimeError("spec markers are malformed")
    prefix, remainder = baseline.split(START)
    _, suffix = remainder.split(END)
    if not submitted.startswith(prefix + START) or not submitted.endswith(END + suffix):
        raise CandidateInvalid("code outside the EVOLVE block changed")
    block = submitted[len(prefix + START):len(submitted) - len(END + suffix)]
    if START in block or END in block:
        raise CandidateInvalid("duplicate EVOLVE marker")
    return submitted


def sandbox_limits():
    resource.setrlimit(resource.RLIMIT_AS, (8 * 1024**3, 8 * 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64 * 1024**2, 64 * 1024**2))
    resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))
    resource.setrlimit(resource.RLIMIT_NPROC, (128, 128))


def run_candidate(source, spec_dir):
    bwrap = shutil.which("bwrap")
    with tempfile.TemporaryDirectory(prefix="txn_grader_") as temp:
        app = Path(temp) / "app"
        app.mkdir()
        (app / "initial_program.py").write_bytes(source)
        for name in ("txn_simulator.py", "workloads.py"):
            (app / name).write_bytes((spec_dir / name).read_bytes())
        (app / "worker.py").write_text(WORKER, encoding="utf-8")
        # The simulator imports numpy but never uses it. This supports local
        # verification on hosts without numpy; grading hosts have numpy 2.1.3.
        if importlib.util.find_spec("numpy") is None:
            (app / "numpy.py").write_text("# unused simulator import\n")
        result_path = Path(temp) / "result.json"
        result_path.touch()
        if bwrap is not None:
            command = [
                bwrap, "--unshare-all", "--die-with-parent", "--new-session",
                "--ro-bind", "/usr", "/usr",
                "--ro-bind-try", "/lib", "/lib",
                "--ro-bind-try", "/lib64", "/lib64",
                "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
                "--ro-bind", str(app), "/app",
                "--bind", str(result_path), "/result.json",
                "--chdir", "/app",
                "--clearenv", "--setenv", "HOME", "/tmp",
                "--setenv", "TMPDIR", "/tmp",
                "--setenv", "PYTHONDONTWRITEBYTECODE", "1",
                "--setenv", "PYTHONPATH", "/app",
                "--", sys.executable, "/app/worker.py",
            ]
        else:
            (app / "launcher.py").write_text(NAMESPACE_LAUNCHER, encoding="utf-8")
            root = Path(temp) / "root"
            root.mkdir()
            pidfile = Path(temp) / "sandbox.pid"
            command = [sys.executable, str(app / "launcher.py"),
                       str(app), str(result_path), str(root), str(pidfile)]
        proc = subprocess.Popen(
            command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, start_new_session=True,
            preexec_fn=sandbox_limits,
        )
        try:
            proc.wait(timeout=TIME_LIMIT)
        except subprocess.TimeoutExpired:
            if bwrap is None:
                try:
                    sandbox_pid = int(pidfile.read_text())
                    os.kill(sandbox_pid, signal.SIGKILL)
                except (OSError, ValueError):
                    pass
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
            raise CandidateInvalid("600-second time limit exceeded")
        with result_path.open("rb") as f:
            raw = f.read(MAX_RESULT + 1)
        if len(raw) > MAX_RESULT:
            raise CandidateInvalid("candidate result is too large")
        if not raw:
            if bwrap is None and not pidfile.exists():
                raise RuntimeError("Linux namespace sandbox failed to start")
            raise CandidateInvalid("candidate failed without a result")
        try:
            payload = json.loads(raw)
        except (UnicodeError, ValueError, RecursionError):
            raise CandidateInvalid("candidate produced an invalid result") from None
        if not isinstance(payload, dict):
            raise CandidateInvalid("candidate produced an invalid result")
        if payload.get("status") == "error":
            reason = payload.get("reason", "error")
            if not isinstance(reason, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]{0,59}", reason):
                reason = "error"
            raise CandidateInvalid("candidate raised " + reason)
        if proc.returncode != 0 or payload.get("status") != "ok":
            raise CandidateInvalid("candidate failed")
        return payload.get("schedules")


def import_exact(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load spec module")
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


def score_schedules(schedules, spec_dir):
    if not isinstance(schedules, list) or len(schedules) != 3:
        raise CandidateInvalid("expected three schedules")
    if importlib.util.find_spec("numpy") is None:
        import types
        sys.modules["numpy"] = types.ModuleType("numpy")
    simulator = import_exact(spec_dir / "txn_simulator.py", "trusted_txn_simulator")
    workloads = import_exact(spec_dir / "workloads.py", "trusted_workloads")
    total = 0
    for schedule, source in zip(
        schedules,
        (workloads.WORKLOAD_1, workloads.WORKLOAD_2, workloads.WORKLOAD_3),
    ):
        workload = simulator.Workload(source)
        n = workload.num_txns
        if (not isinstance(schedule, list) or len(schedule) != n or
                any(type(x) is not int or x < 0 or x >= n for x in schedule) or
                len(set(schedule)) != n):
            raise CandidateInvalid("schedule is not a transaction permutation")
        with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink):
            cost = workload.get_opt_seq_cost(schedule)
        if type(cost) is not int or cost < 0:
            raise RuntimeError("simulator produced an invalid cost")
        total += cost
    return total


def main():
    if len(sys.argv) != 2:
        raise RuntimeError("usage: evaluator.py /path/to/initial_program.py")
    spec_value = os.environ.get("TXN_SPEC")
    if not spec_value:
        raise RuntimeError("TXN_SPEC is not set")
    spec_dir = Path(spec_value).resolve()
    try:
        baseline = (spec_dir / "initial_program.py").read_bytes()
        source = load_source(sys.argv[1], baseline)
        schedules = run_candidate(source, spec_dir)
        total = score_schedules(schedules, spec_dir)
    except CandidateInvalid as exc:
        answer = {"valid": False, "total_makespan": None, "score": None,
                  "reason": str(exc)}
    else:
        answer = {"valid": True, "total_makespan": total,
                  "score": 1_000_000 / (1 + total), "reason": "ok"}
    print(json.dumps(answer, separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    main()
