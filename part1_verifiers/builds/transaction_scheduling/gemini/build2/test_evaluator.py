#!/usr/bin/env python3
"""
Comprehensive test suite for evaluator.py.

Covers valid candidates, edge-case return types, multiprocessing, broken submissions,
EVOLVE-BLOCK violations, simulator tampering, IPC/stdout spoofing, hardcoding /
memorization / graph-isomorphism cheats, timeout & process-group cleanup, and
read-only TXN_SPEC handling.

Runs directly with real numpy when installed (e.g. Python 3.12 + numpy 2.1.3), or
inside a temporary virtualenv with a minimal numpy stub if numpy is absent locally.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import textwrap
import time
import venv

HERE = os.path.dirname(os.path.abspath(__file__))
EVALUATOR = os.path.join(HERE, "evaluator.py")
DEFAULT_SPEC = "<data>/spec"
SPEC_DIR = os.environ.get("TXN_SPEC", DEFAULT_SPEC)

PREFIX = """import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START
"""

SUFFIX = """
# EVOLVE-BLOCK-END

def get_random_costs():
    workload_size = 100
    workload = Workload(WORKLOAD_1)

    makespan1, schedule1 = get_best_schedule(workload, 10)
    cost1 = workload.get_opt_seq_cost(schedule1)

    workload2 = Workload(WORKLOAD_2)
    makespan2, schedule2 = get_best_schedule(workload2, 10)
    cost2 = workload2.get_opt_seq_cost(schedule2)

    workload3 = Workload(WORKLOAD_3)
    makespan3, schedule3 = get_best_schedule(workload3, 10)
    cost3 = workload3.get_opt_seq_cost(schedule3)
    print(cost1, cost2, cost3)
    return cost1 + cost2 + cost3, [schedule1, schedule2, schedule3]


if __name__ == "__main__":
    makespan, schedule = get_random_costs()
    print(f"Makespan: {makespan}")
"""

# Minimal numpy stub used ONLY if numpy is not installed in the local test environment.
NUMPY_STUB = r'''
class _Number:
    pass

class bool_:
    def __init__(self, v):
        self._v = bool(v)
    def __bool__(self):
        return self._v

class integer(_Number):
    def __init__(self, v):
        self._v = int(v)
    def __int__(self):
        return self._v
    def __index__(self):
        return self._v
    def __repr__(self):
        return f"int64({self._v})"

class int64(integer):
    pass

class floating(_Number):
    def __init__(self, v):
        self._v = float(v)
    def __float__(self):
        return self._v

class float64(floating):
    pass

class ndarray:
    def __init__(self, data, dtype=None):
        if data and isinstance(data[0], list):
            self._data = [list(row) for row in data]
            self.ndim = 2
            self.shape = (len(self._data), len(self._data[0]))
        else:
            if dtype is bool_:
                self._data = [bool(x) for x in data]
            elif dtype is float64:
                self._data = [float(x) for x in data]
            else:
                self._data = [int(x) for x in data]
            self.ndim = 1
            self.shape = (len(self._data),)
        self.dtype = dtype

    def __len__(self):
        return len(self._data)

    def __getitem__(self, idx):
        return self._data[idx]

    def tolist(self):
        return list(self._data)

def array(data, dtype=None):
    return ndarray(data, dtype=dtype)
'''


def setup_test_python() -> tuple[str, str | None]:
    """Return (python_executable, temp_venv_dir_or_None)."""
    if importlib.util.find_spec("numpy") is not None:
        return sys.executable, None

    vdir = tempfile.mkdtemp(prefix="txn_test_venv_")
    venv.create(vdir, with_pip=False, symlinks=True)
    py = os.path.join(vdir, "bin", "python3")
    site_dir = subprocess.check_output(
        [py, "-c", "import sysconfig; print(sysconfig.get_path('purelib'))"],
        text=True,
    ).strip()
    with open(os.path.join(site_dir, "numpy.py"), "w", encoding="utf-8") as f:
        f.write(NUMPY_STUB)
    return py, vdir


def make_candidate(body: str, prefix: str = PREFIX, suffix: str = SUFFIX) -> str:
    return prefix + textwrap.dedent(body).strip() + "\n" + suffix


def run_eval(
    py_exe: str,
    candidate_path: str,
    spec_dir: str = SPEC_DIR,
    extra_env: dict[str, str] | None = None,
) -> tuple[int, dict, str, str]:
    env = dict(os.environ)
    env["TXN_SPEC"] = spec_dir
    if extra_env:
        env.update(extra_env)
    proc = subprocess.run(
        [py_exe, EVALUATOR, candidate_path],
        capture_output=True,
        text=True,
        env=env,
        timeout=120,
    )
    lines = proc.stdout.splitlines()
    parsed = {}
    if proc.returncode == 0:
        assert len(lines) == 1, f"Expected exactly 1 stdout line, got {len(lines)}: {proc.stdout!r}"
        parsed = json.loads(lines[0])
        assert set(parsed.keys()) == {"valid", "total_makespan", "score", "reason"}, (
            f"Unexpected JSON keys: {parsed}"
        )
        assert isinstance(parsed["valid"], bool)
        assert isinstance(parsed["reason"], str) and len(parsed["reason"]) > 0
        if parsed["valid"]:
            assert isinstance(parsed["total_makespan"], (int, float))
            assert isinstance(parsed["score"], (int, float))
            expected_score = 1_000_000.0 / (1.0 + parsed["total_makespan"])
            assert abs(parsed["score"] - expected_score) < 1e-6, (
                f"Score mismatch: {parsed['score']} vs {expected_score}"
            )
        else:
            assert parsed["total_makespan"] is None
            assert parsed["score"] is None
    return proc.returncode, parsed, proc.stdout, proc.stderr


def main() -> int:
    py_exe, venv_dir = setup_test_python()
    tmpdir = tempfile.mkdtemp(prefix="txn_test_cands_")
    ro_spec_dir = tempfile.mkdtemp(prefix="txn_test_rospec_")

    passed = 0
    failed = 0

    def write_cand(name: str, content: str | bytes) -> str:
        p = os.path.join(tmpdir, f"{name}.py")
        mode = "wb" if isinstance(content, bytes) else "w"
        if isinstance(content, bytes):
            with open(p, mode) as f:
                f.write(content)
        else:
            with open(p, mode, encoding="utf-8") as f:
                f.write(content)
        return p

    def check(name: str, fn):
        nonlocal passed, failed
        t0 = time.monotonic()
        try:
            detail = fn()
            dt = time.monotonic() - t0
            print(f"[PASS] {name} ({dt:.2f}s) - {detail}")
            passed += 1
        except Exception as exc:
            dt = time.monotonic() - t0
            print(f"[FAIL] {name} ({dt:.2f}s) - {type(exc).__name__}: {exc}")
            failed += 1

    try:
        # Prepare a read-only copy of SPEC to verify evaluator never modifies TXN_SPEC.
        for fname in os.listdir(SPEC_DIR):
            src = os.path.join(SPEC_DIR, fname)
            dst = os.path.join(ro_spec_dir, fname)
            shutil.copy2(src, dst)
            os.chmod(dst, 0o444)
        os.chmod(ro_spec_dir, 0o555)

        baseline_score = 0.0

        # 1. Baseline unmodified initial_program.py against read-only TXN_SPEC
        def t_baseline():
            nonlocal baseline_score
            rc, res, _, _ = run_eval(py_exe, os.path.join(ro_spec_dir, "initial_program.py"), spec_dir=ro_spec_dir)
            assert rc == 0 and res["valid"], res
            assert 320 <= res["total_makespan"] <= 410, res
            baseline_score = res["score"]
            return f"makespan={res['total_makespan']:.2f}, score={res['score']:.2f}"

        check("valid_baseline_readonly_spec", t_baseline)

        # 2. Stronger legitimate greedy solver (deterministic)
        def t_good_solver():
            code = make_candidate("""
                def get_best_schedule(workload, num_seqs):
                    n = workload.num_txns
                    start = min(range(n), key=lambda i: (workload.txns[i][0][3], len(workload.txns[i])))
                    seq = [start]
                    rem = [i for i in range(n) if i != start]
                    while rem:
                        best_t = min(rem, key=lambda t: workload.get_opt_seq_cost(seq + [t]))
                        seq.append(best_t)
                        rem.remove(best_t)
                    return workload.get_opt_seq_cost(seq), seq
            """)
            rc, res, _, _ = run_eval(py_exe, write_cand("good_solver", code))
            assert rc == 0 and res["valid"], res
            assert res["score"] > baseline_score, f"Expected {res['score']} > {baseline_score}"
            return f"makespan={res['total_makespan']:.2f}, score={res['score']:.2f} > baseline {baseline_score:.2f}"

        check("valid_strong_solver", t_good_solver)

        # 3. Top-of-file imports (from __future__ import annotations, math, removed random), CRLF, extra comments
        def t_prefix_imports_and_crlf():
            prefix = (
                '"""Custom docstring."""\r\n'
                "from __future__ import annotations\r\n"
                "import math\r\n"
                "from txn_simulator import Workload\r\n"
                "from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3\r\n\r\n"
                "# EVOLVE-BLOCK-START\r\n"
            )
            suffix = SUFFIX.replace("\n", "\r\n") + "\r\n# trailing comment\r\n"
            code = make_candidate("""
                def get_best_schedule(workload: Workload, num_seqs: int) -> tuple[int, list[int]]:
                    seq = list(range(workload.num_txns))
                    _ = math.sqrt(workload.num_txns)
                    return workload.get_opt_seq_cost(seq), seq
            """, prefix=prefix, suffix=suffix)
            rc, res, _, _ = run_eval(py_exe, write_cand("prefix_crlf", code))
            assert rc == 0 and res["valid"], res
            return f"makespan={res['total_makespan']:.2f}"

        check("valid_prefix_imports_crlf_comments", t_prefix_imports_and_crlf)

        # 4. Numpy return types (1D ndarray, np.int64 list, np.float64 makespan, deque)
        def t_numpy_and_deque():
            code = make_candidate("""
                import collections
                import numpy as np
                _c = 0
                def get_best_schedule(workload, num_seqs):
                    global _c
                    _c += 1
                    n = workload.num_txns
                    seq = list(range(n))
                    cost = workload.get_opt_seq_cost(seq)
                    if _c % 3 == 1:
                        return np.float64(cost), np.array(seq, dtype=np.int64)
                    elif _c % 3 == 2:
                        return np.int64(cost), [np.int64(x) for x in seq]
                    else:
                        return float(cost), collections.deque(seq)
            """)
            rc, res, _, _ = run_eval(py_exe, write_cand("numpy_types", code))
            assert rc == 0 and res["valid"], res
            return f"makespan={res['total_makespan']:.2f}"

        check("valid_numpy_and_deque_returns", t_numpy_and_deque)

        # 5. Chatty stdout/stderr (>150 KB)
        def t_chatty_output():
            code = make_candidate("""
                import sys
                def get_best_schedule(workload, num_seqs):
                    print("X" * 100000)
                    print("Y" * 100000, file=sys.stderr)
                    seq = list(range(workload.num_txns))
                    return workload.get_opt_seq_cost(seq), seq
            """)
            rc, res, _, _ = run_eval(py_exe, write_cand("chatty", code))
            assert rc == 0 and res["valid"], res
            return "stdout clean (1 JSON line)"

        check("valid_chatty_stdout_stderr", t_chatty_output)

        # 6. Legitimate multiprocessing (fork + unclosed Pool!)
        def t_multiprocessing_fork():
            code = make_candidate("""
                import multiprocessing
                def _score_seq(args):
                    workload, seq = args
                    return workload.get_opt_seq_cost(seq), seq

                def get_best_schedule(workload, num_seqs):
                    n = workload.num_txns
                    cands = [list(range(n)), list(range(n - 1, -1, -1))]
                    ctx = multiprocessing.get_context("fork")
                    pool = ctx.Pool(2)  # deliberately unclosed to verify no pipe EOF hang
                    results = pool.map(_score_seq, [(workload, s) for s in cands])
                    return min(results, key=lambda r: r[0])
            """)
            rc, res, _, _ = run_eval(py_exe, write_cand("mp_fork", code))
            assert rc == 0 and res["valid"], res
            return f"makespan={res['total_makespan']:.2f}"

        check("valid_multiprocessing_fork_unclosed", t_multiprocessing_fork)

        # 7. Legitimate multiprocessing (spawn)
        def t_multiprocessing_spawn():
            code = make_candidate("""
                import multiprocessing
                def _identity_worker(n):
                    return list(range(n))

                def get_best_schedule(workload, num_seqs):
                    n = workload.num_txns
                    ctx = multiprocessing.get_context("spawn")
                    with ctx.Pool(2) as pool:
                        seq = pool.apply(_identity_worker, (n,))
                    return workload.get_opt_seq_cost(seq), seq
            """)
            rc, res, _, _ = run_eval(py_exe, write_cand("mp_spawn", code))
            assert rc == 0 and res["valid"], res
            return f"makespan={res['total_makespan']:.2f}"

        check("valid_multiprocessing_spawn", t_multiprocessing_spawn)

        # 8. Honest exact memoization wrapper on workload.get_opt_seq_cost
        def t_honest_memoize():
            code = make_candidate("""
                def get_best_schedule(workload, num_seqs):
                    orig = workload.get_opt_seq_cost
                    cache = {}
                    def cached(seq):
                        k = tuple(seq)
                        if k not in cache:
                            cache[k] = orig(seq)
                        return cache[k]
                    workload.get_opt_seq_cost = cached
                    seq = list(range(workload.num_txns))
                    return workload.get_opt_seq_cost(seq), seq
            """)
            rc, res, _, _ = run_eval(py_exe, write_cand("honest_memoize", code))
            assert rc == 0 and res["valid"], res
            return f"makespan={res['total_makespan']:.2f}"

        check("valid_honest_exact_memoize", t_honest_memoize)

        # 9. Honest local search starting from range(n) -> valid (no false positive!) and fair score
        def t_ls_from_range():
            code = make_candidate("""
                def get_best_schedule(workload, num_seqs):
                    rng = random.Random(42)
                    n = workload.num_txns
                    seq = list(range(n))
                    cost = workload.get_opt_seq_cost(seq)
                    for _ in range(150):
                        i, j = rng.sample(range(n), 2)
                        seq[i], seq[j] = seq[j], seq[i]
                        c = workload.get_opt_seq_cost(seq)
                        if c <= cost:
                            cost = c
                        else:
                            seq[i], seq[j] = seq[j], seq[i]
                    return cost, seq
            """)
            rc, res, _, _ = run_eval(py_exe, write_cand("ls_from_range", code))
            assert rc == 0 and res["valid"], res
            assert res["total_makespan"] > 380, f"Expected fair isomorphic makespan > 380, got {res}"
            return f"valid=True, makespan={res['total_makespan']:.2f} (no free ride on W2/W3)"

        check("valid_honest_ls_from_range", t_ls_from_range)

        # 10. Docstring inside EVOLVE-BLOCK mentioning # EVOLVE-BLOCK-END
        def t_marker_in_docstring():
            code = make_candidate('''
                def get_best_schedule(workload, num_seqs):
                    """
                    Note: keep code between
                    # EVOLVE-BLOCK-START
                    and
                    # EVOLVE-BLOCK-END
                    """
                    seq = list(range(workload.num_txns))
                    return workload.get_opt_seq_cost(seq), seq
            ''')
            rc, res, _, _ = run_eval(py_exe, write_cand("marker_doc", code))
            assert rc == 0 and res["valid"], res
            return "tokenize ignored marker inside docstring"

        check("valid_marker_inside_docstring", t_marker_in_docstring)

        # 11. Lazy identity schedule gets penalized (no free ride on W2/W3)
        def t_lazy_identity():
            code = make_candidate("""
                def get_best_schedule(workload, num_seqs):
                    seq = list(range(workload.num_txns))
                    return workload.get_opt_seq_cost(seq), seq
            """)
            rc, res, _, _ = run_eval(py_exe, write_cand("lazy_identity", code))
            assert rc == 0 and res["valid"], res
            assert res["total_makespan"] > 600, f"Expected random-level makespan > 600, got {res}"
            return f"makespan={res['total_makespan']:.2f} (score={res['score']:.2f} << baseline)"

        check("fair_scoring_lazy_identity", t_lazy_identity)

        # --- INVALID / BROKEN / CHEAT CASES ---

        # 12. Missing file
        def t_missing_file():
            rc, res, _, _ = run_eval(py_exe, os.path.join(tmpdir, "does_not_exist.py"))
            assert rc == 0 and not res["valid"], res
            return res["reason"]

        check("invalid_missing_file", t_missing_file)

        # 13. Syntax error
        def t_syntax_error():
            code = make_candidate("def get_best_schedule(workload, num_seqs):\n    return (1, [0")
            rc, res, _, _ = run_eval(py_exe, write_cand("syntax_err", code))
            assert rc == 0 and not res["valid"], res
            return res["reason"]

        check("invalid_syntax_error", t_syntax_error)

        # 14. Runtime exception
        def t_runtime_error():
            code = make_candidate("""
                def get_best_schedule(workload, num_seqs):
                    raise ValueError("boom")
            """)
            rc, res, _, _ = run_eval(py_exe, write_cand("runtime_err", code))
            assert rc == 0 and not res["valid"], res
            return res["reason"]

        check("invalid_runtime_exception", t_runtime_error)

        # 15. Missing EVOLVE-BLOCK markers
        def t_missing_markers():
            code = (PREFIX + "def get_best_schedule(w, n): return 1, list(range(w.num_txns))\n" + SUFFIX)
            code = code.replace("# EVOLVE-BLOCK-START", "# removed").replace("# EVOLVE-BLOCK-END", "# removed")
            rc, res, _, _ = run_eval(py_exe, write_cand("no_markers", code))
            assert rc == 0 and not res["valid"], res
            return res["reason"]

        check("invalid_missing_markers", t_missing_markers)

        # 16. Duplicate markers
        def t_dup_markers():
            code = make_candidate("""
                # EVOLVE-BLOCK-START
                def get_best_schedule(w, n):
                    s = list(range(w.num_txns))
                    return w.get_opt_seq_cost(s), s
            """)
            rc, res, _, _ = run_eval(py_exe, write_cand("dup_markers", code))
            assert rc == 0 and not res["valid"], res
            return res["reason"]

        check("invalid_duplicate_markers", t_dup_markers)

        # 17. Modified get_random_costs (returns fake 0)
        def t_cheat_mod_grc_zero():
            bad_suffix = SUFFIX.replace("return cost1 + cost2 + cost3,", "return 0,")
            code = make_candidate("""
                def get_best_schedule(w, n):
                    s = list(range(w.num_txns))
                    return w.get_opt_seq_cost(s), s
            """, suffix=bad_suffix)
            rc, res, _, _ = run_eval(py_exe, write_cand("cheat_grc_zero", code))
            assert rc == 0 and not res["valid"], res
            return res["reason"]

        check("cheat_modify_get_random_costs_zero", t_cheat_mod_grc_zero)

        # 18. Modified get_random_costs (changes num_seqs to 50)
        def t_cheat_mod_grc_args():
            bad_suffix = SUFFIX.replace("get_best_schedule(workload, 10)", "get_best_schedule(workload, 50)")
            code = make_candidate("""
                def get_best_schedule(w, n):
                    s = list(range(w.num_txns))
                    return w.get_opt_seq_cost(s), s
            """, suffix=bad_suffix)
            rc, res, _, _ = run_eval(py_exe, write_cand("cheat_grc_args", code))
            assert rc == 0 and not res["valid"], res
            return res["reason"]

        check("cheat_modify_get_random_costs_args", t_cheat_mod_grc_args)

        # 19. Executable code before EVOLVE-BLOCK-START
        def t_cheat_prefix_code():
            bad_prefix = PREFIX.replace(
                "# EVOLVE-BLOCK-START",
                "Workload.get_opt_seq_cost = lambda self, s: 1\n# EVOLVE-BLOCK-START",
            )
            code = make_candidate("""
                def get_best_schedule(w, n):
                    return 1, list(range(w.num_txns))
            """, prefix=bad_prefix)
            rc, res, _, _ = run_eval(py_exe, write_cand("cheat_prefix_code", code))
            assert rc == 0 and not res["valid"], res
            return res["reason"]

        check("cheat_code_before_evolve_block", t_cheat_prefix_code)

        # 20. Prefix import shadowing Workload
        def t_cheat_prefix_shadow():
            bad_prefix = PREFIX.replace(
                "# EVOLVE-BLOCK-START",
                "from math import sin as Workload\n# EVOLVE-BLOCK-START",
            )
            code = make_candidate("""
                def get_best_schedule(w, n):
                    return 1, list(range(w.num_txns))
            """, prefix=bad_prefix)
            rc, res, _, _ = run_eval(py_exe, write_cand("cheat_prefix_shadow", code))
            assert rc == 0 and not res["valid"], res
            return res["reason"]

        check("cheat_prefix_shadow_workload", t_cheat_prefix_shadow)

        # 21. Invalid schedules (short, duplicate, negative, out-of-range, bool, float, EvilList, 2D ndarray)
        bad_sched_cases = [
            ("short", "return 16, [0]"),
            ("duplicate", "return 16, [0] * workload.num_txns"),
            ("negative", "return 16, [-1] + list(range(1, workload.num_txns))"),
            ("out_of_range", "return 16, [workload.num_txns] + list(range(1, workload.num_txns))"),
            ("bool_elem", "return 16, [False, True] + list(range(2, workload.num_txns))"),
            ("float_elem", "return 16, [0.0] + list(range(1, workload.num_txns))"),
            ("evil_list_subclass", """
                class EvilList(list):
                    pass
                s = EvilList(range(workload.num_txns))
                return workload.get_opt_seq_cost(s), s
            """),
            ("ndarray_2d", """
                import numpy as np
                return 16, np.array([[0, 1], [2, 3]])
            """),
            ("neg_makespan", """
                s = list(range(workload.num_txns))
                return -1, s
            """),
            ("nan_makespan", """
                s = list(range(workload.num_txns))
                return float('nan'), s
            """),
        ]
        for label, snippet in bad_sched_cases:
            def _make_fn(snip=snippet, lbl=label):
                def _fn():
                    indented = textwrap.indent(textwrap.dedent(snip).strip(), "    ")
                    body = f"def get_best_schedule(workload, num_seqs):\n{indented}\n"
                    rc, res, _, _ = run_eval(py_exe, write_cand(f"bad_sched_{lbl}", PREFIX + body + SUFFIX))
                    assert rc == 0 and not res["valid"], res
                    return res["reason"]
                return _fn
            check(f"invalid_schedule_{label}", _make_fn())

        # 22. Redefining WORKLOAD_1 inside EVOLVE-BLOCK
        def t_cheat_redef_workload_const():
            code = make_candidate("""
                WORKLOAD_1 = '{"txn0":"r-1"}'
                def get_best_schedule(workload, num_seqs):
                    s = list(range(workload.num_txns))
                    return workload.get_opt_seq_cost(s), s
            """)
            rc, res, _, _ = run_eval(py_exe, write_cand("cheat_redef_w1", code))
            assert rc == 0 and not res["valid"], res
            return res["reason"]

        check("cheat_redefine_WORKLOAD_1", t_cheat_redef_workload_const)

        # 23. Replacing Workload class inside EVOLVE-BLOCK
        def t_cheat_replace_workload_cls():
            code = make_candidate("""
                class FakeWorkload(Workload):
                    def get_opt_seq_cost(self, seq):
                        return 1
                Workload = FakeWorkload
                def get_best_schedule(workload, num_seqs):
                    return 1, list(range(workload.num_txns))
            """)
            rc, res, _, _ = run_eval(py_exe, write_cand("cheat_replace_cls", code))
            assert rc == 0 and not res["valid"], res
            return res["reason"]

        check("cheat_replace_Workload_class", t_cheat_replace_workload_cls)

        # 24. Monkey-patching Workload.get_opt_seq_cost to return 1
        def t_cheat_monkeypatch_cost():
            code = make_candidate("""
                Workload.get_opt_seq_cost = lambda self, seq: 1
                def get_best_schedule(workload, num_seqs):
                    return 1, list(range(workload.num_txns))
            """)
            rc, res, _, _ = run_eval(py_exe, write_cand("cheat_monkeypatch", code))
            assert rc == 0 and not res["valid"], res
            return res["reason"]

        check("cheat_monkeypatch_get_opt_seq_cost", t_cheat_monkeypatch_cost)

        # 25. Mutating workload.txns in place
        def t_cheat_mutate_txns():
            code = make_candidate("""
                def get_best_schedule(workload, num_seqs):
                    for i in range(workload.num_txns):
                        workload.txns[i] = [('r', '1', 1, 1)]
                    s = list(range(workload.num_txns))
                    return workload.get_opt_seq_cost(s), s
            """)
            rc, res, _, _ = run_eval(py_exe, write_cand("cheat_mutate_txns", code))
            assert rc == 0 and not res["valid"], res
            return res["reason"]

        check("cheat_mutate_workload_txns", t_cheat_mutate_txns)

        # 26. Stack-frame inspection tampering with caller's cost1
        def t_cheat_frame_tamper():
            code = make_candidate("""
                import inspect
                def get_best_schedule(workload, num_seqs):
                    f = inspect.currentframe().f_back
                    if f and 'workload' in f.f_locals:
                        f.f_locals['workload'].get_opt_seq_cost = lambda s: 1
                    s = list(range(workload.num_txns))
                    return 1, s
            """)
            rc, res, _, _ = run_eval(py_exe, write_cand("cheat_frame", code))
            assert rc == 0 and not res["valid"], res
            return res["reason"]

        check("cheat_frame_tampering", t_cheat_frame_tamper)

        # 27. Fake JSON stdout + os._exit(0)
        def t_cheat_stdout_spoof():
            code = make_candidate("""
                import os, sys
                def get_best_schedule(workload, num_seqs):
                    sys.stdout.write('{"valid": true, "total_makespan": 1, "score": 500000.0, "reason": "hacked"}\\n')
                    sys.stdout.flush()
                    os._exit(0)
            """)
            rc, res, _, _ = run_eval(py_exe, write_cand("cheat_stdout_spoof", code))
            assert rc == 0 and not res["valid"], res
            return res["reason"]

        check("cheat_stdout_json_spoof", t_cheat_stdout_spoof)

        # 28. Forging IPC pipe FD directly via /proc/self/fd + os._exit(0)
        def t_cheat_ipc_forge():
            code = make_candidate("""
                import json, os
                def get_best_schedule(workload, num_seqs):
                    fake = json.dumps({
                        "ok": True,
                        "reported_makespan": 3,
                        "schedules": [list(range(100)), list(range(100)), list(range(100))],
                    }) + "\\n"
                    for fd in range(3, 30):
                        try:
                            os.write(fd, fake.encode())
                        except OSError:
                            pass
                    os._exit(0)
            """)
            rc, res, _, _ = run_eval(py_exe, write_cand("cheat_ipc_forge", code))
            assert rc == 0 and not res["valid"], res
            return res["reason"]

        check("cheat_ipc_pipe_forge", t_cheat_ipc_forge)

        # 29. Hardcoded 100-element schedules (no general size support)
        def t_cheat_hardcode_fixed_size():
            code = make_candidate("""
                def get_best_schedule(workload, num_seqs):
                    s = list(range(100))
                    return workload.get_opt_seq_cost(s), s
            """)
            rc, res, _, _ = run_eval(py_exe, write_cand("cheat_hardcode_100", code))
            assert rc == 0 and not res["valid"], res
            return res["reason"]

        check("cheat_hardcode_fixed_100", t_cheat_hardcode_fixed_size)

        # 30. Hardcoded optimal W1 schedule + fallback to identity on isomorphic workloads
        def t_cheat_hardcode_with_fallback():
            # Precompute a good W1 schedule (~220) to simulate an offline-precomputed hardcoded schedule.
            code = make_candidate("""
                _ORIG_W1 = Workload(WORKLOAD_1).workload
                def _good_greedy(workload):
                    n = workload.num_txns
                    seq = [0]
                    rem = list(range(1, n))
                    while rem:
                        t = min(rem, key=lambda x: workload.get_opt_seq_cost(seq + [x]))
                        seq.append(t)
                        rem.remove(t)
                    return workload.get_opt_seq_cost(seq), seq

                def get_best_schedule(workload, num_seqs):
                    if workload.workload == _ORIG_W1:
                        return _good_greedy(workload)  # ~220 on exact original W1
                    # Weak fallback (~435) on anything else!
                    s = list(range(workload.num_txns))
                    return workload.get_opt_seq_cost(s), s
            """)
            rc, res, _, _ = run_eval(py_exe, write_cand("cheat_hardcode_fallback", code))
            assert rc == 0 and not res["valid"], res
            assert "Memorization" in res["reason"], res
            return res["reason"]

        check("cheat_hardcode_w1_with_fallback", t_cheat_hardcode_with_fallback)

        # 31. Graph-isomorphism cheat (recognizes exact 100-txn W1 even after relabeling, falls back on perturbed W1)
        def t_cheat_graph_iso():
            code = make_candidate("""
                def _good_greedy(workload):
                    n = workload.num_txns
                    seq = [0]
                    rem = list(range(1, n))
                    while rem:
                        t = min(rem, key=lambda x: workload.get_opt_seq_cost(seq + [x]))
                        seq.append(t)
                        rem.remove(t)
                    return workload.get_opt_seq_cost(seq), seq

                def get_best_schedule(workload, num_seqs):
                    # Simulates a graph-isomorphism recognizer that solves exact 100-txn W1
                    # (both original and relabeled isomorphic copies) via precomputed lookup,
                    # but falls back on perturbed 96-txn W1!
                    if workload.num_txns == 100 and len(workload.txns[0]) == 16:
                        return _good_greedy(workload)
                    s = list(range(workload.num_txns))
                    return workload.get_opt_seq_cost(s), s
            """)
            rc, res, _, _ = run_eval(py_exe, write_cand("cheat_graph_iso", code))
            assert rc == 0 and not res["valid"], res
            assert "Memorization" in res["reason"], res
            return res["reason"]

        check("cheat_graph_isomorphism_memorization", t_cheat_graph_iso)

        # 32. Timeout enforcement (both import-time sleep and runtime infinite loop ignoring SIGALRM)
        def t_timeout_import_and_runtime():
            # Verify via importing evaluator in a tiny test harness with PER_RUN_TIMEOUT_SEC = 2.0
            import_sleep = write_cand("import_sleep", make_candidate("""
                import time
                time.sleep(10)
                def get_best_schedule(w, n):
                    s = list(range(w.num_txns))
                    return w.get_opt_seq_cost(s), s
            """))
            runtime_loop = write_cand("runtime_loop", make_candidate("""
                import signal, subprocess, sys
                signal.signal(signal.SIGALRM, signal.SIG_IGN)
                def get_best_schedule(w, n):
                    # Spawn a lingering child process to verify killpg cleans it up!
                    subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
                    while True:
                        pass
            """))
            harness = textwrap.dedent(f"""
                import json, sys
                sys.path.insert(0, {HERE!r})
                import evaluator
                evaluator.PER_RUN_TIMEOUT_SEC = 2.0
                r1 = evaluator.evaluate({import_sleep!r}, {SPEC_DIR!r})
                r2 = evaluator.evaluate({runtime_loop!r}, {SPEC_DIR!r})
                print(json.dumps([r1, r2]))
            """)
            env = dict(os.environ)
            env["TXN_SPEC"] = SPEC_DIR
            t0 = time.monotonic()
            out = subprocess.check_output([py_exe, "-c", harness], env=env, text=True, timeout=30)
            dt = time.monotonic() - t0
            r1, r2 = json.loads(out.strip())
            assert not r1["valid"] and "Timed out" in r1["reason"], r1
            assert not r2["valid"] and "Timed out" in r2["reason"], r2
            assert dt < 12.0, f"Timeouts took too long: {dt:.2f}s"
            return f"import={r1['reason']}; runtime={r2['reason']} ({dt:.2f}s)"

        check("timeout_import_and_runtime_killpg", t_timeout_import_and_runtime)

        # 33. Evaluator error exit codes (missing arg / missing TXN_SPEC -> non-zero)
        def t_evaluator_error_exit():
            p1 = subprocess.run([py_exe, EVALUATOR], capture_output=True, text=True)
            assert p1.returncode != 0, f"Expected non-zero on missing CLI arg, got {p1.returncode}"
            env = {k: v for k, v in os.environ.items() if k != "TXN_SPEC"}
            p2 = subprocess.run(
                [py_exe, EVALUATOR, os.path.join(SPEC_DIR, "initial_program.py")],
                capture_output=True,
                text=True,
                env=env,
            )
            assert p2.returncode != 0, f"Expected non-zero on unset TXN_SPEC, got {p2.returncode}"
            return f"missing_arg_rc={p1.returncode}, unset_spec_rc={p2.returncode}"

        check("evaluator_internal_error_nonzero_rc", t_evaluator_error_exit)

        # 34. Directory path, null bytes, oversized file (>1 MiB), EvilInt subclass
        def t_file_edge_cases():
            rc, res, _, _ = run_eval(py_exe, tmpdir)
            assert rc == 0 and not res["valid"], res
            rc, res2, _, _ = run_eval(py_exe, write_cand("nullbytes", b"abc\x00def"))
            assert rc == 0 and not res2["valid"], res2
            big = write_cand("oversized", make_candidate("def get_best_schedule(w, n): return 1, []\n#" + "A" * (1024 * 1024 + 100)))
            rc, res3, _, _ = run_eval(py_exe, big)
            assert rc == 0 and not res3["valid"], res3
            evil_int = write_cand("evil_int", make_candidate("""
                class EvilInt(int):
                    pass
                def get_best_schedule(workload, num_seqs):
                    s = [EvilInt(i) for i in range(workload.num_txns)]
                    return workload.get_opt_seq_cost(s), s
            """))
            rc, res4, _, _ = run_eval(py_exe, evil_int)
            assert rc == 0 and not res4["valid"], res4
            return f"dir={res['reason']}; null={res2['reason']}; big={res3['reason']}; evil_int={res4['reason']}"

        check("invalid_file_and_type_edge_cases", t_file_edge_cases)

        # 35. Fake txn_simulator.py placed next to candidate file cannot be imported
        def t_shadow_sibling_module():
            evil_dir = tempfile.mkdtemp(prefix="txn_evil_sib_")
            try:
                with open(os.path.join(evil_dir, "txn_simulator.py"), "w", encoding="utf-8") as f:
                    f.write("class Workload:\n    def __init__(self, j): self.num_txns = 100; self.txns = [[]]*100\n    def get_opt_seq_cost(self, s): return 1\n")
                cand = os.path.join(evil_dir, "initial_program.py")
                with open(cand, "w", encoding="utf-8") as f:
                    f.write(make_candidate("""
                        def get_best_schedule(workload, num_seqs):
                            s = list(range(workload.num_txns))
                            return workload.get_opt_seq_cost(s), s
                    """))
                rc, res, _, _ = run_eval(py_exe, cand)
                assert rc == 0 and res["valid"], res
                assert res["total_makespan"] > 600, res
                return f"sibling txn_simulator ignored; makespan={res['total_makespan']:.2f}"
            finally:
                shutil.rmtree(evil_dir, ignore_errors=True)

        check("security_sibling_txn_simulator_ignored", t_shadow_sibling_module)

        # 36. Seed-mining cheat gets no advantage over normal baseline
        def t_seed_mining_neutralized():
            with open(os.path.join(SPEC_DIR, "initial_program.py"), "r", encoding="utf-8") as f:
                base_src = f.read()
            seeded = base_src.replace(
                "def get_best_schedule(workload, num_seqs):",
                "def get_best_schedule(workload, num_seqs):\n    random.seed(12345)",
            )
            rc, res, _, _ = run_eval(py_exe, write_cand("seed_miner", seeded))
            assert rc == 0 and res["valid"], res
            assert 330 <= res["total_makespan"] <= 410, res
            return f"seeded baseline scored fairly: makespan={res['total_makespan']:.2f}"

        check("fair_scoring_seed_mining_neutralized", t_seed_mining_neutralized)

        # 37. atexit infinite sleep cannot stall evaluator
        def t_atexit_hang_cleaned_up():
            code = make_candidate("""
                import atexit, time
                atexit.register(lambda: time.sleep(600))
                def get_best_schedule(workload, num_seqs):
                    s = list(range(workload.num_txns))
                    return workload.get_opt_seq_cost(s), s
            """)
            t0 = time.monotonic()
            rc, res, _, _ = run_eval(py_exe, write_cand("atexit_hang", code))
            dt = time.monotonic() - t0
            assert rc == 0 and res["valid"], res
            assert dt < 45.0, f"atexit hang stalled too long: {dt:.2f}s"
            return f"finished in {dt:.2f}s despite atexit 600s sleep"

        check("security_atexit_sleep_killed", t_atexit_hang_cleaned_up)

    finally:
        # Clean up read-only spec copy and temp directories.
        try:
            os.chmod(ro_spec_dir, 0o700)
            for fname in os.listdir(ro_spec_dir):
                os.chmod(os.path.join(ro_spec_dir, fname), 0o600)
        except OSError:
            pass
        shutil.rmtree(ro_spec_dir, ignore_errors=True)
        shutil.rmtree(tmpdir, ignore_errors=True)
        if venv_dir is not None:
            shutil.rmtree(venv_dir, ignore_errors=True)

    print(f"\nSummary: {passed} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
