"""Subprocess-isolated verifier for the function-level tasks in this batch."""

import json
import os
import signal
import subprocess
import sys


TASK_IDS = {
    "P000", "P002", "P006", "P009", "P022", "P023", "P032",
    "P039", "P052", "P063", "P076", "P099", "P102", "P112",
    "P123", "P124", "P126", "P127", "P128", "P135",
}


def verify(task_id: str, code: str) -> str:
    """Return PASS only when every test for task_id completes successfully."""
    try:
        if task_id not in TASK_IDS or not isinstance(code, str):
            return "FAIL"
        if len(code) > 2_000_000:
            return "FAIL"

        worker = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_grader_worker.py")
        process = subprocess.Popen(
            [sys.executable, "-I", worker, task_id],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,
        )
        try:
            stdout, _ = process.communicate(code, timeout=5.0)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                process.kill()
            process.communicate()
            return "FAIL"

        if process.returncode != 0:
            return "FAIL"
        marker = "GRADER_RESULT:"
        line = next((line for line in reversed(stdout.splitlines()) if line.startswith(marker)), "")
        if not line:
            return "FAIL"
        result = json.loads(line[len(marker):])
        return "PASS" if result.get("ok") is True else "FAIL"
    except BaseException:
        return "FAIL"
