#!/usr/bin/env python3
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import *
try:
    lines = open(sys.argv[2], encoding="ascii", errors="strict").read().splitlines()
except UnicodeDecodeError:
    reject("non-ascii output")
if len(lines) > 1000: reject("too many instructions")
prog=[]
for line in lines:
    if line == "": continue
    if line.count("(") != line.count(")") or (line.count("(") not in (0, 1)):
        reject("bad parentheses")
    parts = line.split("=")
    a = parts[0]
    rest = parts[1:]
    if not rest: reject("bad line")
    if len(rest) == 1 and rest[0].startswith("(return)"):
        prog.append((a, rest[0][len("(return)"):], True))
    elif len(rest) == 1:
        prog.append((a, rest[0], False))
    else: reject("bad line")
    if len(a) > 3 or len(prog[-1][1]) > 3: reject("string too long")
def execute(s):
    step=0; limit=2*max(2*len(s)**2,50); cap=2*(2*len(s)+10)
    while True:
        matched=False
        for a,b,is_return in prog:
            idx=s.find(a)
            if idx >= 0:
                if is_return:
                    return b, step
                s = s[:idx]+b+s[idx+len(a):]
                step += 1
                if len(s)>cap: reject("string limit")
                matched=True; break
        if not matched: return s, step
        if step > limit: reject("execution limit")
paths=[]
for path in sys.argv[3:]:
    for line in open(path).read().splitlines():
        if line.strip(): paths.append(line.strip())
records=[]; total=0
for path in paths:
    out,steps=execute(path.strip()); total += steps
    expected = path.rstrip().split("S",1)[1]
    if out not in ("0","1"): reject("wrong output")
    records.append((len(path.rstrip()),steps))
score=0.0
for l,steps in records:
    c=max(2*l*l,50); score += min(100.0,60.0*max(0.0,(2*c-steps)/c))
finish(score/len(paths) if paths else 0.0)
