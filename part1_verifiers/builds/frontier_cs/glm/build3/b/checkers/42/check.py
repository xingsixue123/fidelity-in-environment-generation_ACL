import math
import os
import sys


class Invalid(Exception):
    pass


def square_corners(x, y, angle):
    radians = math.radians(angle)
    cosine = math.cos(radians)
    sine = math.sin(radians)
    return [
        (x + 0.5 * cosine - 0.5 * sine, y + 0.5 * sine + 0.5 * cosine),
        (x - 0.5 * cosine - 0.5 * sine, y - 0.5 * sine + 0.5 * cosine),
        (x - 0.5 * cosine + 0.5 * sine, y - 0.5 * sine - 0.5 * cosine),
        (x + 0.5 * cosine + 0.5 * sine, y + 0.5 * sine - 0.5 * cosine),
    ]


def intervals_separation(a, b, normal):
    a0 = a[0][0] * normal[0] + a[0][1] * normal[1]
    a1 = a1 = a[1][0] * normal[0] + a[1][1] * normal[1]
    a2 = a[2][0] * normal[0] + a[2][1] * normal[1]
    a3 = a[3][0] * normal[0] + a[3][1] * normal[1]
    b0 = b[0][0] * normal[0] + b[0][1] * normal[1]
    b1 = b[1][0] * normal[0] + b[1][1] * normal[1]
    b2 = b[2][0] * normal[0] + b[2][1] * normal[1]
    b3 = b[3][0] * normal[0] + b[3][1] * normal[1]
    amin, amax = min(a0, a1, a2, a3), max(a0, a1, a2, a3)
    bmin, bmax = min(b0, b1, b2, b3), max(b0, b1, b2, b3)
    return max(amin - bmax, bmin - amax)


def overlap_depth(a, b):
    axes = [
        (a[1][0] - a[0][0], a[1][1] - a[0][1]),
        (a[2][0] - a[1][0], a[2][1] - a[1][1]),
        (b[1][0] - b[0][0], b[1][1] - b[0][1]),
        (b[2][0] - b[1][0], b[2][1] - b[1][1]),
    ]
    worst = -10.0
    for axis in axes:
        length = math.hypot(axis[0], axis[1])
        if length == 0:
            return 1.0
        normal = (axis[0] / length, axis[1] / length)
        worst = max(worst, intervals_separation(a, b, normal))
    return worst


def comparison_side(n):
    if n <= 100:
        return float(math.ceil(math.sqrt(n)))
    return 2.0 * comparison_side((n + 3) // 4)


def parse_float(token):
    if not token or any(char not in "+-0123456789.eE" for char in token):
        raise Invalid
    value = float(token)
    if not math.isfinite(value):
        raise Invalid
    return value


def tokens(stream, max_length=24):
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


def main():
    if len(sys.argv) != 4:
        print("POINTS 0")
        return
    epsilon = 1e-7
    try:
        with open(sys.argv[1], "r") as stream:
            n = int(stream.read().strip())
        if n < 1 or n > 100000:
            raise Invalid
        with open(sys.argv[2], "r") as stream:
            generator = tokens(stream)
            claimed = parse_float(next_token(generator))
            if claimed <= 0:
                raise Invalid
            squares = []
            cells = {}
            for index in range(n):
                x = parse_float(next_token(generator))
                y = parse_float(next_token(generator))
                angle = parse_float(next_token(generator))
                if not (-epsilon <= x <= claimed + epsilon and -epsilon <= y <= claimed + epsilon and 0.0 <= angle < 180.0):
                    raise Invalid
                corners = square_corners(x, y, angle)
                if min(corner[0] for corner in corners) < -epsilon or max(corner[0] for corner in corners) > claimed + epsilon:
                    raise Invalid
                if min(corner[1] for corner in corners) < -epsilon or max(corner[1] for corner in corners) > claimed + epsilon:
                    raise Invalid
                key = (int(math.floor(x)), int(math.floor(y)))
                squares.append(corners)
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        for other_index in cells.get((key[0] + dx, key[1] + dy), ()):
                            if overlap_depth(squares[index], squares[other_index]) < -epsilon:
                                raise Invalid
                cells.setdefault(key, []).append(index)
            try:
                next(generator)
            except StopIteration:
                pass
            else:
                raise Invalid
        if n == int(math.isqrt(n)) ** 2:
            points = 100.0 if claimed <= math.sqrt(n) + 1e-12 else 0.0
        else:
            reference = comparison_side(n)
            linear = 60.0 * reference / claimed
            if linear <= 60.0:
                points = linear
            else:
                points = min(100.0, 60.0 + math.log(reference / claimed))
        points = max(0.0, min(100.0, points))
        print(f"POINTS {points:.12f}")
    except (OSError, Invalid, ValueError, OverflowError):
        print("POINTS 0")


if __name__ == "__main__":
    main()
