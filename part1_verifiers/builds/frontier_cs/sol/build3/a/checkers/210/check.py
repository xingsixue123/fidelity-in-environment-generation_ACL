import sys,math

def main():
    inp=open(sys.argv[1]).read().splitlines()
    pos=0
    n,m=map(int,inp[pos].split()); pos+=1
    grid=inp[pos:pos+n]; pos+=n
    def bases():
        nonlocal pos
        count=int(inp[pos]); pos+=1
        result={}
        for _ in range(count):
            x,y=map(int,inp[pos].split()); pos+=1
            g,c,d,v=map(int,inp[pos].split()); pos+=1
            result[(x,y)]=[g,c,d,v]
        return result
    blue=bases(); red=bases()
    k=int(inp[pos]); pos+=1
    fighters=[]
    for _ in range(k):
        x,y,G,C=map(int,inp[pos].split()); pos+=1
        fighters.append([x,y,0,0,G,C])
    W=sum(b[3] for b in red.values())
    destroyed={xy for xy,b in red.items() if b[2]==0}
    V=sum(red[xy][3] for xy in destroyed)
    delta=[(-1,0),(1,0),(0,-1),(0,1)]

    def execute(lines):
        nonlocal V
        moved=set()
        for line in lines:
            a=line.split()
            if not a or a[0] not in ('move','attack','fuel','missile'): continue
            cmd=a[0]
            if len(a)!=(4 if cmd=='attack' else 3): continue
            try: vals=[int(v) for v in a[1:]]
            except ValueError: continue
            fid=vals[0]
            if not 0<=fid<k: continue
            f=fighters[fid]; xy=(f[0],f[1])
            if cmd in ('move','attack'):
                direction=vals[1]
                if not 0<=direction<4: continue
                dx,dy=delta[direction]; target=(f[0]+dx,f[1]+dy)
                if not 0<=target[0]<n or not 0<=target[1]<m: continue
                if cmd=='move':
                    if fid in moved or f[2]<1 or target in red and target not in destroyed: continue
                    f[0],f[1]=target; f[2]-=1; moved.add(fid)
                else:
                    count=vals[2]
                    if count<=0 or count>f[3] or target not in red or target in destroyed: continue
                    f[3]-=count
                    red[target][2]-=count
                    if red[target][2]<=0:
                        destroyed.add(target); V+=red[target][3]
            else:
                count=vals[1]
                if count<=0 or xy not in blue: continue
                base=blue[xy]
                if cmd=='fuel':
                    if count>base[0] or f[2]+count>f[4]: continue
                    base[0]-=count; f[2]+=count
                else:
                    if count>base[1] or f[3]+count>f[5]: continue
                    base[1]-=count; f[3]+=count

    frame=0; pending=[]; bytes_seen=0
    with open(sys.argv[2],'rb') as file:
        while frame<15000 and bytes_seen<100000000:
            raw=file.readline(4096)
            if not raw: break
            bytes_seen+=len(raw)
            if len(raw)==4096 and not raw.endswith(b'\n'):
                while bytes_seen<100000000:
                    piece=file.readline(4096)
                    bytes_seen+=len(piece)
                    if not piece or piece.endswith(b'\n'): break
                continue
            line=raw.decode('ascii','replace').strip()
            if line=='OK':
                execute(pending); pending=[]; frame+=1
            elif len(pending)<20000: pending.append(line)
    if W<=0: return 0
    low=100*V/W
    return max(0,low) if low<=60 else min(100,60+math.log(V/(0.6*W)))

try: print('POINTS',main())
except Exception: print('POINTS 0')
