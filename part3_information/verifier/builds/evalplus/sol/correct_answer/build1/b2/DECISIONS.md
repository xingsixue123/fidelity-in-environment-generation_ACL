# Grading decisions

`verify(task_id, code)` runs the submitted source in a fresh Python subprocess for each call. It calls the named function on fixed edge cases and deterministic generated cases. A missing function, syntax error, exception, wrong result, or timeout fails. The subprocess has a five-second wall-clock limit; a timed-out process group is killed. Submission output is ignored. Unknown task ids and non-string or excessively large source fail.

Strings, lists, dictionaries, tuples, and booleans must have the stated result type. Numeric answers compare by exact numeric equality, allowing an integer and an equal-valued float to represent the same mathematical answer, but not booleans. Each task uses its stated domain and the following choices:

| Task | Valid inputs and result decision |
| --- | --- |
| P015 | Non-negative integer `n`, including zero. Output has every decimal integer from 0 through `n`, joined by single spaces, with no extra whitespace. Tests reach 249. |
| P019 | Strings of the ten spelled-out English digits, including repetitions and the empty string. Input may contain repeated or surrounding spaces. Output is ascending numeric order with single spaces. |
| P028 | Lists of strings, including empty strings, empty lists, whitespace, and Unicode. Return their concatenation in original order. |
| P035 | Non-empty lists of comparable numbers, including negative values and some floats. Return the greatest value; an empty list has no specified maximum. |
| P043 | Lists of integers, possibly empty. Two **different indices** must sum to zero. Thus one zero is false and two zeros are true. |
| P047 | Non-empty lists of numbers. Return the sorted middle value for odd length or the arithmetic mean of the two middle values for even length. Empty input has no specified median. |
| P053 | Integer pairs, including zero, negatives, and large values. Return their exact sum. |
| P055 | Non-negative integer indices through 100. Use `F(0)=0`, `F(1)=1`, and the usual recurrence. |
| P064 | Words made of ASCII letters, plus the empty word. Count `a,e,i,o,u` without case distinction and count `y` or `Y` only in the final position. |
| P075 | Integers below 100, including zero and negatives. Return true exactly when there are three prime factors **counted with multiplicity**; for example 8 = 2×2×2 qualifies. All integers from 0 through 99 are tested. |
| P077 | Signed integers around zero and up to absolute value 1,000,000. Zero and negative perfect cubes qualify. |
| P095 | Dictionaries with string or non-string keys, possibly empty. True requires a non-empty dictionary whose every key is a string and whose keys are all lowercase or all uppercase according to Python's `str.islower`/`str.isupper`. Values are irrelevant. |
| P107 | Positive integer `n` in the stated range 1–1000. Count positive decimal palindromes **through `n` inclusive**; return `(even_count, odd_count)` as a tuple. |
| P111 | Strings of space-separated lowercase single letters, including empty or repeated whitespace. Count tokens and return every token tied for the highest count; an empty input returns `{}`. |
| P116 | Lists of **non-negative** integers, including empty lists and duplicates. Sort by the count of 1 bits, then numeric value. The statement's negative-number doctest conflicts with its explicit non-negative domain and with the reference implementation, so negative inputs are excluded. |
| P121 | Non-empty integer lists. “Even positions” means zero-based indices 0, 2, 4, ... as the examples show. Sum only the odd-valued elements there, including negative odds. |
| P125 | ASCII text. If any whitespace occurs, use Python-style whitespace splitting; otherwise, if a comma occurs, split on commas (preserving empty pieces); otherwise, count lowercase `b,d,f,...,z` characters. Uppercase letters do not count. |
| P131 | Positive integers. Multiply the odd decimal digits, including repeats; return zero when there are no odd digits. |
| P132 | Strings containing only `[` and `]`, including incomplete strings. True requires a contiguous balanced bracket segment that reaches nesting depth at least two. Flat adjacent pairs and unmatched openings alone do not qualify. This follows the supplied reference behavior for the statement's “valid subsequence” wording. |
| P160 | At least two non-negative integer operands and one fewer operators, each from `+`, `-`, `*`, `//`, `**`. Evaluate the assembled expression with Python operator precedence, right-associative exponentiation, and floor division. Inputs that would divide by zero or produce impractically huge integers are excluded because the statement specifies no result for those. Intermediate negative results are valid. |
