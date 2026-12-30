import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _util import Bad, Scan, output, score

def main():
    inp = Scan(Path(sys.argv[1]).read_bytes())
    n, m = inp.integer(), inp.integer()
    out = output(sys.argv[2])
    k = out.integer()
    if not 0 <= k <= n*m:
        raise Bad()
    rows = [0] * min(n, m)
    seen = set()
    for _ in range(k):
        r, c = out.integer(), out.integer()
        if not 1 <= r <= n or not 1 <= c <= m or (r,c) in seen:
            raise Bad()
        seen.add((r,c))
        if n <= m:
            rows[r-1] |= 1 << (c-1)
        else:
            rows[c-1] |= 1 << (r-1)
    out.end()
    for i, a in enumerate(rows):
        for b in rows[:i]:
            if ((a & b).bit_count() > 1):
                raise Bad()
    U = math.floor(min(n*math.sqrt(m)+m, m*math.sqrt(n)+n, n*m))
    low = 100*min(1.0, max(0.0, k/(1.5*U)))
    return low if low <= 60 else min(100, 60+math.log(k/(0.9*U)))

try:
    score(main())
except (Bad, OSError, ValueError, IndexError, OverflowError):
    score(0)
