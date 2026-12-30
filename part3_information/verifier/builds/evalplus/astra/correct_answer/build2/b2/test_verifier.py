"""Run with python3 test_verifier.py; optional --reference-dir PATH.

These tests intentionally execute submissions only through verify().
"""

import argparse
import concurrent.futures
import itertools
import time
from pathlib import Path

import verifier


CORRECT = {
    "P015": "def string_sequence(n): return ' '.join(str(i) for i in range(n+1))",
    "P019": "def sort_numbers(numbers):\n w='zero one two three four five six seven eight nine'.split()\n return ' '.join(sorted(numbers.split(), key=w.index))",
    "P028": "def concatenate(strings): return ''.join(strings)",
    "P035": "def max_element(l): return max(l)",
    "P043": "def pairs_sum_to_zero(l): return any(x+y == 0 for i,x in enumerate(l) for y in l[i+1:])",
    "P047": "import statistics\ndef median(l): return statistics.median(l)",
    "P053": "def add(x,y): return x+y",
    "P055": "def fib(n):\n a,b=0,1\n for _ in range(n): a,b=b,a+b\n return a",
    "P064": "def vowels_count(s): return sum(c in 'aeiou' for c in s.lower()) + s.lower().endswith('y')",
    "P075": "def is_multiply_prime(a):\n if a < 2: return False\n count=0\n for p in range(2,100):\n  while a%p == 0: a//=p; count+=1\n return count == 3",
    "P077": "def iscube(a):\n a=abs(a)\n low,high=0,a+1\n while low<high:\n  mid=(low+high)//2\n  if mid**3<a: low=mid+1\n  else: high=mid\n return low**3 == a",
    "P095": "def check_dict_case(d): return bool(d) and (all(isinstance(k,str) and k.islower() for k in d) or all(isinstance(k,str) and k.isupper() for k in d))",
    "P107": "def even_odd_palindrome(n):\n a=[i for i in range(1,n+1) if str(i)==str(i)[::-1]]\n return (sum(i%2==0 for i in a),sum(i%2==1 for i in a))",
    "P111": "from collections import Counter\ndef histogram(test):\n c=Counter(test.split()); m=max(c.values(),default=0)\n return {k:v for k,v in c.items() if v==m}",
    "P116": "def sort_array(arr): return sorted(arr, key=lambda v:(bin(v).count('1'),v))",
    "P121": "def solution(lst): return sum(v for v in lst[::2] if v%2)",
    "P125": "def split_words(txt):\n if any(c.isspace() for c in txt): return txt.split()\n if ',' in txt: return txt.split(',')\n return sum(c in 'bdfhjlnprtvxz' for c in txt)",
    "P131": "import math\ndef digits(n):\n a=[int(c) for c in str(n) if int(c)%2]\n return math.prod(a) if a else 0",
    "P132": "def is_nested(string):\n p=0\n for c in string:\n  if c=='[[]]'[p]: p+=1\n  if p==4: return True\n return False",
    "P160": "def do_algebra(operator,operand): return eval(str(operand[0])+''.join(op+str(n) for op,n in zip(operator,operand[1:])))",
}

WRONG = {
    "P015": ["def string_sequence(n): return ' '.join(map(str,range(n)))",
             "def string_sequence(n): return ' '.join(map(str,range(n+1)))+' '"],
    "P019": ["def sort_numbers(numbers): return ' '.join(sorted(numbers.split()))",
             CORRECT["P019"].replace("numbers.split()", "set(numbers.split())")],
    "P028": ["def concatenate(strings): return ' '.join(strings)",
             "def concatenate(strings): return ''.join(reversed(strings))"],
    "P035": ["def max_element(l): return min(l)",
             "def max_element(l): return max([0]+l)"],
    "P043": ["def pairs_sum_to_zero(l): return any(-v in l for v in l)",
             "def pairs_sum_to_zero(l): return any(-v in l for v in l if v != 0)"],
    "P047": ["def median(l): return sorted(l)[len(l)//2]",
             "def median(l): return sum(l)/len(l)"],
    "P053": ["def add(x,y): return x-y", "def add(x,y): return float(x)+float(y)"],
    "P055": ["def fib(n): return n", CORRECT["P055"].replace("range(n)", "range(n+1)")],
    "P064": ["def vowels_count(s): return sum(c in 'aeiouy' for c in s.lower())",
             "def vowels_count(s): return sum(c in 'aeiou' for c in s)+s.endswith('y')"],
    "P075": ["def is_multiply_prime(a): return a%2==0 and a%3==0 and a%5==0",
             CORRECT["P075"].replace("count == 3", "count >= 3")],
    "P077": ["def iscube(a): return a >= 0 and round(a**(1/3))**3==a",
             "def iscube(a): return abs(round(abs(a)**(1/3))**3-abs(a)) <= 1"],
    "P095": ["def check_dict_case(d): return all(isinstance(k,str) and k.islower() for k in d)",
             "def check_dict_case(d): return bool(d) and all(isinstance(k,str) and (k.islower() or k.isupper()) for k in d)"],
    "P107": [CORRECT["P107"].replace("range(1,n+1)", "range(1,n)"),
             CORRECT["P107"].replace("return (", "return [").replace("i in a))", "i in a)]")],
    "P111": ["from collections import Counter\ndef histogram(test): return dict(Counter(test.split()))",
             "from collections import Counter\ndef histogram(test): return dict(Counter(test.split()).most_common(1))"],
    "P116": ["def sort_array(arr): return sorted(arr)",
             "def sort_array(arr): return sorted(arr,key=lambda n:bin(n).count('1'))"],
    "P121": ["def solution(lst): return sum(v for v in lst[1::2] if v%2)",
             "def solution(lst): return sum(v for v in lst if v%2)"],
    "P125": [CORRECT["P125"].replace("any(c.isspace() for c in txt)", "' ' in txt"),
             CORRECT["P125"].replace("bdfhjlnprtvxz", "acegikmoqsuwy")],
    "P131": ["import math\ndef digits(n): return math.prod(int(c) for c in str(n) if int(c)%2)",
             "def digits(n): return sum(int(c) for c in str(n) if int(c)%2)"],
    "P132": ["def is_nested(string): return '[[' in string",
             "def is_nested(string): return '[[]]' in string"],
    "P160": ["def do_algebra(operator,operand):\n r=operand[0]\n for op,v in zip(operator,operand[1:]): r=eval(str(r)+op+str(v))\n return r",
             CORRECT["P160"].replace("op+str(n)", "op.replace('//','/')+str(n)")],
}


def check(task, code, wanted):
    start = time.monotonic()
    actual = verifier.verify(task, code)
    elapsed = time.monotonic() - start
    assert actual == wanted, (task, wanted, actual, code)
    assert elapsed < 15, (task, elapsed)
    return elapsed


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference-dir", type=Path)
    args = parser.parse_args()
    total = 0
    for task, code in CORRECT.items():
        check(task, code, "PASS")
        total += 1
    if args.reference_dir:
        for task in CORRECT:
            check(task, (args.reference_dir / (task + ".py")).read_text(), "PASS")
            total += 1
    for task, codes in WRONG.items():
        for code in codes:
            check(task, code, "FAIL")
            total += 1

    # Independently cross-check trusted generated expressions and bracket cases.
    for (ops, vals), expected in verifier._cases("P160"):
        expression = str(vals[0]) + "".join(op + str(n) for op, n in zip(ops, vals[1:]))
        assert eval(expression, {"__builtins__": {}}) == expected
    for n in range(9):
        for chars in itertools.product("[]", repeat=n):
            s = "".join(chars)
            literal = any("".join(s[i] for i in indices) == "[[]]"
                          for indices in itertools.combinations(range(n), 4))
            assert verifier._nested_subsequence(s) == literal

    failure_codes = ["", "def add(: pass", "def other(x,y): return x+y", "add=3",
                     "raise RuntimeError('boom')", "raise SystemExit(0)",
                     "def add(x,y): raise KeyboardInterrupt()", "def add(x): return x",
                     "def add(x,y): return None", "def add(x,y): return float('nan')",
                     "import os\nprint('PASS')\nos._exit(0)",
                     "def add(x,y): return [0]*10**9",
                     "class Liar:\n def __eq__(self,other): return True\ndef add(x,y): return Liar()"]
    for code in failure_codes:
        check("P053", code, "FAIL")
        total += 1
    check("P053", "print('x'*10000000)\n" + CORRECT["P053"], "PASS")
    check("P053", "import os\nos.write(1,b'noise'); os.write(2,b'noise')\n" + CORRECT["P053"], "PASS")
    check("P047", "def median(l):\n l.sort()\n m=len(l)//2\n return l[m] if len(l)%2 else (l[m-1]+l[m])/2", "PASS")
    check("P053", CORRECT["P053"] + "\nif __name__ == '__main__': raise RuntimeError('script only')", "PASS")
    check("P053", "from __future__ import annotations\nfrom dataclasses import dataclass\nfrom typing import ClassVar\n@dataclass\nclass Pair:\n marker: ClassVar[int] = 0\n x: int\n y: int\ndef add(x,y):\n p=Pair(x,y)\n return p.x+p.y", "PASS")
    total += 5

    for task, code in [("bad", ""), (None, ""), ([], ""), ("P053", None), ("P053", "#" * (1024*1024+1))]:
        assert verifier.verify(task, code) == "FAIL"
        total += 1
    print(f"{total} functional and failure checks passed; checking timeouts...", flush=True)
    hanging = ["while True: pass", "def add(x,y):\n while True: pass",
               "import time\ndef add(x,y): time.sleep(100)",
               "while True: print('x'*10000)"]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        times = list(pool.map(lambda code: check("P053", code, "FAIL"), hanging))
    total += len(hanging)
    print(f"{total} checks passed; slowest timeout {max(times):.2f}s", flush=True)


if __name__ == "__main__":
    main()
