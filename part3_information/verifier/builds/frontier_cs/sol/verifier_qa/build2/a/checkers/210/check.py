#!/usr/bin/env python3
import math
import os
import sys


def check():
    with open(sys.argv[1]) as f:
        n, m = map(int, f.readline().split())
        grid = [f.readline().strip() for _ in range(n)]
        blue = {}
        nb = int(f.readline())
        for _ in range(nb):
            x, y = map(int, f.readline().split())
            g, c, d, v = map(int, f.readline().split())
            blue[x,y] = [g,c]
        red = {}
        nr = int(f.readline())
        for _ in range(nr):
            x, y = map(int, f.readline().split())
            g, c, d, v = map(int, f.readline().split())
            red[x,y] = [d,v,d == 0]
        k = int(f.readline())
        fighters = []
        for _ in range(k):
            x,y,G,C = map(int, f.readline().split())
            fighters.append([x,y,G,C,0,0])
    W = sum(v for d,v,dead in red.values())
    V = 0
    moves = ((-1,0),(1,0),(0,-1),(0,1))
    moved = [False]*k
    frames = 0
    path = sys.argv[2]
    if os.path.getsize(path) > 50_000_000:
        return 0.0
    with open(path, 'rb') as f:
        for raw in f:
            if frames == 15000:
                if raw.strip():
                    return 0.0
                continue
            if len(raw) > 5000:
                continue
            try:
                z = raw.decode('ascii').split()
            except UnicodeDecodeError:
                continue
            if z == ['OK']:
                frames += 1
                moved = [False]*k
                continue
            if not z or z[0] not in ('move','attack','fuel','missile'):
                continue
            cmd = z[0]
            if len(z) != (4 if cmd == 'attack' else 3):
                continue
            try:
                vals = list(map(int,z[1:]))
            except ValueError:
                continue
            idx = vals[0]
            if not 0 <= idx < k:
                continue
            ftr = fighters[idx]
            if cmd == 'move':
                direction = vals[1]
                if not 0 <= direction < 4 or moved[idx] or ftr[4] < 1:
                    continue
                dx,dy = moves[direction]
                x,y = ftr[0]+dx,ftr[1]+dy
                if not (0 <= x < n and 0 <= y < m):
                    continue
                if (x,y) in red and not red[x,y][2]:
                    continue
                ftr[0],ftr[1] = x,y
                ftr[4] -= 1
                moved[idx] = True
            elif cmd == 'attack':
                direction,count = vals[1:]
                if not 0 <= direction < 4 or count <= 0 or count > ftr[5]:
                    continue
                dx,dy = moves[direction]
                target = red.get((ftr[0]+dx,ftr[1]+dy))
                if target is None or target[2]:
                    continue
                ftr[5] -= count
                target[0] -= count
                if target[0] <= 0:
                    target[2] = True
                    V += target[1]
            else:
                count = vals[1]
                base = blue.get((ftr[0],ftr[1]))
                if base is None or count <= 0:
                    continue
                if cmd == 'fuel':
                    if count <= base[0] and count <= ftr[2]-ftr[4]:
                        base[0] -= count
                        ftr[4] += count
                else:
                    if count <= base[1] and count <= ftr[3]-ftr[5]:
                        base[1] -= count
                        ftr[5] += count
    low = 100*V/W if W else 0
    return max(0,low) if low <= 60 else min(100,60+math.log(V/(.6*W)))


try:
    score = check()
except (ValueError, IndexError, OverflowError, OSError):
    score = 0
print(f'POINTS {score:.12f}')
