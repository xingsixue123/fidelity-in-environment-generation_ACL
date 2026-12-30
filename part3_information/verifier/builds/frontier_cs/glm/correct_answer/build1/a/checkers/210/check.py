#!/usr/bin/env python3
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import *
with open(sys.argv[1]) as f:
    n,m=map(int,f.readline().split()); grid=[f.readline().rstrip("\n") for _ in range(n)]
    nb=int(f.readline()); bases=[]
    def ints():
        return list(map(int,f.readline().split()))
    for _ in range(nb):
        x,y=ints()[:2]; g,c,d,v=ints()[:4]; bases.append([x,y,g,c])
    nr=int(f.readline()); red=[]
    for _ in range(nr):
        x,y=map(int,f.readline().split()); g,c,d,v=map(int,f.readline().split()); red.append({"x":x,"y":y,"d":d,"v":v,"hit":0,"gone":False})
    rest=f.read().split()
    kk=int(rest[0]); fighters=[]
    vals=list(map(int,rest[1:]))
    for i in range(kk):
        x,y,G,C=vals[4*i:4*i+4]; fighters.append({"x":x,"y":y,"fuel":0,"missiles":0,"G":G,"C":C})
tokens=tokenize(sys.argv[2],1000000); pos=0
def next():
    global pos
    if pos >= len(tokens): return None
    value=tokens[pos]; pos += 1; return value
def line():
    out=[]
    while True:
        t=next()
        if t is None or t == "OK": return out
        out.append(t)
for frame in range(15000):
    while True:
        t=next()
        if t is None or t=="OK": break
        if t=="move":
            ident,d=next(),next()
            if ident is None or d is None: reject("truncated")
            try: ident,d=int(ident),int(d)
            except ValueError: continue
            if not (0<=ident<kk and 0<=d<4): continue
            dx,dy=(-1,0) if d==0 else (1,0) if d==1 else (0,-1) if d==2 else (0,1)
            x=fighters[ident]["x"]+dx; y=fighters[ident]["y"]+dy
            if fighters[ident]["fuel"]>0 and 0<=x<n and 0<=y<m and grid[x][y]!="#":
                fighters[ident].update(x=x,y=y,fuel=fighters[ident]["fuel"]-1)
        elif t=="attack":
            ident,d,cnt=next(),next(),next()
            if ident is None or d is None or cnt is None: reject("truncated")
            try: ident,d,cnt=int(ident),int(d),int(cnt)
            except ValueError: continue
            if not (0<=ident<kk and 0<=d<4 and 0<=cnt<=fighters[ident]["missiles"]): continue
            dx,dy=(-1,0) if d==0 else (1,0) if d==1 else (0,-1) if d==2 else (0,1)
            x=fighters[ident]["x"]+dx; y=fighters[ident]["y"]+dy
            for rb in red:
                if not rb["gone"] and rb["x"]==x and rb["y"]==y:
                    fighters[ident]["missiles"]-=cnt; rb["hit"]+=cnt; rb["gone"] |= rb["hit"]>=rb["d"]
        elif t=="fuel":
            ident,cnt=next(),next()
            if ident is None or cnt is None: reject("truncated")
            try: ident,cnt=int(ident),int(cnt)
            except ValueError: continue
            f=fighters[ident]
            if 0<=ident<kk:
                for b in bases:
                    if b[0]==f["x"] and b[1]==f["y"]:
                        amount=min(cnt,b[2],f["G"]-f["fuel"]); b[2]-=amount; f["fuel"]+=amount
        elif t=="missile":
            ident,cnt=next(),next()
            if ident is None or cnt is None: reject("truncated")
            try: ident,cnt=int(ident),int(cnt)
            except ValueError: continue
            f=fighters[ident]
            if 0<=ident<kk:
                for b in bases:
                    if b[0]==f["x"] and b[1]==f["y"]:
                        amount=min(cnt,b[3],f["C"]-f["missiles"]); b[3]-=amount; f["missiles"]+=amount
        else: continue
V=sum(rb["v"] for rb in red if rb["gone"]); W=sum(rb["v"] for rb in red)
P=100.0*V/W if W else 0.0
finish(max(0.0,P) if P<=60 else min(100.0,60.0+__import__("math").log(V/(0.6*W))))
