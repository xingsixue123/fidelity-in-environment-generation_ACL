import collections
import math
import resource
import sys


def fail():
    print("POINTS 0")
    raise SystemExit


def main():
    resource.setrlimit(resource.RLIMIT_CPU, (8, 8))
    resource.setrlimit(resource.RLIMIT_AS, (240 * 1024 * 1024, 240 * 1024 * 1024))
    try:
        inp = open(sys.argv[1]).read().split()
        n, m = map(int, inp[:2])
        grid = inp[2:2 + n]
        sr, sc, er, ec = (int(x) - 1 for x in inp[2 + n:6 + n])
        blanks = {(r, c) for r in range(n) for c in range(m) if grid[r][c] == "1"}
        start = (sr, sc)
        reached = {start}
        queue = collections.deque([start])
        while queue:
            r, c = queue.popleft()
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                p = (r + dr, c + dc)
                if p in blanks and p not in reached:
                    reached.add(p)
                    queue.append(p)
        possible = reached == blanks
        raw = open(sys.argv[2], "r").read(1_000_100)
        tokens = raw.split()
        if len(tokens) > 1:
            fail()
        if tokens and tokens[0] == "-1":
            print("POINTS", 100 if not possible else 0)
            return
        if not possible:
            fail()
        walk = tokens[0] if tokens else ""
        if len(walk) > 1_000_000 or any(ch not in "LRUD" for ch in walk):
            fail()
        if walk != walk[::-1]:
            fail()
        r, c = start
        visited = {start}
        moves = {"L": (0, -1), "R": (0, 1), "U": (-1, 0), "D": (1, 0)}
        for ch in walk:
            dr, dc = moves[ch]
            p = (r + dr, c + dc)
            if p in blanks:
                r, c = p
            visited.add((r, c))
        if visited != blanks or (r, c) != (er, ec):
            fail()
        x = len(walk)
        if x == 0:
            score = 100.0
        else:
            reference = 12 * len(blanks) * max(n, m)
            lower = 60.0 * max(0.0, 2.0 - x / reference)
            score = lower if lower <= 60.0 else min(100.0, 60.0 + math.log(reference / x))
        print("POINTS", score)
    except (ValueError, IndexError, OSError, OverflowError):
        fail()


if __name__ == "__main__":
    main()
