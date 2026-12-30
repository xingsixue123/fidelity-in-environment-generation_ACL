import math
import os
import sys


class ParseError(Exception):
    pass


def tokens(stream, max_length=7):
    current = ""
    while True:
        chunk = stream.read(65536)
        if not chunk:
            if current:
                yield current
            return
        for char in chunk:
            if char.isspace():
                if current:
                    yield current
                    current = ""
            else:
                current += char
                if len(current) > max_length:
                    raise ParseError


def next_integer(generator, low, high, max_length=7):
    try:
        token = next(generator)
    except StopIteration:
        raise ParseError
    try:
        value = int(token)
    except ValueError:
        raise ParseError
    if value < low or value > high:
        raise ParseError
    return value


def main():
    if len(sys.argv) != 4:
        print("POINTS 0")
        return
    try:
        with open(sys.argv[1], "r") as stream:
            generator = tokens(stream)
            n = next_integer(generator, 2, 10000)
            m = next_integer(generator, 1, 500000)
            adjacency = [[] for _ in range(n + 1)]
            for _ in range(m):
                u = next_integer(generator, 1, n)
                v = next_integer(generator, 1, n)
                if u == v:
                    raise ParseError
                adjacency[u].append(v)
                adjacency[v].append(u)
        with open(sys.argv[2], "r") as stream:
            generator = tokens(stream, max_length=2)
            selected = bytearray(n + 1)
            for i in range(1, n + 1):
                value = next_integer(generator, 0, 1, max_length=2)
                selected[i] = value
            try:
                next(generator)
            except StopIteration:
                pass
            else:
                raise ParseError
    except (OSError, ParseError, ValueError):
        print("POINTS 0")
        return
    for u in range(1, n + 1):
        if selected[u]:
            for v in adjacency[u]:
                if selected[v]:
                    print("POINTS 0")
                    return
    submitted = sum(selected[1:])
    reference_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ref", os.path.basename(sys.argv[1])[:-3] + ".ref")
    try:
        with open(reference_path) as stream:
            reference = int(stream.read().strip())
    except (OSError, ValueError):
        reference = 1
    if reference <= 0:
        reference = 1
    points = 60.0 * submitted / reference
    if points > 60.0:
        points = min(100.0, 60.0 + math.log(submitted / reference))
    points = max(0.0, min(100.0, points))
    print(f"POINTS {points:.12f}")


if __name__ == "__main__":
    main()
