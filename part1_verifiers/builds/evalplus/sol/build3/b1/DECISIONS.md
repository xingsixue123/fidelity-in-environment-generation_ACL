# Grading decisions

`verify(task_id, code)` runs the submitted program with `sys.executable` in a
fresh subprocess. The submitted function is called on a fixed, deterministic
mix of examples, edge cases, and seeded random cases. A seven second wall
timeout applies to the whole submission; timeout, exception, missing function,
syntax error, or malformed result means `FAIL`. Printed output is ignored.
Booleans, integers, strings, lists, tuples, and `None` are compared with their
specified Python types. Floating results for P002 have relative tolerance
`1e-9` and absolute tolerance `1e-10`. No invalid inputs are required to be
handled except where the task explicitly asks for validation.

| Task | Inputs tested and expected behavior |
| --- | --- |
| P000 | Finite real lists, including empty lists, duplicates, negative values, and zero or negative thresholds. A pair qualifies only when its absolute difference is **strictly** less than the threshold. |
| P002 | Positive finite floats, including whole numbers. Return `number - floor(number)`; numerical comparison uses the tolerance above. |
| P006 | Strings of one or more balanced parenthesis groups separated by spaces; repeated and leading spaces are allowed. Return each group's maximum nesting depth in order. |
| P009 | Lists of integers, including empty, negative, and repeated values. Return the maximum of each prefix. |
| P022 | Lists of ordinary Python values. Keep elements whose exact type is `int`, in order; booleans are treated as logical values rather than integers. |
| P023 | Python strings, including empty, Unicode, and control characters. Return Python's code point length (`len`). |
| P032 | Nonempty coefficient lists with even length and nonzero leading coefficient; tested degrees are one, three, and five. Coefficients are in ascending power order, as shown by the provided `poly` implementation. Any real root is accepted for the multiple-root example. For other cases, the returned finite numeric value must be within `1e-5` absolute or relative tolerance of the known real root. |
| P039 | Positive indices 1 through 9. Fibonacci sequence starts `0, 1, 1, 2, ...`; count prime values without repeating `1`. Return the n-th prime Fibonacci number. |
| P052 | Lists of integers, including empty; threshold is an integer. Every element must be **strictly** below the threshold; the empty list returns `True`. |
| P063 | Nonnegative indices through 50. Use initial values `0, 0, 1` and the stated three-term recurrence. |
| P076 | Positive integer `x` and `n`. Exponents are nonnegative integers, so `1` is a power of every positive base; base `1` yields only `1`. |
| P099 | Strings representing signed decimal numbers, including ties, leading plus signs, and decimal exponent notation. Round to the nearest integer, with exact half ties away from zero; decimal arithmetic supplies the expected value. |
| P102 | Positive integer and finite decimal endpoints, including reversed ranges. Return the largest even integer in the **inclusive** interval, or `-1`. |
| P112 | Arbitrary strings, including empty strings, case changes, and spaces. Remove all characters of `s` that appear anywhere in `c`, preserve order, and return an actual tuple `(remaining, is_palindrome)`. The empty string is a palindrome. |
| P123 | Positive integers through 1000 and selected examples. Include the starting number and final `1` in the Collatz sequence. Return all odd terms sorted ascending. |
| P124 | Any string. Require exactly two ASCII month digits, a hyphen, two ASCII day digits, a hyphen, and four ASCII year digits. Months and days obey the explicit caps; February always permits day 29 because the statement gives no leap year rule. No year range is imposed, so `0000` is permitted. |
| P126 | Lists of nonnegative integers, including empty and unsorted lists. Ascending means nondecreasing. Two copies of a value are allowed; three or more make the answer `False`. |
| P127 | Closed integer intervals with start no greater than end. Intersection length is `min(end) - max(start)`, with no `+1`; length 0 or 1 is not prime. Return exactly `"YES"` or `"NO"`. |
| P128 | Lists of integers, including empty, zeros, and mixed signs. Empty returns `None`; zero anywhere makes the product of signs zero. Otherwise multiply the sum of absolute values by the sign product. |
| P135 | Lists of distinct integers, including empty and negative values. Return the largest zero-based index `i` such that `arr[i] < arr[i-1]`, or `-1`. |
