# Grading decisions

`verify(task_id, code)` runs the complete submitted program in one fresh
`sys.executable -I` subprocess. The child has an eight second wall clock limit;
syntax errors, missing functions, exceptions, unsupported results, process
failures, and timeouts fail. The grader process never executes submitted code.
Each task uses fixed examples plus deterministic generated cases. Inputs stay
small enough for ordinary direct implementations. Except where noted below,
booleans must be booleans, numeric results must be real numbers (not booleans),
strings must be strings, lists must be lists, and the tuple in P112 must be a
tuple. Integer and exactly equal real numeric scalars compare equally.

| Task | Valid tested inputs and expected behavior |
| --- | --- |
| P000 | Finite real lists, including empty and singleton lists; nonnegative finite thresholds, including zero. Compare every distinct pair with strict `< threshold`. |
| P002 | Positive finite floats, including integral values. Return `number - floor(number)`; allow `1e-10` absolute numeric error. |
| P006 | Empty input or one or more balanced parenthesis groups separated by whitespace. Return the maximum nesting depth in each group, in order. Multiple spaces are separators. |
| P009 | Integer lists, including empty, negative, repeated, ascending, and descending lists. Return each prefix maximum. |
| P022 | Lists of ordinary JSON compatible Python values, including booleans. Keep only values whose exact type is `int`; `bool` is excluded even though it is an `int` subclass. Preserve order. |
| P023 | Python strings, including empty strings and Unicode. Return Python's character count (`len`). |
| P032 | Lists of an even number of integer coefficients, in ascending power order, with nonzero highest coefficient. Degrees 1, 3, and 5 are tested. Any finite real root passes when the Horner residual is at most `1e-5 * max(1, sum(abs(coefficients)))`. Mutation of the input list is immaterial. The provided `poly` helper is contextual; `find_zero` is graded. |
| P039 | Positive integer positions 1 through 10, counting Fibonacci values that are prime, beginning with 2, 3, 5. Exact numeric equality. |
| P052 | Integer lists, including empty, and integer thresholds. All elements must be **strictly** less than the threshold; the empty list yields `True`. |
| P063 | Nonnegative integer indices 0 through 35. Base values are 0, 0, 1; later values sum the previous three. Exact numeric equality. |
| P076 | Positive integer `x` and `n`. The exponent is a nonnegative integer, so 1 is always a simple power; powers of 1 produce no other value. We avoid zero and negative bases, whose exponent domain is unspecified. |
| P099 | Strings representing finite decimal numbers, including signs and decimal fractions. Round to the nearest integer, with exact half ties away from zero. Test values are modest enough that binary float conversion does not affect the intended result. |
| P102 | Positive integer endpoints, including reversed ranges. Return the largest even integer in the inclusive interval or -1 if none exists. |
| P112 | Strings `s` and `c`, including empty strings. Delete every character in `s` occurring in `c`, preserving order; return a tuple of the resulting string and its palindrome boolean. An empty result is a palindrome. Character comparisons are case sensitive. |
| P123 | Positive integer starts, including 1. Continue the Collatz sequence through 1, take the odd values, and return them in increasing order. The tested trajectories do not repeat an odd value. |
| P124 | Strings. Require exactly ASCII `mm-dd-yyyy` format, a month from 1 to 12, and a day from 1 through that month's specified maximum. February always allows 29 because the task gives no leap year rule; all four digit years, including `0000`, satisfy the stated format. |
| P126 | Lists of nonnegative integers, including empty lists. Ascending means nondecreasing; at most two occurrences of any value are allowed. |
| P127 | Closed integer intervals whose start is at most their end, passed as tuples. Intersection length is `min(end) - max(start)`, **not** the number of integer points. Return `"YES"` only if that length is prime. Disjoint and touching intervals return `"NO"`. |
| P128 | Integer lists, including empty lists. Return `None` for empty, zero if any element is zero, otherwise the sum of absolute values times the product of signs. |
| P135 | Lists of distinct integers, including empty and singleton lists. Return the largest zero based index `i` with `arr[i] < arr[i-1]`, or -1. |

The supplied reference for P032 returns values that are not roots even for its
own examples. The supplied reference for P124 rejects April 30 despite the
explicit 30 day rule. The grader follows the task statements on both points.
