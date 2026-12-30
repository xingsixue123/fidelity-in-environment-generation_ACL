# Grader decisions

The only problem sources were the supplied `README.md` and the twenty files in
`spec_0/tasks/`. The grader follows their statements and examples. No external
solutions, packages, or test data were obtained. `verifier.py` is self-contained;
`test_verifier.py` is an optional local regression suite.

## Execution and comparisons

- `verify(task_id, code)` returns only `"PASS"` or `"FAIL"`. Invalid API arguments,
  an unknown task, missing/noncallable functions, invalid syntax, exceptions,
  unsuccessful process exits, malformed results, and timeouts return `"FAIL"`.
  Source text is limited to 2,000,000 characters.
- Each call starts a fresh `sys.executable` subprocess with `-I -B`, an isolated
  temporary working directory, and a fresh module named `__main__`. Helpers,
  imports, decorators, classes, and ordinary extra program code are supported.
  The submitted program is never executed in the grader process.
- The complete suite for a task has a **10-second wall timeout** and an
  **8-second CPU limit**. The subprocess has a 1,536 MiB virtual-address-space
  limit, an 8 MiB per-file limit, 64 open descriptors, and disabled core dumps.
  Numerical-library thread counts are limited to one. A timed-out worker is
  killed; its process group is also killed on ordinary exit to remove lingering
  descendants. The same limits apply to every task. These are aggregate limits
  for loading the submission and executing every case, not per-case limits.
- Standard output and error go directly to `/dev/null`; printing never affects
  the result and cannot fill an output pipe. Results travel through a separate
  inherited file descriptor. The parent reads at most 8 MiB and compares plain
  JSON data against answers computed in the parent. No pickle or submitted
  equality method is used. Output values have explicit type tags; strings over
  1,000,000 characters, sequences/mappings over 100,000 entries, and nesting
  deeper than 30 levels are rejected. Correct results for these suites are well
  below all those limits.
- Lists and tuples are distinguished, including nested coordinates. Order,
  multiplicity, strings, and booleans are checked exactly. Numeric values are
  compared by value, so an exactly equal real value can represent an integer
  answer; booleans cannot substitute for numbers. Standard numeric scalar types
  are normalized, including numpy real/integer scalars and numpy booleans.
  Arrays, generators, and sets do not substitute for specified lists or tuples.
  NaN, infinity, complex values, and arbitrary custom objects are rejected.
- Only P021 and P045 have floating-point tolerance, detailed below. Other
  numerical comparisons are exact, including large integers. P150 recursively
  compares the selected value, including booleans, strings, lists, and mappings.
- A function may mutate its arguments. Each test's arguments are independently
  decoded from JSON, and only the returned result is checked. The same function
  is called repeatedly within a submission process; calls must continue to
  satisfy the contract without depending on test order.
- Tests combine all supplied examples, targeted boundaries, exhaustive small
  domains, and pseudorandom cases using a private `random.Random` seeded with
  `20261210 + task_number`. There are **9,804 calls across the twenty suites**.
  Test generation is deterministic and does not consume the submission's random
  stream. Correctness is necessarily assessed with finite tests, not proven for
  every possible input.
- This is process/resource containment for model-written programs, not a
  security sandbox against deliberately hostile native code. It does not impose
  filesystem or network isolation, and assumes the stated no-network grading
  environment. Strong hostile-code isolation requires an external sandbox.

## Per-task domains and expected behavior

### P001 — `separate_paren_groups` (472 cases)

Valid inputs contain balanced parentheses and literal ASCII spaces. Empty and
space-only strings have no groups. Remove spaces, then split whenever nesting
depth returns to zero; preserve every parenthesis and the original group order.
Return a list of strings. Unbalanced strings, other characters, and non-space
whitespace are not tested because their interpretation is unspecified.

Coverage includes every balanced parenthesis word with up to six pairs, both
compact and spaced; mixed nested/separate groups; and depth 1,500 followed by
1,500 separate groups. There is no stated nesting bound.

### P003 — `below_zero` (512 cases)

Inputs are lists of signed integers, including empty lists, zero operations,
and large integers. Starting at zero, return a boolean indicating whether any
prefix sum is **strictly** negative. A negative operation alone is insufficient;
later recovery does not undo an earlier negative balance. Empty lists return
`False`. Exhaustive short sequences cover equality at zero and intermediate
deficits, with longer and large-integer cases as well.

### P021 — `rescale_to_unit` (259 cases)

Use lists of at least two finite real numbers with **distinct minimum and
maximum**. Integers are valid numerical values too. Constant lists are excluded:
no linear transform can map their identical minimum and maximum to both 0 and 1,
and the statement supplies no convention for this case. Nonfinite numbers and
overflowing ranges are also excluded.

Return a list in the original order with entries `(x - min)/(max - min)`.
Comparison uses `math.isclose(rel_tol=1e-9, abs_tol=1e-10)` per entry. Cases cover
duplicates, unsorted and decreasing inputs, negatives, mixed signs, very small
and large scales, and a large common offset. Rounded four-decimal answers fail.

### P044 — `change_base` (760 cases)

Use nonnegative integers `x` and integer bases 2 through 9. Bases 0 and 1 have no
ordinary positional representation, and negative numbers have no specified sign
format here, so those inputs are excluded. Zero is represented by `"0"`.
Return the canonical digit string without a prefix, padding, or leading zeros.
Coverage includes every `x` from 0 to 64 for every base, powers and their immediate
neighbors, and integers larger than machine precision.

### P045 — `triangle_area` (200 cases)

Use nonnegative finite real side lengths and heights, including zero as the
degenerate-triangle case. Negative lengths and arithmetic overflow/underflow are
not tested. The numeric answer is `a*h/2`; integer and float answers are allowed.
Comparison uses relative tolerance `1e-9` and **zero absolute tolerance**, so tiny
nonzero areas cannot be replaced by zero. Cases include odd products, fractions,
zero dimensions, and areas from approximately `1e-200` to `5e199`.

### P049 — `modp` (638 cases)

Use integer `n >= 0` and integer modulus `p >= 1`, including composite and even
moduli. Return the exact value of `2**n % p`; in particular `modp(0, 1) == 0`.
Zero/negative moduli and negative exponents are excluded because the problem
does not define their conventions. Exhaustive small pairs and larger values
test modular arithmetic and shortcuts that incorrectly assume primality.
Exponents reach 100,000: a straightforward modular loop remains fast enough,
and modular exponentiation is also accepted.

### P051 — `remove_vowels` (232 cases)

Remove English vowels `a e i o u` in either case; `y` is preserved. Return the
remaining string with exact case, order, whitespace, punctuation, and other
non-vowel characters intact. Tests include empty strings, individual ASCII
letters, mixed case, control characters, and nonletter Unicode characters.
Accented-letter vowel conventions are not tested.

### P068 — `pluck` (511 cases)

Inputs are lists of nonnegative integers of length 0 through 10,000. The explicit
empty-array rule and example take precedence over the contradictory lower bound
of 1 in the constraints. Choose the smallest even value (zero is even), breaking
ties by the earliest original index. Return `[value, index]`, or `[]` when no
even value exists. Cases cover exhaustive small arrays, ties, zero, large values,
all-odd arrays, and an even value at index 9,999.

### P079 — `decimal_to_binary` (384 cases)

Use nonnegative integers. The required body consists solely of binary digits,
so negative and noninteger inputs are excluded. Return `"db" + binary_digits +
"db"`, with no `0b` prefix or leading zeros; zero is `"db0db"`. Cases include all
integers below 260 and powers of two and their neighbors through 256 bits.

### P087 — `get_row` (470 cases)

Inputs are nested lists of integers and an integer target. Empty outer lists,
empty rows, negative values, and ragged shapes are valid. Return a **list of
tuples**, each `(row, column)`, using zero-based indices. Rows increase; matching
columns within a row decrease. All matches, including duplicates, are required.
Small row combinations are exhaustive, with additional random ragged arrays.

### P091 — `is_bored` (363 cases)

Split sentences on each `.`, `?`, or `!`. Ignore leading/trailing whitespace
within a sentence, and count it if its first whitespace-delimited word is the
case-sensitive standalone `I`. A sentence consisting solely of `I` counts, as
does a final sentence without punctuation. Empty fragments do not count.
`It`, `Ice`, `II`, lowercase `i`, and a later occurrence of `I` do not count.

Tests use alphabetic words and whitespace (including tabs/newlines) plus the
three specified sentence delimiters. Leading quotation marks, commas attached
to words, apostrophes, abbreviations, and other ambiguous tokenization conventions
are not tested. Coverage combines sentence starters with every delimiter, with
repeated delimiters and varied whitespace. Return an exact numeric count.

### P097 — `multiply` (1,086 cases)

Both inputs are arbitrary signed integers. The unit digit means the last digit
of the **magnitude**, as the negative example requires: compute
`(abs(a) % 10) * (abs(b) % 10)`. Return the exact numeric product. Exhaustive pairs
from -15 through 15 cover both signs and zero; large integers expose float-based
digit extraction and precision loss.

### P108 — `count_nums` (848 cases)

Inputs are lists of signed integers, including empty lists, zero, and duplicates.
For a negative number, negate only its most significant decimal digit, leaving
the remaining digits positive. Count entries whose resulting sum is strictly
positive; each occurrence counts separately. For example, `-11` contributes zero
and is not counted, while `-12` is counted. All singleton inputs from -350 through
350, carefully chosen larger negatives, large integers, and mixed lists are used.

### P117 — `select_words` (316 cases)

Use strings of ASCII English letters and literal spaces. Words are nonempty
runs separated by one or more spaces. Count consonants case-insensitively, taking
`a e i o u` as vowels and `y` as a consonant. Preserve each selected word's spelling,
order, and repetitions. Empty and space-only inputs return `[]`.

Interpret natural `n` as a nonnegative integer: zero consonants is meaningful
and selects all-vowel words. Values greater than every word's length are also
tested. Non-English alphabet classification and punctuation are excluded because
the statement supplies no language-specific rules. Return a list of strings.

### P122 — `add_elements` (408 cases)

Respect `1 <= len(arr) <= 100` and `1 <= k <= len(arr)`. Values are signed
integers. Decimal digits are counted on the magnitude: a minus sign is **not a
digit**, so qualifying values satisfy `-99 <= x <= 99`, including zero. Return
their exact sum among indices `0` through `k-1` only. The statement does not
restrict values to nonnegative integers. Boundary cases around ±9, ±10, ±99,
and ±100, every prefix of selected lists, and random lists distinguish counting
digits from counting characters in `str(x)`.

### P129 — `minPath` (369 cases)

Only square grids of side `N >= 2` containing every integer 1 through `N*N`
exactly once, and positive integer `k`, are valid. Adjacency is orthogonal;
revisits are explicitly allowed; `k` counts visited cells. Return an ordered
list of exactly `k` integers.

The minimum path starts at 1. At each step, the smallest neighboring value is
lexicographically optimal because every prefix can be extended indefinitely by
backtracking. Consequently the path alternates between 1 and its smallest
neighbor. The oracle independently walks to the smallest neighbor at each step.
Coverage includes all 2×2 permutations and several lengths, all placements of 1
and 2 in a 3×3 grid, random grids through 10×10, and `k=1000`. The oracle was also
checked against enumeration of all walks on small grids.

### P140 — `fix_spaces` (591 cases)

Transform each maximal run of **literal ASCII spaces**: length 1 becomes `_`,
length 2 becomes `__`, and length at least 3 becomes a single `-`. Keep all other
characters exactly, including tabs, newlines, underscores, existing hyphens, and
Unicode characters. Leading/trailing spaces use the same rule; the empty string
stays empty. Exhaustive short strings, independently varied run lengths, mixed
runs, and a 10,000-space run test grouping and boundary behavior.

### P142 — `sum_squares` (287 cases)

Inputs are lists of signed integers, including empty lists. Indices are
zero-based: square indices divisible by 3 (including zero); otherwise cube
indices divisible by 4; otherwise use the original value. Divisibility by 3 has
priority at common multiples such as 12 and 24. Return the exact sum, with empty
lists giving zero. Isolated nonzero entries at every index through 48 test the
indexing and precedence independently; negative and large values test arithmetic.

### P148 — `bf` (302 cases)

Both inputs are strings. Recognized names are exactly the eight title-case names
listed in the statement. Invalid names, case variants, and surrounding whitespace
produce an empty tuple. For valid names, return planets strictly between their
orbits, always in increasing distance from the Sun, independent of argument
order. Equal or adjacent planets produce `()`.

The result is a **tuple**, including singleton tuples such as `('Venus',)`; the
example's missing comma does not override the explicit tuple requirement. Test
all 64 valid ordered pairs and invalid names in both positions.

### P150 — `x_or_y` (796 cases)

Use integer `n`, including negatives, zero, and one, which are not prime. Return
the value `x` exactly when `n` is prime; otherwise return `y`. No restriction on
the choice values is stated, so tests include integers, floats, booleans, strings,
`None`, lists, and string-keyed mappings. Equality of values, not object identity,
is required. Neither choice should be coerced to a boolean or string.

All `n` from -20 through 600, larger primes, prime squares, odd composites,
Carmichael numbers, and random integers are included. Largest tested `n` is
1,022,117. Primality uses exact trial division through the inclusive integer
square root, with no probabilistic assumptions.

## Validation performed

Run `python3 -m unittest -v test_verifier` to repeat the local checks. They cover:

- Independent correct implementations of every task, plus alternative correct
  modular exponentiation and in-place rescaling implementations.
- 62 targeted, syntactically valid wrong implementations and a constant-return
  implementation for every task. All were rejected.
- Syntax/import/call failures, missing functions, `SystemExit`, early process
  exits, printed fake verdicts, nonfinite/wrong-type/oversized results, deceptive
  custom equality, and allocation beyond the memory limit.
- Infinite top-level loops, sleeping function calls, and endless printing with
  a shortened 0.4-second timeout, followed by a successful grading call.
- A separate sleeping submission with the full default timeout returned `FAIL`
  after 10.00 seconds; a subsequent correct submission returned `PASS`.
- Valid imports, dataclasses, a `__main__` guard, ordinary printing, native stderr
  writes, and mutation of input lists.
- Input-domain invariants and an independent exhaustive path-enumeration check
  for P129's oracle.

Local validation uses the available Python 3.10.12 interpreter. Python 3.12 and
numpy are not installed locally; the implementation uses Python 3.12-compatible
standard-library APIs and does not depend on numpy. No packages were installed.
All nine regression test methods passed (approximately 3.4 seconds total).
