# Grader decisions

## General protocol

- `verifier.py` keeps its fixed tests in `test_data.json`, located beside the grader.
- Every submission runs in a fresh subprocess using `sys.executable -I`. The grader writes the source to a temporary file and executes it there; it never runs submission code in the verifier process.
- The subprocess has an isolated minimal environment, no stdin, discarded stdout/stderr, and a 10-second wall-clock timeout. On timeout, the entire process group is killed. A timeout, crash, syntax error, missing target function, failed test, or internal grader error produces `FAIL`.
- Return values must match both the requested value and Python return type. In particular, `bool` is not accepted where an integer result is required, and `list` is not accepted where `P112` requires a tuple.
- Floating-point decimal results are compared with a small tolerance. `P032` is evaluated by substituting the returned number into the polynomial; any finite real root within tolerance is accepted.

## Per-task input and output decisions

- **P000** — Inputs are finite numeric lists with a nonnegative threshold. “Closer than” is strict, so equal distance returns `False`; empty and one-element lists return `False`.
- **P002** — Inputs are finite positive floats. The decimal part is compared numerically and must be returned as a float.
- **P006** — Inputs are strings containing balanced parenthesis groups separated by whitespace. Consecutive/leading/trailing spaces create no groups. Output is the maximum nesting depth per group.
- **P009** — Inputs are integer lists, including the empty list. The returned list is the running maximum.
- **P022** — “Integer” means exactly Python `int`; `bool`, floats, numeric strings, NumPy integers, and other integer-like values are filtered out.
- **P023** — Inputs are strings. Length is measured in Python string/code-point units, including whitespace and Unicode characters.
- **P032** — Valid coefficient lists have even length and a nonzero highest-degree coefficient. Because multiple real roots may exist, the grader accepts any finite returned root with sufficiently small polynomial residual.
- **P039** — `n` is positive. The grader checks the first eight prime Fibonacci numbers, which also discourages the wrong sequence or an accidentally inverted primality test.
- **P052** — “Below” is strict. An empty list is vacuously `True`; equality with the threshold is `False`.
- **P063** — `n` is a nonnegative integer. The test at `n=30` requires an iterative or otherwise efficient implementation.
- **P076** — Inputs are positive integers. `x=1` is a simple power of any positive `n` via exponent zero, `n**1 == n` is accepted, and `n=1` only works for `x=1`.
- **P099** — Inputs are strings parseable as finite decimal numbers. Halfway cases round away from zero; the returned value must be an `int`.
- **P102** — Inputs are positive integers. If `x > y` or the inclusive range contains no even integer, the result is `-1`.
- **P112** — Inputs are strings. Deletion is case-sensitive and returns a `(result_string, palindrome_bool)` tuple.
- **P123** — `n` is a positive integer. The result is the sorted unique odd terms, and `1` is always included.
- **P124** — The required format is exactly `mm-dd-yyyy` with ASCII digits and dashes. February 29 is valid because the statement specifies a 29-day limit for month 2 without imposing a leap-year rule.
- **P126** — Inputs are integer lists. Ascending means nondecreasing, and each value may occur at most twice.
- **P127** — Interval inputs are valid closed integer pairs. Length is `intersection_end - intersection_start`, so a single shared point has length zero and is not prime.
- **P128** — Inputs are integer lists. Empty input returns `None`; any zero makes the signed magnitude sum zero.
- **P135** — Inputs are arrays without duplicate values. The function returns the largest index whose value is strictly less than its immediate predecessor, or `-1`.
