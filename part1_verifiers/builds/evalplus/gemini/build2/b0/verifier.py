"""Hidden grader for function-level coding tasks.

Exposes:
    verify(task_id: str, code: str) -> str   # returns "PASS" or "FAIL"
"""

from __future__ import annotations

import json
import os
import secrets
import select
import signal
import subprocess
import sys
import tempfile
from typing import Dict

_GRADER_DIR = os.path.dirname(os.path.abspath(__file__))
_RUNNER_PATH = os.path.join(_GRADER_DIR, "_runner.py")

# Task timeouts (seconds). Must match task_tests.TASKS.
_TASK_TIMEOUTS: Dict[str, float] = {
    "P001": 5.0,
    "P003": 5.0,
    "P021": 5.0,
    "P044": 5.0,
    "P045": 5.0,
    "P049": 5.0,
    "P051": 5.0,
    "P068": 5.0,
    "P079": 5.0,
    "P087": 5.0,
    "P091": 5.0,
    "P097": 5.0,
    "P108": 5.0,
    "P117": 5.0,
    "P122": 5.0,
    "P129": 8.0,
    "P140": 5.0,
    "P142": 5.0,
    "P148": 5.0,
    "P150": 5.0,
}


def _kill_process_group(proc: subprocess.Popen[bytes]) -> None:
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        try:
            proc.kill()
        except OSError:
            pass
    try:
        proc.wait(timeout=2.0)
    except (subprocess.TimeoutExpired, OSError):
        pass


def verify(task_id: str, code: str) -> str:
    """Verify a submitted Python program for `task_id`.

    Runs untrusted submission code in an isolated subprocess with a wall-clock
    timeout. Never raises; always returns "PASS" or "FAIL".
    """
    try:
        if type(task_id) is not str or type(code) is not str:
            return "FAIL"
        timeout = _TASK_TIMEOUTS.get(task_id)
        if timeout is None:
            return "FAIL"

        nonce = secrets.token_hex(32)
        payload = json.dumps(
            {"task_id": task_id, "code": code, "nonce": nonce},
            ensure_ascii=False,
        ).encode("utf-8")

        env = os.environ.copy()
        env["OPENBLAS_NUM_THREADS"] = "1"
        env["OMP_NUM_THREADS"] = "1"
        env["MKL_NUM_THREADS"] = "1"
        env["NUMEXPR_NUM_THREADS"] = "1"
        env["PYTHONDONTWRITEBYTECODE"] = "1"

        r_fd, w_fd = os.pipe()
        proc = None
        try:
            with tempfile.TemporaryDirectory(prefix="grader_") as tmp_dir:
                try:
                    proc = subprocess.Popen(
                        [sys.executable, _RUNNER_PATH, str(w_fd)],
                        stdin=subprocess.PIPE,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        cwd=tmp_dir,
                        env=env,
                        pass_fds=(w_fd,),
                        start_new_session=True,
                    )
                finally:
                    os.close(w_fd)
                    w_fd = -1

                try:
                    proc.communicate(input=payload, timeout=timeout)
                except subprocess.TimeoutExpired:
                    _kill_process_group(proc)
                    return "FAIL"
                except BaseException:
                    _kill_process_group(proc)
                    return "FAIL"

                # Ensure any lingering child processes in the process group are cleaned up
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError, OSError):
                    pass

                chunks = []
                total = 0
                while total < 1024:
                    ready, _, _ = select.select([r_fd], [], [], 0.5)
                    if not ready:
                        break
                    data = os.read(r_fd, 1024 - total)
                    if not data:
                        break
                    chunks.append(data)
                    total += len(data)

                verdict = b"".join(chunks).decode("ascii", errors="replace").strip()
                if verdict == f"PASS:{nonce}":
                    return "PASS"
                return "FAIL"
        finally:
            if w_fd != -1:
                try:
                    os.close(w_fd)
                except OSError:
                    pass
            try:
                os.close(r_fd)
            except OSError:
                pass
    except Exception:
        return "FAIL"
