import sys,math,collections
try:
 a=list(map(int,open(sys.argv[1]).read().split()));n=a[0];v=a[1:];initial=tuple(v);data=open(sys.argv[2]).read(200001)
 if len(data)>200000:raise ValueError()
 t=data.split();m=int(t[0]);
 if not 0<=m<=4*n or len(t)!=1+2*m:raise ValueError()
 for i in range(m):
  x=int(t[1+2*i]);y=int(t[2+2*i])
  if x<=0 or y<=0 or x+y>=n:raise ValueError()
  v=v[n-y:]+v[x:n-y]+v[:x]
 if n<=7:
  q=collections.deque([initial]);seen={initial}
  while q:
   w=q.popleft()
   for x in range(1,n-1):
    for y in range(1,n-x):
     z=w[n-y:]+w[x:n-y]+w[:x]
     if z not in seen:seen.add(z);q.append(z)
  target=min(seen)
 else:target=tuple(range(1,n+1))
 if tuple(v)!=target:raise ValueError()
 L=60*max(0,(4*n-m)/(2*n-1));p=100 if m==0 else (L if L<=60 else min(100,60+math.log((2*n+1)/m)))
 print('POINTS',p)
except Exception:print('POINTS 0')
