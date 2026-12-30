#!/usr/bin/env python3
import sys, math

DIRS = [(-1, 0), (1, 0), (0, -1), (0, 1)]

def fail():
    print("POINTS 0")
    sys.exit(0)

def main():
    if len(sys.argv) < 3:
        fail()
    inp, outp = sys.argv[1], sys.argv[2]
    try:
        with open(inp, 'r', errors='replace') as f:
            toks = f.read().split()
        it = iter(toks)
        n = int(next(it)); m = int(next(it))
        if n < 1 or m < 1 or n > 200 or m > 200:
            fail()
        grid = []
        for _ in range(n):
            row = next(it)
            if len(row) != m:
                fail()
            grid.append(row)
        def read_bases():
            cnt = int(next(it))
            bs = []
            for _ in range(cnt):
                x = int(next(it)); y = int(next(it))
                g = int(next(it)); c = int(next(it)); d = int(next(it)); v = int(next(it))
                bs.append((x, y, g, c, d, v))
            return bs
        blue = read_bases()
        red = read_bases()
        k = int(next(it))
        fighters = []
        for _ in range(k):
            x = int(next(it)); y = int(next(it)); G = int(next(it)); C = int(next(it))
            fighters.append([x, y, 0, 0, G, C])
    except Exception:
        fail()

    blue_at = {}
    blue_g = [0] * len(blue)
    blue_c = [0] * len(blue)
    for i, (x, y, g, c, d, v) in enumerate(blue):
        blue_at[(x, y)] = i
        blue_g[i] = max(0, g)
        blue_c[i] = max(0, c)
    red_at = {}
    red_state = []
    for (x, y, g, c, d, v) in red:
        idx = len(red_state)
        red_state.append([x, y, d, v, 0, False])
        red_at.setdefault((x, y), []).append(idx)
    W = sum(rs[3] for rs in red_state)

    moved = [False] * len(fighters)

    def execute(cmds):
        nonlocal moved
        moved = [False] * len(fighters)
        for cmd in cmds:
            parts = cmd.split()
            if not parts:
                continue
            op = parts[0]
            try:
                if op == 'move' and len(parts) == 3:
                    fid = int(parts[1]); d = int(parts[2])
                    if fid < 0 or fid >= len(fighters) or d < 0 or d > 3:
                        continue
                    if moved[fid]:
                        continue
                    fx, fy, fuel, miss, G, C = fighters[fid]
                    if fuel <= 0:
                        continue
                    nx = fx + DIRS[d][0]; ny = fy + DIRS[d][1]
                    if nx < 0 or nx >= n or ny < 0 or ny >= m:
                        continue
                    if grid[nx][ny] == '#':
                        ids = red_at.get((nx, ny), ())
                        if any(not red_state[i][5] for i in ids):
                            continue
                    fighters[fid][2] -= 1
                    fighters[fid][0] = nx
                    fighters[fid][1] = ny
                    moved[fid] = True
                elif op == 'fuel' and len(parts) == 3:
                    fid = int(parts[1]); cnt = int(parts[2])
                    if fid < 0 or fid >= len(fighters) or cnt < 0:
                        continue
                    fx, fy, fuel, miss, G, C = fighters[fid]
                    bi = blue_at.get((fx, fy))
                    if bi is None:
                        continue
                    amt = min(cnt, blue_g[bi], G - fuel)
                    if amt < 0:
                        amt = 0
                    blue_g[bi] -= amt
                    fighters[fid][2] += amt
                elif op == 'missile' and len(parts) == 3:
                    fid = int(parts[1]); cnt = int(parts[2])
                    if fid < 0 or fid >= len(fighters) or cnt < 0:
                        continue
                    fx, fy, fuel, miss, G, C = fighters[fid]
                    bi = blue_at.get((fx, fy))
                    if bi is None:
                        continue
                    amt = min(cnt, blue_c[bi], C - miss)
                    if amt < 0:
                        amt = 0
                    blue_c[bi] -= amt
                    fighters[fid][3] += amt
                elif op == 'attack' and len(parts) == 4:
                    fid = int(parts[1]); d = int(parts[2]); cnt = int(parts[3])
                    if fid < 0 or fid >= len(fighters) or d < 0 or d > 3 or cnt < 0:
                        continue
                    fx, fy, fuel, miss, G, C = fighters[fid]
                    if miss < cnt:
                        continue
                    tx = fx + DIRS[d][0]; ty = fy + DIRS[d][1]
                    if tx < 0 or tx >= n or ty < 0 or ty >= m:
                        continue
                    ids = red_at.get((tx, ty), ())
                    target = -1
                    for i in ids:
                        if not red_state[i][5]:
                            target = i
                            break
                    if target < 0:
                        continue
                    fighters[fid][3] -= cnt
                    red_state[target][4] += cnt
                    if red_state[target][4] >= red_state[target][2]:
                        red_state[target][5] = True
            except Exception:
                continue

    frames = 0
    buf = []
    try:
        f = open(outp, 'rb')
    except Exception:
        V = 0
        f = None
    if f is not None:
        while True:
            line = f.readline(2_000_000)
            if not line:
                break
            if len(line) >= 2_000_000 and not line.endswith(b'\n'):
                while True:
                    more = f.readline(2_000_000)
                    if not more or more.endswith(b'\n'):
                        break
                continue
            try:
                s = line.decode('latin-1').strip()
            except Exception:
                continue
            if s == 'OK':
                execute(buf)
                buf = []
                frames += 1
                if frames >= 15000:
                    break
            elif s:
                buf.append(s)
        f.close()

    V = sum(rs[3] for rs in red_state if rs[5])
    if W <= 0:
        P = 0.0
    else:
        P_low = 100.0 * V / W
        if P_low <= 60.0:
            P = max(0.0, P_low)
        else:
            a = 0.6 * W
            P = min(100.0, 60.0 + math.log(V / a))
    P = max(0.0, min(100.0, P))
    print("POINTS %.10f" % P)

if __name__ == '__main__':
    main()
