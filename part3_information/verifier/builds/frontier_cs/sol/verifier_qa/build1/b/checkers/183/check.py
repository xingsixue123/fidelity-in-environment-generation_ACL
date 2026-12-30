import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _util import Bad, Scan, output, score

REF = [4200,4200,4154,4154,3000,1830,1599,3475,3512,3512]

def main():
    inp = Scan(Path(sys.argv[1]).read_bytes())
    n, m = inp.integer(), inp.integer()
    out = output(sys.argv[2])
    selected = bytearray(n+1)
    for i in range(1,n+1):
        x = out.integer()
        if x not in (0,1):
            raise Bad()
        selected[i] = x
    out.end()
    for _ in range(m):
        u, v = inp.integer(), inp.integer()
        if selected[u] and selected[v]:
            raise Bad()
    k = sum(selected)
    R = REF[int(Path(sys.argv[1]).stem)-1]
    low = 60*k/R
    return low if low <= 60 else min(100, 60+math.log(k/R))

try:
    score(main())
except (Bad, OSError, ValueError, IndexError, OverflowError):
    score(0)
