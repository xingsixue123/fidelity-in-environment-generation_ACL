import os
import math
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


def next_token(generator):
    try:
        return next(generator)
    except StopIteration:
        raise Invalid


def next_integer(generator, low, high):
    token = next_token(generator)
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
            tokens_in = stream.read().split()
        if len(tokens_in) < 2 * int(tokens_in[0]) + 1:
            raise Invalid
        n = int(tokens_in[0])
        initial = list(map(int, tokens_in[1:1 + n]))
        target = list(map(int, tokens_in[1 + n:1 + 2 * n]))
        if n < 2 or n > 100 or len(initial) != n or len(target) != n:
            raise Invalid
        if any(value < 1 or value > 100 for value in initial + target):
            raise Invalid
        same = initial == target
        achievable = sum(initial) == sum(target)
        m_std = 0 if same else n
        with open(sys.argv[2], "r") as stream:
            generator = tokens(stream)
            choice = next_token(generator)
            if choice == "No":
                try:
                    next(generator)
                except StopIteration:
                    pass
                else:
                    raise Invalid
                print("POINTS 100" if not achievable else "POINTS 0")
                return
            if choice != "Yes" or not achievable:
                raise Invalid
            operations = next_integer(generator, 0, 1000000)
            if operations == 0:
                if not same:
                    raise Invalid
                print("POINTS 100")
                return
            if operations > 2 * m_std:
                print("POINTS 0")
                return
            current = initial[:]
            pairs = []
            for _ in range(operations):
                i = next_integer(generator, 1, n)
                j = next_integer(generator, 1, n)
                if i >= j:
                    raise Invalid
                pairs.append((i, j))
            try:
                next(generator)
            except StopIteration:
                pass
            else:
                raise Invalid
        for i, j in pairs:
            old_i = current[i - 1]
            current[i - 1] = current[j - 1] - 1
            current[j - 1] = old_i + 1
        if current != target:
            raise Invalid
        if same:
            print("POINTS 100")
        else:
            low = 60.0 * max(0.0, (2.0 * m_std - operations) / m_std)
            if low <= 60.0:
                points = low
            else:
                points = min(100.0, 60.0 + math.log(m_std / operations))
            points = max(0.0, min(100.0, points))
            print(f"POINTS {points:.12f}")
    except (OSError, Invalid, ValueError):
        print("POINTS 0")


if __name__ == "__main__":
    main()
