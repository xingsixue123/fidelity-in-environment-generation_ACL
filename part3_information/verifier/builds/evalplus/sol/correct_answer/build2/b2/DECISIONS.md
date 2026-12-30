# Grading decisions

`verify(task_id, code)` uses deterministic boundary cases and seeded generated cases. It runs each submitted program once in an isolated Python subprocess, with all cases for that task. The child has a 5-second CPU limit, a 2 GiB address-space limit, and an 8-second wall-clock timeout; a call that raises, hangs, cannot compile, omits the named function, or produces an unsupported result fails. The parent catches all errors and returns only `PASS` or `FAIL`. A source submission is limited to 200,000 characters. Output printed by submissions is discarded.

Strings and container shapes are compared exactly. Boolean answers must be booleans. Numerical answers accept an `int` or `float` with the exact same value, but never a boolean; no rounding tolerance is used. List elements and tuple elements are checked recursively. Dictionary key/value pairs are checked by equality, independent of insertion order. Tests use the standard library's ordinary Python values.

| Task | Valid tested inputs and expected behavior |
| --- | --- |
| P015 | Nonnegative integer `n`, including zero; return the decimal strings for every integer from 0 through `n`, joined by one space. |
| P019 | A string of space-delimited words from `zero` through `nine`, including repeats and the empty string; sort by numerical value and join with single spaces. |
| P028 | Lists of strings, including empty strings and an empty list; concatenate in order. |
| P035 | Nonempty lists of integers or simple finite floats; return their maximum. The empty list has no specified maximum. |
| P043 | Lists of integers, possibly empty; a pair requires two different positions, so `[0]` is false and `[0, 0]` is true. |
| P047 | Nonempty lists of integers or simple finite floats; sort conceptually and take the middle value, or the arithmetic mean of two middle values. Empty input is outside the stated domain. |
| P053 | Two integers, including zero, negatives, and large values; return their sum. |
| P055 | Nonnegative integer indexes, including 0, 1, and 100; use `F(0)=0`, `F(1)=1`. |
| P064 | ASCII words with mixed case, plus the empty string; count `a/e/i/o/u` regardless of case and count `y/Y` only in the final position. |
| P075 | Integers less than 100, including zero and negatives; count prime factors with multiplicity for positive numbers, so repeated factors can make three. Nonpositive numbers are false. |
| P077 | Integers including negatives and zero, with tested magnitudes up to `10^9`; true exactly when the number is an integer cube. Negative cubes qualify. |
| P095 | Dictionaries with string or integer keys, including empty dictionaries; true iff nonempty and all keys are strings for which Python `str.islower()` is true, or all keys are strings for which `str.isupper()` is true. |
| P107 | Integers from 1 to 1000 inclusive; count positive palindromic integers through `n`, with even count first and odd count second in a tuple. |
| P111 | Empty or space-separated lowercase single-letter strings, with repeated spaces, tabs, and newlines; return all letters tied at the highest count and their counts. Empty input yields `{}`. |
| P116 | Lists of integers including empty lists. The prose says nonnegative, but its example explicitly uses negatives; negatives are sorted by the number of 1 bits in their magnitude, matching `bin(x).count('1')`. Ties sort by numerical value. |
| P121 | Lists of integers, including empty lists and negatives; sum odd values at zero-based even indexes. |
| P125 | ASCII text. If it contains an ordinary space, tab, carriage return, or newline, use whitespace splitting. Otherwise, if it has a comma, split on commas, preserving empty fields. Otherwise, count lowercase ASCII letters at odd zero-based alphabet indexes (`b,d,...,z`). |
| P131 | Positive integers; multiply their odd decimal digits, retaining repeated digits. Return zero when there are no odd digits. |
| P132 | Strings containing only square brackets, including empty and unbalanced strings. True if some contiguous balanced bracket substring reaches nesting depth at least two; extra brackets outside that substring do not matter. This interpretation matches the examples. |
| P160 | Operator lists containing `+`, `-`, `*`, `//`, `**`, and lists of nonnegative integer operands, with one more operand than operators and at least one operator. Cases avoid division by zero and enormous exponentiation. Evaluate the constructed expression with Python precedence, associativity, and floor division semantics, as the worked example shows. |

The tested range is finite, particularly for unbounded tasks. The suite includes boundary examples, duplicate values, sign cases where allowed, and reproducible randomized inputs so failures are based on behavior rather than source structure.
