# Grading decisions

The verifier runs each submission once in a separate isolated Python subprocess, calls the named function on a deterministic set of cases, and returns `FAIL` for missing functions, syntax errors, exceptions, malformed results, or a timeout. The subprocess has an 8 second wall clock limit, so a call normally takes well under a second. Submission output is discarded. Lists, tuples, booleans, integers, strings, and `None` are compared with their types preserved. Cases include examples, boundaries, and seeded variations. Only the named function is required; helper functions and imports are allowed.

| Task | Valid inputs and result decisions |
| --- | --- |
| P000 | Finite lists of numbers and finite thresholds, including zero or negative thresholds. Return `True` exactly when some distinct pair has absolute difference strictly less than the threshold. |
| P002 | Positive finite floats. Return the fractional part; allow absolute error at most `1e-9` for floating arithmetic. |
| P006 | Zero or more balanced parenthesis groups separated by whitespace. Return one maximum nesting depth per group, as a list of integers. |
| P009 | Lists of signed integers, including empty lists. Return the maximum of each prefix, in a list. |
| P022 | Lists of ordinary JSON compatible Python values. Keep exact `int` values in order; exclude booleans, despite `bool` being a subclass of `int`. |
| P023 | Python strings, including empty and Unicode strings. Count Python string characters with `len` semantics. |
| P032 | Lists of 2, 4, or 6 real coefficients with nonzero highest coefficient, so the polynomial has odd degree and a real root. Accept any finite numeric root for which the Horner residual is at most `1e-6 * max(1, sum(abs(c_i) * abs(x)**i))`. The supplied reference implementation does not find roots, so this task follows the statement instead. |
| P039 | Positive integer positions 1 through 9. Return the corresponding Fibonacci number that is prime, counting the number `2` first. |
| P052 | Lists of integers, including empty lists, and integer thresholds. Every element must be strictly less than the threshold; the empty list yields `True`. |
| P063 | Nonnegative integer indices through 25. Use base values 0, 0, 1 and the stated three term recurrence. |
| P076 | Positive integer `x` and `n`. A nonnegative integer exponent is allowed, so `x == 1` is always true. Test both powers and nonpowers; `n == 1` terminates normally. |
| P099 | Ordinary signed decimal number strings. Round to the closest integer, with exact halves away from zero. Tests use modest magnitudes and decimal precision. |
| P102 | Positive integer endpoints. Search the inclusive range; if `x > y` or it contains no even integer, return `-1`. |
| P112 | Two strings. Delete every occurrence in `s` of any character in `c`, preserving order and case, then return a **tuple** of the remaining string and its palindrome boolean. Empty strings are allowed. |
| P123 | Positive integers with terminating Collatz trajectories in the tested range. Return distinct odd values encountered through `1`, sorted in increasing order. |
| P124 | Any date string. Require exactly two ASCII month digits, a hyphen, two ASCII day digits, a hyphen, and four ASCII year digits. The year has no numerical restriction. February permits days 1–29 in every year because the statement specifies no leap year rule. April, June, September, and November permit day 30. The supplied reference incorrectly rejects April 30, so this task follows the statement instead. |
| P126 | Lists of nonnegative integers, including empty lists. They must be nondecreasing, and each value may occur at most twice. |
| P127 | Closed intervals with integer starts no greater than ends. Length means `min(end) - max(start)`, as in the example; return `YES` only when this length is prime, otherwise `NO`. |
| P128 | Lists of signed integers. Return `None` for empty input; otherwise multiply the sum of absolute values by the product of signs, with zero making the result zero. |
| P135 | Lists of distinct integers, including empty lists. Return the largest zero based index `i` for which `arr[i] < arr[i-1]`, or `-1` if none. |
