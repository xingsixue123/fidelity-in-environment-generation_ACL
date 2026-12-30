# Grader decisions

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"`. It uses only
the supplied README, task statements, and the owner's answers. There are no
benchmark solutions, external data, downloads, or package dependencies in the
grader. `test_verifier.py` contains independently written candidate programs and
regression checks; it is not needed to use `verify`.

## Shared execution and comparison rules

- The entire source string is compiled and executed exactly as supplied. There
  is no Markdown/prose extraction, typing import, source rewriting, or injection
  of helper names. Missing imports, syntax errors, exceptions during execution
  or calls, missing/noncallable functions, crashes, and timeouts fail. Invalid
  task IDs and non-string arguments to `verify` also return `FAIL`.
- Each verification launches a fresh `sys.executable` subprocess with `-I -B -u`.
  Source executes as an imported module named `__submission__`, registered in
  `sys.modules`. Ordinary top-level code runs; `if __name__ == '__main__':` blocks
  do not. All test calls in that verification share this module, so globals and
  caches persist. Separate verifications have separate processes.
- Each call receives newly decoded arguments. Mutation is allowed and cannot
  change later inputs or expected answers. Printed output is discarded, and
  stdin is EOF. Results use a separate private socket rather than stdout.
- Exact-result tasks use Python `bool(actual == expected)` in the worker. There
  is no coercion of sequences or restriction requiring the exact numeric type:
  `1 == True` and `6.0 == 6` are accepted. Lists and tuples stay distinct, including
  nested tuples in P087. Comparison exceptions fail. Expected tuple structure is
  explicitly restored after transport; candidate objects are never unpickled in
  the parent.
- P021 requires a Python list (list subclasses are allowed) of the expected
  length, with `abs(actual[i] - expected[i]) <= 1e-6` for every value. A tuple or
  NumPy array is rejected. P045 uses the same absolute tolerance for its scalar
  result. There is no relative tolerance or special endpoint rule. NaNs and
  infinities fail these comparisons.
- Inputs and order are fixed. Each task's local generator uses the literal seed
  `20261210 + int(task_id[1:])`; it is never reseeded from time or system entropy.
  Exhaustive small domains, explicit examples/boundaries, and deterministic
  generated inputs are deduplicated in insertion order. No tests depend on
  candidate behavior, and no tests are added during a verification. Only these
  9,870 inputs are used. The suite makes one run per submission, without varying
  hash seeds or rerunning nondeterministic programs. Interpreter hash seeding is
  left at its default; the input suite does not depend on hashes.

## Time, resources, and trust boundary

Each input has a **4-second wall-clock deadline**, including the call and result
comparison. The parent enforces it through socket deadlines; a child cannot
disable it by replacing its own signal handlers. Local reference calculations
all took less than one millisecond, so the owner's `max(4 s, 4 × reference time)`
rule gives four seconds throughout. Initialization has a separate four-second
limit; normal interpreter shutdown also has a four-second limit.

The README's approximate 30-second total budget conflicts with the owner's
explicit requirement that slow correct solutions pass when **every** input
finishes within four seconds. The more specific owner answer takes precedence:
there is **no cumulative 30-second cutoff**. Ordinary correct submissions run
in a fraction of a second to a few seconds, and an infinite loop fails on its
first hanging input. Deliberately delaying every call could exceed 30 seconds
overall. A cumulative cutoff would reject such a submission despite satisfying
the stated per-input rule. The supplied linear modular-exponentiation and
linear trial-division candidates pass; polynomial or quadratic work at these
sizes is allowed. Exhaustive long-path enumeration receives no exemption.

The child has a 1 GiB address-space limit, a 1 MiB regular-file-size limit,
64 file descriptors, and disabled core dumps. Numerical library thread counts
are limited to one. No cumulative CPU limit is imposed. The child uses a fresh
temporary directory beside `verifier.py`, a small environment without inherited
secrets or Python paths, and a separate process group. The parent kills the
group and reaps the child on every completion path, including failures, then
removes the directory. Standard output/error cannot fill a pipe or become a
grader verdict. Startup/call/comparison/cleanup failures are caught; `verify`
does not intentionally raise exceptions to its caller.

This is **best-effort process isolation, not an OS security sandbox**. Reference
implementations and the full test suite stay in the parent. An individual
expected answer reaches the worker only after that call returns, so arbitrary
Python equality can be honored without serializing candidate return objects.
Nevertheless, malicious same-user code can inspect its process, forge the
protocol, access other filesystem paths, or attempt to interfere with the
parent. No privilege separation, filesystem namespace, syscall filter, network
filter, or protection against detached descendants is claimed. The specified
grading environment already has no network. Truly hostile code requires an
external OS/container sandbox. The resource limits address accidental runaway
model-written programs; they do not provide a security guarantee.

## Per-task domains and coverage

Unless stated otherwise, comparison is exact Python equality. Flat lists have
at most 70 elements, strings have at most 650 characters, and inputs satisfy
the statement's structural preconditions. Counts below are after deduplication.
Rows describe the actual fixed suite, not a promise to test every value in a
range.

| Task / function | Inputs | Domain and decisions |
| --- | ---: | --- |
| P001 `separate_paren_groups` | 234 | Balanced parentheses with U+0020 spaces, nesting at most 18. Empty input returns `[]`; spaces-only input is excluded. Ignore spaces even inside groups. Test all balanced strings of up to five pairs, spaced versions, adjacent groups, depth 18, and longer generated forests. Return outermost groups in their original order. |
| P003 `below_zero` | 469 | Integer deposits/withdrawals, including empty input, zero transactions, and magnitudes up to `10**9`. Test every list of lengths 1–5 over `{-1,0,1}`, recovery after a negative balance, exact-zero prefixes, and large cumulative balances. A negative prefix is enough; ending balance is not the criterion. |
| P021 `rescale_to_unit` | 130 | Finite float lists of length 2–70 with distinct minimum and maximum. Constant lists, NaNs, and infinities are excluded because the requested transform is undefined for them. Preserve order and duplicates; use `(x-min)/(max-min)`. Include reversed, negative, mixed-sign, repeated-extrema, fractional, and closely spaced values. List-only elementwise absolute tolerance `1e-6`; endpoints need not be exact. |
| P044 `change_base` | 1,267 | Nonnegative integer `x <= 10**9`, bases 2–9 only. Zero must return `'0'`; negatives are excluded. Every `x` from 0–127 in each base, powers and neighbors, larger values, internal zero digits, and no leading zeroes. |
| P045 `triangle_area` | 180 | Finite nonnegative integer/fractional side lengths and heights, including zero as a degenerate triangle. Negative dimensions are excluded. Expected area is `a*h/2`, with scalar absolute tolerance `1e-6`; odd integer products and fractional areas catch floor division. |
| P049 `modp` | 1,373 | `0 <= n <= 1,048,576`, `1 <= p <= 1,048,576`. Includes all `n=0..32`, `p=1..40`, composite/even moduli, powers of two, and larger cases. `modp(0,1) == 0` and all other modulus-one outputs are zero. Direct powers and O(n) iteration are valid; no fast-exponentiation requirement. Negative exponents and modulus zero are excluded. |
| P051 `remove_vowels` | 115 | Remove only ASCII `aeiouAEIOU`. Keep `y/Y`, consonants, digits, punctuation, spaces, tabs, newlines, carriage returns, accented vowels, other non-ASCII letters, and Chinese characters. Empty and all-vowel strings are included; no non-breaking spaces. |
| P068 `pluck` | 447 | Nonnegative integer nodes, including zero and empty input (explicitly permitted by examples despite the stated lower length bound). Return `[smallest_even_value, first_index]`, or `[]`. Exhaustive small lists cover ties, odd minima, no evens, and zero; additional lists reach length 70. |
| P079 `decimal_to_binary` | 641 | Nonnegative integers through `10**31`. Zero returns `'db0db'`. Test every value 0–255, powers of two and their neighbors through exponent 102, and larger values. Exactly two lowercase `db` wrappers; no `0b` prefix, signs, padding, or extra whitespace. |
| P087 `get_row` | 180 | Ragged integer rows, empty outer/inner lists, negative values and targets, absent/repeated matches; at most 8 rows × 14 columns. Return a list of tuples sorted by increasing row then decreasing column. A list of two-element lists fails. |
| P091 `is_bored` | 180 | ASCII text, with `.`, `?`, and `!` as the only delimiters. Strip surrounding spaces from each segment, then require the exact prefix `'I '`. Bare `'I'`, `'I '` after stripping, and lowercase `'i '` do not count. Leading whitespace and no-space delimiter boundaries count appropriately. Repeated delimiters, final unterminated sentences, `Ice`/`It`, and embedded `I` are covered. Sentence starts `I,` and `I'm` are excluded, as are tabs/newlines. |
| P097 `multiply` | 1,725 | Signed integers of magnitude at most `10**10`; exhaust every pair in `-19..19` and add larger values. Unit digits ignore signs: `abs(a)%10 * (abs(b)%10)`. Negative cases are frequent, including `multiply(-13,4) == 12`; Python's signed remainder is not accepted. |
| P108 `count_nums` | 605 | Integer lists, including empty, zeros, repetitions, and magnitudes through `10**85`. Only the leading digit of a negative integer is negative. Count sums strictly greater than zero, not zero. Every singleton `-250..250`, exact signed-sum boundaries, internal zeros, and long decimal representations are included. |
| P117 `select_words` | 143 | ASCII letters and U+0020 spaces only; empty/space-only input, repeated spaces, duplicates, and mixed case. Words keep their spelling and order. Only ASCII vowels are excluded from consonant counts; `y/Y` are consonants. `n=0` is valid and selects nonempty vowel-only words. No empty tokens are returned. |
| P122 `add_elements` | 548 | Nonempty integer lists, `1 <= k <= len(arr) <= 70`. Include a prefix value iff `abs(value) <= 99`; a sign is not a digit. Every singleton `-110..110`, all prefixes of a boundary list, and many generated negative two-digit values are tested. Values outside the first `k` positions never contribute. |
| P129 `minPath` | 278 | Square permutation grids with `2 <= N <= 5`, `1 <= k <= 25`. Path length counts visited cells, revisiting is allowed, and moves share an edge. Lexicographic order applies to the full value sequence. All 2×2 permutations, odd/even lengths, minimum cells at every position for N=3–5, and nonadjacent `1`/`2` are covered. The oracle uses dynamic programming over all starts and path lengths. Greedy polynomial solutions pass; enumerating all long walks times out. |
| P140 `fix_spaces` | 249 | Transform maximal runs of U+0020 only: one space becomes `_`, two become `__`, three or more become a single `-`. Include leading/trailing/all-space input, empty strings, long runs, tabs/newlines, and Chinese characters. Other characters remain exactly unchanged; no non-breaking spaces. |
| P142 `sum_squares` | 336 | Integer lists, including empty, with values from `-3*10**9` through `3*10**9`. Zero-based index multiples of 3 are squared, otherwise multiples of 4 are cubed, otherwise unchanged. Multiples of both (including zero) use squares. Sparse probes exercise every index through 69; negative cubes and large exact integers expose overflow and float precision loss. Exactly equal floats pass on an individual case; a float accumulator fails large-value cases. |
| P148 `bf` | 225 | All 64 ordered pairs of the eight correctly capitalized planet names, plus invalid names including `Pluto`, empty strings, and misspellings in either argument. Lowercase and space-padded planet names are excluded. Return a tuple of strictly intermediate planets in solar order regardless of argument order; equal/adjacent/invalid names return `()`. A single intermediate planet is a one-element tuple, resolving the missing comma in one example. Lists fail. |
| P150 `x_or_y` | 545 | Integer `n` from -101 through 7,921, with integer `x/y` values including zero, negatives, and equal values. Every `n=-101..200`, larger primes, squares, composites, and pseudoprimes are included. Every `n <= 0` and `n=1` returns `y`; 2 is prime. A square-root oracle is used, but linear trial division is allowed and tested as a passing implementation. |

The original-reference alternatives explicitly rejected by the owner are all
tested: empty-string base conversion of zero, signed Python remainders in
`multiply`, excluding negative two-digit numbers from P122, and treating
nonpositive integers as prime in P150. None is accepted as an alternative.

## Validation performed

Command: `python3 -m unittest -v test_verifier`.

- All 20 independent correct candidates passed, including O(n) modular
  exponentiation, O(n) primality testing, and a greedy path implementation.
- Forty-one deliberately incorrect task implementations failed, including all
  owner-mandated deviations, ordering errors, off-by-one errors, float precision
  loss, whitespace mistakes, and container-type mismatches.
- Additional checks passed for numeric equality, both sides of the float
  tolerance, NaN/infinity rejection, mutation, top-level execution, missing
  typing imports, invalid source/fences, incorrect entry points, exceptions,
  process exit, and persistent call state. Startup, function, and comparison
  infinite loops each failed within the four-second deadline plus overhead.
- Fixed-input regeneration and every task's main domain restrictions were
  checked. The path oracle agreed with independently enumerated walks for every
  2×2 permutation and every length from 1 through 6.
- A separate exhaustive `minPath` candidate failed in about 4.05 seconds on a
  long-path input. No temporary worker directories remained after validation.
- The local interpreter is Python **3.10.12**. The code uses APIs supported by
  the target Python 3.12, but Python 3.12 execution was not validated locally.
  NumPy is unavailable locally; the NumPy array-rejection/list-conversion/scalar
  acceptance regression group was skipped, and no package was installed.

The regression run completed in about 14 seconds, including three intentional
four-second timeouts: nine test groups, eight passed and one NumPy group skipped.
