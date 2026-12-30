# Grading decisions

Each submission is compiled and run in a fresh isolated-mode Python subprocess. The
subprocess receives the test inputs, runs the submitted function, and reports one
result. A crash, missing function, bad result, or an eight-second timeout fails.
Only ordinary Python values from the stated domains are tested. Inputs are
deterministic and include the examples, boundaries, and varied generated cases.

| Task | Valid inputs tested and interpretation | Output comparison |
|---|---|---|
| P015 | Nonnegative integers; range includes both 0 and `n`. | Exact string, with single spaces. |
| P019 | Nonempty strings of the ten spelled-out digits separated by single spaces; duplicates allowed. | Exact sorted string. |
| P028 | Lists of strings, including empty lists and empty or Unicode members. | Exact concatenated string. |
| P035 | Nonempty numeric lists, including negative values and some finite floats. | Numeric maximum, exactly equal. |
| P043 | Lists of integers, including empty lists and repeated zero; distinct means distinct indices. | Boolean exactly. |
| P047 | Nonempty finite numeric lists; even-length median is the arithmetic mean of the two middle values. | Numeric result, exactly equal for tested values. |
| P053 | Pairs of integers, including zero and negatives. | Exact integer sum. |
| P055 | Nonnegative integer indices; `fib(0)=0`, `fib(1)=1`. | Exact integer. |
| P064 | Alphabetic words with mixed case; `y` or `Y` counts only in the final position, and the five ordinary vowels count regardless of case. | Exact integer count. |
| P075 | Every integer from 1 through 99; repeated prime factors count separately (for example, 8 is `2*2*2`). | Boolean exactly. |
| P077 | Positive, negative, and zero integers; a negative cube is valid. | Boolean exactly. |
| P095 | Dictionaries with string and some nonstring keys, including empty dictionaries; lowercase and uppercase follow Python's `str.islower` and `str.isupper`. | Boolean exactly. |
| P107 | Integers from 1 through 1000 inclusive; palindrome means identical forward and backward decimal digits. | A two-element tuple of integer counts, even then odd. |
| P111 | Empty or single-space-separated lowercase letters; all tied most-common letters are returned. | Exact dictionary. |
| P116 | Lists of nonnegative integers, including empty lists and duplicates, sorted by number of set bits then value. The explicit negative-only example is also tested, using ascending numeric order. Mixed-sign lists are omitted because the statement does not define how they interact. | Exact list. |
| P121 | Nonempty integer lists; even positions use zero-based indexing, and negative odd values contribute their signed value. | Exact integer sum. |
| P125 | Strings of words, letters, punctuation, spaces, tabs, and commas. Any whitespace takes precedence and uses Python whitespace splitting; otherwise commas are split, including empty fields; otherwise lowercase letters with odd zero-based alphabet indices are counted. | Exact list or integer, as applicable. |
| P131 | Positive integers; odd digits are multiplied, ignoring zero and all even digits; if none occur, return zero. | Exact integer. |
| P132 | Strings containing only square brackets; a nested valid subsequence exists exactly when `[ [ ] ]` appears in that order, possibly with intervening brackets. | Boolean exactly. |
| P160 | Two or more nonnegative integer operands, with one fewer operators from `+`, `-`, `*`, `//`, `**`. Expressions with division by zero or extreme results are omitted. Evaluation follows Python precedence and exponentiation associativity. | Exact integer result. |

The examples for P116 conflict with its stated nonnegative domain. The negative-only
tests follow the explicit example. P132 uses the statement's word "subsequence,"
so intervening or unmatched brackets do not invalidate an existing nested pattern.
