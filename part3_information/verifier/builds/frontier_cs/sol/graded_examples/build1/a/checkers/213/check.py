import sys,math
try:
 a=list(map(int,open(sys.argv[1]).read().split()));n=a[0];v=a[1:];data=open(sys.argv[2]).read(6000001)
 if len(data)>6000000:raise ValueError()
 t=data.split();x=int(t[0]);m=int(t[1])
 if not 1<=x<=n or not 0<=m<=230*n or len(t)!=2+3*m:raise ValueError()
 for i in range(m):
  l=int(t[2+3*i]);r=int(t[3+3*i]);d=int(t[4+3*i])
  if l<1 or r>n or r-l+1!=x or d not in (0,1):raise ValueError()
  l-=1
  if d==0:v[l:r]=v[l+1:r]+v[l:l+1]
  else:v[l:r]=v[r-1:r]+v[l:r-1]
 if v!=list(range(1,n+1)):raise ValueError()
 L=60*max(0,(230*n-m)/(207*n));p=100 if m==0 else (L if L<=60 else min(100,60+math.log(23*n/m)))
 print('POINTS',p)
except Exception:print('POINTS 0')
