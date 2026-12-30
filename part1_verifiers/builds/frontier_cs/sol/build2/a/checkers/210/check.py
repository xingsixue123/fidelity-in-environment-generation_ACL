#!/usr/bin/env python3
import sys,io
sys.path.insert(0,__file__.rsplit('/',2)[0])
from common import *
def check(inp,out,ref):
    with open(inp) as f:
        n,m=map(int,f.readline().split());grid=[f.readline().strip() for _ in range(n)]
        bases=[]
        for side in range(2):
            N=int(f.readline());d={}
            for _ in range(N):
                x,y=map(int,f.readline().split());g,c,defense,value=map(int,f.readline().split());d[x,y]=[g,c,defense,value,0]
            bases.append(d)
        k=int(f.readline());fighters=[]
        for _ in range(k):
            x,y,G,C=map(int,f.readline().split());fighters.append([x,y,G,C,0,0])
    blue,red=bases;W=sum(b[3] for b in red.values());V=0
    for b in red.values():
        if b[2]<=0:b[4]=1;V+=b[3]
    dirs=[(-1,0),(1,0),(0,-1),(0,1)]
    def execute(lines):
        nonlocal V
        moves=set();attacks=set()
        for line in lines:
            if len(line) not in (3,4):continue
            cmd=line[0]
            if cmd not in (b'move',b'attack',b'fuel',b'missile'):continue
            if (cmd==b'attack' and len(line)!=4) or (cmd!=b'attack' and len(line)!=3):continue
            try:
                if any(len(z)>15 for z in line[1:]):continue
                nums=[int(z) for z in line[1:]]
            except ValueError:continue
            fid=nums[0]
            if not 0<=fid<k:continue
            p=fighters[fid];x,y,G,C,g,c=p
            if cmd==b'move':
                dr=nums[1]
                if fid in moves or dr not in range(4) or g<1:continue
                dx,dy=dirs[dr];xx,yy=x+dx,y+dy
                if not 0<=xx<n or not 0<=yy<m or ((xx,yy) in red and not red[xx,yy][4]):continue
                p[0]=xx;p[1]=yy;p[4]-=1;moves.add(fid)
            elif cmd==b'attack':
                dr,count=nums[1:]
                if fid in attacks or dr not in range(4) or count<=0 or c<count:continue
                dx,dy=dirs[dr];target=(x+dx,y+dy)
                if target not in red or red[target][4]:continue
                p[5]-=count;attacks.add(fid);b=red[target];b[2]-=count
                if b[2]<=0:b[4]=1;V+=b[3]
            else:
                count=nums[1]
                if count<=0 or (x,y) not in blue:continue
                b=blue[x,y];idx=0 if cmd==b'fuel' else 1;cap=G if idx==0 else C;cur=p[4+idx]
                if count>b[idx] or count>cap-cur:continue
                b[idx]-=count;p[4+idx]+=count
    with open(out,'rb') as f:data=f.read(32000001)
    frames=0;pending=[]
    for raw in io.BytesIO(data[:32000000]):
        if len(raw)>256:continue
        line=raw.strip().split()
        if line==[b'OK']:
            execute(pending);pending=[];frames+=1
            if frames>=15000:break
        else:
            if len(pending)<100000:pending.append(line)
    if W<=0:return 0
    low=100*V/W
    return maxscore(V,.6*W,low)
run(check)
