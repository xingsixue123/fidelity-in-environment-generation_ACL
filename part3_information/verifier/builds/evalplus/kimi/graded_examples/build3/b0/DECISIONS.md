# Grading decisions

## Common policy

Each call to `verify` creates deterministic, task-specific tests and runs the complete submission in a fresh `sys.executable -I` subprocess. Submission code is never executed in the parent grader. The worker has a 12-second wall-clock timeout, an 8-second CPU limit, a 512 MiB address-space limit, and suppressed output. Syntax/load errors, exceptions, missing functions, timeouts, malformed worker output, and unknown task ids all produce `FAIL`.

Every test includes an independently computed expected value. Arguments are deep-copied before each call. Lists and tuples are compared recursively and their container types must match; booleans are not accepted as integers. Integer and string results are exact. Floating-point results use `math.isclose` with relative tolerance `1e-9` and absolute tolerance `1e-12`, so loss of required precision (including the rounding seen in the examples) is rejected. No behavior on invalid argument types is graded.

The tests combine statement examples, edge cases from the graded examples, systematic small-domain checks, fixed-seed randomized inputs, and larger values intended to catch hard-coded thresholds and inefficient numerical approaches.

## Per-task domains and semantics

- **P001 — `separate_paren_groups`:** Valid inputs are balanced, non-overlapping parenthesis groups with optional ASCII spaces anywhere, including the empty string and trailing runs of spaces. Spaces are removed and each maximal outer group is returned in input order.
- **P003 — `below_zero`:** Valid inputs are lists of integers, including empty lists. The result is true exactly when a prefix sum is strictly negative; a zero balance is allowed and later recovery does not undo an earlier negative balance.
- **P021 — `rescale_to_unit`:** Valid inputs are nonconstant finite numeric lists of length at least two. Each value is transformed as `(value - minimum) / (maximum - minimum)` without rounding, preserving input order and duplicates. The constant-list case is excluded because the requested transformation is undefined.
- **P044 — `change_base`:** Valid inputs have nonnegative integer `x` and integer `base` in `2..9`. Zero converts to the string `"0"`; otherwise the unpadded base representation is returned.
- **P045 — `triangle_area`:** Valid side lengths and heights are finite nonnegative integers or floats. The unrounded result is `a * h * 0.5`.
- **P049 — `modp`:** Valid inputs are integer `n >= 0` and positive integer modulus `p`. The result is `pow(2, n, p)`, including modulus 1 and 2 and the case `n = 0`.
- **P051 — `remove_vowels`:** Any string is accepted. Exactly ASCII `a`, `e`, `i`, `o`, and `u`, in either case, are removed. In particular, `y` and `Y` remain, as do whitespace, punctuation, digits, and non-ASCII characters.
- **P068 — `pluck`:** Valid inputs are lists of nonnegative integers, including the empty list from the examples. The result is `[smallest_even_value, first_index_with_that_value]`, or `[]` when no even value exists. No artificial upper bound on node values is imposed.
- **P079 — `decimal_to_binary`:** Valid inputs are nonnegative integers. The result is the unpadded binary digits with `db` at both ends; zero gives `db0db`.
- **P087 — `get_row`:** Valid inputs are ragged nested lists of integers and an integer target. Every matching coordinate is returned, with rows ascending and columns within each row descending. Empty rows, empty matrices, and absent targets are supported.
- **P091 — `is_bored`:** Strings are split at every `.`, `?`, or `!`. Following the reference examples, a segment counts only when, after surrounding whitespace is stripped, it starts with the exact prefix `"I "` (capital I followed by an ASCII space). Thus bare `"I"`, `"I'm ..."`, lowercase `"i ..."`, and `"I\t..."` do not count.
- **P097 — `multiply`:** Any two integers are valid. The result is the product of their absolute unit digits, `(abs(a) % 10) * (abs(b) % 10)`, including zero and two negative operands.
- **P108 — `count_nums`:** Any list of integers is valid. For a negative value only its leading digit is negated (for example, `-123` has sum `-1 + 2 + 3`). Values whose signed digit sum is strictly positive are counted; zero itself does not count.
- **P117 — `select_words`:** Valid strings contain ASCII letters and spaces, and `n` is a nonnegative integer. Splitting ignores empty words caused by repeated, leading, or trailing spaces. Words are retained in order when their count of ASCII consonants, case-insensitively and including `y`, equals `n`.
- **P122 — `add_elements`:** Valid inputs follow the stated array and `k` bounds. Exactly the first `k` elements are considered, and values in `-99..99` (at most two digits ignoring sign) are summed; `-100`, `100`, and larger-magnitude values are excluded.
- **P129 — `minPath`:** Valid inputs are square permutation grids as stated, with `N >= 2` and positive `k`; paths may revisit cells and `k` may exceed the number of cells. The lexicographically least path is computed greedily: start at value 1, then repeatedly select the smallest-valued edge-adjacent cell. This is valid because the next path value takes precedence over every later value.
- **P140 — `fix_spaces`:** Any string is valid. Each maximal run of at least three ASCII spaces becomes one hyphen; one- and two-space runs become one and two underscores respectively. Other characters, including tabs and newlines, are unchanged.
- **P142 — `sum_squares`:** Any list of integers is valid. Zero-based indices divisible by 3 are squared; otherwise indices divisible by 4 are cubed; all other entries are unchanged in the sum. Squaring therefore takes precedence at indices divisible by 12.
- **P148 — `bf`:** The eight case-sensitive planet names are valid. All 64 valid-name pairs are tested, plus invalid names. The result is a tuple of names strictly between the two orbits, always ordered from nearest to farthest from the Sun. Equal or adjacent planets and invalid names produce `()`.
- **P150 — `x_or_y`:** Integer `n` uses standard primality: exactly integers at least 2 with no nontrivial divisors. Negative numbers, 0, and 1 select `y`; primes select `x`. Tests include small exhaustive values, squares, larger primes/composites, and a 32-bit prime, with distinguishable nonnumeric `x` and `y` values.
