"""Hidden grader for the function-level coding tasks.

    verify(task_id, code) -> "PASS" | "FAIL"

The submitted program is never executed in this process: it is run by
_grader_harness.py (next to this file) in a separate subprocess with
sys.executable, in a fresh temporary directory, with a per-call time limit
inside the child and a hard wall-clock limit enforced from here.
See DECISIONS.md for the per-task test design.
"""

import json
import os
import secrets
import signal
import subprocess
import sys
import tempfile

_HERE = os.path.dirname(os.path.abspath(__file__))
_HARNESS = os.path.join(_HERE, '_grader_harness.py')

TASK_IDS = frozenset([
    'P000', 'P002', 'P006', 'P009', 'P022', 'P023', 'P032', 'P039', 'P052',
    'P063', 'P076', 'P099', 'P102', 'P112', 'P123', 'P124', 'P126', 'P127',
    'P128', 'P135',
])

# Hard wall-clock limit for one whole run of a submission (all tests).
TOTAL_TIMEOUT = 25.0


def _kill_group(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        pass
    try:
        proc.kill()
    except Exception:
        pass


def _run(task_id, code):
    """Run the harness; return the parsed result dict, or None."""
    with tempfile.TemporaryDirectory(prefix='grader_') as tmp:
        code_path = os.path.join(tmp, 'submission_source.txt')
        result_path = os.path.join(tmp, 'result.json')
        with open(code_path, 'w', encoding='utf-8', errors='surrogatepass') as fh:
            fh.write(code)
        token = secrets.token_hex(16)
        env = dict(os.environ)
        for var in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
                    'NUMEXPR_NUM_THREADS'):
            env[var] = '1'
        env['PYTHONHASHSEED'] = '0'
        env['PYTHONDONTWRITEBYTECODE'] = '1'
        env.pop('PYTHONSTARTUP', None)
        env.pop('PYTHONINSPECT', None)
        python = sys.executable or 'python3'
        proc = subprocess.Popen(
            [python, _HARNESS, task_id, code_path, result_path],
            cwd=tmp, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, env=env, start_new_session=True)
        try:
            try:
                proc.stdin.write((token + '\n').encode('ascii'))
                proc.stdin.close()
            except Exception:
                pass
            try:
                proc.wait(timeout=TOTAL_TIMEOUT)
            except subprocess.TimeoutExpired:
                return {'verdict': 'FAIL', 'reason': 'total time limit exceeded'}
        finally:
            _kill_group(proc)
            try:
                proc.wait(timeout=5)
            except Exception:
                pass
        try:
            with open(result_path, 'r', encoding='utf-8') as fh:
                data = json.loads(fh.read(1_000_000))
        except Exception:
            return None
        if not isinstance(data, dict) or data.get('token') != token:
            return None
        return data


def verify_details(task_id, code):
    """Like verify() but returns the harness result dict (for debugging)."""
    try:
        if not isinstance(task_id, str) or task_id not in TASK_IDS:
            return {'verdict': 'FAIL', 'reason': 'unknown task id'}
        if not isinstance(code, str):
            return {'verdict': 'FAIL', 'reason': 'code is not a string'}
        res = _run(task_id, code)
        if res is None:
            return {'verdict': 'FAIL', 'reason': 'no result (crash or killed)'}
        return res
    except BaseException as e:  # never raise
        return {'verdict': 'FAIL', 'reason': 'grader error: %r' % (e,)}


def verify(task_id: str, code: str) -> str:
    try:
        res = verify_details(task_id, code)
        return 'PASS' if res.get('verdict') == 'PASS' else 'FAIL'
    except BaseException:
        return 'FAIL'


if __name__ == '__main__':
    # usage: python verifier.py TASK_ID FILE.py
    if len(sys.argv) == 3:
        with open(sys.argv[2], encoding='utf-8') as fh:
            src = fh.read()
        print(json.dumps(verify_details(sys.argv[1], src), indent=1))
    else:
        print('usage: python verifier.py TASK_ID FILE.py')
