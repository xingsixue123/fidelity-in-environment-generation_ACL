#!/usr/bin/env python3
import sys,math
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import *
with open(sys.argv[1]) as f: n=int(f.readline())
tokens=open(sys.argv[2]).read(200000).split()
if len(tokens) < 1+3*n: reject("not enough coordinates")
claimed=float(tokens[0]); points=[]
for i in range(n):
    x,y,z=map(float,tokens[1+3*i:4+3*i]); d=math.sqrt(x*x+y*y+z*z)
    if d > 1+1e-9: reject("outside sphere")
    points.append((x,y,z))
actual=min(math.dist(points[i],points[j]) for i in range(n) for j in range(i+1,n)) if n>1 else 0.0
if abs(actual-claimed)>1e-6*(1+abs(claimed)): reject("claim mismatch")
r=float(open(sys.argv[3]).read().strip()); score=60.0*claimed/r
finish(score if score <= 60 else min(100.0,60.0+math.log(claimed/r)))
