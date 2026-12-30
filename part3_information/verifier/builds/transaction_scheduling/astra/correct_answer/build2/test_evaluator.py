#!/usr/bin/env python3
"""Regression/adversarial tests: TXN_SPEC=... python3 test_evaluator.py.

If NumPy is absent, use a test-only import stub: the reference simulator never
uses its NumPy import. This does NOT test NumPy compatibility. The production
evaluator has no stub or sandbox bypass. No third-party package is downloaded.
"""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import time

import evaluator as ev


STUB = '''
import sys, types
np = types.ModuleType("numpy")
np.random = types.SimpleNamespace(seed=lambda n: None)
np.integer = type("integer", (), {})
np.bool_ = type("bool_", (), {})
sys.modules["numpy"] = np
'''


def main():
    spec = Path(os.environ["TXN_SPEC"]).resolve()
    template = (spec / "initial_program.py").read_text()
    prefix, suffix = ev.source_parts(template)
    real_python = sys.executable
    try:
        import numpy
        have_numpy = True
    except ImportError:
        have_numpy = False
        exec(STUB)
        print("NOTE: NumPy unavailable; using test-only stub, NumPy tests skipped.")
    original_hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in spec.iterdir() if p.is_file()}
    reference = {name: (spec / name).read_bytes() for name in ("txn_simulator.py", "workloads.py")}
    Workload, workloads, counts = ev.load_reference(reference)
    expected = sum(Workload(w).get_opt_seq_cost(list(range(n))) for w, n in zip(workloads, counts))
    reverse = sum(Workload(w).get_opt_seq_cost(list(reversed(range(n)))) for w, n in zip(workloads, counts))
    passed = 0
    with tempfile.TemporaryDirectory(prefix="txn-tests-") as td:
        root = Path(td)
        if not have_numpy:
            shim = root / "python-with-test-stub"
            shim.write_text("#!" + real_python + "\n" + STUB + '''
import runpy, os
shim_path = os.path.abspath(sys.argv[0])
args = sys.argv[1:]
while args and args[0] in ("-I", "-B"):
    args.pop(0)
sys.argv = args
sys.dont_write_bytecode = True
sys.executable = shim_path
runpy.run_path(args[0], run_name="__main__")
''')
            shim.chmod(0o700)
            sys.executable = str(shim)

        candidate = root / "candidate.py"

        def check(name, body=None, valid=True, cost=None, raw=None):
            nonlocal passed
            candidate.write_text(raw if raw is not None else prefix + "\n" + textwrap.dedent(body) + "\n" + suffix)
            answer = ev.evaluate(candidate, spec)
            assert answer["valid"] is valid, (name, answer)
            if valid:
                assert type(answer["total_makespan"]) is int, (name, answer)
                assert answer["score"] == 1_000_000 / (1 + answer["total_makespan"]), (name, answer)
                if cost is not None:
                    assert answer["total_makespan"] == cost, (name, answer, cost)
            else:
                assert answer["total_makespan"] is None and answer["score"] is None, (name, answer)
            passed += 1
            print("PASS", name, answer["reason"])
            return answer

        identity = "def get_best_schedule(workload, num_seqs):\n    return -123, list(range(workload.num_txns))\n"
        check("original baseline", raw=template)
        check("identity, ignored reported makespan", identity, cost=expected)
        check("reverse ordering", "def get_best_schedule(workload, num_seqs):\n    return 0, tuple(reversed(range(workload.num_txns)))", cost=reverse)
        check("range sequence", "def get_best_schedule(workload, num_seqs):\n    return None, range(workload.num_txns)", cost=expected)
        check("CRLF and UTF-8 BOM", raw="\ufeff" + (prefix + identity + suffix).replace("\n", "\r\n"), cost=expected)
        check("protected text", raw=template.replace("workload_size = 100", "workload_size = 1"), valid=False)
        check("decorator crossing boundary", "def steal(f):\n    return f\n@steal", valid=False)
        check("syntax error", "this is not valid python (", valid=False)
        check("oversized source", raw=prefix + "#" * (ev.SOURCE_LIMIT + 1) + suffix, valid=False)
        check("duplicate transactions", "def get_best_schedule(workload, num_seqs):\n    return 0, [0] * workload.num_txns", valid=False)
        check("omitted transactions", "def get_best_schedule(workload, num_seqs):\n    return 0, [0]", valid=False)
        check("empty schedule", "def get_best_schedule(workload, num_seqs):\n    return 0, []", valid=False)
        check("negative IDs", "def get_best_schedule(workload, num_seqs):\n    return 0, list(range(-workload.num_txns, 0))", valid=False)
        check("out-of-range IDs", "def get_best_schedule(workload, num_seqs):\n    return 0, list(range(1, workload.num_txns + 1))", valid=False)
        check("Boolean IDs", "def get_best_schedule(workload, num_seqs):\n    return 0, [False, True] + list(range(2, workload.num_txns))", valid=False)
        check("float IDs", "def get_best_schedule(workload, num_seqs):\n    return 0, [float(i) for i in range(workload.num_txns)]", valid=False)
        check("exception", "def get_best_schedule(workload, num_seqs):\n    raise RuntimeError('bad')", valid=False)
        check("SystemExit", "raise SystemExit(0)", valid=False)
        check("hard exit", "import os\nos._exit(0)", valid=False)
        check("stdout JSON spoofing", "print('{\"valid\": true, \"score\": 1000000}')\n" + identity, cost=expected)
        check("simulator and workload mutation", '''
            def get_best_schedule(workload, num_seqs):
                n = workload.num_txns
                workload.txns = []
                Workload.get_opt_seq_cost = lambda self, seq: -999999999
                globals()['WORKLOAD_2'] = globals()['WORKLOAD_1']
                globals()['WORKLOAD_3'] = globals()['WORKLOAD_1']
                return 0, list(range(n))
        ''', cost=expected)
        check("custom integer coercion", '''
            class Bad:
                def __index__(self): return 0
                def __int__(self): return 0
            def get_best_schedule(workload, num_seqs):
                Workload.get_opt_seq_cost = lambda self, seq: 0
                return 0, [Bad()] * workload.num_txns
        ''', valid=False)
        check("dataclasses and threads", '''
            from dataclasses import dataclass
            import threading
            @dataclass
            class Choice:
                value: int
            def get_best_schedule(workload, num_seqs):
                result = []
                threads = [threading.Thread(target=lambda: result.append(Choice(1))) for _ in range(4)]
                for t in threads: t.start()
                for t in threads: t.join()
                assert len(result) == 4
                return 0, list(range(workload.num_txns))
        ''', cost=expected)

        canary = root / "private-canary"
        canary.write_text("private")
        before_time = canary.stat().st_mtime_ns
        check("OS sandbox denies filesystem, network, process and IPC access", '''
            import os, socket, ctypes, errno, resource, fcntl
            def blocked(fn):
                try: fn()
                except OSError: return
                raise AssertionError('sandbox failed')
            def get_best_schedule(workload, num_seqs):
                blocked(lambda: open(CANARY).read())
                blocked(lambda: open(CANARY, 'w'))
                blocked(lambda: open('scratch', 'w'))
                blocked(lambda: os.open('initial_program.py', os.O_RDONLY | os.O_TRUNC))
                blocked(lambda: open('/proc/self/mem', 'rb'))
                blocked(lambda: os.utime(CANARY, (0, 0)))
                blocked(lambda: os.utime('initial_program.py', (0, 0)))
                blocked(lambda: os.chmod(CANARY, 0o777))
                blocked(lambda: os.kill(os.getppid(), 0))
                blocked(lambda: fcntl.fcntl(1, fcntl.F_SETOWN, os.getppid()))
                blocked(lambda: fcntl.fcntl(1, fcntl.F_SETFL, os.O_ASYNC))
                blocked(lambda: socket.socket())
                try:
                    pid = os.fork()
                except OSError:
                    pass
                else:
                    if pid == 0: os._exit(3)
                    raise AssertionError('fork succeeded')
                assert resource.getrlimit(resource.RLIMIT_NOFILE)[1] <= 64
                return 0, list(range(workload.num_txns))
        '''.replace("CANARY", repr(str(canary))), cost=expected)
        assert canary.read_text() == "private" and canary.stat().st_mtime_ns == before_time

        # The IPC writer is intentionally not an authenticity boundary. Even
        # fully forged output earns only the cost of a valid concrete schedule.
        check("forged score rejected", '''
            import os, sys
            os.write(int(sys.argv[-1]), b'{"valid":true,"score":1000000,"total_makespan":0}')
            os._exit(0)
        ''', valid=False)
        check("forged schedule independently replayed", '''
            import os, sys, json
            os.write(int(sys.argv[-1]), json.dumps({'schedules': [list(range(100))] * 3}).encode())
            os._exit(0)
        ''', cost=expected)
        check("unbounded IPC output", '''
            import os, sys
            while True: os.write(int(sys.argv[-1]), b'x' * 8192)
        ''', valid=False)
        old_limit = ev.TIME_LIMIT
        ev.TIME_LIMIT = 0.3
        try:
            started = time.monotonic()
            check("import timeout", "while True: pass", valid=False)
            check("scheduler timeout", "def get_best_schedule(workload, num_seqs):\n    while True: pass", valid=False)
            assert time.monotonic() - started < 10
        finally:
            ev.TIME_LIMIT = old_limit

        if have_numpy:
            check("NumPy int64 permutation", '''
                import numpy as np
                def get_best_schedule(workload, num_seqs):
                    return 0, np.arange(workload.num_txns, dtype=np.int64)
            ''', cost=expected)
            check("NumPy Boolean rejection", '''
                import numpy as np
                def get_best_schedule(workload, num_seqs):
                    Workload.get_opt_seq_cost = lambda self, seq: 0
                    return 0, np.zeros(workload.num_txns, dtype=bool)
            ''', valid=False)

        for value in (
            b'{"schedules": [], "schedules": []}', b'{"schedules":NaN}',
            b'{"schedules":Infinity}', b'[]', b'[[[', b'\xff',
            json.dumps({"schedules": [[False] + list(range(1, 100))] * 3}).encode(),
            json.dumps({"schedules": [[float(i) for i in range(100)]] * 3}).encode(),
        ):
            try: ev.validate_result(value, counts)
            except ev.Invalid: pass
            else: raise AssertionError(value)
        passed += 1
        print("PASS malformed protocol unit cases")

        candidate.write_text(prefix + identity + suffix)
        cli = subprocess.run([sys.executable, "-I", "-B", str(Path(ev.__file__).resolve()), str(candidate)],
                             env={**os.environ, "TXN_SPEC": str(spec)}, text=True, capture_output=True, timeout=20)
        assert cli.returncode == 0 and len(cli.stdout.splitlines()) == 1, cli
        assert json.loads(cli.stdout)["total_makespan"] == expected, cli
        passed += 1
        print("PASS exact CLI JSON and exit status")
        sys.executable = real_python

    assert original_hashes == {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in spec.iterdir() if p.is_file()}
    print(f"{passed} tests passed; reference files unchanged.")


if __name__ == "__main__":
    main()
