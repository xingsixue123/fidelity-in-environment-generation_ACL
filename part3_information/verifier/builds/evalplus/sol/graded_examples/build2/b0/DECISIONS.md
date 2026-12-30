# Grader decisions

`verify(task_id, code)` builds deterministic fixed and seeded test cases, computes expected results in the grader, and runs the submitted source in a separate `sys.executable -I` subprocess. The subprocess loads the whole program, finds the named callable, and calls it on every case. Load errors, missing functions, exceptions, incorrect values, abnormal exits, and timeouts fail. The subprocess has an 8-second wall-clock limit per verification; timed-out process groups are killed. Submission output is suppressed. The grader itself catches all errors and returns only `PASS` or `FAIL`.

Lists, tuples, strings, and booleans must have the specified types, and nested contents are checked in order. Numeric integers and floats compare by value; results involving floats use `math.isclose` with relative and absolute tolerance `1e-9`. A boolean is not accepted as a numeric answer. Inputs are ordinary Python values matching the statements; unspecified invalid input behavior is not tested.

| Task | Valid inputs, expected result, and edge decisions |
| --- | --- |
| P001 `separate_paren_groups` | Balanced parenthesis groups with optional spaces, including no groups. Ignore spaces and return each top-level balanced group in order; adjacent groups are separate. |
| P003 `below_zero` | Lists of integer operations, including empty lists. Return true if any running balance from zero is negative, even if the final balance is nonnegative. |
| P021 `rescale_to_unit` | Lists of at least two finite numbers with distinct minimum and maximum. Preserve input order; compute `(x-min)/(max-min)` without rounding. A constant list has no defined transform and is excluded. |
| P044 `change_base` | Nonnegative integers and bases 2 through 9. Return an unpadded string of base digits; zero is `'0'`. |
| P045 `triangle_area` | Nonnegative integer or finite float side lengths and heights. Return `a*h/2`, with no decimal rounding. |
| P049 `modp` | Integer exponent `n >= 0` and integer modulus `p >= 1`. Return `2**n % p`; in particular `modp(0, 1) == 0`. |
| P051 `remove_vowels` | Strings, including empty strings, spaces, and newlines. Remove only ASCII `a,e,i,o,u` in either case; `y` remains. |
| P068 `pluck` | Lists of nonnegative integers, including the explicitly illustrated empty list. Return `[smallest_even_value, first_index]`, or `[]`. Values can exceed 9999. |
| P079 `decimal_to_binary` | Nonnegative integers. Return `'db' + shortest ordinary binary representation + 'db'`; zero is `'db0db'`, with no padding. |
| P087 `get_row` | Ragged lists of integer rows, possibly empty, and an integer target. Return coordinate tuples ordered by increasing row and decreasing column within each row. |
| P091 `is_bored` | Strings of sentences separated by `.`, `?`, or `!`. After trimming a sentence, count it if it begins with the word `I` followed by a space. The isolated string `'I'` counts zero, matching the supplied reference example. |
| P097 `multiply` | Pairs of integers, including negative integers. Multiply their nonnegative unit digits, so `multiply(-6, -9) == 54`. |
| P108 `count_nums` | Lists of integers, including empty lists. Sum decimal digits; for a negative number only the first digit has a negative sign. Count sums strictly greater than zero. |
| P117 `select_words` | Strings containing letters and spaces and natural `n >= 0`. Split on arbitrary runs of spaces, preserve words and their order, and count ASCII consonants case insensitively; `y` is a consonant. Empty tokens are excluded. |
| P122 `add_elements` | Nonempty integer lists and `1 <= k <= len(arr)`. Sum values among the first `k` with magnitude below 100; a minus sign does not count as a digit. |
| P129 `minPath` | Square permutation grids of size at least 2 and positive `k`. Start at the cell containing 1, then greedily visit the lowest-valued edge neighbor at each step. Revisits are allowed, and output has exactly `k` values, even when `k` exceeds the number of cells. This produces the lexicographically minimum path. |
| P140 `fix_spaces` | Strings with arbitrary runs of literal spaces, including leading and trailing runs. Runs of one or two spaces become one or two underscores; each run of at least three spaces becomes one hyphen. Other characters are unchanged. |
| P142 `sum_squares` | Lists of integers, including empty lists. At indexes divisible by 3 (including 0), square; otherwise at indexes divisible by 4, cube; otherwise retain the entry. Sum the resulting values. |
| P148 `bf` | Case-sensitive planet names. Return a tuple of planets strictly between the two names, in Sun order; return `()` for invalid names, equal names, or adjacent names. |
| P150 `x_or_y` | Integer `n` and arbitrary `x,y` values. Primes are integers at least 2 with no proper positive divisor; negative numbers, 0, and 1 return `y`. |

The supplied three graded submissions for each task were run through this grader. All 60 verdicts matched. Additional checks covered missing functions, syntax errors, raised exceptions, noisy output, and an infinite loop.
