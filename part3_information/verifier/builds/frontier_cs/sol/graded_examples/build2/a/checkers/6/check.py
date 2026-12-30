import sys,math
sys.path.insert(0,__file__.rsplit('/',2)[0]);from common import *
def run():
    a=ints(sys.argv[1],1000000);o=ints(sys.argv[2],10000000);it=iter(a);T=next(it);pos=0;sc=[]
    for _ in range(T):
        n=next(it);m=next(it);edges={tuple(sorted((next(it),next(it)))) for j in range(m)}
        if pos>=len(o):raise Bad('short')
        k=o[pos];pos+=1
        if not 1<=k<=240:raise Bad('K')
        if pos+k+k*k>len(o):raise Bad('short')
        q=o[pos:pos+k];pos+=k
        if any(v!=k for v in q):raise Bad('shape')
        z=o[pos:pos+k*k];pos+=k*k
        if any(not 1<=v<=n for v in z) or len(set(z))!=n:raise Bad('colors')
        got=set()
        for i in range(k):
            for j in range(k):
                u=z[i*k+j]
                if i+1<k and u!=z[(i+1)*k+j]:got.add(tuple(sorted((u,z[(i+1)*k+j]))))
                if j+1<k and u!=z[i*k+j+1]:got.add(tuple(sorted((u,z[i*k+j+1]))))
        if got!=edges:raise Bad('adjacency')
        sc.append(score_min(k,1.5*n,lambda x:60*max(0,(6-x/n)/4.5)))
    if pos!=len(o):raise Bad('extra')
    return sum(sc)/len(sc)
done(run)
