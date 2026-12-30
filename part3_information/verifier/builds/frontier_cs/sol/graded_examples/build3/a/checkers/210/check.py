import sys,os,math
def check(inp,out,ref):
    d=open(inp).read().split();p=0
    n=int(d[p]);m=int(d[p+1]);p+=2;grid=d[p:p+n];p+=n
    sides=[]
    for side in range(2):
        count=int(d[p]);p+=1;b={}
        for _ in range(count):
            x,y=map(int,d[p:p+2]);p+=2
            g,c,defense,v=map(int,d[p:p+4]);p+=4;b[x,y]=[g,c,defense,v]
        sides.append(b)
    blue,red=sides;k=int(d[p]);p+=1
    fighters=[]
    for i in range(k):
        x,y,G,C=map(int,d[p:p+4]);p+=4;fighters.append([x,y,G,C,0,0])
    damage={pos:0 for pos in red};dead=set();frames=0;used_move=set();V=0;W=sum(b[3] for b in red.values())
    if os.path.getsize(out)>10000000:return 0
    with open(out,errors='replace') as f:
        for line in f:
            a=line.split()
            if a==['OK']:
                frames+=1;used_move.clear()
                if frames>=15000:break
                continue
            if frames>=15000 or not a:continue
            cmd=a[0]
            try:
                if cmd in ('move','fuel','missile') and len(a)!=3:continue
                if cmd=='attack' and len(a)!=4:continue
                if cmd not in ('move','fuel','missile','attack'):continue
                id=int(a[1]);arg=int(a[2]);count=int(a[3]) if cmd=='attack' else 0
                if id<0 or id>=k:continue
                F=fighters[id];x,y,G,C,g,c=F
                if cmd=='move':
                    if id in used_move or arg not in range(4) or g<1:continue
                    dx,dy=[(-1,0),(1,0),(0,-1),(0,1)][arg];X,Y=x+dx,y+dy
                    if 0<=X<n and 0<=Y<m and ((X,Y) not in red or (X,Y) in dead):F[0]=X;F[1]=Y;F[4]-=1;used_move.add(id)
                elif cmd=='fuel':
                    if arg<=0 or (x,y) not in blue:continue
                    base=blue[x,y];transfer=min(arg,base[0],G-g);base[0]-=transfer;F[4]+=transfer
                elif cmd=='missile':
                    if arg<=0 or (x,y) not in blue:continue
                    base=blue[x,y];transfer=min(arg,base[1],C-c);base[1]-=transfer;F[5]+=transfer
                else:
                    if arg not in range(4) or count<=0 or count>c:continue
                    dx,dy=[(-1,0),(1,0),(0,-1),(0,1)][arg];pos=(x+dx,y+dy)
                    if pos not in red or pos in dead:continue
                    F[5]-=count;damage[pos]+=count
                    if damage[pos]>=red[pos][2]:dead.add(pos);V+=red[pos][3]
            except (ValueError,OverflowError):continue
    if W<=0:return 0
    low=100*V/W
    return low if low<=60 else min(100,60+math.log(V/(0.6*W)))
try:print('POINTS %.9f'%check(*sys.argv[1:4]))
except Exception:print('POINTS 0')
