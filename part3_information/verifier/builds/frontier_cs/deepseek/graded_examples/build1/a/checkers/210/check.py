#!/usr/bin/env python3
import sys
import math


def main():
    if len(sys.argv) != 4:
        print("POINTS 0")
        return
    try:
        data = open(sys.argv[1], "r", errors="replace").read().split()
        it = iter(data)
        n = int(next(it)); m = int(next(it))
        grid = [next(it) for _ in range(n)]
        sides = []
        for _side in range(2):
            nb = int(next(it))
            bases = []
            for _ in range(nb):
                x = int(next(it)); y = int(next(it))
                g = int(next(it)); c = int(next(it))
                d = int(next(it)); v = int(next(it))
                bases.append([x, y, g, c, d, v, 0, False])
            sides.append(bases)
        blue, red = sides
        k = int(next(it))
        fighters = []
        for _ in range(k):
            x = int(next(it)); y = int(next(it))
            G = int(next(it)); C = int(next(it))
            fighters.append([x, y, 0, 0, G, C])
        lines = open(sys.argv[2], "r", errors="replace").read().splitlines()
    except Exception:
        print("POINTS 0")
        return

    W = sum(b[5] for b in red)
    bmap = {(b[0], b[1]): b for b in blue}
    dirs = [(-1, 0), (1, 0), (0, -1), (0, 1)]
    value = 0
    frames = 0

    def run_command(toks):
        nonlocal value
        if not toks:
            return
        op = toks[0]
        try:
            if op == "move" and len(toks) == 3:
                i = int(toks[1]); d = int(toks[2])
                if not (0 <= i < len(fighters) and 0 <= d < 4):
                    return
                f = fighters[i]
                dx, dy = dirs[d]
                nx, ny = f[0] + dx, f[1] + dy
                if not (0 <= nx < n and 0 <= ny < m):
                    return
                for b in red:
                    if b[0] == nx and b[1] == ny and not b[7]:
                        return
                if f[2] >= 1:
                    f[2] -= 1
                    f[0] = nx; f[1] = ny
            elif op == "fuel" and len(toks) == 3:
                i = int(toks[1]); cnt = int(toks[2])
                if not (0 <= i < len(fighters)) or cnt < 0:
                    return
                f = fighters[i]
                b = bmap.get((f[0], f[1]))
                if b is None:
                    return
                z = min(cnt, b[2], f[4] - f[2])
                if z > 0:
                    b[2] -= z; f[2] += z
            elif op == "missile" and len(toks) == 3:
                i = int(toks[1]); cnt = int(toks[2])
                if not (0 <= i < len(fighters)) or cnt < 0:
                    return
                f = fighters[i]
                b = bmap.get((f[0], f[1]))
                if b is None:
                    return
                z = min(cnt, b[3], f[5] - f[3])
                if z > 0:
                    b[3] -= z; f[3] += z
            elif op == "attack" and len(toks) == 4:
                i = int(toks[1]); d = int(toks[2]); cnt = int(toks[3])
                if not (0 <= i < len(fighters) and 0 <= d < 4) or cnt <= 0:
                    return
                f = fighters[i]
                if cnt > f[3]:
                    return
                dx, dy = dirs[d]
                nx, ny = f[0] + dx, f[1] + dy
                for b in red:
                    if b[0] == nx and b[1] == ny and not b[7]:
                        f[3] -= cnt
                        b[6] += cnt
                        if b[6] >= b[4]:
                            b[7] = True
                            value += b[5]
                        return
        except Exception:
            return

    pending = []
    for line in lines:
        toks = line.split()
        if not toks:
            continue
        if toks[0] == "OK" and len(toks) == 1:
            for command in pending:
                run_command(command)
            pending.clear()
            frames += 1
            if frames >= 15000:
                break
        else:
            pending.append(toks)

    if W <= 0:
        print("POINTS 0")
        return
    low = 100.0 * value / W
    if low <= 60.0:
        score = max(0.0, low)
    else:
        score = min(100.0, 60.0 + math.log(value / (0.6 * W)))
    print("POINTS %.10f" % score)


if __name__ == "__main__":
    main()
