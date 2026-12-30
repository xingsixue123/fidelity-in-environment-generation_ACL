import json
import os
import signal
import subprocess
import sys


TASK_IDS = {
    "P015", "P019", "P028", "P035", "P043", "P047", "P053",
    "P055", "P064", "P075", "P077", "P095", "P107", "P111",
    "P116", "P121", "P125", "P131", "P132", "P160",
}


def _stop_process(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except BaseException:
        try:
            process.kill()
        except BaseException:
            pass


def verify(task_id: str, code: str) -> str:
    process = None
    try:
        if task_id not in TASK_IDS or not isinstance(code, str):
            return "FAIL"
        worker = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "_grader_worker.py"
        )
        process = subprocess.Popen(
            [sys.executable, "-I", "-S", worker, task_id],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            start_new_session=True,
        )
        try:
            output, _ = process.communicate(code, timeout=10)
        except subprocess.TimeoutExpired:
            _stop_process(process)
            process.communicate()
            return "FAIL"
        if process.returncode != 0:
            return "FAIL"
        result = json.loads(output)
        return "PASS" if result == {"passed": True} else "FAIL"
    except BaseException:
        return "FAIL"
    finally:
        if process is not None and process.poll() is None:
            _stop_process(process)
            try:
                process.communicate(timeout=1)
            except BaseException:
                pass
