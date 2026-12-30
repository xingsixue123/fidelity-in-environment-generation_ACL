# Grader decisions

`verify(task_id, code)` runs the full submitted program in a fresh Python subprocess. A load error, missing named function, exception, timeout, or wrong result fails. Import and each call have a 4 second timer; the entire subprocess has a 25 second timeout. Submitted printing is discarded. Tests include the statement examples, the informative calls in `examples/`, boundaries, and deterministic generated cases. List and tuple shapes are checked, integer and boolean results have their own exact types, and strings are exact. The only approximate comparisons are described below.

| Task | Valid inputs and expected result |
| --- | --- |
| P000 | Finite lists of numbers and finite thresholds. `True` iff a distinct pair has absolute difference strictly less than the threshold; equality and lists shorter than two give `False`. |
| P002 | Positive finite floats, including tiny subnormal values and whole numbers. Return `number - floor(number)`. Compare numerically with relative tolerance `1e-12` and zero absolute tolerance, so a tiny nonzero fraction cannot be replaced with zero. |
| P006 | Zero or more balanced parentheses groups separated by whitespace. Return each group's maximum nesting depth in order; empty or whitespace only input gives `[]`. |
| P009 | Lists of integers, including empty and all negative lists. Return each prefix's maximum; empty input gives `[]`. |
| P022 | Lists of ordinary Python values. Keep values whose exact type is `int`; exclude booleans despite their Python subclass relationship. Preserve order and duplicates. |
| P023 | Python strings, including empty strings and non ASCII code points. Return Python's character length. |
| P032 | Integer coefficient lists of even length with nonzero highest coefficient. Any finite numeric root is acceptable, since several roots may exist. Evaluate the polynomial at the returned float with 70 digit Decimal arithmetic; accept a residual no larger than `1e-12` times the sum of term magnitudes, with a minimum scale of 1. The examples for this task are inconsistent: one submission marked PASS does not calculate a root, while a reported failing output has the same displayed value as the expected root. The grader follows the function's stated mathematical requirement. |
| P039 | Positive indices 1 through 12. Return the indexed Fibonacci prime, counting 2 as first. Include index 12 to expose slow trial division implementations. |
| P052 | Integer lists and integer thresholds. Use strict `<` for every element; empty list gives `True`. |
| P063 | Nonnegative indices through 70. Use the stated initial values 0, 0, 1 and sum the previous three terms thereafter. Larger cases require an efficient implementation. |
| P076 | Integer `x` and `n`, including negative bases, zero, and one. A simple power means `n**k == x` for an integer exponent `k >= 0`; thus 1 is always a power, and `0**k` is zero for positive `k`. |
| P099 | Strings representing finite numbers. Convert the string to Python float before rounding, matching the supplied large magnitude reference example. Round nearest, with exact half ties away from zero. Return an integer. |
| P102 | Positive integer bounds, including reversed bounds. Return the greatest even integer in the closed interval or `-1`. |
| P112 | Strings `s` and `c`, including empty strings. Remove every character of `s` present in `c`; return a tuple of the result and its case sensitive palindrome status. Empty result is a palindrome. |
| P123 | Positive integers, including a 34 digit example. Follow Collatz with integer division, retain odd terms including the final 1, and sort ascending. |
| P124 | Arbitrary date strings. Accept only ASCII `mm-dd-yyyy` with exactly two digits for month/day and four for year, month 1–12, day 1–31/30/29 as specified. February 29 is valid regardless of year; the statement supplies no year range or leap year rule. |
| P126 | Lists of nonnegative integers, including empty lists. Require nondecreasing order and no value appearing more than twice. |
| P127 | Two closed integer intervals with start no greater than end. Intersection length is `min(end) - max(start)`, without adding one. Return `"YES"` only when that length is prime; touching or disjoint intervals give `"NO"`. |
| P128 | Lists of integers. Empty input gives `None`; any zero gives zero; otherwise multiply the sum of absolute values by the product of signs. |
| P135 | Lists of distinct integers, including empty and singleton lists. Return the largest zero based index `i` where `arr[i] < arr[i-1]`, or `-1`. |
