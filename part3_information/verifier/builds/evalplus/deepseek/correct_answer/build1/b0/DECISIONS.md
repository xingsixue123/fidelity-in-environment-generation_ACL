# Grader design decisions

## Execution model

- `verify(task_id, code)` never executes submission code in the grader process.
  Each call writes the source to a private temporary directory and runs it with
  `sys.executable` in a separate subprocess. Two independent temporary
  directories are used: one sandbox (the child's cwd, holding the submission)
  and one private directory (holding the test-case file and the result file).
- The child first decodes all test cases (args and expected values via
  `ast.literal_eval`) *before* running any untrusted code, then compiles and
  executes the submission with `__name__ = "__submission__"` (so
  `if __name__ == "__main__"` blocks do not run).
- Submission stdout/stderr is redirected to `/dev/null`. `stdin` is
  `/dev/null`. Return values are compared in the child process.
- Limits: 20 s wall clock for the whole child process; 8 s for executing the
  module top level; 2.5 s for each individual test call (implemented with
  `SIGALRM`); 2 GiB address-space limit and a 10 s CPU limit via `resource`
  where available. A child that exceeds the wall-clock limit is killed and the
  answer is `FAIL`.
- Any of the following returns `FAIL`: unknown/non-string task id, non-string
  code, syntax error, exception during module execution, missing or
  non-callable function, exception in a test call, timeout, or any wrong
  answer. `verify` itself never raises.
- Test data is generated deterministically at grading time from fixed seeds,
  so a submission cannot tune to random inputs. All expected values are
  produced by trusted reference implementations in `verifier.py`.

## Comparison rules

- Structure matters: an expected `list` requires a `list` (not a tuple, not a
  numpy array), an expected `tuple` requires a `tuple`, and strings must be
  strings. This matches the types named in each signature.
- Numeric leaves are compared by value, so `6` and `6.0` are equal; bools are
  accepted from any object with the right truth value (e.g. `numpy.bool_`).
- `P021` and `P045` use `math.isclose` with `rel_tol = abs_tol = 1e-9`
  recursively through lists/tuples. All other tasks require exact values.
- Extra printed output is ignored; only the return value is graded.

## Per-task input domains and semantics

### P001 `separate_paren_groups`
Inputs are balanced concatenations of top-level, non-overlapping groups, with
optional spaces. Spaces are ignored. Empty input -> `[]`. Expected output is
the list of top-level groups, from a depth-based stack scan.

### P003 `below_zero`
Operations is a list of integers; empty list -> `False`. The balance is the
prefix sum and the predicate is strict `< 0` at any point (a balance of exactly
zero is not below zero).

### P021 `rescale_to_unit`
At least two numbers, with distinct minimum and maximum (the all-equal case is
ill-defined by the statement and is not tested). Expected value is
`(x - min) / (max - min)`; compared with the float tolerance above.

### P044 `change_base`
`x` is a non-negative integer and `base` is an integer in 2..9. `x == 0`
produces `"0"`. Negative `x` and out-of-range bases are outside the stated
domain and are not tested (the reference returns `None` for them).

### P045 `triangle_area`
Finite non-negative side/base and height, including zero. Expected
`a * h / 2`, compared with the float tolerance.

### P049 `modp`
`n >= 0`, `p >= 1`. Expected `pow(2, n, p)`; large `n` (up to 10^6 in the
tests) checks modular arithmetic. `n = 0` gives 1 and `p = 1` gives 0.

### P051 `remove_vowels`
The vowels are exactly `a e i o u` in both cases. `y` is preserved, as are
digits, punctuation, spaces and newlines.

### P068 `pluck`
Array of non-negative integers; the empty array is allowed (the examples use
it despite the stated length constraint). Choose the smallest even value and
its first (smallest) index; return `[value, index]`, or `[]` if no even value.
Includes one 5000-element case.

### P079 `decimal_to_binary`
Non-negative integer input. Output is `"db" + binary + "db"`; zero becomes
`"db0db"`. Negative inputs are outside the examples' domain and are not tested.

### P087 `get_row`
Nested lists with possibly different row lengths, including empty rows and an
empty outer list. Values may be negative. Coordinates are `(row, col)`,
0-based, sorted by row ascending and then column descending within a row.

### P091 `is_bored`
Sentences are split on any of `.`, `?`, `!`. After stripping surrounding
whitespace, a sentence counts if it begins with the word `I`, i.e. the text is
exactly `I` or begins with `I` followed by a space. Lower-case `i` does not
count. Tests use spaces only (no tabs/newlines) and avoid ambiguous forms such
as `I'm`, `I,`, or a bare `I` ending a sentence.

### P097 `multiply`
Any two integers. The "unit digit" is the last decimal digit of the absolute
value, as confirmed by the example `multiply(14, -15) == 20`. Trailing zeros
give 0. The statement does not settle the unit digit of a negative number such
as `-14` (whose last magnitude digit is 4, while `-14 % 10 == 6`), so negative
test operands are restricted to those ending in 0 or 5, where both readings
agree. Tests therefore accept implementations using either `str(abs(n))[-1]`
or `n % 10`.

### P108 `count_nums`
Array of integers. A number's digit sum uses its first signed digit as
negative for negative numbers (e.g. `-123` -> `-1 + 2 + 3 = 4`); count
elements with digit sum strictly greater than 0. Zero has sum 0.

### P117 `select_words`
Strings contain only letters and spaces. Words are whitespace-separated
(`str.split()`); consonants are English letters other than `a e i o u`
(case-insensitive; `y` is a consonant). Return words with exactly `n`
consonants in order. `n` is taken as a positive natural number; the empty
string returns `[]`.

### P122 `add_elements`
Non-empty array, `1 <= k <= len(arr)`. "At most two digits" is interpreted as
`abs(x) <= 99` (the sign is not a digit). Non-negative values are the main
coverage. Negative test values are restricted to one-digit magnitudes (e.g.
`-5`) or three-plus digits (e.g. `-123`, `-1000`), where the `abs(x) <= 99` and
`len(str(x)) <= 2` interpretations agree, so either reasonable reading passes.

### P129 `minPath`
`N >= 2`; the grid is a permutation of `1..N*N` in an `N x N` array; `k >= 1`,
and `k` may exceed the number of cells because revisiting is allowed. The
lexicographically minimum path is found greedily: start at value 1 and at each
step move to the neighbor with the smallest value. This greedy rule was also
cross-checked against brute-force enumeration on small grids. Return the list
of values.

### P140 `fix_spaces`
Only literal spaces are transformed. A run of 1 or 2 spaces becomes that many
underscores; a run of 3 or more becomes a single hyphen. Tabs and other
characters are not part of the tested domain and are left alone by the
reference.

### P142 `sum_squares`
0-based indices: indices divisible by 3 are squared; otherwise indices
divisible by 4 are cubed; all others are unchanged; return the sum. This
matches the example giving `-126` for `[-1, -5, 2, -1, -5]`.

### P148 `bf`
Planet names are the eight exact, case-sensitive English names from Mercury to
Neptune. Return the tuple of planets strictly between the two, sorted from the
Sun; same planet or any unknown name (including lower-case names) -> `()`.

### P150 `x_or_y`
Integer `n`. Prime means `n >= 2` with no divisor from 2 through
`floor(sqrt(n))`; return `x` if prime, otherwise `y`. Thus 0, 1 and negatives
return `y`.
