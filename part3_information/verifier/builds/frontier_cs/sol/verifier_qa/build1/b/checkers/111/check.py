import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _util import Bad, Scan, output, score

REF = [2048,2048,2048,2048,2404,2048,2048,2048,2048,2294]

def main():
    n = Scan(Path(sys.argv[1]).read_bytes()).integer()
    case = int(Path(sys.argv[1]).stem)
    R = REF[case-1]
    out = output(sys.argv[2])
    m = out.integer()
    if not 0 <= m <= n or m*(m-1)//2 >= 1 << n.bit_length():
        raise Bad()
    vals = []
    seen = set()
    for _ in range(m):
        x = out.integer()
        if not 1 <= x <= n or x in seen:
            raise Bad()
        seen.add(x)
        vals.append(x)
    out.end()
    pair_xors = bytearray(1 << n.bit_length())
    for i, x in enumerate(vals):
        for y in vals[:i]:
            z = x ^ y
            if pair_xors[z]:
                raise Bad()
            pair_xors[z] = 1
    low = 60*m/R
    return low if low <= 60 else min(100, 60+math.log(m/R))

try:
    score(main())
except (Bad, OSError, ValueError, IndexError, OverflowError):
    score(0)
