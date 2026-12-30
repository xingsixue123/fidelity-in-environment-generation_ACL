# Grader Design Decisions

This document records the execution policy, input-domain boundaries, output comparison rules, and time limits implemented in `verifier.py`.

## Global Grader Policy

- **Process isolation & timeout**: Every `verify(task_id, code)` call executes the submitted source in a fresh child subprocess launched via `sys.executable` inside an empty temporary working directory (`start_new_session=True`, `stdout=DEVNULL`, `stderr=DEVNULL`, `sys.stdin` replaced with an empty stream). Each call has an **8.0 second** total wall-clock timeout (well under the ~30 s ceiling; valid submissions finish in ~10–100 ms). On completion or timeout, the child's entire process group is terminated via `SIGKILL` and the temp directory is removed.
- **No-raise guarantee & tamper resistance**: `verify` validates `task_id` and `code` types, enforces a 5 MB cap on `code` and a 2 MB cap on subprocess responses, and catches all exceptions, always returning `"PASS"` or `"FAIL"`. Test expected values and comparators stay strictly in the parent process: the child receives only test inputs and returns type-tagged primitive encodings over a private OS pipe (marked non-inheritable before untrusted code runs) authenticated with a per-run random nonce.
- **Namespace & mutation isolation**: Submitted code is compiled and executed in a fresh module namespace with `__name__ == "__submission__"` so `if __name__ == "__main__":` blocks do not trigger interactive I/O or unrelated code. Test inputs are freshly decoded for every test case so in-place input mutation by a submission cannot corrupt subsequent tests.
- **Strict output types with NumPy scalar interoperability**: Because Python `bool` subclasses `int` (`True == 1`) and `float` equals `int` (`3.0 == 3`), the grader verifies exact primitive types (`bool`, `int`, `float`, `str`, `None`, `list`, `tuple`). Standard NumPy scalar equivalents (`np.bool_`, `np.integer`, `np.floating`) are accepted wherever the corresponding Python scalar is expected; non-finite floats (`NaN`, `±inf`), generators, NumPy arrays where `list` is required, and custom subclasses with overridden `__eq__` are rejected.
- **Single-threaded numeric environment**: Subprocesses set `OPENBLAS_NUM_THREADS=1`, `OMP_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, and `NUMEXPR_NUM_THREADS=1` to avoid thread-pool overhead or address-space exhaustion when a submission imports `numpy`.

---

## Per-Task Decisions

All tasks use the global **8.0 s** per-submission subprocess timeout.

### P000 — `has_close_elements(numbers: List[float], threshold: float) -> bool`
- **Valid inputs**: Lists of finite floats (including empty `[]`, singletons, negative numbers, duplicates, unsorted lists, and medium lengths up to 150) paired with non-negative finite thresholds (`threshold >= 0.0`, including `0.0`). Negative thresholds are excluded to avoid penalizing defensive distance-threshold checks.
- **Boundary & float precision**: "Closer than" means strict `<` (`abs(a - b) < threshold`). Exact equality boundaries (`abs(a - b) == threshold`) use IEEE-754 binary-exact values (e.g., `0.25`, `0.5`, `1.0`, `2.0`) so exact arithmetic and `float64` agree; randomized cases keep a `> 1e-5` margin away from `threshold`.
- **Complexity**: List lengths stay `<= 150` so both `O(n log n)` sorting and `O(n^2)` pairwise implementations easily pass.
- **Comparison**: Exact `bool` equality.

### P002 — `truncate_number(number: float) -> float`
- **Valid inputs**: Strictly positive finite floats (`number > 0.0`), including integer-valued floats (`1.0`, `3.0`, `4.0`, `100.0` whose decimal part is `0.0`), values with fractional part `> 0.5` (`3.6`, `0.999999`), small floats formatted in scientific notation (`1e-5`, `1e-6`), and large floats (`123456.789`, `1000000.125`). Zero, negative numbers, and non-finite floats are excluded since the spec requires a positive floating-point number.
- **Comparison**: Finite real numeric (`float` or `int`, not `bool`) compared against `number % 1.0` via `math.isclose(..., rel_tol=1e-6, abs_tol=1e-9)`. This accepts both IEEE-754 arithmetic (`number % 1.0`, `number - int(number)`, `math.modf(number)[0]`) and `Decimal(str(number)) % 1`, while rejecting rounding errors, string-splitting failures on scientific notation, or returning `0.0` on `1e-6`.

### P006 — `parse_nested_parens(paren_string: str) -> List[int]`
- **Valid inputs**: Non-empty strings containing one or more balanced parenthesis groups made of `'('` and `')'`, separated by single spaces (nesting depths 1 through 12, including flat sibling groups like `'()()()()'` and multiple groups with increasing/decreasing/non-monotonic depths). Empty strings, leading/trailing spaces, multiple consecutive spaces, and unbalanced parentheses are excluded because `.split(' ')` and `.split()` legitimately disagree on empty segments and the docstring specifies space-separated groups.
- **Comparison**: Exact `list` of `int`s (non-`bool`).

### P009 — `rolling_max(numbers: List[int]) -> List[int]`
- **Valid inputs**: Lists of integers, including `[]` (returning `[]`), singletons, all-negative lists, zeros, duplicates, large negative integers (`-10**12`), monotonic sequences, and randomized lists up to length 150 (fast for both `O(n)` and `O(n^2)` implementations).
- **Comparison**: Exact `list` of `int`s (non-`bool`).

### P022 — `filter_integers(values: List[Any]) -> List[int]`
- **Valid inputs**: Lists mixing Python `int`s (positive, negative, zero, large, repeated) with non-integer types: `float` (including integer-valued floats `0.0`, `1.0`, `-5.0`), `str` (including numeric strings `'0'`, `'1'`, `'-5'`), `None`, `list`, `tuple`, `set`, `dict`, `bytes`, `complex`, and a custom `object()` instance.
- **Ambiguity excluded (`bool`)**: Python `bool` subclasses `int`, so `isinstance(x, int)` includes `True`/`False` while `type(x) is int` excludes them, and the docstring provides no `bool` examples. `bool` values are therefore deliberately omitted from test inputs so both idiomatic approaches pass.
- **Comparison**: Exact `list` of `int`s (strictly rejecting integer-valued `float`s like `[3.0]`).

### P023 — `strlen(string: str) -> int`
- **Valid inputs**: Arbitrary Python `str` values including `""`, spaces/tabs/newlines, leading/trailing whitespace, repeated characters, embedded NUL characters (`'\x00'`), multi-byte Unicode (accented Latin, CJK, emoji), and strings up to length 500 (safe even for recursive implementations).
- **Comparison**: Exact `int` (non-`bool`).

### P032 — `find_zero(xs: list)`
- **Helper availability**: Because `tasks/P032.py` pre-defines `poly(xs, x)`, the runner pre-populates the exact docstring `poly` in the submission's namespace before executing `code` (overwritten if the submission defines its own `poly`). Verification in the parent never uses the submission's `poly`.
- **Valid inputs**: Coefficient lists `xs` of even length (`2, 4, 6, 8`, i.e., odd degree 1–7) with non-zero leading coefficient `xs[-1] != 0`, including positive and negative leading coefficients, zero constant term, irrational roots, roots outside `[-1, 1]` and `[-10, 10]` (up to `±50`), multiple real roots, a triple root `(x - 2)^3`, float coefficients, and `x^3 - 2x + 2` (which traps unguarded Newton iteration starting at 0 or 1). Coefficients stay well-scaled (`|c| <= 125`, `max(|c|) >= 1`) so root-finding algorithms do not overflow `math.pow`.
- **Comparison**: Any real root is accepted. The parent checks that the result is a finite real number within a generous Cauchy bound, evaluates `P(x)` and `P'(x)` via 60-digit `Decimal` Horner's method, and accepts iff `|P(x)| <= 1e-4 * max(1, |P'(x)|)`.

### P039 — `prime_fib(n: int)`
- **Valid inputs**: 1-indexed positive integers `n = 1..11` (up to `prime_fib(11) = 2971215073`). This range catches prime-index shortcuts (`F_19 = 4181`, `F_31`, `F_37`, `F_41` are composite), hardcoding the 5 docstring examples, and small fixed sieves, while remaining very fast (~3 ms) for standard `O(sqrt(p))` trial division. `n >= 12` (`F_83 ≈ 9.9e16`) is excluded because `O(sqrt(p))` trial division takes tens of seconds there and the docstring does not ask for probabilistic primality testing.
- **Comparison**: Exact `int` (non-`bool`).

### P052 — `below_threshold(l: list, t: int)`
- **Valid inputs**: Lists of integers (including `[]`, singletons, negative integers, zero, large values `±10**9`, and violations at start/middle/end/exact boundary `x == t`) paired with integer `t`. Elements are kept as integers matching `t: int` and the docstring examples.
- **Boundary**: "Below threshold" means strict `< t`; empty list is vacuously `True`.
- **Comparison**: Exact `bool`.

### P063 — `fibfib(n: int)`
- **Valid inputs**: Non-negative integers `n` from `0` up to `100` (`0..10, 12, 14, 15, 20, 30, 50, 70, 100`).
- **Efficiency & recursion limit**: Because the docstring explicitly asks to **"efficiently compute"** `fibfib(n)`, `n = 50, 70, 100` rejects naive `O(1.84^n)` unmemoized recursion via timeout and catches `float64` / `int64` precision loss, while staying well below Python's default recursion limit (1000) so `@lru_cache`/memoized top-down recursion, iterative DP, and exact matrix exponentiation all pass in < 1 ms.
- **Comparison**: Exact `int` (non-`bool`).

### P076 — `is_simple_power(x, n)`
- **Valid inputs**: Positive integers `x >= 1, n >= 1`, including `n == 1` (`(1, 1) -> True`; `(x, 1) -> False` for `x > 1`), `x == 1` (`n**0 == 1 -> True`), swapped arguments, multiples that are not powers, and floating-point `math.log` precision traps (`(243, 3)`, `(125, 5)`, `(1000, 10)`, `(3**15, 3)`, `(2**54 + 1, 2)`, `(2**60, 2)`).
- **Ambiguity excluded**: Inputs with `x <= 0`, `n <= 0`, or non-integers are excluded because `0**0`, negative bases, negative exponents, and zero loops are underspecified and cause standard multiplicative-loop and division-loop implementations to disagree or loop infinitely.
- **Comparison**: Exact `bool`.

### P099 — `closest_integer(value)`
- **Valid inputs**: Clean standard decimal strings representing finite numbers well within `float64` precision (`|x| <= 10^6`, up to 4 fractional digits), covering positive/negative integers, `"0"`, `"0.0"`, `.5` ties for both even and odd integer parts (`"0.5"`, `"-0.5"`, `"1.5"`, `"-1.5"`, `"2.5"`, `"-2.5"`, `"14.5"`, `"-14.5"`), trailing zeros on ties (`"14.50"`, `"-14.500"`, `"0.50"`), and values just above/below `.5` (`".4999"`, `".5001"`). Non-standard string formats (`".5"`, `"5."`, `" 5 "`, `"1e5"`, `""`) and 17-digit IEEE-754 rounding traps (`"0.49999999999999994"`) are excluded.
- **Comparison**: Exact `int` (not `float`, `str`, or `bool`), with half-away-from-zero tie breaking.

### P102 — `choose_num(x, y)`
- **Valid inputs**: Positive integers `x >= 1, y >= 1` covering `x > y`, `x == y` (both even and odd), adjacent endpoints, odd/even endpoint combinations, and larger integers with spans `y - x <= 5000` (so both `O(1)` arithmetic and `O(y - x)` loop implementations pass quickly). Floats and non-positive numbers are excluded because standard `range`/`% 2` integer implementations assume positive integers consistent with the examples.
- **Comparison**: Exact `int` (non-`bool`).

### P112 — `reverse_delete(s, c)`
- **Valid inputs**: Arbitrary pairs of strings `(s, c)`, including empty `s`, empty `c`, all characters deleted (empty string is a palindrome -> `("", True)`), repeated characters, non-contiguous multi-character `c`, case sensitivity (`"Abba"` vs `"a"`), spaces/punctuation, and almost-palindromes.
- **Comparison**: Exact 2-element `tuple` `(str, bool)` (rejecting `list` return types).

### P123 — `get_odd_collatz(n)`
- **Valid inputs**: Positive integers `n` from `1` to `10000` (including `1`, powers of 2, odd/even starts, `27`, `871`, and `6171`). Keeping `n <= 10000` ensures intermediate Collatz values remain exact in `float64` (so `n / 2` followed by `int(n)` does not lose precision) and trajectory lengths stay `<= 261` (safe for recursive solutions).
- **Comparison**: Exact sorted `list` of `int`s (non-`float`, non-`bool`).

### P124 — `valid_date(date)`
- **Valid inputs**:
  - Valid (`True`) cases are strictly `mm-dd-yyyy` (2-digit zero-padded month and day, 4-digit year in `1999..2025`, no surrounding whitespace), covering min and max day boundaries of every month 1–12 and using leap years (`2000`, `2020`, `2024`) for February 29.
  - Invalid (`False`) cases cover empty/whitespace strings, wrong separators, wrong part counts, non-numeric text, `yyyy-mm-dd` and `dd-mm-yyyy` swaps, month `00` and `13`, negative components, day `0`/`00`, day `32` for every 31-day month, day `31` for every 30-day month (`04, 06, 09, 11`), and day `30`/`31` for February.
- **Ambiguities excluded**: Non-leap-year February 29 (`"02-29-2021"`), single-digit valid dates (`"3-11-2000"`), 2-digit years (`"03-11-20"`), year `"0000"`, and whitespace-padded valid dates (`" 03-11-2000 "`) are excluded because literal-rule `split+int`, strict `^\d{2}-\d{2}-\d{4}$` regex, and `datetime.strptime` implementations legitimately disagree on those boundary interpretations.
- **Comparison**: Exact `bool`.

### P126 — `is_sorted(lst)`
- **Valid inputs**: Lists of non-negative integers (`x >= 0`), including `[]`, singletons, `0`, pairs of duplicates (including multiple distinct pairs like `[1, 2, 2, 3, 3, 4] -> True`), triples (`[1, 2, 2, 2, 3, 4] -> False`), violations at start/end, unsorted lists with valid duplicate counts (`[1, 2, 2, 1] -> False`), and values up to `50000`. Negative numbers and floats are excluded per the docstring.
- **Comparison**: Exact `bool`.

### P127 — `intersection(interval1, interval2)`
- **Valid inputs**: Pairs of 2-integer tuples `(start, end)` with `start <= end`, covering touching (length 0), disjoint (negative `right - left`, including `-2`, `-3`, `-5` to catch `abs()` bugs), degenerate `(a, a)`, length 1, primes (`2, 3, 5, 7, 11, 13, 17, 97, 101, 7919`), prime squares (`4, 9, 25, 49, 121, 169, 7921`), odd composites (`15, 21, 91`), nested/identical intervals, negative coordinates, and shifted large coordinates with small span. Intersection lengths stay `<= 8000` so both `O(sqrt(L))` and `O(L)` primality checks finish well within timeout.
- **Comparison**: Exact case-sensitive `str` (`"YES"` or `"NO"`).

### P128 — `prod_signs(arr)`
- **Valid inputs**: Lists of integers, including `[]` (returning `None`), singletons (`[0]`, `[5]`, `[-5]`), all-positive, even and odd counts of negative integers, lists containing zeros, and lengths up to 100.
- **Comparison**: Exact `None` for `[]`, otherwise exact `int` (non-`bool`).

### P135 — `can_arrange(arr)`
- **Valid inputs**: Lists of **distinct** integers (no duplicates, per docstring), including `[]` (`-1`), singletons (`-1`), strictly increasing (`-1`), strictly decreasing, single drop at index `1` or at the last index, multiple drops (requiring the largest index), inputs where index != value (`[10, 20, 40, 30, 50]`), negatives, and zero.
- **Comparison**: Exact `int` (non-`bool`).
