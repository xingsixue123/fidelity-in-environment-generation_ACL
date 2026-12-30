#!/usr/bin/env python3
import math
import sys


def points_for(length, b, n, m):
    if length == 0:
        return 100.0
    baseline = 12 * b * max(n, m)
    low = 60.0 * max(0.0, 2.0 - length / baseline)
    if low <= 60.0:
        return low
    return min(100.0, 60.0 + math.log(baseline / length))


def main():
    if len(sys.argv) != 4:
        raise ValueError("wrong checker arguments")
    with open(sys.argv[1], "rb") as file:
        tokens = file.read().split()
    n, m = int(tokens[0]), int(tokens[1])
    grid = [tokens[2 + i].decode("ascii") for i in range(n)]
    sr, sc, er, ec = [int(value) - 1 for value in tokens[2 + n:6 + n]]
    blanks = sum(row.count("1") for row in grid)

    with open(sys.argv[2], "rb") as file:
        raw = file.read(1_000_010)
    if len(raw) > 1_000_002:
        raise ValueError("output too long")
    if raw.endswith(b"\n"):
        raw = raw[:-1]
        if raw.endswith(b"\r"):
            raw = raw[:-1]
    if b"\n" in raw or b"\r" in raw:
        raise ValueError("output must be one line")
    if raw == b"-1":
        start = sr * m + sc
        seen = {start}
        stack = [start]
        while stack:
            cell = stack.pop()
            row, col = divmod(cell, m)
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                rr, cc = row + dr, col + dc
                if 0 <= rr < n and 0 <= cc < m and grid[rr][cc] == "1":
                    nxt = rr * m + cc
                    if nxt not in seen:
                        seen.add(nxt)
                        stack.append(nxt)
        if len(seen) != blanks or (er * m + ec) not in seen:
            print("POINTS 100")
            return
        raise ValueError("an impossibility claim is accepted only for a disconnected maze")

    try:
        moves = raw.decode("ascii")
    except UnicodeDecodeError as error:
        raise ValueError("non-ASCII move") from error
    if len(moves) > 1_000_000 or any(move not in "LRUD" for move in moves):
        raise ValueError("invalid move sequence")
    if moves != moves[::-1]:
        raise ValueError("not a palindrome")
    row, col = sr, sc
    visited = {(row, col)}
    for move in moves:
        dr, dc = {"L": (0, -1), "R": (0, 1), "U": (-1, 0), "D": (1, 0)}[move]
        rr, cc = row + dr, col + dc
        if 0 <= rr < n and 0 <= cc < m and grid[rr][cc] == "1":
            row, col = rr, cc
            visited.add((row, col))
    if (row, col) != (er, ec) or len(visited) != blanks:
        raise ValueError("walk does not meet its endpoint/coverage requirements")
    print(f"POINTS {points_for(len(moves), blanks, n, m):.12g}")


try:
    main()
except Exception as error:
    print(str(error), file=sys.stderr)
    print("POINTS 0")
