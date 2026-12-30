# Grading decisions

`verify(task_id, code)` runs the complete submitted program in a fresh isolated Python subprocess. Loading errors, missing functions, wrong results, exceptions, and timeouts fail. Each call has a 7.5 second wall limit and a 6 second CPU limit; address space is capped at 2 GiB and output files at 1 MiB. Standard output and standard error are discarded. The fixed cases include statement examples, edge cases exposed by the supplied graded submissions, and deterministic additional cases. Scalar booleans, integers, strings, lists, and tuples must have the specified types and values; equivalent NumPy scalar values are accepted for scalar booleans and numbers. A floating result is compared exactly. The `find_zero` result uses its own numerical test. No input outside the choices below is required.

| Task | Valid inputs and interpretation | Result check |
| --- | --- | --- |
| P000 | Finite float lists, including empty and single element, and nonnegative finite thresholds. Compare every distinct pair. | Boolean; distance must be **strictly** below threshold. |
| P002 | Positive finite Python floats, including subnormal values and integral floats. | `number - int(number)`, exact float equality. |
| P006 | Empty string or whitespace separated groups of balanced parentheses. | List of each group's maximum depth; arbitrary whitespace separates groups. |
| P009 | Integer lists, including empty and all negative lists. | List of prefix maxima. |
| P022 | Lists of ordinary Python values, including strings, floats, containers, `None`, and booleans. | Preserve order and include only values whose type is `int`; `bool` is excluded. |
| P023 | Unicode strings, including empty strings and newlines. | Python string length. |
| P032 | Even length coefficient lists with nonzero last coefficient; tested degrees 1, 3, and 5. Coefficients are integers. Any real root may be returned. | A finite numeric result whose polynomial residual, evaluated against an untouched copy of the coefficients, is at most `1e-8 * max(1, sum(abs(c_i) * abs(x)**i))`. |
| P039 | Positive ordinal integers 1 through 12. | Exact nth Fibonacci prime, counting 2 first. The 12th is 99194853094755497. |
| P052 | Lists of finite numbers, including empty, and integer thresholds. | Boolean; every element must be strictly less than threshold. Empty list returns `True`. |
| P063 | Nonnegative integer indices, including 0, 57, and 100. | Exact tribonacci style recurrence with bases 0, 0, 1. Efficiency is enforced by the common time limit. |
| P076 | Integer `x` and integer base `n`, including negative values and zero. | Boolean; a nonnegative integer exponent exists with `n**exponent == x`. Exponent zero permits `x == 1`. |
| P099 | Numeric strings representing finite decimal numbers, including negatives and ties. | Convert with Python `float`, then round to nearest integer with ties away from zero. This follows the supplied reference behavior for large decimal strings. |
| P102 | Positive integer endpoints, in either order. | Largest even integer in the inclusive interval, or `-1`. |
| P112 | Strings `s` and `c`, including empty strings. | Tuple of `s` after deleting all characters occurring in `c`, and whether that result is a palindrome. |
| P123 | Positive integers, including a 34 digit input. | Sorted list of all odd Collatz values through and including 1, using integer division. |
| P124 | Any short date string, valid or malformed. | Boolean; exact ASCII `mm-dd-yyyy` format, month 01–12 and day bounds as stated. February 29 is allowed for every year; no year range or leap year rule is imposed. |
| P126 | Lists of nonnegative integers, including empty. | Boolean; nondecreasing and each value appears at most twice. |
| P127 | Pairs of integer interval endpoints with start at most end, including negative coordinates and a span over one billion. | `"YES"` exactly when `min(end) - max(start)` is prime. The interval's integer point count is not used as its length. |
| P128 | Integer lists, including empty, zero, and negative values. | `None` for empty; otherwise sum of absolute values times the product of signs. |
| P135 | Lists of distinct integers, including empty and single element. | Greatest index `i >= 1` with `arr[i] < arr[i-1]`, or `-1`. |

The supplied P032 examples are internally inconsistent: a submitted program marked PASS does not compute roots of its input polynomials, while two submissions marked FAIL return plausible roots. I follow the statement's explicit “find x such that poly(x) = 0” requirement and accept any sufficiently accurate real root. The supplied P099 example establishes float conversion behavior even where exact decimal rounding would produce a different answer.
