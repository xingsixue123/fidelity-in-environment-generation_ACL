import sys
from collections import deque
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import *


def check(inp, out, ref):
    a = Reader(tokens(inp))
    n, m = a.int(), a.int()
    grid = [a.next() for _ in range(n)]
    sr, sc, er, ec = [a.int() - 1 for _ in range(4)]
    a.end()
    cells = {(r, c) for r in range(n) for c in range(m) if grid[r][c] == '1'}
    with open(out, 'rb') as f:
        data = f.read(1_000_005)
    if len(data) > 1_000_003:
        raise Invalid()
    if data.endswith(b'\r\n'):
        data = data[:-2]
    elif data.endswith(b'\n'):
        data = data[:-1]
    if data == b'-1':
        seen = {(sr, sc)}
        q = deque(seen)
        while q:
            r, c = q.popleft()
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                v = (r + dr, c + dc)
                if v in cells and v not in seen:
                    seen.add(v)
                    q.append(v)
        return 100 if seen != cells else 0
    if len(data) > 1_000_000 or data != data[::-1]:
        raise Invalid()
    moves = {ord('L'): (0, -1), ord('R'): (0, 1), ord('U'): (-1, 0), ord('D'): (1, 0)}
    r, c = sr, sc
    seen = {(r, c)}
    for ch in data:
        if ch not in moves:
            raise Invalid()
        dr, dc = moves[ch]
        rr, cc = r + dr, c + dc
        if (rr, cc) in cells:
            r, c = rr, cc
            seen.add((r, c))
    if seen != cells or (r, c) != (er, ec):
        raise Invalid()
    x = len(data)
    b = 12 * len(cells) * max(n, m)
    return min_score(x, b, 60 * max(0, 2 - x / b))


run(check)
