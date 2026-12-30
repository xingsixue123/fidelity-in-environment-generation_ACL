# Grading decisions

## Harness

- Only the 20 task ids listed in `README.md` are accepted. Unknown ids, non-string source, syntax/load errors, a missing or non-callable target function, exceptions, wrong result types, and timeouts all return `FAIL`.
- The submitted source is never executed by the grader process. `verify` starts `sys.executable -I` in a new process group, sends the source and trusted test data over stdin, and discards submission output.
- Loading and each individual call have a 4-second deadline. The whole verification has a 25-second parent-process deadline; a timed-out process group is killed. The first mismatch ends grading.
- Inputs are freshly copied for every call. Results use structural, type-sensitive equality, so booleans do not count as integers and floating-point Collatz entries do not count as integer entries. Tests use fixed edge cases and seeded pseudo-random cases; no network or third-party package is needed.

## Per-task inputs and oracles

- **P000**: Finite float lists, including empty, singleton, unsorted, duplicate, and negative-valued lists, with nonnegative thresholds. Any unordered pair counts, and the distance comparison is strictly `< threshold`.
- **P002**: Nonnegative finite floats, including subnormals, values already having integer representation, and large values. The exact expected float is `number - floor(number)`; an integer zero is not accepted as a floating-point result.
- **P006**: Empty input and whitespace-separated, balanced parenthesis groups, including repeated/outer whitespace and deep nesting. Each result is the maximum open-parenthesis depth; empty input returns `[]`.
- **P009**: Integer lists, including empty, all-negative, repeated, decreasing, and seeded random lists. The result at each position is the maximum of the complete prefix through that position.
- **P022**: Lists containing standard Python values, large integers, and booleans. Exactly built-in `int` values are retained; `bool` is deliberately excluded.
- **P023**: Python strings, including empty, whitespace, NUL, non-ASCII, astral emoji, combining characters, and a long string. The oracle is Python `len` (Unicode code points).
- **P032**: Nonempty coefficient lists of even length with a nonzero leading coefficient and a real root. In addition to the doctest polynomials, tests include multiple-real-root and high-degree ill-conditioned cases from the supplied examples. A result must be finite, within `2e-12` relative/absolute tolerance of an accepted real root, and give Horner polynomial residual strictly below `1e-6`. This mirrors the strict numerical checks illustrated by the supplied failures. The supplied P032 Submission 3 is nevertheless rejected: its recurrence does not satisfy even the `-0.5` doctest, despite its supplied `PASS` label.
- **P039**: Positive `n` from 1 through 12. Expected prime Fibonacci numbers are generated with deterministic 64-bit Miller-Rabin primality testing. Including `n = 12` distinguishes efficient primality tests from trial division up to the square root.
- **P052**: Empty and nonempty numeric lists with integer thresholds, including negative values, floats, and equality with the threshold. Every item must be strictly below the threshold; the empty list returns `True`.
- **P063**: Nonnegative integers 0 through 20 plus 30, 57, 100, and 250. The oracle is the iterative three-term recurrence with bases 0, 0, 1. Negative inputs are outside the stated domain.
- **P076**: Integer `x` and `n`, including zero, one, negative values, and negative bases. The test is whether an integer exponent `k >= 0` exists with `n**k == x`; consequently `0**0` makes `(1, 0)` true, while zero to a positive exponent makes `(0, 0)` and `(0, n)` true.
- **P099**: Valid finite numeric strings, including signs, decimal and scientific notation, surrounding whitespace, halves, and values beyond exact float integer precision. Conversion follows Python `float`, then the fractional part is compared with `0.5` and a half is rounded away from zero. This intentionally uses float semantics, as shown by the supplied large-number example.
- **P102**: Positive integer endpoints, including reversed/equal endpoints and ranges with zero or one even value. The answer is the largest even integer in the inclusive range or `-1`; endpoint intervals are kept moderate because range iteration is a valid implementation.
- **P112**: Arbitrary Python string pairs, including empty strings, repeated deletion characters, complete deletion, case differences, and Unicode. Every occurrence of every character in `c` is removed; palindrome comparison is exact.
- **P123**: Positive integers, including 1, values with long Collatz trajectories, and the 34-digit example input. Arithmetic must remain integral. The odd subsequence is deduplicated naturally by the trajectory and sorted increasingly; the reference uses exact integer arithmetic.
- **P124**: Strings in exact ASCII `mm-dd-yyyy` shape and malformed variants. Month/day ranges follow only the stated fixed month lengths: February 29 is allowed in every year, year `0000` is allowed, and no separate leap-year or year-range rule is imposed.
- **P126**: Lists of nonnegative integers, including empty/singleton, nondecreasing, unsorted, and large-value cases. One duplicate occurrence (two equal copies) is allowed; three or more copies of any value make the result `False`, as does any descent.
- **P127**: Integer pairs/lists whose starts are at most their ends, including negative, disjoint, touching, and contained intervals. Length is `max(starts)` subtracted from `min(ends)`, without an inclusive `+1`. A prime length gives `YES`; nonintersection and lengths below 2 give `NO`. The billion-scale supplied case enforces sublinear primality testing.
- **P128**: Integer arrays, including empty, zero-containing, positive/negative, and very large integers. Empty returns `None`; otherwise the sum of absolute values is multiplied by the product of signs (`-1`, `0`, or `1`).
- **P135**: Duplicate-free integer arrays, including empty/singleton, sorted, reverse-sorted, negative, and seeded shuffled arrays. The result is the largest zero-based index `i > 0` with `arr[i] < arr[i-1]`, or `-1` if there is none.

## Validation

The grader was run against all 60 supplied submissions. It reproduces all supplied verdicts except P032 Submission 3, which is intentionally rejected because it contradicts the function statement and its own doctest. Additional checks covered valid alternative implementations, missing functions, invalid task ids, syntax errors, and a top-level infinite loop.
