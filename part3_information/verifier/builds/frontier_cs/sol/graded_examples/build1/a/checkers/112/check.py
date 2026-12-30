import sys,math
try:
 n=int(open(sys.argv[1]).read());data=open(sys.argv[2]).read(2000001)
 if len(data)>2000000:raise ValueError()
 raw=data.split()
 if len(raw)!=1+3*n:raise ValueError()
 vals=[float(x) for x in raw]
 if not all(math.isfinite(x) for x in vals):raise ValueError()
 X=vals[0];pts=[vals[1+3*i:4+3*i] for i in range(n)]
 for x,y,z in pts:
  norm=x*x+y*y+z*z
  if norm>1+1e-9:raise ValueError()
 D=min(math.dist(pts[i],pts[j]) for i in range(n) for j in range(i))
 if abs(D-X)>1e-6*max(1,abs(D),abs(X)):raise ValueError()
 R=float(open(sys.argv[3]).read())
 if R<=0:raise ValueError()
 L=60*X/R;p=max(0,L) if L<=60 else min(100,60+math.log(X/R))
 print('POINTS',p)
except Exception:print('POINTS 0')
