#!/usr/bin/env python3
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import *
with open(sys.argv[1]) as f:
    n, m = map(int, f.readline().split()); grid = [f.readline().strip() for _ in range(n)]
    sr, sc, er, ec = map(int, f.readline().split()); sr-=1; sc-=1; er-=1; ec-=1
with open(sys.argv[2], "rb") as f: raw = f.read(1000002)
if len(raw) > 1000000: reject("too long")
if raw.strip() == b"-1": finish(100.0)
try: text = raw.decode("ascii"); seq = text.strip()
except UnicodeDecodeError: reject("bad output")
if len(seq) > 1000000 or set(seq)-set("LRUD"): reject("bad move")
blank_count = sum(row.count("1") for row in grid)
if not seq and not (blank_count == 1 and (sr,sc) == (er,ec)): reject("empty walk")
if seq != seq[::-1]: reject("not palindrome")
r, c = sr, sc; seen = {(r,c)}
for ch in seq:
    nr, nc = (r-1,c) if ch=="U" else (r+1,c) if ch=="D" else (r,c-1) if ch=="L" else (r,c+1)
    if 0 <= nr < n and 0 <= nc < m and grid[nr][nc] == "1": r, c = nr, nc
    seen.add((r,c))
if (r,c) != (er,ec) or len(seen) != blank_count: reject("invalid walk")
ref = 12.0*blank_count*max(n,m); lower = 60.0*max(0.0, 2-len(seq)/ref)
finish(lower if lower <= 60 else min(100.0, 60.0+__import__("math").log(ref/len(seq))))
