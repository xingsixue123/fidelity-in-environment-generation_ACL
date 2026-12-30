import sys,math

def main():
    inp=list(map(int,open(sys.argv[1]).read().split()))
    n=inp[0]; a=inp[1:]
    data=open(sys.argv[2],'rb').read(100001)
    if len(data)>100000: return 0
    o=list(map(int,data.split()))
    if not o: return 0
    m=o[0]
    if not 0<=m<=4*n or len(o)!=1+2*m: return 0
    for i in range(m):
        x,y=o[1+2*i:3+2*i]
        if x<1 or y<1 or x+y>=n: return 0
        a=a[n-y:]+a[x:n-y]+a[:x]
    # For n=3, only the endpoint swap is possible. For n>=4 these
    # generators include adjacent transpositions and generate S_n.
    target=sorted([a[0],a[2]]) if n==3 else list(range(1,n+1))
    if n==3:
        if a!=[target[0],inp[2],target[1]]: return 0
    elif a!=target: return 0
    if m==0: return 100
    low=60*max(0,(4*n-m)/(2*n-1))
    return low if low<=60 else min(100,60+math.log((2*n+1)/m))

try: print('POINTS',main())
except Exception: print('POINTS 0')
