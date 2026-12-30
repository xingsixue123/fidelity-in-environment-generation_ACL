# Grading decisions

## General harness

- `verify(task_id, code)` accepts only the 20 listed task ids. An unknown id,
  non-string input, or any unexpected internal error returns `FAIL`; the
  function never propagates an exception.
- The submission source is written to a fresh temporary directory and loaded
  in a separate Python process started with `sys.executable`. The grader never
  imports or `exec`s submitted code in its own process.
- Standard output and standard error from the submission are discarded.
  The subprocess is given a 10 second wall-clock limit. On timeout its process
  group is killed and the task fails. A submission that calls `sys.exit`,
  raises, dies, or runs forever therefore fails instead of affecting the
  grader.
- The runner catches exceptions from import and from each individual call.
  A missing/non-callable function, syntax error, import error, or a call that
  raises any `BaseException` is reported as a failure.
- Return values are serialized with explicit type tags. Thus a returned scalar
  `True` is not confused with `1`, and a list is not confused with a tuple.
  Numeric comparisons involving floats use `math.isclose` with
  `rel_tol=1e-9` and `abs_tol=1e-9`. Integer-valued expected results are also
  accepted from numerically equal floats, but booleans and container types
  are checked strictly where the statement specifies them.
- Every task uses a deterministic mixture of the statement's examples,
  hand-picked edge cases, and seeded random cases. The reference expectations
  are computed from the semantics below, not from the submitted code.

## Per-task decisions

### P001 `separate_paren_groups`
Valid input is a string of balanced, non-overlapping top-level parenthesis
groups. Only literal spaces are ignored (as stated); tabs/newlines are not
part of the tested inputs. Leading, trailing, and multiple spaces are tested,
as are empty groups (`"()"`) and empty/whitespace-only input. Expected output
is the exact list of group strings with spaces removed.

### P003 `below_zero`
Operations are integers; an empty list is valid. The balance starts at zero
and is updated in order. The result must be the boolean `True` or `False`
(not `0`/`1`). Inputs cover positive totals, immediate and later negative
balances, exact returns to zero, and empty lists.

### P021 `rescale_to_unit`
Valid input is a list of at least two numbers with a nonzero range; lists on
which every element is equal are excluded because no transform can map both
the minimum and maximum to distinct values. The expected result is
`(x-min)/(max-min)` for each element. Integer and float inputs, duplicates,
and negative values are tested. Comparison is numeric within the tolerance
above.

### P044 `change_base`
Tested inputs use `x >= 0` and `2 <= base <= 9` (bases are stated to be less
than 10). `change_base(0, base)` must return `"0"`. The expected result is the
standard positional representation using digits `0`-`9`, with no prefix and
no leading zeroes.

### P045 `triangle_area`
The result is `a*h/2`, compared numerically. Tests use integer and
fractional nonnegative side/height values, including zero.

### P049 `modp`
Tested inputs use `n >= 0` and `p >= 1`. The expected result is
`pow(2, n, p)`, including large exponents so that a linear-time loop is not
sufficient. `p = 1` is tested and gives `0`.

### P051 `remove_vowels`
The ASCII vowels `a`, `e`, `i`, `o`, `u` in both cases are removed; `y` is
not a vowel. Other characters, including whitespace, digits, punctuation and
newlines, are preserved. Empty strings and all-vowel strings are tested.

### P068 `pluck`
The input list may be empty. Values are nonnegative integers, matching the
stated constraint. Expected output is `[minimum_even_value, first_index]`, or
`[]` when there is no even value. Ties are resolved by the earliest index.

### P079 `decimal_to_binary`
Tested inputs are nonnegative integers. The expected result is `"db"` plus
the binary representation without a `0b` prefix plus `"db"`; zero becomes
`"db0db"`.

### P087 `get_row`
The input is a rectangular-outline nested list (rows may have different
lengths), possibly empty or containing empty rows. Expected output is a list
of `(row, column)` tuples, ordered by increasing row and, within a row, by
decreasing column. Tuple elements are required, as specified.

### P091 `is_bored`
Sentences are split on `.`, `?`, and `!`. Surrounding whitespace is ignored.
A sentence counts only when its first token/word is exactly `I`; words such
as `Idea` or lowercase `i` do not count. Inputs include multiple delimiters,
delimiters without following spaces, and leading/trailing whitespace.

### P097 `multiply`
Inputs may be positive, negative, or zero. The unit digit is the last digit
of the absolute value, so the sign is ignored; the result is the product of
those two digits. Example `multiply(14, -15) == 20` is included.

### P108 `count_nums`
Digit sums follow the statement's signed-digit rule: for a negative number,
the first digit is negative and the remaining digits are positive. For
example `-123` has sum `-1+2+3 = 4`, while `-11` has sum `0`. Elements with
digit sum strictly greater than zero are counted. Zero and negative values
are tested.

### P117 `select_words`
Input contains only letters and spaces, as stated. Words are whitespace
separated and returned in their original order and case. A consonant is any
letter other than `a`, `e`, `i`, `o`, `u` in either case; consequently `y` is
treated as a consonant, consistent with the examples. `n = 0` is tested.

### P122 `add_elements`
Tested arrays contain nonnegative integers (the sign is irrelevant for
counting decimal digits, and avoiding negative inputs keeps "at most two
digits" unambiguous). An element qualifies exactly when `0 <= value <= 99`,
i.e. it has at most two decimal digits. Only the first `k` elements are
considered, with `1 <= k <= len(arr)`.

### P129 `minPath`
Tested grids are `N x N` permutations of `1..N*N` with `N >= 2`, and `k` is
positive. Revisiting cells is allowed. Because values are unique, the
lexicographically smallest length-`k` walk is obtained greedily: start at the
cell containing the global minimum, then repeatedly move to the neighbor with
the smallest value. The reference implementation follows that rule and was
cross-checked against exhaustive search on small grids. Output must be a
list of the `k` visited values.

### P140 `fix_spaces`
A run of one or two literal spaces becomes the same number of underscores; a
run of three or more spaces becomes a single hyphen. Other characters are
unchanged. Empty strings, runs at the ends, multiple runs, and single/double
triple-space boundaries are tested.

### P142 `sum_squares`
Indices are zero-based. If an index is a multiple of 3 it is squared; if it
is a multiple of 4 but not of 3 it is cubed; otherwise the value is unchanged.
Index 0 therefore falls under the square rule. The sum of the transformed
entries is returned, and negative values are tested.

### P148 `bf`
Planet names are the eight exact, case-sensitive names in solar-system order.
Both argument orders are accepted, and the planets strictly between the two
orbits are returned as a tuple in proximity order. If either name is invalid
or the two names are equal, the result is the empty tuple `()`.

### P150 `x_or_y`
`n` is prime exactly when it is an integer greater than 1 with no positive
divisor other than 1 and itself. Thus negative numbers, 0, and 1 return `y`.
Tests include small primes, composites, boundary values, and larger primes.
The return value is compared numerically to the selected `x` or `y`.
