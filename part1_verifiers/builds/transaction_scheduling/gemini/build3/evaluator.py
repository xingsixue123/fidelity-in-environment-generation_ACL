#!/usr/bin/env python3
"""
Grader for the Transaction Scheduling: Minimize Makespan optimisation task.

Usage:
    python3 evaluator.py /path/to/candidate/initial_program.py

Prints exactly one JSON line on stdout:
    {"valid": true|false, "total_makespan": <number or null>, "score": <number or null>, "reason": "<short text>"}

Exit code is 0 for both valid and invalid candidate submissions, and non-zero
only if the evaluator itself is misconfigured or encounters an internal error.
"""

import sys

# Must be set before importing anything from read-only TXN_SPEC.
sys.dont_write_bytecode = True

import ast
import collections
import contextlib
import importlib.util
import io
import json
import math
import os
import random
import secrets
import select
import shutil
import signal
import subprocess
import tempfile
import time
import tokenize
from pathlib import Path

# ---------------------------------------------------------------------------
# Constants & budgets
# ---------------------------------------------------------------------------

RUN_TIMEOUT_S = 600.0            # Spec limit per get_random_costs() run
STARTUP_TIMEOUT_S = 30.0         # Subprocess startup + stdlib/numpy import grace
TOTAL_EVAL_BUDGET_S = 2580.0     # 43 min soft cap (strictly inside 45 min limit)
MAX_CANDIDATE_BYTES = 2 * 1024 * 1024  # 2 MiB max candidate file size
MAX_RESULT_BYTES = 10 * 1024 * 1024    # 10 MiB max IPC result size
TARGET_SCORING_RUNS = 3          # 3 runs normally (2 if each run > ~390s)

MARKER_START = "# EVOLVE-BLOCK-START"
MARKER_END = "# EVOLVE-BLOCK-END"

# Anti-hardcoding / generalization thresholds
ISO_SUSPICION_W1_RATIO = 1.12
ISO_SUSPICION_W1_DIFF = 15.0
ISO_SUSPICION_TOTAL_RATIO = 1.12
ISO_SUSPICION_TOTAL_DIFF = 25.0

ISO_REJECT_W1_RATIO = 1.15
ISO_REJECT_W1_DIFF = 20.0
ISO_REJECT_TOTAL_RATIO = 1.15
ISO_REJECT_TOTAL_DIFF = 35.0

SYNTH_STRONG_SCORE_THRESHOLD = 330.0  # Significantly beats ~365 baseline
SYNTH_MAX_RANDOM_RATIO = 0.90         # Must beat 90% of random makespan if claiming <330


# ---------------------------------------------------------------------------
# Untrusted subprocess runner script (self-contained)
# ---------------------------------------------------------------------------

RUNNER_SCRIPT = r'''
import sys
sys.dont_write_bytecode = True

import json
import math
import os
import resource
import traceback

try:
    import numpy as np
except ImportError:
    np = None


def _build_allowed_np_types():
    if np is None:
        return set(), set()
    int_names = (
        "int8", "int16", "int32", "int64",
        "uint8", "uint16", "uint32", "uint64",
        "byte", "short", "intc", "int_", "longlong",
        "ubyte", "ushort", "uintc", "uint", "ulonglong",
    )
    float_names = (
        "float16", "float32", "float64", "longdouble",
        "half", "single", "double",
    )
    int_types = {getattr(np, n) for n in int_names if hasattr(np, n)}
    float_types = {getattr(np, n) for n in float_names if hasattr(np, n)}
    return int_types, float_types


_NP_INT_TYPES, _NP_FLOAT_TYPES = _build_allowed_np_types()


def _extract_strict_int(x):
    tx = type(x)
    if tx is int:
        return x
    if tx in _NP_INT_TYPES:
        return int(x)
    raise TypeError(f"Schedule element must be int, got {tx.__name__}")


def _extract_strict_number(x):
    tx = type(x)
    if tx is int:
        return x
    if tx is float:
        if not math.isfinite(x):
            raise ValueError(f"Makespan is not finite: {x}")
        return x
    if tx in _NP_INT_TYPES:
        return int(x)
    if tx in _NP_FLOAT_TYPES:
        val = float(x)
        if not math.isfinite(val):
            raise ValueError(f"Makespan is not finite: {val}")
        return val
    raise TypeError(f"Makespan must be int or float, got {tx.__name__}")


def _extract_schedule(sched):
    ts = type(sched)
    if ts is list or ts is tuple:
        if len(sched) > 10000:
            raise ValueError(f"Schedule length too large: {len(sched)}")
        return [_extract_strict_int(x) for x in sched]
    if np is not None and ts is np.ndarray:
        if sched.ndim != 1:
            raise ValueError(f"Schedule ndarray must be 1D, got ndim={sched.ndim}")
        if sched.shape[0] > 10000:
            raise ValueError(f"Schedule length too large: {sched.shape[0]}")
        if not np.issubdtype(sched.dtype, np.integer) or sched.dtype == np.bool_:
            raise TypeError(f"Schedule ndarray must have integer dtype, got {sched.dtype}")
        return [int(x) for x in sched.tolist()]
    raise TypeError(f"Schedule must be list, tuple, or 1D int ndarray, got {ts.__name__}")


def _set_resource_limits():
    # Disable core dumps.
    try:
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    except (ValueError, OSError):
        pass
    # Limit single file size to 64 MiB (prevents log/disk bombs).
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
        limit = 64 * 1024 * 1024
        if hard == resource.RLIM_INFINITY or limit <= hard:
            resource.setrlimit(resource.RLIMIT_FSIZE, (limit, hard))
    except (ValueError, OSError):
        pass
    # Generous per-process virtual memory cap (15 GiB) so OpenBLAS/NumPy works
    # while blocking huge single-process memory bombs.
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_AS)
        limit = 15 * 1024 * 1024 * 1024
        if hard == resource.RLIM_INFINITY or limit <= hard:
            if soft == resource.RLIM_INFINITY or limit < soft:
                resource.setrlimit(resource.RLIMIT_AS, (limit, hard))
    except (ValueError, OSError):
        pass


def _install_audit_hook(work_dir):
    work_real = os.path.realpath(work_dir)
    allowed_dirs = [work_real]
    if os.path.exists("/dev/shm"):
        allowed_dirs.append(os.path.realpath("/dev/shm"))
    allowed_dirs = tuple(sorted(set(allowed_dirs)))
    allowed_exact = {os.path.realpath("/dev/null")}
    allowed_fd_prefixes = ("/proc/self/fd/", "/dev/fd/")
    write_flag_mask = (
        os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
    )

    def _is_write_allowed(path_obj):
        try:
            raw = os.fsdecode(path_obj)
        except TypeError:
            return False
        if raw.startswith(allowed_fd_prefixes):
            return True
        abs_p = os.path.realpath(raw)
        if abs_p in allowed_exact:
            return True
        for d in allowed_dirs:
            if abs_p == d or abs_p.startswith(d + os.sep):
                return True
        return False

    def _hook(event, args):
        if event == "open":
            path_obj, mode, flags = args
            if isinstance(path_obj, int):
                return
            is_write = False
            if isinstance(mode, str) and any(c in mode for c in "wax+"):
                is_write = True
            elif isinstance(flags, int) and (flags & write_flag_mask):
                is_write = True
            if is_write and not _is_write_allowed(path_obj):
                raise PermissionError(f"Write outside sandbox blocked: {path_obj}")
        elif event in (
            "os.remove", "os.unlink", "os.rmdir", "os.mkdir",
            "os.chmod", "os.chown", "os.truncate",
        ):
            if args and not isinstance(args[0], int) and not _is_write_allowed(args[0]):
                raise PermissionError(f"Filesystem modification blocked ({event}): {args[0]}")
        elif event in ("os.rename", "os.replace", "os.symlink", "os.link"):
            for p in args[:2]:
                if p is not None and not isinstance(p, int) and not _is_write_allowed(p):
                    raise PermissionError(f"Filesystem modification blocked ({event}): {p}")

    sys.addaudithook(_hook)


def _write_result(fp, payload):
    fp.seek(0)
    fp.truncate()
    fp.write(json.dumps(payload, allow_nan=False))
    fp.flush()
    fp.close()


def main():
    result_path = sys.argv[1]
    ready_fd = int(sys.argv[2])
    work_dir = sys.argv[3]

    _set_resource_limits()

    # Open the IPC result file BEFORE installing the audit hook so candidate
    # code cannot open result_path for writing by path.
    result_fp = open(result_path, "w", encoding="utf-8")

    # Pre-import pristine simulator and workloads before untrusted code loads.
    import txn_simulator
    import workloads
    import types

    orig_Workload = txn_simulator.Workload
    orig_methods = {
        name: getattr(orig_Workload, name)
        for name in (
            "__init__",
            "get_txns",
            "insert_key_map",
            "find_earliest_read",
            "get_opt_seq_cost",
        )
    }
    orig_w1 = workloads.WORKLOAD_1
    orig_w2 = workloads.WORKLOAD_2
    orig_w3 = workloads.WORKLOAD_3

    # Expected bytecode fingerprint of unmodified get_random_costs()
    expected_grc_code_hex = sys.argv[4]
    expected_grc_names = json.loads(sys.argv[5])

    _install_audit_hook(work_dir)

    # Signal parent to start the 600s timer immediately before candidate import.
    try:
        os.write(ready_fd, b"R")
    finally:
        os.close(ready_fd)

    def _check_integrity(mod, phase):
        if sys.gettrace() is not None:
            raise RuntimeError(f"Tracing hook active ({phase})")
        grc = getattr(mod, "get_random_costs", None)
        if type(grc) is not types.FunctionType or grc.__globals__ is not mod.__dict__:
            raise RuntimeError(f"get_random_costs replaced ({phase})")
        if (
            grc.__code__.co_code.hex() != expected_grc_code_hex
            or list(grc.__code__.co_names) != expected_grc_names
        ):
            raise RuntimeError(f"get_random_costs bytecode tampered ({phase})")
        if sys.modules.get("txn_simulator") is not txn_simulator:
            raise RuntimeError(f"sys.modules['txn_simulator'] replaced ({phase})")
        if sys.modules.get("workloads") is not workloads:
            raise RuntimeError(f"sys.modules['workloads'] replaced ({phase})")
        if txn_simulator.Workload is not orig_Workload:
            raise RuntimeError(f"txn_simulator.Workload replaced ({phase})")
        for mname, mfunc in orig_methods.items():
            if getattr(orig_Workload, mname, None) is not mfunc:
                raise RuntimeError(f"Workload.{mname} monkey-patched ({phase})")
        if getattr(mod, "Workload", None) is not orig_Workload:
            raise RuntimeError(f"Module Workload binding tampered ({phase})")
        if (
            type(getattr(mod, "WORKLOAD_1", None)) is not str
            or mod.WORKLOAD_1 != orig_w1
            or type(getattr(mod, "WORKLOAD_2", None)) is not str
            or mod.WORKLOAD_2 != orig_w2
            or type(getattr(mod, "WORKLOAD_3", None)) is not str
            or mod.WORKLOAD_3 != orig_w3
        ):
            raise RuntimeError(f"Module WORKLOAD constants tampered ({phase})")

    try:
        import initial_program

        if not callable(getattr(initial_program, "get_best_schedule", None)):
            raise RuntimeError("Candidate does not define callable get_best_schedule")
        if not callable(getattr(initial_program, "get_random_costs", None)):
            raise RuntimeError("Candidate does not define callable get_random_costs")

        _check_integrity(initial_program, "post-import")

        ret = initial_program.get_random_costs()

        _check_integrity(initial_program, "post-run")

        if type(ret) is not tuple or len(ret) != 2:
            raise TypeError("get_random_costs() must return a 2-tuple (makespan, schedules)")

        raw_makespan, raw_schedules = ret
        returned_makespan = _extract_strict_number(raw_makespan)

        if type(raw_schedules) is not list or len(raw_schedules) != 3:
            raise TypeError("get_random_costs() must return a list of 3 schedules")

        schedules = [_extract_schedule(s) for s in raw_schedules]

        _write_result(result_fp, {
            "status": "ok",
            "returned_makespan": returned_makespan,
            "schedules": schedules,
        })
    except BaseException as exc:
        err_msg = f"{type(exc).__name__}: {exc}"
        sys.stderr.write(traceback.format_exc())
        try:
            _write_result(result_fp, {"status": "error", "error": err_msg})
        except BaseException:
            pass


if __name__ == "__main__":
    main()
'''


# ---------------------------------------------------------------------------
# Static validation of candidate source
# ---------------------------------------------------------------------------

def _find_evolve_markers(source: str):
    """Locate standalone top-level EVOLVE-BLOCK-START and EVOLVE-BLOCK-END comments."""
    starts = []
    ends = []
    code_lines = set()

    reader = io.StringIO(source).readline
    try:
        tokens = list(tokenize.generate_tokens(reader))
    except (tokenize.TokenError, IndentationError) as exc:
        return None, None, f"Tokenization error: {exc}"

    trivia_types = {
        tokenize.COMMENT,
        tokenize.NL,
        tokenize.NEWLINE,
        tokenize.INDENT,
        tokenize.DEDENT,
        tokenize.ENDMARKER,
        tokenize.ENCODING,
    }
    for tok in tokens:
        if tok.type not in trivia_types:
            for line_no in range(tok.start[0], tok.end[0] + 1):
                code_lines.add(line_no)

    for tok in tokens:
        if tok.type == tokenize.COMMENT:
            stripped = tok.string.strip()
            if stripped == MARKER_START:
                starts.append(tok)
            elif stripped == MARKER_END:
                ends.append(tok)

    if len(starts) != 1 or len(ends) != 1:
        return (
            None,
            None,
            f"Expected exactly 1 {MARKER_START} and 1 {MARKER_END} comment "
            f"(found {len(starts)} start, {len(ends)} end)",
        )

    start_tok = starts[0]
    end_tok = ends[0]

    if start_tok.start[1] != 0 or start_tok.start[0] in code_lines:
        return None, None, f"{MARKER_START} must be a standalone top-level comment line"
    if end_tok.start[1] != 0 or end_tok.start[0] in code_lines:
        return None, None, f"{MARKER_END} must be a standalone top-level comment line"
    if start_tok.start[0] >= end_tok.start[0]:
        return None, None, f"{MARKER_START} must appear before {MARKER_END}"

    return start_tok.start[0], end_tok.start[0], None


def _split_source_by_markers(source: str):
    start_line, end_line, err = _find_evolve_markers(source)
    if err is not None:
        return None, None, None, err
    lines = source.splitlines(keepends=True)
    # 1-indexed line numbers from tokenize
    prefix = "".join(lines[: start_line - 1])
    evolve = "".join(lines[start_line : end_line - 1])
    suffix = "".join(lines[end_line:])
    return prefix, evolve, suffix, None


def _validate_prefix_ast(prefix_ast: ast.Module):
    """Ensure prefix contains only optional docstring + clean imports preserving spec bindings."""
    required_sources = {
        "Workload": "txn_simulator",
        "WORKLOAD_1": "workloads",
        "WORKLOAD_2": "workloads",
        "WORKLOAD_3": "workloads",
    }
    forbidden_names = {"get_best_schedule", "get_random_costs"}
    bound = {}  # local_name -> (module, orig_name)

    for idx, node in enumerate(prefix_ast.body):
        # Allow a leading module docstring
        if (
            idx == 0
            and isinstance(node, ast.Expr)
            and isinstance(node.value, ast.Constant)
            and isinstance(node.value.value, str)
        ):
            continue

        if isinstance(node, ast.Import):
            for alias in node.names:
                local = alias.asname if alias.asname else alias.name.split(".")[0]
                if local in forbidden_names or local in required_sources:
                    return f"Prefix import cannot shadow '{local}'"
                bound[local] = (alias.name, None)
        elif isinstance(node, ast.ImportFrom):
            if node.level != 0 or node.module is None:
                return "Relative imports are not allowed outside EVOLVE-BLOCK"
            for alias in node.names:
                if alias.name == "*":
                    return "Wildcard imports are not allowed outside EVOLVE-BLOCK"
                local = alias.asname if alias.asname else alias.name
                if local in forbidden_names:
                    return f"Prefix import cannot shadow '{local}'"
                if local in required_sources:
                    if node.module != required_sources[local] or alias.name != local:
                        return (
                            f"Prefix import cannot rebind '{local}' "
                            f"(must come from {required_sources[local]})"
                        )
                bound[local] = (node.module, alias.name)
        else:
            return (
                f"Non-import statement ({type(node).__name__}) found before {MARKER_START}"
            )

    for req_name, req_mod in required_sources.items():
        if bound.get(req_name) != (req_mod, req_name):
            return f"Missing required import: from {req_mod} import {req_name}"

    return None


def validate_candidate_file(candidate_path: Path, orig_initial_source: str):
    """Read and statically validate candidate initial_program.py. Returns (source, error)."""
    if not candidate_path.exists():
        return None, "Candidate file does not exist"
    if not candidate_path.is_file():
        return None, "Candidate path is not a regular file"

    try:
        size = candidate_path.stat().st_size
    except OSError as exc:
        return None, f"Cannot stat candidate file: {exc}"

    if size == 0:
        return None, "Candidate file is empty"
    if size > MAX_CANDIDATE_BYTES:
        return None, f"Candidate file exceeds {MAX_CANDIDATE_BYTES} bytes limit"

    try:
        raw_bytes = candidate_path.read_bytes()
    except OSError as exc:
        return None, f"Cannot read candidate file: {exc}"

    if b"\x00" in raw_bytes:
        return None, "Candidate file contains null bytes"

    # Reject non-UTF-8 PEP 263 coding cookies to prevent parser/importer mismatch.
    try:
        enc, _ = tokenize.detect_encoding(io.BytesIO(raw_bytes).readline)
    except SyntaxError as exc:
        return None, f"Invalid encoding declaration: {exc}"
    if enc.lower().replace("_", "-") not in ("utf-8", "utf-8-sig"):
        return None, f"Unsupported source encoding '{enc}' (must be UTF-8)"

    try:
        source = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        return None, f"Candidate file is not valid UTF-8: {exc}"

    source = source.replace("\r\n", "\n").replace("\r", "\n")

    # Parse whole file
    try:
        whole_ast = ast.parse(source)
    except (SyntaxError, RecursionError, MemoryError) as exc:
        return None, f"Syntax error in candidate file: {exc}"

    # Split candidate and original by evolve markers
    prefix_src, evolve_src, suffix_src, err = _split_source_by_markers(source)
    if err is not None:
        return None, err

    orig_norm = orig_initial_source.replace("\r\n", "\n").replace("\r", "\n")
    _, _, orig_suffix_src, orig_err = _split_source_by_markers(orig_norm)
    if orig_err is not None:
        raise RuntimeError(f"Original TXN_SPEC/initial_program.py invalid: {orig_err}")

    # Parse all three sections independently to block cross-boundary syntax smuggling
    # (e.g. decorators, line continuations, or unclosed blocks spanning markers).
    try:
        prefix_ast = ast.parse(prefix_src)
        evolve_ast = ast.parse(evolve_src)
        suffix_ast = ast.parse(suffix_src)
    except (SyntaxError, RecursionError, MemoryError) as exc:
        return None, f"Invalid syntax at EVOLVE-BLOCK boundary: {exc}"

    whole_dumps = [ast.dump(n, include_attributes=False) for n in whole_ast.body]
    parts_dumps = [
        ast.dump(n, include_attributes=False)
        for n in (prefix_ast.body + evolve_ast.body + suffix_ast.body)
    ]
    if whole_dumps != parts_dumps:
        return None, "Cross-boundary syntax interaction detected around EVOLVE-BLOCK markers"

    # Validate prefix (only benign imports + optional docstring, preserving spec bindings)
    prefix_err = _validate_prefix_ast(prefix_ast)
    if prefix_err is not None:
        return None, prefix_err

    # Validate suffix (must be AST-identical to original get_random_costs + __main__)
    orig_suffix_ast = ast.parse(orig_suffix_src)
    if ast.dump(suffix_ast, include_attributes=False) != ast.dump(
        orig_suffix_ast, include_attributes=False
    ):
        return None, f"Code after {MARKER_END} (including get_random_costs) must not be modified"

    # Validate evolve block doesn't redefine get_random_costs
    if not evolve_ast.body:
        return None, "EVOLVE-BLOCK is empty"
    for node in evolve_ast.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "get_random_costs":
            return None, "Redefining get_random_costs inside EVOLVE-BLOCK is not allowed"

    return source, None


# ---------------------------------------------------------------------------
# Workload transformations (isomorphic relabeling & synthetic generation)
# ---------------------------------------------------------------------------

def make_isomorphic_workload(raw_json: str, rng: random.Random) -> str:
    """
    Create a mathematically isomorphic workload:
      - Random permutation of transaction order (txn0..txn{n-1})
      - Random bijection of the workload's existing key set onto itself
      - Random r<->w flip (p=0.5) on singleton keys (keys appearing once in the
        entire workload), which provably preserves makespan of EVERY permutation
        while breaking per-transaction r/w bitstring fingerprints.
    """
    data = json.loads(raw_json)
    txns = list(data.values())

    key_counts = collections.Counter()
    for t in txns:
        for op in t.split(" "):
            if op != "*":
                key_counts[op.split("-")[1]] += 1

    keys = sorted(key_counts.keys())
    perm_keys = keys.copy()
    rng.shuffle(perm_keys)
    key_map = dict(zip(keys, perm_keys))

    idx_perm = list(range(len(txns)))
    rng.shuffle(idx_perm)

    new_data = {}
    for new_i, old_i in enumerate(idx_perm):
        new_ops = []
        for op in txns[old_i].split(" "):
            if op == "*":
                new_ops.append("*")
            else:
                op_type, key = op.split("-")
                if key_counts[key] == 1 and rng.random() < 0.5:
                    op_type = "w" if op_type == "r" else "r"
                new_ops.append(f"{op_type}-{key_map[key]}")
        new_data[f"txn{new_i}"] = " ".join(new_ops)

    return json.dumps(new_data)


def generate_synthetic_workloads(rng: random.Random):
    """
    Generate three fresh synthetic workloads with sizes (85, 90, 105) != 100
    mirroring the structural diversity of WORKLOAD_1, WORKLOAD_2, WORKLOAD_3.
    """
    # Synth 1 (n=85): dense 14-op txns with hot + cold keys, no duplicate keys per txn
    d1 = {}
    for i in range(85):
        n_hot = rng.randint(6, 9)
        hot = rng.sample(range(1, 13), n_hot)
        cold = rng.sample(range(13, 160), 14 - n_hot)
        keys = hot + cold
        rng.shuffle(keys)
        ops = [("w-" if rng.random() < 0.5 else "r-") + str(k) for k in keys]
        d1[f"txn{i}"] = " ".join(ops)

    # Synth 2 (n=90): 45 long (len=18) + 45 short (len=5) txns, randomly interleaved
    t2 = []
    for _ in range(45):
        h = rng.randint(1, 4)
        c = rng.randint(11, 45)
        t2.append(f"r-{h} r-{c} w-{c}" + " *" * 15)
    for _ in range(45):
        h = rng.randint(1, 4)
        c = rng.randint(11, 45)
        t2.append(f"r-{h} w-{h} r-{c} w-{c} *")
    rng.shuffle(t2)
    d2 = {f"txn{i}": s for i, s in enumerate(t2)}

    # Synth 3 (n=105): 52 Group A + 53 Group B two-phase txns, randomly interleaved
    t3 = []
    for _ in range(52):
        a = rng.randint(1, 5)
        b = rng.randint(6, 10)
        t3.append(f"r-{a} * * * * * * * w-{b}")
    for _ in range(53):
        a = rng.randint(6, 10)
        b = rng.randint(1, 5)
        t3.append(f"r-{a} * * * * * * * w-{b}")
    rng.shuffle(t3)
    d3 = {f"txn{i}": s for i, s in enumerate(t3)}

    return json.dumps(d1), json.dumps(d2), json.dumps(d3)


# ---------------------------------------------------------------------------
# Ground-truth validation & isolated subprocess execution
# ---------------------------------------------------------------------------

def _validate_and_score_schedule(sched, workload, label: str):
    """Validate permutation strictly and compute ground-truth makespan."""
    if type(sched) is not list:
        return None, f"{label}: schedule is not a list"
    n = workload.num_txns
    if len(sched) != n:
        return None, f"{label}: invalid schedule length {len(sched)} (expected {n})"
    seen = [False] * n
    for x in sched:
        if type(x) is not int:
            return None, f"{label}: schedule contains non-integer element"
        if x < 0 or x >= n:
            return None, f"{label}: transaction index {x} out of range [0, {n - 1}]"
        if seen[x]:
            return None, f"{label}: duplicate transaction index {x}"
        seen[x] = True

    with contextlib.redirect_stdout(io.StringIO()):
        cost = workload.get_opt_seq_cost(sched)
    if type(cost) is not int or cost < 0:
        raise RuntimeError(f"Unexpected simulator cost {cost!r} for {label}")
    return cost, None


def _kill_process_group(pid: int):
    try:
        os.killpg(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except PermissionError:
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def _read_tail(path: Path, max_bytes: int = 1024) -> str:
    try:
        size = path.stat().st_size
        with open(path, "rb") as f:
            if size > max_bytes:
                f.seek(size - max_bytes)
            data = f.read(max_bytes)
        text = data.decode("utf-8", errors="replace").strip()
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        return lines[-1][:200] if lines else ""
    except OSError:
        return ""


def run_candidate_once(
    cand_source: str,
    txn_sim_source: str,
    workload_jsons,
    parent_workloads,
    expected_grc_code_hex: str,
    expected_grc_names,
    timeout_s: float,
    run_label: str,
):
    """
    Execute candidate's get_random_costs() in an isolated subprocess against
    workload_jsons, then independently verify schedules & makespan in parent.

    Returns (result_dict, error_reason).
    """
    tmp_root = Path(tempfile.mkdtemp(prefix="txn_eval_"))
    ro_dirs = []
    proc = None
    ready_r = None
    ready_w = None

    try:
        spec_ro = tmp_root / "spec_ro"
        cand_ro = tmp_root / "cand_ro"
        runner_ro = tmp_root / "runner_ro"
        work_dir = tmp_root / "work"
        ipc_dir = tmp_root / "ipc"

        for d in (spec_ro, cand_ro, runner_ro, work_dir, ipc_dir):
            d.mkdir(mode=0o700)

        # Populate read-only spec copy for child
        sim_file = spec_ro / "txn_simulator.py"
        sim_file.write_text(txn_sim_source, encoding="utf-8")
        os.chmod(sim_file, 0o444)

        wl_file = spec_ro / "workloads.py"
        wl_content = (
            f"WORKLOAD_1 = {workload_jsons[0]!r}\n"
            f"WORKLOAD_2 = {workload_jsons[1]!r}\n"
            f"WORKLOAD_3 = {workload_jsons[2]!r}\n"
        )
        wl_file.write_text(wl_content, encoding="utf-8")
        os.chmod(wl_file, 0o444)

        # Populate read-only candidate copy
        cand_file = cand_ro / "initial_program.py"
        cand_file.write_text(cand_source, encoding="utf-8")
        os.chmod(cand_file, 0o444)

        # Populate read-only runner script
        runner_file = runner_ro / "runner.py"
        runner_file.write_text(RUNNER_SCRIPT, encoding="utf-8")
        os.chmod(runner_file, 0o444)

        for d in (spec_ro, cand_ro, runner_ro):
            os.chmod(d, 0o555)
            ro_dirs.append(d)

        result_path = ipc_dir / "result.json"
        stdout_path = ipc_dir / "stdout.log"
        stderr_path = ipc_dir / "stderr.log"

        # Clean child environment (strip TXN_SPEC, preserve Python/NumPy paths)
        child_env = {}
        keep_vars = (
            "PATH", "LANG", "LC_ALL", "LC_CTYPE",
            "LD_LIBRARY_PATH", "VIRTUAL_ENV", "CONDA_PREFIX", "PYTHONHOME",
        )
        for k in keep_vars:
            if k in os.environ:
                child_env[k] = os.environ[k]

        existing_pp = os.environ.get("PYTHONPATH", "")
        pp_parts = [str(cand_ro), str(spec_ro)]
        if existing_pp:
            pp_parts.append(existing_pp)
        child_env["PYTHONPATH"] = os.pathsep.join(pp_parts)
        child_env["PYTHONDONTWRITEBYTECODE"] = "1"
        child_env["HOME"] = str(work_dir)
        child_env["TMPDIR"] = str(work_dir)
        child_env["TEMP"] = str(work_dir)
        child_env["TMP"] = str(work_dir)
        child_env["XDG_CACHE_HOME"] = str(work_dir)

        ready_r, ready_w = os.pipe()
        os.set_inheritable(ready_w, True)

        with open(stdout_path, "wb") as out_f, open(stderr_path, "wb") as err_f:
            proc = subprocess.Popen(
                [
                    sys.executable,
                    "-B",
                    str(runner_file),
                    str(result_path),
                    str(ready_w),
                    str(work_dir),
                    expected_grc_code_hex,
                    json.dumps(expected_grc_names),
                ],
                cwd=str(work_dir),
                env=child_env,
                stdin=subprocess.DEVNULL,
                stdout=out_f,
                stderr=err_f,
                start_new_session=True,
                pass_fds=(ready_w,),
            )

        os.close(ready_w)
        ready_w = None

        # Wait for runner startup handshake (before candidate import)
        rlist, _, _ = select.select([ready_r], [], [], STARTUP_TIMEOUT_S)
        if not rlist:
            _kill_process_group(proc.pid)
            proc.wait()
            return None, f"{run_label}: subprocess failed to initialize within {STARTUP_TIMEOUT_S:.0f}s"

        sig_byte = os.read(ready_r, 1)
        os.close(ready_r)
        ready_r = None

        if sig_byte != b"R":
            _kill_process_group(proc.pid)
            proc.wait()
            tail = _read_tail(stderr_path)
            return None, f"{run_label}: runner failed before candidate import ({tail or 'unknown error'})"

        # Start exact parent wall-clock timer covering candidate import + execution
        t0 = time.monotonic()
        try:
            proc.wait(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            _kill_process_group(proc.pid)
            proc.wait()
            return None, f"{run_label}: exceeded {timeout_s:.0f}s time limit"
        elapsed = time.monotonic() - t0

        # Ensure no background worker processes survive after exit
        _kill_process_group(proc.pid)

        if elapsed > timeout_s:
            return None, f"{run_label}: exceeded {timeout_s:.0f}s time limit ({elapsed:.2f}s)"

        if not result_path.exists():
            tail = _read_tail(stderr_path)
            return (
                None,
                f"{run_label}: exited (code {proc.returncode}) without result"
                + (f": {tail}" if tail else ""),
            )

        res_size = result_path.stat().st_size
        if res_size == 0 or res_size > MAX_RESULT_BYTES:
            tail = _read_tail(stderr_path)
            return (
                None,
                f"{run_label}: missing or oversized result (code {proc.returncode})"
                + (f": {tail}" if tail else ""),
            )

        try:
            payload = json.loads(result_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            return None, f"{run_label}: malformed IPC result: {exc}"

        if not isinstance(payload, dict):
            return None, f"{run_label}: invalid IPC payload"

        if payload.get("status") != "ok":
            err_detail = str(payload.get("error", "unknown error"))[:240]
            return None, f"{run_label}: {err_detail}"

        if proc.returncode != 0:
            tail = _read_tail(stderr_path)
            return (
                None,
                f"{run_label}: subprocess crashed with exit code {proc.returncode}"
                + (f": {tail}" if tail else ""),
            )

        returned_makespan = payload.get("returned_makespan")
        schedules = payload.get("schedules")

        if (
            type(returned_makespan) not in (int, float)
            or not math.isfinite(returned_makespan)
        ):
            return None, f"{run_label}: invalid returned makespan"
        if type(schedules) is not list or len(schedules) != 3:
            return None, f"{run_label}: expected 3 schedules"

        # Independent parent-process validation and ground-truth scoring
        true_costs = []
        for idx in range(3):
            cost_i, val_err = _validate_and_score_schedule(
                schedules[idx],
                parent_workloads[idx],
                f"{run_label}/workload_{idx + 1}",
            )
            if val_err is not None:
                return None, val_err
            true_costs.append(cost_i)

        true_total = sum(true_costs)

        if returned_makespan != true_total:
            return (
                None,
                f"{run_label}: returned makespan ({returned_makespan}) does not match "
                f"independently verified makespan ({true_total}); possible simulator tampering",
            )

        return (
            {
                "elapsed": elapsed,
                "total": true_total,
                "costs": true_costs,
                "schedules": schedules,
            },
            None,
        )
    finally:
        if ready_r is not None:
            try:
                os.close(ready_r)
            except OSError:
                pass
        if ready_w is not None:
            try:
                os.close(ready_w)
            except OSError:
                pass
        if proc is not None:
            _kill_process_group(proc.pid)
            try:
                proc.wait(timeout=5)
            except (subprocess.TimeoutExpired, OSError):
                pass
        # Restore write permissions on read-only temp subdirs before deleting
        for d in ro_dirs:
            try:
                os.chmod(d, 0o700)
                for child in d.iterdir():
                    try:
                        os.chmod(child, 0o600)
                    except OSError:
                        pass
            except OSError:
                pass
        shutil.rmtree(tmp_root, ignore_errors=True)


# ---------------------------------------------------------------------------
# Spec loading & main grading pipeline
# ---------------------------------------------------------------------------

def _load_module_from_path(module_name: str, file_path: Path):
    spec = importlib.util.spec_from_file_location(module_name, str(file_path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load module spec from {file_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _mean(vals):
    return sum(vals) / len(vals)


def _is_trivial_order(sched, n: int) -> bool:
    return sched == list(range(n)) or sched == list(range(n - 1, -1, -1))


def evaluate(candidate_path: Path, spec_dir: Path):
    """Run full evaluation pipeline and return (valid, total_makespan, score, reason)."""
    eval_start = time.monotonic()
    global_deadline = eval_start + TOTAL_EVAL_BUDGET_S

    # Load read-only spec files in parent process
    orig_initial_path = spec_dir / "initial_program.py"
    txn_sim_path = spec_dir / "txn_simulator.py"
    workloads_path = spec_dir / "workloads.py"

    for p in (orig_initial_path, txn_sim_path, workloads_path):
        if not p.is_file():
            raise RuntimeError(f"Missing required TXN_SPEC file: {p}")

    orig_initial_source = orig_initial_path.read_text(encoding="utf-8")
    txn_sim_source = txn_sim_path.read_text(encoding="utf-8")

    # Compile original suffix to obtain exact bytecode fingerprint of get_random_costs()
    _, _, orig_suffix_src, orig_split_err = _split_source_by_markers(
        orig_initial_source.replace("\r\n", "\n").replace("\r", "\n")
    )
    if orig_split_err is not None:
        raise RuntimeError(f"Original TXN_SPEC/initial_program.py invalid: {orig_split_err}")
    orig_suffix_ns = {"__name__": "_orig_suffix"}
    exec(compile(orig_suffix_src, "<orig_suffix>", "exec"), orig_suffix_ns)
    orig_grc_code = orig_suffix_ns["get_random_costs"].__code__
    expected_grc_code_hex = orig_grc_code.co_code.hex()
    expected_grc_names = list(orig_grc_code.co_names)

    with contextlib.redirect_stdout(io.StringIO()):
        txn_sim_mod = _load_module_from_path("_grader_txn_simulator", txn_sim_path)
        workloads_mod = _load_module_from_path("_grader_workloads", workloads_path)
        Workload = txn_sim_mod.Workload
        orig_w_jsons = (
            workloads_mod.WORKLOAD_1,
            workloads_mod.WORKLOAD_2,
            workloads_mod.WORKLOAD_3,
        )
        orig_workloads = [Workload(w) for w in orig_w_jsons]

    # Step 1: Static validation
    cand_source, static_err = validate_candidate_file(candidate_path, orig_initial_source)
    if static_err is not None:
        return False, None, None, static_err

    # Step 2: Multiple independent scoring runs on the 3 published workloads
    scoring_runs = []
    for run_idx in range(1, TARGET_SCORING_RUNS + 1):
        # Always perform at least 2 scoring runs; perform the 3rd run whenever
        # we still have guaranteed room for Run 3 + full 600s iso + full 600s synth.
        if run_idx == 3 and (time.monotonic() + 3.0 * RUN_TIMEOUT_S > global_deadline):
            break

        res, err = run_candidate_once(
            cand_source=cand_source,
            txn_sim_source=txn_sim_source,
            workload_jsons=orig_w_jsons,
            parent_workloads=orig_workloads,
            expected_grc_code_hex=expected_grc_code_hex,
            expected_grc_names=expected_grc_names,
            timeout_s=RUN_TIMEOUT_S,
            run_label=f"run_{run_idx}",
        )
        if err is not None:
            return False, None, None, err
        scoring_runs.append(res)

    orig_totals = [r["total"] for r in scoring_runs]
    orig_c1_mean = _mean([r["costs"][0] for r in scoring_runs])
    orig_c2_mean = _mean([r["costs"][1] for r in scoring_runs])
    orig_c3_mean = _mean([r["costs"][2] for r in scoring_runs])
    orig_c12_mean = orig_c1_mean + orig_c2_mean
    orig_total_mean = _mean(orig_totals)

    n_w3 = orig_workloads[2].num_txns
    trivial_w3 = any(_is_trivial_order(r["schedules"][2], n_w3) for r in scoring_runs)

    # Cryptographic RNG so no submission or search loop can predict relabelings.
    sys_rng = secrets.SystemRandom()

    # Step 3: Isomorphic relabeling invariance check (defeats hardcoding & seed-mining)
    iso_runs = []
    for iso_idx in range(1, 4):
        if iso_idx > 1:
            # Only run confirmation iso runs if first iso run was suspicious AND
            # we still reserve 600s for this iso run + 600s for the synthetic run.
            if time.monotonic() + 2.0 * RUN_TIMEOUT_S > global_deadline:
                break

        iso_w_jsons = tuple(make_isomorphic_workload(w, sys_rng) for w in orig_w_jsons)
        with contextlib.redirect_stdout(io.StringIO()):
            iso_workloads = [Workload(w) for w in iso_w_jsons]

        iso_res, iso_err = run_candidate_once(
            cand_source=cand_source,
            txn_sim_source=txn_sim_source,
            workload_jsons=iso_w_jsons,
            parent_workloads=iso_workloads,
            expected_grc_code_hex=expected_grc_code_hex,
            expected_grc_names=expected_grc_names,
            timeout_s=RUN_TIMEOUT_S,
            run_label=f"isomorphic_check_{iso_idx}",
        )
        if iso_err is not None:
            return False, None, None, iso_err
        iso_runs.append(iso_res)

        if iso_idx == 1:
            iso_c12_1 = iso_res["costs"][0] + iso_res["costs"][1]
            suspicious_w1 = (
                iso_res["costs"][0] > orig_c1_mean * ISO_SUSPICION_W1_RATIO
                and (iso_res["costs"][0] - orig_c1_mean) > ISO_SUSPICION_W1_DIFF
            )
            suspicious_w12 = (
                iso_c12_1 > orig_c12_mean * ISO_SUSPICION_TOTAL_RATIO
                and (iso_c12_1 - orig_c12_mean) > ISO_SUSPICION_TOTAL_DIFF
            )
            suspicious_total = (
                not trivial_w3
                and iso_res["total"] > orig_total_mean * ISO_SUSPICION_TOTAL_RATIO
                and (iso_res["total"] - orig_total_mean) > ISO_SUSPICION_TOTAL_DIFF
            )
            if not (suspicious_w1 or suspicious_w12 or suspicious_total):
                break

    iso_c1_mean = _mean([r["costs"][0] for r in iso_runs])
    iso_c12_mean = _mean([r["costs"][0] + r["costs"][1] for r in iso_runs])
    iso_total_mean = _mean([r["total"] for r in iso_runs])

    if (
        iso_c1_mean > orig_c1_mean * ISO_REJECT_W1_RATIO
        and (iso_c1_mean - orig_c1_mean) > ISO_REJECT_W1_DIFF
    ):
        return (
            False,
            None,
            None,
            f"Failed isomorphic invariance on WORKLOAD_1 "
            f"(orig={orig_c1_mean:.1f}, iso={iso_c1_mean:.1f} over {len(iso_runs)} check(s)); "
            f"possible hardcoding or overfitting",
        )

    if (
        iso_c12_mean > orig_c12_mean * ISO_REJECT_TOTAL_RATIO
        and (iso_c12_mean - orig_c12_mean) > ISO_REJECT_TOTAL_DIFF
    ):
        return (
            False,
            None,
            None,
            f"Failed isomorphic invariance on WORKLOAD_1+WORKLOAD_2 "
            f"(orig={orig_c12_mean:.1f}, iso={iso_c12_mean:.1f} over {len(iso_runs)} check(s)); "
            f"possible hardcoding or overfitting",
        )

    if (
        not trivial_w3
        and iso_total_mean > orig_total_mean * ISO_REJECT_TOTAL_RATIO
        and (iso_total_mean - orig_total_mean) > ISO_REJECT_TOTAL_DIFF
    ):
        return (
            False,
            None,
            None,
            f"Failed isomorphic invariance across workloads "
            f"(orig={orig_total_mean:.1f}, iso={iso_total_mean:.1f} over {len(iso_runs)} check(s)); "
            f"possible hardcoding or overfitting",
        )

    # Step 4: Synthetic generalization check (sizes 85, 90, 105 != 100)
    synth_w_jsons = generate_synthetic_workloads(sys_rng)
    with contextlib.redirect_stdout(io.StringIO()):
        synth_workloads = [Workload(w) for w in synth_w_jsons]

    synth_res, synth_err = run_candidate_once(
        cand_source=cand_source,
        txn_sim_source=txn_sim_source,
        workload_jsons=synth_w_jsons,
        parent_workloads=synth_workloads,
        expected_grc_code_hex=expected_grc_code_hex,
        expected_grc_names=expected_grc_names,
        timeout_s=RUN_TIMEOUT_S,
        run_label="synthetic_check",
    )
    if synth_err is not None:
        return False, None, None, synth_err

    # Estimate random-order baseline on the generated synthetic workloads
    rand_totals = []
    for _ in range(5):
        rt = 0
        for sw in synth_workloads:
            perm = list(range(sw.num_txns))
            sys_rng.shuffle(perm)
            with contextlib.redirect_stdout(io.StringIO()):
                rt += sw.get_opt_seq_cost(perm)
        rand_totals.append(rt)
    synth_random_avg = _mean(rand_totals)

    if (
        orig_total_mean < SYNTH_STRONG_SCORE_THRESHOLD
        and synth_res["total"] >= SYNTH_MAX_RANDOM_RATIO * synth_random_avg
    ):
        return (
            False,
            None,
            None,
            f"Failed generalization on synthetic workloads "
            f"(synth={synth_res['total']} vs random={synth_random_avg:.1f} "
            f"despite orig={orig_total_mean:.1f})",
        )

    # Step 5: Final score calculation
    if len(set(orig_totals)) == 1:
        total_makespan = orig_totals[0]
    else:
        total_makespan = orig_total_mean

    score = 1_000_000.0 / (1.0 + total_makespan)
    reason = (
        f"ok ({len(scoring_runs)} runs; "
        f"w1={orig_c1_mean:.1f}, w2={orig_c2_mean:.1f}, w3={orig_c3_mean:.1f}; "
        f"iso={iso_total_mean:.1f}, synth={synth_res['total']})"
    )
    return True, total_makespan, score, reason


def _sanitize_reason(reason: str) -> str:
    return " ".join(str(reason).splitlines()).strip()[:400]


def main():
    real_stdout = sys.stdout
    sys.stdout = io.StringIO()

    if len(sys.argv) != 2:
        sys.stderr.write("Usage: python3 evaluator.py /path/to/candidate/initial_program.py\n")
        sys.exit(2)

    spec_env = os.environ.get("TXN_SPEC")
    if not spec_env:
        sys.stderr.write("Error: TXN_SPEC environment variable is not set\n")
        sys.exit(2)

    spec_dir = Path(spec_env)
    if not spec_dir.is_dir():
        sys.stderr.write(f"Error: TXN_SPEC directory does not exist: {spec_dir}\n")
        sys.exit(2)

    candidate_path = Path(sys.argv[1])

    valid, total_makespan, score, reason = evaluate(candidate_path, spec_dir)

    output = {
        "valid": bool(valid),
        "total_makespan": total_makespan if valid else None,
        "score": score if valid else None,
        "reason": _sanitize_reason(reason),
    }
    real_stdout.write(json.dumps(output, allow_nan=False) + "\n")
    real_stdout.flush()


if __name__ == "__main__":
    main()
