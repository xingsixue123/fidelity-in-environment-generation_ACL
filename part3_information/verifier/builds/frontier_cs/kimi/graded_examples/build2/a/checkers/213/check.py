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
        sequence = data[1:]
        tokens = open(sys.argv[2]).read(8_000_000).split()
        if len(tokens) < 2:
            fail()
        width, m = map(int, tokens[:2])
        if not 1 <= width <= n or not 0 <= m <= 230 * n or len(tokens) != 2 + 3 * m:
            fail()
        at = 2
        for _ in range(m):
            left, right, direction = map(int, tokens[at:at + 3]); at += 3
            if left < 1 or right > n or right - left + 1 != width or direction not in (0, 1):
                fail()
            left -= 1
            segment = sequence[left:right]
            if direction == 0:
                segment = segment[1:] + segment[:1]
            else:
                segment = segment[-1:] + segment[:-1]
            sequence[left:right] = segment
        if sequence != list(range(1, n + 1)):
            fail()
        if m == 0:
            score = 100.0
        else:
            low = 60.0 * max(0.0, (230 * n - m) / (207 * n))
            score = low if low <= 60.0 else min(100.0, 60.0 + math.log(23 * n / m))
        print("POINTS", score)
    except (ValueError, IndexError, OSError, OverflowError):
        fail()


if __name__ == "__main__":
    main()
