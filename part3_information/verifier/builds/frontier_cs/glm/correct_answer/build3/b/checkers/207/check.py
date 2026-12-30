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
        answer_tokens = read_tokens(sys.argv[3])
        if len(input_tokens) < 3 or len(answer_tokens) < 2:
            print("POINTS 0")
            return
        n = int(input_tokens[0])
        permutation = [int(value) for value in input_tokens[1:1 + n]]
        cursor = 1 + n
        planned_count = int(input_tokens[cursor])
        cursor += 1
        if len(input_tokens) != cursor + 2 * planned_count or n < 1 or planned_count < 1:
            print("POINTS 0")
            return
        if sorted(permutation) != list(range(n)):
            print("POINTS 0")
            return

        planned = []
        for _ in range(planned_count):
            if cursor + 1 >= len(input_tokens):
                print("POINTS 0")
                return
            left = int(input_tokens[cursor])
            right = int(input_tokens[cursor + 1])
            cursor += 2
            if not (0 <= left < n and 0 <= right < n):
                print("POINTS 0")
                return
            planned.append((left, right))

        if not output_tokens:
            print("POINTS 0")
            return
        rounds = int(output_tokens[0])
        if rounds < 0 or rounds > planned_count or len(output_tokens) != 1 + 2 * rounds + 1:
            print("POINTS 0")
            return

        array = permutation[:]
        distance_sum = 0
        cursor = 1
        for round_index in range(rounds):
            left = int(output_tokens[cursor])
            right = int(output_tokens[cursor + 1])
            cursor += 2
            if not (0 <= left < n and 0 <= right < n):
                print("POINTS 0")
                return
            planned_left, planned_right = planned[round_index]
            array[planned_left], array[planned_right] = array[planned_right], array[planned_left]
            array[left], array[right] = array[right], array[left]
            distance_sum += abs(left - right)
        claimed_value = int(output_tokens[cursor])
        if claimed_value != rounds * distance_sum:
            print("POINTS 0")
            return
        if any(array[index] != index for index in range(n)):
            print("POINTS 0")
            return

        baseline = int(answer_tokens[0])
        best = int(answer_tokens[1])
        value = rounds * distance_sum
        if value == 0:
            points = 100.0
        else:
            denominator = baseline - best
            if denominator == 0:
                points = 100.0 if value <= baseline else 0.0
                print(f"POINTS {points:.12f}")
                return
            low = 60.0 * max(0.0, (baseline - value) / denominator)
            if low <= 60.0:
                points = max(0.0, low)
            else:
                points = min(100.0, 60.0 + math.log(best / value))
        print(f"POINTS {points:.12f}")
    except Exception:
        print("POINTS 0")


if __name__ == "__main__":
    main()
