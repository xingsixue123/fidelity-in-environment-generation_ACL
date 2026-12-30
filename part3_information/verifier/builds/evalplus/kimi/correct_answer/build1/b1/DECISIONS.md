# Grading decisions

## General

Each submission is compiled and executed only in a fresh, isolated Python subprocess. The parent enforces a 12-second wall-clock timeout, kills the subprocess group on timeout, discards output, and treats every exception, exit, missing function, or malformed result as `FAIL`. The child also has CPU and memory limits. Tests use deterministic boundary cases and seeded randomized cases. Inputs are copied before calls where mutation could affect an oracle.

Unless noted otherwise, inputs are finite values of the types stated or implied by the docstrings. Boolean results must actually be `bool`, and list results must actually be lists. Integer-only inputs do not include booleans.

## Per task

- **P000:** Uses the strict condition `abs(a-b) < threshold`, including zero and negative thresholds, empty/singleton lists, duplicates, negatives, and randomized lists. Pair order is irrelevant.
- **P002:** Covers positive finite floats, including integral, tiny, and large values. The fractional part is compared to `math.modf(number)[0]` exactly.
- **P006:** Inputs contain balanced parenthesis groups separated by whitespace. Empty/whitespace-only strings produce `[]`; depth is the maximum running `(` minus `)` count.
- **P009:** Covers empty lists, negatives, repeated values, and randomized lists. Every output element is the maximum prefix value.
- **P022:** Keeps values whose concrete type is `int`, preserving order. Thus `True` and `False`, integral floats, and other integer-like objects are excluded.
- **P023:** Uses Python string length (Unicode code points), with empty, ASCII, whitespace, combining-character, and non-BMP cases.
- **P032:** Tests linear, cubic, and quintic polynomials with nonzero leading coefficients, including scaling and sign changes. Any known real root is accepted, not just the smallest. Roots must be finite, within `2e-5` relative tolerance (or `2e-6` absolute), and have a small scaled polynomial residual.
- **P039:** Requires exact values for the first eleven prime Fibonacci numbers, through `prime_fib(11) = 2971215073`. `n` is a positive integer.
- **P052:** Uses strict `< threshold`; equality fails and the empty list vacuously passes. Includes negative thresholds and randomized integer lists.
- **P063:** Uses `fibfib(0)=0`, `fibfib(1)=0`, and `fibfib(2)=1`. Exact results are required through index 50 and at indices 60, 80, 100, and 160, also discouraging exponential recursion.
- **P076:** Restricts tests to positive integers `x` and `n`. `1` is a power of every positive base; base 1 has no other positive power. Includes exact large powers and adjacent non-powers to expose floating-point logarithm errors.
- **P099:** Accepts finite decimal strings, including signs, surrounding whitespace, and scientific notation. Rounds exact halves away from zero in both directions, using `decimal.Decimal` as the oracle.
- **P102:** Treats `x` and `y` as positive integers. Both endpoints are inclusive, reversed/empty ranges return `-1`, and a lone odd endpoint returns `-1`. Includes large integers.
- **P112:** Deletes every character occurring in `c`, then tests exact palindrome equality. Covers empty strings, complete deletion, repeated characters, Unicode, and randomized strings; returns a two-element tuple.
- **P123:** Tests positive integers whose Collatz sequences terminate. Returns the sorted, duplicate-free odd values, always including 1. Includes 1, powers of two, 27, and seeded values below 1000.
- **P124:** Requires exactly two ASCII month digits, two ASCII day digits, and four ASCII year digits separated by hyphens. No leap-year rule is imposed: February 29 is valid in every year, while February 30 is invalid. All month-specific upper/lower day bounds are tested; year `0000` is valid because the statement imposes no year restriction.
- **P126:** Ascending means nondecreasing, but any value appearing three or more times makes the result false. Empty and singleton lists pass. Covers duplicates, descending data, and randomized nonnegative integer lists.
- **P127:** Intersection length is `min(end)-max(start)`, not an inclusive integer count. Touching or disjoint intervals return `NO`; prime lengths 2 and above return `YES`. Includes negative endpoints and randomized valid intervals.
- **P128:** Empty input returns `None`. Otherwise the result is `sum(abs(x))` times the product of signs (-1, 0, or 1), with zeros, multiple negatives, and large integers.
- **P135:** Returns the largest index `i` for which `arr[i] < arr[i-1]`, or `-1` if none. Empty/singleton arrays return `-1`; tests use distinct integers, including negatives and multiple descents.
