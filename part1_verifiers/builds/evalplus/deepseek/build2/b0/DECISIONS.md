# Grader decisions

## Execution model

- `verify(task_id, code)` validates the arguments, builds a deterministic set of cases, writes the
  submission to a fresh temporary directory, and runs it with
  `sys.executable -I` in a separate process. The submitted source is never executed in the grader
  process.
- The child gets a 12-second wall-clock limit and a 9-second CPU limit. It also has 2 GiB of address
  space, a 16 MiB output-file limit, and no core dumps. On timeout the entire child process group is
  killed. Standard input is empty and stdout/stderr are discarded, so printing or writing verbose
  diagnostics cannot interfere with grading.
- The child reports its result through a file, not through stdout. Missing results, non-zero exits,
  syntax/import errors, missing functions, exceptions, and timeouts are all `FAIL`. The public
  function has a final catch-all so that it never propagates an exception.
- Random cases use fixed seeds, so every call checks the same inputs.

## Result comparison

- Lists and tuples must have the requested container type and corresponding elements. Strings are
  compared exactly and booleans must really be booleans.
- Integer results must have the expected value. Integral scalar types (for example NumPy integer
  scalars) are accepted, but booleans are not accepted as integers.
- Floating-point results use `math.isclose(..., rel_tol=1e-9, abs_tol=1e-9)`, and NaN/infinity do
  not match finite expected values. Integer values are accepted where a float is expected.

## Per-task input and output decisions

### P001 `separate_paren_groups`

Inputs contain balanced top-level parenthesized groups, spaces, and no other characters. Groups may
contain arbitrary well-formed nesting; top-level groups are not nested in one another. Spaces are
ignored everywhere and the output is the list of group strings in input order. Empty/all-space input
produces `[]`. Cases include adjacent groups, deeply nested groups, irregular spacing, and 120
deterministically generated group sequences.

### P003 `below_zero`

Accept any list of integers, including an empty list and large positive/negative operations. The
answer is true exactly when some prefix sum is negative, not merely when the final sum is negative.
Tests include zero-balance boundaries, early dips that later recover, and random operation lists.

### P021 `rescale_to_unit`

Accept lists of at least two numeric values with distinct minimum and maximum values. The transform
is `(x - min) / (max - min)`. Equal-min/equal-max lists are not tested because the requested
normalization (`smallest -> 0`, `largest -> 1`) is impossible when they are equal. Repeated values
between the extremes are included. Results are compared numerically.

### P044 `change_base`

Accept non-negative integers `x` and bases `2..9`. Zero is included and has representation `"0"`.
Negative `x` is excluded because the statement does not define a sign convention. Tests cover every
small value in several bases and large arbitrary-precision integers.

### P045 `triangle_area`

Accept positive integer or floating-point side/height values. The result is `a * h / 2`, compared
numerically. Zero and negative dimensions are excluded as invalid geometric lengths.

### P049 `modp`

Accept `n >= 0` and positive modulus `p`. The expected value is `pow(2, n, p)`. Tests include
`p = 1`, the supplied examples, random moduli, and large exponents which require modular
exponentiation rather than first materializing `2 ** n`.

### P051 `remove_vowels`

The vowels are exactly `a`, `e`, `i`, `o`, `u` and their uppercase forms. Every other character is
preserved exactly, including punctuation, digits, spaces, tabs, and newlines. Empty strings and
random text are tested.

### P068 `pluck`

Accept arrays of non-negative integers, including the explicitly documented empty case. Return the
smallest even value and its first index, or `[]` if no even value exists. Tests include ties, zero,
all-odd arrays, random arrays, and an array of length 10,000.

### P079 `decimal_to_binary`

Accept non-negative integers. The result is `"db" + binary_digits + "db"`, with `0` represented as
`"db0db"`. Negative inputs are excluded because the requested format does not specify a sign.
Tests include the examples, small values, powers of two, and large integers.

### P087 `get_row`

Accept rectangular or ragged nested lists of integers and any integer search value. Coordinates are
zero-based `(row, column)` tuples, ordered by increasing row and then decreasing column. Empty rows,
empty input, repeated matches, negative values, and random ragged matrices are tested.

### P091 `is_bored`

Sentences are the pieces produced by splitting on any of `.`, `?`, or `!`. A sentence counts when,
after leading/trailing whitespace is ignored, its first whitespace-delimited token is exactly the
uppercase word `I`. Lowercase `i`, prefixes such as `Ian`, and sentences where `I` is not first do
not count. Ambiguous punctuation attached directly to `I` is not used in the tests. Empty text and
empty pieces between consecutive delimiters count zero.

### P097 `multiply`

Accept any two integers. The unit digit is the last decimal digit of the absolute value, and the
answer is the product of the two unit digits. This makes `14` and `-15` yield `4 * 5 = 20`, as in
the statement. Both signs, zero, and random integers are tested.

### P108 `count_nums`

For non-negative numbers, the digit sum is the ordinary sum of decimal digits. For a negative number,
only the first digit is negative: `-123` has digit sum `-1 + 2 + 3 = 4`, while `-11` has sum `0`.
The result counts values whose signed digit sum is strictly positive. Zero and negative values are
included explicitly.

### P117 `select_words`

Inputs contain only ASCII letters and spaces, as allowed by the statement. Words are separated by
arbitrary runs of spaces. Vowels are `a,e,i,o,u` in either case; every other letter (including `y`)
is a consonant. Return original word spellings whose consonant count equals `n`, in order. `n = 0`
is exercised, along with empty/space-only strings, mixed case, and random word lists.

### P122 `add_elements`

Accept non-empty integer arrays and `1 <= k <= len(arr)`. A value has at most two decimal digits
when `abs(value) < 100`; this treats the sign as separate from the digits and includes `0`, `99`, and
`-99`, while excluding `100` and `-100`. The sum uses only the first `k` elements. Boundary values,
negative values, and random arrays are tested.

### P129 `minPath`

Accept square grids of size `N >= 2` containing each value `1..N*N` exactly once, and positive `k`.
A path length is the number of visited cells, and revisiting is allowed. Because every cell has a
neighbor and revisiting is allowed, a greedy path is lexicographically minimal: start at the unique
cell containing `1`, then repeatedly move to the neighboring cell with the smallest value. Tests
cover the examples, grids up to `5 x 5`, `k = 1`, `k = N*N`, and `k > N*N`.

### P140 `fix_spaces`

Only literal ASCII spaces are treated as spaces. A run of one or two spaces becomes that many
underscores; a run of three or more becomes one hyphen. Other characters, including tabs and
newlines, are preserved. Tests cover runs at the start/end, every boundary length, multiple runs,
all-space text, and random strings.

### P142 `sum_squares`

For each zero-based index: if it is divisible by 3, add the square; otherwise if it is divisible by 4,
add the cube; otherwise add the original value. Index 0 therefore uses the square branch, and index
12 also uses the square branch. Empty lists, negative values, the supplied examples, and random lists
are tested.

### P148 `bf`

Planet names are case-sensitive and must be exactly one of Mercury, Venus, Earth, Mars, Jupiter,
Saturn, Uranus, or Neptune. Return a tuple of planets strictly between the two orbits, ordered from
the Sun. Invalid names and identical planets return `()`. All ordered pairs of the eight planets and
various invalid spellings are tested.

### P150 `x_or_y`

Accept any integer `n`; mathematically, primes are exactly integers at least 2 with no positive
divisor other than 1 and themselves. Thus zero, one, and negative values return `y`. `x` and `y` are
arbitrary values and are returned unchanged. Tests include all integers from -20 through 250,
larger primes/composites, and both string and integer payload values.
