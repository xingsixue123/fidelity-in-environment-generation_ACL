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
            reference_tokens = stream.read().split()
        if len(input_tokens) != 1 or len(reference_tokens) < 1:
            print("POINTS 0")
            return
        n = int(input_tokens[0])
        if n < 1 or len(output_tokens) != n:
            print("POINTS 0")
            return
        function = [int(value) for value in output_tokens]
        if any(value not in (-1, 1) for value in function):
            print("POINTS 0")
            return

        maximum = 1000000
        sieve = list(range(maximum + 1))
        for number in range(2, int(maximum ** 0.5) + 1):
            if sieve[number] == number:
                for multiple in range(number * number, maximum + 1, number):
                    if sieve[multiple] == multiple:
                        sieve[multiple] = number

        for index, value in enumerate(function, start=1):
            factor = index
            while factor > 1:
                prime = sieve[factor]
                if value != function[prime - 1] * function[factor // prime - 1]:
                    print("POINTS 0")
                    return
                factor //= prime

        current = 0
        maximum_absolute = 0
        for value in function:
            current += value
            maximum_absolute = max(maximum_absolute, abs(current))
        reference = int(reference_tokens[0])
        if maximum_absolute == 0 or reference <= 0:
            print("POINTS 0")
            return
        low = 60.0 * reference / maximum_absolute
        if low <= 60.0:
            points = max(0.0, low)
        else:
            points = min(100.0, 60.0 + math.log(reference / maximum_absolute))
        print(f"POINTS {points:.12f}")
    except Exception:
        print("POINTS 0")


if __name__ == "__main__":
    main()
