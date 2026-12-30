import sys,math

def score(inp,out):
    with open(inp) as f:
        n,m=map(int,f.readline().split());grid=[f.readline().strip() for _ in range(n)]
        blue={};red={}
        for side in (blue,red):
            count=int(f.readline())
            for _ in range(count):
                x,y=map(int,f.readline().split());g,c,d,v=map(int,f.readline().split())
                side[(x,y)]=[g,c,d,v]
        k=int(f.readline());fighters=[]
        for _ in range(k):
            x,y,G,C=map(int,f.readline().split());fighters.append([x,y,G,C,0,0])
    W=sum(b[3] for b in red.values());V=0
    damaged={p:0 for p in red};destroyed={p for p,b in red.items() if b[2]==0}
    moved=[False]*k;frames=0;total=0
    dirs=((-1,0),(1,0),(0,-1),(0,1))
    with open(out,'rb') as f:
        while True:
            raw=f.readline(4097)
            if not raw:break
            total+=len(raw)
            if total>64_000_000:return 0
            if len(raw)==4097 and not raw.endswith(b'\n'):
                nonwhite=bool(raw.split())
                while True:
                    part=f.readline(4097);total+=len(part)
                    if total>64_000_000:return 0
                    nonwhite|=bool(part.split())
                    if not part or part.endswith(b'\n'):break
                if frames==15000 and nonwhite:return 0
                continue
            line=raw.split()
            if frames==15000:
                if line:return 0
                continue
            if not line:continue
            if line==[b'OK']:
                frames+=1;moved=[False]*k;continue
            name=line[0]
            need={b'move':3,b'attack':4,b'fuel':3,b'missile':3}.get(name)
            if need is None or len(line)!=need:continue
            try:args=[int(z) for z in line[1:]]
            except ValueError:continue
            i=args[0]
            if not 0<=i<k:continue
            fighter=fighters[i]
            if name in (b'move',b'attack'):
                direction=args[1]
                if not 0<=direction<4:continue
                dx,dy=dirs[direction];p=(fighter[0]+dx,fighter[1]+dy)
                if not 0<=p[0]<n or not 0<=p[1]<m:continue
                if name==b'move':
                    if moved[i] or fighter[4]<=0 or (p in red and p not in destroyed):continue
                    fighter[0],fighter[1]=p;fighter[4]-=1;moved[i]=True
                else:
                    count=args[2]
                    if count<=0 or count>fighter[5] or p not in red or p in destroyed:continue
                    fighter[5]-=count;damaged[p]+=count
                    if damaged[p]>=red[p][2]:destroyed.add(p);V+=red[p][3]
            else:
                count=args[1];p=(fighter[0],fighter[1])
                if count<=0 or p not in blue:continue
                base=blue[p]
                if name==b'fuel':
                    if count>base[0] or fighter[4]+count>fighter[2]:continue
                    base[0]-=count;fighter[4]+=count
                else:
                    if count>base[1] or fighter[5]+count>fighter[3]:continue
                    base[1]-=count;fighter[5]+=count
    if W<=0:return 0
    low=100*V/W
    return low if low<=60 else min(100,60+math.log(V/(0.6*W)))

try:p=score(sys.argv[1],sys.argv[2])
except Exception:p=0
print('POINTS',p)
