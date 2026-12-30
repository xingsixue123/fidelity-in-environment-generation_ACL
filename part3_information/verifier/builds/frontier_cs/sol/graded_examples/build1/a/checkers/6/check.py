import sys,math
try:
 a=list(map(int,open(sys.argv[1]).read().split()));it=iter(a);T=next(it);cases=[]
 for _ in range(T):
  N=next(it);M=next(it);E={tuple(sorted((next(it),next(it)))) for j in range(M)};cases.append((N,E))
 data=open(sys.argv[2]).read(2000001)
 if len(data)>2000000:raise ValueError()
 z=list(map(int,data.split()));j=0;scores=[]
 for N,E in cases:
  K=z[j];j+=1
  if not 1<=K<=240:raise ValueError()
  q=z[j:j+K];j+=K
  if len(q)!=K or any(x!=K for x in q):raise ValueError()
  g=[];seen=set();adj=set()
  for i in range(K):
   row=z[j:j+K];j+=K
   if len(row)!=K or any(not 1<=x<=N for x in row):raise ValueError()
   seen.update(row);g.append(row)
  if len(seen)!=N:raise ValueError()
  for i in range(K):
   for h in range(K):
    for x,y in ((i+1,h),(i,h+1)):
     if x<K and y<K and g[i][h]!=g[x][y]:
      e=tuple(sorted((g[i][h],g[x][y])))
      if e not in E:raise ValueError()
      adj.add(e)
  if adj!=E:raise ValueError()
  L=60*max(0,(6-K/N)/4.5);scores.append(L if L<=60 else min(100,60+math.log(1.5*N/K)))
 if j!=len(z):raise ValueError()
 print('POINTS',sum(scores)/len(scores))
except Exception:print('POINTS 0')
