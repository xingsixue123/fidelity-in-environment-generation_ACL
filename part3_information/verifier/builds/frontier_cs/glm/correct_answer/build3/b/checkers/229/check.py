import math
import sys


def read_tokens(path):
    with open(path, "r") as stream:
        return stream.read().split()


def lis_length(values):
    tails = []
    for value in values:
        left, right = 0, len(tails)
        while left < right:
            middle = (left + right) // 2
            if tails[middle] < value:
                left = middle + 1
            else:
                right = middle
        if left == len(tails):
            tails.append(value)
        else:
            tails[left] = value
    return len(tails)


def main():
    try:
        if len(sys.argv) != 4:
            print("POINTS 0")
            return
        input_tokens = read_tokens(sys.argv[1])
        output_tokens = read_tokens(sys.argv[2])
        with open(sys.argv[3]) as stream:
            reference_tokens = stream.read().split()
        if len(input_tokens) < 2 or len(output_tokens) < 11 or False:
            print("POINTS 0")
            return
        n = int(input_tokens[0])
        change_limit = int(input_tokens[1])
        if n < 1 or len(input_tokens) != 2 + n or change_limit < 0:
            print("POINTS 0")
            return
        temperatures = [int(value) for value in input_tokens[2:]]

        claimed = int(output_tokens[0])
        if claimed < 0 or claimed > n:
            print("POINTS 0")
            return
        additions = [0] * n
        cursor = 1
        for _ in range(10):
            left = int(output_tokens[cursor])
            right = int(output_tokens[cursor + 1])
            delta = int(output_tokens[cursor + 2])
            cursor += 3
            if not (1 <= left <= right <= n and -change_limit <= delta <= change_limit):
                print("POINTS 0")
                return
            for index in range(left - 1, right):
                additions[index] += delta
        if len(output_tokens) != 1 + 30:
            print("POINTS 0")
            return

        changed = [temperatures[index] + additions[index] for index in range(n)]
        actual = lis_length(changed)
        if actual != claimed:
            print("POINTS 0")
            return

        reference = 0.6 * n
        if claimed == 0:
            points = 0.0
        else:
            low = 100.0 * claimed / n
            if low <= 60.0:
                points = max(0.0, low)
            else:
                points = min(100.0, 60.0 + math.log(claimed / reference))
        print(f"POINTS {points:.12f}")
    except Exception:
        print("POINTS 0")


if __name__ == "__main__":
    main()
