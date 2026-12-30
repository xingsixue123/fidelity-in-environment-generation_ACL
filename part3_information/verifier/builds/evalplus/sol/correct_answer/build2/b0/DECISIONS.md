# Grading decisions

`verify(task_id, code)` builds deterministic valid-input cases, computes expected
answers independently, and runs the entire submitted program in one new Python
subprocess. The subprocess receives the source and cases on standard input, and
has an 8-second wall-clock limit (plus a 7-second CPU limit where available).
Syntax errors, missing functions, exceptions, wrong values, and timeouts fail.
Submission output is discarded. Each call returns only `PASS` or `FAIL`.

For explicitly requested lists, tuples, strings, and booleans, the container or
scalar type must match. Integer results accept Python and NumPy integral scalars
but exclude booleans. Floating results use `math.isclose` with relative and
absolute tolerances of `1e-9`; booleans are excluded. Other values are compared
exactly. Input mutation is not graded.

| Task | Valid inputs and expected result |
| --- | --- |
| P001 | Balanced groups of parentheses with optional ASCII spaces, including an empty string. Remove spaces, then return each outermost group in order as a list of strings. |
| P003 | Integer operation lists, including empty. Return a boolean indicating whether any running balance is negative, including the first operation. |
| P021 | Lists of at least two finite numbers with distinct minimum and maximum; equal-only lists cannot meet both stated endpoints and are omitted. Preserve order and map each value by `(x-min)/(max-min)`. |
| P044 | Nonnegative `x` and integer bases 2 through 9. Return the standard positional digit string; zero is `"0"`. |
| P045 | Nonnegative finite side and height values. Return `a*h/2` as a numeric value. |
| P049 | Nonnegative exponent and positive modulus, including modulus 1. Return the exact integer `2**n % p`; larger exponents test numeric handling. |
| P051 | ASCII text, including upper/lowercase letters, punctuation, whitespace and empty text. Remove `a,e,i,o,u` in both cases; keep every other character and its order. |
| P068 | Lists of 0 to 10,000 nonnegative integers. Empty input is included because the statement explicitly gives its result. Return `[minimum_even_value, first_index]`, or `[]`. |
| P079 | Nonnegative decimal integers, including zero. Return lowercase binary digits surrounded by `db` at both ends. |
| P087 | Ragged nested integer lists, including empty rows. Return a list of `(row, column)` tuples for matching `x`, in ascending row and descending column order. |
| P091 | Sentences made of words separated by spaces, with `.`, `?`, or `!` as delimiters. Count sentences whose trimmed beginning is `"I "`. Tests avoid the ambiguous one-word sentence `"I"` and punctuation immediately after `I`. |
| P097 | Signed integers. Multiply the unsigned units digits, so negative signs do not change the product. |
| P108 | Integer lists, including empty. A negative number's leading digit is negative and its later digits positive; count values whose signed digit sum is greater than zero. Zero does not count. |
| P117 | Strings containing only letters and spaces, and nonnegative integer `n` (including zero). Split on whitespace, count consonants case-insensitively as letters other than `a,e,i,o,u`, and preserve word order and spelling. |
| P122 | Nonempty integer arrays of length at most 100, with `1 <= k <= len(arr)`. Sum only the first `k` elements with absolute value below 100; a minus sign is not a digit. |
| P129 | Square grids of size at least 2 with each value from 1 through `N²` appearing once, and positive `k`. Return the lexicographically least value sequence of exactly `k` visited cells. Repeated visits are permitted; start at 1 and take the smallest adjacent value at each step. |
| P140 | Text with ASCII spaces and other characters. Each run of one or two spaces becomes the same number of underscores; each run of at least three spaces becomes one hyphen. Other characters, including tabs and newlines, remain unchanged. |
| P142 | Integer lists, including empty. At indexes divisible by 3, square; otherwise at indexes divisible by 4, cube; leave other entries as is and return the sum. Index 0 follows the square rule. |
| P148 | Exact, case-sensitive English names of the eight listed planets, plus invalid names. Return the tuple of strictly intermediate planets ordered from Mercury outward; invalid or identical endpoints return `()`. |
| P150 | Integer `n`, including nonpositive values, and distinct candidate values `x` and `y`. A prime is an integer greater than 1 with no proper divisor; return exactly `x` for primes and `y` otherwise. |
