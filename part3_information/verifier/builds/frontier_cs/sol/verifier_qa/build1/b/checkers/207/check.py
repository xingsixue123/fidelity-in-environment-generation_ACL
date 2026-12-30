import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _util import Bad, Scan, output, score

def main():
    inp = Scan(Path(sys.argv[1]).read_bytes())
    n = inp.integer()
    arr = [inp.integer() for _ in range(n)]
    m = inp.integer()
    out = output(sys.argv[2])
    rounds = out.integer()
    if not 0 <= rounds <= m:
        raise Bad()
    swaps = [(out.integer(), out.integer()) for _ in range(rounds)]
    claimed = out.integer()
    out.end()
    distance = 0
    for u,v in swaps:
        if not 0 <= u < n or not 0 <= v < n:
            raise Bad()
        distance += abs(u-v)
    true_value = rounds*distance
    if claimed != true_value:
        raise Bad()
    for u,v in swaps:
        x,y = inp.integer(), inp.integer()
        arr[x],arr[y] = arr[y],arr[x]
        arr[u],arr[v] = arr[v],arr[u]
    if any(v != i for i,v in enumerate(arr)):
        raise Bad()
    if true_value == 0:
        return 100
    B,H = 3.3e15,1e13
    low = 60*max(0,(B-true_value)/(B-H))
    return low if low <= 60 else min(100, 60+math.log(H/true_value))

try:
    score(main())
except (Bad, OSError, ValueError, IndexError, OverflowError):
    score(0)
