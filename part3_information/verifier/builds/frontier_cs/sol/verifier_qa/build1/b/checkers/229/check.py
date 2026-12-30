import bisect
import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _util import Bad, Scan, output, score

def main():
    inp = Scan(Path(sys.argv[1]).read_bytes())
    n,x = inp.integer(), inp.integer()
    arr = [inp.integer() for _ in range(n)]
    out = output(sys.argv[2])
    claimed = out.integer()
    if not 1 <= claimed <= n:
        raise Bad()
    diff = [0]*(n+1)
    for _ in range(10):
        l,r,d = out.integer(),out.integer(),out.integer()
        if not 1 <= l <= r <= n or not -x <= d <= x:
            raise Bad()
        diff[l-1] += d
        diff[r] -= d
    out.end()
    tails = []
    delta = 0
    for i, val in enumerate(arr):
        delta += diff[i]
        val += delta
        j = bisect.bisect_left(tails,val)
        if j == len(tails):
            tails.append(val)
        else:
            tails[j] = val
    length = len(tails)
    if claimed != length:
        raise Bad()
    low = 100*length/n
    return low if low <= 60 else min(100, 60+math.log(length/(0.6*n)))

try:
    score(main())
except (Bad, OSError, ValueError, IndexError, OverflowError):
    score(0)
