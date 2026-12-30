#!/usr/bin/env python3
import math
import sys


def main():
    with open(sys.argv[1], "rb") as file:
        data = file.read().split()
    n = int(data[0])
    original = [int(value) for value in data[1:1 + n]]
    with open(sys.argv[2], "rb") as file:
        output = file.read(2_000_001)
    if len(output) > 2_000_000:
        raise ValueError("output too large")
    tokens = output.split()
    if not tokens:
        raise ValueError("missing operation count")
    count = int(tokens[0])
    if count < 0 or count > 4 * n or len(tokens) != 1 + 2 * count:
        raise ValueError("bad operation count or token count")
    permutation = original[:]
    for index in range(count):
        x, y = int(tokens[1 + 2 * index]), int(tokens[2 + 2 * index])
        if x <= 0 or y <= 0 or x + y >= n:
            raise ValueError("invalid cut")
        permutation = permutation[-y:] + permutation[x:n - y] + permutation[:x]
    if n == 3:
        alternative = [original[2], original[1], original[0]]
        target = min(original, alternative)
    else:
        target = list(range(1, n + 1))
    if permutation != target:
        raise ValueError("not the lexicographically smallest reachable permutation")
    if count == 0:
        points = 100.0
    else:
        low = 60.0 * max(0.0, (4 * n - count) / (2 * n - 1))
        points = low if low <= 60.0 else min(100.0, 60.0 + math.log((2 * n + 1) / count))
    print(f"POINTS {points:.12g}")


try:
    main()
except Exception as error:
    print(str(error), file=sys.stderr)
    print("POINTS 0")
