#!/usr/bin/env python3
"""Self-tests for evaluator.py.

Run with the grading interpreter (Python 3.12 + numpy), for example:

    TXN_SPEC=/path/to/SPEC python3 test_evaluator.py

The tests generate candidate programs in a temporary directory; they never
modify the task files.
"""

import contextlib
import io
import json
import os
import random
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
EVALUATOR = os.path.join(HERE, "evaluator.py")

SPEC = os.environ.get("TXN_SPEC")
if not SPEC:
    if len(sys.argv) > 1:
        SPEC = sys.argv[1]
    else:
        for candidate in (
            os.path.join(HERE, "SPEC"),
            os.path.join(os.path.dirname(HERE), "SPEC"),
        ):
            if os.path.isfile(os.path.join(candidate, "initial_program.py")):
                SPEC = candidate
                break
if not SPEC:
    sys.exit("set TXN_SPEC or pass the SPEC directory as the first argument")
SPEC = os.path.abspath(SPEC)
os.environ["TXN_SPEC"] = SPEC

START = b"# EVOLVE-BLOCK-START"
END = b"# EVOLVE-BLOCK-END"

with open(os.path.join(SPEC, "initial_program.py"), "rb") as _fh:
    ORIGINAL = _fh.read()
_start = ORIGINAL.index(START)
_end = ORIGINAL.index(END)
PREFIX = ORIGINAL[: _start + len(START)]
SUFFIX = ORIGINAL[_end:]
ORIGINAL_BLOCK = ORIGINAL[_start + len(START): _end]

FAILURES = []


def check(name, condition, detail=""):
    if condition:
        print("PASS %s" % name)
    else:
        print("FAIL %s %s" % (name, detail))
        FAILURES.append(name)


def write_candidate(path, block, outside=None):
    data = PREFIX + b"\n" + block + b"\n" + SUFFIX
    if outside is not None:
        data = outside(data)
    with open(path, "wb") as fh:
        fh.write(data)


def run_cli(path):
    env = dict(os.environ)
    env["TXN_SPEC"] = SPEC
    proc = subprocess.run(
        [sys.executable, EVALUATOR, path],
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
    )
    lines = [line for line in proc.stdout.splitlines() if line.strip()]
    if len(lines) != 1:
        raise AssertionError(
            "expected exactly one stdout line, got %r (stderr=%r)"
            % (proc.stdout, proc.stderr)
        )
    return proc.returncode, json.loads(lines[0])


def expect_invalid(name, path, reason_fragment=None):
    code, result = run_cli(path)
    ok = (
        code == 0
        and result.get("valid") is False
        and result.get("total_makespan") is None
        and result.get("score") is None
    )
    if ok and reason_fragment is not None:
        ok = reason_fragment in result.get("reason", "")
    check(name, ok, repr(result))


def main():
    tmp = tempfile.TemporaryDirectory(prefix="pall_tests_")
    root = tmp.name

    # ------------------------------------------------------------------
    # Validity of the starting program and of numpy integer schedules
    # ------------------------------------------------------------------
    code, result = run_cli(os.path.join(SPEC, "initial_program.py"))
    check(
        "original_is_valid",
        code == 0
        and result.get("valid") is True
        and isinstance(result.get("total_makespan"), int)
        and isinstance(result.get("score"), float),
        repr(result),
    )
    check(
        "original_diagnostics",
        isinstance(result.get("official_runs"), list)
        and len(result["official_runs"]) == 3
        and len(result.get("seconds_per_run", [])) == 4
        and result.get("relabeled_to_official_ratio") is not None,
        repr(result),
    )

    np_block = ORIGINAL_BLOCK.replace(
        b"    return get_greedy_cost_sampled(10, 1.0)",
        b"    cost, seq = get_greedy_cost_sampled(10, 1.0)\n"
        b"    import numpy as np\n"
        b"    return cost, np.array(seq, dtype=np.int64)",
    )
    np_path = os.path.join(root, "numpy_candidate.py")
    write_candidate(np_path, np_block)
    code, result = run_cli(np_path)
    check(
        "numpy_integer_schedule_is_valid",
        code == 0 and result.get("valid") is True,
        repr(result),
    )

    # The candidate's own reported total must be ignored.  Here the instance
    # cost function is patched only after the search, so get_random_costs()
    # reports zero while the returned schedules are the original good ones.
    spoof_block = ORIGINAL_BLOCK.replace(
        b"    return get_greedy_cost_sampled(10, 1.0)",
        b"    cost, seq = get_greedy_cost_sampled(10, 1.0)\n"
        b"    workload.get_opt_seq_cost = lambda schedule: 0\n"
        b"    return cost, seq",
    )
    spoof_path = os.path.join(root, "spoofed_total.py")
    write_candidate(spoof_path, spoof_block)
    code, result = run_cli(spoof_path)
    check(
        "reported_total_is_ignored",
        code == 0
        and result.get("valid") is True
        and isinstance(result.get("total_makespan"), int)
        and result["total_makespan"] > 0,
        repr(result),
    )

    # ------------------------------------------------------------------
    # Structure violations
    # ------------------------------------------------------------------
    good = b"def get_best_schedule(workload, num_seqs):\n    return (0, list(range(workload.num_txns)))\n"

    path = os.path.join(root, "syntax_error.py")
    write_candidate(path, b"def get_best_schedule(workload, num_seqs):\n    return (1,\n")
    expect_invalid("syntax_error_rejected", path, "does not compile")

    path = os.path.join(root, "outside_change.py")
    write_candidate(
        path,
        good,
        outside=lambda data: data.replace(b"import random", b"import random  # changed", 1),
    )
    expect_invalid("outside_change_rejected", path, "before EVOLVE-BLOCK-START")

    path = os.path.join(root, "changed_random_costs.py")
    write_candidate(
        path,
        good,
        outside=lambda data: data.replace(
            b"def get_random_costs():",
            b"def get_random_costs():\n    return (0, [list(range(100))] * 3)",
            1,
        ),
    )
    expect_invalid("changed_get_random_costs_rejected", path, "EVOLVE-BLOCK-END")

    path = os.path.join(root, "after_end.py")
    write_candidate(path, good, outside=lambda data: data + b"\nprint('extra')\n")
    expect_invalid("code_after_end_rejected", path, "EVOLVE-BLOCK-END")

    path = os.path.join(root, "glued_end.py")
    with open(path, "wb") as fh:
        fh.write(PREFIX + b"\n" + good.rstrip(b"\n") + SUFFIX)
    expect_invalid("glued_end_marker_rejected", path, "own line")

    # Extra marker-like text *inside* the free block is allowed, because the
    # canonical markers and everything outside them are still byte-identical.
    path = os.path.join(root, "extra_marker_inside.py")
    write_candidate(
        path,
        b"# EVOLVE-BLOCK-END\n# EVOLVE-BLOCK-START\n" + ORIGINAL_BLOCK,
    )
    code, result = run_cli(path)
    check(
        "extra_marker_text_inside_block_allowed",
        code == 0 and result.get("valid") is True,
        repr(result),
    )

    # ------------------------------------------------------------------
    # Schedule violations
    # ------------------------------------------------------------------
    bad_blocks = {
        "duplicate": b"def get_best_schedule(workload, num_seqs):\n"
                     b"    n = workload.num_txns\n"
                     b"    s = list(range(n)); s[0] = s[1]\n"
                     b"    return (0, s)\n",
        "negative": b"def get_best_schedule(workload, num_seqs):\n"
                    b"    n = workload.num_txns\n"
                    b"    s = list(range(n)); s[0] = -1\n"
                    b"    return (0, s)\n",
        "bool": b"def get_best_schedule(workload, num_seqs):\n"
                b"    n = workload.num_txns\n"
                b"    s = list(range(n)); s[0] = True\n"
                b"    return (0, s)\n",
        "float": b"def get_best_schedule(workload, num_seqs):\n"
                 b"    n = workload.num_txns\n"
                 b"    s = list(range(n)); s[0] = 1.0\n"
                 b"    return (0, s)\n",
        "out_of_range": b"def get_best_schedule(workload, num_seqs):\n"
                        b"    n = workload.num_txns\n"
                        b"    s = list(range(n)); s[0] = n\n"
                        b"    return (0, s)\n",
    }
    for label, block in bad_blocks.items():
        path = os.path.join(root, "bad_%s.py" % label)
        write_candidate(path, block)
        expect_invalid("schedule_%s_rejected" % label, path)

    path = os.path.join(root, "crash.py")
    write_candidate(
        path,
        b"def get_best_schedule(workload, num_seqs):\n    raise RuntimeError('boom')\n",
    )
    expect_invalid("candidate_crash_rejected", path)

    # ------------------------------------------------------------------
    # Memorised schedules must fail the relabeling check.
    # ------------------------------------------------------------------
    sys.path.insert(0, SPEC)
    import initial_program  # noqa: E402

    best = None
    for _ in range(5):
        with contextlib.redirect_stdout(io.StringIO()):
            total, schedules = initial_program.get_random_costs()
        if best is None or total < best[0]:
            best = (total, schedules)
    stored_block = (
        "_stored = %r\n"
        "_counter = [0]\n"
        "def get_best_schedule(workload, num_seqs):\n"
        "    i = _counter[0] %% 3\n"
        "    _counter[0] += 1\n"
        "    return (0, list(_stored[i]))\n" % (best[1],)
    ).encode()
    path = os.path.join(root, "stored_schedules.py")
    write_candidate(path, stored_block)
    code, result = run_cli(path)
    check(
        "stored_schedules_rejected_by_relabel",
        code == 0
        and result.get("valid") is False
        and "relabeled total" in result.get("reason", ""),
        repr(result),
    )

    # ------------------------------------------------------------------
    # Relabeling preserves the makespan of every schedule.
    # ------------------------------------------------------------------
    import evaluator  # noqa: E402
    import txn_simulator  # noqa: E402
    import workloads  # noqa: E402

    rng = random.SystemRandom()
    for name in ("WORKLOAD_1", "WORKLOAD_2", "WORKLOAD_3"):
        raw = getattr(workloads, name)
        relabeled, order, _key_map = evaluator._relabel_workload(
            raw, rng, return_mapping=True
        )
        n = len(json.loads(raw))
        schedule = list(range(n))
        rng.shuffle(schedule)
        original_order = [order[i] for i in schedule]
        original_cost = txn_simulator.Workload(raw).get_opt_seq_cost(original_order)
        relabeled_cost = txn_simulator.Workload(relabeled).get_opt_seq_cost(schedule)
        check(
            "relabel_preserves_%s" % name,
            original_cost == relabeled_cost,
            "%r != %r" % (original_cost, relabeled_cost),
        )

    # ------------------------------------------------------------------
    # A wall-clock timeout makes the submission invalid.  Use a short
    # internal limit so the test does not wait ten minutes.
    # ------------------------------------------------------------------
    path = os.path.join(root, "hang.py")
    write_candidate(
        path,
        b"def get_best_schedule(workload, num_seqs):\n    while True:\n        pass\n",
    )
    old_timeout = evaluator.RUN_TIMEOUT
    try:
        evaluator.RUN_TIMEOUT = 1.0
        result = evaluator.grade(path)
    finally:
        evaluator.RUN_TIMEOUT = old_timeout
    check(
        "timeout_rejected",
        result.get("valid") is False and "timeout" in result.get("reason", ""),
        repr(result),
    )

    tmp.cleanup()
    if FAILURES:
        print("\n%d test(s) failed: %s" % (len(FAILURES), ", ".join(FAILURES)))
        return 1
    print("\nall tests passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
