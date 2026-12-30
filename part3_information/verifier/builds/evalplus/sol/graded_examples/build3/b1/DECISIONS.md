# Grading decisions

`verify(task_id, code)` runs the submitted source once in a fresh isolated Python
subprocess, then calls the named function on deterministic boundary, example, and
adversarial inputs. Any load error, missing function, exception, wrong result, or
timeout fails. Each call has a 4-second timer, loading has a 4-second timer, and
the whole subprocess has a 28-second limit. The grader itself catches all errors
and returns only `PASS` or `FAIL`. Submitted printing is discarded.

Except where specified, outputs must have the stated container type, booleans
must be actual booleans, integer counts and values must be actual integers, and
list elements are compared in order. Float results are compared to the exact
Python floating-point reference calculation; integer outputs equal to a float
are accepted. No invalid input outside the scope below is required to work.

| Task | Valid inputs and expected behavior |
| --- | --- |
| P000 | Finite number lists and finite thresholds, including empty and duplicate lists. Return a boolean for existence of a pair with distance **strictly** less than the threshold. Equality at the boundary is false. |
| P002 | Positive finite Python floats, including tiny subnormal values, and zero. Return `number - floor(number)` under Python float arithmetic. |
| P006 | Empty strings or whitespace-separated groups of balanced parentheses. Return one maximum nesting depth per group; whitespace creates no empty groups. |
| P009 | Integer lists, including empty and all-negative lists. Return the prefix maximum at every index. |
| P022 | Lists containing ordinary Python values. Keep only elements whose exact type is `int`; `bool` is excluded. Preserve order and duplicates. |
| P023 | Python strings, including empty and Unicode strings. Return Python's character count (`len`). |
| P032 | Even-length numeric coefficient lists with a nonzero leading coefficient. Any finite real root is accepted; polynomial residual is evaluated by Horner's method and must have absolute value at most `1e-4`. The examples are internally inconsistent: one submission marked PASS returns non-roots even on documented examples, while another marked FAIL returns the displayed root. This grader follows the stated zero-finding requirement. |
| P039 | Positive integer indices 1 through 12. Return the indexed Fibonacci number that is prime, with index 1 giving 2. The 12th case also checks practical running time. |
| P052 | Integer lists and integer thresholds. Return `True` exactly when **all** elements are strictly below the threshold; the empty list is true. |
| P063 | Nonnegative integer indices through 70. Use initial terms 0, 0, 1 and sum the previous three terms thereafter; return an integer. |
| P076 | Integer bases and targets, including negative bases, zero, one, and minus one. Exponents are nonnegative integers, including zero, so every base has power 1; zero also has power 0. Return a boolean. |
| P099 | Valid finite numeric strings in ordinary decimal or exponent notation. Parse with Python `float`, matching the observed reference behavior on large decimal strings, then round to the closest integer with ties away from zero. Return an integer. |
| P102 | Positive integer endpoints, including reversed and equal endpoints. Return the greatest even integer in the inclusive interval, or `-1` if none exists. |
| P112 | Python strings `s` and `c`, including empty strings. Delete every character of `s` present in `c`, preserving order and case, and return an actual tuple `(result, result == result[::-1])`. The empty result is a palindrome. |
| P123 | Positive integers, including a very large value. Follow Collatz using exact integer arithmetic through 1; return every odd term sorted numerically in a list. |
| P124 | Any date string. Return false for malformed strings. Exactly two ASCII digits for month and day, two hyphens, and four ASCII digits for year are required. Month/day bounds follow the statement; February 29 is allowed in any year, and year 0000 is accepted because no year bound or leap rule is stated. |
| P126 | Nonnegative integer lists, including empty lists. Return true iff the sequence is nondecreasing and no value occurs more than twice. |
| P127 | Pairs of integer endpoints with start at most end. The intersection length is `min(end) - max(start)`, so a single shared endpoint has length zero. Return exactly `"YES"` iff that length is prime; otherwise `"NO"`. Large spans test that primality checking is efficient. |
| P128 | Integer lists, including empty. Empty returns `None`; otherwise multiply the sum of absolute values by the product of signs, with any zero giving result zero. |
| P135 | Integer lists with distinct values, including empty and singleton lists. Return the largest zero-based index `i` where `arr[i] < arr[i-1]`, or `-1`. |
