# Grader decisions

The only problem sources used were `README.md` and the twenty task files in the
supplied `spec_0` directory. No external solutions, network access, downloads,
or installed packages were used to construct this grader.

## Interface and shared execution policy

- `verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"`. It has no
  data-file dependencies and uses only the standard library.
- Unknown task IDs, non-string arguments, invalid UTF-8 source, source larger
  than 1 MiB, syntax errors, missing/noncallable functions, exceptions, abnormal
  exits, malformed results, excessive resource use, and wrong answers fail.
- The entire submitted program is compiled and executed only in a fresh
  `sys.executable -I` subprocess. The program gets a real `__main__` module;
  imports, annotations, helpers, classes, and extra top-level code are allowed.
  No candidate source is executed or evaluated in the grader process.
- **Every task has the same limits:** 10 seconds wall time for the whole
  subprocess, 8 seconds CPU time (9-second hard limit), 1 GiB address space,
  16 MiB per output/file, 64 open descriptors, and no core dumps. These are
  whole-suite budgets, not budgets for individual function calls. Single-thread
  settings avoid unnecessary numerical-library worker threads. The process
  group is killed on timeout and after completion to clean up descendants that
  stay in that group. Cleanup waits are bounded by two seconds each.
- Standard output/error go to `/dev/null`, so printing does not affect grading
  or accumulate in grader memory. Results travel over a separate inherited file
  descriptor, are size-limited, and are parsed as JSON, never pickle or code.
  Successful process exit or printing `PASS` alone cannot pass.
- A submission receives only source, the function name, and input cases.
  Expected answers and comparisons remain in the parent. Returned containers
  are serialized immediately after each call, so reusing a return buffer is
  allowed. Input mutation is allowed; JSON supplies independent input objects
  to successive calls. Calls share the submission's interpreter, so ordinary
  module globals and caching work.
- Runtime temporary directories and result files are removed. Interpreter
  isolation and resource limits contain ordinary crashes, hangs, output floods,
  and slow programs; this is **not an OS security sandbox** against deliberately
  hostile filesystem, process, or network access. No claim of that stronger
  isolation is made.
- Expected answers use direct mathematical/string definitions. Exhaustive small
  domains, explicit edge cases, and seeded pseudorandom cases provide 29,921
  cases total. A fixed, task-specific seed makes results reproducible; cases
  are shuffled deterministically. The cases do not depend on submitted source.
  A finite suite cannot establish correctness on every possible input.

## Shared output comparison

- Required lists, tuples, nested containers, strings, order, and multiplicities
  must match. Lists and tuples are deliberately distinguished. Generators, sets,
  numpy arrays, and stringified containers are not substitutes for required
  lists/tuples. Container and string subclasses are accepted.
- Booleans must be booleans and are not accepted as numeric answers. Other
  numeric results may use a real scalar type if their values match: for example,
  `16.0` is accepted for an exact numeric answer of `16`. The runner normalizes
  `numbers.Integral`/`numbers.Real` scalars, including compatible numpy scalars.
- P021 and P045 use `math.isclose(rel_tol=1e-9, abs_tol=1e-12)`, elementwise for
  P021. All other numeric answers use exact equality, including arbitrarily
  large integer answers. NaN and infinities fail.
- Argument types follow the domains below. Booleans are not used as integer
  inputs. No task is required to handle malformed data outside its domain.

## Per-task decisions

### P001 — `separate_paren_groups` (551 cases)

Inputs contain only `(`, `)`, and literal ASCII spaces; removing spaces leaves
a balanced parenthesis sequence. Empty and spaces-only strings represent zero
groups. Each maximal balanced component becomes one string with all spaces
removed, in original order. Malformed/unbalanced parentheses and other
whitespace are not tested. Comparison is an exact list of strings.

Coverage includes every balanced sequence through six pairs, spaced variants,
random nested/multiple groups, nesting depth 200, and 1,000 separate groups.

### P003 — `below_zero` (1,253 cases)

Inputs are lists of signed integers, including empty lists and zero operations.
The initial balance is zero. Return `True` iff some prefix sum is **strictly**
negative; reaching zero is permitted. A later recovery cannot undo an earlier
negative balance. Comparison requires a boolean.

Coverage exhausts lists through length six over `{-3, 0, 2}`, then checks large
integers, recovery, late failures, exact cancellation, and random histories.

### P021 — `rescale_to_unit` (192 cases)

Inputs are lists of at least two finite real numbers, with distinct minimum and
maximum. Equal-valued lists are excluded: no linear transform can map the same
value to both 0 and 1, and the statement specifies no fallback. NaN, infinities,
and inputs whose floating-point range overflows are excluded. The expected
output is `[(x - min(numbers)) / (max(numbers) - min(numbers)) ...]`, preserving
order and duplicates. A list is required, with the shared float tolerance.

Coverage includes descending/unsorted lists, all-negative inputs, repeated
extrema, fractional ranges, tiny/large magnitudes, closely spaced values, and
1,001 elements. Numerically stable equivalent formulas are accepted.

### P044 — `change_base` (1,856 cases)

Inputs are nonnegative integers `x` and integer bases 2 through 9. Bases 0/1 are
not positional numeral systems; negative-number formatting is unspecified and
is not imposed. Zero must be `"0"`. Positive results use ordinary digits with
no prefix, sign, or leading zeros. Comparison is an exact string.

Every base is checked on 0 through 160, powers and adjacent numbers, random
large integers, and a 512-bit value. Integer arithmetic is needed to avoid
precision loss.

### P045 — `triangle_area` (264 cases)

Inputs are finite, nonnegative real lengths, including zero as a degenerate
case. Negative lengths and products that overflow are excluded. The answer is
`a * h / 2`, compared with the shared float tolerance. No rounding or integer
truncation is requested.

Coverage includes integer and fractional lengths, odd products, zero lengths,
small/large scales, symmetry, and random lengths.

### P049 — `modp` (2,709 cases)

Inputs are integers `n >= 0`, `p >= 1`. The expected result is `pow(2, n, p)`.
In particular, modulus 1 returns zero even for exponent zero. Negative
exponents and nonpositive moduli are outside the tested domain. Comparison is
exact numeric equality.

Coverage exhausts `0 <= n <= 64`, `1 <= p <= 40`, and adds prime/composite/even
moduli, moduli larger than the power, large integer moduli, random pairs, and
an exponent of 100,000. The budget accommodates simple iterative modular
multiplication; logarithmic exponentiation is not required.

### P051 — `remove_vowels` (1,478 cases)

The vowel set is the ten ASCII characters `aeiouAEIOU`; `y` is retained.
All other characters, including whitespace, punctuation, digits, accents,
Unicode symbols, and NUL characters, remain unchanged. This avoids inventing a
language-dependent classification for accented vowels. Comparison is an exact
string, including case and whitespace.

Coverage includes all short strings over a mixed-case vowel/consonant alphabet,
all-vowel inputs, nonletters, Unicode preservation, random text, and 10,000
repeated vowels.

### P068 — `pluck` (1,522 cases)

Inputs contain nonnegative integers and have length 0 through 10,000. Empty
input is explicitly allowed by the prose and examples, despite the stated
lower-bound constraint of 1. Return `[smallest_even_value, first_index]`, or
`[]` if no even value exists. Zero is even. Comparison requires an exact list.

Coverage exhausts short lists over 0 through 3, then checks ties, large
integers, random lists, and several length-10,000 inputs.

### P079 — `decimal_to_binary` (1,381 cases)

Inputs are nonnegative integers. Negative formatting is unspecified and would
conflict with the requirement for binary digits, so negatives are excluded.
The canonical representation is `"db" + binary_digits + "db"`, without `0b`
or leading zeros. Zero is `"db0db"`. Comparison is an exact string.

Coverage includes 0 through 512, powers of two and adjacent values through
256 bits, and random values up to 512 bits.

### P087 — `get_row` (1,716 cases)

Inputs are lists of integer rows and an integer target. Outer/inner empty
lists and unequal row lengths are permitted. Return a **list of tuples**
`(row, column)`, with rows ascending and columns descending within a row.
Every occurrence is included, using zero-based indexes. Comparison is exact.

Coverage includes exhaustive small ragged grids, absent/negative/zero targets,
multiple matches within a row, wide repeated rows, and random ragged grids.

### P091 — `is_bored` (407 cases)

Split sentences at every `.`, `?`, or `!`, including repeated delimiters. Ignore
leading whitespace and count a sentence iff its first whitespace-delimited
word is exactly uppercase `I`. An isolated `I` is a qualifying sentence;
`Ice`, `It`, lowercase `i`, and `I` later in a sentence do not qualify. The
unterminated final sentence is included. Empty fragments contribute zero.
Comparison is exact numeric equality.

Cases use words, whitespace, and the specified sentence delimiters. Tabs and
newlines separate words but do not delimit sentences. No additional rule for
commas, quotations, or apostrophes attached to `I` is assumed or tested.
Coverage combines sentence fragments with every delimiter and adds random
sequences, repeated punctuation, and whitespace boundaries.

### P097 — `multiply` (2,757 cases)

Inputs are arbitrary signed integers. A unit digit is the decimal unit digit
of the magnitude, as the negative example requires: `(abs(a) % 10) *
(abs(b) % 10)`. Zero is allowed. Comparison is exact numeric equality.

Coverage exhausts all pairs from -25 through 25, includes the examples, and
checks signed large values, values beyond float precision, and random pairs.

### P108 — `count_nums` (2,159 cases)

Inputs are lists of signed integers, including empty lists. Only the first
digit of a negative number is negated: `-123` contributes `-1+2+3`, not `-6`
or `6`. Zero has digit sum zero and does not count. Duplicate qualifying
elements count separately. Comparison is exact numeric equality.

Coverage includes every singleton from -1,000 through 1,000, sign/zero-sum
boundaries, trailing zeros, large values, duplicates, and random lists.

### P117 — `select_words` (1,783 cases)

Inputs contain ASCII English letters and literal spaces. `n` is interpreted
as a nonnegative integer, including zero; negative values are excluded. Split
on runs of spaces without producing empty words. Consonants are letters other
than `aeiou`, case-insensitively, so `y` counts as a consonant. Return original
word spellings in original order, preserving duplicates. Empty/spaces-only
input returns `[]`, even when `n == 0`. Comparison is an exact list of strings.

Coverage includes mixed case, all vowels, `y`, repeated spaces and words,
random words at counts 0 through 10, and an unattainably large count.

### P122 — `add_elements` (394 cases)

Inputs obey `1 <= len(arr) <= 100` and `1 <= k <= len(arr)`, with signed integer
elements. A minus sign is not a digit: the eligible values are exactly
`-99 <= value <= 99`, including zero. The result is the sum of eligible values
among the first `k` elements, excluding index `k` and later. Comparison is
exact numeric equality. This deliberately uses magnitude digit counts, not
the length of the signed decimal string.

Coverage emphasizes -100/-99/-10, 99/100, every prefix of selected arrays,
large magnitudes, all/no eligible values, maximum-size arrays, and random
prefixes.

### P129 — `minPath` (873 cases)

Inputs are square permutations of `1..N*N` with `N >= 2`, and positive integer
`k`. Malformed grids and `k == 0` are excluded. Paths visit exactly `k` cells,
move only across shared edges, and may revisit cells. The answer is a list of
values, not coordinates. Comparison is exact and ordered.

The oracle starts at the globally smallest value, then repeatedly takes the
smallest adjacent value. Lexicographic order justifies each choice, since
revisits are allowed and no cell is a dead end. This produces the alternating
walk between 1 and its smallest neighbor. Coverage exhausts every 2-by-2
permutation for lengths 1 through 8, places 1 at every position of 4-by-4
grids, and adds random grids plus a 30-by-30 grid with length 256. An independent
enumeration of all small walks validates the oracle in `test_verifier.py`.

### P140 — `fix_spaces` (3,392 cases)

Only literal ASCII spaces are replaced. For each maximal run, length 1 becomes
`_`, length 2 becomes `__`, and length 3 or greater becomes a **single** `-`.
Leading/trailing runs follow the same rule. Existing underscores, hyphens,
tabs, newlines, and Unicode characters are preserved. Comparison is an exact
string; replacements are not reapplied to pre-existing underscores.

Coverage exhausts short strings containing spaces, letters, and underscores,
plus mixed run lengths, other whitespace, random text, and 10,000 spaces.

### P142 — `sum_squares` (3,485 cases)

Inputs are lists of signed integers, including empty lists. Indexing begins
at zero. Multiples of 3 are squared, including index 0 and indices divisible
by both 3 and 4. Remaining multiples of 4 are cubed; all other entries are
unchanged. Return the sum. Input mutation is neither required nor forbidden.
Comparison is exact numeric equality.

Coverage exhausts short signed lists, isolates every index through 49, checks
the precedence at 0/12/24/36/48, and includes large integers and random lists.

### P148 — `bf` (529 cases)

Inputs are strings. Valid names are exactly the eight names with the spelling
and capitalization in the statement. No trimming, case folding, abbreviations,
or Pluto support is inferred. Return planets **strictly** between the two
orbits, always in Sun-to-outward order, regardless of argument order. Equal
names, adjacent planets, or an invalid name yield `()`. A tuple is required;
the example's `("Venus")` is interpreted as the intended one-element tuple
`("Venus",)` because the prose explicitly requires a tuple.

All ordered pairs drawn from the eight valid names and fifteen invalid names
are tested, covering equality, reversed arguments, case, and whitespace.

### P150 — `x_or_y` (1,220 cases)

`n` is an integer. Primes are positive integers greater than 1 with exactly
two positive divisors; negative values, 0, and 1 are nonprime. Tests use signed
integer values for `x` and `y`, including zero, equal values, and large values.
The chosen value must be returned unchanged numerically. Comparison is exact.

Coverage checks every `n` from -30 through 1,000, then larger primes, squares,
powers, and Carmichael numbers. The largest tested `n` is 1,018,081; no advanced
primality algorithm is required. Trial division uses exact integer bounds in
the trusted oracle.

## Validation performed

`python3 -m unittest -v test_verifier` completed successfully: 11 test methods,
10 passed and one optional numpy test skipped, in approximately 20.5 seconds.
The run checked:

- Correct implementations for all 20 tasks: all accepted.
- Two targeted faulty implementations per task: all 40 rejected.
- Empty-output implementations for all tasks: all rejected.
- Syntax errors, absent functions, exceptions, early process exits, unsupported
  outputs, wrong container types, boolean-for-number results, and NaN: rejected.
- Printed output, input mutation, annotations, dataclasses/helpers, numeric
  tolerances, and fresh subprocess state between calls: handled as intended.
- Independent exhaustive small-walk verification of the path oracle.
- An infinite CPU loop and a sleeping program: both failed within the limits.

The available local interpreter is Python 3.10.12. Python 3.12 and numpy are
not installed locally, so those exact environment checks could not be run.
The implementation uses standard-library APIs available on Linux Python 3.12,
and `-I` retains installed site packages for the target environment. The
optional numpy regression test remains in `test_verifier.py` for that setting.
