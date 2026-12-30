# Grader decisions

## Runtime and comparison

- `verify(task_id, code)` returns `"PASS"` only when every fixed test for that task passes. Unknown task ids, non-string input, syntax/load errors, exceptions, wrong types/values, and timeouts all return `"FAIL"`.
- Each submission is compiled and called in a fresh Python subprocess created with `sys.executable`. Submission output is discarded. The child has a 10-second SIGALRM limit and the parent imposes a 13-second process limit, so a call remains well below the requested 30-second ceiling.
- Results are passed back through a temporary JSON file rather than trusting submitted output. Numeric expectations use a tight tolerance (`1e-12` relative/absolute for floats) and accept NumPy numeric scalars. Integer, list, tuple, string, and boolean types are otherwise checked without coercing list/tuple or integer/float types.
- Tests use deterministic inputs within each statement's stated domain. The task files and provided example verdicts were the only source material.

## Task-specific choices

- **P001**: Treat runs between balanced parentheses as top-level groups; ignore spaces (including an empty/all-space string, which returns `[]`).
- **P003**: Return `True` only when the running balance is strictly below zero.
- **P021**: Require the normalized linear transform with no rounding; do not test the undefined all-equal-value case.
- **P044**: Use bases `2` through `9`; represent zero as the string `"0"`.
- **P045**: Compare the raw triangle area `a*h/2`; reject rounded results.
- **P049**: Evaluate integer modular exponentiation for nonnegative exponents and positive modulus, including `p == 1` where the result is `0`.
- **P051**: Remove only the five English vowels in either case; retain `Y`/`y`.
- **P068**: Include the empty array case; choose the smallest even value and, among equal values, the earliest index.
- **P079**: Use minimal binary representation with no zero-padding, wrapped in `db` on both sides.
- **P087**: Accept ragged nested lists and return actual tuples; rows ascend and columns descend.
- **P091**: Split only on `.`, `?`, and `!`; count a sentence whose first whitespace-stripped word is `I` followed by another word. In particular, a lone `I` sentence counts as zero, matching the reference example.
- **P097**: Interpret the unit digit of a signed integer as its final decimal digit after taking the absolute value.
- **P108**: For a negative number, make the first decimal digit negative and the remaining digits positive; count only signed digit sums strictly greater than zero.
- **P117**: Split words on whitespace and count English consonants, including `y`. Test zero and positive `n`, and reject code that preserves empty tokens between multiple spaces.
- **P122**: Consider only the first `k` entries and include values with absolute value less than `100`; `100` and `-100` have three digits and are excluded.
- **P129**: Compute the lexicographically minimum path by starting at value `1` and repeatedly choosing the lowest-valued edge neighbor. Test square grids with distinct values and several path lengths.
- **P140**: Replace a run of three or more spaces by one `-`; other individual spaces become `_`. Thus exactly two adjacent spaces become two underscores.
- **P142**: Apply squaring when the zero-based index is divisible by 3, otherwise cubing when it is divisible by 4, and otherwise leave the value unchanged.
- **P148**: Use exact case-sensitive planet names, return a real tuple, exclude both endpoints, order from Mercury outward, and return an empty tuple for invalid or identical endpoints.
- **P150**: Treat integers below 2 (including negatives, zero, and one) as non-prime; return the supplied `x`/`y` objects unchanged.
