#!/usr/bin/env python3
import sys,re,random,math,time
sys.path.insert(0,__file__.rsplit('/',2)[0])
from common import *
RULE=re.compile(rb'^([a-zA-Z0-9]{0,3})=(?:\(return\))?([a-zA-Z0-9]{0,3})$')
def check(inp,out,ref):
    tid=int(open(inp).read().strip());raw=open(out,'rb').read(50000)
    if len(raw)>=50000:return 0
    lines=raw.splitlines()
    if len(lines)>1000 or not lines:return 0
    rules=[]
    for line in lines:
        if not RULE.fullmatch(line):return 0
        lhs,rhs=line.split(b'=',1);ret=rhs.startswith(b'(return)')
        if ret:rhs=rhs[8:]
        rules.append((lhs,rhs,ret))
    rng=random.Random(tid^0x39ba7d82);tests=[]
    for L,positive in [(1,1),(1,0),(2,1),(2,0),(8,1),(8,0),(25,1),(25,0),(100,1),(100,0),(500,1),(500,0),(1000,1),(1000,0)]:
        t=bytes(rng.choice(b'abc') for _ in range(max(1,min(L//3,180))))
        sl=max(1,L-len(t)-1)
        s=bytes(rng.choice(b'abc') for _ in range(sl))
        if positive:
            j=rng.randrange(len(s)+1);s=s[:j]+t+s[j:]
        else:
            if t in s:t=b'c'*max(1,len(t))
            while t in s:t+=b'c'
        tests.append((s+b'S'+t,1 if t in s else 0))
    scores=[];deadline=time.monotonic()+7.5
    for st,answer in tests:
        C=max(2*len(st)*len(st),50);limit=2*C;maxlen=2*(2*len(st)+10);cur=st;E=0;ok=False
        while E<=limit:
            if E%1000==0 and time.monotonic()>deadline:return 0
            found=False
            for lhs,rhs,ret in rules:
                pos=cur.find(lhs)
                if pos<0:continue
                E+=1;found=True
                if E>limit:break
                if ret:
                    cur=rhs;ok=True
                else:cur=cur[:pos]+rhs+cur[pos+len(lhs):]
                break
            if E>limit or len(cur)>maxlen:break
            if ok or not found:break
        if E>limit or len(cur)>maxlen or cur!=str(answer).encode():return 0
        scores.append(minscore(E,C,60*max(0,(2*C-E)/C)))
    return sum(scores)/len(scores)
run(check)
