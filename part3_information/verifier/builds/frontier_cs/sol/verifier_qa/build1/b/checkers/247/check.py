import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _util import Bad, Scan, output, score

REF = [649,913,1074,1255,1228,1105,805,1024,1104,982,None,None,None,None,None,147,503,18,43,2944]

def main():
    inp = Scan(Path(sys.argv[1]).read_bytes())
    n = inp.integer()
    arr = [inp.integer() for _ in range(n)]
    target = [inp.integer() for _ in range(n)]
    R = REF[int(Path(sys.argv[1]).stem)-1]
    out = output(sys.argv[2])
    answer = out.token().lower()
    if answer == b'no':
        out.end()
        return 100 if R is None else 0
    if answer != b'yes' or R is None:
        raise Bad()
    m = out.integer()
    if m < 0:
        raise Bad()
    if m >= 2*R:
        return 0
    for _ in range(m):
        i,j = out.integer(),out.integer()
        if not 1 <= i < j <= n:
            raise Bad()
        ai,aj = arr[i-1],arr[j-1]
        arr[i-1],arr[j-1] = aj-1,ai+1
    out.end()
    if arr != target:
        raise Bad()
    if m == 0:
        return 100
    low = 60*max(0,(2*R-m)/R)
    return low if low <= 60 else min(100,60+math.log(R/m))

try:
    score(main())
except (Bad, OSError, ValueError, IndexError, OverflowError):
    score(0)
