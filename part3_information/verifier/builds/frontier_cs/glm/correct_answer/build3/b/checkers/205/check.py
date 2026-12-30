import math
import sys


def read_tokens(path):
    with open(path, "r") as stream:
        return stream.read().split()


def parse_valid_sequence(text):
    depth = 0
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        else:
            return None
        if depth < 0:
            return None
    return text if depth == 0 else None


def try_apply(sequence, operation, position):
    if operation < 1 or operation > 6 or position < 0 or position > len(sequence):
        return None
    if operation == 5:
        return sequence[:position] + "()" + sequence[position:]
    if operation == 6:
        if position + 2 > len(sequence) or sequence[position:position + 2] != "()":
            return None
        return sequence[:position] + sequence[position + 2:]

    for split1 in range(position, len(sequence) + 1):
        first = parse_valid_sequence(sequence[position:split1])
        if first is None:
            continue
        inner_start = position + 1
        if inner_start >= split1 - 1:
            continue
        for split2 in range(inner_start + 1, split1):
            a = parse_valid_sequence(sequence[inner_start:split2])
            if a is None:
                continue
            rest = sequence[split2:split1 - 1]
            if not rest.startswith("("):
                continue
            for split3 in range(split2 + 1, split1 - 1):
                b = parse_valid_sequence(rest[1:split3 - split2])
                if b is None:
                    continue
                c_start = split3 + 1
                c = parse_valid_sequence(sequence[c_start:split1 - 1])
                if c is None:
                    continue
                before = sequence[:position]
                after = sequence[split1:]
                if operation == 1:
                    return before + "((" + a + ")" + b + ")" + c + after
                if operation == 2:
                    return before + "(" + a + ")(" + b + ")" + c + after
                if operation == 3:
                    return before + "(" + a + ")(" + b + ")" + c + after
                if operation == 4:
                    return before + "((" + a + ")" + b + ")" + c + after
    return None


def main():
    try:
        input_tokens = read_tokens(sys.argv[1])
        output_tokens = read_tokens(sys.argv[2])
        with open(sys.argv[3]) as stream:
            reference_tokens = stream.read().split()
        if len(input_tokens) < 2:
            print("POINTS 0")
            return
        n = int(input_tokens[0])
        source = input_tokens[1]
        target = input_tokens[2]
        if len(input_tokens) != 3 or n < 1 or len(source) != 2 * n or len(target) != 2 * n:
            print("POINTS 0")
            return
        if parse_valid_sequence(source) is None or parse_valid_sequence(target) is None:
            print("POINTS 0")
            return
        if len(output_tokens) < 1:
            print("POINTS 0")
            return
        operation_count = int(output_tokens[0])
        if operation_count < 0 or operation_count > 3 * n or len(output_tokens) != 1 + 2 * operation_count:
            print("POINTS 0")
            return

        current = source
        special_uses = {5: 0, 6: 0}
        cursor = 1
        for _ in range(operation_count):
            operation = int(output_tokens[cursor])
            position = int(output_tokens[cursor + 1])
            cursor += 2
            if operation not in special_uses:
                print("POINTS 0")
                return
            special_uses[operation] += 1
            if special_uses[operation] > 2:
                print("POINTS 0")
                return
            current = try_apply(current, operation, position)
            if current is None:
                print("POINTS 0")
                return
        if current != target:
            print("POINTS 0")
            return

        reference = 1.9 * n
        if operation_count == 0:
            points = 100.0
        else:
            low = 60.0 * max(0.0, (3.0 * n - operation_count) / (1.1 * n))
            if low <= 60.0:
                points = max(0.0, low)
            else:
                points = min(100.0, 60.0 + math.log(reference / operation_count))
        print(f"POINTS {points:.12f}")
    except Exception:
        print("POINTS 0")


if __name__ == "__main__":
    main()
