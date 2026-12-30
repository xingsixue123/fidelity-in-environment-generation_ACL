#!/usr/bin/env python3
import math
import sys


def main():
    with open(sys.argv[1], "rb") as file:
        data = file.read().split()
    at = 0
    scenarios = int(data[at]); at += 1
    if scenarios != 1:
        raise ValueError("this checker expects one scenario per official input")
    n, m = int(data[at]), int(data[at + 1]); at += 2
    edges = set()
    for _ in range(m):
        a, b = int(data[at]), int(data[at + 1]); at += 2
        edges.add((a, b)); edges.add((b, a))
    with open(sys.argv[2], "rb") as file:
        raw = file.read(2_000_001)
    if len(raw) > 2_000_000:
        raise ValueError("output too large")
    tokens = raw.split()
    if not tokens:
        raise ValueError("empty output")
    k = int(tokens[0])
    if k < 1 or k > 240 or len(tokens) != 1 + k * k:
        raise ValueError("invalid map dimensions or token count")
    colors = [int(value) for value in tokens[1:]]
    if any(value < 1 or value > n for value in colors) or set(colors) != set(range(1, n + 1)):
        raise ValueError("invalid or missing colors")
    present = set()
    for row in range(k):
        for col in range(k):
            a = colors[row * k + col]
            for dr, dc in ((1, 0), (0, 1)):
                rr, cc = row + dr, col + dc
                if rr < k and cc < k:
                    b = colors[rr * k + cc]
                    if a != b:
                        if (a, b) not in edges:
                            raise ValueError("map has a non-edge adjacency")
                        present.add((a, b)); present.add((b, a))
    if present != edges:
        raise ValueError("not every country adjacency occurs")
    low = 60.0 * max(0.0, (6.0 - k / n) / 4.5)
    points = low if low <= 60.0 else min(100.0, 60.0 + math.log(1.5 * n / k))
    print(f"POINTS {points:.12g}")


try:
    main()
except Exception as error:
    print(str(error), file=sys.stderr)
    print("POINTS 0")
