import math
import sys


def reference_upper(n, m):
    return min(int(n * math.sqrt(m) + m), int(m * math.sqrt(n) + n), n * m)


def main():
    if len(sys.argv) != 4:
        print("POINTS 0")
        return
    try:
        with open(sys.argv[1], "r") as stream:
            tokens = stream.read().split()
        if len(tokens) != 2:
            print("POINTS 0")
            return
        n, m = map(int, tokens)
        if n < 1 or m < 1 or n * m > 100000:
            print("POINTS 0")
            return
        with open(sys.argv[2], "r") as stream:
            tokens = stream.read().split()
        if not tokens:
            print("POINTS 0")
            return
        k = int(tokens[0])
        if k < 1 or k > n * m or len(tokens) != 1 + 2 * k:
            print("POINTS 0")
            return
        values = list(map(int, tokens[1:]))
        selected = set()
        seen_pairs = set()
        pair_rows = {}
        row_counts = [0] * (n + 1)
        column_counts = [0] * (m + 1)
        for index in range(k):
            r, c = values[2 * index], values[2 * index + 1]
            if r < 1 or r > n or c < 1 or c > m or (r, c) in selected:
                print("POINTS 0")
                return
            selected.add((r, c))
            row_counts[r] += 1
            column_counts[c] += 1
        for count in row_counts:
            if count * (count - 1) // 2 > m:
                print("POINTS 0")
                return
        for count in column_counts:
            if count * (count - 1) // 2 > n:
                print("POINTS 0")
                return
        for row in range(1, n + 1):
            if row_counts[row] < 2:
                continue
            columns = sorted(c for r, c in selected if r == row)
            for first in range(len(columns)):
                for second in range(first + 1, len(columns)):
                    pair = (columns[first], columns[second])
                    if pair in seen_pairs and pair in pair_rows:
                        if row in pair_rows[pair]:
                            print("POINTS 0")
                            return
                        pair_rows[pair].add(row)
                    else:
                        seen_pairs.add(pair)
                        pair_rows[pair] = {row}
        upper = reference_upper(n, m)
        if upper <= 0:
            print("POINTS 0")
            return
        linear = 100.0 * min(1.0, max(0.0, k / (1.5 * upper)))
        if linear <= 60.0:
            points = linear
        else:
            points = min(100.0, 60.0 + math.log(k / (0.9 * upper)))
        points = max(0.0, min(100.0, points))
        print(f"POINTS {points:.12f}")
    except (OSError, ValueError):
        print("POINTS 0")


if __name__ == "__main__":
    main()
