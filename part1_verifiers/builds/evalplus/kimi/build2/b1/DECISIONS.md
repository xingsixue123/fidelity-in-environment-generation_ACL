# Grading decisions

## Execution and comparison

Each `verify` call sends the complete submission to a fresh, isolated Python subprocess. Submission output is discarded. The runner applies an 8-second CPU limit, a 1 GiB address-space limit, and a 1 MiB file-size limit; the parent terminates the process group after a 12-second wall-clock timeout. Syntax errors, import errors, missing or non-callable functions, exceptions, and timeouts return `FAIL`. A private nonzero worker exit status is required for `PASS`, so an ordinary submission exit does not count as success.

Tests combine statement examples, hand-written boundaries, and deterministic generated cases. Inputs are finite and of the documented types unless noted below. Integer, boolean, string, list, tuple, and `None` results are checked structurally and by value; truthy values and booleans do not substitute for required integers. Each task uses one worker run, normally completing in well under a second for an efficient solution.

## Task decisions

### P000 — `has_close_elements`

Uses finite float lists and finite thresholds, including empty/singleton lists, duplicates, negative values, zero/negative thresholds, and distances exactly equal to the threshold. A pair qualifies only when `abs(a - b) < threshold`; `<=` is incorrect.

### P002 — `truncate_number`

Tests positive finite floats, including integral values, values adjacent to integers, tiny fractions, and values beyond exact integer precision. The expected value is `number - floor(number)`. Real numeric results are accepted with relative and absolute tolerance `1e-12`.

### P006 — `parse_nested_parens`

Tests balanced, nonempty groups, including the example and deeper/interleaved nesting. Empty input returns `[]`; repeated and leading/trailing whitespace is treated as a separator and produces no empty groups.

### P009 — `rolling_max`

Tests empty, singleton, decreasing, negative, duplicate-heavy, and random integer lists. The result at each position is the maximum of the entire prefix through that position.

### P022 — `filter_integers`

Preserves order and accepts values whose concrete type is built-in `int`. Booleans, integral-valued floats, complex values, strings, and containers are excluded.

### P023 — `strlen`

Uses Python string length (Unicode code points), with ASCII, empty, whitespace/NUL, accented, CJK, combining-character, emoji, and long strings.

### P032 — `find_zero`

Tests odd-degree polynomials with an even number of coefficients and nonzero leading coefficient. Coefficients are constructed from known real roots, including linear, cubic, quintic, negative, fractional, zero, and repeated roots. Any known root is accepted: it must be a finite real number within relative tolerance `1e-6` or absolute tolerance `1e-7` of a root and have a small scaled polynomial residual. No particular root is required when several exist.

### P039 — `prime_fib`

Tests positive indices 1 through 11, whose values range from 2 through 2,971,215,073. The index is one-based as shown by the examples.

### P052 — `below_threshold`

Uses integer lists and thresholds, including empty lists and values equal to the threshold. Every element must be strictly below the threshold; an empty list returns `True`.

### P063 — `fibfib`

Tests every index from 0 through 30 plus 40, 50, 75, and 100, requiring exact arbitrary-precision integer results. This enforces the requested efficient computation rather than naive recursion.

### P076 — `is_simple_power`

Interprets the domain conventionally as integer `x >= 1` and integer `n >= 1`. `1` is a power of every such base; for base 1 only `x == 1` succeeds. Tests exhaustive small combinations and large exact powers/neighbors without floating-point exponentiation. Zero, negative values, negative bases, and fractional exponents are outside the tested domain.

### P099 — `closest_integer`

Tests decimal and scientific-notation strings, optional signs, surrounding whitespace, positive/negative values, exact halves, and values extremely close to halves. Conversion uses exact decimal arithmetic; nearest integer wins and exact ties round away from zero. This deliberately rejects binary-float rounding at high-precision decimal boundaries.

### P102 — `choose_num`

Tests positive integer endpoints, including reversed and singleton ranges and all pairs from 1 through 30. The interval is inclusive. Returns the greatest even integer in it, or `-1` if the range is reversed or contains no positive even integer.

### P112 — `reverse_delete`

Tests empty strings/character sets, repeated characters, case sensitivity, spaces, and Unicode. Deletes every occurrence of every character in `c`, then returns the exact remaining string and whether it equals its reverse.

### P123 — `get_odd_collatz`

Tests positive integers 1 through 150 and selected larger values, including powers of two. The sequence stops at 1. Returns each odd value encountered, including 1 and an odd starting value, sorted increasingly with no duplicates.

### P124 — `valid_date`

Requires exactly ASCII `mm-dd-yyyy`: two month digits, two day digits, four year digits, and hyphen separators. No whitespace or extra characters are accepted. Month/day limits follow the statement exactly; February 29 is valid in every year, and no leap-year or year-range rule is added. Thus year `0000` is valid when the month/day are valid.

### P126 — `is_sorted`

Uses nonnegative integer lists. Sorted means nondecreasing, and each value may occur at most twice anywhere in the list. Empty and singleton lists return `True`. Exhaustive short lists distinguish duplicate-count errors from ordering errors.

### P127 — `intersection`

Uses integer endpoints with each start at most its end. Intersection length is `max(0, min(end1, end2) - max(start1, start2))`, not the inclusive count of integer points. Touching intervals have length zero. Returns `YES` only for prime lengths 2, 3, 5, and so on.

### P128 — `prod_signs`

Tests empty, zero-containing, all-negative, mixed-sign, random, and large integer arrays. Empty returns `None`; otherwise the sum of absolute values is multiplied by the product of signs, with zero having sign zero.

### P135 — `can_arrange`

Uses duplicate-free integer arrays, including empty/singleton arrays, permutations, negatives, and random orderings. Returns the largest index `i > 0` for which `arr[i] < arr[i-1]`, or `-1` if none exists.
