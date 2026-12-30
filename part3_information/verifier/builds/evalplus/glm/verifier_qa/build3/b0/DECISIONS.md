# Grading decisions

## Execution and safety

- `verifier.py` uses one fixed test suite per task. It never generates fresh random tests or reruns cases under multiple seeds, so verdicts are reproducible.
- Each task has at most seven fixed cases, preserving the per-case four-second limit while keeping a worst-case verify call within about 30 seconds.
- Every test case runs in a fresh subprocess with `sys.executable -I`. This also prevents state leakage between calls and isolates each case.
- The complete submitted source is written to a temporary file and executed with `run_name="__main__"`. Nothing is prepended or extracted; Markdown fences or surrounding prose remain invalid Python.
- Top-level definitions, imports, and top-level statements all run. A top-level exception, including `SystemExit`, causes `FAIL`. Output does not itself cause failure.
- Missing functions, syntax errors, crashes, and timeouts cause `FAIL`. Invalid task IDs or non-string source also cause `FAIL`; `verify` catches its own errors and never raises.
- Each case has a wall-clock limit of about 4.1 seconds and a CPU limit of 4 seconds. There is also a 512 MiB address-space limit, a 1 MiB file-size limit, and an output/result cap. A timed-out process group is killed.
- The submission's stdin is `/dev/null`; its stdout and stderr are captured. Submissions may print, but that does not affect the verdict.
- Argument mutation is tolerated: only the value returned by the function is checked.
- The safety controls are best-effort OS/resource limits rather than a full OS sandbox.

## Comparison rules

- Scalar and nested scalar comparisons use Python `==`. Thus `1` and `1.0` compare equal to each other, and `True`/`False` can compare equal to `1`/`0`.
- A returned list must be a list when the expected value is a list, and a returned tuple must be a tuple when the expected value is a tuple. This intentionally rejects list/tuple substitutions, including NumPy arrays where a list is required.
- P021 and P045 use an absolute tolerance of `1e-6` per numeric value. P021 must return a list of matching length. Other numeric outputs are exact by `==`.

## Task-specific decisions

### P001 — `separate_paren_groups`

- Tests balanced inputs only; spaces are ignored.
- `""` is tested and must return `[]`.
- Nesting depth 18 is included.
- Spaces-only input is not tested.

### P003 — `below_zero`

- Starts from balance zero and tests the first crossing.
- Integer magnitude up to `1_000_000_000` is included.
- The required output is truth-compared through Python equality, so `1`/`0` also pass.

### P021 — `rescale_to_unit`

- Inputs have at least two distinct values. No equal-min/max input is tested because the stated linear transform is undefined there.
- Float results use the `1e-6` absolute tolerance.
- A list with about 70 elements is tested.
- NumPy arrays fail because the required output is a list.

### P044 — `change_base`

- Bases are restricted to `2..9`; negative `x` is not tested.
- `change_base(0, base)` is tested and must return `"0"`, not `""`.

### P045 — `triangle_area`

- Uses the literal area formula `a * h / 2`.
- Float output uses the `1e-6` absolute tolerance; exactly equal integers may pass.

### P049 — `modp`

- `p = 1` is tested and `modp(n, 1)` must be `0`.
- Composite and even moduli, including `p = 2`, are tested.
- `n` and `p` are tested near `1.05 * 10**6`. A direct `pow(2, n, p)` or linear loop is acceptable on these fixed sizes.

### P051 — `remove_vowels`

- Only ASCII `a e i o u` and uppercase forms are vowels; `y` and `Y` are retained.
- Tabs, newlines, and carriage returns are preserved. Non-ASCII characters are also preserved.

### P068 — `pluck`

- Zero is an even value.
- The smallest even value and the earliest index are selected.
- List lengths follow the batch bound of about 70.

### P079 — `decimal_to_binary`

- `decimal_to_binary(0)` is tested and must return `"db0db"`.
- Magnitudes up to about `10**31` are tested.

### P087 — `get_row`

- Coordinates must be tuples in a list. Lists such as `[row, column]` fail.
- Rows are ascending; columns within a matching row are descending.
- Empty rows, duplicates, missing values, and ragged grids up to 8 rows by 14 columns are tested.

### P091 — `is_bored`

- A sentence counts only if, after stripping surrounding whitespace, it starts with capital `I` followed immediately by U+0020.
- `is_bored("I") == 0`, lowercase `"i "` does not count, `" I am here"` counts, and `"Hi.I am here"` counts.
- Sentences starting with `"I,"` or `"I'm"` are not tested.

### P097 — `multiply`

- The unit digit is the final decimal digit ignoring the sign: `abs(value) % 10`.
- Thus `multiply(-13, 4)` must return `12`; Python's `-13 % 10` behavior is rejected.
- Magnitudes around `10**10` are tested.

### P108 — `count_nums`

- For a negative number, the first decimal digit is signed and the remaining digits are positive.
- A number counts only when this signed digit sum is strictly greater than zero.
- Magnitudes around `10**85` are tested.

### P117 — `select_words`

- `y` and `Y` count as consonants.
- `n = 0` is tested and returns words with no consonants.
- Words are ordered by appearance; the empty string returns `[]`.

### P122 — `add_elements`

- A sign is not a digit, so membership uses `abs(value) <= 99`.
- Negative values from `-10` through `-99` are tested and included.
- Only the first `k` elements are summed; `k` shorter than the array is tested.

### P129 — `minPath`

- Grid sizes are `2..5`, and `k` goes up to 25.
- The reference uses a lexicographic dynamic search: select the globally smallest first cell, then the smallest reachable next value at every step. This is polynomial on these sizes.
- Exhaustive enumeration of all `4**k` paths is expected to time out and fail.

### P140 — `fix_spaces`

- Only U+0020 is a space.
- One- or two-space runs become underscores; runs of three or more spaces become one hyphen.
- Tabs, newlines, carriage returns, and Chinese characters are preserved.

### P142 — `sum_squares`

- The index rules are literal: square indices divisible by 3; cube indices divisible by 4 but not by 3; otherwise leave unchanged.
- Integer arithmetic is expected. Large values are included so precision-losing float implementations fail.
- Empty input returns `0`.

### P148 — `bf`

- Planet names are compared exactly and case-sensitively.
- Lowercase or space-padded planet names are not tested.
- Invalid names such as `"Pluto"`, `""`, and misspellings return `()`.
- When both arguments name the same valid planet, the exclusive between-range is `()`.

### P150 — `x_or_y`

- Values `n <= 0` are valid and return `y`; `n` as low as `-101` is tested.
- Positive non-primes and primes are tested, with `n` up to `7921`.
