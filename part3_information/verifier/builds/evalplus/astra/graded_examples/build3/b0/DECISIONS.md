# Hidden-grader decisions

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"` for all 20
task IDs. It is self-contained and needs only the Python standard library.
It does not read the source material at grading time. `test_verifier.py` is an
optional regression script, not a runtime dependency.

All semantic decisions come from the supplied task statements and graded
examples. In particular, observed verdicts resolve the ambiguous standalone
`"I"` sentence in P091 and establish that zero is a valid consonant count in
P117. No external problem definitions or implementation packages were used.

## Execution and comparisons

These rules and limits apply to **every task**, with no task-specific time
overrides:

- Each verification starts a fresh `sys.executable` subprocess. The submission
  is compiled and executed only there, in a module called `submission` with a
  real temporary source file. Definitions, helpers, imports, and top-level code
  are allowed. A guarded `if __name__ == "__main__"` block is not invoked.
  Missing or non-callable required functions, load errors, and call errors fail.
- The child has a **10-second wall-clock timeout for the entire submission**,
  including imports and all calls; CPU limits are 8 seconds soft / 9 hard.
  The child address-space limit is 1.5 GiB, file-size limit 16 MiB, open-file
  limit 64, and core dumps are disabled. Common numeric-library thread counts
  are set to one. Normal calls take a fraction of a second on this machine;
  timeout cases stay well below the requested approximately 30-second ceiling.
- Standard input is closed through `/dev/null`; stdout and stderr go to
  `/dev/null`, so printing cannot supply a verdict or fill a capture buffer.
  Results use a separate bounded JSON file. The child process group is killed
  on completion or timeout, including ordinary descendants. These are resource
  and process-containment measures, not an OS security sandbox against code
  deliberately escaping its process group or attacking the host filesystem.
- Source length is limited to 1,048,576 characters. Results are bounded to
  16 MiB in total; individual strings to 1,000,000 characters; containers to
  100,000 elements; and each result to 200,000 nodes and nesting depth 32.
  All expected results are far smaller. Unknown IDs, invalid API argument
  types, malformed results, and infrastructure errors return `"FAIL"`.
  The public function catches exceptions, including `BaseException`.
- Expected values stay in the parent. The child receives only arguments and
  serializes primitive, explicitly tagged results. There is no pickle loading,
  submitted equality method, or submitted execution in the parent.
- Strings compare exactly. Lists and tuples must have the specified container
  kind, length, element order, and recursively matching elements. Iterators,
  sets, dictionaries, strings standing in for lists, and numpy arrays do not
  stand in for the required containers. List/tuple subclasses may qualify.
- Integer results compare by exact numeric value; an exactly equal finite real
  result is accepted. Booleans do not stand in for integers. P003 requires a
  boolean. Standard numeric scalar types, including numpy integer/real scalars
  and numpy booleans, can be serialized when numpy is available.
- Floating results (P021 and P045) use `math.isclose` with relative tolerance
  `1e-9` and absolute tolerance `1e-12`. NaN and infinity fail. This permits
  ordinary evaluation-order roundoff but rejects the supplied rounded answers.
- Each input is independently decoded, and results are serialized immediately.
  Modifying argument lists is allowed; the statements do not prohibit it.
  Function globals persist across calls within a submission, but never across
  separate `verify` calls. No missing imports or annotations are supplied on
  behalf of submissions, and markdown fences or stray `python` tokens are not
  repaired.

## Test selection

There are **20,233 deterministic cases**. Each task combines explicit examples
and counterexamples, boundary cases, exhaustive small domains where useful,
and generated cases using a private `random.Random(20261211 + task_number)`.
The case counts below describe the current suite, including harmless duplicate
boundary cases. Unsupported input types and mathematically undefined inputs
are not used to reject otherwise correct implementations. A pass means all
finite checks passed; a finite black-box suite cannot prove correctness on an
unbounded domain.

### P001 — `separate_paren_groups` — 504 cases

Inputs contain only balanced parentheses and literal ASCII spaces. Empty and
space-only strings are valid and return `[]`. Remove spaces, then end a group
exactly when nesting depth returns to zero. Return a list of strings exactly.
Malformed parentheses and other characters are outside the tested domain.
Tests cover every balanced string through six pairs, randomized internal and
external spacing, adjacent groups, depth 128, and 2,000 short groups. Long runs
of spaces must not create empty groups, as the supplied rejection demonstrates.

### P003 — `below_zero` — 1,211 cases

Inputs are finite lists of signed integers, including empty lists and zeros.
Return a boolean indicating whether **any prefix** has negative sum; a balance
of exactly zero is allowed. Later deposits cannot undo an earlier failure.
Tests exhaust lengths zero through four over `-2..2`, include recovered and
late deficits, constructed nonnegative prefixes, large integers, and a long
operation stream. Only checking the final balance is insufficient.

### P021 — `rescale_to_unit` — 270 cases

Inputs have at least two finite real numbers and distinct minimum and maximum.
Constant lists are excluded: no linear transformation can send their single
value to both 0 and 1. NaN, infinity, and overflow-scale arithmetic are excluded.
Return a list in the original order, with entry `(x-min)/(max-min)`; compare
each entry with the global floating tolerance. Tests include repeated extrema,
negative and mixed values, unsorted sequences, thirds and sevenths, fractional
endpoints, several scales, and a 2,000-element list. Do not round the answers.

### P044 — `change_base` — 1,333 cases

Use nonnegative integer `x` and integer base in `2..9`. Zero returns the string
`"0"`; other results use digits `0..base-1`, without padding or a prefix.
Negative numbers, unary base, bases zero/negative, and base ten are excluded.
All numbers `0..127` are tested in every base, together with power boundaries
and integers up to 256 bits. Results compare as exact strings.

### P045 — `triangle_area` — 440 cases

Use finite nonnegative integer or floating side and height, including zero
for degenerate triangles, with finite products. Negative dimensions and
nonfinite values are excluded. The result is `a*h/2`, compared numerically
with the global floating tolerance. Test integer grids, odd products,
nonintegral dimensions, swapped dimensions, and different magnitudes.
`triangle_area(10.5, 3.5)` must preserve `18.375`, not round it to two places.

### P049 — `modp` — 2,848 cases

Use integer `n >= 0` and integer modulus `p >= 1`, including composite and
even moduli. The oracle is `pow(2, n, p)`; comparison is exact numeric equality.
In particular, `(n,p)=(0,1)` returns zero, and modulus two is valid. Negative
exponents and nonpositive moduli are excluded. Exhaustive `n=0..64`, `p=1..40`,
power-of-two moduli, large moduli, and exponents up to 100,000 test arithmetic
and boundaries. There is no requirement to use logarithmic exponentiation:
a straightforward linear modular loop passes within the shared time limit.

### P051 — `remove_vowels` — 250 cases

Remove exactly the ten ASCII characters `aeiouAEIOU`; preserve everything
else and its order. Both cases of `y` remain. Strings may be empty and may
include punctuation, digits, whitespace, NUL, and non-ASCII characters.
Accented letters and Unicode lookalikes remain, consistent with the explicit
ASCII-vowel behavior of the passing example. Exact string checks cover each
ASCII letter, mixed cases, repeated vowels, whitespace, and long strings.

### P068 — `pluck` — 1,094 cases

Use lists of nonnegative integers, with lengths up to 10,000. The explicitly
documented empty-list example takes precedence over the nominal length lower
bound. Return `[minimum_even_value, earliest_index]`, or `[]` if none exists.
Zero is even; there is no small upper bound on node values. Compare lists and
integer entries exactly. Tests exhaust short arrays, exercise ties and values
above 1,000 and machine integer range, and include several length-10,000 lists.

### P079 — `decimal_to_binary` — 1,532 cases

Use nonnegative integers, including zero. Negative or fractional values are
excluded because the specified binary interior contains only `0` and `1`.
Return the minimal binary representation surrounded by exactly `db` on each
side; zero is `"db0db"`. Test every number through 1,024, many power boundaries,
and random integers through 256 bits. Compare exact strings; fixed-width
padding and reversed digits fail.

### P087 — `get_row` — 334 cases

Use nested lists of integers and an integer target. Outer lists and individual
rows may be empty, and row lengths may differ. Return a **list of tuples** of
zero-based original coordinates, with increasing row and decreasing column
within each row. All occurrences are required. Exact checks include exhaustive
small binary rows, asymmetric layouts, repeated matches, absent targets,
negative targets, empty rows, and larger ragged rows. Neither reflecting column
indices nor globally sorting by column is correct.

### P091 — `is_bored` — 417 cases

Follow the demonstrated reference semantics: split on each `.`, `?`, or `!`,
strip each resulting fragment, and count fragments starting with literal
`"I "`. Therefore `"I"`, `"I."`, `"I "`, and `"I\tgo"` count as zero, while
`"I go"` and `" I  go "` count as one. Uppercase is required; `I'm`, `Ice`,
embedded occurrences, and lowercase `i` do not count. This deliberately
resolves the natural-language ambiguity using the rejection for `"I"` and
the passing implementation. Inputs include empty strings, repeated delimiters,
leading/trailing whitespace, and combinations of sentence fragments. Return
an exact numeric count; no other punctuation or newline is a sentence delimiter.

### P097 — `multiply` — 2,768 cases

Inputs are arbitrary signed integers, including zero. Units digits refer to
the magnitudes: `(abs(a)%10)*(abs(b)%10)`. Compare the product exactly. Tests
exhaust both inputs in `-25..25`, then cover large integers, sign combinations,
zeros, and randomized values. Python's nonnegative remainder of a negative
operand must not be confused with that operand's units digit.

### P108 — `count_nums` — 1,452 cases

Use lists of signed integers, including empty lists and duplicates. For a
negative number, subtract its leading magnitude digit and add all remaining
digits; for a nonnegative number, add all digits. Count entries whose result
is **strictly greater than zero**. Zero itself does not count. Exact checks
include every singleton from -1,100 through 100, signed sums below/at/above
zero, internal zeros, large integers, repeated values, and mixed lists.
Negating the entire digit sum or merely counting positive numbers is wrong.

### P117 — `select_words` — 1,654 cases

Inputs contain ASCII letters and literal spaces, with integer `n >= 0`.
Zero is included because the supplied counterexample distinguishes empty
split tokens from real zero-consonant words. A word is a nonempty token;
repeated, leading, and trailing spaces do not create words. Vowels are
`aeiou`, case-insensitively; `y` is a consonant. Preserve spelling, duplicates,
and order in the returned list. Tests exhaust short letter/space combinations,
include uppercase words and vowel-only words, and use random and long text.
Punctuation, other whitespace, negative `n`, and non-ASCII letters are excluded.
The truncated example's display is not interpreted as authorizing list input:
the statement and all shown implementations take a string.

### P122 — `add_elements` — 452 cases

Respect `1 <= len(arr) <= 100` and `1 <= k <= len(arr)` with signed integers.
An entry has at most two decimal digits exactly when `abs(entry) < 100`;
the minus sign is not a digit. Sum qualifying entries among the first `k`
positions, not the first `k` qualifying entries. Compare exact numeric sums.
Tests cover every singleton from -110 through 110, both sign thresholds,
all prefix lengths of a boundary array, length-100 arrays, and random prefixes.

### P129 — `minPath` — 476 cases

Use square `N >= 2` grids that are permutations of `1..N*N`, with positive
integer `k`. Repeated visits are allowed and the returned list has exactly
`k` entries. Only edge-sharing neighbors count. The lexicographically minimal
path starts at 1, moves to the smallest neighbor of 1, returns to 1, and
continues alternating. This is optimal because every prefix can be extended,
and the smallest next value can always be chosen; from that neighbor the
smallest next value is 1. Compare the complete integer list exactly.

Tests use every 2-by-2 permutation for lengths 1 through 8, put 1 in every
3-by-3 position with each neighbor favored in turn, keep 2 diagonal to 1 in
a targeted case, and randomize grids through 10-by-10. Additional cases have
101 visits and a 20-by-20 grid. No invalid permutations, rectangular grids,
one-cell grids, or zero lengths are imposed. Independent exhaustive path
enumeration checks the shortcut in the regression script.

### P140 — `fix_spaces` — 1,687 cases

Each **maximal run of literal ASCII spaces** is transformed independently:
length one becomes `_`, length two becomes `__`, and length three or more
becomes one `-`. All other characters, including underscores, hyphens, tabs,
newlines, and Unicode, remain unchanged. Leading/trailing runs and empty
strings are valid. Exact string tests enumerate short strings, run lengths
through 24, mixed runs, and a 10,000-space run. Replacing disjoint triples
does not correctly handle longer runs.

### P142 — `sum_squares` — 414 cases

Use lists of signed integers, including empty lists. Indices are zero-based.
Square at multiples of 3 (including zero); otherwise cube at multiples of 4;
otherwise use the original value. The square rule wins at common multiples
such as 12 and 24. Return the exact integer sum. Tests isolate every index
through 60, include negative cubes, all short arrays over a small alphabet,
large integers, random lists, and a 2,000-element list. In-place transformations
are accepted; only the returned sum is specified.

### P148 — `bf` — 316 cases

Accept string names; the eight valid spellings are case-sensitive and ordered
exactly as listed in the statement. Return a **tuple** of planets strictly
between the two endpoints, nearest the Sun first, regardless of argument
order. Equal or adjacent endpoints return `()`. Either invalid name also
returns `()`, without trimming or case normalization. The singleton example
`("Venus")` is read as the intended one-element tuple `("Venus",)`, consistent
with the explicit return type and passing implementation. Test all 64 valid
ordered pairs and many invalid names in both positions.

### P150 — `x_or_y` — 781 cases

Use integer `n` and integer payloads `x` and `y`. All `n < 2`, including zero
and negatives, are nonprime and select `y`, as the supplied negative test
establishes. For other values use mathematical primality and return the
selected payload unchanged, compared by exact numeric value. Test every
`n` from -30 through 500, prime squares and adjacent values, odd composites,
Carmichael numbers, primes near one million, random values, zero/negative
payloads, and equal payloads. Noninteger `n` and unspecified payload types
are not tested. A separate sieve validates every generated primality answer.

## Validation

The regression command is:

```sh
python3 test_verifier.py --slow --examples /path/to/spec_k3_0/examples
```

Validation includes all 60 supplied verdicts and their fully shown literal
counterexamples, 20 independently written correct implementations, 20 further
incorrect implementations, exhaustive small-grid path enumeration, base
conversion round trips, and an independent prime sieve. Runner checks cover
syntax/load/call errors, missing functions, `SystemExit`, `KeyboardInterrupt`,
early successful process exit, misleading printing, output type errors,
nonfinite results, excessive allocation, oversized results, invalid API
arguments, and timeouts during both loading and calls. Slow tests also include
an endless output flood and a sleeping function.

Local execution uses Python **3.10.12**; the implementation uses APIs and syntax
compatible with the required Python 3.12. Numpy is absent locally, so the two
numpy-specific scalar checks are skipped when unavailable; no package was
installed. The regression script runs them automatically when numpy is present.

Observed result: **60/60 supplied verdicts matched, 20/20 additional correct
programs passed, and 20/20 additional incorrect programs failed**. All independent
oracle checks and executed runner checks passed. The complete run, including
three deliberate timeout cases, took 39.12 seconds; each individual verification
remained below 15 seconds. The only skipped checks were the two numpy checks.
