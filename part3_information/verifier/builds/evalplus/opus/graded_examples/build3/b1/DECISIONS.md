# Grader decisions

Files: `verifier.py` (entry point `verify(task_id, code)`), `_grader_harness.py`
(runs in the child process: test inputs, reference implementations, comparison).
`verify_details(task_id, code)` returns the harness verdict with the failing test
(for debugging); `python verifier.py P023 sol.py` prints it.

## How the reference grader was reverse-engineered

The tasks are HumanEval problems, and the graded examples match an EvalPlus-style
("HumanEval+") reference grader on Python 3.12: base tests plus extra generated
inputs, outputs compared with `out == expected` (with a float tolerance), and
4.0 s per call. The examples point to these choices, which the grader copies:

* `find_zero` (P032) is judged with the special oracle `abs(poly(xs, out)) <= 1e-6`.
  Here `xs` is the list object that was passed to the submission, after the call,
  so in-place mutation counts. `poly` is evaluated as in the statement
  (`sum([c * math.pow(x, i) ...])`) with Python 3.12's compensated `sum`. This
  explains why an example whose output equalled the "expected" value still failed:
  under 3.12 `sum`, no float near the root of
  `[9450000, 9, -7, 3, 2, 6, 1, -4, -10, 6, 17, -1]` gets a residual of 1e-6 or
  less (best is 2.3e-3). Under 3.10 `sum` it is exactly 0.0. It also explains why
  a nonsense submission that empties `xs` passes. On Python < 3.12 the harness
  emulates the 3.12 summation.
* Ground truth follows the reference, not an idealized reading of the statement, where
  the examples show a difference: `closest_integer` works on `float(value)`
  (`'-578000000007654321.12345'` → `-578000000007654272`). `filter_integers` drops
  bools. `get_odd_collatz` uses exact integer arithmetic. `is_simple_power` accepts
  negative and zero arguments (`(-2, -2)` → True).
* Inputs used in the examples are included verbatim (e.g. `prime_fib(12)`,
  `intersection([-1000000001, 20], [-1000000001, 20])`, `valid_date('04-02-2-20')`,
  `is_simple_power(82, 1)`, `parse_nested_parens('')`).
* All 60 example submissions get the reference verdict (60/60).

## General rules (all tasks)

* **Isolation.** Each `verify` call writes the code to a fresh temp dir and runs
  `sys.executable _grader_harness.py ...` there in a new session, with
  stdin/stdout/stderr detached. A random token sent over stdin must come back in the
  result file, otherwise FAIL. The parent kills the whole process group when done.
  `verify` never raises; any internal problem gives FAIL.
* **Loading.** The program is `exec`'d in an empty namespace, like the reference, so
  `__name__` resolves to `'builtins'` and `if __name__ == "__main__":` blocks do not
  run. Any exception while loading (SyntaxError, NameError, SystemExit, `input()`
  reading EOF, a failing top-level assert, ...) means FAIL. So does a missing entry
  point. Prose lines left in the code are therefore fatal, as in the reference.
* **Sandbox.** The sandbox mirrors the reference's guard: 4 GiB address-space limit;
  `exit`/`quit`/`help`, destructive `os`/`shutil` functions, `os.fork`,
  `subprocess.Popen` and `os.getcwd`/`chdir` disabled. numpy is imported before the
  guard, as it is in the reference process, so submissions may use numpy. Output
  printed by the submission is discarded. `PYTHONHASHSEED=0`, so verdicts are
  deterministic.
* **Time limits.** 4.0 s wall clock per function call (same as the reference),
  10 s for running the module body, and a 25 s hard limit on the whole child
  process. That 25 s limit also catches code that swallows the timeout or ignores
  SIGALRM. Grading stops at the first failure. A correct submission takes well
  under a second per task.
* **Arguments.** Every call gets a fresh deep copy of its arguments. Expected values
  are computed by trusted reference implementations before the submission is
  loaded.
* **Comparison** (all tasks except P032), the same as the reference:
  `exact = (out == expected)`. If the expected value is a float or a non-empty
  list/tuple of floats, `atol` becomes 1e-6 for the rest of that test group. If not
  exact and `atol != 0`, the output must have exactly the expected type (and length
  for lists/tuples) and satisfy `numpy.allclose(out, exp, rtol=1e-7, atol=atol)`.
  Otherwise the output must be exact. So `15.0` is accepted where `15` is expected
  (as in the reference), but a list is not accepted for a tuple. Base tests and
  extra tests are two groups; each starts with `atol = 0`.
* **Valid inputs.** Only inputs that satisfy the statement's stated preconditions,
  plus the edge cases the reference demonstrably uses. Every task has the original
  HumanEval tests, the inputs from the examples, hand-written edge cases and seeded
  random cases, so the test set is fixed and reproducible.

## Per-task decisions

| Task | Function | Valid inputs / test design | Expected / comparison |
|---|---|---|---|
| P000 | has_close_elements | float (and int) lists, incl. empty, singletons, duplicates, negatives; positive thresholds; exact-representable ties (`[1..5], 1.0` → False); random cases are filtered so no pair distance is within 1e-7 of the threshold | strict `abs(a-b) < threshold` over all pairs |
| P002 | truncate_number | positive floats, incl. `1e-323`, `4.9e-324`, integral floats, 1e20, 1.79e308 | `number % 1.0`; float tolerance as above (type must be float unless equal) |
| P006 | parse_nested_parens | well-formed balanced groups separated by single spaces, plus `''` → `[]`; deep nesting (100); no unbalanced groups and no repeated/leading/trailing spaces (statement does not define them) | canonical depth counter |
| P009 | rolling_max | int lists incl. empty, all-negative, big ints | exact |
| P022 | filter_integers | lists of mixed Python values (str, float, None, list, dict, tuple, set, complex, bytes, nan/inf, big ints) | `type(x) == int`: **bools excluded** (reference) |
| P023 | strlen | any str incl. unicode/emoji, whitespace, 10k chars | `len` |
| P032 | find_zero | 100 HumanEval base polynomials (Random(42), even length, nonzero coeffs) + `[1,2]`, `[-6,11,-6,1]` + the two large-constant degree-11 polynomials from the examples | oracle `abs(poly(xs_after_call, out)) <= 1e-6`, 3.12 `sum`. As in the reference, this makes every honest root finder FAIL on `[9450000, …, 17, -1]`; only submissions that mutate `xs` can pass |
| P039 | prime_fib | n = 1..12 (prime_fib(12) = 99194853094755497 must finish within 4 s, so trial division to sqrt times out) | exact |
| P052 | below_threshold | int/float lists incl. empty (→ True), values equal to t, negatives | `all(x < t)` |
| P063 | fibfib | n = 0..123 (no negatives: an example raising on negatives passed); exponential recursion times out | exact |
| P076 | is_simple_power | ints incl. zero and negatives for both x and n, n ∈ {0, 1, -1}, powers whose float log is inexact (1000/10, 243/3), big powers | `x == n**k` for some integer k ≥ 0 (0**0 = 1, so `(1, 0)` and `(0, 0)` → True; `(82, 1)` → False) |
| P099 | closest_integer | decimal strings (ints, decimals, ±.5 ties, trailing zeros like `"15.50"`, the large example value); no exponent/whitespace/sign-prefix forms | HumanEval canonical solution (float based, ties away from zero); exact (int-valued floats accepted) |
| P102 | choose_num | positive ints only (an example using `range(x, y+1)` passed, so no floats), x > y, x == y, values ≤ 1e5 | canonical |
| P112 | reverse_delete | strings incl. empty s/c, spaces, case | `(s_filtered, is_palindrome)` tuple; list output fails |
| P123 | get_odd_collatz | n = 1..40, classic long ones, and huge n (1e34-1, 10**50+7, 2**100-1) | exact integer Collatz (float division fails the huge cases, as in the reference) |
| P124 | valid_date | any string | strict: length 10, `mm-dd-yyyy` with ASCII digits at fixed positions, month 1..12, day 1..31/30/29 by month (Feb 29 valid in every year), any 4-digit year (tests use 0001..9999 but not 0000). Single-digit fields, extra parts, other separators → False |
| P126 | is_sorted | lists of non-negative ints | False if any value occurs more than twice, else non-decreasing |
| P127 | intersection | pairs (tuples in base tests, lists in the others) with start ≤ end, negatives, lengths up to ~2.1e9 incl. large primes (needs sqrt-bounded primality) | length = `min(ends) - max(starts)`; "YES" iff that length is prime |
| P128 | prod_signs | int lists incl. empty (→ None), zeros, big ints | canonical |
| P135 | can_arrange | lists of distinct ints (may be negative), incl. empty | largest i with `arr[i] < arr[i-1]`, else -1 |

## Known uncertainties

* The reference's extra inputs are unknown beyond the examples. Where the statement
  allows an input but I could not tell whether the reference tests it, I followed
  the statement. Examples: P124 years outside 1900–2099 and Feb 29 of non-leap
  years; P076 zero arguments. Where an input is outside what the statement clearly
  defines, I left it out: unbalanced or multi-space strings in P006; whitespace,
  exponent or huge integer strings in P099.
* Time limits are wall clock, so on a heavily loaded machine a submission close to
  4 s per call could flip.
