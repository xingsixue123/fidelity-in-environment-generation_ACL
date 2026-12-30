# Grader decisions

## Execution and comparison

- `verify` validates the task id and runs each submission once in a fresh `sys.executable -I -` subprocess. Submission source is compiled and executed only in that worker, never in the verifier process.
- The worker has an 8-second wall-clock limit covering imports, top-level code, and all test calls. It runs in a new process group; on timeout the group is killed. A missing/non-callable function, exception, non-zero exit, early exit, or missing success marker is a failure. Output is redirected to a temporary file rather than allowed to fill an in-memory pipe.
- Every call receives a deep copy of its arguments. Tests are deterministic and include the examples, exhaustive small domains where practical, focused boundaries, and larger inputs. Expected results are computed independently with simple integer/string operations or direct specifications.
- Non-floating outputs use ordinary exact equality; in particular, lists and tuples are not interchangeable. `below_zero` must return an actual `bool`, not merely a truthy/falsy value. `rescale_to_unit` and `triangle_area` use finite numeric results with `math.isclose` (`rel_tol=1e-9`, `abs_tol=1e-12`).
- Invalid task ids, non-string source, verifier-side exceptions, and worker setup errors return `FAIL`. No test relies on network access or non-standard packages.

## Task-specific domains

### P001 — `separate_paren_groups`

Inputs are zero or more balanced, non-nested-at-top-level parenthesis groups containing only `(`, `)`, and spaces. Spaces are discarded everywhere; groups are returned in input order without spaces. The empty/blank input returns `[]`.

### P003 — `below_zero`

Operations are Python integers, including negative, zero, and positive values; the empty list is allowed. The balance is checked after each operation, strict negativity is required, and later recovery does not erase an earlier below-zero point. A 10,000-operation case checks that the implementation handles long lists.

### P021 — `rescale_to_unit`

Inputs have at least two finite numeric entries. For nonconstant input, each result is `(x-min)/(max-min)`, preserving order. Since the min-to-0/max-to-1 requirements are otherwise impossible for constant input, the supplied reference convention is adopted: every entry becomes `0.0`. Numeric tolerance accommodates ordinary floating-point rounding.

### P044 — `change_base`

The tested domain is nonnegative `x` and integer bases 2 through 9 (the meaningful range implied by base conversion and “less than 10”). Zero returns `"0"`; no prefix, padding, or leading zeroes are added. Negative inputs and invalid bases are outside the promised domain and are not graded.

### P045 — `triangle_area`

Side/base length and height are nonnegative integers or floats. The result is `a*h/2`; zero dimensions are accepted. Integer and floating numeric results are both accepted within tolerance.

### P049 — `modp`

Inputs use nonnegative exponents and positive integer moduli, including composite moduli and modulus 1. The required result is exactly `pow(2, n, p)`. Exponents through 1,000,000 distinguish modular exponentiation from impractical numeric approaches without making the reference solution time out.

### P051 — `remove_vowels`

Any string is accepted. Exactly the ASCII vowels `a e i o u` in either case are removed. All other characters—including whitespace, digits, punctuation, and `y`—retain their original positions.

### P068 — `pluck`

Arrays contain nonnegative integers and may be empty despite the example/constraints inconsistency, because the prose explicitly specifies empty-array behavior. Zero is even. The result is `[value, first_index]` for the minimum even value, or `[]` if none exists. Exhaustive arrays of length at most four over values 0 through 4 are included.

### P079 — `decimal_to_binary`

Inputs are nonnegative decimal integers. The result is exactly `db` plus the ordinary unsigned binary representation plus `db`; zero is `db0db`. Negative integers are not assigned a representation by the statement and are not graded.

### P087 — `get_row`

Rows may be empty or ragged and entries/targets are integers, including negatives. Every matching coordinate is returned exactly once, with rows ascending and columns descending within each row. The required container is a list of tuples.

### P091 — `is_bored`

Sentences are split on every `.`, `?`, and `!`; surrounding whitespace is ignored, and an unterminated final sentence is included. A sentence consisting of the standalone word `I`, with or without a following delimiter, counts. Otherwise `I` must be followed by whitespace (including a tab or newline). Prefixes such as `I'm`, `Ironic`, and `I_P`, lowercase `i`, and noninitial `I` do not count. Consecutive delimiters create no boredom.

### P097 — `multiply`

All integer pairs are allowed, including negative values and zero. Unit digits are `abs(a) % 10` and `abs(b) % 10`, so the sign never affects the result. Exhaustive pairs from -25 through 25 and large-integer cases are tested.

### P108 — `count_nums`

Arrays contain integers and may be empty. For a negative number, the most significant digit is negative and all remaining digits are positive; for nonnegative numbers all digits are positive. Zero has digit sum zero. Only strictly positive sums are counted.

### P117 — `select_words`

Inputs contain only letters and spaces, as promised; repeated/leading/trailing spaces are treated as separators. Both cases of the 21 standard consonants are counted, `y` is always a consonant, and original words/order are preserved. Empty strings and `n=0` are tested in addition to positive natural-number counts.

### P122 — `add_elements`

Only the first `k` entries are considered, with valid `1 <= k <= len(arr)`. “At most two digits” means `-99 <= value <= 99`; negatives contribute their signed value, and +/-100 and larger-magnitude values are excluded.

### P129 — `minPath`

Grids are square permutations of `1..N*N` with `N >= 2`, and `k` is a positive number of visited cells; revisits are allowed. Every 2x2 permutation is tested at several lengths, with additional 3x3 grids and paths through length 15.

The minimum path always starts at cell value 1. After an identical prefix ending at the same cell, greedily choosing the smallest-valued available neighbor is lexicographically optimal; subsequent choices cannot overcome an earlier difference. Expected paths therefore follow that greedy construction directly. This also handles repeated cycles and `k=1`.

### P140 — `fix_spaces`

Runs of one or two ASCII spaces become one/two underscores; every run of three or more spaces becomes one hyphen. Other characters, including tabs and newlines, are unchanged. Runs from one through six spaces, empty input, boundaries, and adjacent text are covered.

### P142 — `sum_squares`

Indexes are zero-based. Entries at indexes divisible by 3 are squared (including index 0 and indexes also divisible by 4); remaining entries at indexes divisible by 4 are cubed; all others are unchanged. Negative entries use ordinary signed arithmetic. Exhaustive lists through length four over -2..2 and longer cases are included.

### P148 — `bf`

Planet names are case-sensitive and exactly one of the eight listed names. All 64 valid ordered pairs are tested. Either endpoint order is accepted, endpoints are excluded, and results are always tuples ordered from the Sun outward. Identical, adjacent, and invalid-name pairs return `()`.

### P150 — `x_or_y`

Primality is the conventional integer definition: values below 2 are nonprime, 2 is prime, and proper divisors rule out primality. Inputs from -5 through 500, larger primes/composites, and `2^31-1` are covered. The exact selected `x` or `y` object/value is returned without string conversion; nonnumeric payload examples are included.
