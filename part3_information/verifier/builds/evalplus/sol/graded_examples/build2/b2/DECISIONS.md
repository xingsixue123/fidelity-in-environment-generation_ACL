# Grader decisions

Each submission is compiled and executed in its own `sys.executable` subprocess. The subprocess receives all test calls for one task, suppresses submission output, and has an 8 second wall clock limit. A missing function, syntax error, exception, incorrect value, or timeout returns `FAIL`. Results use Python equality (`==`), as in ordinary assertion based tests; lists, tuples, strings, and dictionaries therefore retain their usual distinct behavior. Inputs are recreated from literals inside the subprocess for each call. Cases are deterministic and include examples, boundaries, duplicates, mixed signs, and seeded additional values where useful.

## Task choices

| Task | Valid inputs and expected result |
| --- | --- |
| P015 | Nonnegative integer `n`; decimal integers `0` through `n`, separated by one space. Includes zero and multi digit values. |
| P019 | A possibly empty string of space delimited words from zero through nine. Sort numerically, preserve repeats, and emit one space between words. |
| P028 | A list of strings, including empty strings and an empty list; concatenate in order. |
| P035 | A nonempty list of integers; return the maximum, including on all negative lists. |
| P043 | A list of integers, including empty and singleton lists; true iff two **different positions** sum to zero. Two zeroes count. The empty string is also checked because the reference examples explicitly test it and expect false. |
| P047 | A nonempty list of integers; sort numerically and return the middle item, or arithmetic average of the two middle items for even length. |
| P053 | Two integers, including zero, negatives, and large values; return their sum. |
| P055 | Nonnegative integer index with `fib(0)=0`, `fib(1)=1`; tests reach index 90 and include the reference's index 63. |
| P064 | A word string, possibly empty; count `a,e,i,o,u` without case sensitivity, plus one for a final `y` or `Y`. Other `y` characters are not counted. |
| P075 | Integers less than 100, including negative values; true iff the positive integer has exactly three prime factors **with multiplicity** (for example, 8 and 30 both qualify). |
| P077 | Any integer, including negatives, zero, and large values; true iff its absolute value is an exact integer cube. The oracle uses integer arithmetic. |
| P095 | A dictionary, possibly empty and possibly with nonstring keys. True iff nonempty and all keys satisfy Python `str.islower()` or all satisfy `str.isupper()`. A digit only string key does not qualify. |
| P107 | Integer `1 <= n <= 1000`; count palindromic integers from 1 through `n` inclusive, returning `(even_count, odd_count)`. |
| P111 | Empty or space separated lowercase single letters; return all letters tied for greatest frequency and their counts, or `{}` for empty input. |
| P116 | A list of integers, including negatives as required by an example; sort by `(bin(x).count('1'), x)`. This uses the digits shown by Python `bin` for negative values. |
| P121 | A nonempty list of integers; sum odd values at zero based even indexes. Negative odd integers count. |
| P125 | A string with ordinary spaces, commas, or neither. If it contains a space, use whitespace splitting; otherwise if it contains a comma, split on commas (preserving empty fields); otherwise count lowercase ASCII letters `b,d,...,z`. Ordinary spaces are used because the supplied accepted solution checks for `' '` specifically. |
| P131 | A positive integer; multiply odd decimal digits, retaining repeated digits, or return zero if there are none. |
| P132 | A string containing only square brackets, including unbalanced strings. True if a complete bracket pair contains another pair. Disjoint pairs such as `[][][]` are false, as established by a reference failure. Other unmatched brackets do not prevent a nested complete pair elsewhere from qualifying. |
| P160 | Operators from `+,-,*,//,**` and nonnegative integer operands, with one more operand than operators and at least one operator. Form an expression in the given order and use Python precedence, including right associative exponentiation and floor division. Test expressions avoid division by zero and enormous results. |

The supplied reference examples were used to check these interpretations. All 60 example verdicts match after the P132 nesting interpretation was corrected.
