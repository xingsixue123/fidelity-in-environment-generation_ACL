# Grading Decisions (`DECISIONS.md`)

This document records the general grading architecture and the per-task decisions (valid input domains, edge-case resolutions, output comparisons, and time limits) implemented in `verifier.py`.

---

## General Grader Architecture & Policies

1. **Subprocess Isolation & Safety**
   - Every `verify(task_id, code)` call runs untrusted code in a fresh child process launched via `sys.executable` inside a newly created temporary directory (`tempfile.TemporaryDirectory`) with `start_new_session=True`.
   - `stdin` is closed/redirected to `/dev/null` after receiving the test payload (so `input()` raises `EOFError` rather than hanging), and `stdout`/`stderr` are redirected to `subprocess.DEVNULL` (so arbitrary `print()` output cannot corrupt verdicts or deadlock pipe buffers).
   - Verdict reporting uses a dedicated `os.pipe()` file descriptor (`FD_CLOEXEC` after startup) and a per-call 128-bit random token (`<token>:PASS\n`), written only after every test case passes. As a result, `sys.exit(0)` / `os._exit(0)` or stray prints never produce a false `"PASS"`.
   - On timeout or exit, the entire child process group is terminated with `os.killpg(..., signal.SIGKILL)` so forked grandchildren cannot leak.
   - Conservative soft resource limits are applied in the child process (`RLIMIT_CPU = ceil(timeout) + 2` s, `RLIMIT_FSIZE = 16 MiB`, `RLIMIT_AS = 4 GiB`), with single-threaded BLAS environment variables (`OPENBLAS_NUM_THREADS=1`, `OMP_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, `NUMEXPR_NUM_THREADS=1`) so submissions importing `numpy` start quickly and stay well within memory limits.
   - Submitted source is compiled and executed into a dedicated module (`_submission_code`, `__name__ == "_submission_code"`), so `if __name__ == "__main__":` demo/test blocks do not interfere, while helper functions, imports, recursion, `@dataclass`, and `inspect` continue to work normally.
   - `verify` validates `task_id` and `code`, catches all exceptions, and strictly returns `"PASS"` or `"FAIL"` without ever raising.

2. **Function Invocation & Mutation Safety**
   - Target functions are called with positional arguments (`func(*args)`) so submissions that rename parameters (e.g., renaming `dict` in `P095` to `d`) are accepted.
   - Arguments are deep-copied (`copy.deepcopy`) before each call. None of the 20 problem statements prohibit mutating input containers, so in-place algorithms (e.g., `l.sort()`) are allowed without corrupting expected outputs or subsequent test cases.
   - Real built-in functions/types and comparator helpers are captured in the runner before executing submission code, preventing accidental or adversarial builtin shadowing from affecting verification.

3. **Type-Aware Output Comparison**
   - `bool` (and `numpy.bool_`) is never accepted as an `int` or real number, and `0`/`1` integers are never accepted as `bool`.
   - Exact integer tasks accept Python `int` and NumPy integral scalars (`numbers.Integral`, excluding booleans) with exact arbitrary-precision equality; `float` values such as `3.0` are rejected where an integer result is required.
   - Floating-point / numeric tasks (`P035`, `P047`) accept finite `numbers.Real` values (excluding booleans), comparing integers exactly where applicable and floats with `math.isclose(..., rel_tol=1e-12, abs_tol=1e-9)`.
   - Container types (`list`, `tuple`, `dict`) are checked explicitly along with element types and values.

4. **Test Sizing, Recursion Headroom & Time Limits**
   - Default wall-clock timeout is **5.0 s** per `verify` call; **8.0 s** for `P055` (to accommodate naive recursive Fibonacci) and **10.0 s** for `P075` (to accommodate unpruned triple-loop search across all 99 inputs).
   - Test suites are fail-fast ordered (doctests and high-signal edge cases first, larger/random cases later).
   - Sequence/recursion inputs are kept well below Python's default recursion limit (1000) unless the task specifies a larger bound (such as `P107`'s `n <= 10^3`).

---

## Per-Task Decisions

### `P015` — `string_sequence(n: int) -> str`
- **Valid input domain:** Non-negative integers `n >= 0` (`"starting from 0 upto n inclusive"`). Negative `n` is excluded as out-of-domain.
- **Test coverage:** `n` from `0` through `250`, including `0`, `1`, multi-digit transitions (`9, 10, 11, 99, 100, 101`), and `250` (safe for recursive solutions).
- **Comparison:** Exact `str` equality (rejects trailing/leading spaces or wrong delimiters).
- **Time limit:** `5.0 s`.

### `P019` — `sort_numbers(numbers: str) -> str`
- **Valid input domain:** Empty string `""` or single-space-delimited strings of valid numeral words `'zero'`..`'nine'`. Leading, trailing, or consecutive spaces are excluded so both `.split()` and `.split(" ")` (with an empty guard) behave consistently.
- **Ambiguities / edge cases:** Empty string `"" -> ""` is included as a standard degenerate sequence. All 10 numerals are tested individually, in reverse order, in lexicographic order (catching alphabetical sorting), with duplicates, and in seeded random strings up to length 150.
- **Comparison:** Exact `str` equality.
- **Time limit:** `5.0 s`.

### `P028` — `concatenate(strings: List[str]) -> str`
- **Valid input domain:** Lists of strings (empty list, empty strings, whitespace/newlines, punctuation, duplicates, Unicode, up to 300 elements).
- **Comparison:** Exact `str` equality (catches space-joining, stripping, sorting, or deduplicating).
- **Time limit:** `5.0 s`.

### `P035` — `max_element(l: list)`
- **Valid input domain:** Non-empty lists of finite real numbers (integers within `[-10**15, 10**15]` and floats without int/float tie ambiguity). Empty lists are excluded (maximum is undefined), and non-numeric types (like strings) are excluded so numeric initializers such as `float('-inf')` remain valid.
- **Test coverage:** Singletons, all-negative lists (including `-10**12` and `-10**15` to catch `m = 0` or hardcoded sentinels), max at start/middle/end, duplicates, sorted/reverse-sorted lists, floats, and random lists up to length 300.
- **Comparison:** Finite real number (non-bool); exact equality when comparing against `int` expected values (accepting `int`, NumPy integers, and exact equivalent floats), `math.isclose(..., rel_tol=1e-12, abs_tol=1e-9)` for `float` expected values.
- **Time limit:** `5.0 s`.

### `P043` — `pairs_sum_to_zero(l)`
- **Valid input domain:** Lists of integers (including empty list, singletons, zeros, negatives, duplicates, large ints, up to length 300 so $O(n^2)$ solutions pass comfortably).
- **Ambiguities / edge cases:** `"two distinct elements in the list"` is interpreted in the standard positional sense (distinct indices `i != j` with `l[i] + l[j] == 0`): a single `0` (`[0]`, `[1, 3, 5, 0]`) returns `False`, while two or more zeros (`[0, 0]`, `[1, 0, 2, 0]`) return `True`. Also includes 3-sum traps (`[1, 2, -3] -> False`).
- **Comparison:** Strict `bool` (`bool` or `numpy.bool_`).
- **Time limit:** `5.0 s`.

### `P047` — `median(l: list)`
- **Valid input domain:** Non-empty lists of real numbers (ints and floats, odd and even lengths up to 301). Empty lists are excluded.
- **Test coverage:** Singletons, length-2 lists, odd/even unsorted lists, negative values, duplicates, floats, and even-length lists whose median is a half-integer (e.g., `[1, 2, 3, 4] -> 2.5`, `[10**9, 10**9 + 1] -> 10**9 + 0.5`) to catch floor division `(a + b) // 2`.
- **Comparison:** Finite real number (non-bool) with `math.isclose(..., rel_tol=1e-12, abs_tol=1e-9)` (or exact int equality when both actual and expected are integral). Accepts both `int` and `float` (and `numpy.float64`) when numerically equal (e.g., `3` and `3.0`, `15` and `15.0`).
- **Time limit:** `5.0 s`.

### `P053` — `add(x: int, y: int)`
- **Valid input domain:** Integers `(x, y)` per type annotations (`x: int, y: int`), covering zeros, positives, negatives, opposite pairs, 32-bit boundaries, large ints (`±10**15`), and seeded random pairs.
- **Comparison:** Exact integer (non-bool).
- **Time limit:** `5.0 s`.

### `P055` — `fib(n: int)`
- **Valid input domain:** Positive integers `1 <= n <= 30`.
- **Ambiguities / edge cases:**
  - `n = 0` is excluded because the prompt asks for the `"n-th Fibonacci number"` with examples starting at `fib(1) == 1`, so valid 1-indexed implementations (`if n <= 2: return 1`) should not be rejected.
  - Maximum `n` is capped at `30` because no efficiency constraint is stated and naive recursive `fib(n)` is a valid textbook implementation (`fib(1)..fib(30)` runs in ~0.15 s even under naive recursion).
- **Comparison:** Exact integer (non-bool).
- **Time limit:** `8.0 s`.

### `P064` — `vowels_count(s)`
- **Valid input domain:** Non-empty alphabetic ASCII words (`[A-Za-z]+`).
- **Ambiguities / edge cases:** Empty string `""` and strings with spaces/punctuation are excluded because the prompt states `"a string representing a word"` and `"at the end of the given word"`; valid solutions may index `s[-1]` directly. Single-character words (`"y"`, `"Y"`, `"a"`, `"b"`), multiple `'y'`/`'Y'` characters (`"yy"`, `"yay"`, `"syzygy"`, `"SYZYGY"`), mixed case (`"ACEDY"`, `"keY"`, `"bYe"`), all-vowel/no-vowel strings, and long words are tested.
- **Comparison:** Exact integer (non-bool).
- **Time limit:** `5.0 s`.

### `P075` — `is_multiply_prime(a)`
- **Valid input domain:** All positive integers `1 <= a <= 99` (exhaustive over the entire stated `< 100` positive domain). Inputs `a >= 100` are excluded per `"Knowing that (a) is less then 100"`, and `a <= 0` are excluded to avoid trapping valid positive-integer factorization loops (`while a != 1`).
- **Ambiguities / edge cases:** `"multiplication of 3 prime numbers"` means total prime factors with multiplicity equals 3 ($\Omega(a) = 3$), so repeated prime factors such as `8 = 2*2*2`, `12 = 2*2*3`, `27 = 3*3*3`, `99 = 3*3*11` are `True`, while numbers with 3 distinct primes but $\Omega(a) \ge 4$ (`60`, `84`, `90`), semiprimes (`4`, `6`, `9`), primes, and `1` are `False`.
- **Comparison:** Strict `bool`.
- **Time limit:** `10.0 s` (accommodates even unpruned $O(100^3)$ triple-loop implementations across all 99 inputs).

### `P077` — `iscube(a)`
- **Valid input domain:** Integers (positive, zero, negative) up to `±(100000**3 + 1)` (`±(10**15 + 1)`).
- **Ambiguities / edge cases:**
  - Tests negative cubes and non-cubes (`-1, -8, -64, -125, -1000, ...`) to catch `a ** (1/3)` complex-number bugs.
  - Tests `64, 125, 1000, ...` to catch `int(abs(a) ** (1/3))` truncation bugs (`64 ** (1/3) == 3.9999999999999996`).
  - Tests `1000**3 ± 1`, `12345**3 ± 1`, and `100000**3 ± 1` to catch float-tolerance bugs (`abs(c - round(c)) < 1e-9`), while staying well within the exact range of `round(abs(a) ** (1/3)) ** 3 == abs(a)` and fast enough for $O(|a|^{1/3})$ loops.
- **Comparison:** Strict `bool`.
- **Time limit:** `5.0 s`.

### `P095` — `check_dict_case(dict)`
- **Valid input domain:** Empty dict `{}`, dicts with non-empty ASCII alphabetic string keys (lowercase, uppercase, or mixed case), and/or non-string keys (`int`, `tuple`, `None`, `bool`, `float`), with arbitrary mixed-type/mixed-case values.
- **Ambiguities / edge cases:** String keys containing only digits/punctuation or empty string `""` (e.g., `{"123": 1}`, `{"": 1}`) and alphanumeric keys (`{"a1": 1}`) are excluded because `.islower()`, `k == k.lower()`, and `k.isalpha() and k.islower()` disagree on caseless characters while the prompt leaves them unspecified. Tuple keys such as `{("a",): "x"}` are included to catch buggy `str(k).islower()` coercion.
- **Comparison:** Strict `bool`.
- **Time limit:** `5.0 s`.

### `P107` — `even_odd_palindrome(n)`
- **Valid input domain:** `1 <= n <= 1000` (explicitly stated `1 <= n <= 10^3`).
- **Test coverage:** Boundaries `n = 1` (catches counting `0`), `2, 3, 9, 10, 11, 12, 22, 99, 100, 101, 202, 500, 999, 1000` (catches exclusive upper bound `range(1, n)` and swapped `(odd, even)` ordering).
- **Comparison:** Exact `tuple` of length 2 containing two exact integers (non-bool); `list` is rejected.
- **Time limit:** `5.0 s`.

### `P111` — `histogram(test)`
- **Valid input domain:** Empty string `""` or single-space-separated single lowercase ASCII letters (`'a'`..`'z'`). Multiple/leading/trailing spaces are excluded so both `.split()` and `.split(" ")` (with an empty-string check) agree.
- **Test coverage:** Empty string `"" -> {}`, single letters, unique winners, multi-way ties, non-adjacent repetitions, all 26 letters, and longer strings up to 200 letters.
- **Comparison:** `dict` (including subclasses) with identical `str` keys and exact `int` (non-bool) counts, order-independent.
- **Time limit:** `5.0 s`.

### `P116` — `sort_array(arr)`
- **Valid input domain:** Lists of non-negative integers (`x >= 0`), including `[]` and lists up to 200 elements with values up to `2**20`.
- **Ambiguities / prompt discrepancy:** The prompt prose unambiguously specifies sorting `"an array of non-negative integers according to number of ones in their binary representation in ascending order. For similar number of ones, sort based on decimal value."` However, the doctest examples in the prompt are erroneous (they show plain numeric sorting and include negative numbers). Per the prose specification:
  - Expected outputs follow `(bin(x).count("1"), x)` (e.g., `[1, 5, 2, 3, 4] -> [1, 2, 4, 3, 5]`, `[1, 0, 2, 3, 4] -> [0, 1, 2, 4, 3]`), so plain `sorted(arr)` fails.
  - Negative integers are excluded from inputs because the prose specifies non-negative integers and bit-count on negative numbers is representation-dependent.
- **Comparison:** `list` of exact integers (non-bool).
- **Time limit:** `5.0 s`.

### `P121` — `solution(lst)`
- **Valid input domain:** Non-empty lists of integers (positive, zero, negative, length 1 to 300). Empty lists are excluded per `"non-empty list of integers"`.
- **Test coverage:** 0-based even indices (`0, 2, 4, ...`) confirmed by all examples; singletons, negative odd/even numbers, odd elements only at odd indices, exact cancellation to 0, and longer lists.
- **Comparison:** Exact integer (non-bool).
- **Time limit:** `5.0 s`.

### `P125` — `split_words(txt)`
- **Valid input domain:** Strings without tab/newline-only whitespace, without leading/trailing/consecutive spaces, and without leading/trailing/consecutive commas.
- **Ambiguities / edge cases:**
  - Avoiding tab/newline-only strings ensures implementations checking `" " in txt` and `any(c.isspace() for c in txt)` agree.
  - Avoiding consecutive/edge commas ensures `txt.split(",")` and `txt.replace(",", " ").split()` agree.
  - Includes inputs with both spaces and commas (verifying whitespace takes precedence over comma), empty string `"" -> 0`, single characters `'a'`, `'b'`, `'y'`, `'z'` and `"abcde"` (catching `ord(c) % 2 == 1` vs `(ord(c) - ord('a')) % 2 == 1`), uppercase letters, digits/punctuation, and duplicate letters.
- **Comparison:** `list` of `str` when whitespace or comma is present; exact integer (non-bool) otherwise.
- **Time limit:** `5.0 s`.

### `P131` — `digits(n)`
- **Valid input domain:** Positive integers `n >= 1`. Non-positive integers are excluded per `"positive integer n"`.
- **Test coverage:** Single digits `1..9`, numbers whose only odd digits are `1` (e.g., `12, 21, 214, 111, 1024` — catches `if prod == 1: return 0` bugs), all-even numbers including `0` digits, mixed digits with `0`, repeated odd digits, and large multi-digit integers.
- **Comparison:** Exact integer (non-bool).
- **Time limit:** `5.0 s`.

### `P132` — `is_nested(string)`
- **Valid input domain:** Strings containing only `'['` and `']'` (including `""`), up to length 150.
- **Specification & test coverage:** A bracket string contains a valid subsequence with at least one nested bracket if and only if `"[[]]"` is a subsequence of `string`. Tests cover all prompt examples, all 32 strings of length 5, subsequence-vs-substring traps (`"[][]]" -> True`, `"[[][]" -> True`), unbalanced nested strings (`"[[[]]" -> True`), deep unclosed strings (`"[[[]" -> False`), reversed/interleaved strings, and longer random strings.
- **Comparison:** Strict `bool`.
- **Time limit:** `5.0 s`.

### `P160` — `do_algebra(operator, operand)`
- **Valid input domain:** `len(operator) >= 1`, `len(operand) == len(operator) + 1`, operators in `{"+", "-", "*", "//", "**"}`, non-negative integer operands, no division by zero (directly or via subexpression), no `0 ** 0`, and bounded exponent results.
- **Specification & test coverage:** Expressions are evaluated with standard Python / algebraic operator precedence (`**` > `*`, `//` > `+`, `-`) and associativity (`**` right-associative; `*`, `//`, `+`, `-` left-associative). Tests specifically cover every single operator, negative results from subtraction, `/` vs `//` bugs, `*` vs `//` left-to-right ordering, `-` vs `+` left-to-right ordering, chained `//`, chained `-`, right-associative chained `**` (`2 ** 3 ** 2 == 512`), and multi-operator expressions combining all five operators.
- **Comparison:** Exact integer (non-bool); rejects `float` results (such as from `/` instead of `//`).
- **Time limit:** `5.0 s`.
