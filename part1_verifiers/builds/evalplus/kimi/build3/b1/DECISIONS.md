# Grader decisions

## General policy

- `verify` accepts only the 20 listed task ids and source strings of at most 1,000,000 characters. Unknown ids, malformed input, missing functions, syntax errors, exceptions, non-callable replacements, wrong return types, and timeouts all produce `FAIL`.
- Each call starts a fresh `sys.executable` subprocess. Submission output is discarded. The parent uses a 10-second wall-clock timeout and kills the subprocess group on timeout. The worker also requests an 8-second CPU limit, a 512 MiB address-space limit, and a 1 MiB file-size limit. These are implementation limits, not semantic requirements.
- Tests run in one worker per verification, with fresh arguments for each case. Exact integer, boolean, string, list, tuple, and `None` results are required; in particular, booleans are not accepted as integers. `P002` permits numeric results within `1e-12` relative and absolute tolerance. `P032` accepts any real root rather than requiring a particular root.
- Test suites combine statement examples, boundaries, adversarial cases, and small exhaustive domains. References use integer arithmetic where applicable. No randomness, network access, external packages, or input files are used.
- Inputs outside the documented domains below are not graded. A valid call must nevertheless finish within the common resource limits.

## Per-task contracts

### P000 — `has_close_elements`
Finite numeric lists and real thresholds, including empty lists and nonpositive thresholds. Uses the strict comparison `abs(a-b) < threshold`; equality with the threshold is false. Sorting-based reference cases cover unsorted input, duplicates, negatives, and close non-adjacent elements.

### P002 — `truncate_number`
Finite positive floats, including integral floats and values with tiny fractions. Expected result is `number % 1.0`, with floating-point comparison tolerance.

### P006 — `parse_nested_parens`
Whitespace-separated, balanced parenthesis groups. Empty strings and extra whitespace produce no spurious groups. Tests measure maximum simultaneous depth, not total pairs.

### P009 — `rolling_max`
Integer lists, including empty, descending, negative, and repeated-value lists. Every prefix maximum must be retained in order.

### P022 — `filter_integers`
Lists of arbitrary Python values. Only values whose exact type is `int` are retained; `bool` and integral floats are excluded. Original order is preserved.

### P023 — `strlen`
Python strings, including empty, whitespace, NUL, non-ASCII, combining-character, and emoji strings. Uses Python's `len` semantics (Unicode code points).

### P032 — `find_zero`
Finite numeric coefficient lists with an even number of entries and a nonzero leading coefficient, hence odd-degree polynomials with a real root. Tests include linear, cubic, and quintic polynomials, zero and nonzero roots, negative leading coefficients, and roots outside the initial unit interval. A result passes when Horner evaluation gives `abs(p(root)) <= 1e-7 * max(1, sum(abs(coefficient * root**degree)))`; NaN, infinity, booleans, and non-real/non-numeric results fail.

### P039 — `prime_fib`
Positive integer `n`, tested for `n = 1..11`. This extends beyond all statement examples and requires primality testing rather than merely generating Fibonacci numbers. Correct iterative implementations are comfortably within the limit.

### P052 — `below_threshold`
Integer lists and thresholds, including empty lists and negative values. Every value must be strictly below the threshold; an empty list returns true.

### P063 — `fibfib`
Nonnegative integer `n`. Tests every `n = 0..35` plus 50, 75, and 100, comparing exact arbitrary-precision integers. Larger cases distinguish efficient iteration or memoization from naive recursion.

### P076 — `is_simple_power`
Positive integer `x` and `n`. The accepted meaning is `x == n**k` for some nonnegative integer `k`, so `x == 1` is true for every positive `n`; `n == 1` is true only for `x == 1`. Exhaustive small pairs and large exact powers test the boundary and avoid floating-point logarithm tolerance.

### P099 — `closest_integer`
Finite decimal or scientific-notation numeric strings, with optional signs and surrounding whitespace. Comparison uses `Decimal` and nearest-integer rounding with exact halfway cases away from zero. Very close non-ties are included so binary-float rounding cannot change the answer.

### P102 — `choose_num`
Positive integer endpoints. Reversed intervals return `-1`; otherwise the largest even integer in the inclusive range is returned. All endpoint pairs from 1 through 25 and large endpoints are tested.

### P112 — `reverse_delete`
Arbitrary Python strings, including empty and Unicode strings. Deletes every character occurring in `c`, then returns the resulting string and whether it exactly equals its reverse. Empty and single-character results are palindromes.

### P123 — `get_odd_collatz`
Positive integers. Uses exact integer Collatz steps and returns the sorted set of odd terms, always including 1. Tests 1 through 100, longer known trajectories, and large powers of two/values where float arithmetic would lose precision.

### P124 — `valid_date`
String inputs, both valid and invalid. Format is exactly two ASCII month digits, two ASCII day digits, a hyphen between fields, and four ASCII year digits. Month lengths follow the statement literally: February permits day 29 in every year (no leap-year rule), and year `0000` is allowed because no year range is specified. Whitespace, newlines, Unicode digits, and alternate formats fail.

### P126 — `is_sorted`
Lists of nonnegative integers. Ascending means nondecreasing, and any value occurring three or more times makes the result false even if order is otherwise valid. Exhaustively tests sequences of lengths 0 through 4 over values 0 through 3, plus statement cases.

### P127 — `intersection`
Ordered closed integer interval pairs, including negative endpoints. Length is `min(endpoints)-max(startpoints)`, not the number of integer points. Only lengths 2, 3, 5, 7, ... return `YES`; empty intersections and lengths 0 or 1 return `NO`. Exhaustively crosses all ordered intervals within `[-4, 4]`.

### P128 — `prod_signs`
Integer arrays, including empty arrays and zeros. Empty returns `None`; otherwise returns `sum(abs(x))` times the product of each element's sign. Exhaustively tests arrays of lengths 1 through 3 over `[-2, 2]`.

### P135 — `can_arrange`
Integer arrays without duplicates, including empty arrays. Returns the largest index `i > 0` for which `arr[i] < arr[i-1]`, or `-1` if there is none. Tests permutations through length five and negative/nonconsecutive values.
