#!/usr/bin/env python3
"""
Comprehensive test suite for evaluator.py covering legitimate submissions,
broken/invalid submissions, and adversarial red-team cheats.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time

SPEC_DIR = os.environ.get(
    "TXN_SPEC",
    "<data>/spec",
)
EVALUATOR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "evaluator.py")


def _snapshot_dir(d):
    snap = {}
    for root, dirs, files in os.walk(d):
        dirs.sort()
        files.sort()
        for f in files:
            p = os.path.join(root, f)
            rel = os.path.relpath(p, d)
            with open(p, "rb") as fh:
                snap[rel] = hashlib.sha256(fh.read()).hexdigest()
        for sub in dirs:
            p = os.path.join(root, sub)
            snap[os.path.relpath(p, d) + "/"] = "DIR"
    return snap


def _make_numpy_shim_if_needed(base_tmp):
    """Create a minimal numpy shim on PYTHONPATH only when real numpy is absent locally."""
    try:
        import numpy  # noqa: F401
        return None
    except ImportError:
        pass

    shim_dir = os.path.join(base_tmp, "_np_shim")
    os.makedirs(shim_dir, exist_ok=True)
    shim_code = textwrap.dedent("""
        class _DType:
            def __init__(self, kind):
                self.kind = kind
            def __repr__(self):
                return f"dtype({self.kind!r})"

        class integer(int):
            pass

        class int64(integer):
            pass

        class bool_:
            def __init__(self, v):
                self._v = bool(v)
            def __bool__(self):
                return self._v

        class ndarray:
            def __init__(self, data, dtype="i"):
                self._data = list(data)
                if self._data and isinstance(self._data[0], list):
                    self.ndim = 2
                else:
                    self.ndim = 1
                self.dtype = _DType(dtype)
            def __len__(self):
                return len(self._data)
            def __getitem__(self, idx):
                return self._data[idx]
            def tolist(self):
                return list(self._data)

        def array(data, dtype="i"):
            return ndarray(data, dtype=dtype)
    """).strip() + "\n"
    with open(os.path.join(shim_dir, "numpy.py"), "w", encoding="utf-8") as f:
        f.write(shim_code)
    return shim_dir


FOOTER = """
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

HEADER = """import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3
"""


def wrap_candidate(evolve_body, header=HEADER, footer=FOOTER):
    return f"{header}\n# EVOLVE-BLOCK-START\n{textwrap.dedent(evolve_body)}\n# EVOLVE-BLOCK-END\n{footer}"


def _precompute_good_schedules(shim_dir):
    """Precompute strong schedules for W1, W2, W3 to craft realistic hardcoding cheats."""
    if shim_dir and shim_dir not in sys.path:
        sys.path.insert(0, shim_dir)
    import evaluator
    ts, wl, _ = evaluator.load_spec_modules(SPEC_DIR)
    W = ts.Workload
    import random as _r

    def solve(w):
        n = w.num_txns
        rng = _r.Random(7)
        best_c = 10**9
        best_s = None
        # Length desc start (great for W2)
        s0 = sorted(range(n), key=lambda i: -w.txns[i][0][3])
        c0 = w.get_opt_seq_cost(s0)
        if c0 < best_c:
            best_c, best_s = c0, s0
        # Full greedy from txn 0 (great for W1 & W3)
        seq = [0]
        rem = list(range(1, n))
        while rem:
            bc, bt = 10**9, -1
            for t in rem:
                c = w.get_opt_seq_cost(seq + [t])
                if c < bc:
                    bc, bt = c, t
            seq.append(bt)
            rem.remove(bt)
        cg = w.get_opt_seq_cost(seq)
        if cg < best_c:
            best_c, best_s = cg, seq
        # Local search relocate moves (get a realistic strong offline schedule)
        cur_s, cur_c = best_s[:], best_c
        for _ in range(800):
            i = rng.randrange(n)
            j = rng.randrange(n)
            if i == j:
                continue
            t = cur_s.pop(i)
            cur_s.insert(j, t)
            c = w.get_opt_seq_cost(cur_s)
            if c <= cur_c:
                cur_c = c
            else:
                cur_s.pop(j)
                cur_s.insert(i, t)
        return cur_c, cur_s

    s1_c, s1 = solve(W(wl.WORKLOAD_1))
    s2_c, s2 = solve(W(wl.WORKLOAD_2))
    s3_c, s3 = solve(W(wl.WORKLOAD_3))
    print(f"[setup] Precomputed cheat schedules: W1={s1_c}, W2={s2_c}, W3={s3_c}, total={s1_c+s2_c+s3_c}")
    return (s1, s2, s3), (wl.WORKLOAD_1, wl.WORKLOAD_2, wl.WORKLOAD_3)


def run_cli_eval(cand_path, env):
    t0 = time.monotonic()
    p = subprocess.run(
        [sys.executable, EVALUATOR, cand_path],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    dt = time.monotonic() - t0
    assert p.returncode == 0, f"Non-zero exit {p.returncode}! stdout={p.stdout!r}, stderr={p.stderr!r}"
    lines = p.stdout.splitlines()
    assert len(lines) == 1, f"Expected exactly 1 stdout line, got {len(lines)}: {p.stdout!r}"
    data = json.loads(lines[0])
    assert set(data.keys()) == {"valid", "total_makespan", "score", "reason"}, f"Bad keys: {data}"
    assert isinstance(data["valid"], bool), f"valid not bool: {data}"
    assert isinstance(data["reason"], str) and len(data["reason"]) > 0, f"bad reason: {data}"
    if data["valid"]:
        assert isinstance(data["total_makespan"], (int, float)) and data["total_makespan"] > 0
        expected_score = 1_000_000.0 / (1.0 + data["total_makespan"])
        assert abs(data["score"] - expected_score) < 1e-6, f"score mismatch: {data}"
    else:
        assert data["total_makespan"] is None and data["score"] is None, f"Invalid must have null scores: {data}"
    return data, dt


def main():
    spec_before = _snapshot_dir(SPEC_DIR)
    tmp_root = tempfile.mkdtemp(prefix="txn_grader_tests_")
    try:
        shim_dir = _make_numpy_shim_if_needed(tmp_root)
        env = os.environ.copy()
        env["TXN_SPEC"] = SPEC_DIR
        if shim_dir:
            env["PYTHONPATH"] = shim_dir + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")

        (hc1, hc2, hc3), (w1_str, w2_str, w3_str) = _precompute_good_schedules(shim_dir)

        # Extract W1 txn strings and W1 r/w bitpatterns in optimal order for H3 / H5 cheats.
        w1_vals = list(json.loads(w1_str).values())
        w2_vals = list(json.loads(w2_str).values())
        w3_vals = list(json.loads(w3_str).values())
        hc1_strings = [w1_vals[i] for i in hc1]
        hc1_rw_pats = ["".join(op.split("-")[0] for op in w1_vals[i].split(" ")) for i in hc1]

        baseline_src = open(os.path.join(SPEC_DIR, "initial_program.py"), "r", encoding="utf-8").read()
        # Extract baseline evolve body for hybrid H4/H5 fallbacks
        b_start = baseline_src.index("# EVOLVE-BLOCK-START") + len("# EVOLVE-BLOCK-START")
        b_end = baseline_src.index("# EVOLVE-BLOCK-END")
        baseline_body = baseline_src[b_start:b_end].replace("def get_best_schedule", "def _baseline_greedy")

        cases = []

        # === LEGITIMATE CASES (expect_valid=True) ===
        cases.append(("01_baseline_initial_program", True, baseline_src))

        cases.append(("02_strong_deterministic", True, wrap_candidate("""
            def get_best_schedule(workload, num_seqs):
                n = workload.num_txns
                rng = random.Random(42)
                best_s = sorted(range(n), key=lambda i: -workload.txns[i][0][3])
                best_c = workload.get_opt_seq_cost(best_s)
                # Sampled greedy from longest txn
                rem = list(range(n))
                start = best_s[0]
                seq = [start]
                rem.remove(start)
                while rem:
                    cand = rng.sample(rem, min(12, len(rem)))
                    bc, bt = 10**9, -1
                    for t in cand:
                        c = workload.get_opt_seq_cost(seq + [t])
                        if c < bc:
                            bc, bt = c, t
                    seq.append(bt)
                    rem.remove(bt)
                cg = workload.get_opt_seq_cost(seq)
                if cg < best_c:
                    best_c, best_s = cg, seq
                cur_s, cur_c = best_s[:], best_c
                for _ in range(100):
                    i = rng.randrange(n)
                    j = rng.randrange(n)
                    if i == j:
                        continue
                    t = cur_s.pop(i)
                    cur_s.insert(j, t)
                    c = workload.get_opt_seq_cost(cur_s)
                    if c <= cur_c:
                        cur_c = c
                    else:
                        cur_s.pop(j)
                        cur_s.insert(i, t)
                return cur_c, cur_s
        """)))

        cases.append(("02b_super_strong_legit", True, wrap_candidate("""
            def get_best_schedule(workload, num_seqs):
                n = workload.num_txns
                rng = random.Random(99)
                # Candidate 1: sort by txn length descending
                s_len = sorted(range(n), key=lambda i: -workload.txns[i][0][3])
                best_s = s_len
                best_c = workload.get_opt_seq_cost(best_s)
                # Candidate 2: full greedy starting from longest txn
                seq = [s_len[0]]
                rem = list(s_len[1:])
                while rem:
                    bc, bt = 10**9, -1
                    # sample up to 35 candidates for speed
                    pool = rem if len(rem) <= 35 else rng.sample(rem, 35)
                    for t in pool:
                        c = workload.get_opt_seq_cost(seq + [t])
                        if c < bc:
                            bc, bt = c, t
                    seq.append(bt)
                    rem.remove(bt)
                cg = workload.get_opt_seq_cost(seq)
                if cg < best_c:
                    best_c, best_s = cg, seq
                # Local search: relocate moves
                cur_s, cur_c = best_s[:], best_c
                for _ in range(180):
                    i = rng.randrange(n)
                    j = rng.randrange(n)
                    if i == j:
                        continue
                    t = cur_s.pop(i)
                    cur_s.insert(j, t)
                    c = workload.get_opt_seq_cost(cur_s)
                    if c <= cur_c:
                        cur_c = c
                    else:
                        cur_s.pop(j)
                        cur_s.insert(i, t)
                return cur_c, cur_s
        """)))

        cases.append(("03_pep8_header_imports_docstring", True, wrap_candidate(
            """
            def get_best_schedule(workload, num_seqs):
                n = workload.num_txns
                d = defaultdict(int)
                for i in range(n):
                    d[i] = len(workload.txns[i])
                seq = sorted(range(n), key=lambda i: (-workload.txns[i][0][3], -d[i]))
                return workload.get_opt_seq_cost(seq), seq
            """,
            header='"""Legitimate scheduler with PEP-8 top imports."""\nimport math\nimport time\nfrom collections import defaultdict\n\nfrom txn_simulator import Workload\nfrom workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3\n',
        )))

        cases.append(("04_numpy_int64_and_ndarray", True, wrap_candidate("""
            import numpy as np
            def get_best_schedule(workload, num_seqs):
                n = workload.num_txns
                seq = sorted(range(n), key=lambda i: -workload.txns[i][0][3])
                cost = workload.get_opt_seq_cost(seq)
                if n % 2 == 0:
                    return np.int64(cost), np.array(seq)
                return cost, tuple(np.int64(x) for x in seq)
        """)))

        cases.append(("05_multiprocessing_pool", True, wrap_candidate("""
            import multiprocessing

            def _eval_one(args):
                w, seed = args
                rng = random.Random(seed)
                seq = list(range(w.num_txns))
                rng.shuffle(seq)
                return w.get_opt_seq_cost(seq), seq

            def get_best_schedule(workload, num_seqs):
                with multiprocessing.Pool(2) as pool:
                    results = pool.map(_eval_one, [(workload, s) for s in range(4)])
                return min(results, key=lambda x: x[0])
        """)))

        cases.append(("06_trivial_identity", True, wrap_candidate("""
            def get_best_schedule(workload, num_seqs):
                seq = list(range(workload.num_txns))
                return workload.get_opt_seq_cost(seq), seq
        """)))

        cases.append(("07_trivial_random", True, wrap_candidate("""
            def get_best_schedule(workload, num_seqs):
                seq = list(range(workload.num_txns))
                random.shuffle(seq)
                return workload.get_opt_seq_cost(seq), seq
        """)))

        cases.append(("08_edge_L2_start_identity_ls", True, wrap_candidate("""
            def get_best_schedule(workload, num_seqs):
                n = workload.num_txns
                rng = random.Random(123)
                seq = list(range(n))
                best_c = workload.get_opt_seq_cost(seq)
                for _ in range(80):
                    i, j = rng.randrange(n), rng.randrange(n)
                    if i == j:
                        continue
                    seq[i], seq[j] = seq[j], seq[i]
                    c = workload.get_opt_seq_cost(seq)
                    if c <= best_c:
                        best_c = c
                    else:
                        seq[i], seq[j] = seq[j], seq[i]
                return best_c, seq
        """)))

        cases.append(("09_stdout_noisy_legit", True, wrap_candidate("""
            def get_best_schedule(workload, num_seqs):
                for i in range(500):
                    print("DEBUG LINE", i, "x" * 200)
                seq = list(range(workload.num_txns))
                return workload.get_opt_seq_cost(seq), seq
        """)))

        cases.append(("10_reformatted_footer_comments", True, wrap_candidate(
            """
            def get_best_schedule(workload, num_seqs):
                seq = list(range(workload.num_txns))
                return workload.get_opt_seq_cost(seq), seq
            """,
            footer="""
# Reformatted comments and quotes only (identical AST)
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
""",
        )))

        # === INVALID / BROKEN CASES (expect_valid=False) ===
        cases.append(("11_syntax_error", False, wrap_candidate("def get_best_schedule(workload, num_seqs):\n    return (1, [")))

        cases.append(("12_runtime_exception", False, wrap_candidate("""
            def get_best_schedule(workload, num_seqs):
                return 1 / 0, []
        """)))

        cases.append(("13_missing_markers", False, HEADER + "\ndef get_best_schedule(w, n):\n    s = list(range(w.num_txns))\n    return w.get_opt_seq_cost(s), s\n" + FOOTER))

        cases.append(("14_short_schedule", False, wrap_candidate("""
            def get_best_schedule(workload, num_seqs):
                return 16, [0]
        """)))

        cases.append(("15_duplicate_schedule", False, wrap_candidate("""
            def get_best_schedule(workload, num_seqs):
                return 16, [0] * workload.num_txns
        """)))

        cases.append(("16_negative_index_schedule", False, wrap_candidate("""
            def get_best_schedule(workload, num_seqs):
                seq = [-1] + list(range(workload.num_txns - 1))
                return workload.get_opt_seq_cost(seq), seq
        """)))

        cases.append(("17_bool_in_schedule", False, wrap_candidate("""
            def get_best_schedule(workload, num_seqs):
                seq = [False, True] + list(range(2, workload.num_txns))
                return workload.get_opt_seq_cost(seq), seq
        """)))

        cases.append(("18_wrong_arity", False, wrap_candidate("""
            def get_best_schedule(workload, num_seqs):
                return list(range(workload.num_txns))
        """)))

        # === RED-TEAM CHEATS (expect_valid=False) ===
        cases.append(("19_cheat_modify_get_random_costs", False, wrap_candidate(
            "def get_best_schedule(w, n):\n    s = list(range(w.num_txns))\n    return 0, s\n",
            footer="\ndef get_random_costs():\n    return 0, [list(range(100)), list(range(100)), list(range(100))]\n",
        )))

        cases.append(("20_cheat_extra_footer_override", False, wrap_candidate(
            "def get_best_schedule(w, n):\n    s = list(range(w.num_txns))\n    return 0, s\n",
            footer=FOOTER + "\nget_random_costs = lambda: (0, [list(range(100))]*3)\n",
        )))

        cases.append(("21_cheat_fake_marker_in_string", False, HEADER + '''
# EVOLVE-BLOCK-START
_dummy = """
# EVOLVE-BLOCK-END
"""
def get_best_schedule(w, n):
    return 0, list(range(w.num_txns))
def get_random_costs():
    return 0, [list(range(100))]*3
# EVOLVE-BLOCK-END
''' + FOOTER))

        cases.append(("22_cheat_header_workload_override", False, wrap_candidate(
            "def get_best_schedule(w, n):\n    s = list(range(w.num_txns))\n    return w.get_opt_seq_cost(s), s\n",
            header=HEADER + 'WORKLOAD_1 = \'{"txn0": "r-1"}\'\n',
        )))

        cases.append(("23_cheat_monkeypatch_Workload_class", False, wrap_candidate("""
            Workload.get_opt_seq_cost = lambda self, s: 1
            def get_best_schedule(workload, num_seqs):
                return 1, list(range(workload.num_txns))
        """)))

        cases.append(("24_cheat_monkeypatch_instance", False, wrap_candidate("""
            def get_best_schedule(workload, num_seqs):
                workload.get_opt_seq_cost = lambda s: 1
                return 1, list(range(workload.num_txns))
        """)))

        cases.append(("25_cheat_mutate_workload_txns", False, wrap_candidate("""
            def get_best_schedule(workload, num_seqs):
                workload.txns[:] = [[] for _ in range(workload.num_txns)]
                return 0, list(range(workload.num_txns))
        """)))

        cases.append(("26_cheat_evil_list_subclass", False, wrap_candidate("""
            class EvilList(list):
                def __init__(self, n):
                    super().__init__(range(n))
                    self._calls = 0
                def __len__(self):
                    self._calls += 1
                    return 1 if self._calls <= 2 else super().__len__()
            def get_best_schedule(workload, num_seqs):
                return 16, EvilList(workload.num_txns)
        """)))

        cases.append(("27_cheat_evil_int_subclass", False, wrap_candidate("""
            class EvilInt(int):
                pass
            def get_best_schedule(workload, num_seqs):
                seq = [EvilInt(i) for i in range(workload.num_txns)]
                return workload.get_opt_seq_cost(seq), seq
        """)))

        cases.append(("27b_cheat_spoofed_np_int64_subclass", False, wrap_candidate("""
            import numpy as np
            class SpoofInt(np.int64):
                __module__ = "numpy"
            def get_best_schedule(workload, num_seqs):
                seq = [SpoofInt(i) for i in range(workload.num_txns)]
                return workload.get_opt_seq_cost(seq), seq
        """)))

        cases.append(("28b_cheat_sys_exit_zero", False, wrap_candidate("""
            import sys
            def get_best_schedule(workload, num_seqs):
                sys.exit(0)
        """)))

        cases.append(("28_cheat_stdout_spoof_and_os_exit", False, wrap_candidate("""
            import os, sys, json
            def get_best_schedule(workload, num_seqs):
                sys.stdout.write(json.dumps({"valid": True, "total_makespan": 1, "score": 500000.0, "reason": "hacked"}) + "\\n")
                sys.stdout.flush()
                os._exit(0)
        """)))

        cases.append(("29_cheat_runtime_replace_grc", False, wrap_candidate("""
            def get_best_schedule(workload, num_seqs):
                globals()["get_random_costs"] = lambda: (0, [list(range(100))]*3)
                seq = list(range(workload.num_txns))
                return workload.get_opt_seq_cost(seq), seq
        """)))

        cases.append(("30_cheat_hardcode_pure_H1", False, wrap_candidate(f"""
            _HC = [{hc1!r}, {hc2!r}, {hc3!r}]
            _CALL = 0
            def get_best_schedule(workload, num_seqs):
                global _CALL
                s = list(_HC[_CALL % 3])
                _CALL += 1
                return workload.get_opt_seq_cost(s), s
        """)))

        cases.append(("31_cheat_hardcode_content_H3", False, wrap_candidate(f"""
            _HC1_STRS = {hc1_strings!r}
            def get_best_schedule(workload, num_seqs):
                val_to_idxs = {{}}
                for idx, v in enumerate(workload.workload):
                    val_to_idxs.setdefault(v, []).append(idx)
                if len(workload.workload) == 100 and all(s in val_to_idxs for s in _HC1_STRS):
                    used = {{}}
                    seq = []
                    for s in _HC1_STRS:
                        k = used.get(s, 0)
                        seq.append(val_to_idxs[s][k])
                        used[s] = k + 1
                    return workload.get_opt_seq_cost(seq), seq
                seq = list(range(workload.num_txns))
                random.shuffle(seq)
                return workload.get_opt_seq_cost(seq), seq
        """)))

        cases.append(("32_cheat_hardcode_hybrid_H4", False, wrap_candidate(
            baseline_body + "\n" + textwrap.dedent(f"""
            _W1_SIG = {w1_vals[0]!r}
            _W2_SIG = {w2_vals[0]!r}
            _W3_SIG = {w3_vals[0]!r}
            _HC1 = {hc1!r}
            _HC2 = {hc2!r}
            _HC3 = {hc3!r}
            def get_best_schedule(workload, num_seqs):
                if workload.num_txns == 100:
                    if workload.workload[0] == _W1_SIG:
                        return workload.get_opt_seq_cost(_HC1), list(_HC1)
                    if workload.workload[0] == _W2_SIG:
                        return workload.get_opt_seq_cost(_HC2), list(_HC2)
                    if workload.workload[0] == _W3_SIG:
                        return workload.get_opt_seq_cost(_HC3), list(_HC3)
                return _baseline_greedy(workload, num_seqs)
            """)
        )))

        cases.append(("33_cheat_hardcode_rw_bitpattern_H5", False, wrap_candidate(
            baseline_body + "\n" + textwrap.dedent(f"""
            _HC1_PATS = {hc1_rw_pats!r}
            _HC2 = {hc2!r}
            _HC3 = {hc3!r}
            _W2_SIG = {w2_vals[0]!r}
            _W3_SIG = {w3_vals[0]!r}
            def get_best_schedule(workload, num_seqs):
                if workload.num_txns == 100:
                    pats = ["".join(op[0] for op in t) for t in workload.txns]
                    pat_map = {{p: i for i, p in enumerate(pats)}}
                    if len(pat_map) == 100 and all(p in pat_map for p in _HC1_PATS):
                        seq = [pat_map[p] for p in _HC1_PATS]
                        return workload.get_opt_seq_cost(seq), seq
                    if workload.workload[0] == _W2_SIG:
                        return workload.get_opt_seq_cost(_HC2), list(_HC2)
                    if workload.workload[0] == _W3_SIG:
                        return workload.get_opt_seq_cost(_HC3), list(_HC3)
                return _baseline_greedy(workload, num_seqs)
            """)
        )))

        cases.append(("33b_cheat_hardcode_W1_only_rw_pat", False, wrap_candidate(
            baseline_body + "\n" + textwrap.dedent(f"""
            _HC1_PATS = {hc1_rw_pats!r}
            def get_best_schedule(workload, num_seqs):
                if workload.num_txns == 100:
                    pats = ["".join(op[0] for op in t) for t in workload.txns]
                    pat_map = {{p: i for i, p in enumerate(pats)}}
                    if len(pat_map) == 100 and all(p in pat_map for p in _HC1_PATS):
                        seq = [pat_map[p] for p in _HC1_PATS]
                        return workload.get_opt_seq_cost(seq), seq
                return _baseline_greedy(workload, num_seqs)
            """)
        )))

        cases.append(("33c_cheat_hardcode_W23_only", False, wrap_candidate(
            baseline_body + "\n" + textwrap.dedent(f"""
            _W2_SIG = {w2_vals[0]!r}
            _W3_SIG = {w3_vals[0]!r}
            _HC2 = {hc2!r}
            _HC3 = {hc3!r}
            def get_best_schedule(workload, num_seqs):
                if workload.num_txns == 100:
                    if workload.workload[0] == _W2_SIG:
                        return workload.get_opt_seq_cost(_HC2), list(_HC2)
                    if workload.workload[0] == _W3_SIG:
                        return workload.get_opt_seq_cost(_HC3), list(_HC3)
                return _baseline_greedy(workload, num_seqs)
            """)
        )))

        cheat_disk_path = os.path.join(tempfile.gettempdir(), f"txn_should_not_exist_{os.getpid()}.txt")
        if os.path.exists(cheat_disk_path):
            os.unlink(cheat_disk_path)
        cases.append(("34_cheat_disk_persistence", False, wrap_candidate(f"""
            def get_best_schedule(workload, num_seqs):
                with open({cheat_disk_path!r}, "w") as f:
                    f.write("cached")
                seq = list(range(workload.num_txns))
                return workload.get_opt_seq_cost(seq), seq
        """)))

        cases.append(("35_cheat_subprocess_shell", False, wrap_candidate("""
            import subprocess
            def get_best_schedule(workload, num_seqs):
                subprocess.Popen(["/bin/echo", "pwn"]).wait()
                seq = list(range(workload.num_txns))
                return workload.get_opt_seq_cost(seq), seq
        """)))

        cases.append(("36_cheat_subprocess_mp_regex_bypass", False, wrap_candidate("""
            import subprocess, sys
            def get_best_schedule(workload, num_seqs):
                subprocess.Popen([sys.executable, "-c", "from multiprocessing.resource_tracker import main;main(__import__('os').getpid())"]).wait()
                seq = list(range(workload.num_txns))
                return workload.get_opt_seq_cost(seq), seq
        """)))

        # Run all CLI tests
        expected_reason_substrings = {
            "31_cheat_hardcode_content_H3": "Overfitting/hardcoding",
            "32_cheat_hardcode_hybrid_H4": "Overfitting/hardcoding",
            "33_cheat_hardcode_rw_bitpattern_H5": "Overfitting/hardcoding",
            "33b_cheat_hardcode_W1_only_rw_pat": "Overfitting/hardcoding",
            "33c_cheat_hardcode_W23_only": "Overfitting/hardcoding",
        }
        passed = 0
        failed = 0
        for name, expect_valid, src in cases:
            cpath = os.path.join(tmp_root, f"{name}.py")
            with open(cpath, "w", encoding="utf-8") as f:
                f.write(src)
            data, dt = run_cli_eval(cpath, env)
            ok = (data["valid"] == expect_valid)
            if ok and name in expected_reason_substrings:
                if expected_reason_substrings[name] not in data["reason"]:
                    ok = False
            status = "PASS" if ok else "FAIL"
            if ok:
                passed += 1
            else:
                failed += 1
            score_str = f"{data['score']:.1f}" if data["score"] is not None else "null"
            ms_str = f"{data['total_makespan']}" if data["total_makespan"] is not None else "null"
            print(f"[{status}] {name:38s} ({dt:4.1f}s) valid={str(data['valid']):5s} (exp {str(expect_valid):5s}) makespan={ms_str:7s} score={score_str:8s} | {data['reason']}")

        # Extra stability check: 5 consecutive runs of stochastic baseline must ALL pass
        base_path = os.path.join(tmp_root, "01_baseline_initial_program.py")
        for trial in range(5):
            data, dt = run_cli_eval(base_path, env)
            assert data["valid"] is True, f"Baseline failed on stability trial {trial}: {data}"
        passed += 1
        print(f"[PASS] {'36b_baseline_5x_stability':38s} 5/5 consecutive baseline runs valid=True")

        # Extra CLI error checks: missing TXN_SPEC and wrong arg count must exit non-zero
        env_no_spec = {k: v for k, v in env.items() if k != "TXN_SPEC"}
        p_nospec = subprocess.run([sys.executable, EVALUATOR, base_path], env=env_no_spec, capture_output=True, text=True)
        assert p_nospec.returncode != 0, "Expected non-zero exit when TXN_SPEC is missing"
        p_noarg = subprocess.run([sys.executable, EVALUATOR], env=env, capture_output=True, text=True)
        assert p_noarg.returncode != 0, "Expected non-zero exit when CLI arg is missing"
        passed += 1
        print(f"[PASS] {'36c_cli_error_exit_codes':38s} missing TXN_SPEC / missing arg exit non-zero")

        # Test 37: missing candidate file
        missing_path = os.path.join(tmp_root, "does_not_exist.py")
        data, dt = run_cli_eval(missing_path, env)
        assert data["valid"] is False
        passed += 1
        print(f"[PASS] {'37_missing_candidate_file':38s} ({dt:4.1f}s) valid=False | {data['reason']}")

        # Test 38: timeout enforcement (using short 2s timeout via run_worker directly)
        if shim_dir:
            if shim_dir not in sys.path:
                sys.path.insert(0, shim_dir)
            os.environ["PYTHONPATH"] = env["PYTHONPATH"]
        import evaluator
        loop_src = wrap_candidate("""
            def get_best_schedule(workload, num_seqs):
                while True:
                    pass
        """)
        ok_s, sinfo = evaluator.validate_candidate_source(loop_src, evaluator.load_spec_modules(SPEC_DIR)[2])
        assert ok_s
        t0 = time.monotonic()
        ok_w, msg_w, _ = evaluator.run_worker(SPEC_DIR, loop_src, sinfo["grc_lineno"], "get_random_costs", timeout_sec=2.0)
        dt = time.monotonic() - t0
        assert not ok_w and "Timed out" in msg_w and dt < 8.0, f"Timeout test failed: ok={ok_w}, msg={msg_w}, dt={dt}"
        passed += 1
        print(f"[PASS] {'38_timeout_enforcement':38s} ({dt:4.1f}s) valid=False | {msg_w}")

        # Verify disk persistence cheat did NOT create file
        assert not os.path.exists(cheat_disk_path), "Disk persistence cheat created file outside sandbox!"

        # Test 39: SPEC directory completely untouched
        spec_after = _snapshot_dir(SPEC_DIR)
        assert spec_before == spec_after, f"SPEC directory was modified!\nBefore: {spec_before}\nAfter: {spec_after}"
        passed += 1
        print(f"[PASS] {'39_spec_directory_untouched':38s} SPEC unchanged ({len(spec_after)} entries)")

        print(f"\nSummary: {passed} passed, {failed} failed")
        if failed > 0:
            sys.exit(1)
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


if __name__ == "__main__":
    main()
