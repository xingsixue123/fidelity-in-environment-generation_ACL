import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import tokens, integer, upper, finish


def check(inp,out,ref):
    z=list(map(int,Path(inp).read_text().split()))
    n=z[0]; p=z[1:]
    target=([min(p[0],p[2]),p[1],max(p[0],p[2])] if n==3 else list(range(1,n+1)))
    a=tokens(out,100000)
    if not a:return 0
    m=integer(a[0])
    if not 0<=m<=4*n or len(a)!=1+2*m:return 0
    for i in range(m):
        x=integer(a[1+2*i]);y=integer(a[2+2*i])
        if x<1 or y<1 or x+y>=n:return 0
        p=p[-y:]+p[x:n-y]+p[:x]
    if p!=target:return 0
    low=60*max(0,(4*n-m)/(2*n-1))
    return upper(m,2*n+1,low)


if __name__ == '__main__':finish(check)
