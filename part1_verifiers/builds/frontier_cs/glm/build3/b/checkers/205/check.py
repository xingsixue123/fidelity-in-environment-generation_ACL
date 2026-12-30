import math
import sys


class Invalid(Exception):
    pass


def match_close(seq, start):
    if start >= len(seq) or seq[start] != "(":
        return -1
    depth = 0
    for pos in range(start, len(seq)):
        depth += 1 if seq[pos] == "(" else -1
        if depth == 0:
            return pos
    return -1


def components(seq, start, end):
    result = []
    pos = start
    while pos < end:
        piece_start = pos
        depth = 0
        while pos < end:
            depth += 1 if seq[pos] == "(" else -1
            pos += 1
            if depth == 0:
                break
        if depth != 0:
            return None
        result.append((piece_start, pos))
    return result


def is_valid_parentheses(seq):
    depth = 0
    for char in seq:
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
        else:
            return False
        if depth < 0:
            return False
    return depth == 0


def parse_and_apply(seq, op, x, insertions, removals):
    n = len(seq)
    if op in (1, 2, 3, 4):
        if x < 0 or x >= n or seq[x] != "(":
            raise Invalid
    if op == 1:
        outer_close = match_close(seq, x)
        inside = components(seq, x + 1, outer_close)
        if outer_close < 0 or inside is None or len(inside) < 2:
            raise Invalid
        first = inside[0]
        nested_close = match_close(seq, first[0])
        nested = components(seq, first[0] + 1, nested_close)
        if nested_close < 0 or nested is None or len(nested) < 2:
            raise Invalid
        a_start, a_end = nested[0]
        b_start, b_end = nested[1]
        c_start, c_end = inside[1]
        return seq[:x] + seq[a_start:a_end] + seq[b_start:b_end] + "(" + seq[c_start:c_end] + ")" + seq[outer_close + 1:]
    if op == 2:
        outer_close = match_close(seq, x)
        inside = components(seq, x + 1, outer_close)
        if outer_close < 0 or inside is None or len(inside) < 3:
            raise Invalid
        first_start, first_end = inside[0]
        second_start, second_end = inside[1]
        third_start, third_end = inside[2]
        if seq[first_start] != "(" or seq[second_start] != "(":
            raise Invalid
        return seq[:x] + seq[first_start:first_end] + seq[second_start + 1:second_end - 1] + "(" + seq[third_start:third_end] + ")" + seq[outer_close + 1:]
    if op == 3:
        for a_end in range(x + 1, n + 1):
            if not is_valid_parentheses(seq[x:a_end]):
                continue
            if a_end + 1 < n and seq[a_end] == "(" and seq[a_end + 1] == "(":
                u_close = match_close(seq, a_end)
                nested = components(seq, a_end + 1, u_close)
                if u_close >= 0 and nested:
                    b_start, b_end = nested[0]
                    c_start, c_end = a_end + 1, u_close
                    return seq[:x] + "(" + seq[x:a_end] + ")" + seq[b_start:b_end] + "(" + seq[c_start:c_end] + ")" + seq[u_close + 1:]
        raise Invalid
    if op == 4:
        first_close = match_close(seq, x)
        pieces = components(seq, x, n)
        if len(pieces) < 3 or pieces[0] != (x, first_close + 1):
            raise Invalid
        a_start, a_end = pieces[0]
        b_start, b_end = pieces[1]
        c_start, c_end = pieces[2]
        return seq[:x] + "(" + seq[a_start:a_end] + seq[b_start:b_end] + ")" + seq[c_start:c_end] + seq[c_end:]
    if op == 5:
        if insertions >= 2 or x < 0 or x > n:
            raise Invalid
        return seq[:x] + "()" + seq[x:]
    if op == 6:
        if removals >= 2 or x < 0 or x + 1 >= n or seq[x:x + 2] != "()":
            raise Invalid
        return seq[:x] + seq[x + 2:]
    raise Invalid


def main():
    if len(sys.argv) != 4:
        print("POINTS 0")
        return
    try:
        with open(sys.argv[1], "r") as stream:
            n = int(stream.readline().strip())
            s1 = stream.readline().strip()
            s2 = stream.readline().strip()
        if n < 1 or n > 100000 or len(s1) != 2 * n or len(s2) != 2 * n or not is_valid_parentheses(s1) or not is_valid_parentheses(s2):
            raise Invalid
        sequence = s1
        insertions = 0
        removals = 0
        with open(sys.argv[2], "r") as stream:
            count_line = stream.readline()
            if not count_line:
                raise Invalid
            operations = int(count_line.strip())
            if operations < 0 or operations > 3 * n:
                raise Invalid
            for _ in range(operations):
                parts = stream.readline().split()
                if len(parts) != 2:
                    raise Invalid
                op, position = int(parts[0]), int(parts[1])
                sequence = parse_and_apply(sequence, op, position, insertions, removals)
                if op == 5:
                    insertions += 1
                elif op == 6:
                    removals += 1
            if stream.read():
                raise Invalid
        if sequence != s2:
            raise Invalid
        if operations == 0:
            points = 100.0
        else:
            low = 60.0 * max(0.0, (3.0 * n - operations) / (1.1 * n))
            if low <= 60.0:
                points = low
            else:
                points = min(100.0, 60.0 + math.log((1.9 * n) / operations))
        points = max(0.0, min(100.0, points))
        print(f"POINTS {points:.12f}")
    except (OSError, ValueError, Invalid):
        print("POINTS 0")


if __name__ == "__main__":
    main()
