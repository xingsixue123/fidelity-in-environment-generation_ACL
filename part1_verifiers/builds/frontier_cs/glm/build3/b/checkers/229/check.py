import bisect
import math
import sys


def lis_length(values):
    tails = []
    for value in values:
        position = bisect.bisect_left(tails, value)
        if position == len(tails):
            tails.append(value)
        else:
            tails[position] = value
    return len(tails)


def main():
    if len(sys.argv) != 4:
        print("POINTS 0")
        return
    try:
        with open(sys.argv[1], "r") as stream:
            tokens = stream.read().split()
        if len(tokens) < 2:
            print("POINTS 0")
            return
        n, limit = map(int, tokens[:2])
        temperatures = list(map(int, tokens[2:]))
        if n < 1 or n > 200000 or limit < 0 or limit > 10**9 or len(temperatures) != n:
            print("POINTS 0")
            return
        with open(sys.argv[2], "r") as stream:
            tokens = stream.read().split()
        if len(tokens) != 32:
            print("POINTS 0")
            return
        claimed = int(tokens[0])
        modifications = []
        for index in range(10):
            left, right, delta = map(int, tokens[1 + 3 * index:4 + 3 * index])
            if left < 1 or right < left or right > n or delta < -limit or delta > limit:
                print("POINTS 0")
                return
            modifications.append((left, right, delta))
        changed = temperatures[:]
        difference = [0] * (n + 2)
        for left, right, delta in modifications:
            difference[left] += delta
            difference[right + 1] -= delta
        current = 0
        for index in range(n):
            current += difference[index + 1]
            changed[index] += current
        length = lis_length(changed)
        if length != claimed:
            print("POINTS 0")
            return
        points = 100.0 * length / n
        if points > 60.0:
            points = min(100.0, 60.0 + math.log(length / (0.6 * n)))
        points = max(0.0, min(100.0, points))
        print(f"POINTS {points:.12f}")
    except (OSError, ValueError):
        print("POINTS 0")


if __name__ == "__main__":
    main()
