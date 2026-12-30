import json
import os
import signal
import subprocess
import sys


RUNNER_TIMEOUT_SECONDS = 25.0
MAX_CODE_CHARS = 1_000_000
RESULT_PREFIX = "__GRADER_RESULT__:"


def _kill_process_tree(process):
    try:
        os.killpg(os.getpgid(process.pid), signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        try:
            process.kill()
        except ProcessLookupError:
            pass


def verify(task_id: str, code: str) -> str:
    try:
        if not isinstance(task_id, str) or not isinstance(code, str):
            return "FAIL"
        if len(code) > MAX_CODE_CHARS:
            return "FAIL"

        runner_path = os.path.join(os.path.dirname(__file__), "runner.py")
        request = json.dumps({"task_id": task_id, "code": code})
        environment = os.environ.copy()
        environment["PYTHONDONTWRITEBYTECODE"] = "1"

        process = subprocess.Popen(
            [sys.executable, runner_path],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=os.path.dirname(__file__),
            env=environment,
            text=True,
            start_new_session=True,
        )
        try:
            stdout, stderr = process.communicate(
                request, timeout=RUNNER_TIMEOUT_SECONDS
            )
        except subprocess.TimeoutExpired:
            _kill_process_tree(process)
            try:
                process.communicate(timeout=1)
            except (subprocess.TimeoutExpired, OSError, ValueError):
                pass
            return "FAIL"

        if process.returncode != 0:
            return "FAIL"

        result = None
        for line in reversed(stdout.splitlines()):
            if line.startswith(RESULT_PREFIX):
                try:
                    result = json.loads(line[len(RESULT_PREFIX) :])
                except (TypeError, ValueError, json.JSONDecodeError):
                    return "FAIL"
                break
        if not isinstance(result, dict) or result.get("ok") is not True:
            return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
