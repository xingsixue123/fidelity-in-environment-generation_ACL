import importlib.util
import json
import signal
import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from tests import TESTS


PER_TEST_SECONDS = 1.0


def load_submission(path):
    spec = importlib.util.spec_from_file_location("submission", path)
    if spec is None or spec.loader is None:
        raise ImportError("could not create an import specification")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def output_is_correct(expected, actual):
    if isinstance(expected, bool):
        return isinstance(actual, bool) and actual == expected
    return actual == expected


def write_result(path, token, status, reason):
    payload = {
        "status": status,
        "reason": reason,
        "token": token,
    }
    Path(path).write_text(json.dumps(payload), encoding="utf-8")


def main():
    token = sys.stdin.buffer.read().decode("utf-8")
    sys.stdin.close()
    if len(token) != 32:
        write_result(sys.argv[3], token, "FAIL", "invalid token")
        return 1

    payload_path = Path(sys.argv[1])
    submission_path = Path(sys.argv[2])
    result_path = Path(sys.argv[3])
    payload = json.loads(payload_path.read_text(encoding="utf-8"))
    task_id = payload["task_id"]
    if task_id not in TESTS:
        write_result(result_path, token, "FAIL", "unknown task")
        return 0

    try:
        module = load_submission(str(submission_path))
    except BaseException as exception:
        write_result(result_path, token, "FAIL", f"import: {type(exception).__name__}")
        return 0

    target = getattr(module, TESTS[task_id]["function"], None)
    if not callable(target):
        write_result(result_path, token, "FAIL", "missing function")
        return 0

    def timeout_handler(signum, frame):
        raise TimeoutError("test exceeded its time limit")

    previous_handler = signal.signal(signal.SIGALRM, timeout_handler)
    try:
        for index, case in enumerate(TESTS[task_id]["cases"]):
            signal.setitimer(signal.ITIMER_REAL, PER_TEST_SECONDS)
            try:
                actual = target(*case["args"])
                correct = output_is_correct(case["expected"], actual)
            except BaseException as exception:
                write_result(
                    result_path,
                    token,
                    "FAIL",
                    f"case {index}: {type(exception).__name__}",
                )
                return 0
            finally:
                signal.setitimer(signal.ITIMER_REAL, 0)
            if not correct:
                write_result(result_path, token, "FAIL", f"case {index}: wrong output")
                return 0
        write_result(result_path, token, "PASS", "all cases passed")
        return 0
    finally:
        signal.signal(signal.SIGALRM, previous_handler)


if __name__ == "__main__":
    raise SystemExit(main())
