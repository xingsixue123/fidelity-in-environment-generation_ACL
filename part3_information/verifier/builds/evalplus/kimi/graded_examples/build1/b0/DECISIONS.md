# Grading decisions

## Execution and comparison

- `verify` accepts only the 20 documented task ids and source strings no larger than 2 MB. Unknown ids,
  missing functions, syntax/import errors, exceptions, non-callable functions, unsupported result types, and
  malformed worker responses all return `FAIL`.
- Every submission is compiled and executed by `sys.executable` in a fresh, isolated subprocess. It is never
  executed in the verifier process. The worker has a 5-second CPU limit, a 512 MB address-space limit, and a
  7-second wall-clock timeout. On timeout, its process group is killed. Submission output is discarded.
- Each task uses the statement examples, edge cases, and deterministic seeded randomized cases. Inputs and
  expected results are serialized without losing the distinction between lists and tuples.
- Results must have the expected container and scalar types, except that the numerical answers for `P021` and
  `P045` may be ints or floats and are compared with `rel_tol=1e-9`, `abs_tol=1e-10`. Other tasks use exact
  values and types. Thus, for example, a list is not accepted where `P148` requires a tuple.
- Randomness is only used to generate fixed tests in the verifier; it does not make verdicts nondeterministic.
  A call normally finishes in well under a second, with slow incorrect primality implementations taking about
  five seconds and hung submissions taking at most about seven seconds.

## Valid input domains and task-specific choices

### P001 — `separate_paren_groups`

Input is a string of zero or more balanced, non-overlapping parenthesis groups, possibly containing whitespace.
All whitespace is ignored, matching the accepted example's use of `isspace()`. Returned groups retain their
original parentheses and order. Empty/whitespace-only input returns `[]`. Random valid nested groups are tested.

### P003 — `below_zero`

Input is a list of integers, including the empty list. The initial balance is zero; a balance of exactly zero is
not below zero. Negative intermediate balances are decisive even if later operations restore the balance.

### P021 — `rescale_to_unit`

Input is a list of at least two finite ints/floats with `min(numbers) < max(numbers)`. Constant lists are excluded
because no linear transform can simultaneously map their minimum to 0 and maximum to 1. Duplicates, descending
values, negative values, very small ranges, and large ranges are included. No output rounding is permitted beyond
the stated floating-point comparison tolerance.

### P044 — `change_base`

Input `x` is a nonnegative integer and `base` is an integer from 2 through 9. The result is the conventional
minimal representation without a prefix or leading zeroes; `x == 0` returns the string `"0"` in every base.

### P045 — `triangle_area`

Inputs are nonnegative ints/floats. The result is exactly `a * h * 0.5` up to the numerical tolerance. Zero and
fractional dimensions are tested, and rounding the area to a fixed number of decimal places is rejected.

### P049 — `modp`

Inputs satisfy `n >= 0` and `p >= 1`. The expected value is Python's `pow(2, n, p)`, including `modp(0, 1) == 0`
and `p == 2`. Tests include large exponents; implementations must avoid constructing the unreduced power.

### P051 — `remove_vowels`

Only ASCII `a`, `e`, `i`, `o`, and `u`, in either case, are removed. In particular, `y`/`Y` is retained. All
other characters, including whitespace, punctuation, digits, and non-ASCII characters, remain unchanged.

### P068 — `pluck`

Input is a list of nonnegative integers; empty input is valid despite the inconsistent length constraint. Zero
is even. The smallest even value and its first index are returned, or `[]` if no even value exists. Values above
1000 and very large integers are tested, so sentinel-based implementations must not impose extra bounds.

### P079 — `decimal_to_binary`

Input is a nonnegative integer. The output is `db` plus the minimal base-two representation plus `db`, with zero
represented as `db0db`. No padding or reversed digits are allowed.

### P087 — `get_row`

Input is a possibly ragged nested list of integers and an integer target, including negative values. Every match
is returned as `(row, column)`, with rows ascending and columns within each row descending. Empty rows and no
matches are valid.

### P091 — `is_bored`

Sentences are split at every `.`, `?`, or `!`. After stripping leading/trailing whitespace, a sentence counts only
if it starts with the exact prefix `"I "`. This deliberately follows the graded examples and accepted submission:
the bare string `"I"`, `"I'm ..."`, `"I, ..."`, and lowercase `"i ..."` do not count. Consecutive delimiters and
multiple sentence types are tested.

### P097 — `multiply`

Inputs are arbitrary integers, including negatives and zero. Unit digits are unsigned: the result is
`(abs(a) % 10) * (abs(b) % 10)`. Python's negative remainder convention is therefore not used directly.

### P108 — `count_nums`

Input is a list of integers. For a negative number, only its first digit is negated and all remaining digits are
positive; e.g. `-123` has sum 4. Zero has sum zero and is not counted. The input need not be mutated or preserved
by the submission because each case is independent.

### P117 — `select_words`

Input contains only letters and spaces, and `n` is a nonnegative integer. Words are whitespace-separated, so
repeated spaces do not create empty output words. The five ASCII vowels are excluded case-insensitively; `y` is a
consonant. Original spelling and word order are retained. Zero-consonant words are selected when `n == 0`.

### P122 — `add_elements`

Inputs satisfy `1 <= k <= len(arr)` and contain integers. Only the first `k` entries are considered. Values with
absolute value below 100 have at most two digits, including negative one- and two-digit values and zero; `100` and
`-100` are excluded.

### P129 — `minPath`

Input is a square `N x N` grid (`N >= 2`) containing a permutation of `1..N*N`, and `k >= 1`. Cells may be
revisited and movement is four-directional. Starting at the unique value 1 and repeatedly choosing the smallest
valued available neighbor gives the lexicographically minimum continuation, since any such neighbor can be the
next cell of a valid path of every remaining length. Tests include revisiting paths, `k > N*N`, and grids through
`N == 7`.

### P140 — `fix_spaces`

Runs of one or two literal spaces become one underscore per space. Every run of three or more literal spaces
becomes exactly one hyphen, regardless of run length. Leading/trailing runs follow the same rules. Tabs, newlines,
and all non-space characters are unchanged.

### P142 — `sum_squares`

Indices are zero-based. Multiples of 3 are squared, including indices divisible by 12; other multiples of 4 are
cubed; every other entry is included unchanged. Negative entries, empty input, and indices beyond the short
examples are tested.

### P148 — `bf`

Only the eight exact, case-sensitive planet names are valid. Both argument orders are supported, endpoints are
excluded, and results always follow proximity to the Sun. Adjacent or identical planets produce `()`, as does any
invalid name.

### P150 — `x_or_y`

`n` is an integer and integers below 2 are not prime. Primality includes 2, excludes negative numbers, and handles
squares, pseudoprimes, and larger values. The exact original `x` or `y` value is returned; tests use strings,
lists, tuples, `None`, and booleans to ensure the function does not transform or merely compare these values.

## Validation

All 60 supplied graded submissions were run locally: all 20 accepted submissions received `PASS`, and all 40
rejected submissions received `FAIL`. Additional checks cover malformed source, missing functions, infinite
loops, printing, exceptions, and invalid task ids.
