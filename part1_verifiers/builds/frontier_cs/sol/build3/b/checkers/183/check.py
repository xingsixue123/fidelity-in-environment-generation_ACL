import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import Invalid, tokens, integer, answer


def check(inp, out, ref):
    data = list(map(int, Path(inp).read_bytes().split()))
    n,m = data[:2]
    t = tokens(out)
    if len(t) != n: raise Invalid()
    chosen = bytearray(n+1)
    for i,s in enumerate(t,1):
        if s not in (b'0',b'1'): raise Invalid()
        chosen[i] = s == b'1'
    for i in range(2,len(data),2):
        if chosen[data[i]] and chosen[data[i+1]]: raise Invalid()
    R = integer(tokens(ref,100)[0])
    if R <= 0: raise Invalid()
    k = sum(chosen)
    return 60*k/R if k <= R else min(100,60+math.log(k/R))


if __name__ == '__main__': answer(check)
