import sys,math

def main():
    inp=list(map(int,open(sys.argv[1]).read().split()))
    n=inp[0]; a=inp[1:]
    data=open(sys.argv[2],'rb').read(10000001)
    if len(data)>10000000: return 0
    out=list(map(int,data.split()))
    if len(out)<2: return 0
    x,m=out[:2]
    if not 1<=x<=n or not 0<=m<=230*n or len(out)!=2+3*m: return 0
    for i in range(m):
        l,r,d=out[2+3*i:5+3*i]
        if l<1 or r>n or r-l+1!=x or d not in (0,1): return 0
        l-=1
        if d==0: a[l:r]=a[l+1:r]+a[l:l+1]
        else: a[l:r]=a[r-1:r]+a[l:r-1]
    if a!=list(range(1,n+1)): return 0
    if m==0: return 100
    low=60*max(0,(230*n-m)/(207*n))
    return low if low<=60 else min(100,60+math.log(23*n/m))

try: print('POINTS',main())
except Exception: print('POINTS 0')
