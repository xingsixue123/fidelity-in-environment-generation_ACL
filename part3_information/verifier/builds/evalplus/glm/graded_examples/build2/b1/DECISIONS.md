# Grader decisions

## Runtime and safety

- Every verification writes the submission to a temporary directory and runs it in a fresh `sys.executable -I` subprocess. The grader never imports or executes submission code in its own process.
- A verification uses a 3.0-second subprocess limit. On timeout, the entire child process group is killed. The grader catches all internal exceptions and returns `"FAIL"` rather than raising.
- Submission output and diagnostics are discarded by the runner, so a submission cannot flood the grader's pipes. The child returns a small JSON result object.
- A submitted program must define the task's named function; helper functions and imports are allowed. A crash, missing function, syntax error, timeout, or wrong output on any included test is `"FAIL"`.

## Comparison

- Boolean, string, tuple, list, and `None` results are compared with their documented types. Integer-like results may use standard integral types, but booleans are not accepted as integers. For `P112`, a tuple is required rather than a list.
- Floating-point results are compared within `1e-12` relative or absolute tolerance.
- Submissions are not inspected for particular algorithms.

## Per-task tests

- `P000`: Uses empty lists, separated far-apart floats, and non-adjacent close pairs. "Closer than" is strict (`<`), not `<=`.
- `P002`: Uses positive floats, including subnormals and whole-number floats. The accepted decimal part is the floating-point subtraction result, within tolerance.
- `P006`: Splits only on whitespace; empty input is `[]`, and extra whitespace does not create empty groups.
- `P009`, `P022`, `P023`: Include empty inputs and negative integers. `P022` excludes booleans.
- `P032`: Coefficients are interpreted in the order shown by `poly`. Tests use linear polynomials and odd-degree polynomials with exactly one real root. Roots are checked within `1e-12`. The reference examples show two internally inconsistent P032 verdicts; this grader follows the mathematical polynomial-root task statement for unseen submissions rather than reproducing those anomalies.
- `P039`: Includes the first five prime Fibonacci values and the 20th. Fast primality testing is expected; a 3-second timeout rejects trial division on large candidates.
- `P052`: "Below" is strict (`<`), and an empty list is `True`.
- `P063`: Tests the three base cases and larger iterative cases up to `n=2000`.
- `P076`: Exponent zero is allowed, so `1` is a power of any nonzero base (including `n**0 == 1`). The sign of negative bases is checked.
- `P099`: Uses binary floating-point input conversion, as in the reference examples, and rounds ties away from zero. Very long decimal strings are deliberately chosen so decimal-exact rounding is not accepted.
- `P102`: Inputs are positive integers; reversed ranges return `-1`.
- `P112`: Removes every occurrence of each character in `c`, then checks the resulting string.
- `P123`: Uses integer division and includes a 34-digit positive integer to reject float-based Collatz sequences.
- `P124`: Requires exact `mm-dd-yyyy` format with two-digit month/day and four-digit year. February always allows up to 29 days, as stated; leap years are not considered.
- `P126`: Allows up to two occurrences of a value; three or more are false. Empty and single-element lists are true.
- `P127`: Closed-interval length is `end - start`, including negative endpoints. Primality uses a fast square-root test.
- `P128`: Empty input is `None`; zero makes the sign product zero.
- `P135`: Tests empty and singleton arrays. The largest failing index is found by comparing each element with its immediate predecessor.
