#!/usr/bin/env python3
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import *
mode=int(open(sys.argv[1]).read().strip())
raw=open(sys.argv[2], "rb").read(1000).splitlines()
if len(raw)<12: reject("short output")
template=(b"?   ?   ??? ",b"?? ??  ?   ?",b"? ? ?  ?   ?",b"? ? ?  ???? ",b"? ? ?  ?    ",b"?   ?  ?    ",b"            ",b"?  ?   ?????",b"? ?      ?  ",b"??   ? ? ?  ",b"? ?  ? ? ?  ",b"?  ? ??? ?  ")
template=b"".join(template)
idx=0; clues=[]
for row in raw[:12]:
    if len(row)<12: reject("short row")
    for ch in row[:12]:
        if idx >= 144 or template[idx] == 32:
            if ch != 32: reject("wrong blank")
        elif ch != 32:
            allowed = b"0123" if mode==0 else b"123"
            if ch not in allowed: reject("bad clue")
            clues.append(ch-48)
        idx += 1
if idx != 144: reject("template mismatch")
u=sum(d==1 for d in clues)/56.0
try: c=max(0,min(6,int(open(sys.argv[3]).read().strip())))
except Exception: c=6
base=[0,50+50*u,40+10*u,30+10*u,20+10*u,10+10*u,1+9*u][c]
if c==1:
    deficit=56*(1-u)
    if deficit == 0: finish(100.0)
    if 50+50*u <= 60: finish(50+50*u)
    finish(min(100.0,60.0+__import__("math").log(44.8/deficit)))
finish(base)
