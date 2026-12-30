# Grading Decisions (`verifier.py`)

This document records the execution policy, output comparison rules, valid input domains, edge-case resolutions, and time limits for all 20 tasks in this batch.

## Global Execution & Comparison Policy

### Isolation & Safety
- **Subprocess execution**: Every `verify(task_id, code)` call spawns a fresh child process using `sys.executable` in a new session (`start_new_session=True`) with an empty temporary working directory (`tempfile.TemporaryDirectory`) that is cleaned up after the call. Submitted code is never executed in the grader process.
- **No false passes via exit/stdout**: `stdin`, `stdout`, and `stderr` are isolated (`/dev/null` for the submitted code after reading the serialized task payload). Results are communicated over a dedicated private pipe (`os.pipe` + `pass_fds`) marked non-inheritable (`os.set_inheritable(fd, False)`) before running user code. The runner writes a per-call random 128-bit hex nonce only after every test case passes, and the parent verifies both `returncode == 0` and exact nonce equality. Calling `sys.exit(0)`, `os._exit(0)`, or printing `"PASS"` always returns `"FAIL"`.
- **Module semantics**: Submitted code is compiled and executed in a fresh `types.ModuleType("submission")` registered in `sys.modules["submission"]`. This supports helpers, imports, closures, `@dataclass`, recursion, and skips any `if __name__ == "__main__":` test block.
- **No exceptions raised**: Invalid `task_id`, non-string `code`, NUL bytes, syntax errors, missing/non-callable target functions, exceptions, memory/recursion errors, or timeouts all return `"FAIL"`.
- **Timeout & cleanup**: On wall-clock timeout, the entire process group is killed via `SIGKILL` before reaping. A soft `RLIMIT_CPU` guard is also set inside the child. `RLIMIT_AS` is intentionally left unrestricted so submissions importing `numpy` (and OpenBLAS) do not fail on virtual-memory reservation; thread-count env vars (`OPENBLAS_NUM_THREADS=1`, `OMP_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, `NUMEXPR_NUM_THREADS=1`) are set to avoid thread-pool overhead.
- **Calling convention & mutation safety**: All functions are called with positional arguments (allowing submissions to rename parameters) using fresh deep copies of mutable inputs (`list`, `dict`), so in-place mutation of inputs does not corrupt later tests.
- **Stateful-bug detection**: All test cases for a task run sequentially in the same subprocess, catching unintended global state or mutable default-argument leaks across calls.

### Type & Value Comparison Rules
Built-in types and comparison helpers are captured before executing user code so monkeypatching builtins cannot spoof results.
- **Strict boolean (`bool`)**: Accepts Python `bool` and NumPy boolean scalars (`numpy.bool_` / `numpy.bool`); rejects `int` (`0`/`1`), `None`, etc.
- **Strict integer (`int`)**: Accepts Python `int`, `numbers.Integral`, and NumPy integer scalars (excluding booleans); rejects `bool` and `float` (e.g., `3.0`).
- **Numeric real (`real`)**: Accepts Python `int`/`float`/`Decimal`/`numbers.Real` and NumPy integer/floating scalars (excluding booleans and non-finite `NaN`/`inf`), compared with `math.isclose(rel_tol=1e-9, abs_tol=1e-9)`.
- **Exact containers**: `str` requires `isinstance(out, str)`; `list` requires `list` with element-wise validation; `tuple` requires `tuple` (rejects `list`); `dict` requires `dict` with exact key/value validation (order-independent).

---

## Per-Task Decisions

### P015 — `string_sequence(n: int) -> str`
- **Valid inputs**: Non-negative integers `n >= 0` (`0` through `500`, including multi-digit boundaries `9, 10, 11, 99, 100, 101, 250, 500`).
- **Excluded inputs**: Negative integers `n < 0` are omitted because "starting from 0 upto n inclusive" is ambiguous for `n < 0`. `n` is capped at `500` so valid recursive implementations do not hit Python's default recursion limit of `1000`.
- **Comparison**: Exact `str` equality (catches trailing/leading spaces or wrong separators).
- **Timeout**: 5.0 s.

### P019 — `sort_numbers(numbers: str) -> str`
- **Valid inputs**: Empty string `""` (returns `""`) and single-space-delimited strings of valid lowercase numerals (`'zero'` through `'nine'`), including single numerals (all 10), all 10 numerals in ascending/descending/alphabetical orders, duplicates, and an 80-token sequence.
- **Excluded inputs**: Leading/trailing spaces, consecutive spaces, non-space whitespace, uppercase words, and out-of-vocabulary words are excluded as outside the clean space-delimited numeral format.
- **Comparison**: Exact `str` equality.
- **Timeout**: 5.0 s.

### P028 — `concatenate(strings: List[str]) -> str`
- **Valid inputs**: Lists of strings including `[]`, lists of empty strings `['', '']`, single-element lists, multi-character strings, strings containing spaces/tabs/newlines/punctuation/Unicode, duplicates, and a 500-element list.
- **Comparison**: Exact `str` equality.
- **Timeout**: 5.0 s.

### P035 — `max_element(l: list)`
- **Valid inputs**: Non-empty lists of integers or floats within `[-10**12, 10**12]` (safe for both Python and 64-bit NumPy numeric types), covering single elements, all-negative lists (including very negative values like `-10**12`), duplicates, max at index `0`/middle/last, large negative magnitudes vs smaller positive maxes, lexicographic traps (`[9, 10]`), floats, and a 400-element list (kept below Python's default recursion limit of 1000 so recursive implementations pass).
- **Excluded inputs**: Empty list `[]` (unspecified whether to raise or return `None`) and non-numeric strings (reasonable numeric implementations using `float('-inf')` or `numpy.max` should pass).
- **Comparison**: Exact integer equality for integer test cases (accepting NumPy integer scalars, rejecting `bool` and `float`); `real` (`isclose`, `1e-9`) for float test cases.
- **Timeout**: 5.0 s.

### P043 — `pairs_sum_to_zero(l)`
- **Valid inputs**: Lists of integers (including `[]`, singletons, pairs, duplicates, negatives, zeros, large integers `±10**9`, and 200-element lists).
- **Edge-case decision (`[0, 0]`)**: "Two distinct elements in the list" is interpreted as distinct positions (`i != j`), so `[0, 0]` and `[1, 0, 2, 0, 3]` expect `True`, while `[0]` and `[1, 3, 5, 0]` expect `False`. All three standard algorithms (nested `i < j` loop, streaming `seen` hash set, sorted two-pointer) agree on this; it catches the common `set(l)` bug that patches `x != 0`.
- **Scale**: Maximum list length is 200 so $O(n^2)$ nested-loop implementations run well within the time limit.
- **Comparison**: Strict `bool`.
- **Timeout**: 5.0 s.

### P047 — `median(l: list)`
- **Valid inputs**: Non-empty lists of integers or floats (single element, two elements, odd/even lengths, unsorted, duplicates, outliers, all-negative, fractional medians, and 200/201-element lists).
- **Excluded inputs**: Empty list `[]` (behavior unspecified).
- **Docstring typo resolution**: The docstring example `median([-10, 4, 6, 1000, 10, 20])` lists `15.0`, which is mathematically incorrect. The sorted list is `[-10, 4, 6, 10, 20, 1000]` and the true median is `(6 + 10) / 2 = 8.0`. The grader tests the mathematically correct median (`8.0`) and rejects hardcoded or off-by-one implementations returning `15.0`.
- **Comparison**: Numeric `real` (`math.isclose` with `rel_tol=1e-9, abs_tol=1e-9`), accepting both `int` and `float` (including `numpy.float64`, since `numpy.median` returns float even for odd integer lists) while rejecting `bool` and floor-division errors (`2` vs `2.5`).
- **Timeout**: 5.0 s.

### P053 — `add(x: int, y: int)`
- **Valid inputs**: Pairs of integers (`0`, positive, negative, opposite signs, large integers up to `±10**15`, plus 50 deterministic pseudo-random pairs). Non-integer inputs are excluded per the `int` type annotations.
- **Comparison**: Strict `int`.
- **Timeout**: 5.0 s.

### P055 — `fib(n: int)`
- **Valid inputs**: Non-negative integers `n` from `0` to `30` (`[0, 1, 2, ..., 15, 18, 20, 22, 25, 28, 30]`).
- **Edge-case & scale decisions**:
  - `fib(0) == 0` is included as the standard mathematical/CS 0-th Fibonacci number consistent with `F(0) + F(1) = F(2)` (`0 + 1 = 1`); negative `n` is excluded.
  - `n` is capped at `30` because the docstring imposes no complexity bound and unmemoized textbook recursion `fib(n-1) + fib(n-2)` runs through `n = 30` in under ~0.2 s while still catching off-by-one, recurrence, and small-table bugs.
- **Comparison**: Strict `int`.
- **Timeout**: 10.0 s.

### P064 — `vowels_count(s)`
- **Valid inputs**: Non-empty ASCII alphabetic words (`[A-Za-z]+`), covering every lowercase/uppercase vowel individually, `'y'`/`'Y'` at start/middle/end/repeated (`"y"`, `"Y"`, `"yy"`, `"yes"`, `"bye"`, `"keY"`, `"syzygy"`, `"yoyoy"`), repeated vowels, and all-consonant words.
- **Excluded inputs**: Empty string `""` and strings with spaces/punctuation/non-ASCII characters are excluded because the prompt specifies "a string representing a word" and standard correct implementations directly inspect `s[-1]`.
- **Comparison**: Strict `int`.
- **Timeout**: 5.0 s.

### P075 — `is_multiply_prime(a)`
- **Valid inputs**: Exhaustively all 99 positive integers `1 <= a <= 99` ("Knowing that (a) is less then 100").
- **Edge-case & domain decisions**:
  - Repeated prime factors are allowed (e.g., `8 = 2*2*2`, `12 = 2*2*3`, `27 = 3*3*3` are `True`; `60 = 2*2*3*5` with 3 distinct primes but 4 prime factors total is `False`).
  - `a <= 0` is excluded because standard prime-division loops (`while a % p == 0: a //= p`) hang on `a = 0`, and `a >= 100` is excluded by the explicit `a < 100` precondition.
- **Comparison**: Strict `bool`.
- **Timeout**: 10.0 s (generous headroom for unoptimized triple-loop implementations over all 99 inputs, which complete in ~1.1 s).

### P077 — `iscube(a)`
- **Valid inputs**: Positive, zero, and negative integers up to `±(10**12 + 1)` (including `0, ±1, ±8, ±27, ±64, ±125, ±1000, ±1728, ±10**6, ±10**9, ±10**12`, perfect squares that are not cubes, and `k**3 ± 1` off-by-one neighbors).
- **Precision & scale decision**: Magnitudes are kept well below $2^{53}$ so both standard floating-point cube-root rounding (`int(round(abs(a) ** (1/3))) ** 3 == abs(a)`) and $O(|a|^{1/3})$ loops are exact and fast, while `10**9 + 1` and `10**12 + 1` still catch raw `int(a ** (1/3))` truncation and epsilon-tolerance (`abs(x - round(x)) < 1e-6`) bugs.
- **Comparison**: Strict `bool`.
- **Timeout**: 5.0 s.

### P095 — `check_dict_case(dict)`
- **Valid inputs**: Dictionaries including `{}`, single-key dicts, all-lowercase or all-uppercase alphabetic keys, mixed-case keys, mixed lower/upper keys in both orders, non-string keys (`int`, `None`, `bool`, `tuple`, `float`) at first/middle/last positions (including 3+ keys to catch early-`break` state-machine bugs), dicts whose values have opposite case or non-string types, and caseless string keys (`""`, `"123"`, `"---"` -> `False`).
- **Excluded inputs**: Mixed alphanumeric/punctuation keys containing letters such as `"a1"` or `"a_b"` are excluded because `"a_b".islower()` (`True`) and `all(c.islower() for c in k)` (`False`) represent a genuine specification ambiguity.
- **Comparison**: Strict `bool`.
- **Timeout**: 5.0 s.

### P107 — `even_odd_palindrome(n)`
- **Valid inputs**: 34 integers strictly within `1 <= n <= 1000` (per Note 1), covering `1`, `2`, `3`, digit-length boundaries (`9, 10, 11, 12, 99, 100, 101`), even/odd palindrome boundaries (`22, 33, 44, 202, 222, 444, 888, 999`), and upper bound `1000`.
- **Comparison**: Must be a `tuple` (rejects `list`) of length 2 containing two strict integers `(even_count, odd_count)`.
- **Timeout**: 5.0 s.

### P111 — `histogram(test)`
- **Valid inputs**: `""` (returns `{}`), single lowercase letters, and clean single-space-separated lowercase ASCII letters (`'a'`–`'z'`), covering ties at count 1 and >1, non-max letters mixed with max ties, space-counting traps (`'a b c d e'`), later max overriding earlier ties, non-adjacent ties, all-same letters, and all 26 letters.
- **Excluded inputs**: Leading/trailing/multiple spaces, uppercase letters, digits, and multi-character tokens.
- **Comparison**: Exact `dict` equality with `str` keys and strict `int` values (order-independent).
- **Timeout**: 5.0 s.

### P116 — `sort_array(arr)`
- **Valid inputs**: Lists of **non-negative integers** (`x >= 0`), including `[]`, singletons, duplicates, descending same-popcount ties (`[8, 4, 2, 1]`, `[12, 10, 9, 6, 5, 3]`), multi-digit decimal tie-breakers (`[10, 3, 9]`), powers of two vs `2**k - 1`, large values up to `10**6`, and a 100-element list.
- **Docstring typo resolution**: The prose explicitly specifies sorting "an array of non-negative integers according to number of ones in their binary representation in ascending order. For similar number of ones, sort based on decimal value." The doctest examples contradict the prose by showing plain decimal sorting and negative numbers (`[-2, -3, -4, -5, -6]`). The grader follows the prose specification: only non-negative integers are tested, and expected outputs are sorted by `(bin(x).count('1'), x)`.
- **Comparison**: `list` of strict integers, exact order and length.
- **Timeout**: 5.0 s.

### P121 — `solution(lst)`
- **Valid inputs**: Non-empty lists of integers (`len >= 1`), including single elements, all-even/all-odd, odd elements at odd indices (catches 1-based indexing), even elements at even indices, negative odd and even integers, zeros, boundary positions, and a 200-element list. Empty list `[]` is excluded per "non-empty list of integers".
- **Comparison**: Strict `int`.
- **Timeout**: 5.0 s.

### P125 — `split_words(txt)`
- **Valid inputs**:
  - Branch 1 (whitespace present): Clean single-space-separated words, including words with commas (`"Hello, world!"`, `"a,b c,d"`) to verify whitespace takes precedence over commas.
  - Branch 2 (no whitespace, commas present): Clean single-comma-separated non-empty words (`"Hello,world!"`, `"a,b,c"`).
  - Branch 3 (neither whitespace nor commas): Empty string `""`, single letters (`a, b, y, z`), all even-order lowercase, all odd-order lowercase, full lowercase alphabet, uppercase letters, mixed case, duplicates, digits, and punctuation.
- **Excluded inputs**: Tab/newline characters without spaces (ambiguous between `" " in txt` and `any(c.isspace() ...)`), leading/trailing/consecutive spaces or commas (ambiguous between `.split()` vs `.split(" ")` and `.replace(",", " ").split()` vs `.split(",")`), and non-ASCII letters.
- **Comparison**: `list` of exact `str` for Branches 1 and 2; strict `int` for Branch 3.
- **Timeout**: 5.0 s.

### P131 — `digits(n)`
- **Valid inputs**: Positive integers `n >= 1`, including all single digits `1..9`, multi-digit all-even numbers (with `0`), numbers whose only odd digits are `1` (`10, 12, 21, 111, 20102`, catching `product > 1` checks), repeated odd digits, mixed zeros and odd digits, boundary positions, and 10-digit numbers. `n <= 0` is excluded per "positive integer n".
- **Comparison**: Strict `int`.
- **Timeout**: 5.0 s.

### P132 — `is_nested(string)`
- **Valid inputs**: Strings containing only `'['` and `']'`, including `""`, single characters, all docstring examples, unmatched brackets, and strings of length up to 24.
- **Mathematical criterion**: A valid nested bracket subsequence exists if and only if `"[[]]"` is a subsequence of `string`. Crucially, cases like `"[][]]"` and `"[][][]"` return `True` (catching stack/depth-counter solutions that check contiguous nesting depth rather than subsequences). String lengths are kept modest (`<= 24`) so $O(n^2)$–$O(n^4)$ solutions stay fast.
- **Comparison**: Strict `bool`.
- **Timeout**: 5.0 s.

### P160 — `do_algebra(operator, operand)`
- **Valid inputs**: `operator` non-empty list of strings from `{'+', '-', '*', '//', '**'}` and `operand` list of non-negative integers with `len(operand) == len(operator) + 1`, covering all 5 single operators, zero operands, operator precedence across every pair, left-associativity of `-`, `*`, `//`, right-associativity of `**` (`2 ** 3 ** 2 == 512`), negative results, and long combined expressions.
- **Excluded inputs**: Expressions dividing by zero, `0 ** 0` (avoiding convention ambiguity), and huge powers that could cause resource exhaustion.
- **Comparison**: Strict `int` (rejects float results from using `/` instead of `//`).
- **Timeout**: 5.0 s.
