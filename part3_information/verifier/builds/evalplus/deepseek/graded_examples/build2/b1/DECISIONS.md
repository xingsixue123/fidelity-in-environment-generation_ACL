# Grader decisions

## Execution model (all tasks)

- `verify(task_id, code)` returns `"PASS"` or `"FAIL"` and never raises.
- The submitted program is written to a fresh temporary directory and loaded in a
  **separate subprocess** (`sys.executable -I`).  The grader process never
  executes submitted code.
- The subprocess writes per-call results to a JSON file incrementally.  A missing
  function, import/syntax error, exception, non-serialisable return value,
  process kill, or a call that exceeds the time limit all mean `FAIL`.
- Per-call limit: **4.0 s** via `SIGALRM` inside the subprocess (the same order of
  magnitude the reference examples used).  There is also a hard overall wall-clock
  cap of **25 s** per `verify` call.  The runner stops after the first call that
  raises or times out.  Heavy/edge calls are placed first so hangs are detected
  quickly.
- Submitted stdout/stderr are discarded.  Return values are serialised with size
  caps (100k items, 1M string chars, 100k-bit ints); exceeding a cap is `FAIL`.
- Comparisons are structural: lists/tuples elementwise; `None` exact; strings
  exact; integers exact (Python `==`, so `False == 0` / `True == 1` are accepted
  as they would be by an `==`-based reference); floats use `math.isclose` with
  `rel_tol = 1e-9` by default and `abs_tol = 0`.  Booleans compare with `==`.

## Per task

- **P000 `has_close_elements`** — input: list of numbers (empty, singleton,
  negatives, duplicates) and a threshold.  "Closer than" is strict
  `abs(a-b) < threshold`; equal distance at the threshold is not close (this is
  what makes `([1,2,3,4,5], 1.0) -> False`).  All pairs, not just adjacent.
- **P002 `truncate_number`** — input: positive floats, including the subnormal
  `1e-323`.  Expected value is `number - int(number)`.  Floats compared with
  `rel_tol = 1e-7`, `abs_tol = 0` so a tiny non-zero fractional part is not
  allowed to compare equal to zero.
- **P006 `parse_nested_parens`** — input: balanced parenthesised groups separated
  by whitespace.  Uses `str.split()` semantics, hence `'' -> []` and extra
  whitespace is ignored.  Output is a list of maximum depths.
- **P009 `rolling_max`** — input: lists of integers, including empty and
  all-negative lists.  `[] -> []`; running maximum (negative values are not
  seeded with 0).
- **P022 `filter_integers`** — input: arbitrary Python values.  Keep exact
  `int` values only; `bool` is a subclass of `int` and is explicitly excluded
  (`True`/`False` must not appear in the result).
- **P023 `strlen`** — input: strings (empty, unicode, newlines, long).  Exact
  integer length.
- **P032 `find_zero`** — input: coefficient lists with an even number of entries
  and a non-zero leading coefficient (odd degree, so a real root exists).  Any
  finite numeric `x` with `poly(x) ~= 0` is accepted; the polynomial is evaluated
  by the grader (ascending `math.pow` and Horner) on the grader's own copy of the
  coefficients, with the tolerance `1e-5 * sum(|c_i| * |x|^i) + 1e-6`.  **Known
  divergence from the samples:** the reference examples reject two accurate
  bisection roots on ill-conditioned degree-11 polynomials and accept a
  submission that passes only because it empties the coefficient list.  The task
  only asks for *a* zero, so this grader checks for an actual zero of a fresh
  copy of the coefficients rather than reproducing that quirk.
- **P039 `prime_fib`** — input: `n = 1..12`.  Expected values are the first 12
  Fibonacci numbers that are prime (`2, 3, 5, 13, 89, 233, 1597, 28657, 514229,
  433494437, 2971215073, 99194853094755497`).  `n = 12` is first so trial
  division up to `sqrt(1e17)` exceeds the 4 s limit, matching the sample.
- **P052 `below_threshold`** — input: lists of numbers (including empty) and a
  threshold.  Strictly below: `all(x < t)`; `[] -> True`, `[1,3], 3 -> False`.
- **P063 `fibfib`** — input: `n` in `{0..10, 20, 57, 100}`.  `n = 57` and `100`
  are early so naive recursion times out.  Exact integer results.
- **P076 `is_simple_power`** — input: integers `x, n`.  `x` is a simple power of
  `n` iff `n**k == x` for some integer `k >= 0`.  Consequences used by the
  tests: `x == 1` is always a power (`k = 0`); `n == 1` works only for `x == 1`;
  negative bases are allowed (`(-2)**1 == -2`); `(82, 1)` must terminate with
  `False` rather than loop forever.  Zero-valued inputs are not tested.
- **P099 `closest_integer`** — input: strings representing numbers.  Parsed with
  `float` (the reference does this: the huge `-578000000007654321.12345` example
  expects the float-rounded answer, not the exact decimal one), then rounded to
  nearest with ties away from zero.  Exact integer result.
- **P102 `choose_num`** — input: integers `x, y`.  Returns the largest even
  integer in `[x, y]`, or `-1` when `x > y` or the range contains no even number.
- **P112 `reverse_delete`** — input: two strings.  Delete every occurrence of
  every character of `c` from `s`, then return `(result, result is palindrome)`.
- **P123 `get_odd_collatz`** — input: positive integers, including the 34-digit
  value from the sample.  Uses integer arithmetic; returns the sorted odd terms
  of the Collatz trajectory including `1`.  The huge value is tested first so
  float-based (`/ 2`) implementations fail/loop.
- **P124 `valid_date`** — input: a string.  Valid iff it full-matches
  `dd-dd-dddd` (two-digit month, two-digit day, four-digit year, `-` separators),
  month in `1..12`, and day in `1..31` / `1..30` / `1..29` for the corresponding
  months.  Following the stated rule literally, February 29 is allowed in every
  year (no leap-year logic).  Empty strings, wrong separators, wrong widths and
  extra components are invalid.
- **P126 `is_sorted`** — input: lists of non-negative integers (including empty).
  True iff non-decreasing and no value occurs more than twice.  `[] -> True`.
- **P127 `intersection`** — input: two closed integer intervals
  `(start, end)` with `start <= end` (the samples also pass lists).  The
  intersection length is `min(end1, end2) - max(start1, start2)`.  Return
  `"YES"` iff the intervals overlap and that length is prime, otherwise `"NO"`.
  Large lengths (up to `2^31-1`) are included so an O(length) prime test times
  out; a `sqrt`-bounded or Miller-Rabin test passes.
- **P128 `prod_signs`** — input: lists of integers (including empty and zeros).
  `[] -> None`; a zero makes the sign product 0; result is
  `(product of signs) * (sum of magnitudes)`.
- **P135 `can_arrange`** — input: lists of distinct integers (including empty).
  Returns the largest index `i >= 1` with `arr[i] < arr[i-1]`, else `-1`.
