# Grading decisions

`verify(task_id, code)` runs the complete submitted program with `sys.executable -I` in a fresh subprocess. The named function must be callable. The process has an 8-second wall limit, a 6-second CPU soft limit, and a 1.5 GB address-space limit. Submission output is discarded. Syntax errors, missing functions, exceptions, resource-limit failures, and incorrect answers fail. Each task uses fixed examples, boundary cases, and seeded generated cases; P075 and short P132 strings are exhaustively checked over the specified test ranges. The verifier itself returns `FAIL` on any internal or child-process error.

Results are compared by value and expected Python type, including container type and Boolean versus integer. P047 accepts numerically equal `int` or `float` medians. Inputs use the declared kinds; no task requires preserving its input object after the call.

| Task | Valid inputs and expected result |
| --- | --- |
| P015 | Nonnegative integer `n`; decimal strings for `0` through `n`, separated by one space. |
| P019 | Nonempty, single-space-separated words from `zero` through `nine`, with repeats allowed; sort by numeric value and join with single spaces. |
| P028 | Any list of strings, including an empty list or empty strings; concatenate exactly, including Unicode and whitespace. |
| P035 | Nonempty list of integers; return its maximum. The statement gives no value for an empty list. |
| P043 | List of integers, possibly empty; two *different indices* must sum to zero. Two zeroes qualify, one zero does not. |
| P047 | Nonempty list of integers; conventional median after numeric sorting. Even lengths use the arithmetic mean. |
| P053 | Integer operands, including negative and large values; return their arithmetic sum. |
| P055 | Nonnegative integer `n`; `F(0)=0`, `F(1)=1`, and `F(n)=F(n-1)+F(n-2)`. |
| P064 | Nonempty word string; count `a,e,i,o,u` regardless of case and also count `y` or `Y` exactly when it is the final character. Other `y` characters do not count. |
| P075 | Nonnegative integers below 100; true exactly for products of three primes, counting repeated prime factors. Zero and one are false. |
| P077 | Any integer, including negative integers and zero; true exactly when it equals an integer cube. Tests include values adjacent to cubes and large cubes. |
| P095 | Dictionaries, including empty and dictionaries with nonstring keys; false for empty or any nonstring key. All keys must satisfy Python `str.islower()` or all must satisfy `str.isupper()`; mixed and title case fail. Values are irrelevant. |
| P107 | Integer `n` from 1 through 1000; count palindromic integers in the inclusive interval `1..n`, returning a tuple `(even_count, odd_count)`. |
| P111 | Empty string or single-space-separated lowercase letters; return a dictionary containing every letter tied for the largest count. Empty input gives `{}`. |
| P116 | Lists of nonnegative integers, including empty and repeated values; sort by `(number of 1 bits, integer value)`. The negative-number example conflicts with the explicit nonnegative-input rule, so negative inputs are outside the graded domain. |
| P121 | Nonempty list of integers; sum odd values at zero-based even indices. Negative odd values count. |
| P125 | Strings: if any whitespace is present, use whitespace splitting; otherwise if a comma is present, split on commas; otherwise count occurrences of lowercase letters with odd zero-based alphabet positions (`b,d,...,z`). Uppercase letters do not count. |
| P131 | Positive integer; multiply its odd decimal digits, counting repeats, or return zero when none are odd. |
| P132 | String containing only `[` and `]`, possibly empty or unbalanced; true exactly when a valid nested bracket pair exists as a subsequence, equivalently when `[[]]` is a subsequence. |
| P160 | At least two nonnegative integer operands and exactly one fewer operators from `+`, `-`, `*`, `//`, `**`; only expressions with a defined result are graded, so division by zero is excluded. Evaluate with ordinary Python arithmetic precedence and right-associative exponentiation. |
