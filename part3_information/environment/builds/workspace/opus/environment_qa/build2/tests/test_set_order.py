"""Checks env.set_order against a real CPython run with PYTHONHASHSEED=0 (needs a SipHash-1-3 interpreter, i.e. 3.11+).

Run:  python3.12 tests/test_set_order.py
"""

import json
import os
import random
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from env import set_order  # noqa: E402


def main():
    if sys.hash_info.algorithm != "siphash13":
        print(f"skipped: this interpreter hashes with {sys.hash_info.algorithm}, the reference is siphash13 (CPython 3.12)")
        return 0
    rnd = random.Random(1)
    alpha = "abcdefghijklmnopqrstuvwxyz.@-_0123456789ABC"
    cases = [["sarah.connor@gmail.com", "emma.johnson@bluesparrowtech.com"],
             ["john.mitchell@gmail.com", "martha.raynolds@gmail.com", "emma.johnson@bluesparrowtech.com"]]
    for n in range(1, 60):
        for _ in range(25):
            items = ["".join(rnd.choice(alpha) for _ in range(rnd.randint(0, 45))) + rnd.choice(["", "", "é", "ā", "😀"])
                     for _ in range(rnd.randint(1, n))]
            if rnd.random() < 0.3:
                items += rnd.sample(items, k=min(len(items), rnd.randint(1, 3)))
            cases.append(items)
    code = "import json,sys; print(json.dumps([list(set(c)) for c in json.load(sys.stdin)]))"
    ref = json.loads(subprocess.run([sys.executable, "-c", code], input=json.dumps(cases), capture_output=True, text=True,
                                    env={**os.environ, "PYTHONHASHSEED": "0"}, check=True).stdout)
    bad = sum(set_order(c) != r for c, r in zip(cases, ref))
    print(f"{len(cases)} set-order cases, {bad} mismatches")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
