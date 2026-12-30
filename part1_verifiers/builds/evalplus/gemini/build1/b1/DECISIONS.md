# Grader Design Decisions (`verifier.py`)

This document records the global execution policy and per-task grading decisions (valid input domains, ambiguity resolutions, output comparisons, and time limits) implemented in `verifier.py`.

---

## Global Execution & Validation Policy

- **Subprocess isolation:** Every `verify(task_id, code)` call executes the submitted program inside a fresh child process launched via `sys.executable` in an isolated empty temporary directory (`start_new_session=True`), never via `exec` in the grader process.
- **No-raise contract:** Invalid `task_id`, non-string inputs, null bytes, syntax errors, missing/non-callable target functions, raised exceptions (including `BaseException` such as `SystemExit`), crashes, or timeouts all return `"FAIL"`.
- **I/O and protocol safety:**
  - `stdout` and `stderr` of the subprocess are redirected to `os.devnull`, so `print()` calls or warnings in submissions cannot interfere with grading.
  - Test inputs are passed via an unlinked anonymous temporary file on `stdin`, which the runner reads and immediately replaces with `/dev/null` and an empty `io.StringIO` before executing user code (preventing hangs on `input()`).
  - Results stream back over a dedicated OS pipe file descriptor as newline-delimited type-tagged JSON (`json.loads` only in the parent, never `pickle.loads`), validated per test case with early termination and an unforgeable per-run random completion token.
  - User code executes with `"__name__": "__submission__"` so `if __name__ == "__main__":` demo blocks do not run.
  - Fresh copies of all mutable arguments are passed to every test call, so in-place input mutation by a submission does not affect grading.
  - Resource limits (`RLIMIT_CPU`, `RLIMIT_CORE=0`, `RLIMIT_FSIZE=16MB`) and single-threaded BLAS environment variables (`OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, etc.) prevent runaway CPU/disk/thread consumption without breaking `numpy`. Output size/depth/int-bit-length caps reject degenerate huge return values immediately.
  - On failure or timeout, the entire process group is terminated via `os.killpg(..., SIGKILL)`.
- **Type comparison:**
  - Expected `bool` outputs strictly require `bool` (or 0-d `numpy.bool_`); integer `0`/`1` is rejected.
  - Expected `int` outputs strictly require `int` (or `numbers.Integral` / 0-d `numpy.integer`), explicitly rejecting `bool` and `float`.
  - Expected `float` outputs accept finite `float`/`int` (or `numbers.Real` / 0-d `numpy.floating`), rejecting `bool`, `complex`, `NaN`, and `±inf`.
  - Expected `list` and `tuple` outputs strictly require `list` vs `tuple` respectively.
- **Time limits:** Default wall-clock timeout per `verify` call is **5.0 s** (8.0 s for `P032`, `P039`, `P063`), well under the 30 s budget while leaving ample headroom for subprocess startup, `numpy` imports, and valid polynomial-time solutions.

---

## Per-Task Decisions

### `P000` — `has_close_elements(numbers: List[float], threshold: float) -> bool`
- **Timeout:** 5.0 s.
- **Valid inputs:** Lists of finite `float` values (empty, singleton, duplicates, negatives, unsorted/descending, lengths up to 150 so $O(n^2)$ double loops pass easily) and non-negative finite `float` thresholds (`>= 0.0`, including `0.0`). Negative thresholds and `NaN`/`inf` are excluded as out of scope.
- **Boundary & float handling:** "closer ... than given threshold" is strictly less than (`abs(a - b) < threshold`) between two distinct indices `i != j`. Exact-equality boundary tests (`abs(a - b) == threshold -> False`) and random tests use dyadic fractions (multiples of `1/16`, `0.125`, `0.25`, `0.5`, etc.) so binary floating-point subtraction is exact with no rounding ambiguity.
- **Output check:** Strict `bool` exact match.

### `P002` — `truncate_number(number: float) -> float`
- **Timeout:** 5.0 s.
- **Valid inputs:** Strictly positive finite `float` values (`number > 0.0`), including values in `(0, 1)` (e.g., `5e-5`, `0.5`, `0.999999`), exact integer floats (`1.0`, `5.0`, `100.0` -> `0.0`), leading zeros after the decimal point (`3.05`, `10.005`), fractions `> 0.5` (catching `round` bugs), and larger positive floats up to `10^6`. Zero and negative floats are excluded because the docstring explicitly specifies a *positive* floating-point number (and `-x % 1` vs `-x - int(-x)` disagree on negatives).
- **Output check:** Finite real number (`float`/`int`, not `bool`) matching `number % 1.0` with `math.isclose(..., rel_tol=1e-6, abs_tol=1e-9)`, accommodating differences between `number % 1.0`, `number - int(number)`, `math.modf`, and `Decimal`.

### `P006` — `parse_nested_parens(paren_string: str) -> List[int]`
- **Timeout:** 5.0 s.
- **Valid inputs:** Non-empty strings containing one or more valid balanced non-empty parenthesis groups separated by single spaces `' '` (including single groups, sequential siblings, asymmetric nesting, decreasing/increasing depths across groups, and nesting depth up to 50).
- **Ambiguities excluded:** Empty string `""`, leading/trailing spaces, multiple consecutive spaces (`"()  ()"`), and unbalanced parentheses are excluded because the docstring specifies groups separated by spaces and valid implementations using `paren_string.split(' ')` vs `paren_string.split()` disagree on empty segments.
- **Output check:** Exact `list` of `int`.

### `P009` — `rolling_max(numbers: List[int]) -> List[int]`
- **Timeout:** 5.0 s.
- **Valid inputs:** Lists of integers including empty `[]`, singletons, all-negative sequences, large negative values (`-10^12`), sequences with `0` followed by negative numbers (catching `if not running_max:` bugs), duplicates, monotonic sequences, and sizes up to 1000 (fast even for $O(n^2)$ prefix-max implementations).
- **Output check:** Exact `list` of `int`.

### `P022` — `filter_integers(values: List[Any]) -> List[int]`
- **Timeout:** 5.0 s.
- **Valid inputs:** Lists mixing plain `int` (positive, `0`, negative, duplicates, large ints) with non-integer Python values (`float` including integer-valued floats like `1.0`/`0.0`/`-5.0`, numeric `str` like `'5'`/`'-3'`, `None`, `dict`, `list`, `tuple`, `set`, `bytes`, `complex` like `5+0j`, and `object()`).
- **Ambiguities excluded:** `bool` values (`True`/`False`) and custom `int` subclasses are intentionally excluded from inputs because Python's `bool` subclasses `int`, making both `isinstance(x, int)` and `type(x) is int` reasonable interpretations of the docstring.
- **Output check:** Exact `list` of `int` (strictly rejecting `bool` and `float` elements), preserving original order and duplicates.

### `P023` — `strlen(string: str) -> int`
- **Timeout:** 5.0 s.
- **Valid inputs:** Strings including empty `""`, whitespace-only and padded strings, repeated characters, embedded null characters (`'\x00'`), multi-byte Unicode code points (single-code-point graphemes such as `'é'`, CJK, Greek, and emoji to catch UTF-8 byte-length bugs without grapheme-cluster ambiguity), and strings up to length 10,000.
- **Output check:** Exact `int`.

### `P032` — `find_zero(xs: list)`
- **Timeout:** 8.0 s.
- **Valid inputs:** Lists of coefficients `xs` with even length `len(xs) >= 2` (degrees 1, 3, 5, 7, 9) and non-zero leading coefficient `xs[-1] != 0` (`|xs[-1]| >= 0.5`, moderate magnitudes so standard bisection / Newton-Raphson does not overflow `math.pow` or fail on tiny `|f(x)| < 1e-6` tolerances). Includes both positive and negative leading coefficients, roots at `0`, roots well outside `[-1, 1]` (e.g., `±100`, `-333.33`), zero derivative at `x=0` (`x^3 + 1`, `x^3 - 8`), polynomials with complex conjugate root pairs, multiple real roots, triple/double roots, and float coefficients.
- **Helper `poly`:** Because `tasks/P032.py` provides `poly(xs, x)` as a pre-implemented helper, the runner pre-populates `poly` in the execution namespace before `exec` (overwritten if the submission defines its own `poly`).
- **Output check:** Any real root is accepted (since the docstring notes only one zero is returned even when multiple exist). The returned value must be a finite real number (`float`/`int`, not `bool`, not `complex` — since `round(find_zero(...), 2)` fails on `complex`), within Cauchy's root bound, and verified using 80-digit `decimal.Decimal` arithmetic via either:
  1. Exact zero `poly(xs, x) == 0`, or
  2. Intermediate Value Theorem sign change in `[x - eps, x + eps]` with `eps = 1e-4 * max(1, |x|)` (guaranteeing an exact real root within `eps`), or
  3. Normalized residual `|poly(xs, x)| <= 1e-6 * sum(|xs[i]| * max(1, |x|)^i)` (covering even-multiplicity tangent roots and Newton solvers stopping at `|f(x)| < 1e-6` on higher-multiplicity roots).

### `P039` — `prime_fib(n: int)`
- **Timeout:** 8.0 s.
- **Valid inputs:** Positive 1-indexed integers `n` from `1` through `11` (`F_3 = 2` through `F_47 = 2,971,215,073`). `n <= 0` is out of scope. Stopping at `n = 11` exercises large composite Fibonacci numbers with no tiny factors (`F_19 = 4181`, `F_31`, `F_37`, `F_41`) and values beyond small hardcoded tables while allowing standard $O(\sqrt{p})$ trial-division primality checks to finish in milliseconds (`n = 12` jumps to `9.9e16`, which would time out standard trial division).
- **Output check:** Exact `int`.

### `P052` — `below_threshold(l: list, t: int)`
- **Timeout:** 5.0 s.
- **Valid inputs:** Lists of integers (empty, singleton, duplicates, negatives, zeros, large values, lengths up to 501) and integer thresholds `t`. Strict inequality (`x < t`) is enforced (`x == t` returns `False`); empty list returns `True`. Inputs are restricted to integers to match `t: int` and avoid unfairly rejecting integer-specific inequalities such as `x <= t - 1`.
- **Output check:** Strict `bool`.

### `P063` — `fibfib(n: int)`
- **Timeout:** 8.0 s.
- **Valid inputs:** Non-negative integers `n` from `0` up to `200` (`0..10, 12, 14, 15, 20, 25, 35, 45, 50, 65, 75, 100, 150, 200`). Negative `n` is out of scope. Including `n = 35..200` enforces the docstring's explicit efficiency requirement (rejecting naive $O(1.839^n)$ recursion) and catches float64 / 64-bit integer overflow (`fibfib(200)` has 53 digits), while staying well under Python's default recursion limit (1000) so memoized top-down recursion (`@lru_cache`) passes cleanly alongside iterative DP and matrix exponentiation.
- **Output check:** Exact `int`.

### `P076` — `is_simple_power(x, n)`
- **Timeout:** 5.0 s.
- **Valid inputs:** Positive integers `x >= 1, n >= 1`, including `n == 1` (`(1, 1) -> True`, `(3, 1) -> False`), `x == 1` (`(1, n) -> True`), `x == n`, `1 < x < n`, multiples that are not powers, powers of different bases, float-log precision traps (`(243, 3)`, `(1000, 10)`, `(729, 9)`, `(3**15, 3)`), and near-powers up to `2**40 + 1` (catching loose float-log epsilon tolerances while staying within 53-bit float64 and `int64` range).
- **Ambiguities excluded:** Zero and negative values (`x <= 0` or `n <= 0`) and non-integers are excluded because the docstring examples use only positive integers and canonical multiply/divide/log implementations disagree or infinite-loop on `n <= 0` or `x <= 0`.
- **Output check:** Strict `bool`.

### `P099` — `closest_integer(value)`
- **Timeout:** 5.0 s.
- **Valid inputs:** Standard decimal number strings representing finite numbers within safe float64 precision (`|x| < 10^6`, non-halfway fractions separated from `.5` by at least `1e-4`), including integers, positive/negative halfway values (both even and odd integer parts, catching banker's rounding), zero variants (`"0"`, `"0.0"`, `"-0"`, `"-0.0"`, `"0.00"`), and trailing zeros (`"14.50"`, `"-0.500"`).
- **Ambiguities excluded:** Empty strings, whitespace-padded strings, leading `+`, scientific notation, integers exceeding float64 exact precision (`> 2^53`), and sub-ULP traps like `"0.49999999999999994"` are excluded so all standard float-based, string-`.5`, and `Decimal` implementations agree.
- **Output check:** Exact `int` (rejecting `float`).

### `P102` — `choose_num(x, y)`
- **Timeout:** 5.0 s.
- **Valid inputs:** Positive integers `x >= 1, y >= 1` with `y - x <= 5000`, covering `x > y`, `x == y` (even and odd), adjacent inclusive bounds, odd/even endpoint combinations, and large coordinates with modest spans (so both $O(1)$ arithmetic and $O(y - x)$ loop solutions pass fast).
- **Ambiguities excluded:** Non-positive numbers and floats are excluded because the docstring specifies positive inputs and standard integer-modulo / `range()` solutions assume positive integers.
- **Output check:** Exact `int`.

### `P112` — `reverse_delete(s, c)`
- **Timeout:** 5.0 s.
- **Valid inputs:** Strings `s` and `c` including empty strings, complete deletion (`("", True)`), single remaining character, even and odd palindromes, near-palindromes, repeated occurrences, multi-character `c` (catching substring-replacement bugs), duplicate characters in `c`, case-sensitive comparisons, spaces/digits/punctuation, and strings up to length ~800.
- **Output check:** Exact `tuple` of length 2: `(str, bool)` (rejecting `list` or non-bool flag).

### `P123` — `get_odd_collatz(n)`
- **Timeout:** 5.0 s.
- **Valid inputs:** Positive integers `n >= 1`, including `1`, powers of 2 (`2, 4, 8, 16, 64, 1024`), small odd/even values, `27`, and larger integers up to `1,000,000`. Non-positive integers are out of scope.
- **Output check:** Exact `list` of `int` in strictly increasing order (rejecting `float` elements from `/` instead of `//`, sets, or unsorted lists).

### `P124` — `valid_date(date)`
- **Timeout:** 5.0 s.
- **Valid inputs:** Date strings testing all 12 months' exact valid day boundaries (`01`, `28`/`29`/`30`/`31`), invalid day `00` and day `max+1` for every month, invalid months (`00`, `13`, `99`, negative), empty string, wrong separators, wrong component ordering (`dd-mm-yyyy`, `yyyy-mm-dd`), wrong number of components, and non-numeric fields.
- **Ambiguities excluded:**
  - `02-29` is only tested on leap years (`2000`, `2020`, `2024`), not non-leap years, because Rule 2 literally allows up to 29 days for month 2 without mentioning leap years whereas `datetime.strptime` / Gregorian calendar implementations reject non-leap Feb 29.
  - All valid test dates use strict `mm-dd-yyyy` zero-padded format with 4-digit years `1900`–`2099` and no surrounding whitespace, and non-padded dates like `'3-11-2000'` or 2-digit years like `'03-11-20'` are excluded so both `split('-') + int(...)` and strict regex / `datetime.strptime` implementations agree.
- **Output check:** Strict `bool`.

### `P126` — `is_sorted(lst)`
- **Timeout:** 5.0 s.
- **Valid inputs:** Lists of non-negative integers (`>= 0`, per the docstring's assumption), including empty `[]`, singletons, `0` values, pairs (`count == 2 -> True`), multiple distinct pairs (`[0, 0, 1, 1, 2, 2] -> True`), triples and quadruples (`count >= 3 -> False`) at start/middle/end, unsorted sequences (violations at start/middle/end, with and without duplicates), and large integers up to `10^9`. Negative numbers and floats are excluded.
- **Output check:** Strict `bool`.

### `P127` — `intersection(interval1, interval2)`
- **Timeout:** 5.0 s.
- **Valid inputs:** Pairs of 2-element integer tuples `(start, end)` with `start <= end`, covering disjoint intervals (including negative `r - l` whose magnitude is prime), touching intervals (length 0), degenerate point intervals `(a, a)`, length 1, primes (2 through 7919), even composites, squares of primes (`4, 9, 25, 49, 121, 169, 289, 841`), odd composites with larger prime factors (`15..4181`), reversed argument order, containment, negative intervals, and large coordinates (`±10^9`) with small overlap. Intersection lengths are kept `<= 10,000` so $O(\text{length})$ primality loops pass quickly.
- **Output check:** Exact `str` equal to `"YES"` or `"NO"`.

### `P128` — `prod_signs(arr)`
- **Timeout:** 5.0 s.
- **Valid inputs:** Lists of integers including empty `[]` (`None`), single elements (`[0]`, `[1]`, `[-1]`), arrays containing `0` in any position, all-positive, all-negative (even and odd count), mixed signs, large values (`±10^9`), and random arrays up to length 50.
- **Output check:** Exact `None` for empty list, otherwise exact `int` (rejecting `bool` and `float`).

### `P135` — `can_arrange(arr)`
- **Timeout:** 5.0 s.
- **Valid inputs:** Lists of strictly distinct integers (honoring the docstring's no-duplicates precondition), including empty `[]` and singletons (`-1`), length 2, strictly ascending (`-1`), strictly descending, multiple inversions (verifying the *largest* index is returned), inversion only at index 1 (catching `sorted(arr)` and `max_so_far` bugs), inversion only at the last index, values distinct from indices, negative integers, and arrays up to length 200.
- **Output check:** Exact `int`.
