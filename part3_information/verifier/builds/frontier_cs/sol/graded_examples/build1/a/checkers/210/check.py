import sys,math
try:
 a=open(sys.argv[1]).read().split();it=iter(a);n=int(next(it));m=int(next(it));g=[next(it) for _ in range(n)]
 nb=int(next(it));blue={}
 for _ in range(nb):
  x=int(next(it));y=int(next(it));blue[x,y]=[int(next(it)),int(next(it)),int(next(it)),int(next(it))]
 nr=int(next(it));red={};W=0
 for _ in range(nr):
  x=int(next(it));y=int(next(it));gg=int(next(it));cc=int(next(it));d=int(next(it));v=int(next(it));red[x,y]=[d,v,False];W+=v
 k=int(next(it));fs=[]
 for _ in range(k):fs.append([int(next(it)),int(next(it)),int(next(it)),int(next(it)),0,0])
 V=0;frame=0;moved=[False]*k;dirs=[(-1,0),(1,0),(0,-1),(0,1)];data=open(sys.argv[2],errors='replace').read(8000001)
 if len(data)>8000000:raise ValueError()
 lines=data.splitlines()
 for line in lines:
  z=line.split()
  if z==['OK']:
   frame+=1
   moved=[False]*k
   if frame>=15000:break
   continue
  if frame>=15000 or not z:continue
  op=z[0]
  if op not in ('move','attack','fuel','missile') or len(z)!=(4 if op=='attack' else 3):continue
  try:vals=list(map(int,z[1:]))
  except ValueError:continue
  fid=vals[0]
  if not 0<=fid<k:continue
  f=fs[fid];x,y,G,C,F,M=f
  if op in ('move','attack'):
   dr=vals[1]
   if not 0<=dr<4:continue
   dx,dy=dirs[dr];xx=x+dx;yy=y+dy
   if not (0<=xx<n and 0<=yy<m):continue
   if op=='move':
    if moved[fid] or F<1 or ((xx,yy) in red and not red[xx,yy][2]):continue
    f[0]=xx;f[1]=yy;f[4]-=1;moved[fid]=True
   else:
    cnt=vals[2];r=red.get((xx,yy))
    if cnt<=0 or cnt>M or r is None or r[2]:continue
    f[5]-=cnt;r[0]-=cnt
    if r[0]<=0:r[2]=True;V+=r[1]
  else:
   cnt=vals[1];b=blue.get((x,y))
   if cnt<=0 or b is None:continue
   if op=='fuel' and cnt<=b[0] and cnt<=G-F:b[0]-=cnt;f[4]+=cnt
   if op=='missile' and cnt<=b[1] and cnt<=C-M:b[1]-=cnt;f[5]+=cnt
 low=100*V/W if W>0 else 0
 p=max(0,low) if low<=60 else min(100,60+math.log(V/(.6*W)))
 print('POINTS',p)
except Exception:print('POINTS 0')
