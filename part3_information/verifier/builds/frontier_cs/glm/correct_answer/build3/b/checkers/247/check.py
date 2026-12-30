import math
import sys


def read_tokens(path):
    with open(path, "r") as stream:
        return stream.read().split()


def main():
    try:
        if len(sys.argv) != 4:
            print("POINTS 0")
            return
        input_tokens = read_tokens(sys.argv[1])
        output_tokens = read_tokens(sys.argv[2])
        with open(sys.argv[3]) as stream:
            answer_tokens = stream.read().split()
        if len(input_tokens) < 1 or len(answer_tokens) < 1:
            print("POINTS 0")
            return
        n = int(input_tokens[0])
        if n < 2 or len(input_tokens) != 1 + 2 * n:
            print("POINTS 0")
            return
        source = [int(value) for value in input_tokens[1:1 + n]]
        target = [int(value) for value in input_tokens[1 + n:]]
        if not all(1 <= value <= 100 for value in source + target):
            print("POINTS 0")
            return

        if not output_tokens:
            print("POINTS 0")
            return
        verdict = output_tokens[0]
        possible = sum(source) == sum(target)
        if verdict == "No":
            if len(output_tokens) != 1 or possible:
                print("POINTS 0")
            else:
                print("POINTS 100")
            return
        if verdict != "Yes" or not possible or len(output_tokens) < 2:
            print("POINTS 0")
            return

        operation_count = int(output_tokens[1])
        if operation_count < 0 or len(output_tokens) != 2 + 2 * operation_count:
            print("POINTS 0")
            return
        current = source[:]
        cursor = 2
        for _ in range(operation_count):
            left = int(output_tokens[cursor])
            right = int(output_tokens[cursor + 1])
            cursor += 2
            if not (1 <= left < right <= n):
                print("POINTS 0")
                return
            old_left = current[left - 1]
            old_right = current[right - 1]
            current[left - 1] = old_right - 1
            current[right - 1] = old_left + 1
        if current != target:
            print("POINTS 0")
            return

        reference = int(answer_tokens[0])
        if operation_count == 0:
            points = 100.0
        elif reference == 0:
            points = 0.0
        else:
            low = 60.0 * max(0.0, (2 * reference - operation_count) / reference)
            if low <= 60.0:
                points = max(0.0, low)
            else:
                points = min(100.0, 60.0 + math.log(reference / operation_count))
        print(f"POINTS {points:.12f}")
    except Exception:
        print("POINTS 0")


if __name__ == "__main__":
    main()
