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
        data = open(sys.argv[1], "r").read().split()
        pos = 0
        scenarios = int(data[pos]); pos += 1
        cases = []
        for _ in range(scenarios):
            n, m = map(int, data[pos:pos + 2]); pos += 2
            edges = []
            for _ in range(m):
                a, b = map(int, data[pos:pos + 2]); pos += 2
                edges.append((a, b))
            cases.append((n, edges))
        tokens = open(sys.argv[2], "r").read(2_000_000).split()
        at = 0
        scores = []
        for n, edges in cases:
            k = int(tokens[at]); at += 1
            if not 1 <= k <= 240:
                fail()
            if at + k > len(tokens):
                fail()
            widths = list(map(int, tokens[at:at + k])); at += k
            if any(width != k for width in widths):
                fail()
            grid = []
            for _ in range(k):
                if at + k > len(tokens):
                    fail()
                row = list(map(int, tokens[at:at + k])); at += k
                if any(color < 1 or color > n for color in row):
                    fail()
                grid.append(row)
            required = {tuple(sorted(edge)) for edge in edges}
            seen_colors = set()
            seen_edges = set()
            for r in range(k):
                for c in range(k):
                    seen_colors.add(grid[r][c])
                    if r + 1 < k and grid[r][c] != grid[r + 1][c]:
                        seen_edges.add(tuple(sorted((grid[r][c], grid[r + 1][c]))))
                    if c + 1 < k and grid[r][c] != grid[r][c + 1]:
                        seen_edges.add(tuple(sorted((grid[r][c], grid[r][c + 1]))))
            if len(seen_colors) != n or seen_edges != required:
                fail()
            lower = 60.0 * max(0.0, (6.0 - k / n) / 4.5)
            if lower <= 60.0:
                score = lower
            else:
                score = min(100.0, 60.0 + math.log((1.5 * n) / k))
            scores.append(score)
        if at != len(tokens):
            fail()
        print("POINTS", sum(scores) / len(scores))
    except (ValueError, IndexError, OSError, OverflowError):
        fail()


if __name__ == "__main__":
    main()
