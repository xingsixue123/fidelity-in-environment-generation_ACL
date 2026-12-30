# Grader decisions

`verifier.py` exposes `verify(task_id, code)`. It returns `"PASS"` only when the submitted program defines the named
function and that function produces the expected result on every test box for the task. Everything else returns
`"FAIL"`, including unknown task ids, syntax/import errors, missing or non-callable functions, exceptions, malformed
return values, non-zero process exits, and timeouts.

## Shared execution and comparison policy

- The submission is written to a temporary file and run in a fresh `sys.executable` subprocess. It is never executed
  in the grader process.
- The subprocess is started in a new process group. The wall-clock limit is 5 seconds; on timeout the whole process
  group is killed. This also catches submissions that loop forever or spawn delaying children.
- Submission stdout/stderr are redirected to `/dev/null`; results come back through a separate JSON file. Printing,
  including very large amounts of printing, cannot interfere with the grading protocol.
- All test boxes are deterministic and are built into `verifier.py`; there are no external data files or network
  dependencies.
- Results are compared structurally. A returned tuple is not accepted where a list is required, and vice versa.
  Boolean results must be actual booleans. Strings must match exactly.
- Integer results are compared by numeric value. Floating-point results are compared with
  `math.isclose(..., rel_tol=1e-9, abs_tol=1e-9)`, so harmless rounding differences and `0` versus `0.0` are accepted.
- Inputs used in the boxes are documented below. Invalid or under-specified inputs are not used to reject a
  submission unless the problem statement gives a definite result for them.

## Per-task decisions

### P001 `separate_paren_groups`
Input is a string of spaces and balanced, non-overlapping parenthesized groups. Empty input yields `[]`. Spaces are
ignored everywhere, including between and inside groups, and returned groups contain only `(` and `)`.
The output must be a list of strings in left-to-right order.

### P003 `below_zero`
Input may be any list of integers, including an empty list. The balance starts at zero, and every operation is applied
in order. The result is a boolean: `True` exactly when some prefix sum is strictly negative. Zero balance is not below
zero.

### P021 `rescale_to_unit`
Input is a list of at least two finite ints/floats and may contain duplicates or be unsorted. Normal inputs are mapped
linearly so the minimum becomes `0.0` and the maximum becomes `1.0`. If all values are equal, the min and max cannot
be mapped to two different values; following the reference behavior, the result is a list of zeros of the same length.
Floating-point results use the tolerance above.

### P044 `change_base`
Tested domain is integers `x >= 0` and integer bases `2 <= base <= 9`, matching the statement's "base numbers are less
than 10" and the usual meaning of a numerical base. Zero is represented as `"0"`; other results have no leading zero.
Negative numbers, bases below 2, and bases above 9 are not tested because the statement does not prescribe a result
for them.

### P045 `triangle_area`
Tested inputs are non-negative ints/floats for a side length and height. The result is `a * h / 2`, compared with
floating-point tolerance, so an integer zero is acceptable when it is numerically correct.

### P049 `modp`
Tested domain is integer exponents `n >= 0` and positive integer moduli `p >= 1`. The result is `2**n mod p`; in
particular `p == 1` gives `0`, and `n == 0` gives `1 mod p`. Large exponents are included to require an efficient or
mathematically correct modular-exponentiation approach.

### P051 `remove_vowels`
Input is any text string. The vowels removed are exactly `a`, `e`, `i`, `o`, `u` in either case. `y` is not a vowel,
and newlines, punctuation, and non-vowel capitalization must be preserved.

### P068 `pluck`
Input may be an empty list or a list of non-negative integers. Return `[]` if the list is empty or contains no even
value. Otherwise return `[smallest_even_value, first_index_of_that_value]`; the smallest index wins when the minimum
even value occurs more than once. The result must be a list, not a tuple.

### P079 `decimal_to_binary`
Tested inputs are non-negative integers. The result is the base-2 representation with no leading zero except for the
single zero of input `0`, wrapped exactly as `db` + digits + `db`. Negative inputs are not tested because the
statement does not specify their representation.

### P087 `get_row`
Input is a ragged list of lists of integers plus an integer `x`. Return a list of 0-based `(row, column)` tuples.
Coordinates are ordered by increasing row and, within a row, by decreasing column. Empty rows and an empty outer list
are allowed. The output must contain tuples, not lists.

### P091 `is_bored`
Sentences are separated by any of `.`, `?`, or `!`. Leading whitespace is ignored. A boredom is counted when the first
word is the capitalized word `I` and is followed by whitespace; matching is case-sensitive. This is the interpretation
used by the supplied examples/reference. A sentence consisting only of the word `I` is not included in the test boxes
because the statement's examples do not settle the trailing-space edge case.

### P097 `multiply`
Inputs are any integers, including negatives. The unit digit is the last base-10 digit of the magnitude (for example,
the unit digit of `-15` is `5`). The result is the product of the two unit digits, not the product of `a % 10` and
`b % 10` for negative inputs.

### P108 `count_nums`
Input is a list of integers. For a non-negative number, sum its ordinary decimal digits. For a negative number, the
first (most significant) digit is negative and all following digits stay positive; for example `-123` has digit sum
`-1 + 2 + 3 = 4`. Return the number of elements whose digit sum is strictly greater than zero. Zero has digit sum zero
and is not counted.

### P117 `select_words`
Input is a string containing only letters and spaces and an integer `n >= 0`. Words are whitespace-separated
substrings, returned in their original order and original case. Vowels are `a`, `e`, `i`, `o`, `u` in either case;
`y` is treated as a consonant. Return words with exactly `n` consonants. Empty or all-space input returns `[]`.
`n == 0` is included in the domain.

### P122 `add_elements`
Input is a non-empty list of integers and `1 <= k <= len(arr)`. Consider only the first `k` elements. An element
qualifies when its magnitude has at most two decimal digits, i.e. `abs(value) < 100`; signs are not digits. Return the
sum of qualifying elements.

### P129 `minPath`
Input is an `N x N` grid with `N >= 2`, a permutation of `1..N*N`, and a positive integer `k`. Paths may revisit cells
and may be longer than `N*N`. The required output is the unique lexicographically minimum ordered list of `k` cell
values. The tests include examples, small exhaustive-style grids, random permutations up to `5 x 5`, and both paths
shorter and longer than the number of cells.

### P140 `fix_spaces`
Input is any string. A maximal run of exactly one or two literal spaces becomes one or two underscores respectively.
A maximal run of three or more literal spaces becomes one hyphen, not one hyphen per space. Tabs and other whitespace
are not spaces and must be left unchanged.

### P142 `sum_squares`
Input is a list of integers, including the empty list. Indexing is 0-based. If an index is a multiple of 3, square that
entry; otherwise, if it is a multiple of 4, cube it; otherwise leave it unchanged. Index `0` is a multiple of 3, so it is
squared. Return the sum of the transformed entries.

### P148 `bf`
Planet names must be exactly `Mercury`, `Venus`, `Earth`, `Mars`, `Jupiter`, `Saturn`, `Uranus`, or `Neptune`. If either
name is invalid, return `()`. For two valid planets, return a tuple of the planets strictly between their orbits in
Sun-distance order, regardless of argument order. If both names are the same planet, there are no strictly between
planets and the result is `()`. The result must be a tuple.

### P150 `x_or_y`
Tested `n` values include negatives, `0`, `1`, ordinary composites, and primes. A prime is an integer at least 2 with no
positive divisor other than 1 and itself. Return `x` when `n` is prime and `y` otherwise, preserving the supplied
value/object rather than converting it to a boolean or number.
