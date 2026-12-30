#!/usr/bin/env python3
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import *

input_tokens = tokenize(sys.argv[1], 200000)
pos = 0
def nxt():
    global pos
    if pos >= len(input_tokens): reject("bad input")
    value = integer(input_tokens[pos]); pos += 1; return value
t = nxt()
for _ in range(t):
    n, m = nxt(), nxt()
    edges = set(); seen = set()
    for _ in range(m):
        a, b = nxt(), nxt()
        edges.add((a,b)); seen.update((a,b))
    tokens = exact_numbers(sys.argv[2], 10000000)
    if not tokens: reject("empty")
    k = integer(tokens[0],1,240)
    rows = [integer(x) for x in tokens[1:1+k*k]]
    if len(rows) < k*k: reject("short grid")
    grid = rows[:k*k]
    if any(x < 1 or x > n for x in grid): reject("bad color")
    if not set(grid) <= seen: reject("unknown color")
    adj = [False]*(n*n)
    for i in range(k):
        for j in range(k):
            for ni, nj in ((i-1,j),(i,j-1)):
                if 0 <= ni < k and grid[ni*k+j] != grid[i*k+j]:
                    adj[(grid[ni*k+j]-1)*n+grid[i*k+j]-1] = True
    for a,b in edges:
        if not adj[(a-1)*n+b-1]: reject("missing adjacency")
    for a in range(1,n+1):
        for b in range(a+1,n+1):
            if adj[(a-1)*n+b-1] and (a,b) not in edges: reject("bad adjacency")
x = k
lower = 60.0*max(0.0, (6-x/n)/4.5)
finish(lower if lower <= 60 else min(100.0, 60.0+__import__("math").log(1.5*n/x)))
