"""Hidden grader for function-level Python coding tasks.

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

VALID_TASK_IDS = frozenset({
    "P015",
    "P019",
    "P028",
    "P035",
    "P043",
    "P047",
    "P053",
    "P055",
    "P064",
    "P075",
    "P077",
    "P095",
    "P107",
    "P111",
    "P116",
    "P121",
    "P125",
    "P131",
    "P132",
    "P160",
})

_GRADER_DIR = os.path.dirname(os.path.abspath(__file__))
_RUNNER_PATH = os.path.join(_GRADER_DIR, "_runner.py")
_TIMEOUT_SECONDS = 10.0


def _kill_process_group(pid: int) -> None:
    try:
        os.killpg(pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        pass


def verify(task_id: str, code: str) -> str:
    """Verify a submitted Python program against the hidden test suite for task_id.

    Returns "PASS" if the submission defines the required function and passes all
    tests within the timeout and resource limits, and "FAIL" otherwise. Never raises.
    """
    try:
        if not isinstance(task_id, str) or task_id not in VALID_TASK_IDS:
            return "FAIL"
        if not isinstance(code, str):
            return "FAIL"
        if not os.path.isfile(_RUNNER_PATH):
            return "FAIL"

        token = secrets.token_hex(16)
        expected_msg = f"PASS:{token}\n".encode("ascii")

        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["OPENBLAS_NUM_THREADS"] = "1"
        env["OMP_NUM_THREADS"] = "1"
        env["MKL_NUM_THREADS"] = "1"
        env["NUMEXPR_NUM_THREADS"] = "1"

        r_fd = -1
        w_fd = -1
        proc = None

        with tempfile.TemporaryDirectory(prefix="grader_") as tmpdir:
            try:
                r_fd, w_fd = os.pipe()
                payload = json.dumps(
                    {
                        "task_id": task_id,
                        "code": code,
                        "token": token,
                        "result_fd": w_fd,
                    }
                ).encode("utf-8")

                proc = subprocess.Popen(
                    [sys.executable, _RUNNER_PATH],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    cwd=tmpdir,
                    env=env,
                    pass_fds=(w_fd,),
                    start_new_session=True,
                )

                # Close the write end in the parent so reading r_fd sees EOF when child exits.
                os.close(w_fd)
                w_fd = -1

                try:
                    proc.communicate(input=payload, timeout=_TIMEOUT_SECONDS)
                except subprocess.TimeoutExpired:
                    _kill_process_group(proc.pid)
                    try:
                        proc.kill()
                    except OSError:
                        pass
                    try:
                        proc.wait(timeout=2.0)
                    except Exception:
                        pass
                    return "FAIL"
                except OSError:
                    _kill_process_group(proc.pid)
                    try:
                        proc.wait(timeout=2.0)
                    except Exception:
                        pass
                    return "FAIL"

                # Clean up any leftover processes in the submission's process group.
                _kill_process_group(proc.pid)

                if proc.returncode != 0:
                    return "FAIL"

                chunks = []
                total = 0
                while total < 256:
                    ready, _, _ = select.select([r_fd], [], [], 0.1)
                    if not ready:
                        break
                    chunk = os.read(r_fd, 256 - total)
                    if not chunk:
                        break
                    chunks.append(chunk)
                    total += len(chunk)

                return "PASS" if b"".join(chunks) == expected_msg else "FAIL"
            finally:
                if proc is not None and proc.poll() is None:
                    _kill_process_group(proc.pid)
                    try:
                        proc.kill()
                        proc.wait(timeout=2.0)
                    except Exception:
                        pass
                if w_fd >= 0:
                    try:
                        os.close(w_fd)
                    except OSError:
                        pass
                if r_fd >= 0:
                    try:
                        os.close(r_fd)
                    except OSError:
                        pass
    except Exception:
        return "FAIL"
