"""Regression checks using only the supplied material and local test programs."""
import concurrent.futures
from pathlib import Path
import re
import time

from verifier import verify, _FUNCTIONS, _cases, _oracle, _check, _encode, _decode

MATERIAL = Path('<data>/spec')


def example_jobs():
    jobs = []
    for path in sorted((MATERIAL / 'examples').glob('*.md')):
        entries = re.findall(r'## Submission (\d+): (PASS|FAIL)\s+```python\n(.*?)\n```', path.read_text(), re.S)
        assert len(entries) == 3, path
        for number, verdict, code in entries:
            jobs.append((f'{path.stem}/example-{number}', path.stem, code, verdict))
    return jobs


CORRECT = {
    'P000': 'def has_close_elements(numbers, threshold):\n a=sorted(numbers)\n return any(y-x<threshold for x,y in zip(a,a[1:]))',
    'P002': 'def truncate_number(number):\n return number%1',
    'P006': '''def parse_nested_parens(paren_string):
 out=[]
 for g in paren_string.split():
  d=m=0
  for c in g:
   d += 1 if c=='(' else -1
   m=max(m,d)
  out.append(m)
 return out''',
    'P009': 'import itertools\ndef rolling_max(numbers):\n return list(itertools.accumulate(numbers,max))',
    'P022': 'def filter_integers(values):\n return [v for v in values if type(v) is int]',
    'P023': 'def strlen(string):\n return len(string)',
    # Normalize in place: same roots, bounded residual, compatible with P032.
    'P032': '''import math
def find_zero(xs):
 scale=max(abs(c) for c in xs)
 xs[:]=[c/scale for c in xs]
 def f(x):
  return math.fsum(c*x**i for i,c in enumerate(xs))
 lo,hi=-1.,1.
 while f(lo)*f(hi)>0:
  lo*=2
  hi*=2
 for _ in range(200):
  mid=(lo+hi)/2
  if f(mid)==0: return mid
  if f(lo)*f(mid)>0: lo=mid
  else: hi=mid
 return (lo+hi)/2''',
    'P039': '''def prime_fib(n):
 def prime(v):
  if v<2:return False
  for p in [2,3,5,7,11,13,17,19,23,29,31,37]:
   if v%p==0:return v==p
  d,s=v-1,0
  while d%2==0:d//=2;s+=1
  for a in [2,325,9375,28178,450775,9780504,1795265022]:
   if a%v==0:continue
   x=pow(a,d,v)
   if x in [1,v-1]:continue
   for _ in range(s-1):
    x=x*x%v
    if x==v-1:break
   else:return False
  return True
 a,b=0,1
 while n:
  a,b=b,a+b
  if prime(a):n-=1
 return a''',
    'P052': 'def below_threshold(l,t):\n return all(x<t for x in l)',
    'P063': '''def fibfib(n):
 a,b,c=0,0,1
 for _ in range(n):a,b,c=b,c,a+b+c
 return a''',
    'P076': '''def is_simple_power(x,n):
 if x==1:return True
 if n==0:return x==0
 if n==1:return False
 if n==-1:return x==-1
 y=1
 while abs(y)<abs(x):y*=n
 return y==x''',
    'P099': '''import math
def closest_integer(value):
 x=float(value)
 lo,hi=math.floor(x),math.ceil(x)
 if x-lo < hi-x:return lo
 if x-lo > hi-x:return hi
 return lo if x<0 else hi''',
    'P102': 'def choose_num(x,y):\n return max((v for v in range(x,y+1) if v%2==0),default=-1)',
    'P112': 'def reverse_delete(s,c):\n out="".join(filter(lambda v:v not in c,s))\n return (out,out==out[::-1])',
    'P123': '''def get_odd_collatz(n):
 out=[1]
 while n!=1:
  if n%2:out.append(n);n=3*n+1
  else:n//=2
 return sorted(out)''',
    'P124': '''import re
def valid_date(date):
 if not re.fullmatch(r"[0-9]{2}-[0-9]{2}-[0-9]{4}",date):return False
 m,d,y=map(int,date.split('-'))
 if not 1<=m<=12:return False
 return 1<=d<=[31,29,31,30,31,30,31,31,30,31,30,31][m-1]''',
    'P126': 'from collections import Counter\ndef is_sorted(lst):\n return lst==sorted(lst) and all(n<=2 for n in Counter(lst).values())',
    'P127': '''import math
def intersection(interval1,interval2):
 n=min(interval1[1],interval2[1])-max(interval1[0],interval2[0])
 return 'YES' if n>1 and all(n%d for d in range(2,math.isqrt(n)+1)) else 'NO' ''',
    'P128': '''def prod_signs(arr):
 if not arr:return None
 s=1
 for n in arr:s*= (n>0)-(n<0)
 return s*sum(map(abs,arr))''',
    'P135': 'def can_arrange(arr):\n return next((i for i in range(len(arr)-1,0,-1) if arr[i]<arr[i-1]),-1)',
}


def extra_jobs():
    jobs = [(f'{tid}/independent-correct', tid, source, 'PASS') for tid, source in CORRECT.items()]
    for tid, name in _FUNCTIONS.items():
        jobs.append((f'{tid}/constant-wrong', tid, f'def {name}(*args): return None', 'FAIL'))
    for name, source, verdict in [
        ('syntax-error', 'def strlen(:', 'FAIL'),
        ('missing-function', 'def other(s): return len(s)', 'FAIL'),
        ('exception', 'def strlen(s): raise RuntimeError()', 'FAIL'),
        ('load-exception', 'raise SystemExit(0)', 'FAIL'),
        ('hang-on-load', 'while True: pass', 'FAIL'),
        ('hang-on-call', 'def strlen(s):\n while True: pass', 'FAIL'),
        ('print-forgery', 'print("PASS")', 'FAIL'),
        ('early-exit', 'import os\nos._exit(0)', 'FAIL'),
        ('valid-printing', 'print("FAIL")\ndef strlen(s):\n print(s)\n return len(s)', 'PASS'),
        ('annotation-error', 'def strlen(s: List[str]): return len(s)', 'FAIL'),
        ('future-annotation', 'from __future__ import annotations\ndef strlen(s: List[str]):return len(s)', 'PASS'),
        ('invalid-object', 'def strlen(s):return object()', 'FAIL'),
        ('output-flood', 'import os\ndef strlen(s):\n os.write(1,b"a"*100000)\n return len(s)', 'PASS'),
        ('alarm-resistant-loop', 'import signal\nsignal.signal(signal.SIGALRM,signal.SIG_IGN)\nwhile True: pass', 'FAIL'),
        ('memory-exhaustion', 'def strlen(s):return len(bytearray(2**31))', 'FAIL'),
    ]:
        jobs.append((f'runner/{name}', 'P023', source, verdict))
    return jobs


def run_job(job):
    name, task, source, expected = job
    started = time.monotonic()
    actual = verify(task, source)
    elapsed = time.monotonic() - started
    return name, expected, actual, elapsed


def main():
    jobs = example_jobs() + extra_jobs()
    failures = []
    start = time.monotonic()
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for name, expected, actual, elapsed in pool.map(run_job, jobs):
            if expected != actual or elapsed > 30:
                failures.append((name, expected, actual, elapsed))
                print('MISMATCH', failures[-1], flush=True)
    for args in [('', ''), ('P999', ''), ('P023', None), (None, ''), ([], '')]:
        assert verify(*args) == 'FAIL'
    # Input transport must retain tuple/list distinctions and all test types.
    for task in _FUNCTIONS:
        for args in _cases(task):
            copied = _decode(_encode(args))
            expected = _oracle(task, args)
            if task != 'P032':
                assert _check(task, _oracle(task, copied), expected), (task, args)
    print(f'{len(jobs)-len(failures)}/{len(jobs)} submission checks matched in {time.monotonic()-start:.2f}s', flush=True)
    print('Case counts:', {tid:len(_cases(tid)) for tid in _FUNCTIONS}, flush=True)
    assert not failures, failures


if __name__ == '__main__':
    main()
