import bisect
import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import Invalid, tokens, integer, answer


def check(inp, out, ref):
    a = list(map(int,Path(inp).read_bytes().split()))
    n,x = a[:2]
    t = tokens(out)
    if len(t) != 31: raise Invalid()
    reported = integer(t[0])
    if not 1 <= reported <= n: raise Invalid()
    diff = [0]*(n+2)
    for j in range(10):
        l,r,d = map(integer,t[1+3*j:4+3*j])
        if not (1 <= l <= r <= n and -x <= d <= x): raise Invalid()
        diff[l] += d; diff[r+1] -= d
    tails=[]; delta=0
    for i,v in enumerate(a[2:],1):
        delta += diff[i]
        y = v+delta
        j = bisect.bisect_left(tails,y)
        if j == len(tails): tails.append(y)
        else: tails[j] = y
    length=len(tails)
    if reported != length: raise Invalid()
    low=100*length/n
    return low if low <= 60 else min(100,60+math.log(length/(.6*n)))


if __name__ == '__main__': answer(check)
