import sys,math
sys.path.insert(0,__file__.rsplit('/',2)[0]);from common import *
def run():
    raw=read(sys.argv[1]).split();t=iter(raw);n=int(next(t));m=int(next(t));grid=[next(t) for _ in range(n)]
    nb=int(next(t));blue={}
    for _ in range(nb):
        x,y,g,c,d,v=(int(next(t)) for j in range(6));blue[x,y]=[g,c]
    nr=int(next(t));red={}
    for _ in range(nr):
        x,y,g,c,d,v=(int(next(t)) for j in range(6));red[x,y]=[d,v]
    k=int(next(t));fighters=[]
    for _ in range(k):
        x,y,G,C=(int(next(t)) for j in range(4));fighters.append([x,y,G,C,0,0])
    W=sum(v for d,v in red.values());V=0;frame=0;linecount=0;bytecount=0;moved=set();dirs=[(-1,0),(1,0),(0,-1),(0,1)]
    with open(sys.argv[2],'rb') as f:
        while linecount<200_000 and bytecount<20_000_000:
            line=f.readline(1001)
            if not line:break
            linecount+=1;bytecount+=len(line)
            if len(line)>1000:continue
            try:s=line.decode('ascii').split()
            except UnicodeDecodeError:continue
            if not s:continue
            if s==['OK']:
                frame+=1;moved.clear()
                if frame>=15000:break
                continue
            if frame>=15000:break
            if s[0] not in ('move','attack','fuel','missile'):continue
            if len(s)!=(4 if s[0]=='attack' else 3):continue
            try:z=list(map(int,s[1:]))
            except ValueError:continue
            fid=z[0]
            if not 0<=fid<k:continue
            ftr=fighters[fid];act=s[0]
            if act in ('fuel','missile'):
                count=z[1]
                if count<=0 or (ftr[0],ftr[1]) not in blue:continue
                b=blue[ftr[0],ftr[1]];v=0 if act=='fuel' else 1;cap=ftr[2+v];car=4+v
                amt=min(count,b[v],cap-ftr[car]);b[v]-=amt;ftr[car]+=amt
            elif act=='move':
                direction=z[1]
                if direction not in range(4) or ftr[4]<=0 or fid in moved:continue
                dx,dy=dirs[direction];x,y=ftr[0]+dx,ftr[1]+dy
                if 0<=x<n and 0<=y<m and ((x,y) not in red or red[x,y][0]<=0):ftr[0:2]=[x,y];ftr[4]-=1;moved.add(fid)
            else:
                direction,count=z[1:]
                if direction not in range(4) or count<=0 or count>ftr[5]:continue
                dx,dy=dirs[direction];pos=(ftr[0]+dx,ftr[1]+dy)
                if pos not in red or red[pos][0]<=0:continue
                ftr[5]-=count;red[pos][0]-=count
                if red[pos][0]<=0:V+=red[pos][1]
    if not W:return 0.
    L=100*V/W
    return L if L<=60 else min(100,60+math.log(V/(0.6*W)))
done(run)
