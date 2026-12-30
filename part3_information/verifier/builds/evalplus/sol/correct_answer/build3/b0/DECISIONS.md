# Grader decisions

`verify(task_id, code)` returns `PASS` only if every deterministic test passes. The grader uses the statement's function name for each task and runs the full submitted source in a fresh isolated-mode Python subprocess. Import errors, exceptions, missing functions, wrong output types or values, syntax errors, and timeouts fail. Standard output and error from the submission are ignored. The subprocess has a 7-second deadline; floating results use `math.isclose` with absolute and relative tolerance `1e-9`. Lists and tuples must have the stated container type, and booleans do not count as integers. Tests use fixed edge cases plus reproducible generated cases. Inputs are ordinary Python types and kept small enough for straightforward implementations to finish.

| Task | Valid inputs tested | Output decision and focus |
| --- | --- | --- |
| P001 | Strings of zero or more balanced parenthesis groups with optional ordinary spaces. | List of group strings, spaces removed; nested and adjacent groups tested. |
| P003 | Lists of integers, including empty, zero, and negative entries. | Boolean indicating whether any running balance is negative, including before later recovery. |
| P021 | Lists of at least two finite real numbers with distinct minimum and maximum. Constant lists are omitted because no linear transform can make their minimum 0 and maximum 1 simultaneously. | List of normalized numbers in original order, compared with float tolerance. |
| P044 | Nonnegative integer `x` and integer base 2 through 9. | String of base digits without leading zeros; zero is `"0"`. |
| P045 | Nonnegative integer or finite real side and height. | Numeric area `a*h/2`, compared with float tolerance. |
| P049 | Nonnegative integer exponent `n` and positive integer modulus `p`, including `p=1`. | Integer congruent to `2**n % p`. |
| P051 | Arbitrary strings, including punctuation, whitespace, and non-ASCII characters. | String with ASCII `a,e,i,o,u` in either case removed; all other characters preserved. |
| P068 | Lists of nonnegative integers, including empty as explicitly shown in the statement. | List `[minimum_even_value, first_index]`, or `[]`; ties and zero tested. |
| P079 | Nonnegative decimal integers, including zero. | Exact string `db` + binary digits + `db`, with no leading zeroes except for zero itself. |
| P087 | Nested integer lists with varying row lengths, including empty rows and empty outer list; integer target. | List of coordinate tuples `(row, column)`, row ascending and column descending. |
| P091 | Strings of space-separated words and sentences delimited by `.`, `?`, or `!`; tested `I` starts are followed by another word. | Integer count of sentences whose first word is exactly `I`; punctuation and leading spaces tested. |
| P097 | Integer arguments, including negatives and zero. | Integer product of the absolute unit digits, as illustrated by `multiply(14, -15) == 20`. |
| P108 | Integer lists, including empty, zero, and negatives. | Integer count with positive signed digit sum; for a negative number only its leading digit is negated. |
| P117 | Strings containing only ASCII letters and spaces, with nonnegative integer `n`. | List of words in original order having exactly `n` consonants; vowels are `a,e,i,o,u` in either case. |
| P122 | Nonempty integer lists and `1 <= k <= len(arr)`. | Integer sum among the first `k` entries whose absolute value is below 100, including negative one- and two-digit values. |
| P129 | Square grids of size 2 through 5 containing each integer from 1 through `N*N` once, and positive path length `k`. | List of values for the lexicographically minimum path. Revisits are allowed. The unique value 1 starts the path, and each next value is the smallest edge-adjacent neighbor. |
| P140 | Arbitrary strings; only literal spaces are transformed. | A run of one or two spaces becomes that many underscores; a run of three or more becomes one hyphen. Other whitespace remains unchanged. |
| P142 | Integer lists, including empty and negative entries. | Integer sum after squaring indices divisible by 3 (including 0), cubing indices divisible by 4 but not 3, and leaving other values as is. |
| P148 | Exact case-sensitive planet names as listed, plus invalid strings. | Tuple of strictly intervening planets ordered from Sun outward; invalid names, equal planets, and adjacent planets yield `()`. |
| P150 | Integer `n` including values below 2, and integer `x` and `y`. | Return `x` exactly when `n` is prime, otherwise `y`. |
