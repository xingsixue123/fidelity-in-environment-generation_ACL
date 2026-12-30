# Grader decisions

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"`.  All test
inputs are generated deterministically (fixed `random.Random` seeds) and all
expected answers are computed by reference implementations inside the grader.
No network, external packages, or submitted helper files are used by the
grader.

## Global behaviour

- **Execution model.** `code` is written unchanged to a temporary file and
  executed with a fresh `sys.executable` subprocess (`python -c ...`).
  The grader process never `exec`s submitted code.  The child runs in a
  temporary working directory with stdin `/dev/null`, stdout/stderr discarded,
  and is killed (together with its process group) if it exceeds the hard
  deadline.
- **No extraction, no imports added.** The source is compiled and executed
  exactly as submitted.  Markdown fences or prose cause a `SyntaxError`, and
  missing imports cause the resulting `NameError`; both are FAILs.  A missing
  or non-callable function name is a FAIL.  The last module-level binding of
  the required name wins (so `strlen = len` works).
- **Module code.** The child uses `__name__ == "__main__"`, i.e. the submission
  is executed like a normal Python program.  Top-level code and
  `if __name__ == "__main__":` blocks therefore run.  An exception, `input()`
  on the closed stdin, or a hang there is a FAIL.  Leftover printing is
  harmless (stdout is discarded).  A top-level `SystemExit` is tolerated and
  the function defined before it is still graded; an exception raised by a
  tested function call is always a FAIL and stops further testing.
- **Time limits.** Module setup and every individual test call get 4 seconds.
  There is no retry.  Exceeding the limit on any input is a FAIL.  A 27-second
  parent-side deadline is a safety net for code that defeats the in-process
  alarm; it is far above the intended cost of all tests.  The child also gets
  a best-effort 8 GiB address-space limit and a CPU-time limit.
- **Comparison.** Return values are serialised with an explicit type tag.
  Scalars are compared with ordinary Python `==`; therefore `15.0` for `15`,
  `1`/`0` for `True`/`False`, NumPy scalar values, etc. are accepted.
  Containers must have exactly the expected kind: a tuple where a list is
  expected (and vice versa) FAILs, including nested containers.  A generator
  or other object is never equal to a list.  Only the returned value matters;
  mutating arguments in place is allowed.
- **Reproducibility.** Each submission is run once.  The tests and expected
  values are deterministic, but a nondeterministic submission is not retried.
- **Untrusted-code protection.** Submissions can still read/write files
  reachable by the operating system if they actively try; the grader protects
  against accidental misbehaviour (loops, crashes, printing, memory growth,
  process escape via a separate session) rather than serving as a security
  sandbox.

## Per-task decisions

### P000 `has_close_elements`
Lists of floats and positive float thresholds.  The condition is strict
`abs(a-b) < threshold`.  Empty and one-element lists return `False`.  Exact
boundary and float-rounding cases are included; an implementation using
`<=`, exact rationals, or a different rounding convention fails.

### P002 `truncate_number`
Positive floats from tiny subnormals (down to `5e-324`) up to `2.9e9`,
including integer-valued inputs (`1.0`, `1000000000.0`).  Expected value is
`number - int(number)`; the result passes if it is within absolute `1e-6` and
finite.  `0.0` for non-integral inputs fails.

### P006 `parse_nested_parens`
Single-space-separated groups of balanced parentheses, plus the empty string
(expected `[]`).  No leading, trailing, or repeated spaces are tested.  The
result must be a list of ints (tuples fail).

### P009 `rolling_max`
Lists of ints, including empty lists, negatives, duplicates, and descending
data.  The result must be a list of ints (a tuple or generator fails).

### P022 `filter_integers`
Mixed lists containing ints, bools, floats (including integer-valued floats),
strings, `None`, lists and dicts.  Only elements with `type(x) is int` are
kept; `True`/`False` and `3.0` are dropped, and ints inside nested lists are
not extracted.  The result must be a list.

### P023 `strlen`
Strings of length 0 to about 300, including accented characters, combining
characters, emoji, whitespace and newlines.  Expected length is Python
`len()` in code points.  The return value must compare equal to that int.

### P032 `find_zero`
Even-length integer coefficient lists of length 2 to 20, including large
coefficients (up to `1.9e9`), trailing zero coefficients, multiple real
roots, close/ill-conditioned roots, a double root with no sign change, and
the all-zero lists.  The returned value must be a finite real number for
which the reference `poly` (the stub's implementation using `math.pow`) has
`abs(poly(xs, x)) <= 1e-4`.  Any real root is accepted.  For all-zero inputs
any finite value passes; NaN/inf do not.  No `poly` helper is supplied to the
submission.

### P039 `prime_fib`
`n = 1` through `12`.  The reference generates Fibonacci numbers and uses a
deterministic Miller-Rabin primality test.  `prime_fib(12)` must return
`99194853094755497`.  Purely trial-division solutions are expected to time
out on the larger cases and FAIL.

### P052 `below_threshold`
Integer lists and integer thresholds, including empty lists and negative
thresholds.  The condition is strict `x < t`; an element equal to the
threshold makes the answer `False`.  Empty lists return `True`.

### P063 `fibfib`
`n = 0, 1, 2, ...` up to `102`.  Expected values are computed iteratively.
Plain exponential recursion times out on the larger inputs; memoised
recursion (depth about 102) is fine.

### P076 `is_simple_power`
Integer `x` and `n`, including zero/negative values.  Expected semantics:
`x == 1` is always true; `(0,0)` is true; `(0,n)` for `n != 0` is false;
negative bases are handled with exact integer exponentiation.  Large values
(`2**72`, `3**45`, `5**31`, `7**25`, ...) are included to reject
floating-point logarithm shortcuts.

### P099 `closest_integer`
Strings accepted by `float()`, with plain digits, leading/trailing zeros, a
trailing or leading dot, and `-0`.  No leading `+`, exponent notation, or
whitespace is tested.  Expected answers are computed after `float(value)`;
ties round away from zero.  Values beyond `2**53` follow the float result, so
exact decimal arithmetic can fail.

### P102 `choose_num`
Positive integer arguments up to `1000001`, including `x > y`, one-value
ranges, width-12000 ranges, and odd endpoints.  Returns the largest even
integer in `[x,y]` or `-1`.

### P112 `reverse_delete`
String pairs over an ASCII alphabet plus some Unicode.  Expected value is
`(result_string, is_palindrome)`, and the top-level container must be a tuple;
returning a two-element list fails.

### P123 `get_odd_collatz`
Positive integers up to about `1e34` (trajectories up to about 961 steps).
Returns a sorted list of distinct odd Collatz terms including `1`.  The result
must be a list (tuples fail).  A `RecursionError` is an ordinary failure.

### P124 `valid_date`
Strict `mm-dd-yyyy`: length exactly 10, hyphens at positions 3 and 6, ASCII
two-digit month and day and four-digit year.  Month must be 1-12; days are
limited by month with February always allowing 29.  The year value is not
checked (`0000` is valid).  Leading/trailing whitespace, one-digit parts,
wrong separators and short/long years are false.  Non-ASCII digits are not
tested; the reference would reject them.

### P126 `is_sorted`
Lists of non-negative ints.  `True` requires non-decreasing order and no value
appearing more than twice.  Thus `[1,2,2,3,3,4]` is true but
`[1,2,2,2,3,4]` is false; the empty list is true.

### P127 `intersection`
Intervals are two-element lists `[start, end]` with `start <= end`; closed
intervals.  The length used is `min(end) - max(start)`, clamped to zero when
the intervals do not overlap.  The answer is `"YES"` exactly when that length
is prime.  Lengths range up to about `1.1e9`, including large primes and a
large prime square; a linear scan to `n` times out, while trial division to
`sqrt(n)` is fast enough.

### P128 `prod_signs`
Integer lists, including negatives and zeros.  Empty input must return exactly
`None`; zero anywhere in the input gives `0`.  The result is an int computed
as `(sign product) * (sum of magnitudes)`.

### P135 `can_arrange`
Lists of distinct integers (the statement promises no duplicates).  Returns
the largest index `i >= 1` with `arr[i] < arr[i-1]`, or `-1` if there is none.
Sorted lists (including empty and single-element lists) return `-1`.
