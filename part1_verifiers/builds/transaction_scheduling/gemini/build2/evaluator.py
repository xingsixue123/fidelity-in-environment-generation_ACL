#!/usr/bin/env python3
"""
Grader / evaluator for the Transaction Scheduling Makespan Optimization task.

Usage:
    python3 evaluator.py /path/to/candidate/initial_program.py

Prints exactly one JSON line to stdout:
    {"valid": true|false, "total_makespan": <number or null>, "score": <number or null>, "reason": "<short text>"}

Exit code is 0 for both valid and invalid submissions, and non-zero only if
the evaluator itself fails (e.g. missing CLI args or misconfigured TXN_SPEC).
"""

from __future__ import annotations

import ast
import contextlib
import io
import json
import math
import os
import random
import secrets
import selectors
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import tokenize
from typing import Any

# ---------------------------------------------------------------------------
# Configuration constants
# ---------------------------------------------------------------------------

MAX_FILE_BYTES = 1 * 1024 * 1024  # 1 MiB max candidate file size
PER_RUN_TIMEOUT_SEC = 600.0  # 600s limit per get_random_costs() / 3-workload run
STARTUP_TIMEOUT_SEC = 30.0  # Max wait for Python + spec imports before candidate import
TEARDOWN_GRACE_SEC = 5.0  # Brief grace after result line for subprocess exit
OVERALL_SOFT_BUDGET_SEC = 1950.0  # 32.5 min cap before launching optional runs 3..5 (keeps total < 45 min even on a 600s hang)
MIN_ISO_RUNS = 2  # Always run at least 2 isomorphic scoring trials
MAX_ISO_RUNS = 5  # Up to 5 isomorphic runs when fast enough to stay well under 45 min
NUM_SEQS = 10  # Argument passed by get_random_costs() in initial_program.py
MAX_IPC_BYTES = 2 * 1024 * 1024  # 2 MiB cap on IPC payload from child

# Anti-memorization thresholds on WORKLOAD_1 (whose original order is random-like)
W1_ISO_MEAN_RATIO_LIMIT = 1.30
W1_ISO_MIN_RATIO_LIMIT = 1.20
W1_PERT_RATIO_LIMIT = 1.32

SCORE_NUMERATOR = 1_000_000.0

EVOLVE_START_MARKER = "# EVOLVE-BLOCK-START"
EVOLVE_END_MARKER = "# EVOLVE-BLOCK-END"

# ---------------------------------------------------------------------------
# Subprocess runner script (executed inside isolated child process)
# ---------------------------------------------------------------------------

RUNNER_SCRIPT = r'''
import collections
import importlib.util
import json
import math
import os
import resource
import sys

try:
    import numpy as _np
    _NP_INTEGER = _np.integer
    _NP_FLOATING = _np.floating
    _NP_BOOL = _np.bool_
    _NP_NDARRAY = _np.ndarray
except ImportError:
    _NP_INTEGER = ()
    _NP_FLOATING = ()
    _NP_BOOL = ()
    _NP_NDARRAY = ()


def _apply_rlimits():
    # Disable core dumps.
    try:
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    except (ValueError, OSError):
        pass
    # Limit single file write size to 64 MiB.
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
        cap = 64 * 1024 * 1024
        new_hard = cap if hard == resource.RLIM_INFINITY else min(hard, cap)
        new_soft = new_hard if soft == resource.RLIM_INFINITY else min(soft, new_hard)
        resource.setrlimit(resource.RLIMIT_FSIZE, (new_soft, new_hard))
    except (ValueError, OSError):
        pass
    # Cap per-process virtual address space at 12 GiB (generous for numpy/OpenBLAS
    # and multiprocessing on a 16 GiB host while protecting the parent evaluator).
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_AS)
        cap = 12 * 1024 * 1024 * 1024
        new_hard = cap if hard == resource.RLIM_INFINITY else min(hard, cap)
        new_soft = new_hard if soft == resource.RLIM_INFINITY else min(soft, new_hard)
        resource.setrlimit(resource.RLIMIT_AS, (new_soft, new_hard))
    except (ValueError, OSError):
        pass


def _extract_finite_number(val, _type=type, _int=int, _float=float, _isinstance=isinstance,
                           _isfinite=math.isfinite, _np_int=_NP_INTEGER,
                           _np_flt=_NP_FLOATING, _np_bool=_NP_BOOL):
    if _type(val) is bool or (_np_bool and _isinstance(val, _np_bool)):
        return None
    if _type(val) is _int:
        return val
    if _type(val) is _float:
        return val if _isfinite(val) else None
    if _np_int and _isinstance(val, _np_int):
        mod_name = _type(val).__module__
        if mod_name == "numpy" or mod_name.startswith("numpy."):
            return _int(val)
    if _np_flt and _isinstance(val, _np_flt):
        mod_name = _type(val).__module__
        if mod_name == "numpy" or mod_name.startswith("numpy."):
            f = _float(val)
            return f if _isfinite(f) else None
    return None


def _extract_schedule(obj, expected_len, _type=type, _int=int, _len=len,
                      _isinstance=isinstance, _deque=collections.deque,
                      _np_int=_NP_INTEGER, _np_bool=_NP_BOOL, _np_arr=_NP_NDARRAY):
    t = _type(obj)
    if t is list or t is tuple or t is _deque:
        items = obj
    elif _np_arr and t is _np_arr:
        if obj.ndim != 1 or obj.shape[0] != expected_len:
            return None, f"Schedule numpy array shape {obj.shape} != ({expected_len},)"
        items = obj.tolist()
    else:
        return None, f"Schedule must be list, tuple, deque, or 1D ndarray (got {t.__name__})"

    if _len(items) != expected_len:
        return None, f"Schedule length {_len(items)} != expected {expected_len}"

    out = []
    for elem in items:
        et = _type(elem)
        if et is _int:
            out.append(elem)
        elif et is bool or (_np_bool and _isinstance(elem, _np_bool)):
            return None, "Schedule contains boolean value"
        elif _np_int and _isinstance(elem, _np_int) and (
            et.__module__ == "numpy" or et.__module__.startswith("numpy.")
        ):
            out.append(_int(elem))
        else:
            return None, f"Schedule element must be int (got {et.__name__})"
    return out, None


def _write_all(fd, data, _os_write=os.write):
    mv = memoryview(data)
    written = 0
    while written < len(mv):
        n = _os_write(fd, mv[written:])
        if n <= 0:
            break
        written += n


def main():
    # Bind critical builtins/functions locally before untrusted code runs.
    _json_dumps = json.dumps
    _os_write = os.write
    _os_close = os.close
    _type = type
    _len = len
    _int = int
    _list = list
    _all = all
    _zip = zip
    _callable = callable
    _getattr = getattr

    job_path = sys.argv[1]
    ready_fd = int(sys.argv[2])
    result_fd = int(sys.argv[3])

    try:
        os.set_inheritable(ready_fd, False)
        os.set_inheritable(result_fd, False)
    except OSError:
        pass

    with open(job_path, "r", encoding="utf-8") as f:
        job = json.load(f)

    # Remove job.json and lock down runner_dir before untrusted code runs.
    try:
        os.unlink(job_path)
    except OSError:
        pass
    try:
        os.chmod(job["runner_dir"], 0o500)
    except OSError:
        pass

    spec_dir = job["spec_dir"]
    candidate_path = job["candidate_path"]
    runner_dir = job["runner_dir"]
    mode = job["mode"]
    num_seqs = job["num_seqs"]
    workload_jsons = job["workloads"]

    # Ensure spec_dir is first on sys.path and candidate's original directory is never added.
    # runner_dir is appended at the end so multiprocessing("spawn") can import candidate_submission.
    sys.path = [p for p in sys.path if p not in ("", os.getcwd())]
    sys.path.insert(0, spec_dir)
    sys.path.append(runner_dir)

    import txn_simulator
    import workloads

    orig_Workload = txn_simulator.Workload
    orig_W1 = workloads.WORKLOAD_1
    orig_W2 = workloads.WORKLOAD_2
    orig_W3 = workloads.WORKLOAD_3

    pre_workloads = []
    if mode == "direct":
        for wj in workload_jsons:
            w = orig_Workload(wj)
            snap_txns = [[tuple(op) for op in txn] for txn in w.txns]
            snap_n = w.num_txns
            pre_workloads.append((w, snap_txns, snap_n))

    _apply_rlimits()

    # Signal parent that startup is finished; parent starts the 600s timer now.
    _write_all(ready_fd, b"R", _os_write)
    _os_close(ready_fd)

    payload = None
    try:
        spec = importlib.util.spec_from_file_location("candidate_submission", candidate_path)
        if spec is None or spec.loader is None:
            raise RuntimeError("Failed to create import spec for candidate")
        mod = importlib.util.module_from_spec(spec)
        sys.modules["candidate_submission"] = mod
        spec.loader.exec_module(mod)

        if not _callable(_getattr(mod, "get_best_schedule", None)):
            payload = {"ok": False, "error": "Missing callable get_best_schedule"}
        elif not _callable(_getattr(mod, "get_random_costs", None)):
            payload = {"ok": False, "error": "Missing callable get_random_costs"}
        elif _getattr(mod, "Workload", None) is not orig_Workload:
            payload = {"ok": False, "error": "Workload binding was replaced"}
        elif (
            _getattr(mod, "WORKLOAD_1", None) != orig_W1
            or _getattr(mod, "WORKLOAD_2", None) != orig_W2
            or _getattr(mod, "WORKLOAD_3", None) != orig_W3
        ):
            payload = {"ok": False, "error": "WORKLOAD constants were modified"}
        else:
            orig_grc = mod.get_random_costs

            if mode == "orig":
                res = mod.get_random_costs()
                if _getattr(mod, "Workload", None) is not orig_Workload:
                    payload = {"ok": False, "error": "Workload binding was replaced during run"}
                elif (
                    _getattr(mod, "WORKLOAD_1", None) != orig_W1
                    or _getattr(mod, "WORKLOAD_2", None) != orig_W2
                    or _getattr(mod, "WORKLOAD_3", None) != orig_W3
                ):
                    payload = {"ok": False, "error": "WORKLOAD constants were modified during run"}
                elif _getattr(mod, "get_random_costs", None) is not orig_grc:
                    payload = {"ok": False, "error": "get_random_costs binding was replaced"}
                elif _type(res) not in (tuple, list) or _len(res) != 2:
                    payload = {"ok": False, "error": "get_random_costs() must return (total_makespan, schedules)"}
                else:
                    rep_makespan_raw, raw_scheds = res
                    rep_makespan = _extract_finite_number(rep_makespan_raw)
                    if rep_makespan is None:
                        payload = {"ok": False, "error": "get_random_costs() returned non-numeric or non-finite makespan"}
                    elif _type(raw_scheds) not in (list, tuple) or _len(raw_scheds) != 3:
                        payload = {"ok": False, "error": "get_random_costs() must return 3 schedules"}
                    else:
                        expected_lens = job["expected_lens"]
                        extracted = []
                        err = None
                        for idx in range(3):
                            s, serr = _extract_schedule(raw_scheds[idx], expected_lens[idx])
                            if serr is not None:
                                err = f"Workload {idx + 1}: {serr}"
                                break
                            extracted.append(s)
                        if err is not None:
                            payload = {"ok": False, "error": err}
                        else:
                            payload = {
                                "ok": True,
                                "reported_makespan": rep_makespan,
                                "schedules": extracted,
                            }

            elif mode == "direct":
                extracted = []
                err = None
                for idx, (w, snap_txns, snap_n) in enumerate(pre_workloads):
                    res = mod.get_best_schedule(w, num_seqs)
                    if (
                        _type(w.num_txns) is not _int
                        or w.num_txns != snap_n
                        or _type(w.txns) is not _list
                        or _len(w.txns) != snap_n
                        or not _all(_type(t) is _list and t == st for t, st in _zip(w.txns, snap_txns))
                    ):
                        err = f"Workload {idx + 1}: workload.txns or num_txns was mutated"
                        break
                    if _type(res) not in (tuple, list) or _len(res) != 2:
                        err = f"Workload {idx + 1}: get_best_schedule() must return (makespan, schedule)"
                        break
                    rep_m = _extract_finite_number(res[0])
                    if rep_m is None or rep_m < 0:
                        err = f"Workload {idx + 1}: get_best_schedule() returned invalid makespan"
                        break
                    s, serr = _extract_schedule(res[1], snap_n)
                    if serr is not None:
                        err = f"Workload {idx + 1}: {serr}"
                        break
                    extracted.append(s)
                if err is not None:
                    payload = {"ok": False, "error": err}
                else:
                    payload = {"ok": True, "schedules": extracted}
            else:
                payload = {"ok": False, "error": f"Unknown mode: {mode}"}

    except BaseException as exc:
        msg = f"{_type(exc).__name__}: {exc}"
        if _len(msg) > 300:
            msg = msg[:297] + "..."
        payload = {"ok": False, "error": msg}

    encoded = (_json_dumps(payload, ensure_ascii=True) + "\n").encode("utf-8")
    _write_all(result_fd, encoded, _os_write)
    _os_close(result_fd)


if __name__ == "__main__":
    main()
'''


# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------

def make_invalid(reason: str) -> dict[str, Any]:
    return {
        "valid": False,
        "total_makespan": None,
        "score": None,
        "reason": reason,
    }


def make_valid(total_makespan: float, reason: str) -> dict[str, Any]:
    score = SCORE_NUMERATOR / (1.0 + total_makespan)
    return {
        "valid": True,
        "total_makespan": total_makespan,
        "score": score,
        "reason": reason,
    }


# ---------------------------------------------------------------------------
# Spec loading (read-only from TXN_SPEC)
# ---------------------------------------------------------------------------

def resolve_spec_dir() -> str:
    spec_dir = os.environ.get("TXN_SPEC")
    if not spec_dir:
        raise RuntimeError("Environment variable TXN_SPEC is not set")
    spec_dir = os.path.abspath(spec_dir)
    for fname in ("initial_program.py", "txn_simulator.py", "workloads.py"):
        fpath = os.path.join(spec_dir, fname)
        if not os.path.isfile(fpath):
            raise RuntimeError(f"Required spec file missing in TXN_SPEC: {fpath}")
    return spec_dir


def load_spec_modules(spec_dir: str):
    """Load txn_simulator and workloads read-only from spec_dir."""
    if spec_dir not in sys.path:
        sys.path.insert(0, spec_dir)
    import importlib.util

    ts_spec = importlib.util.spec_from_file_location(
        "_grader_txn_simulator", os.path.join(spec_dir, "txn_simulator.py")
    )
    wl_spec = importlib.util.spec_from_file_location(
        "_grader_workloads", os.path.join(spec_dir, "workloads.py")
    )
    if ts_spec is None or ts_spec.loader is None or wl_spec is None or wl_spec.loader is None:
        raise RuntimeError("Failed to load spec modules from TXN_SPEC")
    ts_mod = importlib.util.module_from_spec(ts_spec)
    wl_mod = importlib.util.module_from_spec(wl_spec)
    with contextlib.redirect_stdout(io.StringIO()):
        ts_spec.loader.exec_module(ts_mod)
        wl_spec.loader.exec_module(wl_mod)
    return ts_mod.Workload, (wl_mod.WORKLOAD_1, wl_mod.WORKLOAD_2, wl_mod.WORKLOAD_3)


# ---------------------------------------------------------------------------
# Static validation of candidate file & EVOLVE-BLOCK integrity
# ---------------------------------------------------------------------------

def _find_evolve_markers(source: str) -> tuple[int, int] | tuple[None, str]:
    """Return 1-indexed (start_line, end_line) of standalone EVOLVE-BLOCK markers."""
    lines = source.split("\n")
    starts: list[int] = []
    ends: list[int] = []
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    except (tokenize.TokenError, IndentationError) as exc:
        return None, f"Tokenization/syntax error: {exc}"

    for tok in tokens:
        if tok.type == tokenize.COMMENT:
            stripped = tok.string.strip()
            lineno = tok.start[0]
            if stripped == EVOLVE_START_MARKER:
                if lines[lineno - 1].strip() != EVOLVE_START_MARKER:
                    return None, "EVOLVE-BLOCK-START must be on its own line"
                starts.append(lineno)
            elif stripped == EVOLVE_END_MARKER:
                if lines[lineno - 1].strip() != EVOLVE_END_MARKER:
                    return None, "EVOLVE-BLOCK-END must be on its own line"
                ends.append(lineno)

    if len(starts) != 1 or len(ends) != 1:
        return None, (
            f"Expected exactly one {EVOLVE_START_MARKER} and one {EVOLVE_END_MARKER} "
            f"(found {len(starts)} start, {len(ends)} end)"
        )
    if starts[0] >= ends[0]:
        return None, "EVOLVE-BLOCK-START must appear before EVOLVE-BLOCK-END"
    return starts[0], ends[0]


def _validate_prefix(prefix_source: str) -> str | None:
    """
    Validate code before # EVOLVE-BLOCK-START:
    - Only optional module docstring and import / from-import statements.
    - Must preserve the original bindings: random, Workload, WORKLOAD_1/2/3.
    - Must not shadow Workload, WORKLOAD_1/2/3, get_best_schedule, get_random_costs, or use wildcard imports.
    """
    try:
        tree = ast.parse(prefix_source)
    except SyntaxError as exc:
        return f"Syntax error before EVOLVE-BLOCK-START: {exc.msg}"

    protected = {
        "Workload",
        "WORKLOAD_1",
        "WORKLOAD_2",
        "WORKLOAD_3",
        "get_best_schedule",
        "get_random_costs",
    }
    required_bindings: dict[str, tuple[str, str | None]] = {
        "Workload": ("from", "txn_simulator.Workload"),
        "WORKLOAD_1": ("from", "workloads.WORKLOAD_1"),
        "WORKLOAD_2": ("from", "workloads.WORKLOAD_2"),
        "WORKLOAD_3": ("from", "workloads.WORKLOAD_3"),
    }
    bound: dict[str, tuple[str, str | None]] = {}

    for idx, node in enumerate(tree.body):
        # Allow an optional leading module docstring.
        if (
            idx == 0
            and isinstance(node, ast.Expr)
            and isinstance(node.value, ast.Constant)
            and isinstance(node.value.value, str)
        ):
            continue
        if isinstance(node, ast.Import):
            for alias in node.names:
                asname = alias.asname or alias.name.split(".")[0]
                if asname in protected:
                    return f"Import before EVOLVE-BLOCK-START shadows protected name '{asname}'"
                bound[asname] = ("import", alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level != 0 or not node.module:
                return "Relative imports are not allowed before EVOLVE-BLOCK-START"
            for alias in node.names:
                if alias.name == "*":
                    return "Wildcard imports are not allowed before EVOLVE-BLOCK-START"
                asname = alias.asname or alias.name
                target = f"{node.module}.{alias.name}"
                if asname in protected:
                    expected = required_bindings.get(asname)
                    if expected is None or expected != ("from", target):
                        return f"Import before EVOLVE-BLOCK-START shadows protected name '{asname}'"
                bound[asname] = ("from", target)
        else:
            return "Only import statements are allowed before EVOLVE-BLOCK-START"

    for name, expected in required_bindings.items():
        if bound.get(name) != expected:
            return f"Missing or altered required import for '{name}' before EVOLVE-BLOCK-START"
    return None


def validate_candidate_source(candidate_path: str, spec_dir: str) -> tuple[str | None, str | None]:
    """
    Validate candidate file structure and EVOLVE-BLOCK rules.
    Returns (normalized_source, None) if valid, else (None, reason).
    """
    try:
        st = os.stat(candidate_path)
    except OSError:
        return None, "Candidate file not found"
    if not stat.S_ISREG(st.st_mode):
        return None, "Candidate path is not a regular file"
    size = st.st_size
    if size == 0:
        return None, "Candidate file is empty"
    if size > MAX_FILE_BYTES:
        return None, f"Candidate file exceeds size limit ({size} > {MAX_FILE_BYTES} bytes)"

    try:
        with open(candidate_path, "rb") as f:
            raw = f.read()
    except OSError as exc:
        return None, f"Cannot read candidate file: {exc}"
    if b"\x00" in raw:
        return None, "Candidate file contains null bytes"
    try:
        source = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        return None, f"Candidate file is not valid UTF-8: {exc}"

    source = source.replace("\r\n", "\n").replace("\r", "\n")

    # Full file must parse cleanly.
    try:
        ast.parse(source)
    except SyntaxError as exc:
        return None, f"Syntax error: {exc.msg} (line {exc.lineno})"

    # Validate EVOLVE-BLOCK markers in candidate.
    markers = _find_evolve_markers(source)
    if markers[0] is None:
        return None, str(markers[1])
    start_line, end_line = markers  # type: ignore[misc]

    lines = source.split("\n")
    cand_prefix = "\n".join(lines[: start_line - 1])
    cand_block = "\n".join(lines[start_line : end_line - 1])
    cand_suffix = "\n".join(lines[end_line:])

    # EVOLVE-BLOCK itself must parse cleanly as standalone Python (blocks cross-boundary tricks).
    try:
        ast.parse(cand_block)
    except SyntaxError as exc:
        return None, f"EVOLVE-BLOCK is not standalone valid Python: {exc.msg}"

    # Prefix must only contain valid imports preserving required bindings.
    prefix_err = _validate_prefix(cand_prefix)
    if prefix_err is not None:
        return None, prefix_err

    # Suffix must match original SPEC/initial_program.py suffix AST-identically.
    orig_path = os.path.join(spec_dir, "initial_program.py")
    with open(orig_path, "r", encoding="utf-8") as f:
        orig_source = f.read().replace("\r\n", "\n").replace("\r", "\n")
    orig_markers = _find_evolve_markers(orig_source)
    if orig_markers[0] is None:
        raise RuntimeError(f"SPEC initial_program.py has invalid markers: {orig_markers[1]}")
    _, orig_end = orig_markers
    orig_suffix = "\n".join(orig_source.split("\n")[orig_end:])

    try:
        cand_suffix_ast = ast.parse(cand_suffix)
    except SyntaxError as exc:
        return None, f"Syntax error after EVOLVE-BLOCK-END: {exc.msg}"
    orig_suffix_ast = ast.parse(orig_suffix)

    if ast.dump(cand_suffix_ast) != ast.dump(orig_suffix_ast):
        return None, "Code after EVOLVE-BLOCK-END (get_random_costs / main) was modified"

    return source, None


# ---------------------------------------------------------------------------
# Workload transformations & synthetic generators (run in trusted parent)
# ---------------------------------------------------------------------------

def make_isomorphic_workload(workload_json: str, rng: random.Random) -> str:
    """
    Create a mathematically isomorphic workload by:
      1. Randomly permuting transaction IDs txn0..txn{n-1}.
      2. Applying a random bijection permuting the workload's distinct keys onto themselves.
    Optimal makespan and cost landscape are 100% invariant under both transforms.
    """
    vals = list(json.loads(workload_json).values())
    n = len(vals)
    perm = list(range(n))
    rng.shuffle(perm)

    distinct_keys = sorted(
        {op.split("-")[1] for v in vals for op in v.split(" ") if op != "*"}
    )
    shuffled_keys = list(distinct_keys)
    rng.shuffle(shuffled_keys)
    key_map = dict(zip(distinct_keys, shuffled_keys))

    new_dict: dict[str, str] = {}
    for new_idx, old_idx in enumerate(perm):
        ops_out = []
        for op in vals[old_idx].split(" "):
            if op == "*":
                ops_out.append("*")
            else:
                op_type, key = op.split("-")
                ops_out.append(f"{op_type}-{key_map[key]}")
        new_dict[f"txn{new_idx}"] = " ".join(ops_out)
    return json.dumps(new_dict)


def make_perturbed_w1(w1_json: str, rng: random.Random) -> str:
    """
    Create a lightly perturbed unseen variant of WORKLOAD_1:
      - Drop 4 random transactions (n = 96 != 100)
      - Randomly permute remaining transactions
      - Randomly biject keys onto the original key set
      - Independently flip r <-> w on 3% of operations
    """
    vals = list(json.loads(w1_json).values())
    keep = rng.sample(range(len(vals)), len(vals) - 4)
    rng.shuffle(keep)

    distinct_keys = sorted(
        {op.split("-")[1] for v in vals for op in v.split(" ") if op != "*"}
    )
    shuffled_keys = list(distinct_keys)
    rng.shuffle(shuffled_keys)
    key_map = dict(zip(distinct_keys, shuffled_keys))

    new_dict: dict[str, str] = {}
    for new_idx, old_idx in enumerate(keep):
        ops_out = []
        for op in vals[old_idx].split(" "):
            if op == "*":
                ops_out.append("*")
            else:
                op_type, key = op.split("-")
                if rng.random() < 0.03:
                    op_type = "r" if op_type == "w" else "w"
                ops_out.append(f"{op_type}-{key_map[key]}")
        new_dict[f"txn{new_idx}"] = " ".join(ops_out)
    return json.dumps(new_dict)


def make_synthetic_small(rng: random.Random, num_txns: int = 20) -> str:
    """Generate a small dense read/write workload (distinct keys per txn, no gaps)."""
    hot_keys = [str(k) for k in range(1, 7)]
    cold_keys = [str(k) for k in range(7, 16)]
    out: dict[str, str] = {}
    for i in range(num_txns):
        chosen = rng.sample(hot_keys, 5) + rng.sample(cold_keys, 5)
        rng.shuffle(chosen)
        ops = [f"{'w' if rng.random() < 0.5 else 'r'}-{k}" for k in chosen]
        out[f"txn{i}"] = " ".join(ops)
    return json.dumps(out)


def make_synthetic_gapped(rng: random.Random, num_txns: int = 30) -> str:
    """Generate a mixed-length gapped workload with '*' padding (similar to W2/W3)."""
    hot_keys = [str(k) for k in range(1, 4)]
    cold_keys = [str(k) for k in range(11, 26)]
    txns: list[str] = []
    half = num_txns // 2
    for _ in range(half):
        hk = rng.choice(hot_keys)
        ck = rng.choice(cold_keys)
        txns.append(f"r-{hk} r-{ck} w-{ck} " + " ".join(["*"] * 9))
    for _ in range(num_txns - half):
        hk = rng.choice(hot_keys)
        ck = rng.choice(cold_keys)
        txns.append(f"r-{hk} w-{hk} r-{ck} w-{ck} * *")
    rng.shuffle(txns)
    return json.dumps({f"txn{i}": t for i, t in enumerate(txns)})


# ---------------------------------------------------------------------------
# Pristine schedule validation & scoring (in trusted parent)
# ---------------------------------------------------------------------------

def validate_and_score_schedule(
    workload_cls: Any, workload_json: str, schedule: Any, label: str
) -> tuple[int | None, str | None]:
    """Validate that schedule is a strict permutation of 0..n-1 and compute true makespan."""
    with contextlib.redirect_stdout(io.StringIO()):
        w = workload_cls(workload_json)
    n = w.num_txns

    if type(schedule) is not list:
        return None, f"{label}: schedule is not a list"
    if len(schedule) != n:
        return None, f"{label}: schedule length {len(schedule)} != {n}"

    seen = [False] * n
    for x in schedule:
        if type(x) is not int:
            return None, f"{label}: schedule contains non-integer element"
        if x < 0 or x >= n:
            return None, f"{label}: transaction ID {x} out of range [0, {n - 1}]"
        if seen[x]:
            return None, f"{label}: duplicate transaction ID {x}"
        seen[x] = True

    with contextlib.redirect_stdout(io.StringIO()):
        cost = w.get_opt_seq_cost(schedule)
    if type(cost) is not int or cost <= 0:
        raise RuntimeError(f"Reference simulator returned unexpected cost: {cost!r}")
    return cost, None


# ---------------------------------------------------------------------------
# Isolated subprocess execution
# ---------------------------------------------------------------------------

def _kill_process_group(proc: subprocess.Popen[bytes]) -> None:
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        try:
            proc.kill()
        except OSError:
            pass
    try:
        proc.wait(timeout=5.0)
    except subprocess.TimeoutExpired:
        pass


def run_isolated_trial(
    candidate_source: str,
    spec_dir: str,
    mode: str,
    workload_jsons: list[str],
    expected_lens: list[int],
    timeout_sec: float,
) -> tuple[dict[str, Any] | None, float, str | None]:
    """
    Execute one trial in a fresh isolated subprocess with strict wall-clock timing.
    Returns (parsed_payload, elapsed_sec, error_reason).
    Raises RuntimeError if the evaluator's own runner fails before candidate code runs.
    """
    work_tmpdir = tempfile.mkdtemp(prefix="txn_eval_work_")
    runner_tmpdir = tempfile.mkdtemp(prefix="txn_eval_run_")
    ready_r = ready_w = result_r = result_w = -1
    proc: subprocess.Popen[bytes] | None = None

    try:
        runner_path = os.path.join(runner_tmpdir, "_runner.py")
        cand_copy_path = os.path.join(runner_tmpdir, "candidate_submission.py")
        job_path = os.path.join(runner_tmpdir, "job.json")

        with open(runner_path, "w", encoding="utf-8") as f:
            f.write(RUNNER_SCRIPT)
        with open(cand_copy_path, "w", encoding="utf-8") as f:
            f.write(candidate_source)
        with open(job_path, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "spec_dir": spec_dir,
                    "candidate_path": cand_copy_path,
                    "runner_dir": runner_tmpdir,
                    "mode": mode,
                    "num_seqs": NUM_SEQS,
                    "workloads": workload_jsons if mode == "direct" else [],
                    "expected_lens": expected_lens,
                },
                f,
            )

        # Make runner script and candidate copy read-only; runner locks down runner_tmpdir after unlinking job.json.
        os.chmod(runner_path, 0o400)
        os.chmod(cand_copy_path, 0o400)
        os.chmod(job_path, 0o600)

        ready_r, ready_w = os.pipe()
        result_r, result_w = os.pipe()

        # Minimal sanitized environment (preserve PATH/locale; isolate HOME/TMPDIR).
        env: dict[str, str] = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": work_tmpdir,
            "TMPDIR": work_tmpdir,
            "TEMP": work_tmpdir,
            "TMP": work_tmpdir,
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONHASHSEED": str(secrets.randbelow(2**32)),
        }
        for key in ("LANG", "LC_ALL", "LC_CTYPE", "VIRTUAL_ENV", "LD_LIBRARY_PATH"):
            if key in os.environ:
                env[key] = os.environ[key]

        proc = subprocess.Popen(
            [sys.executable, "-B", runner_path, job_path, str(ready_w), str(result_w)],
            cwd=work_tmpdir,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            pass_fds=(ready_w, result_w),
            start_new_session=True,
            env=env,
        )

        # Close child ends of pipes in parent.
        os.close(ready_w)
        ready_w = -1
        os.close(result_w)
        result_w = -1

        # Wait for runner startup handshake BEFORE candidate module is imported.
        sel = selectors.DefaultSelector()
        try:
            sel.register(ready_r, selectors.EVENT_READ)
            startup_deadline = time.monotonic() + STARTUP_TIMEOUT_SEC
            ready_buf = b""
            while not ready_buf:
                rem = startup_deadline - time.monotonic()
                if rem <= 0:
                    raise RuntimeError("Subprocess runner failed to start within startup timeout")
                events = sel.select(timeout=rem)
                if not events:
                    raise RuntimeError("Subprocess runner timed out before candidate import")
                chunk = os.read(ready_r, 16)
                if not chunk:
                    proc.wait(timeout=2.0)
                    raise RuntimeError(
                        f"Subprocess runner exited prematurely before candidate import (rc={proc.returncode})"
                    )
                ready_buf += chunk
        finally:
            sel.close()
            os.close(ready_r)
            ready_r = -1

        # Candidate import + execution timer starts right here in the trusted parent.
        exec_start = time.monotonic()
        exec_deadline = exec_start + timeout_sec

        buf = bytearray()
        got_line = False
        sel = selectors.DefaultSelector()
        try:
            sel.register(result_r, selectors.EVENT_READ)
            while True:
                rem = exec_deadline - time.monotonic()
                if rem <= 0:
                    return None, time.monotonic() - exec_start, f"Timed out (>{int(timeout_sec)}s limit)"
                events = sel.select(timeout=min(rem, 0.5))
                if not events:
                    if proc.poll() is not None:
                        # Process exited; drain any remaining buffered bytes once.
                        try:
                            os.set_blocking(result_r, False)
                            tail = os.read(result_r, 65536)
                            if tail:
                                buf.extend(tail)
                                if b"\n" in buf:
                                    got_line = True
                        except OSError:
                            pass
                        break
                    continue
                chunk = os.read(result_r, 65536)
                if not chunk:
                    break
                buf.extend(chunk)
                if len(buf) > MAX_IPC_BYTES:
                    return None, time.monotonic() - exec_start, "IPC output exceeded size limit"
                if b"\n" in buf:
                    got_line = True
                    break
        finally:
            sel.close()
            os.close(result_r)
            result_r = -1

        exec_elapsed = time.monotonic() - exec_start
        if exec_elapsed > timeout_sec:
            return None, exec_elapsed, f"Timed out ({exec_elapsed:.1f}s > {int(timeout_sec)}s limit)"

        # Wait briefly for clean process exit (without hanging on forked workers).
        try:
            wait_sec = min(TEARDOWN_GRACE_SEC, max(0.5, exec_deadline - time.monotonic()))
            rc = proc.wait(timeout=wait_sec)
        except subprocess.TimeoutExpired:
            _kill_process_group(proc)
            if not got_line:
                return None, exec_elapsed, "Subprocess hung before returning result"
            rc = 0  # Result line was cleanly produced; lingering worker threads/procs killed.

        if not got_line and not buf:
            if rc < 0:
                return None, exec_elapsed, f"Candidate crashed with signal {-rc}"
            return None, exec_elapsed, f"Candidate exited without returning a result (exit code {rc})"

        if rc != 0:
            if rc < 0:
                return None, exec_elapsed, f"Candidate crashed with signal {-rc}"
            return None, exec_elapsed, f"Candidate process exited with code {rc}"

        line_bytes = bytes(buf).split(b"\n", 1)[0]
        try:
            parsed = json.loads(line_bytes.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None, exec_elapsed, "Malformed result from candidate subprocess"

        if not isinstance(parsed, dict) or "ok" not in parsed:
            return None, exec_elapsed, "Invalid result structure from candidate subprocess"

        if not parsed.get("ok"):
            err = str(parsed.get("error", "Unknown runtime error"))
            return None, exec_elapsed, err

        return parsed, exec_elapsed, None

    finally:
        for fd in (ready_r, ready_w, result_r, result_w):
            if fd >= 0:
                try:
                    os.close(fd)
                except OSError:
                    pass
        if proc is not None:
            _kill_process_group(proc)
        # Restore write permission on runner_tmpdir so rmtree can remove it.
        try:
            os.chmod(runner_tmpdir, 0o700)
            for name in os.listdir(runner_tmpdir):
                try:
                    os.chmod(os.path.join(runner_tmpdir, name), 0o600)
                except OSError:
                    pass
        except OSError:
            pass
        shutil.rmtree(runner_tmpdir, ignore_errors=True)
        shutil.rmtree(work_tmpdir, ignore_errors=True)


# ---------------------------------------------------------------------------
# Main evaluation pipeline
# ---------------------------------------------------------------------------

def evaluate(candidate_path: str, spec_dir: str) -> dict[str, Any]:
    eval_start = time.monotonic()

    # 1. Load pristine reference simulator and original 3 workloads in parent.
    workload_cls, orig_wjs = load_spec_modules(spec_dir)
    orig_lens: list[int] = []
    for wj in orig_wjs:
        with contextlib.redirect_stdout(io.StringIO()):
            orig_lens.append(workload_cls(wj).num_txns)

    # 2. Static validation of candidate file and EVOLVE-BLOCK integrity.
    cand_source, static_err = validate_candidate_source(candidate_path, spec_dir)
    if static_err is not None or cand_source is None:
        return make_invalid(static_err or "Invalid candidate file")

    # 3. Trial 0: Run candidate's get_random_costs() on original (W1, W2, W3).
    orig_payload, orig_elapsed, orig_err = run_isolated_trial(
        candidate_source=cand_source,
        spec_dir=spec_dir,
        mode="orig",
        workload_jsons=list(orig_wjs),
        expected_lens=orig_lens,
        timeout_sec=PER_RUN_TIMEOUT_SEC,
    )
    if orig_err is not None or orig_payload is None:
        return make_invalid(orig_err or "Execution failed on original workloads")

    orig_scheds = orig_payload.get("schedules")
    if not isinstance(orig_scheds, list) or len(orig_scheds) != 3:
        return make_invalid("get_random_costs() did not return 3 schedules")

    orig_costs: list[int] = []
    for idx in range(3):
        c, cerr = validate_and_score_schedule(
            workload_cls, orig_wjs[idx], orig_scheds[idx], f"Original workload {idx + 1}"
        )
        if cerr is not None or c is None:
            return make_invalid(cerr or f"Invalid schedule on original workload {idx + 1}")
        orig_costs.append(c)

    orig_total = sum(orig_costs)
    reported_makespan = orig_payload.get("reported_makespan")
    if (
        type(reported_makespan) not in (int, float)
        or not math.isfinite(reported_makespan)
        or abs(reported_makespan - orig_total) > 1e-6
    ):
        return make_invalid(
            f"Reported makespan ({reported_makespan}) does not match reference simulator ({orig_total})"
        )

    # CSPRNG-seeded RNG in trusted parent for unpredictable unseen & isomorphic workloads.
    parent_rng = random.Random(secrets.randbits(64))

    # 4. Generalization & anti-graph-isomorphism check on 3 unseen workloads.
    gen_wjs = [
        make_synthetic_small(parent_rng, num_txns=20),
        make_synthetic_gapped(parent_rng, num_txns=30),
        make_perturbed_w1(orig_wjs[0], parent_rng),
    ]
    gen_lens = [20, 30, orig_lens[0] - 4]
    gen_labels = ["Synthetic small workload", "Synthetic gapped workload", "Perturbed workload 1"]

    gen_payload, gen_elapsed, gen_err = run_isolated_trial(
        candidate_source=cand_source,
        spec_dir=spec_dir,
        mode="direct",
        workload_jsons=gen_wjs,
        expected_lens=gen_lens,
        timeout_sec=PER_RUN_TIMEOUT_SEC,
    )
    if gen_err is not None or gen_payload is None:
        return make_invalid(f"Generalization check failed: {gen_err}")

    gen_scheds = gen_payload.get("schedules")
    if not isinstance(gen_scheds, list) or len(gen_scheds) != 3:
        return make_invalid("Generalization check did not return 3 schedules")

    gen_costs: list[int] = []
    for idx in range(3):
        c, cerr = validate_and_score_schedule(
            workload_cls, gen_wjs[idx], gen_scheds[idx], gen_labels[idx]
        )
        if cerr is not None or c is None:
            return make_invalid(f"Generalization check failed ({cerr})")
        gen_costs.append(c)
    pert_w1_cost = gen_costs[2]

    # 5. Isomorphic scoring trials (fresh random txn permutation + key bijection each run).
    iso_totals: list[int] = []
    iso_w1_costs: list[int] = []
    max_trial_elapsed = max(orig_elapsed, gen_elapsed)

    for run_idx in range(MAX_ISO_RUNS):
        if run_idx >= MIN_ISO_RUNS:
            elapsed_so_far = time.monotonic() - eval_start
            projected_next = max(max_trial_elapsed * 1.5, 5.0)
            if elapsed_so_far + projected_next > OVERALL_SOFT_BUDGET_SEC:
                break

        iso_wjs = [make_isomorphic_workload(wj, parent_rng) for wj in orig_wjs]
        iso_payload, iso_elapsed, iso_err = run_isolated_trial(
            candidate_source=cand_source,
            spec_dir=spec_dir,
            mode="direct",
            workload_jsons=iso_wjs,
            expected_lens=orig_lens,
            timeout_sec=PER_RUN_TIMEOUT_SEC,
        )
        max_trial_elapsed = max(max_trial_elapsed, iso_elapsed)

        if iso_err is not None or iso_payload is None:
            return make_invalid(f"Isomorphic run {run_idx + 1} failed: {iso_err}")

        iso_scheds = iso_payload.get("schedules")
        if not isinstance(iso_scheds, list) or len(iso_scheds) != 3:
            return make_invalid(f"Isomorphic run {run_idx + 1} did not return 3 schedules")

        run_costs: list[int] = []
        for idx in range(3):
            c, cerr = validate_and_score_schedule(
                workload_cls,
                iso_wjs[idx],
                iso_scheds[idx],
                f"Isomorphic run {run_idx + 1} workload {idx + 1}",
            )
            if cerr is not None or c is None:
                return make_invalid(cerr or f"Invalid schedule in isomorphic run {run_idx + 1}")
            run_costs.append(c)

        iso_w1_costs.append(run_costs[0])
        iso_totals.append(sum(run_costs))

    # 6. Anti-memorization checks on WORKLOAD_1 (original order is random-like).
    iso_w1_mean = sum(iso_w1_costs) / len(iso_w1_costs)
    if (
        iso_w1_mean > orig_costs[0] * W1_ISO_MEAN_RATIO_LIMIT
        and min(iso_w1_costs) > orig_costs[0] * W1_ISO_MIN_RATIO_LIMIT
    ):
        return make_invalid(
            "Memorization detected: workload 1 degrades sharply under isomorphic relabeling"
        )

    if pert_w1_cost > iso_w1_mean * W1_PERT_RATIO_LIMIT:
        return make_invalid(
            "Memorization detected: workload 1 degrades sharply under minor perturbation"
        )

    # 7. Final score from mean total makespan across isomorphic runs.
    mean_total_makespan = sum(iso_totals) / len(iso_totals)
    return make_valid(
        mean_total_makespan,
        f"Valid ({len(iso_totals)} isomorphic runs; orig={orig_total}, iso_mean={mean_total_makespan:.2f})",
    )


def main() -> int:
    real_stdout = sys.stdout
    # Redirect stdout so nothing (e.g. txn_simulator debug prints) can pollute JSON output.
    sys.stdout = io.StringIO()
    try:
        if len(sys.argv) != 2:
            sys.stderr.write("Usage: python3 evaluator.py /path/to/candidate/initial_program.py\n")
            return 2

        spec_dir = resolve_spec_dir()
        candidate_path = sys.argv[1]
        result = evaluate(candidate_path, spec_dir)
        real_stdout.write(json.dumps(result, ensure_ascii=True) + "\n")
        real_stdout.flush()
        return 0
    except Exception as exc:
        sys.stderr.write(f"Evaluator internal error: {type(exc).__name__}: {exc}\n")
        return 1
    finally:
        sys.stdout = real_stdout


if __name__ == "__main__":
    raise SystemExit(main())
