#!/usr/bin/env python3
import math
import signal
import sys


def mix(value):
    value = (value + 0x9E3779B97F4A7C15) & ((1 << 64) - 1)
    value = ((value ^ (value >> 30)) * 0xBF58476D1CE4E5B9) & ((1 << 64) - 1)
    value = ((value ^ (value >> 27)) * 0x94D049BB133111EB) & ((1 << 64) - 1)
    return value ^ (value >> 31)


class Generator:
    def __init__(self, seed):
        self.state = seed & ((1 << 64) - 1)
    def next(self):
        self.state = (self.state + 0x9E3779B97F4A7C15) & ((1 << 64) - 1)
        return mix(self.state)
    def below(self, limit):
        return self.next() % limit


def make_tests(tid):
    rng = Generator(tid)
    tests = [("a", "a"), ("a", "b"), ("abc", "abc"), ("abc", "d"), ("ababa", "aba"),
             ("ababa", "bab"), ("aaaa", "aaaa"), ("aaaa", "aaaaa"), ("abc", "aabc")]
    while len(tests) < 20:
        slen = 1 + rng.below(120)
        tlen = 1 + rng.below(35)
        s = "".join("abc"[rng.below(3)] for _ in range(slen))
        if len(tests) % 2 == 0:
            start = rng.below(slen)
            t = s[start:start + tlen]
            if not t:
                t = s[-1]
        else:
            t = "".join("abc"[rng.below(3)] for _ in range(tlen))
        tests.append((s, t))
    return tests


def parse_program(raw):
    if len(raw) > 100000:
        raise ValueError("program output too large")
    text = raw.decode("ascii")
    if "\x00" in text:
        raise ValueError("NUL in program")
    lines = text.splitlines()
    if len(lines) > 1000:
        raise ValueError("too many instructions")
    program = []
    for line in lines:
        if line.count("=") != 1:
            raise ValueError("each line needs exactly one equals sign")
        left, right = line.split("=")
        returns = right.startswith("(return)")
        if returns:
            right = right[8:]
        if len(left) > 3 or len(right) > 3 or any(not ch.isalnum() or not ch.isascii() for ch in left + right):
            raise ValueError("invalid replacement string")
        program.append((left, right, returns))
    return program


def run(program, initial):
    current = initial
    maximum_length = 2 * (2 * len(initial) + 10)
    execution_cap = 2 * max(2 * len(initial) * len(initial), 50)
    executions = 0
    while executions < execution_cap:
        for left, right, returns in program:
            position = current.find(left)
            if position >= 0:
                if returns:
                    return right, executions + 1, True
                current = current[:position] + right + current[position + len(left):]
                executions += 1
                if len(current) > maximum_length:
                    raise ValueError("execution string too long")
                break
        else:
            return current, executions, True
    raise ValueError("execution limit exceeded")


def main():
    with open(sys.argv[1], "rb") as file:
        tid = int(file.read().split()[0])
    if tid < 0 or tid > 2_000_000_000:
        raise ValueError("invalid Tid")
    with open(sys.argv[2], "rb") as file:
        program = parse_program(file.read())
    scores = []
    for s, t in make_tests(tid):
        result, executions, _ = run(program, s + "S" + t)
        expected = "1" if t in s else "0"
        if result != expected:
            scores.append(0.0)
            continue
        c = max(2 * len(s + "S" + t) ** 2, 50)
        if executions == 0:
            scores.append(100.0)
        else:
            low = 60.0 * max(0.0, (2 * c - executions) / c)
            scores.append(low if low <= 60.0 else min(100.0, 60.0 + math.log(c / executions)))
    print(f"POINTS {sum(scores) / len(scores):.12g}")


def alarm(_signum, _frame):
    raise TimeoutError("checker interpretation limit")


signal.signal(signal.SIGALRM, alarm)
signal.alarm(8)
try:
    main()
except Exception as error:
    print(str(error), file=sys.stderr)
    print("POINTS 0")
finally:
    signal.alarm(0)
