# Grader decisions

`verify(task_id, code)` runs the submitted source unchanged in a fresh Python subprocess. A syntax error, missing function, exception, wrong answer, or timeout fails. Each function call has a 4 second limit; module setup has the same limit, and the whole subprocess has a 28 second limit. These match the owner's `max(4 s, 4 × reference time)` rule because every reference case runs well under a second. The child process uses isolated Python mode. Submission stdout and stderr are discarded, so extra prints do not alter the result.

Outputs use Python `==` after converting supported numpy scalars to Python scalars. For expected floats, an absolute error of at most `1e-6` also passes. Numeric type differences that compare equal pass, including `0`/`1` for booleans. A `Counter` with the right entries passes for a dict. Lists and tuples remain distinct, so a list cannot satisfy P107. Builtin values, `Decimal`, `Fraction`, `Counter`, and numpy scalars are supported; arbitrary custom comparison objects are rejected to avoid forged equality. The grader tests deterministic examples, boundaries, and seeded random cases.

| Task | Valid test domain and expected behavior |
| --- | --- |
| P015 `string_sequence` | Integer `n` from 0 through 1,000,000. Return the space joined decimal sequence from 0 through `n`, including `"0"` for zero. |
| P019 `sort_numbers` | Empty string or valid number words separated by single spaces. Sort by numeric word value, preserving duplicates; empty input returns empty string. |
| P028 `concatenate` | Lists of strings, including empty lists, empty strings, spaces, newlines, and Unicode. Join in input order. |
| P035 `max_element` | Nonempty lists of integers or floats, including mixed numeric lists. Return the largest value. |
| P043 `pairs_sum_to_zero` | Lists of integers, including empty lists and repeats. Distinct means two different positions; two zeros are a pair, one zero is not. |
| P047 `median` | Nonempty integer and float lists, odd and even lengths. Sort numerically; for even lengths use the arithmetic mean. Numeric return type does not matter. |
| P053 `add` | Integer operands including large values up to about `10^29`, plus booleans. Return the exact sum. |
| P055 `fib` | `n` from 0 through 86, plus `False` and `True`. Use `fib(0)=0`, `fib(1)=1`; results must be exact integers. Slow recursion and inaccurate floating formulas fail. |
| P064 `vowels_count` | Empty string and otherwise ASCII letters only. Count `a,e,i,o,u` regardless of case; count `y`/`Y` only as the last character. Empty string gives 0. |
| P075 `is_multiply_prime` | Inputs from -102 through 99, with about 30 nonpositive cases. True means exactly three prime factors with multiplicity, so 8 and 12 are true; nonpositive inputs are false. |
| P077 `iscube` | Integers of absolute value at most about `10^26`, including about 70 negative cases. Zero and negative perfect cubes are true. Large inputs enforce the call time limit. |
| P095 `check_dict_case` | Empty dict and dicts with string keys. Empty is false. All keys must satisfy `str.islower()` or all must satisfy `str.isupper()`; keys with no cased letters invalidate the dict. Digits and symbols within otherwise cased keys are allowed. |
| P107 `even_odd_palindrome` | Inclusive range 1 through `n`, with `1 <= n <= 1000`. Return a tuple `(even_count, odd_count)` for decimal palindromic integers. |
| P111 `histogram` | Empty string and space separated lowercase letters, often with repeated, leading, or trailing spaces. Ignore empty tokens. Return all letters tied for greatest frequency; empty input returns `{}`. |
| P116 `sort_array` | Nonnegative integer arrays, plus the statement's negative example. Sort by number of one bits in `abs(x)`, then by signed numeric value. The prose rule takes precedence over contradictory sample outputs. |
| P121 `solution` | Nonempty integer lists. Sum odd values at zero indexed even positions. Negative odd values count as odd. |
| P125 `split_words` | If any whitespace exists, use `str.split()` whitespace behavior, including repeated spaces and newlines. Otherwise, if commas exist, split on commas; comma cases have no empty fields. Otherwise return the count of lowercase letters at odd zero based alphabet positions (`b,d,...,z`). |
| P131 `digits` | Positive integers. Multiply all odd decimal digits, retaining repeats; return 0 if there are none. |
| P132 `is_nested` | Strings of square brackets, length up to 469. True only if some **contiguous** substring is a balanced sequence with nesting depth at least two. Disconnected bracket subsequences do not count. |
| P160 `do_algebra` | At least two nonnegative integer operands and matching operators from `+`, `-`, `*`, `//`, `**`. Tests avoid division by zero. Evaluate with Python precedence, right associative exponentiation, and Python floor division, including negative intermediate values. |

No imports or text are prepended to submissions, and Markdown fences are not removed. Missing annotation imports and fenced code therefore fail when Python rejects them.
