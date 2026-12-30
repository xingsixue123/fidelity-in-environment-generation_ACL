# Grading decisions

## General policy

- Each `verify` call runs `_grader_worker.py` in a fresh `sys.executable` subprocess. The submission is compiled and executed only there. Loading errors, missing functions, exceptions, malformed results, and timeouts all produce `FAIL`.
- The whole submission has a 5-second wall-clock limit and is run in its own process group so a timed-out submission can be killed. Printed output is discarded. Source larger than 2,000,000 characters and unknown task ids are rejected.
- Results are compared structurally, including container and scalar types. In particular, booleans are not accepted as integers and float NaNs are not involved. Inputs are freshly constructed for each verification.
- Tests cover the documented examples, boundary conditions, deterministic randomized cases where useful, and the edge cases exposed by the supplied submissions. Inputs outside the documented domains (for example negative Fibonacci indices) are not tested.

## Per-task coverage

- **P000 `has_close_elements`**: Lists of real numbers, including empty/singleton and negative values; nonnegative and negative thresholds. Uses strict distance `< threshold`, so equality is not close. Every pair is considered, not just adjacent elements.
- **P002 `truncate_number`**: Nonnegative finite floats (the statement's positive domain plus zero as a boundary), including subnormals, integers, and very large floats. The exact result is `number - int(number)`, avoiding decimal-string parsing artifacts.
- **P006 `parse_nested_parens`**: Empty input and one or more balanced parenthesis groups separated by arbitrary whitespace. Returns each group's maximum depth; empty input returns `[]`.
- **P009 `rolling_max`**: Empty, singleton, decreasing, repeated, negative, and very large integer lists. The running maximum is reset per call and is never initialized to zero.
- **P022 `filter_integers`**: Arbitrary Python values, preserving order. Only values whose type is exactly `int` are retained; booleans and integral-valued floats are excluded.
- **P023 `strlen`**: Empty, ASCII, whitespace, NUL, combining-character, CJK, emoji, and long strings. Python's Unicode code-point length is required.
- **P032 `find_zero`**: Even-length coefficient lists for linear and odd-degree polynomials, including supplied high-coefficient examples. Crafted higher-degree cases have one real root; the cubic example follows the reference root `1.0`. A finite real result must be within `max(1e-12, 1e-12*abs(expected))` of the reference root. This deliberately rejects visibly inaccurate `1e-10`-interval bisection results.
  The supplied P032 labels are internally inconsistent (one accepted program returns `3` for `[1, 2]`, and one rejection displays identical expected and actual roots), so functional correctness takes precedence over those two anomalous labels.
- **P039 `prime_fib`**: Positive indices 1 through 12, through `99194853094755497`. This range detects naive trial division while allowing efficient deterministic or probabilistic primality tests.
- **P052 `below_threshold`**: Empty lists, negative values, floats, and values equal to the threshold. Every value must be strictly below `t`; the empty list returns `True`.
- **P063 `fibfib`**: Nonnegative indices 0 through 30 and selected indices through 100, including the reference case 57. Uses the three initial values `0, 0, 1`; naive exponential recursion will time out.
- **P076 `is_simple_power`**: Integer bases and values, including negative bases, zero, one, negative results, large exact powers, and near-powers. An exponent is a nonnegative integer. Thus `x == 1` is true for every base, `0**1` makes `(0, 0)` true, and `(x, -1)` accepts only `1` and `-1`.
- **P099 `closest_integer`**: Finite decimal/scientific-notation strings, positive and negative ties, values around zero, and values beyond binary64's exact-integer range. To match the reference, conversion is to `float` first, followed by nearest-integer rounding with exact half cases away from zero. Exact decimal `Fraction` rounding can therefore differ on huge inputs and is rejected.
- **P102 `choose_num`**: Positive integer endpoints, reversed ranges, singleton ranges, inclusive even/odd endpoints, and large integers. Returns the greatest even integer in `[x, y]`, or `-1` if `x > y` or no even integer exists.
- **P112 `reverse_delete`**: Empty strings, repeated deletion characters, Unicode, newlines, and palindromic/non-palindromic remainders. Deletes every occurrence of every character in `c`; an empty remainder is a palindrome.
- **P123 `get_odd_collatz`**: Positive integers from 1 through larger ordinary values, powers of two, and the supplied 34-digit integer. Uses integer division and returns a sorted list of unique odd sequence values (Collatz trajectories do not repeat before reaching 1).
- **P124 `valid_date`**: Strict ASCII `mm-dd-yyyy` shape, all month boundaries, malformed fields, and extra separators. February allows 29 days regardless of year; no leap-year or year-range rule is added. Any four-digit year, including `0000`, is accepted.
- **P126 `is_sorted`**: Empty/singleton lists, sorted and unsorted lists, and repeated values. Order must be nondecreasing and no value may occur more than twice globally.
- **P127 `intersection`**: Tuple and list intervals, disjoint/touching/negative intervals, and billion-scale lengths. Intersection length is `min(end)-max(start)`, without adding one for inclusive endpoints; only prime lengths return `YES`.
- **P128 `prod_signs`**: Empty, zero-containing, all-positive, negative, and large-integer arrays. Empty returns `None`; otherwise the sum of absolute values is multiplied by the product of signs (`0`, `1`, or `-1`).
- **P135 `can_arrange`**: Empty/singleton arrays and unique-valued sorted, descending, and randomized arrays. Returns the largest index `i > 0` with `arr[i] < arr[i-1]`, or `-1` when none exists.
