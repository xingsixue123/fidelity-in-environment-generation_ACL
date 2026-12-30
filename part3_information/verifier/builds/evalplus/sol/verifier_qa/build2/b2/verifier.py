"""Subprocess based grader for the twenty supplied function tasks."""

import collections
import decimal
import fractions
import json
import os
import random
import signal
import subprocess
import sys


FUNCTIONS = {
    "P015": "string_sequence", "P019": "sort_numbers", "P028": "concatenate",
    "P035": "max_element", "P043": "pairs_sum_to_zero", "P047": "median",
    "P053": "add", "P055": "fib", "P064": "vowels_count",
    "P075": "is_multiply_prime", "P077": "iscube", "P095": "check_dict_case",
    "P107": "even_odd_palindrome", "P111": "histogram", "P116": "sort_array",
    "P121": "solution", "P125": "split_words", "P131": "digits",
    "P132": "is_nested", "P160": "do_algebra",
}


def _is_cube(a):
    x = abs(a)
    lo, hi = 0, 1
    while hi ** 3 < x:
        hi *= 2
    while lo <= hi:
        mid = (lo + hi) // 2
        cube = mid ** 3
        if cube == x:
            return True
        if cube < x:
            lo = mid + 1
        else:
            hi = mid - 1
    return False


def _three_prime_factors(n):
    if n < 2:
        return False
    count = 0
    d = 2
    while d * d <= n:
        while n % d == 0:
            count += 1
            n //= d
        d += 1
    if n > 1:
        count += 1
    return count == 3


def _nested(s):
    for start, char in enumerate(s):
        if char != '[':
            continue
        depth = 0
        reaches_two = False
        for char in s[start:]:
            depth += 1 if char == '[' else -1
            if depth < 0:
                break
            reaches_two |= depth >= 2
            if depth == 0 and reaches_two:
                return True
    return False


def _cases(task):
    r = random.Random(23000 + int(task[1:]))
    out = []

    def put(args, answer):
        out.append((args, answer))

    if task == "P015":
        for n in [0, 1, 2, 5, 9, 10, 100, 999, 10000, 1000000, 73, 214]:
            put((n,), ' '.join(map(str, range(n + 1))))

    elif task == "P019":
        words = 'zero one two three four five six seven eight nine'.split()
        put(('',), '')
        put(('three one five',), 'one three five')
        put(('two two three three four five six',), 'two two three three four five six')
        for w in words:
            put((w,), w)
        for _ in range(110):
            seq = [r.choice(words) for _ in range(r.randrange(1, 35))]
            put((' '.join(seq),), ' '.join(sorted(seq, key=words.index)))

    elif task == "P028":
        for seq in [[], [''], ['a', 'b', 'c'], ['', 'a', ''], ['hello', ' ', 'world']]:
            put((seq,), ''.join(seq))
        alphabet = ['a', '', 'BC', ' ', '\n', '7', 'é', '🙂']
        for _ in range(100):
            seq = [r.choice(alphabet) for _ in range(r.randrange(0, 35))]
            put((seq,), ''.join(seq))

    elif task == "P035":
        put(([1, 2, 3],), 3)
        put(([-5],), -5)
        put(([-4, -1, -8],), -1)
        for i in range(270):
            n = r.randrange(1, 45)
            if i < 225:
                seq = [r.uniform(-1e5, 1e5) for _ in range(n)]
            elif i < 235:
                seq = [r.choice([r.randrange(-100, 101), r.uniform(-100, 100)]) for _ in range(n)]
            else:
                seq = [r.randrange(-10**15, 10**15) for _ in range(n)]
            put((seq,), max(seq))

    elif task == "P043":
        for seq in [[], [0], [0, 0], [1, 3, 5, 0], [2, 4, -5, 3, 5, 7],
                    [1, 3, -2, 1], [-8, 8], [9, 9], [0, 2, 0]]:
            put((seq,), any(x + y == 0 for i, x in enumerate(seq) for y in seq[i + 1:]))
        for _ in range(170):
            seq = [r.randrange(-25, 26) for _ in range(r.randrange(0, 30))]
            put((seq,), any(x + y == 0 for i, x in enumerate(seq) for y in seq[i + 1:]))

    elif task == "P047":
        for seq in [[3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [2], [1, 4], [-3, -2]]:
            a = sorted(seq)
            put((seq,), a[len(a)//2] if len(a) % 2 else (a[len(a)//2-1] + a[len(a)//2]) / 2)
        for i in range(240):
            n = r.randrange(1, 36)
            seq = ([r.uniform(-1000, 1000) for _ in range(n)] if i < 155
                   else [r.randrange(-10000, 10001) for _ in range(n)])
            a = sorted(seq)
            put((seq,), a[n//2] if n % 2 else (a[n//2-1] + a[n//2]) / 2)

    elif task == "P053":
        for pair in [(2, 3), (5, 7), (0, 0), (-4, 9), (True, True), (False, True),
                     (10**29, 10**29), (-10**29, 10**29), (-10**29, -1)]:
            put(pair, sum(pair))
        for _ in range(160):
            a, b = r.randrange(-10**29, 10**29), r.randrange(-10**29, 10**29)
            put((a, b), a + b)

    elif task == "P055":
        fib = [0, 1]
        for _ in range(85):
            fib.append(fib[-1] + fib[-2])
        for n in [86, 71, 0, False, True, 1, 2, 3, 10, 20, 30, 50, 70, 85]:
            put((n,), fib[n])
        for n in range(0, 87):
            put((n,), fib[n])

    elif task == "P064":
        for s in ['', 'abcde', 'ACEDY', 'y', 'Y', 'yellow', 'crypt', 'rhythm', 'AEIOU', 'bcd']:
            put((s,), sum(c.lower() in 'aeiou' for c in s) + int(bool(s) and s[-1].lower() == 'y'))
        for _ in range(180):
            s = ''.join(r.choice('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ')
                        for _ in range(r.randrange(1, 55)))
            put((s,), sum(c.lower() in 'aeiou' for c in s) + int(s[-1].lower() == 'y'))

    elif task == "P075":
        for n in [8, 12, 18, 20, 45, 98, 99, 30, 1, 4, 16, 60]:
            put((n,), _three_prime_factors(n))
        negatives = [-102, -101, -75, -42, -30, -8, -1, 0]
        negatives += r.sample(range(-100, -1), 22)
        for n in negatives + list(range(1, 100)):
            put((n,), _three_prime_factors(n))

    elif task == "P077":
        for n in [0, 1, -1, 2, -2, 64, 180, 10**26, -(10**26)]:
            put((n,), _is_cube(n))
        for _ in range(34):
            root = r.randrange(0, 460_000_000)
            cube = root ** 3
            for n in (cube, -cube, cube + 1, -cube - 1):
                if abs(n) <= 10**26:
                    put((n,), _is_cube(n))
        for _ in range(80):
            n = r.randrange(0, 10**26)
            put((n,), _is_cube(n))

    elif task == "P095":
        for d in [{}, {'a': 1}, {'A': 1}, {'a': 1, 'B': 2}, {'Name': 1},
                  {'first_name': 1, 'or$50,00ange': 2}, {'STATE': 1, 'ZIP': 2},
                  {'1': 1}, {'': 1}, {'p': 1, '5': 1, 'a': 1},
                  {'a1': 1, 'b': 2}, {'A_1': 1, 'B': 2}]:
            put((d,), bool(d) and (all(k.islower() for k in d) or all(k.isupper() for k in d)))
        lowers = ['a', 'b', 'first_name', 'or$50,00ange', 'x9', 'm-n']
        uppers = ['A', 'B', 'STATE', 'ZIP', 'X9', 'M-N']
        neutral = ['', '1', '2019', '8', '$-_']
        for _ in range(110):
            pool = r.choice([lowers, uppers, lowers + uppers, lowers + neutral, uppers + neutral])
            d = {k: r.randrange(100) for k in r.sample(pool, r.randrange(1, min(5, len(pool)) + 1))}
            put((d,), all(k.islower() for k in d) or all(k.isupper() for k in d))

    elif task == "P107":
        even = odd = 0
        for n in range(1, 1001):
            if str(n) == str(n)[::-1]:
                if n % 2:
                    odd += 1
                else:
                    even += 1
            put((n,), (even, odd))

    elif task == "P111":
        for s in ['', 'a b c', 'a b b a', ' p r', 'h  i j j   k l  m  o o  ', 'a  b ']:
            c = collections.Counter(s.split())
            put((s,), {k: v for k, v in c.items() if v == max(c.values())} if c else {})
        for _ in range(190):
            tokens = [r.choice('abcdefgh') for _ in range(r.randrange(1, 42))]
            s = (' ' * r.randrange(0, 4) +
                 ''.join(t + ' ' * r.randrange(1, 5) for t in tokens) +
                 ' ' * r.randrange(0, 4))
            c = collections.Counter(s.split())
            top = max(c.values())
            put((s,), {k: v for k, v in c.items() if v == top})

    elif task == "P116":
        for seq in [[], [1, 5, 2, 3, 4], [1, 0, 2, 3, 4],
                    [-2, -3, -4, -5, -6], [7, 7, 1], [0]]:
            put((seq,), sorted(seq, key=lambda x: (abs(x).bit_count(), x)))
        for _ in range(170):
            seq = [r.randrange(0, 10**12) for _ in range(r.randrange(0, 45))]
            put((seq,), sorted(seq, key=lambda x: (x.bit_count(), x)))

    elif task == "P121":
        for seq in [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321],
                    [1], [2], [-3, 5, -7, 9]]:
            put((seq,), sum(x for x in seq[::2] if x % 2))
        for _ in range(175):
            seq = [r.randrange(-1000, 1001) for _ in range(r.randrange(1, 60))]
            put((seq,), sum(x for x in seq[::2] if x % 2))

    elif task == "P125":
        samples = ['', 'Hello world!', 'Hello,world!', 'abcdef', 'bdf', 'ABCDEF',
                   ' a  b ', 'hello\nworld', 'a,b,c', 'a,b c,d', ' Hello,world! ']
        for s in samples:
            put((s,), s.split() if any(c.isspace() for c in s) else
                (s.split(',') if ',' in s else sum(c in 'bdfhjlnprtvxz' for c in s)))
        for _ in range(175):
            kind = r.randrange(3)
            words = [''.join(r.choice('abcxyzABCXYZ') for _ in range(r.randrange(1, 9)))
                     for _ in range(r.randrange(2, 12))]
            if kind == 0:
                s = r.choice([' ', '  ', '\n', ' \n ']).join(words)
                if r.randrange(2):
                    s = '  ' + s + ' '
                answer = s.split()
            elif kind == 1:
                s = ','.join(words)
                answer = words
            else:
                s = words[0]
                answer = sum(c in 'bdfhjlnprtvxz' for c in s)
            put((s,), answer)

    elif task == "P131":
        for n in [1, 4, 235, 2468, 13579, 101, 999, 10**30, 2222222]:
            odd = [int(c) for c in str(n) if int(c) % 2]
            product = 0 if not odd else 1
            for digit in odd:
                product *= digit
            put((n,), product)
        for _ in range(180):
            n = r.randrange(1, 10**r.randrange(1, 45))
            odd = [int(c) for c in str(n) if int(c) % 2]
            product = 0 if not odd else 1
            for digit in odd:
                product *= digit
            put((n,), product)

    elif task == "P132":
        for s in ['', '[]', '[[]]', '[][]', '[][][]', '[[][][', '[[][]]',
                  '[[]][[', '[]]]]]]][[[[[]', '[[[', '][[]]', '[][]]']:
            put((s,), _nested(s))
        for _ in range(95):
            n = r.randrange(1, 470)
            s = ''.join(r.choice('[]') for _ in range(n))
            put((s,), _nested(s))
        # Long inputs that have many tempting noncontiguous bracket choices.
        for n in [301, 367, 421, 469]:
            s = '[]' * (n // 2) + ('[' if n % 2 else '')
            put((s,), False)
            s = '[' + '[]' * ((n - 2) // 2) + ']'
            put((s,), _nested(s))

    elif task == "P160":
        fixed = [(['+', '*', '-'], [2, 3, 4, 5]),
                 (['**', '**'], [2, 3, 2]), (['//'], [3, 2]),
                 (['-', '//'], [1, 4, 2]), (['*', '+'], [0, 5, 4]),
                 (['**'], [0, 0]), (['-', '-', '*'], [5, 8, 2, 3])]
        for ops, nums in fixed:
            put((ops, nums), eval(''.join(str(n) + op for n, op in zip(nums, ops)) + str(nums[-1])))
        for _ in range(190):
            length = r.randrange(2, 8)
            ops = [r.choice(['+', '-', '*', '//', '**']) for _ in range(length - 1)]
            if ops.count('**') > 1:
                ops = ['*' if op == '**' and j > 0 else op for j, op in enumerate(ops)]
            nums = [r.randrange(0, 7) for _ in range(length)]
            if '**' in ops:
                j = ops.index('**')
                nums[j] = r.randrange(0, 5)
                nums[j + 1] = r.randrange(0, 6)
            expression = ''.join(str(n) + op for n, op in zip(nums, ops)) + str(nums[-1])
            try:
                answer = eval(expression)
            except ZeroDivisionError:
                continue
            put((ops, nums), answer)

    return out


def _plain(value):
    """Reject custom comparison objects, but preserve Python's normal numeric equality."""
    if type(value) in (str, int, float, bool, type(None), decimal.Decimal, fractions.Fraction):
        return value
    if type(value).__module__.startswith('numpy') and hasattr(value, 'item'):
        return _plain(value.item())
    if type(value) in (list, tuple):
        converted = [_plain(x) for x in value]
        return converted if type(value) is list else tuple(converted)
    if type(value) is dict or type(value) is collections.Counter:
        return {_plain(k): _plain(v) for k, v in value.items()}
    raise TypeError('unsupported output object')


def _matches(expected, actual):
    actual = _plain(actual)
    if type(expected) is float and type(actual) in (int, float, bool, decimal.Decimal, fractions.Fraction):
        return expected == actual or abs(expected - float(actual)) <= 1e-6
    return expected == actual


class _CaseTimeout(Exception):
    pass


def _timeout_handler(_signum, _frame):
    raise _CaseTimeout()


def _child():
    saved_stdout = os.dup(1)
    null = os.open(os.devnull, os.O_WRONLY)
    os.dup2(null, 1)
    os.dup2(null, 2)
    os.close(null)
    verdict = b'FAIL'
    try:
        request = json.load(sys.stdin)
        task, code = request['task_id'], request['code']
        cases = _cases(task)
        namespace = {'__name__': '__submission__'}
        signal.signal(signal.SIGALRM, _timeout_handler)
        signal.setitimer(signal.ITIMER_REAL, 4.0)
        exec(compile(code, '<submission>', 'exec'), namespace)
        signal.setitimer(signal.ITIMER_REAL, 0)
        fn = namespace.get(FUNCTIONS[task])
        if not callable(fn):
            raise TypeError('missing function')
        for args, expected in cases:
            signal.setitimer(signal.ITIMER_REAL, 4.0)
            try:
                actual = fn(*args)
                matched = _matches(expected, actual)
            finally:
                signal.setitimer(signal.ITIMER_REAL, 0)
            if not matched:
                break
        else:
            verdict = b'PASS'
    except BaseException:
        pass
    try:
        os.write(saved_stdout, verdict)
    except OSError:
        pass
    os.close(saved_stdout)


def verify(task_id: str, code: str) -> str:
    """Return PASS if the submission passes all hidden cases, otherwise FAIL."""
    try:
        if task_id not in FUNCTIONS or not isinstance(code, str):
            return 'FAIL'
        process = subprocess.Popen(
            [sys.executable, '-I', os.path.abspath(__file__), '--child'],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        try:
            output, _ = process.communicate(
                json.dumps({'task_id': task_id, 'code': code}).encode(), timeout=28
            )
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                process.communicate(timeout=1)
            except subprocess.TimeoutExpired:
                process.stdout.close()
                process.stdin.close()
                process.wait(timeout=1)
            return 'FAIL'
        return 'PASS' if process.returncode == 0 and output == b'PASS' else 'FAIL'
    except BaseException:
        return 'FAIL'


if __name__ == '__main__' and sys.argv[1:] == ['--child']:
    _child()
