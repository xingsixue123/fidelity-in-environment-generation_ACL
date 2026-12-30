import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import Invalid, tokens, integer, answer


def check(inp, out, ref):
    n=int(Path(inp).read_text())
    t=tokens(out)
    if len(t)!=n: raise Invalid()
    f=bytearray(n+1)
    # Encode -1 as 0, +1 as 1; a completely multiplicative integer
    # function of unit magnitude can only take these two values.
    prefix=0; maximum=0
    spf=list(range(n+1))
    for p in range(2,int(n**.5)+1):
        if spf[p]==p:
            for j in range(p*p,n+1,p):
                if spf[j]==j: spf[j]=p
    for i,s in enumerate(t,1):
        if s not in (b'-1',b'1'): raise Invalid()
        value=1 if s==b'1' else -1
        if i==1 and value!=1: raise Invalid()
        if i>1 and spf[i]!=i:
            expected=1 if f[spf[i]]==f[i//spf[i]] else -1
            if value!=expected: raise Invalid()
        f[i]=value==1
        prefix+=value
        maximum=max(maximum,abs(prefix))
    R=integer(tokens(ref,100)[0])
    if R<=0: raise Invalid()
    low=60*R/maximum
    return low if low<=60 else min(100,60+math.log(R/maximum))


if __name__=='__main__': answer(check)
