# Grading decisions

## Harness

- `verify` accepts only the 20 listed task ids and nonempty source strings. Invalid ids, missing or
  non-callable functions, syntax errors, exceptions, wrong results, and timeouts all return `FAIL`.
- Every submission runs in a fresh `sys.executable -I` subprocess. Submission code is never executed
  by the grader process. Each call has a 24-second wall-clock timeout; workers also have 20 CPU
  seconds, a 768 MiB address-space limit, and a 1 MiB output-file limit. A timed-out POSIX process
  group is killed. Source is capped at 200,000 UTF-8 bytes.
- Tests combine statement examples, hand-written boundaries, and deterministic seeded cases. Inputs
  are deep-copied for reference and submission calls. Unless noted below, results must have the
  expected value and concrete type (`list`, `tuple`, `str`, `bool`, or `int`). This excludes booleans
  masquerading as integers and strings masquerading as one-element tuples.
- Floating-point results use `math.isclose` with relative tolerance `1e-9` and absolute tolerance
  `1e-12`. The random seeds are derived only from the task id, so grading is reproducible.

## Tasks

### P001

Inputs contain zero or more balanced, non-nested parenthesis groups. Literal spaces are ignored;
parentheses and their order are preserved. Empty and all-space strings return `[]`. Tests include
deep nesting, adjacent groups, internal siblings, and spaces at arbitrary positions.

### P003

The balance starts at zero and is checked after every operation, not merely at the end. Empty lists
and balances that reach exactly zero are not below zero. Arbitrarily large Python integers and
negative intermediate balances are covered.

### P021

Inputs are finite numeric lists of at least two elements with distinct minimum and maximum. Constant
lists are excluded because the requested 0-to-1 affine rescaling is undefined when the range is zero.
The returned value must be a list of the same length. Tests include integers, negative values,
unsorted values, very small ranges, and large finite values.

### P044

The domain is nonnegative `x` and integer bases 2 through 9. Zero is represented as `"0"`; no prefix,
padding, or sign is included. Negative inputs and invalid bases are outside the statement's domain.

### P045

The area is `a * h / 2`. Tests use nonnegative integer and floating-point side/height values,
including zero and fractional values, with floating-point tolerance.

### P049

The domain is `n >= 0` and `p >= 1`; the exact result is `pow(2, n, p)`. Thus `n = 0` and `p = 1`
follow normal modular arithmetic. Large exponents are included so implementations must handle the
exponent without constructing an excessively large intermediate power.

### P051

Exactly ASCII `a`, `e`, `i`, `o`, and `u`, in either case, are removed. Every other character,
including whitespace, punctuation, digits, and non-ASCII letters, is preserved in its original order.

### P068

Inputs are lists of nonnegative integers. Despite the length constraint in the statement, the explicit
empty-list example is honored. The smallest even value wins and ties use the lowest index; `[]` is
returned when no even value exists. Zero is even.

### P079

The domain is nonnegative integers. The result is `db` followed by the ordinary binary digits and a
final `db`, with no leading zeroes except that zero maps to `db0db`.

### P087

Inputs are possibly ragged nested lists of integers, including empty rows and an empty outer list.
Every equal cell is returned. Rows ascend and columns within each row descend; duplicate values in a
row therefore produce multiple coordinates.

### P091

Sentences end at `.`, `?`, or `!`. Leading/trailing whitespace around a sentence is ignored. A boredom
requires its first whitespace-delimited word to be exactly uppercase `I`; `i`, `Ice`, and an `I` later
in a sentence do not count. A sentence consisting only of `I` counts.

### P097

Unit digits are computed from absolute values, so negative inputs follow the provided `14, -15`
example. Zero and arbitrarily large positive and negative integers are included.

### P108

For a negative integer, only its leading digit is negated; the minus sign is not a separate digit and
remaining digits stay positive. Zero has digit sum zero. The result counts sums strictly greater than
zero, not nonzero sums.

### P117

Words contain ASCII letters and are separated by spaces; repeated spaces produce no empty words.
ASCII vowels in either case are excluded from the consonant count, and all other letters count.
Original word spelling and order are preserved. Since `n` is natural and exactly zero consonants is
well-defined, tests also cover `n = 0` and the empty string.

### P122

Only the first `k` entries participate. “At most two digits” means `-99 <= value <= 99`; a minus sign
is not a digit. Thus negative one- and two-digit values are included. Values with three or more digits
are excluded, and zero is included.

### P129

Tests use valid square permutation grids with sizes 2 through 4 and positive path lengths through 8.
Moves are edge-adjacent only, starts are unrestricted, and cells may be revisited. A dynamic-programming
reference compares the complete value sequence lexicographically; `k = 1` is just the minimum cell.
Returned paths are lists of exactly `k` values, not coordinates.

### P140

Runs of one or two literal spaces become the same number of underscores. Every longer run becomes one
hyphen. Empty strings, boundary runs, mixed run lengths, and preservation of tabs/newlines are tested.

### P142

Indices are zero-based. Multiples of 3 take precedence, including index 0 and indices divisible by 12.
Other multiples of 4 are cubed, and all other entries are unchanged. Negative entries, empty lists,
and indices beyond 12 are covered.

### P148

Planet names are case-sensitive and must be one of the eight listed names. Endpoints are excluded,
argument order does not matter, and equal or adjacent planets produce `()`. Invalid names produce `()`.
Following the prose rather than the malformed singleton example, `bf("Earth", "Mercury")` must be
`("Venus",)`, a tuple.

### P150

Primes are integers greater than 1 with no nontrivial divisors. Zero, one, negative integers, even
numbers, squares, and larger primes/composites are covered. The selected `x` or `y` value is returned
unchanged; tests include both numeric and string branch values.
