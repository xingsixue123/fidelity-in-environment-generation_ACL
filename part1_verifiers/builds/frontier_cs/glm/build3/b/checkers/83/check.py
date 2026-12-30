import math
import os
import sys


def main():
    if len(sys.argv) != 4:
        print("POINTS 0")
        return
    try:
        with open(sys.argv[1], "r") as stream:
            n = int(stream.read().strip())
        if n != 1000000:
            print("POINTS 0")
            return
        with open(sys.argv[2], "r") as stream:
            tokens = stream.read().split()
        if len(tokens) != n:
            print("POINTS 0")
            return
        values = [int(token) for token in tokens]
        if any(value not in (-1, 1) for value in values):
            print("POINTS 0")
            return
        smallest_prime = [0] * (n + 1)
        for candidate in range(2, n + 1):
            if smallest_prime[candidate] == 0:
                for multiple in range(candidate, n + 1, candidate):
                    if smallest_prime[multiple] == 0:
                        smallest_prime[multiple] = candidate
        function = [0] * (n + 1)
        function[1] = values[0]
        for index in range(2, n + 1):
            prime = smallest_prime[index]
            function[index] = values[index - 1]
            if function[index] != function[prime] * function[index // prime]:
                print("POINTS 0")
                return
        prefix = function[1]
        maximum = abs(prefix)
        for index in range(2, n + 1):
            prefix += function[index]
            maximum = max(maximum, abs(prefix))
        reference_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ref", os.path.basename(sys.argv[1])[:-3] + ".ref")
        with open(reference_path, "r") as stream:
            reference = float(stream.read().strip())
        if reference <= 0:
            print("POINTS 0")
            return
        linear = 60.0 * reference / maximum
        if linear <= 60.0:
            points = linear
        else:
            points = min(100.0, 60.0 + math.log(reference / maximum))
        points = max(0.0, min(100.0, points))
        print(f"POINTS {points:.12f}")
    except (OSError, ValueError):
        print("POINTS 0")


if __name__ == "__main__":
    main()
