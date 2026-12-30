import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import tokens, integer, upper, finish


def check(inp,out,ref):
    z=list(map(int,Path(inp).read_text().split()))
    n=z[0]; p=z[1:]
    a=tokens(out,10000000)
    if len(a)<2:return 0
    x=integer(a[0]);m=integer(a[1])
    if not 1<=x<=n or not 0<=m<=230*n or len(a)!=2+3*m:return 0
    for i in range(m):
        l=integer(a[2+3*i]);r=integer(a[3+3*i]);d=integer(a[4+3*i])
        if l<1 or r>n or r-l+1!=x or d not in (0,1):return 0
        seg=p[l-1:r]
        p[l-1:r]=seg[1:]+seg[:1] if d==0 else seg[-1:]+seg[:-1]
    if p!=list(range(1,n+1)):return 0
    return upper(m,23*n,60*max(0,(230*n-m)/(207*n)))


if __name__ == '__main__':finish(check)
