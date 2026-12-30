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
        data = list(map(int, open(sys.argv[1]).read().split()))
        n = data[0]
        permutation = data[1:]
        tokens = open(sys.argv[2]).read(1_000_000).split()
        if not tokens:
            fail()
        m = int(tokens[0])
        if not 0 <= m <= 4 * n or len(tokens) != 1 + 2 * m:
            fail()
        at = 1
        for _ in range(m):
            x, y = map(int, tokens[at:at + 2]); at += 2
            if x <= 0 or y <= 0 or x + y >= n:
                fail()
            permutation = permutation[n - y:] + permutation[x:n - y] + permutation[:x]
        if permutation != list(range(1, n + 1)):
            fail()
        if m == 0:
            score = 100.0
        else:
            reference = 2 * n + 1
            lower = 60.0 * max(0.0, (4 * n - m) / (2 * n - 1))
            score = lower if lower <= 60.0 else min(100.0, 60.0 + math.log(reference / m))
        print("POINTS", score)
    except (ValueError, IndexError, OSError, OverflowError):
        fail()


if __name__ == "__main__":
    main()
