# Grader Design Decisions (`DECISIONS.md`)

This document records the execution model, comparison semantics, valid input domains,
ambiguity resolutions, and time limits implemented in `verifier.py` for all 20 tasks.

---

## Global Grader Architecture & Policies

1. **Subprocess isolation (`sys.executable`)**:
   - Every `verify(task_id, code)` call executes the untrusted submission inside a fresh child
     Python subprocess started in its own session/process group (`start_new_session=True`),
     with a fresh temporary working directory (`tempfile.TemporaryDirectory`), `stdin` closed
     after reading the JSON payload (replaced by an empty `StringIO` before executing user code),
     and `stdout`/`stderr` redirected to `os.devnull`.
   - The grader directory is removed from `sys.path` inside the worker before compiling/executing
     the submission.
   - User code is executed in a clean namespace `{"__name__": "__submission__"}` so top-level
     `if __name__ == "__main__":` blocks (e.g. local doctests or print scripts) do not run,
     while helper functions, imports, and top-level definitions work normally.
   - Verdicts are communicated over a dedicated pipe file descriptor (marked non-inheritable
     inside the worker) authenticated with a per-call 128-bit random token. If user code prints
     to stdout, exits early (`sys.exit(0)` / `os._exit(0)`), spawns child processes, or times
     out, the verdict is `"FAIL"` and the entire process group is terminated with `SIGKILL`.
   - `verify()` never raises; invalid/unknown `task_id` or non-string arguments return `"FAIL"`.

2. **Resource limits & NumPy compatibility**:
   - Worker subprocesses set `RLIMIT_CORE = 0`, `RLIMIT_FSIZE = 10 MB`, and `RLIMIT_CPU = ceil(timeout) + 2s`.
   - `RLIMIT_AS` is deliberately not tightly capped because OpenBLAS/MKL (if a submission imports
     `numpy`) reserves large virtual address space; instead `OMP_NUM_THREADS=1`,
     `OPENBLAS_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, and `NUMEXPR_NUM_THREADS=1` are set in the
     child environment to prevent thread-pool overhead.
   - `verifier.py` itself uses only the Python standard library.

3. **Input handling, calling convention & monkeypatch resistance**:
   - All functions are called with positional arguments (so renaming parameters does not break
     otherwise correct submissions).
   - Arguments are deep-copied before each call so in-place input mutation by a submission does
     not corrupt subsequent checks or expected values.
   - Builtin/stdlib references used by the worker's validators (`isinstance`, `type`, `len`,
     `abs`, `math.isfinite`, `math.ulp`, `decimal.Decimal`, `decimal.localcontext`, etc.) are
     captured before executing user code so monkeypatching builtins or altering the global
     `decimal` context cannot compromise grading.

4. **Return type checking**:
   - **`bool` tasks**: accept Python `bool` and `numpy.bool_`; reject `int` (`0`/`1`), `None`, etc.
   - **`int` tasks**: accept Python `int` (excluding `bool`) and `numpy` integer scalars; reject
     `float` (e.g. `15.0`) and `bool`.
   - **`float` / real-number tasks**: accept Python `int` (excluding `bool`), `float`, and `numpy`
     real numeric scalars, requiring `math.isfinite(val)`; reject `bool` and `complex`.
   - **`List[int]` tasks**: require a Python `list` whose elements satisfy the strict integer check.
   - **`str` tasks**: require exact Python `str` equality.

---

## Per-Task Decisions

### `P000` — `has_close_elements(numbers: List[float], threshold: float) -> bool`
- **Valid inputs**: Lists of finite floats (including empty `[]`, single-element lists, negative
  values, unsorted lists, duplicates, and medium lists up to 150 elements) with `threshold >= 0.0`.
- **Ambiguities & exclusions**:
  - Distance comparison is strictly less than (`abs(a - b) < threshold`). Exact-boundary tests
    (`abs(a - b) == threshold`) use dyadic binary-exact floats (e.g. `1.0`, `1.5`, `0.5`, `0.25`)
    so IEEE-754 representation artifacts cannot flip the boundary.
  - `threshold = 0.0` is tested (including with duplicate elements -> `False`, since `0.0 < 0.0`
    is `False`), while negative thresholds and `NaN`/`Inf` are omitted as underspecified.
  - List sizes stay modest (`<= 150`) so both $O(n^2)$ and $O(n \log n)$ solutions pass easily.
- **Comparison**: Strict `bool` equality.
- **Timeout**: `5.0 s`.

### `P002` — `truncate_number(number: float) -> float`
- **Valid inputs**: Strictly positive finite floats (`number > 0.0`), including values in `(0, 1)`,
  values with decimal part `> 0.5` (catching `round()` bugs), exact integer floats (`1.0`, `5.0`,
  `1000.0`, `1e8` -> `0.0`), small scientific-notation floats (`1e-5`, `1.25e-5`, `1e-7`, catching
  string `.split('.')` bugs), and larger floats with fractional parts (`123456.789`, `9999999.000125`).
- **Ambiguities & exclusions**: Zero and negative floats are excluded because the docstring specifies
  a *positive* floating-point number. For exact integer floats (e.g. `5.0`), the leftover part
  "always smaller than 1" is `0.0`.
- **Comparison**: Finite real number within `abs(actual - expected) <= max(1e-12, 1e-6 * abs(expected), 8 * math.ulp(float(number)))`,
  where `expected = number % 1.0`. Including `8 * ulp(number)` ensures both IEEE-754 arithmetic
  (`number % 1.0`, `number - int(number)`, `math.modf`) and decimal-string arithmetic
  (`float(Decimal(str(number)) % 1)`) pass while still rejecting inaccurate truncation or returning `0.0`
  on small values like `1e-7`.
- **Timeout**: `5.0 s`.

### `P006` — `parse_nested_parens(paren_string: str) -> List[int]`
- **Valid inputs**: Strings containing one or more non-empty, well-formed balanced parenthesis groups
  separated by single spaces `' '`, with no leading or trailing spaces. Includes single groups,
  sequential groups, groups where max nesting depth differs from max consecutive `'('` (e.g.
  `'(()(()))' -> [3]`, `'(()(()(())))' -> [4]`), decreasing/increasing depths, and deep nesting
  up to depth 50 (safe below Python's recursion limit of 1000).
- **Ambiguities & exclusions**: Empty strings, leading/trailing spaces, and repeated spaces are
  excluded because `split(' ')` and `split()` disagree on them and the specification only defines
  space-separated groups of nested parentheses.
- **Comparison**: Exact `List[int]` equality.
- **Timeout**: `5.0 s`.

### `P009` — `rolling_max(numbers: List[int]) -> List[int]`
- **Valid inputs**: Lists of integers of length 0 to 200, including empty list `[] -> []`, singletons,
  all-negative lists, very negative values (`-10**12`, catching hardcoded sentinel initializers like
  `0` or `-10**9`), constant/monotonic sequences, and pseudo-random sequences.
- **Ambiguities & exclusions**: Efficiency is not specified, so lengths are capped at 200 to allow
  both $O(n)$ and simple $O(n^2)$ (`[max(numbers[:i+1]) ...]`) implementations.
- **Comparison**: Exact `List[int]` equality.
- **Timeout**: `5.0 s`.

### `P022` — `filter_integers(values: List[Any]) -> List[int]`
- **Valid inputs**: Lists of arbitrary Python objects (`int`, `float` including integer-valued floats
  like `3.0` and `0.0`, `str` including digit strings like `'5'` and `'-5'`, `None`, `complex`,
  `bytes`, `bytearray`, `list`, `tuple`, `dict`, `set`, `range`), including duplicates, negative
  integers, `0`, and large integers (`±10**18`).
- **Ambiguities & exclusions**: Python `bool` values (`True`, `False`) are intentionally excluded from
  test inputs because `bool` is a subclass of `int` in Python: `isinstance(x, int)` keeps booleans
  whereas `type(x) is int` / `isinstance(x, int) and not isinstance(x, bool)` drops them, and the
  problem statement neither mentions nor shows booleans in its examples.
- **Comparison**: Exact `List[int]` equality (preserving input order and duplicates).
- **Timeout**: `5.0 s`.

### `P023` — `strlen(string: str) -> int`
- **Valid inputs**: Arbitrary Python `str` values including `""`, single characters, whitespace-only
  and padded strings (catching `.strip()` bugs), repeated characters (catching `set()` bugs),
  embedded null bytes (`'\x00'`), multi-byte Unicode characters and combining marks (catching UTF-8
  byte-length bugs), and strings up to length 300 (safe for recursive implementations).
- **Comparison**: Strict `int` equality (`len(string)`, i.e. Unicode code point count).
- **Timeout**: `5.0 s`.

### `P032` — `find_zero(xs: list)`
- **Valid inputs**: Even-length coefficient lists (`len(xs)` in `{2, 4, 6, 8}`, i.e. odd degrees 1, 3,
  5, 7) with non-zero leading coefficient `xs[-1] != 0` (both positive and negative). Covers roots
  at `0`, large roots (`200`, `-150`, catching fixed-bracket `[-100, 100]` solvers), tiny roots
  (`-0.001`), irrational roots, multiple real roots, triple roots (`x^3`, `(x - 2)^3`), polynomials
  with `f'(0) = 0` (`1 + x^3`), complex conjugate non-real roots (`(1 + x)(1 + x^2)`), and float
  coefficients.
- **Ambiguities & exclusions**: Any single real root is accepted when multiple real roots exist.
  Coefficient magnitudes and degrees are chosen so no real root requires extreme values that would
  overflow float64 during bracket expansion.
- **Comparison**: Must return a finite real number `x` (rejecting `complex` and `bool`) within the
  Cauchy root bound `1 + max(|xs[:-1]|)/|xs[-1]| + 1`, satisfying either:
  - `min(|x - r| for r in real_roots) <= 1e-4`, or
  - `|poly(xs, x)| <= 1e-4` (evaluated with 50-digit `Decimal` Horner arithmetic).
  Accepting either criterion handles both steep roots (where interval stopping `|x - r| <= 1e-6`
  yields slightly larger residuals) and flat multiple roots like `(x - 2)^3` (where residual stopping
  `|f(x)| <= 1e-6` yields `|x - 2| ~ 1e-2`).
- **Timeout**: `8.0 s`.

### `P039` — `prime_fib(n: int)`
- **Valid inputs**: 1-indexed positive integers `n` from `1` through `11` (up to
  `F_47 = 2,971,215,073`), plus out-of-order re-checks (`4`, `1`) to catch stateful global caches.
- **Ambiguities & exclusions**: `n <= 0` is excluded (problem is 1-indexed: `prime_fib(1) == 2`).
  `n >= 12` is excluded because the 12th prime Fibonacci number is `F_83 = 99,194,853,094,755,497`
  (`sqrt ≈ 3.15e8`), which would time out standard $O(\sqrt{p})$ trial-division solutions, whereas
  `n = 1..11` completes in ~2–5 ms with simple $O(\sqrt{p})$ trial division while still catching
  hardcoded small lookup tables and $O(p)$ primality checks.
- **Comparison**: Strict `int` equality.
- **Timeout**: `8.0 s`.

### `P052` — `below_threshold(l: list, t: int)`
- **Valid inputs**: Lists of numbers (ints and floats, including empty `[] -> True` by vacuous truth,
  negatives, zero, duplicates, and large integers `±10**18`) with integer threshold `t`. Tests strict
  `<` (`x == t -> False`) at first, middle, and last positions.
- **Comparison**: Strict `bool` equality.
- **Timeout**: `5.0 s`.

### `P063` — `fibfib(n: int)`
- **Valid inputs**: Non-negative integers `n` from `0` up to `200`, including base cases (`0, 1, 2`),
  small/medium indices (`3..30`), efficiency/big-integer indices (`35, 50, 100, 200`), and
  out-of-order re-queries (`5, 0, 2`).
- **Ambiguities & exclusions**: Negative `n` is excluded. Because the docstring explicitly requires
  computing `fibfib(n)` *efficiently*, `n = 35..200` rejects naive $O(1.839^n)$ exponential recursion
  and float64 precision-losing closed forms, while capping at `n = 200` keeps valid `@lru_cache`
  recursive solutions safely below Python's default recursion limit (1000).
- **Comparison**: Strict `int` equality.
- **Timeout**: `5.0 s`.

### `P076` — `is_simple_power(x, n)`
- **Valid inputs**: Positive integers `x >= 1, n >= 1`, including `n == 1` (`(1, 1) -> True`,
  `(2, 1) -> False`, `(3, 1) -> False`), `x == 1` (`n**0 == 1 -> True`), floating-point logarithm
  precision traps (`(243, 3)`, `(125, 5)`, `(1000, 10)`), multiples that are not powers, reversed
  arguments (`n > x > 1`), composite bases, and large powers with `±1` neighbors (`2**30`, `3**20`,
  `2**50`, catching loose float-log tolerances).
- **Ambiguities & exclusions**: Non-positive integers (`x <= 0` or `n <= 0`) and non-integer values
  (negative exponents) are excluded because all docstring examples use positive integers `>= 1`,
  `0**0` is mathematically contentious, and standard integer power-multiplication / repeated-division
  implementations diverge or loop on `n <= 0` or `x <= 0`.
- **Comparison**: Strict `bool` equality.
- **Timeout**: `5.0 s`.

### `P099` — `closest_integer(value)`
- **Valid inputs**: Standard base-10 decimal strings representing numbers within exact float64
  representation range (magnitude `<= 10^8`), including integers, trailing zeros on integers
  (`"100"`, `"-20"`) and decimals (`"10.0"`, `"100.000"`, `"14.50"`, `"-14.500"`), zero variants
  (`"0"`, `"0.0"`, `"-0.0"`, `"-0"`), positive and negative halfway values for both even and odd
  integer parts (catching banker's rounding and `floor(x + 0.5)`), and values just below/above `.5`
  (`"0.499999"`, `"0.500001"`).
- **Ambiguities & exclusions**: Non-standard numeric formats (`".5"`, `"+14.5"`, `" 14.5 "`,
  scientific notation `"1e2"`) and magnitudes `>= 2**52` (where float64 cannot represent `.5`) are
  excluded so both `float`-based and `Decimal`-based implementations agree.
- **Comparison**: Strict `int` equality.
- **Timeout**: `5.0 s`.

### `P102` — `choose_num(x, y)`
- **Valid inputs**: Positive integers `x >= 1, y >= 1`, covering `x > y`, `x == y` (even and odd),
  adjacent integers, even/odd upper bounds, and moderate intervals (width `<= 10001`, plus narrow
  intervals at large values like `(100000, 100005)` so both $O(1)$ and loop/range implementations
  pass rapidly).
- **Ambiguities & exclusions**: Non-positive numbers are excluded ("two positive numbers"). Floating-point
  endpoints (e.g. `12.5, 15.5`) are also excluded because standard canonical solutions (both the
  $O(1)$ modulo formula and `range(x, y + 1)`) assume integer endpoints, matching all examples.
- **Comparison**: Strict `int` equality.
- **Timeout**: `5.0 s`.

### `P112` — `reverse_delete(s, c)`
- **Valid inputs**: Pairs of strings `(s, c)` covering empty `s`, empty `c`, deletion of all
  characters (`('', True)`), single remaining character, non-palindromes that become palindromes
  after deletion (catching checks on original `s`), repeated characters in `s` and `c`, case
  sensitivity, and non-alphabetic characters (spaces, digits, punctuation).
- **Comparison**: Must be a 2-tuple `(str, bool)` matching the expected string (not reversed) and
  palindrome check.
- **Timeout**: `5.0 s`.

### `P123` — `get_odd_collatz(n)`
- **Valid inputs**: Positive integers `n >= 1`, covering `n = 1` (catching duplicate `[1, 1]` or empty
  `[]`), powers of 2 (`2, 4, 8, 16, 64, 1024`), even and odd starts with non-monotonic odd sequences
  (`6, 7, 14, 27, 97, 6171, 77031`). All chosen inputs keep every intermediate Collatz term well
  below `2**53` so implementations using `n / 2` with `int(n)` conversion do not suffer float
  precision loss.
- **Ambiguities & exclusions**: `n <= 0` is excluded ("positive integer").
- **Comparison**: Exact `List[int]` equality (sorted ascending, strict `int` elements, rejecting
  `float` elements like `[1.0, 5.0]`).
- **Timeout**: `5.0 s`.

### `P124` — `valid_date(date)`
- **Valid inputs**: Date strings exercising all four rules: empty/whitespace strings, all 12 months'
  exact day lower (`00`, `01`) and upper (`28/29/30/31`, `32`) boundaries, out-of-range months
  (`00`, `13`, `15`, `99`), wrong separators (`/`, `.`, space, none), wrong field counts,
  non-numeric fields, negative tokens, and swapped `yyyy-mm-dd` / `dd-mm-yyyy` strings where the
  first field exceeds 12.
- **Ambiguities & exclusions**:
  - **Leap years**: Rule 2 specifies `1..29` days for month 2 without mentioning leap years. All
    valid Feb 29 tests therefore use real leap years (`2000`, `2020`, `2024`), and `'02-29-<non-leap>'`
    is excluded so both literal-Rule-2 and leap-year-aware (`datetime`) implementations pass.
  - **Digit width & whitespace**: All valid tests use strict 2-2-4 zero-padded `mm-dd-yyyy` with
    positive 4-digit years and no surrounding whitespace. Unpadded valid-looking dates like
    `'3-11-2000'`, 2-digit years like `'03-11-20'`, year `'0000'`, and whitespace-padded dates like
    `' 03-11-2000 '` are excluded because `split('-') + int()` solutions and strict regex
    `^\d{2}-\d{2}-\d{4}$` solutions disagree on them. (The doctest `'04-0-2040'` is included because
    day `0` is invalid under all interpretations.)
- **Comparison**: Strict `bool` equality.
- **Timeout**: `5.0 s`.

### `P126` — `is_sorted(lst)`
- **Valid inputs**: Lists of non-negative integers (`>= 0`), including empty `[] -> True`, singletons,
  `0` values (catching falsy-zero bugs), single and multiple distinct values each appearing twice
  (`-> True`), any value appearing three or more times at start/middle/end (`-> False`), unsorted
  lists at start/middle/end, and multi-digit/large integers (catching lexicographical sorting or
  small fixed-size count arrays).
- **Ambiguities & exclusions**: Negative integers and floats are excluded per "Assume no negative
  numbers and only integers".
- **Comparison**: Strict `bool` equality.
- **Timeout**: `5.0 s`.

### `P127` — `intersection(interval1, interval2)`
- **Valid inputs**: Pairs of closed integer intervals `(start, end)` with `start <= end`, covering
  disjoint intervals in both orders (including negative coordinates where `abs(r - l)` would be
  prime, catching missing non-intersection checks), touching/degenerate length-0 intervals,
  length-1 intervals (not prime), length-2 intervals (smallest prime), nested intervals in both
  orders, negative coordinates, prime lengths up to `1009`, and composite lengths including prime
  squares (`4, 9, 25, 49, 121`) and odd semiprimes (`15, 21, 143`).
- **Ambiguities & exclusions**: Reversed intervals (`start > end`) are excluded per the assumption
  "its start is less or equal its end". Lengths are kept `<= 1009` so any valid primality test
  (including simple $O(L)$ trial division) finishes quickly.
- **Comparison**: Exact `str` equality (`"YES"` or `"NO"`, case-sensitive).
- **Timeout**: `5.0 s`.

### `P128` — `prod_signs(arr)`
- **Valid inputs**: Lists of integers covering empty list `[] -> None`, singletons (`[0] -> 0`,
  `[5] -> 5`, `[-5] -> -5`), zeros in various positions (`-> 0`, never `None`), all-positive lists,
  even and odd counts of negative numbers, zero-sum lists (`[-1, 1] -> -2`, catching `sum(arr)`
  instead of `sum(abs(x))`), and arrays up to 52 elements.
- **Comparison**: `res is None` for empty input; strict `int` equality otherwise.
- **Timeout**: `5.0 s`.

### `P135` — `can_arrange(arr)`
- **Valid inputs**: Lists of distinct integers (strictly no duplicate values), covering empty `[] -> -1`,
  singletons, pairs, strictly ascending lists (catching `i = 0` wrap-around `arr[0] < arr[-1]`),
  strictly descending lists, multiple drops (verifying the *largest* index is returned), arrays where
  `arr[i] != i` (catching returning value instead of index), drops at the final element (catching
  `range(1, len(arr) - 1)`), and arrays with an early drop followed by an ascending tail smaller than
  `arr[0]` like `[10, 1, 2, 3] -> 1` (catching comparisons against running maximum or `sorted(arr)`).
- **Ambiguities & exclusions**: Arrays with duplicate values are excluded per "The given array will
  not contain duplicate values".
- **Comparison**: Strict `int` equality.
- **Timeout**: `5.0 s`.
