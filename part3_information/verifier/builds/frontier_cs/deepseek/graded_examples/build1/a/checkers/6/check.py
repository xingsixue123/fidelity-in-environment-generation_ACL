#!/usr/bin/env python3
import sys
import math


def formula(k, n):
    if k <= 0:
        return 0.0
    a = 1.5 * n
    low = 60.0 * max(0.0, (6.0 - k / n) / 4.5)
    if low <= 60.0:
        return max(0.0, low)
    return min(100.0, 60.0 + math.log(a / k))


def main():
    if len(sys.argv) != 4:
        print("POINTS 0")
        return
    try:
        inp = open(sys.argv[1], "r", errors="replace").read().split()
        out_lines = open(sys.argv[2], "r", errors="replace").read().splitlines()
    except Exception:
        print("POINTS 0")
        return
    try:
        it = iter(inp)
        t = int(next(it))
        scenarios = []
        for _ in range(t):
            n = int(next(it)); m = int(next(it))
            edges = set()
            for _ in range(m):
                a = int(next(it)); b = int(next(it))
                if not (1 <= a <= n and 1 <= b <= n) or a == b:
                    raise ValueError
                edges.add((min(a, b), max(a, b)))
            scenarios.append((n, edges))
    except Exception:
        print("POINTS 0")
        return

    pos = 0
    total = 0.0
    try:
        for n, edges in scenarios:
            while pos < len(out_lines) and out_lines[pos].strip() == "":
                pos += 1
            if pos >= len(out_lines):
                raise ValueError
            k = int(out_lines[pos].strip())
            pos += 1
            if not (1 <= k <= 240):
                raise ValueError
            if pos >= len(out_lines):
                raise ValueError
            q = [int(x) for x in out_lines[pos].split()]
            pos += 1
            if len(q) != k or any(v != k for v in q):
                raise ValueError
            grid = []
            for _ in range(k):
                if pos >= len(out_lines):
                    raise ValueError
                row = [int(x) for x in out_lines[pos].split()]
                pos += 1
                if len(row) != k:
                    raise ValueError
                grid.append(row)
            for row in grid:
                for c in row:
                    if not (1 <= c <= n):
                        raise ValueError
            seen_colors = set()
            for row in grid:
                seen_colors.update(row)
            if len(seen_colors) != n:
                raise ValueError

            # All differing adjacent cells must be listed country pairs.
            for r in range(k):
                for c in range(k):
                    v = grid[r][c]
                    if r + 1 < k:
                        w = grid[r + 1][c]
                        if v != w and (min(v, w), max(v, w)) not in edges:
                            raise ValueError
                    if c + 1 < k:
                        w = grid[r][c + 1]
                        if v != w and (min(v, w), max(v, w)) not in edges:
                            raise ValueError

            # Every listed country pair must touch somewhere.
            found = set()
            for r in range(k):
                for c in range(k):
                    v = grid[r][c]
                    if r + 1 < k:
                        w = grid[r + 1][c]
                        if v != w:
                            found.add((min(v, w), max(v, w)))
                    if c + 1 < k:
                        w = grid[r][c + 1]
                        if v != w:
                            found.add((min(v, w), max(v, w)))
            if not edges.issubset(found):
                raise ValueError

            total += formula(k, n)
    except Exception:
        print("POINTS 0")
        return

    while pos < len(out_lines) and out_lines[pos].strip() == "":
        pos += 1
    if pos != len(out_lines):
        print("POINTS 0")
        return
    print("POINTS %.10f" % (total / t))


if __name__ == "__main__":
    main()
