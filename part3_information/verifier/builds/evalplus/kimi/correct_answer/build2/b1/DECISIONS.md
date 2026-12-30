# Grading decisions

## General

Each call launches a fresh, isolated Python interpreter with `sys.executable -I`.
Submission output is discarded, the source is limited to 2,000,000 characters,
the worker has an 8-second CPU limit and a 1 GiB address-space limit, and the
parent enforces a 12-second wall-clock timeout. A timed-out process group is
killed. Syntax errors, import-time exits or exceptions, missing/non-callable
functions, test exceptions, wrong results, and timeouts all produce `FAIL`.
The worker's success exit status is distinct from ordinary successful process
termination. Unknown task ids and non-string source produce `FAIL`; `verify`
catches all exceptions so that it always returns `PASS` or `FAIL`.

Tests use the supplied examples plus fixed boundaries and seeded generated
cases. Inputs are freshly copied between calls. Exact results are compared
recursively with type sensitivity, so (for example) `True` does not substitute
for `1`. Functions are not required to preserve their input arguments because
the statements do not explicitly require that. Only the named task function is
required; helpers are optional.

## Per-task contracts

- **P000**: Finite integer/float lists and real thresholds are tested, including
  empty/singleton inputs, duplicates, negative values, strict boundary equality,
  and nonpositive thresholds. Returns `True` exactly when some unordered pair
  has absolute difference strictly below the threshold.
- **P002**: Finite positive floats are tested. The expected result is the
  fractional part from `math.modf`, with a tight relative tolerance to allow
  equivalent floating-point formulas. Exact integers have fractional part zero.
- **P006**: Inputs are empty/whitespace-only strings or space-separated balanced
  parenthesis groups; general whitespace between groups is accepted. Each result
  is the maximum running depth, including a depth-1000 group.
- **P009**: Integer lists, including empty, singleton, all-negative, repeated,
  and generated lists, must produce the running maximum at every position.
- **P022**: Exact built-in `int` objects are retained in original order.
  Booleans are excluded despite subclassing `int`; other numeric types and
  non-numeric objects are also excluded.
- **P023**: Length means Python Unicode code-point length, not UTF-8 byte length.
  Empty, control-character, combining-character, non-BMP, and long strings are
  covered.
- **P032**: Only the guaranteed domain is used: an even-length coefficient list
  with an odd-degree polynomial and real coefficients. A result is accepted if
  it is a finite real approximation to any real root of the test polynomial
  (relative/absolute tolerance `2e-6`). Tests include linear, cubic, quintic,
  repeated-root, negative-root, zero-root, and irrational-root cases; the
  separate `poly` helper is not required.
- **P039**: Positive `n` from 1 through 11 are tested against the first eleven
  prime Fibonacci numbers. This covers values beyond the docstring examples
  without requiring an unnecessarily expensive search for later entries.
- **P052**: Numeric lists and integer thresholds are tested. Every item must be
  strictly below the threshold; the empty list vacuously returns `True`.
- **P063**: Nonnegative `n` are tested against an independently generated
  tribonacci-style table with bases 0, 0, 1. Exact integer equality is required
  through `n=1500`, enforcing the requested efficient computation.
- **P076**: Integer bases `n >= 1` and integer `x` (including zero/negative
  rejection cases) are tested. `x=1` is always true via exponent zero; for
  `n=1`, no other positive `x` qualifies. Large exact powers and adjacent
  non-powers catch floating-point and rounding implementations.
- **P099**: Finite numeric strings, surrounding whitespace, signs, decimals,
  and scientific notation are accepted. Exact half-way cases round away from
  zero. High-precision values and very large integers are included, so binary
  `float` rounding must not change the mathematical result.
- **P102**: `x` and `y` are positive integers, consistent with integer range
  enumeration in the task. The inclusive reversed/empty ranges, odd/even equal
  endpoints, and large values are covered. Return the greatest even integer in
  range or integer `-1`.
- **P112**: Deletion is by exact character membership, followed by an exact,
  case-sensitive palindrome check. Empty/all-deleted, whitespace, Unicode, and
  generated strings are covered.
- **P123**: Positive integer inputs are used. The odd terms, including the
  initial and final `1` where applicable, are deduplicated and sorted. Tests
  include powers of two and longer Collatz trajectories.
- **P124**: The format is exactly two ASCII month digits, two ASCII day digits,
  and four ASCII year digits separated by hyphens. No calendar leap-year rule
  is added: February 1--29 is valid in every year. April, June, September, and
  November allow 30 days; year `0000` is valid under the stated format rules.
- **P126**: Nonempty or empty nonnegative integer lists are nondecreasing and
  each value may occur at most twice. Multiple distinct duplicated values are
  allowed; a third occurrence fails.
- **P127**: Closed intervals use geometric length `min(end)-max(start)`, not an
  inclusive integer-point count. Touching or disjoint intervals and lengths 0,
  1, and composite numbers return `NO`; prime lengths return `YES`.
- **P128**: Empty input returns `None`. Otherwise the sum of absolute values is
  multiplied by the product of signs; any zero forces zero, and large integers
  require exact arithmetic.
- **P135**: Duplicate-free integer arrays, including empty/singleton and
  negative values, are used. Return the greatest index `i` for which
  `arr[i] < arr[i-1]`, or `-1` if there is none.
