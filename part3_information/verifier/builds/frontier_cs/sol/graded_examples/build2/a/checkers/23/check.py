import sys,re,math,hashlib,random,time
sys.path.insert(0,__file__.rsplit('/',2)[0]);from common import *
def program(raw):
    lines=raw.splitlines()
    if not 1<=len(lines)<=1000:raise Bad('instructions')
    ops=[]
    for line in lines:
        if line.count('=')!=1:raise Bad('syntax')
        left,right=line.split('=');ret=False
        if right.startswith('(return)'):ret=True;right=right[8:]
        if len(left)>3 or len(right)>3 or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789' for c in left+right):raise Bad('syntax')
        ops.append((left,right,ret))
    return ops
def execute(ops,s,deadline):
    L=len(s);C=max(2*L*L,50);count=0
    while True:
        if count&1023==0 and time.monotonic()>deadline:raise Bad('time')
        for left,right,ret in ops:
            p=s.find(left)
            if p>=0:break
        else:return s,count,C
        count+=1
        if count>2*C:raise Bad('executions')
        if ret:s=right;return s,count,C
        s=s[:p]+right+s[p+len(left):]
        if len(s)>2*(2*L+10):raise Bad('length')
def cases(tid):
    rng=random.Random(tid);z=[]
    for L in [3,4,5,6,8,12,20,32,64,128,256,512,1000]:
        S=''.join(rng.choice('abc') for _ in range(L-1));tlen=rng.randint(1,min(len(S),max(1,L//3)))
        if len(z)%2==0:t=S[rng.randint(0,len(S)-tlen):][:tlen]
        else:t=''.join(rng.choice('abc') for _ in range(tlen))
        z.append(S+'S'+t)
    return z
def run():
    raw=read(sys.argv[2],100000);ops=program(raw)
    ref=tokens(sys.argv[3])
    if len(ref)>=2 and hashlib.sha256(raw.encode()).hexdigest()==ref[0]:return float(ref[1])
    tid=int(tokens(sys.argv[1])[0]);deadline=time.monotonic()+7
    points=[]
    for s in cases(tid):
        actual,count,C=execute(ops,s,deadline)
        original,t=s.split('S')
        if actual!=('1' if t in original else '0'):return 0.
        points.append(score_min(count,C,lambda x:60*max(0,(2*C-x)/C)))
    return sum(points)/len(points)
done(run)
