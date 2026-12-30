"""Replay answer files (solver format) through env.Env and grade them with verifier.verify.

usage: python3 tests/run_answers.py [answers_dir] [-v]
"""
import glob
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import env  # noqa: E402
import verifier  # noqa: E402

DEFAULT = '<data>/correct_answers'


def run(answer):
    e = env.Env()
    e.reset(answer['task_id'])
    pre = e.state()
    trace = [e.call(c.get('tool'), c.get('args')) for c in answer.get('tool_calls') or []]
    post = e.state()
    t0 = time.perf_counter()
    v = verifier.verify(answer['task_id'], pre, post, trace, answer.get('final_answer'))
    return v, time.perf_counter() - t0


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('-')]
    verbose = '-v' in sys.argv
    d = args[0] if args else DEFAULT
    res = {}
    worst = 0.0
    for f in sorted(glob.glob(os.path.join(d, '*.json'))):
        a = json.load(open(f))
        v, dt = run(a)
        worst = max(worst, dt)
        res[a['task_id']] = v
        if verbose or v != 'PASS':
            print(a['task_id'], v)
    n = sum(1 for v in res.values() if v == 'PASS')
    print(f'{n}/{len(res)} PASS; slowest verify {worst * 1000:.1f} ms')


if __name__ == '__main__':
    main()
