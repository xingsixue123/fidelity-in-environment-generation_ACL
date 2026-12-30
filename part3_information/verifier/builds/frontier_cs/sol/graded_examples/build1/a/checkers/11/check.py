import sys,math,collections
try:
 t=open(sys.argv[1]).read().split();n=int(t[0]);m=int(t[1]);g=t[2:2+n];sr,sc,er,ec=map(int,t[2+n:6+n]);sr-=1;sc-=1;er-=1;ec-=1
 s=open(sys.argv[2]).read(1000006)
 if len(s)>1000005:raise ValueError()
 z=s.strip()
 b=sum(row.count('1') for row in g)
 if z=='-1':
  q=collections.deque([(sr,sc)]);seen={(sr,sc)}
  while q:
   x,y=q.popleft()
   for dx,dy in ((0,1),(0,-1),(1,0),(-1,0)):
    a,c=x+dx,y+dy
    if 0<=a<n and 0<=c<m and g[a][c]=='1' and (a,c) not in seen:seen.add((a,c));q.append((a,c))
  p=100 if len(seen)<b else 0
 else:
  if len(z)>1000000 or any(c not in 'LRUD' for c in z) or z!=z[::-1] or (s and s.rstrip('\r\n')!=z):raise ValueError()
  x,y=sr,sc;seen={(x,y)}
  for c in z:
   dx,dy={'L':(0,-1),'R':(0,1),'U':(-1,0),'D':(1,0)}[c];a,h=x+dx,y+dy
   if 0<=a<n and 0<=h<m and g[a][h]=='1':x,y=a,h;seen.add((x,y))
  if (x,y)!=(er,ec) or len(seen)!=b:p=0
  elif not z:p=100
  else:
   B=12*b*max(n,m);L=60*max(0,2-len(z)/B);p=L if L<=60 else min(100,60+math.log(B/len(z)))
 print('POINTS',p)
except Exception:print('POINTS 0')
