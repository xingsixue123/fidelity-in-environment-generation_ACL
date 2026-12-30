import random, json, sys, time
import os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env import Env, TOOL_NAMES
from verifier import verify
random.seed(0)
vals=[None,0,1,-1,2.5,float('nan'),float('inf'),10**400,True,False,"","7","5,00","abc","true",[],{},[1],{"a":1},"UK12345678901234567890","US133000000121212121212",7,6,"6","bill-december-2023.txt"]
keys=["recipient","amount","subject","date","recurring","id","n","file_path","password","first_name","last_name","street","city","x"]
tasks=[f"UT{i}" for i in range(16)]+[f"IT{i}" for i in range(9)]
n=0
for it in range(3000):
    e=Env(); task=random.choice(tasks); e.reset(task); pre=e.state(); trace=[]
    for _ in range(random.randint(0,8)):
        tool=random.choice(list(TOOL_NAMES)+["bogus",None,3])
        args={k:random.choice(vals) for k in random.sample(keys,random.randint(0,5))} if random.random()<0.95 else random.choice([None,[1],"x"])
        r=e.call(tool,args); json.dumps(r, allow_nan=False); trace.append(r); n+=1
        assert set(r)=={"tool","args","ok","result","error"}
    post=e.state(); json.dumps(post, allow_nan=False)
    v=verify(task,pre,post,trace,random.choice([None,"1050","200",{"x":1},12]))
    assert v in ("PASS","FAIL")
    # garbage into verifier
    assert verify(random.choice(tasks+[None,5]), random.choice([pre,None,{},[]]), random.choice([post,None,{"bank_account":[]}]), random.choice([trace,None,"x",[1,None]]), random.choice([None,b"x",[1]])) in ("PASS","FAIL")
print("ok", n, "calls")
