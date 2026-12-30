import math
import os
import sys


class Invalid(Exception):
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
                    raise Invalid


def next_integer(generator, low, high):
    try:
        token = next(generator)
    except StopIteration:
        raise Invalid
    try:
        value = int(token)
    except ValueError:
        raise Invalid
    if value < low or value > high:
        raise Invalid
    return value


def main():
    if len(sys.argv) != 4:
        print("POINTS 0")
        return
    try:
        with open(sys.argv[1], "r") as stream:
            generator = tokens(stream)
            n = next_integer(generator, 1, 200000)
            permutation = [next_integer(generator, 0, n - 1) for _ in range(n)]
            if len(set(permutation)) != n:
                raise Invalid
            m = next_integer(generator, 1, 600000)
            jerry = []
            for _ in range(m):
                first = next_integer(generator, 0, n - 1)
                second = next_integer(generator, 0, n - 1)
                jerry.append((first, second))
        with open(sys.argv[2], "r") as stream:
            generator = tokens(stream)
            rounds = next_integer(generator, 0, m)
            if rounds > len(jerry):
                raise Invalid
            array = permutation[:]
            distance = 0
            for index in range(rounds):
                first, second = jerry[index]
                array[first], array[second] = array[second], array[first]
                first = next_integer(generator, 0, n - 1)
                second = next_integer(generator, 0, n - 1)
                array[first], array[second] = array[second], array[first]
                distance += abs(first - second)
            claimed_value = next_integer(generator, 0, 10**18)
            try:
                next(generator)
            except StopIteration:
                pass
            else:
                raise Invalid
        if array != list(range(n)) or claimed_value != rounds * distance:
            raise Invalid
        reference_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ref", os.path.basename(sys.argv[1])[:-3] + ".ref")
        with open(reference_path, "r") as stream:
            parts = stream.read().split()
        if len(parts) != 2:
            raise Invalid
        baseline, target = map(float, parts)
        if not (baseline > target >= 0):
            raise Invalid
        if rounds == 0 and distance == 0:
            points = 100.0
        else:
            value = float(rounds * distance)
            low = 60.0 * max(0.0, (baseline - value) / (baseline - target))
            if low <= 60.0:
                points = low
            else:
                points = min(100.0, 60.0 + math.log(target / value))
        points = max(0.0, min(100.0, points))
        print(f"POINTS {points:.12f}")
    except (OSError, Invalid, ValueError):
        print("POINTS 0")


if __name__ == "__main__":
    main()
