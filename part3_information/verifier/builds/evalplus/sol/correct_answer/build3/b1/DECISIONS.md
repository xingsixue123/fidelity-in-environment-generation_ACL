# Grading decisions

`verify(task_id, code)` runs the submitted source once in a separate isolated Python process. A missing function, syntax or runtime error, failed test, or timeout returns `FAIL`. The subprocess has a 7-second wall limit; on timeout its process group is killed. Each test gets fresh arguments. Unless stated otherwise, results must have the specified Python type and match exactly, including list/tuple shape, element order, and boolean type. Tests combine stated examples, boundary cases, and deterministic generated cases.

| Task | Valid inputs and expected output |
| --- | --- |
| P000 | Finite float lists (including empty) and finite thresholds; true iff a distinct pair has absolute difference **strictly less** than the threshold. Zero and negative thresholds yield false. |
| P002 | Positive finite floats, including whole numbers; return `number - floor(number)`. Numeric result compared with relative tolerance `1e-10` and absolute tolerance `1e-12` for floating point arithmetic. |
| P006 | Zero or more balanced groups of parentheses separated by whitespace; return one maximum nesting depth per group. Empty or whitespace-only text gives an empty list. |
| P009 | Integer lists, including empty and negative values; return the prefix maximum at every index. |
| P022 | Lists of Python values; retain only values whose exact type is `int`, in order. Booleans are excluded even though Python treats `bool` as an `int` subclass. |
| P023 | Any Python string, including Unicode and empty strings; return its Python `len`, counting code points. |
| P032 | Even-length coefficient lists of odd-degree polynomials with a nonzero leading coefficient and at least one real root. The returned finite number may be **any** real root. Chosen tests have known complete real-root sets; an answer is accepted within `1e-5` relative or absolute tolerance of a root. |
| P039 | Positive integer `n`; return the nth Fibonacci number that is prime, counting `2` as the first. Cases cover ranks 1 through 9. |
| P052 | Integer lists and an integer threshold; return true iff every element is strictly below the threshold. The empty list yields true. |
| P063 | Nonnegative integer indices; use `0, 0, 1` as initial terms and sum the previous three terms thereafter. Cases include index 80 to exercise the stated efficiency requirement. |
| P076 | Positive integers `x` and `n`; `1` is a simple power of every positive base through exponent zero. For `n=1`, only `x=1` qualifies. Other powers require a nonnegative integer exponent. |
| P099 | Strings representing finite decimal numbers, including signs and fractional parts; round to the nearest integer, with exact halves away from zero. Expected values use decimal arithmetic, including for numbers too large to represent exactly as binary floats. |
| P102 | Positive integer endpoints; return the greatest even integer in the inclusive interval, or `-1` if the interval is empty or has no even integer. |
| P112 | Arbitrary strings `s` and `c`; delete every character of `s` found in `c`, preserving order, then return `(result, result == result[::-1])`. The empty result is a palindrome. |
| P123 | Positive integers; follow the Collatz sequence through `1`, and return the **distinct** odd members in increasing order. The result always includes `1`. |
| P124 | Any date string; valid form is exactly `mm-dd-yyyy` with ASCII digits. Months use the stated day limits: February permits days 1–29 regardless of year, and April/June/September/November permit days 1–30. The statement imposes no year range, so `0000` is accepted. |
| P126 | Lists of nonnegative integers, including empty lists; require nondecreasing order and no value appearing more than twice. Two copies are allowed. |
| P127 | Two closed integer intervals with start ≤ end; intersection length is `min(end) - max(start)`, with a touching point having length zero. Return `"YES"` only when this length is prime, otherwise `"NO"`. |
| P128 | Integer lists; return `None` for empty, zero when any member is zero, otherwise the sum of absolute values times the product of signs. |
| P135 | Lists of distinct integers, including empty lists; return the largest zero-based index `i` with `arr[i] < arr[i-1]`, or `-1` if none exists. |

The supplied P032 reference does not implement root finding, and the supplied P124 reference assigns April 29 days. The grader follows the task statements in those cases. The supplied P099 reference converts through binary floating point and therefore misses valid large exact halves; the grader follows the stated tie rule.
