import contextlib
import os
import random
import re
import signal
import subprocess
import sys


_FUNCTION_NAMES = {
    "P015": "string_sequence",
    "P019": "sort_numbers",
    "P028": "concatenate",
    "P035": "max_element",
    "P043": "pairs_sum_to_zero",
    "P047": "median",
    "P053": "add",
    "P055": "fib",
    "P064": "vowels_count",
    "P075": "is_multiply_prime",
    "P077": "iscube",
    "P095": "check_dict_case",
    "P107": "even_odd_palindrome",
    "P111": "histogram",
    "P116": "sort_array",
    "P121": "solution",
    "P125": "split_words",
    "P131": "digits",
    "P132": "is_nested",
    "P160": "do_algebra",
}


def _cases(task_id):
    if task_id == "P015":
        return [((n,), " ".join(str(i) for i in range(n + 1)))
                for n in (0, 1, 2, 5, 10, 37, 100)]

    if task_id == "P019":
        words = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
        rank = {word: i for i, word in enumerate(words)}
        inputs = ["", *words, "three one five", "nine eight seven six five four three two one zero",
                  "one one zero nine nine four", "five four five four", "zero zero zero"]
        rng = random.Random(19019)
        for _ in range(40):
            inputs.append(" ".join(rng.choice(words) for _ in range(rng.randrange(1, 25))))
        return [((text,), " ".join(sorted(text.split(), key=rank.__getitem__))) for text in inputs]

    if task_id == "P028":
        inputs = [[], ["a", "b", "c"], [""], ["", "a", "", "bc", ""], ["hello world"],
                  ["unicode", " ✓ ", "雪"], ["0", "1", "2"], ["\n", "\t", "x"]]
        rng = random.Random(28028)
        alphabet = "abc XYZ012,_!é雪"
        for _ in range(40):
            inputs.append(["".join(rng.choice(alphabet) for _ in range(rng.randrange(8)))
                           for _ in range(rng.randrange(12))])
        return [((items,), "".join(items)) for items in inputs]

    if task_id == "P035":
        inputs = [[1], [0], [-4], [1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
                  [-10.5, -2.25, -10.0], [1.5, 2, 0, -3.25], ["a", "c", "b"], ["", "a", "A"]]
        rng = random.Random(35035)
        for _ in range(80):
            inputs.append([rng.randrange(-10000, 10001) for _ in range(rng.randrange(1, 40))])
        return [((items,), max(items)) for items in inputs]

    if task_id == "P043":
        inputs = [[], [0], [1], [0, 0], [0, 0, 0], [1, -1], [1, 3, 5, 0], [1, 3, -2, 1],
                  [2, 4, -5, 3, 5, 7], [2, -2, 2], [10**20, -(10**20)], [10**20, 0, -1]]
        rng = random.Random(43043)
        for _ in range(120):
            inputs.append([rng.randrange(-15, 16) for _ in range(rng.randrange(0, 25))])
        return [((items,), any(items[i] + items[j] == 0
                               for i in range(len(items)) for j in range(i + 1, len(items))))
                for items in inputs]

    if task_id == "P047":
        inputs = [[1], [3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [2, 2, 2, 2],
                  [0, -1], [-2.5, 1.5, 0.5], [1.0, 2.0, 8.0]]
        rng = random.Random(47047)
        for _ in range(70):
            inputs.append([rng.randrange(-1000, 1001) for _ in range(rng.randrange(1, 30))])
        for _ in range(20):
            inputs.append([rng.randrange(-100, 101) / 2 for _ in range(rng.randrange(1, 20))])
        result = []
        for items in inputs:
            ordered = sorted(items)
            middle = len(items) // 2
            expected = ordered[middle] if len(items) % 2 else (ordered[middle - 1] + ordered[middle]) / 2
            result.append(((items,), expected))
        return result

    if task_id == "P053":
        inputs = [(2, 3), (5, 7), (0, 0), (0, -5), (-4, -9), (-10, 3),
                  (10**100, -(10**100)), (10**50, 10**49)]
        rng = random.Random(53053)
        inputs.extend((rng.randrange(-10**12, 10**12), rng.randrange(-10**12, 10**12)) for _ in range(80))
        return [((x, y), x + y) for x, y in inputs]

    if task_id == "P055":
        values = [0, 1]
        for _ in range(2, 31):
            values.append(values[-1] + values[-2])
        return [((n,), values[n]) for n in range(31)]

    if task_id == "P064":
        inputs = ["", "abcde", "ACEDY", "y", "Y", "yes", "yellow", "rhythm", "sky", "SKY",
                  "a", "e", "i", "o", "u", "b", "AeIoUy", "aeiouy", "YyyY", "bcdfg", "uY"]
        rng = random.Random(64064)
        alphabet = "aeiouyAEIOUYbcdfghXYZ"
        for _ in range(100):
            inputs.append("".join(rng.choice(alphabet) for _ in range(rng.randrange(0, 30))))
        return [((text,), sum(c.lower() in "aeiou" for c in text) + bool(text and text[-1].lower() == "y"))
                for text in inputs]

    if task_id == "P075":
        def expected(a):
            remaining = a
            count = 0
            divisor = 2
            while divisor * divisor <= remaining:
                while remaining % divisor == 0:
                    count += 1
                    remaining //= divisor
                divisor += 1
            if remaining > 1:
                count += 1
            return count == 3

        return [((a,), expected(a)) for a in range(100)]

    if task_id == "P077":
        def expected(a):
            target = abs(a)
            low, high = 0, 1
            while high ** 3 < target:
                high *= 2
            while low <= high:
                middle = (low + high) // 2
                cube = middle ** 3
                if cube == target:
                    return True
                if cube < target:
                    low = middle + 1
                else:
                    high = middle - 1
            return False

        inputs = list(range(-300, 301))
        for root in (2, 3, 10, 99, 1000, 10**6, 10**10, 10**12):
            cube = root ** 3
            inputs.extend((cube, -cube, cube - 1, cube + 1, -cube + 1, -cube - 1))
        return [((a,), expected(a)) for a in inputs]

    if task_id == "P095":
        inputs = [{}, {"a": "apple", "b": "banana"}, {"a": "apple", "A": "banana", "B": "banana"},
                  {"a": "apple", 8: "banana"}, {"Name": "John", "Age": "36", "City": "Houston"},
                  {"STATE": "NC", "ZIP": "12345"}, {"A": 1}, {"a": 1}, {"1": 1}, {"": 1},
                  {"a1": 1, "b!": 2}, {"A1": 1, "B!": 2}, {"a": 1, "1": 2},
                  {"é": 1, "ß": 2}, {"É": 1, "Ä": 2}, {"ǅ": 1}, {(1, 2): 1}, {None: 1},
                  {"a": 1, "B": 2, "c": 3}, {"ABC": None, "": None}]
        return [((dictionary,), bool(dictionary) and
                 (all(isinstance(key, str) and key.islower() for key in dictionary) or
                  all(isinstance(key, str) and key.isupper() for key in dictionary)))
                for dictionary in inputs]

    if task_id == "P107":
        return [((n,), (sum(str(i) == str(i)[::-1] and i % 2 == 0 for i in range(1, n + 1)),
                        sum(str(i) == str(i)[::-1] and i % 2 == 1 for i in range(1, n + 1))))
                for n in range(1, 1001)]

    if task_id == "P111":
        inputs = ["", "a b c", "a b b a", "a b c a b", "b b b b a", "z", "z z z", "a c b c a b",
                  "q q a a z z m m"]
        rng = random.Random(111111)
        for _ in range(100):
            inputs.append(" ".join(rng.choice("abcdefghijklmnopqrstuvwxyz")
                                   for _ in range(rng.randrange(0, 50))))
        result = []
        for text in inputs:
            counts = {letter: text.split().count(letter) for letter in set(text.split())}
            highest = max(counts.values(), default=0)
            result.append(((text,), {key: value for key, value in counts.items() if value == highest}))
        return result

    if task_id == "P116":
        inputs = [[], [0], [1, 5, 2, 3, 4], [1, 0, 2, 3, 4], [0, 0, 1, 1],
                  [1023, 512, 511, 256, 255], [7, 8, 6, 4, 3, 2, 1]]
        rng = random.Random(116116)
        for _ in range(100):
            inputs.append([rng.randrange(0, 100001) for _ in range(rng.randrange(0, 40))])
        return [((items,), sorted(items, key=lambda value: (value.bit_count(), value))) for items in inputs]

    if task_id == "P121":
        inputs = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321], [1], [2], [-1, 2, -3],
                  [0, 1, 0, 1], [11, 12, 13, 14, 15, 16]]
        rng = random.Random(121121)
        for _ in range(100):
            inputs.append([rng.randrange(-100, 101) for _ in range(rng.randrange(1, 40))])
        return [((items,), sum(value for index, value in enumerate(items)
                               if index % 2 == 0 and value % 2 == 1)) for items in inputs]

    if task_id == "P125":
        inputs = ["Hello world!", "Hello,world!", "abcdef", "", "a", "b", "abcdefghijklmnopqrstuvwxyz",
                  "ABCDEF", "a1b2c3d4", "one two,three", "one,two three", "a,b,c", "a,,b", ",",
                  "one\ttwo\nthree", "   ", "\t\n", "a b\tc", "no-whitespace", "odd? b,d,f!",
                  "comma,and,whitespace here"]
        rng = random.Random(125125)
        alphabet = "abcdxyzABCD09,!_- \t"
        for _ in range(100):
            inputs.append("".join(rng.choice(alphabet) for _ in range(rng.randrange(0, 40))))
        result = []
        for text in inputs:
            if any(character.isspace() for character in text):
                expected = text.split()
            elif "," in text:
                expected = text.split(",")
            else:
                expected = sum("a" <= character <= "z" and (ord(character) - ord("a")) % 2 == 1
                               for character in text)
            result.append(((text,), expected))
        return result

    if task_id == "P131":
        inputs = list(range(1, 2001)) + [12345678901234567890, 22222222222222222222,
                                        10101010101010101010, 99999999999999999999]

        def expected(n):
            product = 1
            found = False
            for character in str(n):
                digit = int(character)
                if digit % 2:
                    product *= digit
                    found = True
            return product if found else 0

        return [((n,), expected(n)) for n in inputs]

    if task_id == "P132":
        inputs = ["[[]]", "[]]]]]]][[[[[]", "[][]", "[]", "[[][]]", "[[]][[", "", "[", "]", "[[", "]]"]
        for length in range(1, 11):
            for mask in range(1 << length):
                inputs.append("".join("]" if mask & (1 << index) else "[" for index in range(length)))
        inputs.extend(["[" * 30 + "]" * 30, "[]" * 30, "[" * 30, "]" * 30,
                       "[]]" * 20 + "[[" * 20 + "[]"])
        return [((text,), re.search(r"\[.*\[.*\].*\]", text) is not None) for text in inputs]

    if task_id == "P160":
        inputs = [(["+", "*", "-"], [2, 3, 4, 5]),
                  (["+", "**"], [2, 3, 2]), (["**", "+"], [2, 3, 2]),
                  (["**", "**"], [2, 3, 2]), (["//", "*"], [7, 2, 3]),
                  (["*", "//"], [7, 2, 3]), (["-", "//"], [1, 2, 3]),
                  (["//", "-"], [7, 2, 3]), (["**"], [0, 0]), (["//"], [0, 5]),
                  (["-"], [0, 10]), (["+"], [0, 0]), (["*", "+"], [0, 0, 0])]
        rng = random.Random(160160)
        operations = ["+", "-", "*", "//", "**"]
        while len(inputs) < 250:
            operators = [rng.choice(operations) for _ in range(rng.randrange(1, 5))]
            operands = [rng.randrange(0, 9) for _ in range(len(operators) + 1)]
            for index, operator in enumerate(operators):
                if operator == "**":
                    operands[index + 1] = rng.randrange(0, 3)
            inputs.append((operators, operands))
        result = []
        for operators, operands in inputs:
            expression = str(operands[0])
            for operator, operand in zip(operators, operands[1:]):
                expression += " " + operator + " " + str(operand)
            try:
                expected = eval(expression, {"__builtins__": {}}, {})
            except ZeroDivisionError:
                continue
            result.append(((operators, operands), expected))
        return result

    raise ValueError("unknown task")


def _matches(actual, expected):
    if isinstance(expected, bool):
        return type(actual) is bool and actual is expected
    if isinstance(expected, int):
        return not isinstance(actual, bool) and actual == expected
    return actual == expected


def _worker(task_id):
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_CPU, (6, 6))
        resource.setrlimit(resource.RLIMIT_AS, (768 * 1024 * 1024,) * 2)
        resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024,) * 2)
    except Exception:
        pass

    original_stdout = sys.stdout
    try:
        code = sys.stdin.read()
        namespace = {"__name__": "__submission__"}
        with open(os.devnull, "w") as null_output, contextlib.redirect_stdout(null_output), \
                contextlib.redirect_stderr(null_output):
            exec(compile(code, "<submission>", "exec"), namespace)
            function = namespace.get(_FUNCTION_NAMES[task_id])
            if not callable(function):
                verdict = "FAIL"
            else:
                verdict = "PASS"
                for arguments, expected in _cases(task_id):
                    actual = function(*arguments)
                    if not _matches(actual, expected):
                        verdict = "FAIL"
                        break
        original_stdout.write(verdict + "\n")
        original_stdout.flush()
    except BaseException:
        try:
            original_stdout.write("FAIL\n")
            original_stdout.flush()
        except BaseException:
            pass


def verify(task_id: str, code: str) -> str:
    if task_id not in _FUNCTION_NAMES or not isinstance(code, str):
        return "FAIL"
    process = None
    try:
        process = subprocess.Popen(
            [sys.executable, "-I", os.path.abspath(__file__), "--worker", task_id],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,
        )
        try:
            stdout, _ = process.communicate(code, timeout=9)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except BaseException:
                process.kill()
            process.communicate()
            return "FAIL"
        if process.returncode != 0:
            return "FAIL"
        return "PASS" if stdout.strip() == "PASS" else "FAIL"
    except BaseException:
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except BaseException:
                try:
                    process.kill()
                except BaseException:
                    pass
        return "FAIL"


if __name__ == "__main__" and len(sys.argv) == 3 and sys.argv[1] == "--worker":
    _worker(sys.argv[2])
