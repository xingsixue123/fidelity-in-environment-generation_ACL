# Hidden grader decisions

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"`.  This file records how it
runs submissions, how answers are compared, and the test focus for each task.

## Execution model

- The submitted text is written **verbatim** to `submission.py` in a fresh temporary
  directory.  Nothing is extracted from it: markdown fences, prose, body-only fragments,
  and missing imports are therefore ordinary syntax/name errors and FAIL.
- A separate `sys.executable` process runs a small harness.  The harness compiles and
  executes the submitted source as a module named `__submitted__`.  Consequently
  `__name__ != "__main__"`, so code guarded by `if __name__ == "__main__":` is **not**
  executed.  The submission never runs in the grader process.
- The child is started with `-I`, `cwd` set to the temporary directory, a minimal
  environment, `stdin=/dev/null`, and stdout/stderr discarded.  A submission cannot see
  expected answers; they are computed by the trusted parent.
- No imports, stub bodies, helper functions, or `poly` are injected.  The program itself
  must define a callable bound to the task's function name (the last binding wins).  A
  missing/non-callable name, an exception at import time, or an exception on any test
  input gives FAIL.
- Only the return value is checked.  Mutating an argument in place is allowed.
- Each test input has its own wall-clock limit of **4 s** (all reference calls take
  milliseconds, so `max(4 s, 4x reference)` is 4 s).  There is no retry.  A per-input
  timeout FAILs the whole submission.  A timeout that the submission catches is turned
  into an immediate hard exit on the next alarm.
- Loading the module has a 5 s setup limit.  As a last-resort safety valve, the parent
  kills the child after `min(5.5 + 4.5*n + 4, 30)` seconds, where `n` is the number of
  inputs; this only affects code that disables the alarm or blocks in uninterruptible C
  code.  Normal correct/wrong submissions finish in milliseconds; an ordinary infinite
  loop is stopped at 4 s.
- Results are transported as JSON with explicit type tags (int, float, bool, str, None,
  list, tuple, Decimal, Fraction).  They are never unpickled.  Oversized/deep results and
  arbitrary objects are treated as invalid.  NumPy integer/floating/bool scalars are
  accepted and converted to their Python values.
- No OS sandbox, memory `rlimit`, or process `rlimit` is imposed.  The child's cwd, env,
  stdin, and output are isolated, and expected data never enters the child.  Deliberate
  tampering with the grader's files is outside the threat model.
- Tests are deterministic and a submission is run once; nondeterministic submissions are
  not retried.

## Comparison rules

- Scalars use ordinary Python `==`.  Thus `15.0` equals `15`, `True`/`False` equal
  `1`/`0`, and a NumPy integer equal to an int is accepted.
- Container types must match exactly at every level: a returned list where a tuple is
  expected, or a tuple/generator where a list is expected, FAILs.  Lengths must match.
  Container elements are then compared with the scalar rules.
- `None` must be exactly `None`; in particular `prod_signs([])` must not return `0`.
- `P002` (`truncate_number`) passes if `abs(answer - (number - int(number))) <= 1e-6`.
  Tiny inputs (including subnormals such as `5e-324`) and integer-valued inputs `1.0`,
  `1e9`, and `2.9e9` are included.
- `P032` (`find_zero`) is judged only by the residual
  `abs(sum(coeff * math.pow(x, i) for i, coeff in enumerate(xs))) <= 1e-4`, computed
  exactly as in the stub's `poly`.  The answer must be a finite real number; complex,
  NaN, infinity, and non-numeric answers FAIL.  If every coefficient is zero, any finite
  numeric answer passes.
- `P099` (`closest_integer`) converts the string with `float()` and rounds halves away
  from zero.  The expected value is therefore the float-derived integer; exact-decimal
  arithmetic FAILs on the tested values beyond `2**53`.

## Per-task test focus

- **P000 `has_close_elements`** — brute-force reference using strict `abs(a-b) < t`.
  Includes empty and one-element lists, duplicates, negatives, exact-boundary pairs
  (`[1,2,3,4,5]`, `1.0` -> False), and float-rounding cases
  (`[1,2,3,2.9,5,6]`, `0.1` -> False; `[0.1,0.5,1,1.5,2]`, `0.4` -> False).
  Thresholds are positive.  Result compared with `==` (bool/int acceptable).
- **P002 `truncate_number`** — compares within absolute tolerance `1e-6` as above.
  Every input is a positive float, including `1e-13`, `1e-300`, `1e-323`, `5e-324`,
  `1.0`, `1e9`, `2.9e9`, and ordinary fractional values.
- **P006 `parse_nested_parens`** — maximum depth per space-separated balanced group.
  The empty string maps to `[]` (not `[0]`).  No leading/trailing/repeated spaces are
  tested.  Result must be a list of ints.
- **P009 `rolling_max`** — running maxima over integer lists, including `[]`, one item,
  all-equal, decreasing, and negative values.  Result must be a list, not tuple/generator.
- **P022 `filter_integers`** — only values whose type is exactly `int` are kept.  True/False,
  `None`, floats (including `3.0`), strings, dicts, and nested lists are dropped; booleans
  do not sneak in through `isinstance(v, int)`.
- **P023 `strlen`** — Python `len()` in code points.  Includes empty/ASCII strings,
  accented Latin text (26 code points in the included example), emoji, CJK, Cyrillic,
  a combining sequence, and a 500-character string.  UTF-8 byte lengths FAIL.
- **P032 `find_zero`** — integer coefficient lists of even length, including large
  coefficients (up to about `1.8e9`), polynomials with several real roots, a zero top
  coefficient (list ending in `0`), sparse lists, all-zero lists of lengths 2, 4, 8, and
  20, sparse degree-19 polynomials of the maximum 20-entry length, and simple real roots
  that require nearly full double precision.  Any real root is
  accepted; residual is the only criterion.  Every nonzero test polynomial has at least
  one simple sign-changing real root.
- **P039 `prime_fib`** — `n = 1..12`, including `prime_fib(12) = 99194853094755497`.
  The limit is 4 s: trial division up to `p` or up to `sqrt(p)` FAILs on `n=12`; a fast
  primality test (e.g. Miller-Rabin) or a correct table passes.
- **P052 `below_threshold`** — strict `x < t`.  An element equal to `t` is not below.
  Includes empty lists with `t = 5, 0, -1` (all True), negatives, and positive/negative
  thresholds.
- **P063 `fibfib`** — `fibfib(0)=0`, `fibfib(1)=0`, `fibfib(2)=1`, through `n=102`.
  Exponential recursion times out; iterative or memoised recursion passes.  Result must
  equal the exact integer.
- **P076 `is_simple_power`** — exact integer powers, no floating logarithms.  Includes
  `(0,0)->True`, `(0,2)->False`, `(1,0)->True`, `(-1,0)->False`, `(16,-2)->True`,
  `(-2,-2)->True`, `(-8,2)->False`, `(125,5)->True`, values around `1e21`, and
  much larger exact powers such as `2**100`.
  `x == 1` is always True.  Negative bases require the correct exponent parity.
- **P099 `closest_integer`** — strings accepted by `float()`.  Includes trailing zeros,
  leading zeros, trailing/leading dots, `-0`, exact `.5` ties (away from zero), negative
  ties, and very long digit strings.  The value `'39456789009000000001'` must produce
  `39456789008999997440` (float semantics).  Leading `+`, exponents, and surrounding
  whitespace are not tested.
- **P102 `choose_num`** — largest even integer in `[x,y]`, `-1` when none.  Both
  arguments are positive integers, including `x > y`, equal values, odd singletons, and
  ranges near `1e6`.
- **P112 `reverse_delete`** — delete every character appearing in `c`, then palindrome
  test.  Result must be a tuple `(str, bool)`, not a list.  Includes empty `s`, empty `c`,
  deleting everything (`('aaa','a') -> ('', True)`), repeated characters, and Unicode.
- **P123 `get_odd_collatz`** — sorted odd terms of the Collatz sequence, including `1`.
  Includes `n=1` (`[1]`), even starts, `n=27`, `10**34`, `2**100`, `3**40`, and a 34-digit
  value with a 961-step sequence.  Result must be a list of ints; duplicates are not
  expected.
- **P124 `valid_date`** — strict ASCII `mm-dd-yyyy`: length 10, hyphens at indices 2 and
  5, zero-padded 2-digit month/day, 4-digit year.  Month 1–12; day limits 31/30/29 by
  month; February 29 is valid in every year; the year's value is not checked.  One-digit
  parts, short/long years, whitespace/newlines, wrong separators, month 00/13, and day
  00/out-of-range FAIL.
- **P126 `is_sorted`** — non-decreasing order and no value occurring more than twice.
  `[1,2,2,3,3,4] -> True`, `[1,2,2,2,3,4] -> False`.  Includes `[]`, singletons,
  duplicates, and descending prefixes.  Inputs are non-negative integers.
- **P127 `intersection`** — intervals are 2-element **lists** `[start,end]`.  Length of the
  closed intersection is `min(ends) - max(starts)`; `0` for touching intervals; `-1`
  (no intersection) means `"NO"`.  Prime lengths return `"YES"`.  Includes lengths 0–10
  and large arguments: primes `1000000007`, `1000000009`, `1100000009`, `999999937`, plus
  large composite lengths.  A linear scan up to `n` times out; a `sqrt(n)`-bounded test
  passes.
- **P128 `prod_signs`** — `None` exactly for `[]`; otherwise `(product of signs) *
  (sum of magnitudes)`, with a zero making the sign product zero.  Includes positives,
  negatives, zeros, multiple negatives, and large integers.
- **P135 `can_arrange`** — largest index `i` with `arr[i] < arr[i-1]`, else `-1`.  Includes
  `[]`, singletons, increasing arrays, one descent, several descents (returns the last),
  and a descent at index 1.

## Additional notes

- Test inputs and expected values are generated from trusted reference implementations
  embedded in `verifier.py`; they are not read from submission-visible files.
- The grader is written for Python 3.12 but was exercised locally on Python 3.10; the
  semantics used here are common to both.  NumPy scalar acceptance is implemented and is
  used only if NumPy is available in the grading environment.
