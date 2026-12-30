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
        n = int(open(sys.argv[1]).read().strip())
        tokens = open(sys.argv[2]).read(4_000_000).split()
        if len(tokens) != 1 + 3 * n:
            fail()
        values = list(map(float, tokens))
        if not all(math.isfinite(value) for value in values):
            fail()
        claimed = values[0]
        if claimed < 0:
            fail()
        points = []
        for i in range(n):
            x, y, z = values[1 + 3 * i:4 + 3 * i]
            norm = x * x + y * y + z * z
            if norm > 1.0 + 1e-9 * max(1.0, abs(norm)):
                fail()
            points.append((x, y, z))
        best = float("inf")
        for i in range(n):
            xi, yi, zi = points[i]
            for j in range(i):
                xj, yj, zj = points[j]
                dx, dy, dz = xi - xj, yi - yj, zi - zj
                best = min(best, dx * dx + dy * dy + dz * dz)
        actual = math.sqrt(best)
        if abs(claimed - actual) > 1e-6 * max(1.0, abs(actual), abs(claimed)):
            fail()
        reference = float(open(sys.argv[3]).read().strip())
        if not math.isfinite(reference) or reference <= 0:
            fail()
        low = 60.0 * claimed / reference
        score = low if low <= 60.0 else min(100.0, 60.0 + math.log(claimed / reference)) if claimed > 0 else 0.0
        print("POINTS", score)
    except (ValueError, IndexError, OSError, OverflowError):
        fail()


if __name__ == "__main__":
    main()
