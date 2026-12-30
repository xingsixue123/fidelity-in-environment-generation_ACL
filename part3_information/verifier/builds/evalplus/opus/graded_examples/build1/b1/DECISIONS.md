# Grader decisions (batch_1)

Files:

| file | role |
|---|---|
| `verifier.py` | `verify(task_id, code) -> "PASS"/"FAIL"` (also `verify_detailed`, which returns the reason) |
| `_runner.py` | sandbox child, run with `sys.executable`; never imported by the grader |
| `tests.json` | test inputs and expected outputs per task (Python literals, re-parsed with `ast.literal_eval`) |
| `build_tests.py` | the script that generated `tests.json`, including the reference implementations |
| `dev/` | my own checks: `check_examples.py` (the 60 graded examples) and `variants.py` (hand-written right and wrong programs) |

## What the graded examples show about the reference grader

These are the HumanEval tasks, and the reference grader behaves like a HumanEval+ (EvalPlus-style) harness:

* It runs the original HumanEval test inputs plus extra edge-case inputs, for example `truncate_number(1e-323)`, `parse_nested_parens('')`, `prime_fib(12)`, `fibfib(57)`, `is_simple_power(-2, -2)`, `closest_integer('-578000000007654321.12345')`, `get_odd_collatz(9999…9)` and `intersection([-1000000001, 20], …)`.
* Expected values come from *corrected* reference solutions:
  * `bool` is not an integer (P022).
  * `(-2) ** 1 == -2` (P076).
  * Collatz uses exact integer arithmetic (P123).
  * `valid_date` uses a strict format (P124).
* Outputs are compared with `==`. Only float outputs get a tolerance; `find_zero` uses a residual check instead (see P032).
* Each call gets 4.0 s. Grading stops at the first failing call.
* A program that cannot be loaded fails. This covers syntax errors, a stray `python` line, and `List` used without being imported.

## General decisions (all tasks)

* **Isolation.** Each `verify` call starts one child process: `sys.executable _runner.py payload fd`.
  * The child runs in a fresh temp directory, in its own session/process group, with thread-count env vars set to 1 and `PYTHONHASHSEED=0`.
  * Limits: `RLIMIT_AS` 4 GiB, `RLIMIT_FSIZE` 256 MiB, no core dumps.
  * stdin/stdout/stderr (fds 0, 1, 2) point to `/dev/null`, so prints and `input()` are harmless and nothing the program writes can be mistaken for a result.
  * Progress goes over a private pipe: `L` (loaded), `S i` (test i started), `P i` (passed), `F i …` (failed), `X …` (load error), `E` (all passed).
  * The parent decides the verdict and kills the whole process group afterwards.
  * The grader never raises: any internal error gives `FAIL`.
* **Loading.** The code is `exec`'d with `__name__ == "__submission__"`, so `if __name__ == "__main__":` blocks do not run (same as the reference). Module-level code does run.
  * Any exception while loading fails the program: `SyntaxError`, `NameError`, `SystemExit`, a failing module-level `assert`, `MemoryError`, and so on.
  * A missing or non-callable entry point also fails.
* **Calls.** Every call gets freshly parsed argument objects. Any exception, wrong value or timeout is a `FAIL`. Testing stops at the first failure.
* **Comparison.** `bool(out == expected)`, the same as the reference.
  * So `1` vs `True` and `15.0` vs `15` are accepted.
  * A list where a tuple is expected is not accepted, and a numpy array raises and fails.
  * Float-valued tasks (P002) additionally accept a float within `1e-6 + 1e-7*|exp|`.
* **Time limits.**
  * Each call: 4.0 s of child CPU time, measured from `/proc/<pid>/stat` so a busy host does not cause false timeouts. There is also a 12 s wall-clock backstop for sleeping or blocked code.
  * Module-level code: 8 s CPU / 15 s wall.
  * Whole `verify` call: 25 s wall.
  * Correct programs normally finish all tests in well under 1 s.
* **Input domain.** It is what each docstring allows, plus the edge inputs the reference evidently uses. I avoided inputs whose answer is ambiguous under the statement, such as float ties that depend on the rounding method, or duplicates in P135.

## Per-task decisions

| task | function | tests | inputs / expected behaviour | comparison |
|---|---|---|---|---|
| P000 | has_close_elements | 107 | HumanEval tests; `<` is **strict** (distance equal to the threshold → False, e.g. `([1.0,2.0,3.0,4.0,5.0], 1.0)` → False); empty / one-element lists → False; negative numbers; random float lists, with ties of distance ≈ threshold (float noise) excluded; lists of 300 floats | `==` |
| P002 | truncate_number | 68 | positive floats only: 3.5, 1.33, 123.456, 1e-323, 1e-05, whole numbers (→0.0), huge values (1e16, 1.79e308), random magnitudes; expected `x % 1.0` | `==` or float within 1e-6 (+1e-7 rel); output must be a float if not exactly equal |
| P006 | parse_nested_parens | 53 | balanced groups separated by **single** spaces; `''` → `[]`; depth up to 60. Multiple or leading spaces are not tested (statement unclear) | `==` |
| P009 | rolling_max | 54 | `[]` → `[]`; all-negative lists (initialising with 0 is wrong); big ints; one list of 2000 elements | `==` |
| P022 | filter_integers | 52 | mixed lists; result keeps elements with `type(x) is int`, so `True`/`False`, `1.0`, `'1'`, `None`, containers and complex numbers are excluded (as in the reference) | `==` |
| P023 | strlen | 46 | ASCII, whitespace, non-ASCII (`len` counts code points), strings up to 10 000 characters | `==` |
| P032 | find_zero | 103 | see the P032 section below | residual check |
| P039 | prime_fib | 15 | n = 1..12 (the 12th is 99194853094755497, which the reference tests); nothing beyond 12. Plain trial division cannot do n=12 in 4 s | `==` |
| P052 | below_threshold | 60 | **strict** `<`; `([], t)` → True; negative values, a few float elements | `==` |
| P063 | fibfib | 34 | n in 0..100, including 57 (from the reference); naive exponential recursion times out, memoised recursion passes; no negative n | `==` |
| P076 | is_simple_power | 88 | integer x, n, negatives included. True iff `x == n**k` for some integer k ≥ 0: `(1, n)` → True for every n, `(-2,-2)`/`(-8,-2)`/`(4,-2)` → True, `(82,1)` → False, n=0 → x ∈ {0,1}, n=−1 → x ∈ {1,−1}; large exact powers (3**40, 2**64, 10**18), which catch `math.log`-based solutions | `==` |
| P099 | closest_integer | 93 | decimal strings (no exponent notation, no surrounding whitespace); halves round away from zero (`'-6.5'` → −7, `'2.5'` → 3, `'14.50'` → 15). Like the reference, the answer is based on **float** conversion: `'-578000000007654321.12345'` → −578000000007654272 (exact Decimal/Fraction answers fail, as in the reference). Inputs where float-based methods could disagree are excluded | `==` |
| P102 | choose_num | 76 | positive ints up to 10**6; x > y → −1, x == y odd → −1; the range is never so large that a simple loop would time out (the reference accepts loops) | `==` |
| P112 | reverse_delete | 73 | strings (case sensitive, spaces, digits), c may be empty, s may be empty; a **tuple** must be returned | `==` |
| P123 | get_odd_collatz | 53 | n ≥ 1, including 9999999999999999999999999999999999 (from the reference), 2**61−1, 10**20+1; exact integer sequence (float `/` division gives wrong values for big n); sorted list of the odd values, including 1 | `==` |
| P124 | valid_date | 110 | strict `mm-dd-yyyy`: exactly 10 characters, digits at positions 0-1, 3-4, 6-9 and `-` at 2 and 5; month 1-12; days ≤ 31 / 30 / 29 (February 29 is **always** valid, even in non-leap years, as the statement says). So `'4-12-2003'`, `'04-1-2003'`, `'04-02-2-20'`, `'01-04-2022-32-2000'`, `'06/04/2020'`, `''` → False. No leading/trailing whitespace inputs | `==` |
| P126 | is_sorted | 78 | non-negative ints; non-decreasing order is needed and no value may appear more than twice; `[]` → True | `==` |
| P127 | intersection | 67 | tuples or lists, start ≤ end; length = `min(ends) − max(starts)` (so `(1,3),(2,4)` has length 1); prime lengths up to ~1e9 (e.g. 1000000021), so trial division up to √n is needed | `==` |
| P128 | prod_signs | 53 | int lists with zeros and negatives; `[]` → `None` | `==` |
| P135 | can_arrange | 67 | **distinct** ints (the statement promises no duplicates), negatives, `[]` → −1, a descent at index 1 (`[6,0,1,2,3]` → 1) | `==` |

## P032 `find_zero`: deliberately reproducing the reference's residual check

The reference does not compare against an expected root. After the call it checks

    abs(sum([c * math.pow(out, i) for i, c in enumerate(xs)])) <= atol

Two details matter:

* `xs` is the **argument list as it is after the call**. If the submission mutated its argument, the check uses the mutated list.
* `sum` is Python 3.12's built-in (compensated) `sum`.

The graded examples show this directly:

* Submission 1 returned exactly the expected value `17.3124550475086` for `[9450000, 9, -7, 3, 2, 6, 1, -4, -10, 6, 17, -1]` and was **rejected**. On Python 3.12 the residual there is −2.3e-3, and I checked every float within ±60 ulps of the root: none gets below 2.3e-3 for this polynomial.
* Submission 3 returns garbage but empties `xs` with `pop()`. It was **accepted**, because the residual of an empty polynomial is 0.
* Submission 2 was rejected at a residual of 1.3e-3. So atol < 1.3e-3; I use `atol = 1e-6`.

My grader does the same:

* The tests are the two docstring polynomials, the 100 random polynomials of the original HumanEval check (`random.Random(42)`, as in HumanEval), and the two degree-11 polynomials from the reference report.
* The residual is evaluated in the child after the call, on the possibly mutated list, with 3.12 `sum` semantics. On an older interpreter a bit-exact Neumaier emulation is used, so the result does not depend on the Python version.

As a result, practically every submission that leaves `xs` intact is rejected: it cannot pass `[9450000, …, 17, -1]`. Submissions that empty or zero their argument pass. This contradicts the plain reading of the statement. I kept it on purpose, because the task is to reproduce the reference grader's verdicts, and the examples show this behaviour unambiguously.

## Validation

* All 60 graded example submissions get the reference verdict (60/60, under Python 3.12 and also 3.10). For most rejected examples my grader fails on the same call the reference reported.
* `dev/variants.py` has 61 hand-written programs: alternative correct implementations, typical wrong ones, and sandbox abuse (infinite loops, `sleep`, `sys.exit`/`os._exit`, swallowed timeouts, huge allocation, unbounded recursion, syntax errors, missing function, writing fake protocol lines to fd 1). They all get the intended verdict, with one exception: a 6k±1 trial-division `prime_fib` needs ≈3.5 s CPU for n=12 on the development machine, below the 4 s limit, so it passes. Speed-borderline programs like this can go either way depending on machine speed, in the reference grader as well.
