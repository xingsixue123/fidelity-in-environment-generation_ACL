import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import *


def check(inp, out, ref):
    a = Reader(tokens(inp))
    n, m = a.int(), a.int()
    grid = [a.next() for _ in range(n)]
    blue = {}
    for _ in range(a.int()):
        x, y = a.int(), a.int()
        g, c, d, v = (a.int() for _ in range(4))
        blue[(x, y)] = [g, c]
    red = {}
    w = 0
    value = 0
    for _ in range(a.int()):
        x, y = a.int(), a.int()
        g, c, d, v = (a.int() for _ in range(4))
        red[(x, y)] = [d, v, d <= 0]
        w += v
        if d <= 0:
            value += v
    fighters = []
    for _ in range(a.int()):
        x, y, capg, capc = (a.int() for _ in range(4))
        fighters.append([x, y, capg, capc, 0, 0])
    a.end()
    dr = (-1, 1, 0, 0)
    dc = (0, 0, -1, 1)
    frame = 0
    moved = [False]*len(fighters)
    attacked = [False]*len(fighters)
    bytes_seen = 0
    lines_seen = 0
    with open(out, 'rb') as f:
        while True:
            raw = f.readline(1001)
            if not raw:
                break
            bytes_seen += len(raw)
            lines_seen += 1
            if bytes_seen > 25_000_000 or lines_seen > 2_000_000:
                break
            if frame >= 15000:
                break
            if len(raw) > 1000 or (raw[-1:] != b'\n' and len(raw) == 1001):
                while raw and raw[-1:] != b'\n' and bytes_seen <= 25_000_000:
                    raw = f.readline(1001)
                    bytes_seen += len(raw)
                continue
            try:
                parts = raw.decode('ascii').split()
            except UnicodeError:
                continue
            if parts == ['OK']:
                frame += 1
                moved = [False]*len(fighters)
                attacked = [False]*len(fighters)
                continue
            if len(parts) not in (3, 4) or parts[0] not in ('move', 'attack', 'fuel', 'missile'):
                continue
            action = parts[0]
            if len(parts) != (4 if action == 'attack' else 3):
                continue
            try:
                nums = [integer(z) for z in parts[1:]]
            except (Invalid, UnicodeError):
                continue
            fid = nums[0]
            if not 0 <= fid < len(fighters):
                continue
            fighter = fighters[fid]
            x, y = fighter[:2]
            if action == 'move':
                direction = nums[1]
                if not 0 <= direction < 4 or moved[fid] or fighter[4] <= 0:
                    continue
                nx, ny = x+dr[direction], y+dc[direction]
                if not (0 <= nx < n and 0 <= ny < m):
                    continue
                if (nx, ny) in red and not red[(nx, ny)][2]:
                    continue
                fighter[0], fighter[1] = nx, ny
                fighter[4] -= 1
                moved[fid] = True
            elif action == 'attack':
                direction, count = nums[1:]
                if not (0 <= direction < 4 and count > 0 and not attacked[fid] and fighter[5] >= count):
                    continue
                target = red.get((x+dr[direction], y+dc[direction]))
                if target is None or target[2]:
                    continue
                fighter[5] -= count
                target[0] -= count
                attacked[fid] = True
                if target[0] <= 0:
                    target[2] = True
                    value += target[1]
            else:
                count = nums[1]
                base = blue.get((x, y))
                if base is None or count <= 0:
                    continue
                bi, fi, ci = (0, 4, 2) if action == 'fuel' else (1, 5, 3)
                if count > base[bi] or fighter[fi]+count > fighter[ci]:
                    continue
                base[bi] -= count
                fighter[fi] += count
    if w <= 0:
        return 0
    return max_score(value, 0.6*w, 100*value/w)


run(check)
