import json
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path


HERE = Path(__file__).resolve().parent
WORKER_PATH = HERE / "worker.py"

TASK_IDS = {
    "P015", "P019", "P028", "P035", "P043",
    "P047", "P053", "P055", "P064", "P075",
    "P077", "P095", "P107", "P111", "P116",
    "P121", "P125", "P131", "P132", "P160",
}

TOTAL_SECONDS = 20.0


def _terminate(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except Exception:
        try:
            process.kill()
        except Exception:
            pass
    try:
        process.wait(timeout=1)
    except Exception:
        pass


def verify(task_id, code):
    try:
        if not isinstance(task_id, str) or task_id not in TASK_IDS:
            return "FAIL"
        if not isinstance(code, str):
            return "FAIL"

        with tempfile.TemporaryDirectory(prefix="function_grader_") as temporary_directory:
            directory = Path(temporary_directory)
            payload_path = directory / "payload.json"
            submission_path = directory / "submission.py"
            result_path = directory / "result.json"

            payload_path.write_text(
                json.dumps({"task_id": task_id}), encoding="utf-8"
            )
            submission_path.write_text(code, encoding="utf-8")

            token = os.urandom(16).hex()
            read_fd, write_fd = os.pipe()
            try:
                os.write(write_fd, token.encode("ascii"))
            finally:
                os.close(write_fd)

            process = None
            try:
                process = subprocess.Popen(
                    [
                        sys.executable,
                        "-I",
                        str(WORKER_PATH),
                        str(payload_path),
                        str(submission_path),
                        str(result_path),
                    ],
                    stdin=read_fd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    cwd=str(directory),
                    start_new_session=True,
                    close_fds=True,
                )
            finally:
                os.close(read_fd)

            try:
                process.communicate(timeout=TOTAL_SECONDS)
            except subprocess.TimeoutExpired:
                _terminate(process)
                return "FAIL"

            _terminate(process)
            if process.returncode != 0 or not result_path.is_file():
                return "FAIL"

            try:
                result = json.loads(result_path.read_text(encoding="utf-8"))
            except Exception:
                return "FAIL"

            if result.get("token") != token:
                return "FAIL"
            return "PASS" if result.get("status") == "PASS" else "FAIL"
    except Exception:
        return "FAIL"
