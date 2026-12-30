# Grading decisions

## Execution and comparison

- The 20 supported task ids are exactly those listed in the supplied README. An unknown id, non-string
  submission, invalid Python, missing function, exception, timeout, or abnormal exit returns `FAIL`.
  `verify` catches all failures in the grader itself and returns only `PASS` or `FAIL`.
- The submitted source is written unchanged to a temporary `submission.py` and executed with
  `__name__ == "__submission__"`; it is not imported under the grader's module name and a `__main__`
  demonstration block is not run. All unguarded top-level code does run. Nothing is prepended, and
  Markdown fences or prose are not extracted.
- Each verification runs its submission in a fresh `sys.executable -I` subprocess. Test calls share that
  process, in the fixed order documented by the test data, but every call receives a fresh copy of its
  arguments as decoded from JSON. Consequently, argument mutation is allowed while accidental dependence
  on earlier calls can fail. Stdout and stderr are discarded; printing itself is not an error.
- Tests and their order are fixed. There is no random generation and no repeated testing under other hash
  seeds. Expected values are computed by independent references in `verifier.py` before submission code
  starts.
- Each input, including its output comparison, has a 4 second wall-clock alarm. Top-level execution also has
  4 seconds. A 28 second parent-process deadline is a failsafe for alarm tampering or stuck native code and
  keeps a call below the requested approximate 30 second ceiling. Timed-out process groups are killed.
- The worker has a 512 MiB address-space limit, a 28 second CPU limit, and no core dumps. This is a
  best-effort resource boundary, not a full OS sandbox. Submission code cannot execute in the grader
  process, and all grader temporary files are outside the deliverable directory.
- Except for P021 and P045, results use Python `==` followed by conversion of its result to `bool`. Thus
  `1 == True`, `0 == False`, and `6.0 == 6` pass, while lists do not substitute for tuples. Ambiguous
  equality, such as an array-valued equality result, fails.
- P021 must return a list of the same length. Each value is accepted when its absolute error is at most
  `1e-6`; endpoints need not be exactly 0 and 1. A tuple or numpy array fails. P045 uses absolute error at
  most `1e-6`.
- Sizes stay within the owner's bounds: at most 70 list elements, 8 by 14 for P087, 650 characters for
  strings, and parenthesis depth 18. Large-integer cases are included where relevant. Slow but correct
  algorithms are accepted if every individual input finishes within its limit.

## Task-specific tests

### P001 — `separate_paren_groups`

Only U+0020 is removed. Tests cover the examples, empty input (expected `[]`), adjacent and separated
groups, nested and uneven groups, 35 groups, and depth 18. Spaces-only input is not tested.

### P003 — `below_zero`

The running balance must be strictly negative, not merely zero. Tests include empty input, immediate and
later withdrawals, exact-zero boundaries, a 70-element sequence, and operations of magnitude `1e9`.
Boolean-equal integer returns are accepted by the general equality rule.

### P021 — `rescale_to_unit`

Tests use two or more elements with distinct extrema; constant lists are outside the tested domain. Cases
include duplicates, reversed and unsorted input, negative values, very small scales, large offsets, and 70
elements. The expected transform is `(value - minimum) / (maximum - minimum)` with the stated tolerance.

### P044 — `change_base`

Inputs are nonnegative and bases are exactly 2 through 9. Zero is tested for every base and must produce
`"0"`; empty output fails. Tests also cover powers and powers minus one, examples, and values up to about
`1e30`. Negative inputs are not tested.

### P045 — `triangle_area`

The expected value is `a * h / 2`. Tests cover examples, integer and floating inputs, zero side/height,
small values, and a side of `1e9`. Negative lengths are not tested. Comparison uses absolute tolerance
`1e-6`.

### P049 — `modp`

Inputs satisfy `0 <= n <= 1,050,000` and `1 <= p <= 1,050,000`. Tests include all supplied examples,
`modp(0, 1) == 0`, other `p == 1` cases, `p == 2`, many even/composite moduli, and maximum-sized `n`.
Expected values use exact integer modular exponentiation; an O(n) loop remains acceptable.

### P051 — `remove_vowels`

Only ASCII `aeiouAEIOU` are removed. In particular, `y` and `Y` stay. Tabs, newlines, carriage returns,
punctuation, accented letters, and Chinese characters stay unchanged. Tests include empty/all-vowel input
and strings up to 650 characters.

### P068 — `pluck`

The result is `[smallest_even_value, first_index]` or `[]`. Tests cover empty and odd-only arrays, zero,
duplicate minima, earliest-index ties, negative-free large values, and 70-element arrays. Despite the
original constraint saying nonempty, the explicit empty example is enforced.

### P079 — `decimal_to_binary`

Inputs are nonnegative. Expected output is `"db" + binary_digits + "db"`, including
`decimal_to_binary(0) == "db0db"`. Tests include powers of two, adjacent values, and integers around `1e30`
and `2**100`.

### P087 — `get_row`

Rows are ordered increasingly and matching columns within each row decreasingly. Ragged/empty rows, no
matches, duplicates, negative values, large integers, and an 8 by 14 grid are tested. Coordinates must be
tuples inside the returned list; lists in their place fail.

### P091 — `is_bored`

The text is split after every `.`, `?`, or `!`, whether or not whitespace follows. Each sentence is stripped
and counts only when it starts with capital `I` followed by U+0020. Therefore `"I"` and `"I "` do not count,
leading-space `" I am"` does count, lowercase `"i am"` does not, and `"Hi.I am here"` counts. Inputs such
as `"I,"` and `"I'm"` are not tested.

### P097 — `multiply`

The expected result is `(abs(a) % 10) * (abs(b) % 10)`. Negative operands are tested heavily, including
`multiply(-13, 4) == 12`; Python's signed remainder is not used. Tests include zero, both-negative inputs,
and magnitudes slightly above `1e10`.

### P108 — `count_nums`

For a negative integer, the first digit is negative and all later digits are positive; zero has digit sum
zero. The count requires a strictly positive sum. Tests include sign-changing boundaries such as `-11`,
`-12`, `-101`, and `-111`, positives, zero, 70 elements, and values around `1e85`.

### P117 — `select_words`

Words are whitespace-separated in their original order. Only ASCII `aeiouAEIOU` are vowels, so `y` and `Y`
are consonants. Tests include all examples, empty input, repeated spaces, uppercase, exact-count
boundaries, no matches, and `n == 0`, which selects words with no consonants.

### P122 — `add_elements`

Only the first `k` entries are considered. Values from -99 through 99 inclusive have at most two decimal
digits; the sign is not a digit. Thus -45 and -99 count, while -100 and 100 do not. Negative two-digit
values occur in many tests, alongside boundaries, `k == 1`, `k == len(arr)`, and 70-element arrays.

### P129 — `minPath`

Grids are permutations of `1..N*N` for N from 2 through 5, and k is from 1 through 25. Tests include both
examples, different grid layouts, revisiting cells, and several k=25 cases. The reference chooses the
lexicographically smallest next cell at each step. Exhaustive enumeration of all paths is expected to time
out, while polynomial/greedy solutions pass.

### P140 — `fix_spaces`

Runs of one or two U+0020 spaces become that many underscores; runs of three or more become one hyphen.
Tabs, newlines, carriage returns, Chinese characters, existing underscores, and hyphens remain unchanged.
Tests include empty input, leading/trailing and adjacent runs, and a 600-space run. Non-breaking spaces are
not tested.

### P142 — `sum_squares`

Indices are zero-based. Multiples of 3 are squared, multiples of 4 but not 3 are cubed, and other entries
are unchanged; index 12 is therefore squared. Tests include empty input, negatives, both branches, the
3/4 overlap, 70 elements, and values of `3e9`. The large exact-integer sums reject precision-losing float
arithmetic, while a result such as `6.0` still passes where Python equality says it equals 6.

### P148 — `bf`

All 64 ordered pairs of valid names are tested, including identical planets and reversed endpoints. Invalid
exact-case names such as `Pluto`, empty strings, and misspellings must return `()`. Lowercase names are not
tested, and space-padded names are not tested. Results must be tuples in sun-to-outside order, not lists.

### P150 — `x_or_y`

Primality is defined only for integers at least 2. Every `n <= 0` returns `y`, including values down to
-101. Tests cover 0, 1, small primes/composites, squares, products, 7919 (prime), and 7921 (`89**2`).
The maximum tested n is 7921, so ordinary O(n) trial division is acceptable.
