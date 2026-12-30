# Grader decisions

## Public interface and execution model

- `verifier.py` exposes `verify(task_id: str, code: str) -> "PASS" | "FAIL"`.
- The submitted source is written to a temporary file and compiled/executed exactly as submitted. Nothing is
  prepended or extracted. Markdown fences/prose, syntax errors, missing imports, top-level exceptions, and missing
  functions all FAIL.
- The submission executes with `__name__ == "__main__"`, `__file__` set to the temporary submission file, and
  `sys.argv == [submission_path]`. Therefore an `if __name__ == "__main__":` block runs and any exception from it is a
  FAIL. This follows the "whole program text runs" rule as closely as possible.
- A verify call uses one resource-limited child Python process. The top-level program runs once, then all fixed test
  calls run sequentially in that process. State can therefore persist between calls; inputs themselves are never
  reused between calls. Mutation of an input argument is tolerated because only the returned value is compared.
- The child is a separate process (`sys.executable`) in a fresh temporary working directory and a new session. Its
  stdout/stderr are discarded. It runs with a 4 GiB address-space limit, a 32 MiB file-size limit, a 128-open-file
  limit, a 30 s CPU limit, and a core dump disabled. The parent enforces a 28 s wall-clock budget for the whole verify
  call. Each top-level execution and each individual function call gets a 4.0 s alarm. A timeout, crash, signal, or
  malformed result is a FAIL.
- The child receives only test inputs, never expected outputs. Results are returned as safe JSON values and compared
  in the trusted parent process.
- Tests are fixed literals/comprehensions in `verifier.py`; there is no random test generation and no repeated run
  under a different hash seed. `PYTHONHASHSEED` is fixed to `0` for the child.

## Result comparison

- For ordinary tasks, the returned value is compared with Python `==`. Thus `1` may satisfy an expected `True`, `0`
  may satisfy `False`, and `6.0` may satisfy `6` if the comparison is exact.
- Lists, tuples, and other structures retain their type. A list does not equal a tuple, so list-valued coordinates in
  P087, a list instead of a tuple in P148, or a tuple instead of a list in P021 FAIL.
- Plain Python `None`, `bool`, `int`, `float`, `str`, `list`, and `tuple` results are supported. Numeric scalar
  subclasses registered as `numbers.Integral` or `numbers.Real` (for example NumPy numeric scalars) are normalized
  to `int`/`float`; this matches Python's numeric equality behavior. Unsupported objects, including NumPy arrays and
  arbitrary class instances, FAIL.
- P021 uses absolute tolerance `1e-6` on each element and requires a list of the correct length. P045 uses absolute
  tolerance `1e-6`. All other comparisons are exact `==` comparisons.
- Output size is capped. Oversized, recursive, or otherwise unencodable results FAIL.

## Per-task tests and interpretations

### P001 `separate_paren_groups`
- Remove only ASCII spaces, then split balanced top-level parenthesis groups.
- Test empty input (must return `[]`), single/nested groups, multiple groups, spaces around and inside groups, and
  nesting depth 18.

### P003 `below_zero`
- Track the running balance and return true as soon as it is strictly below zero.
- Test empty and ordinary inputs, exact return to zero (not below), negatives at the start, large positive/negative
  values up to `1e9`, and both `False` and `True` results. Truthiness is not used as a substitute for the stated
  return values, but Python `==` permits `1`/`0` for `True`/`False`.

### P021 `rescale_to_unit`
- Reference is `(x - min) / (max - min)` for a list of at least two values.
- Test positive, negative, mixed, fractional, very small, large, and 70-element lists. Degenerate all-equal lists are
  not tested. P021 requires a list and compares every element with absolute tolerance `1e-6`; exact 0/1 endpoints are
  not required.

### P044 `change_base`
- Test bases 2 through 9 as applicable, including representative positive values and every important zero case.
- `change_base(0, b)` is tested and must return `"0"`; `""` FAILs. Negative `x` is not tested.

### P045 `triangle_area`
- Reference is `a * h / 2`.
- Test integer and fractional positive dimensions, a zero dimension, and one decimal case. Compare numerically with
  absolute tolerance `1e-6`.

### P049 `modp`
- Reference is `2**n mod p`; Python `pow(2, n, p)` semantics are used for the expected value.
- Test ordinary inputs, `n = 0`, even and composite `p`, `p = 1`, and large values around `n, p = 1.05e6`.
- `modp(n, 1)` is expected to be 0 for every tested `n`, including `n = 0`.

### P051 `remove_vowels`
- Remove exactly ASCII `aeiouAEIOU`. `y` and `Y` are kept. Spaces, punctuation, tabs, newlines, and carriage returns
  are preserved. Empty, lowercase, uppercase, mixed, and y-containing inputs are tested.

### P068 `pluck`
- Return `[smallest_even_value, first_index]`, or `[]` if there is no even value.
- Test empty input (despite the docstring's separate length constraint), all-odd lists, zeros and duplicates, large
  values, and a 70-element list. The result must be a list, not a tuple.

### P079 `decimal_to_binary`
- Return `"db" + binary_digits + "db"`.
- Test zero (`"db0db"` is required), small values, examples, powers of two, and values up to about `1e31`.

### P087 `get_row`
- Return a list of `(row, column)` tuples, sorted by row ascending and then column descending.
- Test empty and irregular matrices, absent values, negative search values, duplicates, all-zero 8x14 input, and a
  fixed 8x14 matrix. Tuples are required; nested lists FAIL.

### P091 `is_bored`
- Split on `.`, `?`, and `!`; strip each sentence; count it only if the stripped sentence starts with capital `I`
  followed by an ASCII space.
- Test the examples, empty input, just `"I"` (does not count), lowercase `i ` (does not count), leading whitespace,
  delimiters without following spaces, tabs/newlines around sentences, multiple sentences, and trailing delimiters.
- Sentences beginning with `I,` or `I'm` are deliberately not tested.

### P097 `multiply`
- Unit digit is the decimal last digit of the absolute value. Reference is `(abs(a) % 10) * (abs(b) % 10)`.
- Test the examples, zero digits, positive values up to about `1e10`, and many negative cases, especially
  `multiply(-13, 4) == 12`.

### P108 `count_nums`
- Sum ordinary digits for nonnegative numbers. For a negative number, the first signed digit is negative (for
  example, `-123` has signed-digit sum `-1 + 2 + 3 = 4`). Count values whose signed-digit sum is strictly positive.
- Test empty, the examples, zeros, negative numbers with zero and positive signed-digit sums, and magnitudes around
  `1e85`.

### P117 `select_words`
- Words are obtained with ordinary whitespace tokenization (`str.split()`), so repeated/leading/trailing spaces do
  not create empty words. A word contains the letters other than ASCII `aeiouAEIOU`; `y` and `Y` are consonants.
- Test the examples, empty string, `n = 0`, repeated spaces, vowel-only words, uppercase letters, and `y`/`Y`.
- `n` is a nonnegative natural number; negative `n` is not tested.

### P122 `add_elements`
- A value has at most two decimal digits when `abs(value) < 100`; the sign is not a digit. Sum such values among the
  first `k` entries.
- Test the examples, boundaries `99/100/-99/-100`, zero, one-digit negatives, many values in `-10..-99`, large
  values, several partial `k` values, and a 70-element list.

### P129 `minPath`
- Test valid `N x N` grids with `N` from 2 through 5, each containing a permutation of `1..N*N`, and `k` values from
  1 through 25.
- The expected path is built greedily: start at the unique minimum cell, then repeatedly move to the neighboring cell
  with the smallest value. This is correct for lexicographic minimization because every walk is allowed to revisit
  cells and can always be extended to the required length. Exhaustive enumeration is neither needed nor viable for
  the tested `k` values.

### P140 `fix_spaces`
- Only ASCII space is transformed. A run of one space becomes `_`, a run of two becomes `__`, and a run of three or
  more becomes a single `-`. Tabs, newlines, carriage returns, and non-ASCII text are preserved.
- Test empty input, runs of 1/2/3/4 spaces, the examples, mixed tabs/newlines, and Chinese characters next to space
  runs.

### P142 `sum_squares`
- For index `i`: square when `i % 3 == 0`; otherwise cube when `i % 4 == 0`; otherwise keep the value. Index 0 is a
  multiple of both, so the statement's "4 and not 3" clause means it is squared, not cubed. Return the exact integer
  sum.
- Test empty input, the examples including `[-1, -5, 2, -1, -5] -> -126`, a 70-element list, and values up to
  `3e9`. Large exact integer tests make float-based accumulation FAIL when it loses precision.

### P148 `bf`
- Planet names are exactly the eight capitalized names in solar order. Invalid names return `()`; the two endpoints
  themselves are excluded. Reversed endpoint order is allowed.
- Test all statement examples, same-planet pairs, adjacent planets, reversed order, and invalid names such as
  `"Pluto"`, `""`, and misspellings. Lowercase or space-padded names are not tested.
- The result must be a tuple; a list FAILS.

### P150 `x_or_y`
- Return `x` exactly when `n` is prime, otherwise `y`. Values `n <= 0` and `n = 1` are not prime and must return
  `y`.
- Test primes (`2`, `3`, `5`, `89`, `97`, `997`, `1009`, `7919`), composites, even numbers, squares, `n = 1`,
  `n = 0`, negatives down to `-101`, and the upper-bound-like cases `7920` and `7921`.
