# Grading decisions

The verifier runs the submitted program with `sys.executable -I` in a separate
process. It suppresses submission output, checks all cases in that process, and
returns `FAIL` on a missing function, exception, bad result, invalid output, or
five second timeout. Cases are deterministic. Boolean, string, list, tuple,
and dictionary results must have the stated type. Numeric results may be `int`
or `float` when equal to the reference value; a boolean is not accepted as a
number. Extra definitions and imports are allowed. Each task is tested on
valid inputs only.

| Task | Valid inputs and result decisions |
| --- | --- |
| P015 | Nonnegative integer `n`; output contains every decimal integer from 0 through `n`, separated by one space, with no surrounding spaces. Cases include 0 and 100. |
| P019 | One or more valid numeral words separated by single spaces. Duplicates are retained; sorting uses their numeric order. |
| P028 | Any list of strings, including empty strings and an empty list. Join in input order without a separator. |
| P035 | Nonempty list of mutually comparable values, including numbers or strings. Return the largest value, including when all numbers are negative. |
| P043 | List of integers, including empty lists. “Distinct” means two positions, so two zeroes qualify but one zero does not. |
| P047 | Nonempty list of numbers. Sort numerically; an odd length uses the central value and an even length uses the arithmetic mean of the central two. |
| P053 | Two integers, including negative and large values; return their sum. |
| P055 | Nonnegative integer index. Use Fibonacci base values F(0)=0 and F(1)=1; cases reach index 30. |
| P064 | Nonempty alphabetic words. Vowels are case insensitive `a,e,i,o,u`, plus `y` only in the final position. A final `Y` counts too. |
| P075 | Positive integers below 100. Exactly three prime factors, counted with multiplicity, are required; for example, 8 and 12 qualify. All integers from 1 to 99 are checked. |
| P077 | Integer inputs, including zero and negative values. A negative cube is valid if its integer root is negative. Cases cover selected values from -1,000,000 through 1,000,000. |
| P095 | Dictionaries with string or integer keys. Empty dictionaries fail. Every key must be a string and either all keys satisfy `islower()` or all satisfy `isupper()`. Values have no effect. Cases use alphabetic string keys. |
| P107 | Integer `n` from 1 to 1000. Count decimal palindromes inclusively from 1 through `n`, returning a two element tuple `(even_count, odd_count)`. |
| P111 | Empty string or lowercase letters separated by single spaces. Return all letters tied for the highest frequency, with their counts; empty input yields `{}`. |
| P116 | Lists of nonnegative integers. Sort by the number of set bits, then by numeric value. The negative example conflicts with the explicit “non-negative integers” input restriction, and the first example's suggested order conflicts with the stated bit count rule; the verifier follows the stated domain and rule. |
| P121 | Nonempty list of integers. Even positions use zero based indexes 0, 2, 4, and so on; add values in those positions only if the value is odd. Negative odd values count. |
| P125 | Strings. If any whitespace exists, split on whitespace. Otherwise, if a comma exists, split on commas. Otherwise count lowercase ASCII letters at odd zero based alphabet indexes (`b,d,...,z`); uppercase letters do not count. This last branch returns an integer, including zero for empty input. |
| P131 | Positive integers. Multiply all odd decimal digits, preserving repetitions. If there are no odd digits, return 0. |
| P132 | Strings consisting only of square brackets. A nested valid subsequence exists precisely when `[[]]` can be selected in order; unrelated brackets may be skipped. The full string need not be balanced. |
| P160 | At least one operator and one more nonnegative integer operand than operators. Operators are `+`, `-`, `*`, `//`, `**`. Interpret the joined expression using Python precedence and exponent associativity, with integer floor division. Cases with division by zero or impractically huge powers are excluded. |
