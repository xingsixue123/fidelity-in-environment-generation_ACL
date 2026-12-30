# Grader decisions

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"` for all 20
task IDs. It is self-contained: reference solutions and task files are not
needed at grading time. The only source materials used were the supplied task
directory and the reference directory explicitly provided by the user.

## Execution and comparison rules

- Each call launches `sys.executable -I` in a separate Linux process session and
  a disposable working directory. Submitted code is never executed or imported
  in the parent grader. The complete source is compiled with its own namespace;
  imports, helpers, top-level statements, and function annotations are allowed.
  `__name__` is `"__submission__"`, so `if __name__ == "__main__"` blocks do not
  run. The required function must be callable without injected imports.
- Each task has the same limits: **10 seconds wall time**, **8 seconds CPU**,
  **1.5 GiB address space**, and **8 MiB result protocol**. Source length is
  limited to 1,000,000 characters. These limits cover the entire submission and
  all its test calls, not each individual input. BLAS thread counts are limited
  to one. The subprocess group is killed after completion or timeout.
- Ordinary stdout and stderr, including direct writes to descriptors 1 and 2,
  go to `/dev/null`. Printing does not affect correctness. A separate stream
  carries JSON with explicit type tags; no pickle or submitted serialization
  hooks run in the parent. Expected outputs stay in the parent. The result
  stream uses a size-limited file instead of an unbounded in-memory pipe.
- Syntax errors, missing functions, raised exceptions (including `SystemExit`),
  early exits, hangs, resource exhaustion, invalid results, and malformed or
  incomplete result streams produce `"FAIL"`. Invalid API arguments, unknown
  task IDs, and grader infrastructure exceptions also return `"FAIL"` rather
  than escaping. Process isolation and resource limits are used here; this is
  not a security sandbox against deliberately hostile OS-level activity.
- Strings, order, lengths, and list-versus-tuple structure are exact. A task
  asking for a list requires a list; `P087` requires a list of tuples and
  `P148` requires a tuple. Subclasses of those containers are accepted.
  Generators, sets, dictionaries, and numpy arrays are not substitutes for
  specified list or tuple outputs.
- Boolean outputs must be booleans (numpy boolean scalars also work). Other
  numeric outputs accept real numeric scalars, including numpy scalars, with
  exact mathematical equality for integer answers; an exactly equal `3.0` may
  represent `3`, but `True` may not represent `1`. NaN, infinity, and complex
  numbers fail. Only `P021` and `P045` use floating-point tolerance, described
  below. Standard-library and numpy imports are permitted.
- Each test gets fresh arguments. Input mutation is allowed because no task
  prohibits it. Calls within a submission share its module state; some inputs
  are repeated to detect erroneous persistent state. Results are serialized
  immediately, before subsequent calls can mutate them.
- Tests combine examples, boundary cases, exhaustive small domains, larger
  cases, and fixed-seed pseudorandom cases. Seeds are local to each task and
  runs are deterministic. Cases are shuffled and cached in the parent.
  Expectations come from independent specification oracles, not from running
  or copying output from the supplied reference programs. Like any finite
  test suite, this establishes correctness on its test corpus rather than a
  proof over every possible input.

## Per-task decisions

### P001 — `separate_paren_groups`

Inputs contain only `(`, `)`, and ASCII spaces, and become balanced after
spaces are removed. Empty and space-only strings are valid and return `[]`.
Every return-to-depth-zero terminates one group. Preserve group order and
duplicates, strip all spaces, and retain internal nesting. Malformed parentheses
and other characters are outside the tested domain. Compare lists of strings
exactly. Coverage includes every balanced string through six pairs, versions
with internal spaces, random forests, depth 600, and 1,000 adjacent groups.

### P003 — `below_zero`

Lists of integers may be empty and may contain zero, positive, negative, or
arbitrarily large integers. A strictly negative **prefix** balance is enough,
even if the final balance recovers. Touching zero does not count. The empty
list returns `False`. Require a boolean. Exhaust all lists of length zero to
four over `[-2, -1, 0, 1, 2]`, test exact-zero and one-below-zero prefixes,
large integers, and lists up to length 1,500.

### P021 — `rescale_to_unit`

Use lists of at least two finite real numbers with **at least two distinct
values** and a finite nonzero range. The desired result in original order is
`(value - min) / (max - min)`. All-equal inputs are excluded: no linear transform
can map that single value simultaneously to both 0 and 1, and the statement
does not choose a fallback. Empty and singleton inputs, infinities, NaNs, and
overflowing ranges are likewise excluded. Require a list and compare each
element with `math.isclose(rel_tol=1e-9, abs_tol=1e-12)`. Test negative ranges,
unsorted and repeated values, adjacent representable floats, and scales from
approximately `1e-100` to `1e100`, with lists up to length 100.

### P044 — `change_base`

Use nonnegative integers `x` and integer bases 2 through 9. Negative numbers,
unary base, zero base, and bases requiring alphabetic digits are outside the
chosen conventional domain. Zero is represented as `"0"`. Require the canonical
string with no prefix, spaces, or leading zeros. Test every `x` from 0 to 160 in
every valid base, powers of each base and their neighbors, and random integers
of up to 400 bits. Compare strings exactly.

### P045 — `triangle_area`

Use finite nonnegative numeric side lengths and heights; zero dimensions are
accepted as the degenerate case. Negative lengths are excluded. Compute
`a*h/2`. All tested products and areas are finite and representable. Compare
with `rel_tol=1e-9, abs_tol=0.0`, so tiny nonzero areas cannot be replaced by
zero. Test zero, odd integer products, fractional dimensions, symmetry, and
small and large scales (explicit dimensions range from `1e-100` to `1e100`).

### P049 — `modp`

Use integers `n >= 0` and `p >= 1`. The modulus need not be prime, odd, or larger
than two. Negative exponents and nonpositive moduli are excluded. Compare
exactly to modular exponentiation `pow(2, n, p)`. In particular `(n, p) = (0, 1)`
returns 0 because `2**0 % 1 == 0`. Dense small cases are supplemented by powers
of two, composite moduli, moduli above floating-point precision, exponents up
to 100,000, and a modulus as large as `2**256 + 1`. The limits allow straightforward
iterative modular multiplication and the supplied direct-exponent reference.

### P051 — `remove_vowels`

Strings may be empty and may contain arbitrary nonletter characters. Remove
exactly the ten English vowel characters `aeiouAEIOU`; `y`, accented characters,
and other Unicode characters are preserved. Preserve all other case, spacing,
punctuation, control characters, and order. Compare strings exactly. Test all
ASCII characters individually, mixed case, newlines, tabs, Unicode, random
strings, and a long repeated pattern.

### P068 — `pluck`

Use lists of nonnegative integers, including `[]` despite the inconsistent
length lower bound: both the prose and an example explicitly require it.
Lengths extend to the stated maximum of 10,000. Zero is even. Select the
smallest even value and then its earliest original index; return `[]` if none
exists. Require a list and exact numeric values. Tests exhaust small arrays,
cover ties, odd-only arrays, zeros, minima at the last index, and integers much
larger than machine words.

### P079 — `decimal_to_binary`

Use nonnegative integers. Negative and fractional inputs are excluded because
the required inner representation consists solely of `0` and `1` and no signed
format is specified. Zero returns `"db0db"`. Require exactly `"db"`, the
canonical binary digits, and another `"db"`, without `0b` or padding. Test
0 through 512, powers of two and their neighbors through `2**1024 + 1`, mixed
bit patterns, and random large integers. Compare strings exactly.

### P087 — `get_row`

Use lists of integer lists and an integer target; negative numbers and empty
or ragged rows are valid. Return **all** occurrences as a list of `(row, column)`
tuples. Row order ascends, and column order descends within each row. Indices
are zero-based. Compare structure and values exactly. Tests include empty
outer lists, empty inner rows, absent targets, duplicates in one and multiple
rows, long unequal rows, and randomly generated ragged arrays.

### P091 — `is_bored`

Split sentences at every `.`, `?`, or `!`; ignore empty segments and leading
spaces. Count a segment whose first word is exactly uppercase `I`, including
an unterminated final segment. `India`, `It`, `II`, lowercase `i`, and an `I`
later in the sentence do not qualify. Compare integer counts exactly.

The generated domain uses ASCII words and ASCII spaces, with those three
sentence delimiters. Mixed punctuation runs, multiple spaces, empty strings,
trailing delimiters, and absent final delimiters are covered. Contractions,
quotes, other punctuation as word boundaries, and other whitespace characters
are not used to distinguish implementations because their tokenization is not
specified.

There is one explicit reference-compatibility coverage exception: the supplied
reference requires `"I "` after trimming and thus misses a sentence containing
only `"I"`. The literal first-word oracle would count it. Because the user
identified that reference as correct, **standalone `I` sentences are not tested**.
This omission does not redefine `I` as a nonword and does not relax comparisons
on any tested case. Every positive test contains a word after `I`.

### P097 — `multiply`

Use integers of either sign, including zero and very large magnitudes. A unit
digit is `abs(value) % 10`, as required by the negative example. Compare the
numeric product exactly. Exhaust pairs in `[-20, 20]`, covering every unit
digit and sign combination, then add examples, trailing-zero cases, and
random large integers.

### P108 — `count_nums`

Use integer lists, including empty lists and duplicates. For a negative number,
only the **leftmost decimal digit** is negative; all following digits stay
positive. Thus `-123` has sum 4, `-11` has sum 0, and zero has sum 0. Count
elements with sum strictly greater than zero, preserving multiplicity. Compare
counts exactly. Test every singleton from -1,500 to 1,500, negative sums on
either side of zero, duplicate-heavy lists, random arrays, and long integers.

### P117 — `select_words`

Use strings of English ASCII letters and ASCII spaces, and integers `n >= 0`.
Include zero under the nonnegative convention for natural numbers: vowel-only
words can have zero consonants. Leading, trailing, and repeated spaces do not
create words. Count letters other than `aeiou`, case-insensitively; `y` is a
consonant. Preserve the original spelling, order, and repetitions in the
returned list. Compare exactly. Non-English letters, punctuation, and tabs are
not used. Tests cover the examples, all-vowel and all-consonant words, mixed
case, duplicate words, and unattainably large requested counts.

### P122 — `add_elements`

Honor `1 <= len(arr) <= 100` and `1 <= k <= len(arr)`. Values are integers of
either sign. A minus sign is not a digit: eligible entries satisfy
`abs(value) < 100`, so -99 counts but -100 does not. Zero has one digit and is
eligible. Sum only the first `k` entries and preserve their signs. Compare
exactly. Tests exercise every prefix of several boundary-heavy arrays, all
one-element boundary cases, maximum-length arrays, large excluded magnitudes,
and random prefixes. Invalid `k` and empty arrays are excluded.

### P129 — `minPath`

Honor the full stated structure: a square permutation of `1..N*N`, `N >= 2`,
and positive integer `k`. Return exactly `k` visited values, allowing repeated
cells and only edge-sharing moves. Every lexicographically minimum walk starts
at 1, moves to the smallest neighbor of 1, and returns to 1. Repeating that
pair is valid for arbitrary `k` and minimizes each successive entry, so it is
the oracle. Require a list and exact values/order. Test all 24 permutations
of a 2x2 grid with lengths 1 through 8, every placement of 1 and 2 in 3x3 grids,
all boundary positions, cases where 2 is not adjacent to 1, random grids, and
a 30x30 grid with 301 visits. Independent self-tests enumerate actual walks
on all 2x2 permutations to validate this oracle.

### P140 — `fix_spaces`

Only literal ASCII space is replaced. Each maximal run of one or two spaces
becomes respectively one or two underscores; a run of three or more becomes
one hyphen. Treat leading, trailing, and space-only runs identically. Existing
underscores, hyphens, tabs, newlines, nonbreaking spaces, and other Unicode
characters are preserved. Compare strings exactly. Exhaust short strings over
`" a_-"`, cover run lengths through 40 and a run of 10,000 spaces, and add
mixed whitespace and random strings.

### P142 — `sum_squares`

Use lists of integers of either sign, including the empty list. Indices are
zero-based. Square at multiples of 3, otherwise cube at multiples of 4,
otherwise leave unchanged; index 0 and multiples of 12 therefore use squares.
Sum the transformed entries and compare exactly. Mutation is neither required
nor prohibited. Tests isolate every index through 64 with positive, negative,
and large entries, exhaust short lists, and cover mixed random lists up to
length 249.

### P148 — `bf`

Both inputs are strings. Correct planet names are exactly the eight names and
capitalization given in the statement, with no trimming or case normalization.
Return the planets strictly between the endpoints in solar order, regardless
of argument order. Equal planets, adjacent planets, or either invalid name
return `()`. The stated tuple requirement takes precedence over the missing
comma in the one-element example: its output is `("Venus",)`. Require an
actual tuple and exact names/order. Test all 64 valid ordered pairs and many
invalid names in both argument positions.

### P150 — `x_or_y`

Use integer `n`; a prime is an integer at least 2 with no proper divisor.
Negative values, 0, and 1 select `y`. Return the supplied value of `x` or `y`,
not a boolean indicating primality. Values include signed integers, zero,
equal values, strings, finite floats, `None`, and lists to exercise direct
selection; equality and output structure are checked, not object identity.
The primality oracle uses exact integer square roots and trial division.
Test every `n` from -25 to 2,000, prime squares, odd composites, pseudoprimes,
larger primes including 2,147,483,647, and random integers. No negative-square-
root evaluation is required. All numeric comparisons here are exact.

## Validation

`test_verifier.py` is a reproducible standard-library test suite. It tests an
independently written correct program for every task, optional supplied
references, deliberately wrong programs covering distinct common bugs,
structure and floating-point comparison, argument mutation, noisy output,
parent-state isolation, invalid programs and API inputs, and CPU/wall-time
hangs. It also checks conversion oracles by round-tripping, modular powers by
iterative multiplication, primality with a sieve, and grid paths by enumerating
walks. No test imports submitted programs into the parent process.

Run:

```sh
python3 test_verifier.py --references /path/to/ref_A
```

The available local interpreter is Python 3.10.12. The implementation uses
standard-library APIs compatible with the required Python 3.12 environment;
no packages were installed or downloaded. Numpy is not installed locally, so
numpy scalar support was not exercised here.

Completed validation: all 10 test methods passed in 22.194 seconds. All 20
supplied references and all 20 independently written correct programs passed;
all 83 deliberate wrong-program variants failed. There are 21,690 test calls
across the 20 task corpora, including repeated-input checks. The initial
reference-only run completed in under one second in total, with individual
calls between 0.016 and 0.059 seconds. Both Python files also passed compilation.
