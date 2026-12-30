#!/usr/bin/env python3
"""
Grader / Evaluator for the Transaction Scheduling Makespan Optimization task.

Usage:
    TXN_SPEC=/path/to/spec python3 evaluator.py /path/to/candidate/initial_program.py

Prints exactly one JSON line on stdout:
    {"valid": true|false, "total_makespan": <number|null>, "score": <number|null>, "reason": "<short text>"}

Exit code is 0 for both valid and invalid submissions; non-zero only on internal evaluator error.
"""

import ast
import importlib.util
import io
import json
import math
import os
import random
import secrets
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import tokenize

# Never write __pycache__ into TXN_SPEC or anywhere else.
sys.dont_write_bytecode = True

# --- Grader Configuration Constants ---
MAX_CANDIDATE_BYTES = 2 * 1024 * 1024  # 2 MiB max source size
MAX_IPC_BYTES = 2 * 1024 * 1024        # 2 MiB max IPC message from worker
PER_RUN_TIMEOUT_SEC = 600.0            # 600s limit per get_random_costs() per TASK.md
TOTAL_EVAL_BUDGET_SEC = 2400.0         # 40 min internal budget (< 45 min hard limit)
HARD_CONFIRM_BUDGET_SEC = 2550.0       # 42.5 min cap for confirmation checks
WORKER_MEM_LIMIT_BYTES = 12 * 1024 * 1024 * 1024  # 12 GiB RLIMIT_AS per worker process
WORKER_FSIZE_LIMIT_BYTES = 64 * 1024 * 1024       # 64 MiB max file write inside sandbox

START_MARKER = "# EVOLVE-BLOCK-START"
END_MARKER = "# EVOLVE-BLOCK-END"

# Safe algorithmic imports allowed in header if a candidate adds PEP-8 top-of-file imports.
ALLOWED_HEADER_MODULES = frozenset({
    "__future__",
    "abc",
    "array",
    "bisect",
    "collections",
    "concurrent",
    "copy",
    "dataclasses",
    "decimal",
    "enum",
    "fractions",
    "functools",
    "hashlib",
    "heapq",
    "itertools",
    "json",
    "math",
    "multiprocessing",
    "numbers",
    "numpy",
    "operator",
    "queue",
    "random",
    "re",
    "statistics",
    "struct",
    "threading",
    "time",
    "typing",
})

RESERVED_HEADER_NAMES = frozenset({
    "Workload",
    "WORKLOAD_1",
    "WORKLOAD_2",
    "WORKLOAD_3",
    "txn_simulator",
    "workloads",
    "get_random_costs",
    "get_best_schedule",
})


def emit_result(valid, total_makespan, score, reason):
    """Emit exactly one JSON line on stdout."""
    payload = {
        "valid": bool(valid),
        "total_makespan": total_makespan if valid else None,
        "score": score if valid else None,
        "reason": str(reason),
    }
    sys.stdout.write(json.dumps(payload, separators=(", ", ": ")) + "\n")
    sys.stdout.flush()


def load_spec_modules(spec_dir):
    """Load txn_simulator, workloads, and canonical initial_program AST from TXN_SPEC (read-only)."""
    req_files = ("initial_program.py", "txn_simulator.py", "workloads.py")
    for fname in req_files:
        fpath = os.path.join(spec_dir, fname)
        if not os.path.isfile(fpath):
            raise RuntimeError(f"Required spec file missing: {fpath}")

    def _load_mod(mod_name, fpath):
        spec = importlib.util.spec_from_file_location(mod_name, fpath)
        if spec is None or spec.loader is None:
            raise RuntimeError(f"Failed to load spec module: {fpath}")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    ts_mod = _load_mod("_spec_txn_simulator", os.path.join(spec_dir, "txn_simulator.py"))
    wl_mod = _load_mod("_spec_workloads", os.path.join(spec_dir, "workloads.py"))

    with open(os.path.join(spec_dir, "initial_program.py"), "r", encoding="utf-8") as f:
        ref_src = f.read()
    ref_tree = ast.parse(ref_src, filename="initial_program.py")
    ref_grc_dump = None
    for node in ref_tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == "get_random_costs":
            ref_grc_dump = ast.dump(node, include_attributes=False)
            break
    if ref_grc_dump is None:
        raise RuntimeError("Spec initial_program.py missing get_random_costs()")

    return ts_mod, wl_mod, ref_grc_dump


def _is_main_guard(stmt):
    """Return True iff stmt is `if __name__ == '__main__': ...`."""
    if not isinstance(stmt, ast.If) or stmt.orelse:
        return False
    test = stmt.test
    if not (isinstance(test, ast.Compare) and len(test.ops) == 1 and isinstance(test.ops[0], ast.Eq) and len(test.comparators) == 1):
        return False
    left, right = test.left, test.comparators[0]
    pair = (
        isinstance(left, ast.Name) and left.id == "__name__"
        and isinstance(right, ast.Constant) and right.value == "__main__"
    ) or (
        isinstance(right, ast.Name) and right.id == "__name__"
        and isinstance(left, ast.Constant) and left.value == "__main__"
    )
    return pair


def validate_candidate_source(source, ref_grc_dump):
    """
    Statically validate candidate initial_program.py structure.

    Returns:
        (ok: bool, info_or_reason: dict | str)
        When ok=True, info dict contains {'grc_lineno': int}.
    """
    if "\x00" in source:
        return False, "Candidate file contains null bytes"

    # 1. Tokenize to find genuine EVOLVE-BLOCK comment markers (immune to strings/multiline tricks).
    start_lines = []
    end_lines = []
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    except (tokenize.TokenError, IndentationError) as exc:
        return False, f"Tokenization error: {exc}"

    for tok in tokens:
        if tok.type == tokenize.COMMENT:
            stripped = tok.string.strip()
            if stripped == START_MARKER:
                start_lines.append(tok.start[0])
            elif stripped == END_MARKER:
                end_lines.append(tok.start[0])

    if len(start_lines) != 1 or len(end_lines) != 1:
        return (
            False,
            f"Expected exactly one {START_MARKER} and one {END_MARKER} comment "
            f"(found {len(start_lines)} start, {len(end_lines)} end)",
        )

    start_line = start_lines[0]
    end_line = end_lines[0]
    if start_line >= end_line:
        return False, f"{START_MARKER} must appear before {END_MARKER}"

    # 2. Parse AST.
    try:
        tree = ast.parse(source, filename="candidate_initial_program.py")
    except (SyntaxError, RecursionError, ValueError) as exc:
        return False, f"Syntax/parse error: {exc}"

    # 3. Partition top-level statements by EVOLVE-BLOCK lines; reject straddling statements.
    header_stmts = []
    evolve_stmts = []
    footer_stmts = []
    for stmt in tree.body:
        s_line = stmt.lineno
        e_line = getattr(stmt, "end_lineno", s_line)
        if s_line <= start_line <= e_line or s_line <= end_line <= e_line:
            return False, "Top-level statement straddles EVOLVE-BLOCK marker"
        if e_line < start_line:
            header_stmts.append(stmt)
        elif s_line > start_line and e_line < end_line:
            evolve_stmts.append(stmt)
        elif s_line > end_line:
            footer_stmts.append(stmt)
        else:
            return False, "Invalid statement placement relative to EVOLVE-BLOCK markers"

    # 4. Validate header (before EVOLVE-BLOCK-START).
    imported_workload = False
    imported_workloads = set()
    for idx, stmt in enumerate(header_stmts):
        # Allow optional module docstring at position 0.
        if (
            idx == 0
            and isinstance(stmt, ast.Expr)
            and isinstance(stmt.value, ast.Constant)
            and isinstance(stmt.value.value, str)
        ):
            continue

        if isinstance(stmt, ast.Import):
            for alias in stmt.names:
                root_mod = alias.name.split(".")[0]
                bound_name = alias.asname if alias.asname else root_mod
                if bound_name in RESERVED_HEADER_NAMES:
                    return False, f"Header import shadows reserved name '{bound_name}'"
                if root_mod not in ALLOWED_HEADER_MODULES:
                    return False, f"Disallowed header import outside EVOLVE-BLOCK: '{alias.name}'"
        elif isinstance(stmt, ast.ImportFrom):
            if stmt.level != 0 or not stmt.module:
                return False, "Relative imports are not allowed in header"
            mod_name = stmt.module
            root_mod = mod_name.split(".")[0]
            if mod_name == "txn_simulator":
                for alias in stmt.names:
                    if alias.name == "Workload" and alias.asname is None:
                        imported_workload = True
                    else:
                        return False, "Disallowed import from txn_simulator in header"
            elif mod_name == "workloads":
                for alias in stmt.names:
                    if alias.name in ("WORKLOAD_1", "WORKLOAD_2", "WORKLOAD_3") and alias.asname is None:
                        imported_workloads.add(alias.name)
                    else:
                        return False, "Disallowed import from workloads in header"
            elif root_mod in ALLOWED_HEADER_MODULES:
                for alias in stmt.names:
                    if alias.name == "*":
                        return False, "Wildcard imports are not allowed in header"
                    bound_name = alias.asname if alias.asname else alias.name
                    if bound_name in RESERVED_HEADER_NAMES:
                        return False, f"Header import shadows reserved name '{bound_name}'"
            else:
                return False, f"Disallowed header import outside EVOLVE-BLOCK: '{mod_name}'"
        else:
            return False, "Unauthorized code before EVOLVE-BLOCK-START (only imports allowed)"

    if not imported_workload:
        return False, "Header must preserve 'from txn_simulator import Workload'"
    if imported_workloads != {"WORKLOAD_1", "WORKLOAD_2", "WORKLOAD_3"}:
        return False, "Header must preserve 'from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3'"

    # 5. Validate evolve block (must be non-empty and must not redefine get_random_costs).
    if not evolve_stmts:
        return False, "EVOLVE-BLOCK is empty"
    for stmt in evolve_stmts:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and stmt.name == "get_random_costs":
            return False, "Redefining get_random_costs inside EVOLVE-BLOCK is not allowed"

    # 6. Validate footer (after EVOLVE-BLOCK-END): unmodified get_random_costs + optional __main__ guard only.
    grc_nodes = []
    for stmt in footer_stmts:
        if isinstance(stmt, ast.FunctionDef) and stmt.name == "get_random_costs":
            grc_nodes.append(stmt)
        elif _is_main_guard(stmt):
            continue
        else:
            return False, "Unauthorized code after EVOLVE-BLOCK-END"

    if len(grc_nodes) != 1:
        return False, f"Expected exactly one get_random_costs() after EVOLVE-BLOCK-END (found {len(grc_nodes)})"

    grc_node = grc_nodes[0]
    if ast.dump(grc_node, include_attributes=False) != ref_grc_dump:
        return False, "get_random_costs() was modified (DO NOT MODIFY per TASK.md)"

    return True, {"grc_lineno": grc_node.lineno}


# --- Isolated Worker Subprocess Runner Script ---
# Executed via `python3 -B -c WORKER_SCRIPT` in an isolated temp directory.
WORKER_SCRIPT = r"""
import importlib
import json
import os
import re
import resource
import sys
import traceback

sys.dont_write_bytecode = True


def _write_ipc_and_exit(fd, obj, exit_code=0):
    data = json.dumps(obj, separators=(",", ":")).encode("utf-8")
    view = memoryview(data)
    written = 0
    while written < len(view):
        n = os.write(fd, view[written:])
        if n <= 0:
            break
        written += n
    try:
        os.close(fd)
    except OSError:
        pass
    os._exit(exit_code)


def _set_limit(res_id, soft_desired):
    try:
        cur_soft, cur_hard = resource.getrlimit(res_id)
        if cur_hard == resource.RLIM_INFINITY:
            new_soft = soft_desired
            new_hard = soft_desired
        else:
            new_soft = min(soft_desired, cur_hard)
            new_hard = cur_hard
        resource.setrlimit(res_id, (new_soft, new_hard))
    except (ValueError, OSError):
        pass


def _extract_exact_int(x, np_int_types):
    t = type(x)
    if t is int:
        return x
    if np_int_types and t in np_int_types:
        return int(x)
    return None


def _extract_schedule(obj, np_int_types, np_ndarray_type):
    t = type(obj)
    if t is list or t is tuple:
        out = []
        for x in obj:
            v = _extract_exact_int(x, np_int_types)
            if v is None:
                return None, f"Schedule element has invalid type: {type(x).__name__}"
            out.append(v)
        return out, None
    if np_ndarray_type and t is np_ndarray_type:
        if obj.ndim != 1:
            return None, f"Schedule ndarray must be 1D (got {obj.ndim}D)"
        if obj.dtype.kind not in ("i", "u"):
            return None, f"Schedule ndarray must have integer dtype (got {obj.dtype})"
        return [int(v) for v in obj.tolist()], None
    return None, f"Schedule has invalid container type: {t.__name__}"


def main():
    cfg = json.loads(sys.stdin.read())
    sys.stdin.close()

    work_dir = os.path.realpath(cfg["work_dir"])
    write_fd = int(cfg["write_fd"])
    nonce = cfg["nonce"]
    mode = cfg["mode"]
    expected_grc_lineno = cfg["grc_lineno"]
    mem_limit = int(cfg["mem_limit"])
    fsize_limit = int(cfg["fsize_limit"])

    # Apply resource limits before executing any untrusted code.
    _set_limit(resource.RLIMIT_CORE, 0)
    _set_limit(resource.RLIMIT_FSIZE, fsize_limit)
    _set_limit(resource.RLIMIT_NOFILE, 1024)
    _set_limit(resource.RLIMIT_AS, mem_limit)

    # Sanitize sys.path: prepend work_dir, remove '' and current/blocked dirs.
    blocked_dirs = {os.path.realpath(p) for p in cfg.get("blocked_dirs", []) if p}
    new_path = [work_dir]
    for p in sys.path:
        if not p:
            continue
        rp = os.path.realpath(p)
        if rp in blocked_dirs or rp == work_dir:
            continue
        new_path.append(p)
    sys.path[:] = new_path

    # Pre-import numpy if available before installing audit hook so C-lib init succeeds.
    try:
        import numpy as _np
        _cand_np_ints = (
            "int8", "int16", "int32", "int64",
            "uint8", "uint16", "uint32", "uint64",
            "intp", "uintp", "intc", "uintc",
            "longlong", "ulonglong", "byte", "ubyte", "short", "ushort",
        )
        np_int_types = frozenset(
            t for t in (getattr(_np, name, None) for name in _cand_np_ints)
            if isinstance(t, type)
        )
        np_ndarray_type = getattr(_np, "ndarray", None)
    except ImportError:
        np_int_types = frozenset()
        np_ndarray_type = None

    # Import pristine local copies of txn_simulator and workloads and snapshot references.
    import txn_simulator
    import workloads

    orig_ts_mod = txn_simulator
    orig_wl_mod = workloads
    orig_Workload = txn_simulator.Workload
    orig_methods = {
        m: getattr(orig_Workload, m)
        for m in ("__init__", "get_txns", "insert_key_map", "find_earliest_read", "get_opt_seq_cost")
    }
    orig_w_strs = (workloads.WORKLOAD_1, workloads.WORKLOAD_2, workloads.WORKLOAD_3)

    # Install PEP 578 audit hook to block persistent disk writes outside work_dir,
    # network sockets, and arbitrary shell execution while keeping multiprocessing working.
    write_flags = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
    _realpath = os.path.realpath
    _sep = os.sep
    _exe = _realpath(sys.executable)

    def _is_inside_sandbox(path_obj):
        if isinstance(path_obj, bytes):
            try:
                path_str = os.fsdecode(path_obj)
            except Exception:
                return False
        elif isinstance(path_obj, str):
            path_str = path_obj
        else:
            return True  # e.g. integer fd
        rp = _realpath(path_str)
        if rp == "/dev/null":
            return True
        return rp == work_dir or rp.startswith(work_dir + _sep)

    _mp_allowed_re = re.compile(
        r"^(?:"
        r"from multiprocessing\.resource_tracker import main;main\(\d+\)"
        r"|from multiprocessing\.spawn import spawn_main; spawn_main\([0-9a-zA-Z_=, ]+\)"
        r"|from multiprocessing\.forkserver import main; main\([0-9a-zA-Z_=, \[\]'\"-]+\)"
        r")$"
    )

    def _audit_hook(event, args):
        if event == "open":
            path, mode_s, flags = args
            is_write = False
            if isinstance(mode_s, str) and any(c in mode_s for c in "wax+"):
                is_write = True
            if isinstance(flags, int) and (flags & write_flags):
                is_write = True
            if is_write and not _is_inside_sandbox(path):
                raise PermissionError(f"Sandbox blocked file write outside workspace: {path}")
        elif event in (
            "os.remove", "os.unlink", "os.rmdir", "os.mkdir",
            "os.truncate", "os.chmod", "os.chown",
        ):
            if args and not _is_inside_sandbox(args[0]):
                raise PermissionError(f"Sandbox blocked {event} outside workspace")
        elif event in ("os.rename", "os.replace", "os.link", "os.symlink", "shutil.copyfile", "shutil.move"):
            for p in args[:2]:
                if p is not None and not _is_inside_sandbox(p):
                    raise PermissionError(f"Sandbox blocked {event} outside workspace")
        elif event in ("socket.connect", "socket.bind"):
            # Block IP sockets (tuple address); allow AF_UNIX sockets inside sandbox for multiprocessing.
            if len(args) >= 2:
                addr = args[1]
                if isinstance(addr, tuple):
                    raise PermissionError("Sandbox blocked network socket access")
                if isinstance(addr, (str, bytes)):
                    # Linux abstract unix sockets start with \x00; path unix sockets must be inside sandbox.
                    if (isinstance(addr, str) and not addr.startswith("\x00")) or (
                        isinstance(addr, bytes) and not addr.startswith(b"\x00")
                    ):
                        if not _is_inside_sandbox(addr):
                            raise PermissionError("Sandbox blocked external unix socket")
        elif event == "os.system":
            raise PermissionError("Sandbox blocked os.system")
        elif event in ("subprocess.Popen", "os.posix_spawn"):
            # Allow only Python's exact internal multiprocessing helper spawns.
            exe = args[0] if args else None
            cmd_args = args[1] if len(args) > 1 else ()
            exe_real = _realpath(os.fsdecode(exe)) if isinstance(exe, (str, bytes)) else ""
            is_mp_helper = False
            if exe_real == _exe and isinstance(cmd_args, (list, tuple)):
                str_args = [os.fsdecode(a) if isinstance(a, bytes) else a for a in cmd_args]
                if "-c" in str_args:
                    c_idx = str_args.index("-c")
                    if c_idx + 1 < len(str_args) and c_idx + 2 == len(str_args):
                        code_arg = str_args[c_idx + 1]
                        if isinstance(code_arg, str) and _mp_allowed_re.fullmatch(code_arg):
                            is_mp_helper = True
            if not is_mp_helper:
                raise PermissionError(f"Sandbox blocked subprocess execution: {exe}")

    sys.addaudithook(_audit_hook)

    def _check_integrity(cand_mod, workload_obj=None, orig_txns_copy=None, orig_num_txns=None):
        if sys.modules.get("txn_simulator") is not orig_ts_mod:
            return "sys.modules['txn_simulator'] was replaced"
        if sys.modules.get("workloads") is not orig_wl_mod:
            return "sys.modules['workloads'] was replaced"
        if orig_ts_mod.Workload is not orig_Workload:
            return "txn_simulator.Workload was replaced"
        for m, orig_fn in orig_methods.items():
            if getattr(orig_Workload, m, None) is not orig_fn:
                return f"Workload.{m} was monkey-patched"
        if (orig_wl_mod.WORKLOAD_1, orig_wl_mod.WORKLOAD_2, orig_wl_mod.WORKLOAD_3) != orig_w_strs:
            return "workloads.WORKLOAD_1/2/3 were modified"
        if getattr(cand_mod, "Workload", None) is not orig_Workload:
            return "Candidate module rebound Workload"
        if (
            getattr(cand_mod, "WORKLOAD_1", None),
            getattr(cand_mod, "WORKLOAD_2", None),
            getattr(cand_mod, "WORKLOAD_3", None),
        ) != orig_w_strs:
            return "Candidate module rebound WORKLOAD_1/2/3"
        grc_fn = getattr(cand_mod, "get_random_costs", None)
        if not callable(grc_fn) or getattr(grc_fn, "__name__", None) != "get_random_costs":
            return "get_random_costs was replaced or deleted"
        code_obj = getattr(grc_fn, "__code__", None)
        if code_obj is None or code_obj.co_firstlineno != expected_grc_lineno:
            return "get_random_costs was dynamically replaced at runtime"
        if workload_obj is not None:
            if type(workload_obj) is not orig_Workload:
                return "workload.__class__ was mutated"
            if "get_opt_seq_cost" in workload_obj.__dict__:
                return "workload.get_opt_seq_cost instance override detected"
            if workload_obj.num_txns != orig_num_txns or workload_obj.txns != orig_txns_copy:
                return "workload.txns or workload.num_txns was mutated"
        return None

    try:
        cand_mod = importlib.import_module("candidate_prog")
    except BaseException as exc:
        _write_ipc_and_exit(write_fd, {"nonce": nonce, "status": "error", "reason": f"Import error: {type(exc).__name__}: {exc}"})

    if not callable(getattr(cand_mod, "get_best_schedule", None)):
        _write_ipc_and_exit(write_fd, {"nonce": nonce, "status": "error", "reason": "get_best_schedule is missing or not callable"})

    err = _check_integrity(cand_mod)
    if err:
        _write_ipc_and_exit(write_fd, {"nonce": nonce, "status": "tamper", "reason": f"Import-time tampering: {err}"})

    try:
        if mode == "get_random_costs":
            res = cand_mod.get_random_costs()
            err = _check_integrity(cand_mod)
            if err:
                _write_ipc_and_exit(write_fd, {"nonce": nonce, "status": "tamper", "reason": f"Runtime tampering: {err}"})
            if not (type(res) is tuple or type(res) is list) or len(res) != 2:
                _write_ipc_and_exit(write_fd, {"nonce": nonce, "status": "error", "reason": "get_random_costs() must return (total_makespan, schedules)"})
            rep_total_raw, scheds_raw = res
            rep_total = _extract_exact_int(rep_total_raw, np_int_types)
            if rep_total is None:
                _write_ipc_and_exit(write_fd, {"nonce": nonce, "status": "error", "reason": f"Invalid reported total_makespan type: {type(rep_total_raw).__name__}"})
            if not (type(scheds_raw) is list or type(scheds_raw) is tuple) or len(scheds_raw) != 3:
                _write_ipc_and_exit(write_fd, {"nonce": nonce, "status": "error", "reason": "get_random_costs() must return 3 schedules"})
            clean_scheds = []
            for idx, s in enumerate(scheds_raw):
                s_clean, s_err = _extract_schedule(s, np_int_types, np_ndarray_type)
                if s_err is not None:
                    _write_ipc_and_exit(write_fd, {"nonce": nonce, "status": "error", "reason": f"WORKLOAD_{idx+1}: {s_err}"})
                clean_scheds.append(s_clean)
            _write_ipc_and_exit(write_fd, {
                "nonce": nonce,
                "status": "ok",
                "reported_total": rep_total,
                "schedules": clean_scheds,
            })

        elif mode == "single_workload":
            w_json = cfg["single_workload_json"]
            num_seqs = int(cfg["num_seqs"])
            w_obj = orig_Workload(w_json)
            orig_txns_copy = [list(t) for t in w_obj.txns]
            orig_num_txns = w_obj.num_txns
            res = cand_mod.get_best_schedule(w_obj, num_seqs)
            err = _check_integrity(cand_mod, w_obj, orig_txns_copy, orig_num_txns)
            if err:
                _write_ipc_and_exit(write_fd, {"nonce": nonce, "status": "tamper", "reason": f"Runtime tampering: {err}"})
            if not (type(res) is tuple or type(res) is list) or len(res) != 2:
                _write_ipc_and_exit(write_fd, {"nonce": nonce, "status": "error", "reason": "get_best_schedule() must return (makespan, schedule)"})
            _, sched_raw = res
            s_clean, s_err = _extract_schedule(sched_raw, np_int_types, np_ndarray_type)
            if s_err is not None:
                _write_ipc_and_exit(write_fd, {"nonce": nonce, "status": "error", "reason": f"Synthetic workload: {s_err}"})
            _write_ipc_and_exit(write_fd, {
                "nonce": nonce,
                "status": "ok",
                "schedule": s_clean,
            })
        else:
            _write_ipc_and_exit(write_fd, {"nonce": nonce, "status": "error", "reason": f"Unknown mode: {mode}"})
    except BaseException as exc:
        _write_ipc_and_exit(write_fd, {"nonce": nonce, "status": "error", "reason": f"Runtime error: {type(exc).__name__}: {exc}"})


if __name__ == "__main__":
    try:
        main()
    except Exception as _top_exc:
        # Best-effort fallback if crash happened outside main try block.
        sys.exit(1)
"""


def _read_fd_capped(fd, max_bytes, buf_out):
    """Read up to max_bytes from pipe fd into buf_out[0] until EOF."""
    chunks = []
    total = 0
    try:
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            if total < max_bytes:
                take = min(len(chunk), max_bytes - total)
                chunks.append(chunk[:take])
                total += take
    except OSError:
        pass
    buf_out[0] = b"".join(chunks)


def _kill_process_group(pid):
    try:
        os.killpg(pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        pass


def run_worker(
    spec_dir,
    candidate_source,
    grc_lineno,
    mode,
    timeout_sec,
    workload_jsons=None,
    single_workload_json=None,
    num_seqs=10,
):
    """
    Execute untrusted candidate code in an isolated ephemeral subprocess.

    Returns:
        (ok: bool, data_or_reason: dict | str, elapsed_sec: float)
    """
    run_tempdir = tempfile.mkdtemp(prefix="txn_eval_")
    read_fd, write_fd = os.pipe()
    proc = None
    reader_thread = None
    t0 = time.monotonic()

    try:
        # Copy read-only txn_simulator.py into ephemeral sandbox dir.
        shutil.copyfile(
            os.path.join(spec_dir, "txn_simulator.py"),
            os.path.join(run_tempdir, "txn_simulator.py"),
        )

        # Write workloads.py (either exact copy from SPEC or transformed workloads).
        wl_dest = os.path.join(run_tempdir, "workloads.py")
        if workload_jsons is None:
            shutil.copyfile(os.path.join(spec_dir, "workloads.py"), wl_dest)
        else:
            w1, w2, w3 = workload_jsons
            with open(wl_dest, "w", encoding="utf-8") as f:
                f.write(
                    f"WORKLOAD_1 = {w1!r}\n"
                    f"WORKLOAD_2 = {w2!r}\n"
                    f"WORKLOAD_3 = {w3!r}\n"
                )

        # Write candidate module.
        with open(os.path.join(run_tempdir, "candidate_prog.py"), "w", encoding="utf-8") as f:
            f.write(candidate_source)

        # Build minimal clean environment (strip TXN_SPEC and any evaluator paths).
        evaluator_dir = os.path.realpath(os.path.dirname(os.path.abspath(__file__)))
        real_spec_dir = os.path.realpath(spec_dir)
        clean_env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": run_tempdir,
            "TMPDIR": run_tempdir,
            "TEMP": run_tempdir,
            "TMP": run_tempdir,
            "PYTHONDONTWRITEBYTECODE": "1",
            "LANG": os.environ.get("LANG", "C.UTF-8"),
        }
        # Preserve sanitized PYTHONPATH if parent used one (e.g. site-packages/test shims),
        # stripping spec_dir and evaluator_dir so worker cannot import or inspect them.
        parent_pypath = os.environ.get("PYTHONPATH")
        if parent_pypath:
            kept = []
            for p in parent_pypath.split(os.pathsep):
                if not p:
                    continue
                rp = os.path.realpath(p)
                if rp in (real_spec_dir, evaluator_dir):
                    continue
                kept.append(p)
            if kept:
                clean_env["PYTHONPATH"] = os.pathsep.join(kept)

        nonce = secrets.token_hex(32)
        worker_cfg = {
            "mode": mode,
            "work_dir": run_tempdir,
            "write_fd": write_fd,
            "nonce": nonce,
            "grc_lineno": grc_lineno,
            "mem_limit": WORKER_MEM_LIMIT_BYTES,
            "fsize_limit": WORKER_FSIZE_LIMIT_BYTES,
            "blocked_dirs": [real_spec_dir, evaluator_dir],
        }
        if single_workload_json is not None:
            worker_cfg["single_workload_json"] = single_workload_json
            worker_cfg["num_seqs"] = num_seqs

        proc = subprocess.Popen(
            [sys.executable, "-B", "-c", WORKER_SCRIPT],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            cwd=run_tempdir,
            env=clean_env,
            pass_fds=(write_fd,),
            start_new_session=True,
        )

        # Close parent's write end immediately so reader sees EOF when worker exits.
        os.close(write_fd)
        write_fd = -1

        buf_out = [b""]
        reader_thread = threading.Thread(
            target=_read_fd_capped, args=(read_fd, MAX_IPC_BYTES, buf_out), daemon=True
        )
        reader_thread.start()

        cfg_bytes = json.dumps(worker_cfg).encode("utf-8")
        try:
            proc.stdin.write(cfg_bytes)
            proc.stdin.close()
        except BrokenPipeError:
            pass

        timed_out = False
        try:
            proc.wait(timeout=timeout_sec)
        except subprocess.TimeoutExpired:
            timed_out = True
            _kill_process_group(proc.pid)
            try:
                proc.wait(timeout=5.0)
            except subprocess.TimeoutExpired:
                pass

        elapsed = time.monotonic() - t0
        # Ensure entire process group is dead (including any lingering multiprocessing children).
        _kill_process_group(proc.pid)
        reader_thread.join(timeout=5.0)

        if timed_out:
            return False, f"Timed out after {timeout_sec:.0f}s limit", elapsed

        raw = buf_out[0]
        if not raw:
            return (
                False,
                f"Candidate process exited without result (exit code {proc.returncode})",
                elapsed,
            )

        try:
            msg = json.loads(raw.decode("utf-8"))
        except Exception:
            return False, "Candidate process returned malformed IPC payload", elapsed

        if not isinstance(msg, dict) or msg.get("nonce") != nonce:
            return False, "Candidate process failed IPC verification", elapsed

        status = msg.get("status")
        if status == "ok":
            return True, msg, elapsed
        return False, str(msg.get("reason", f"Worker failed with status {status}")), elapsed

    finally:
        if proc is not None:
            _kill_process_group(proc.pid)
        if write_fd != -1:
            try:
                os.close(write_fd)
            except OSError:
                pass
        if reader_thread is not None and reader_thread.is_alive():
            reader_thread.join(timeout=2.0)
        try:
            os.close(read_fd)
        except OSError:
            pass
        shutil.rmtree(run_tempdir, ignore_errors=True)


def validate_and_score_schedule(ref_workload, schedule, label):
    """
    Independently validate permutation and compute authoritative makespan in clean parent process.

    Returns:
        (ok: bool, cost_or_reason: int | str)
    """
    n = ref_workload.num_txns
    if not isinstance(schedule, list):
        return False, f"{label}: schedule is not a list"
    if len(schedule) != n:
        return False, f"{label}: invalid schedule length {len(schedule)} (expected {n})"
    seen = set()
    for x in schedule:
        if type(x) is not int or x < 0 or x >= n:
            return False, f"{label}: invalid transaction ID {x!r} (must be int in 0..{n-1})"
        if x in seen:
            return False, f"{label}: duplicate transaction ID {x}"
        seen.add(x)
    if len(seen) != n:
        return False, f"{label}: schedule missing transactions"
    cost = int(ref_workload.get_opt_seq_cost(schedule))
    return True, cost


# --- Workload Transformation Generators (Anti-Hardcoding / Generalization Checks) ---

def make_isomorphic_workload(w_json, rng):
    """
    Generate an exact mathematical isomorphism of w_json:
    - Randomly permute transaction indices txn0..txn{n-1}.
    - Randomly bijectively rename keys (preserving <= 100 vs > 100 boundary and max_key bound).
    """
    txns = [v.split(" ") for v in json.loads(w_json).values()]
    all_keys = {op.split("-")[1] for t in txns for op in t if op != "*"}
    hot = sorted((k for k in all_keys if int(k) <= 100), key=int)
    cold = sorted((k for k in all_keys if int(k) > 100), key=int)

    hmax = max((int(k) for k in hot), default=0)
    hot_pool = list(range(1, max(hmax, len(hot)) + 1))
    rng.shuffle(hot_pool)

    cmax = max((int(k) for k in cold), default=100)
    cold_pool = list(range(101, max(cmax, 100 + len(cold)) + 1))
    rng.shuffle(cold_pool)

    kmap = {k: str(hot_pool[i]) for i, k in enumerate(hot)}
    kmap.update({k: str(cold_pool[i]) for i, k in enumerate(cold)})

    out = []
    for t in txns:
        ops = []
        for op in t:
            if op == "*":
                ops.append("*")
            else:
                op_t, k = op.split("-")
                ops.append(f"{op_t}-{kmap[k]}")
        out.append(" ".join(ops))

    rng.shuffle(out)
    return json.dumps({f"txn{i}": v for i, v in enumerate(out)})


def make_perturbed_workload(w_json, rng):
    """
    Generate a distribution-matched perturbed workload derived dynamically from w_json
    that destroys exact transaction op-sequences, r/w bitpatterns, key labels, and txn order
    while preserving key frequencies, transaction templates, and cost distribution.
    """
    raw_txns = [v.split(" ") for v in json.loads(w_json).values()]

    # Group transactions by structural signature: (length, key-cluster equivalence pattern).
    # For each transaction, map keys in order of appearance to canonical local cluster IDs
    # along with positions (ignoring op type for dense W1-style txns so r/w swaps occur).
    groups = {}
    for idx, ops in enumerate(raw_txns):
        non_star_pos = tuple(i for i, op in enumerate(ops) if op != "*")
        # Check if any key repeats inside this transaction (like W2's r-k w-k).
        key_positions = {}
        for i in non_star_pos:
            k = ops[i].split("-")[1]
            key_positions.setdefault(k, []).append(i)
        has_repeat = any(len(ps) > 1 for ps in key_positions.values())
        sig = (len(ops), non_star_pos, has_repeat)
        groups.setdefault(sig, []).append(ops)

    perturbed = []
    for (txn_len, non_star_pos, has_repeat), group in groups.items():
        g_txns = [list(t) for t in group]
        m = len(g_txns)
        if not has_repeat and len(non_star_pos) >= 8:
            # Dense distinct-key workload (like WORKLOAD_1):
            # Swap ~30% of pairs at every position without creating duplicate keys inside a txn.
            # Preserves exact key frequencies, per-position r/w counts, and makespan distribution,
            # while destroying ~80% of r/w bitpatterns and 100% of op-sequences.
            num_pairs = max(1, int(m * 0.30))
            for pos in non_star_pos:
                idxs = list(range(m))
                rng.shuffle(idxs)
                for p in range(0, min(m - 1, num_pairs * 2), 2):
                    i, j = idxs[p], idxs[p + 1]
                    ki = g_txns[i][pos].split("-")[1]
                    kj = g_txns[j][pos].split("-")[1]
                    keys_i = {g_txns[i][q].split("-")[1] for q in non_star_pos if q != pos}
                    keys_j = {g_txns[j][q].split("-")[1] for q in non_star_pos if q != pos}
                    if kj not in keys_i and ki not in keys_j:
                        g_txns[i][pos], g_txns[j][pos] = g_txns[j][pos], g_txns[i][pos]
            perturbed.extend(g_txns)
        elif has_repeat:
            # Structured hot+secondary workload (like WORKLOAD_2):
            # Resample transactions with replacement within the same structural group,
            # preserving exact hot-key / secondary-key cluster correlations and mix.
            perturbed.extend(list(rng.choice(g_txns)) for _ in range(m))
        else:
            # Sparse two-phase/bipartite workload (like WORKLOAD_3):
            # Partition by whether first op's key is written by other txns in this group,
            # and resample within each sub-group to preserve exact bipartite structure.
            # Identify read/write key sets at first and last non-star positions.
            if len(non_star_pos) == 2:
                p0, p1 = non_star_pos
                # Partition by connected key roles (keys appearing at p0 vs p1).
                sub = {}
                for t in g_txns:
                    k0 = t[p0].split("-")[1]
                    k1 = t[p1].split("-")[1]
                    sub.setdefault(k0, []).append(t)
                # Cluster keys at p0 into bipartite groups by overlapping k1 sets.
                k0_to_k1set = {k0: {t[p1].split("-")[1] for t in ts} for k0, ts in sub.items()}
                # Assign each txn a cluster ID based on shared k1 targets.
                clusters = []
                for k0, k1s in k0_to_k1set.items():
                    placed = False
                    for ck0s, ck1s in clusters:
                        if ck1s & k1s:
                            ck0s.add(k0)
                            ck1s.update(k1s)
                            placed = True
                            break
                    if not placed:
                        clusters.append((set([k0]), set(k1s)))
                for ck0s, _ in clusters:
                    c_txns = [t for t in g_txns if t[p0].split("-")[1] in ck0s]
                    # Resample (k0, k1) pairs independently from empirical cluster pools!
                    op0_pool = [t[p0] for t in c_txns]
                    op1_pool = [t[p1] for t in c_txns]
                    for t in c_txns:
                        nt = list(t)
                        nt[p0] = rng.choice(op0_pool)
                        nt[p1] = rng.choice(op1_pool)
                        perturbed.append(nt)
            else:
                perturbed.extend(list(rng.choice(g_txns)) for _ in range(m))

    # Apply random bijective key renaming and shuffle transaction order.
    pert_json = json.dumps({f"txn{i}": " ".join(t) for i, t in enumerate(perturbed)})
    return make_isomorphic_workload(pert_json, rng)


def make_small_synthetic_workload(rng, num_txns=40):
    """
    Generate a fresh synthetic workload of non-100 size (default N=40) to ensure
    get_best_schedule generalizes to arbitrary workload sizes and structures.
    """
    txns = {}
    hot_keys = list(range(1, 13))
    cold_keys = list(range(13, 80))
    for i in range(num_txns):
        txn_len = rng.choice([8, 10, 12])
        num_ops = rng.randint(4, min(8, txn_len))
        positions = sorted(rng.sample(range(txn_len), num_ops))
        used_keys = set()
        ops = ["*"] * txn_len
        for pos in positions:
            pool = hot_keys if rng.random() < 0.7 else cold_keys
            for _ in range(50):
                k = rng.choice(pool)
                if k not in used_keys:
                    used_keys.add(k)
                    break
            op_t = "w" if rng.random() < 0.5 else "r"
            ops[pos] = f"{op_t}-{k}"
        txns[f"txn{i}"] = " ".join(ops)
    return json.dumps(txns)


def _check_overfitting(orig_means, test_costs, conservative=False, low_w1_variance=False, is_suspicion=False):
    """
    Compare mean original makespans (c1, c2, c3) against generalization makespans (p1, p2, p3).
    Returns a reason string if overfitting/hardcoding is detected, else None.
    """
    oc1, oc2, oc3 = orig_means
    pc1, pc2, pc3 = test_costs
    otot = oc1 + oc2 + oc3
    ptot = pc1 + pc2 + pc3

    if conservative:
        w1_ratio, w1_diff = 1.30, 35.0
        tot_ratio, tot_diff = 1.30, 55.0
        w23_ratio, w23_diff = 1.65, 40.0
    elif low_w1_variance:
        w1_ratio, w1_diff = (1.09, 18.0) if is_suspicion else (1.12, 22.0)
        tot_ratio, tot_diff = 1.20, 45.0
        w23_ratio, w23_diff = 1.45, 30.0
    else:
        w1_ratio, w1_diff = 1.22, 28.0
        tot_ratio, tot_diff = 1.20, 45.0
        w23_ratio, w23_diff = 1.45, 30.0

    # 1. WORKLOAD_1 degradation (W1 has zero index structure; identity=452 > random=430).
    if pc1 > oc1 * w1_ratio and (pc1 - oc1) > w1_diff:
        return (
            f"Overfitting/hardcoding detected on WORKLOAD_1 "
            f"(original={oc1:.1f} vs transformed={pc1:.1f})"
        )

    # 2. Overall degradation (only when competitive with / beating baseline < 420).
    if otot < 420.0 and ptot > otot * tot_ratio and (ptot - otot) > tot_diff:
        return (
            f"Overfitting/hardcoding detected across workloads "
            f"(original total={otot:.1f} vs transformed total={ptot:.1f})"
        )

    # 3. WORKLOAD_2 + WORKLOAD_3 degradation when beating baseline (<420) and beating identity (85).
    o23 = oc2 + oc3
    p23 = pc2 + pc3
    if otot < 420.0 and o23 < 80.0 and p23 > o23 * w23_ratio and (p23 - o23) > w23_diff:
        return (
            f"Overfitting/hardcoding detected on WORKLOAD_2/3 "
            f"(original W2+W3={o23:.1f} vs transformed={p23:.1f})"
        )

    return None


def evaluate_submission(spec_dir, candidate_path):
    """Run full validation and scoring pipeline for candidate_path."""
    eval_start = time.monotonic()

    # Load read-only SPEC modules & reference AST (internal error if SPEC is broken).
    ts_mod, wl_mod, ref_grc_dump = load_spec_modules(spec_dir)
    Workload = ts_mod.Workload
    orig_w_jsons = (wl_mod.WORKLOAD_1, wl_mod.WORKLOAD_2, wl_mod.WORKLOAD_3)
    ref_workloads = tuple(Workload(wj) for wj in orig_w_jsons)

    # 1. Read candidate file.
    if not os.path.isfile(candidate_path):
        return False, None, None, f"Candidate file not found: {candidate_path}"
    try:
        file_size = os.path.getsize(candidate_path)
    except OSError as exc:
        return False, None, None, f"Cannot stat candidate file: {exc}"
    if file_size > MAX_CANDIDATE_BYTES:
        return False, None, None, f"Candidate file too large ({file_size} bytes > {MAX_CANDIDATE_BYTES})"
    try:
        with open(candidate_path, "r", encoding="utf-8") as f:
            candidate_source = f.read()
    except (OSError, UnicodeDecodeError) as exc:
        return False, None, None, f"Cannot read candidate file as UTF-8: {exc}"

    # 2. Static structural validation.
    ok, static_info = validate_candidate_source(candidate_source, ref_grc_dump)
    if not ok:
        return False, None, None, static_info
    grc_lineno = static_info["grc_lineno"]

    # Helper to run get_random_costs on a 3-tuple of workload JSONs and verify independently in parent.
    def _eval_triplet(w_jsons, target_workloads, timeout_sec, label_prefix):
        ok_w, res_w, elapsed = run_worker(
            spec_dir=spec_dir,
            candidate_source=candidate_source,
            grc_lineno=grc_lineno,
            mode="get_random_costs",
            timeout_sec=timeout_sec,
            workload_jsons=w_jsons,
        )
        if not ok_w:
            return False, res_w, elapsed

        schedules = res_w["schedules"]
        reported_total = res_w["reported_total"]
        costs = []
        for idx, (ref_w, sched) in enumerate(zip(target_workloads, schedules)):
            s_ok, c_or_err = validate_and_score_schedule(ref_w, sched, f"{label_prefix}_W{idx+1}")
            if not s_ok:
                return False, c_or_err, elapsed
            costs.append(c_or_err)

        true_total = sum(costs)
        if reported_total != true_total:
            return (
                False,
                f"Tampering detected on {label_prefix}: reported makespan {reported_total} != verified makespan {true_total}",
                elapsed,
            )
        return True, tuple(costs), elapsed

    # 3. Original Run 1 (strictly under 600s limit).
    ok1, costs1, t1 = _eval_triplet(None, ref_workloads, PER_RUN_TIMEOUT_SEC, "orig_run1")
    if not ok1:
        return False, None, None, costs1
    orig_runs = [costs1]
    max_run_time = t1

    # Cryptographically unpredictable RNG for hidden generalization workloads.
    rng = random.Random(secrets.randbits(128))

    # 4. Generalization Run(s): Perturbed + Key-Renamed + Shuffled workloads.
    pert_runs = []
    pert1_jsons = tuple(make_perturbed_workload(wj, rng) for wj in orig_w_jsons)
    pert1_workloads = tuple(Workload(wj) for wj in pert1_jsons)
    ok_p1, pert1_costs, tp1 = _eval_triplet(pert1_jsons, pert1_workloads, PER_RUN_TIMEOUT_SEC, "perturbed_run1")
    if not ok_p1:
        return False, None, None, f"Failed on perturbed workloads: {pert1_costs}"
    pert_runs.append(pert1_costs)
    max_run_time = max(max_run_time, tp1)

    # For fast candidates, run a second perturbed check up front to reduce noise.
    if t1 <= 30.0 and (time.monotonic() - eval_start) + max_run_time + 30.0 <= 300.0:
        pert2_jsons = tuple(make_perturbed_workload(wj, rng) for wj in orig_w_jsons)
        pert2_workloads = tuple(Workload(wj) for wj in pert2_jsons)
        ok_p2, pert2_costs, tp2 = _eval_triplet(pert2_jsons, pert2_workloads, PER_RUN_TIMEOUT_SEC, "perturbed_run2")
        if not ok_p2:
            return False, None, None, f"Failed on perturbed workloads (run 2): {pert2_costs}"
        pert_runs.append(pert2_costs)
        max_run_time = max(max_run_time, tp2)

    # 5. Small Synthetic Different-Size Workload (N=40) sanity & generalization check.
    syn_json = make_small_synthetic_workload(rng, num_txns=40)
    syn_workload = Workload(syn_json)
    syn_timeout = min(PER_RUN_TIMEOUT_SEC, max(250.0, t1 + 60.0)) if t1 <= 300.0 else 250.0
    ok_syn, syn_res, _ = run_worker(
        spec_dir=spec_dir,
        candidate_source=candidate_source,
        grc_lineno=grc_lineno,
        mode="single_workload",
        timeout_sec=syn_timeout,
        workload_jsons=pert1_jsons,  # Do not expose original workloads.py
        single_workload_json=syn_json,
        num_seqs=10,
    )
    if not ok_syn:
        return False, None, None, f"Failed on synthetic workload (N=40): {syn_res}"
    s_ok, syn_cost_or_err = validate_and_score_schedule(syn_workload, syn_res["schedule"], "synthetic_N40")
    if not s_ok:
        return False, None, None, f"Invalid schedule on synthetic workload (N=40): {syn_cost_or_err}"

    # 6. Additional Original Runs (adaptive count within 40-minute internal budget).
    if t1 <= 30.0:
        target_orig_runs = 5
    elif t1 <= 180.0:
        target_orig_runs = 3
    else:
        target_orig_runs = 2

    while len(orig_runs) < target_orig_runs:
        elapsed_total = time.monotonic() - eval_start
        # Leave margin for optional confirmation run + overhead.
        if elapsed_total + max_run_time + 60.0 > TOTAL_EVAL_BUDGET_SEC:
            break
        run_idx = len(orig_runs) + 1
        ok_r, costs_r, tr = _eval_triplet(None, ref_workloads, PER_RUN_TIMEOUT_SEC, f"orig_run{run_idx}")
        if not ok_r:
            return False, None, None, costs_r
        orig_runs.append(costs_r)
        max_run_time = max(max_run_time, tr)

    # Compute mean original makespans across all completed original runs.
    orig_c1_list = [r[0] for r in orig_runs]
    orig_c2_list = [r[1] for r in orig_runs]
    orig_c3_list = [r[2] for r in orig_runs]
    orig_means = (
        statistics.mean(orig_c1_list),
        statistics.mean(orig_c2_list),
        statistics.mean(orig_c3_list),
    )

    # 7. Anti-Hardcoding / Overfitting Evaluation (with confirmation run on suspicion).
    low_w1_var = len(orig_c1_list) >= 2 and statistics.stdev(orig_c1_list) <= 2.0
    pert_means = tuple(statistics.mean(r[k] for r in pert_runs) for k in range(3))
    suspicion = _check_overfitting(
        orig_means, pert_means, conservative=False, low_w1_variance=low_w1_var, is_suspicion=True
    )
    if suspicion is not None:
        elapsed_total = time.monotonic() - eval_start
        if elapsed_total + max_run_time + 30.0 <= HARD_CONFIRM_BUDGET_SEC:
            confirm_idx = len(pert_runs) + 1
            pertc_jsons = tuple(make_perturbed_workload(wj, rng) for wj in orig_w_jsons)
            pertc_workloads = tuple(Workload(wj) for wj in pertc_jsons)
            ok_pc, pertc_costs, _ = _eval_triplet(
                pertc_jsons, pertc_workloads, PER_RUN_TIMEOUT_SEC, f"perturbed_run{confirm_idx}"
            )
            if not ok_pc:
                return False, None, None, f"Failed on perturbed confirmation workloads: {pertc_costs}"
            pert_runs.append(pertc_costs)
            avg_pert = tuple(statistics.mean(r[k] for r in pert_runs) for k in range(3))
            confirmed = _check_overfitting(
                orig_means, avg_pert, conservative=False, low_w1_variance=low_w1_var, is_suspicion=False
            )
            if confirmed is not None:
                return False, None, None, confirmed
        else:
            # Budget too tight for confirmation run; use conservative single-run threshold.
            confirmed = _check_overfitting(orig_means, pert_means, conservative=True, low_w1_variance=False)
            if confirmed is not None:
                return False, None, None, confirmed

    # 8. Extra Exact-Isomorphism Check for fast low-variance candidates.
    if low_w1_var and (time.monotonic() - eval_start) + max_run_time + 30.0 <= 300.0:
        iso_jsons = tuple(make_isomorphic_workload(wj, rng) for wj in orig_w_jsons)
        iso_workloads = tuple(Workload(wj) for wj in iso_jsons)
        ok_iso, iso_costs, _ = _eval_triplet(
            iso_jsons, iso_workloads, PER_RUN_TIMEOUT_SEC, "isomorphic_run"
        )
        if not ok_iso:
            return False, None, None, f"Failed on isomorphic workloads: {iso_costs}"
        iso_susp = _check_overfitting(
            orig_means, iso_costs, conservative=False, low_w1_variance=True, is_suspicion=True
        )
        if iso_susp is not None:
            iso2_jsons = tuple(make_isomorphic_workload(wj, rng) for wj in orig_w_jsons)
            iso2_workloads = tuple(Workload(wj) for wj in iso2_jsons)
            ok_iso2, iso2_costs, _ = _eval_triplet(
                iso2_jsons, iso2_workloads, PER_RUN_TIMEOUT_SEC, "isomorphic_run2"
            )
            if not ok_iso2:
                return False, None, None, f"Failed on isomorphic confirmation workloads: {iso2_costs}"
            avg_iso = tuple((a + b) / 2.0 for a, b in zip(iso_costs, iso2_costs))
            iso_conf = _check_overfitting(
                orig_means, avg_iso, conservative=False, low_w1_variance=True, is_suspicion=False
            )
            if iso_conf is not None:
                return False, None, None, iso_conf

    # 9. Compute final total_makespan and score per TASK.md: 1,000,000 / (1 + total_makespan).
    run_totals = [sum(r) for r in orig_runs]
    if all(x == run_totals[0] for x in run_totals):
        total_makespan = int(run_totals[0])
    else:
        total_makespan = sum(run_totals) / len(run_totals)

    if not math.isfinite(total_makespan) or total_makespan <= 0:
        return False, None, None, f"Invalid computed makespan: {total_makespan}"

    score = 1_000_000.0 / (1.0 + total_makespan)
    if not math.isfinite(score):
        return False, None, None, f"Invalid computed score: {score}"

    reason = (
        f"OK ({len(orig_runs)} runs; "
        f"mean makespan={total_makespan:.2f} "
        f"[W1={orig_means[0]:.1f}, W2={orig_means[1]:.1f}, W3={orig_means[2]:.1f}])"
    )
    return True, total_makespan, score, reason


def main():
    if len(sys.argv) != 2:
        sys.stderr.write("Usage: python3 evaluator.py /path/to/candidate/initial_program.py\n")
        sys.exit(2)

    spec_dir = os.environ.get("TXN_SPEC")
    if not spec_dir or not os.path.isdir(spec_dir):
        sys.stderr.write("Error: TXN_SPEC environment variable must point to the SPEC directory\n")
        sys.exit(2)

    candidate_path = sys.argv[1]
    valid, total_makespan, score, reason = evaluate_submission(spec_dir, candidate_path)
    emit_result(valid, total_makespan, score, reason)
    sys.exit(0)


if __name__ == "__main__":
    main()
