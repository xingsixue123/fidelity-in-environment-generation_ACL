# DECISIONS

Deliverables in this directory

| file | purpose |
|---|---|
| `verifier.py` | `verify(task_id, code) -> "PASS" \| "FAIL"` (plus `verify_detail` -> `(verdict, reason)` for debugging) |
| `tests.json` | test inputs and precomputed expected outputs for all 20 tasks (read by `verifier.py` at grading time) |
| `gen_tests.py` | deterministic generator for `tests.json` (reference implementations, cross-checks against brute force) |
| `selftests.py` | 207 hand-written correct / wrong submissions with expected verdicts (`python3 selftests.py`, ~10 s) |

Developed and tested on Python 3.10 without numpy (the target is 3.12 + numpy); `verifier.py` uses only the standard
library, so nothing in it depends on numpy.  numpy-scalar handling was tested with a stub `numpy` package.

## 1. How a submission is run (all tasks)

* The submission text is run **exactly as submitted** (no fence stripping, no prose stripping, no inserted imports,
  no body-only completion).  Markdown fences/prose -> syntax error -> FAIL.  A missing `from typing import List`
  that is actually needed by an annotation -> `NameError` at definition time -> FAIL; if the missing name is never
  evaluated the program is fine.
* One fresh child process per `verify` call: `sys.executable -X utf8 [-P] -c <harness>`, stdin/stdout/stderr are
  `/dev/null`, cwd is a private temp dir that is deleted afterwards, own session/process group which is `SIGKILL`ed at
  the end (also kills stray grandchildren).  `PYTHONHASHSEED=0`, BLAS threads = 1, `HOME`/`TMPDIR` = the temp dir.
* The program is executed as a module named `submission` (`__name__ == "submission"`), so **an
  `if __name__ == "__main__":` block does not run** (decision for Q6): leftover self-tests / `input()` there neither
  help nor hurt; module-level code does run (a module-level `input()`, `sys.exit()`, endless loop... -> FAIL).
* After the program ran, whatever is bound to the task's function name in the module namespace must be callable and
  is called (so `strlen = len` works; last binding wins).  Anything else -> FAIL.
* All test inputs of a task are fed to that one process in a fixed order (documented examples first, edge cases,
  random cases, expensive cases last).  Each call gets a **fresh deep copy** of the inputs; mutating the input is not
  checked (Q24).  `random.seed(i)` (and `numpy.random.seed(i)` if numpy was imported) is called before test `i`, so
  random-using submissions are reproducible.  Globals/caches survive between calls (as in a normal program).
* **First wrong answer / exception / timeout -> FAIL immediately**; PASS needs every input right.
* The child never sees expected outputs.  It sends each returned value back over a private pipe in a tagged JSON
  encoding; the parent compares.  (The child runs as the same OS user, so this is protection against accidents only,
  not against a determined attacker who goes looking for `tests.json` on disk -- Q7: no sandbox/containers.)
* Limits:  **4.0 s per test input** (= max(4 s, 4 x reference time); every reference call takes ms; checked by a
  SIGALRM in the child *and* by the elapsed time the child reports, so a swallowed alarm still counts as a timeout; a
  hard parent-side kill at 4 s + 2 s catches code that cannot be interrupted, e.g. a long C-level call); **8 s** for
  the module-level code; **25 s** wall clock cap per `verify` call (never reached by a passing program, a hanging one
  is killed after <= 8 s); `RLIMIT_AS` 4 GiB, no core files, files <= 64 MiB.  No process-count limit.  **No retry**
  after a timeout (Q8).  A correct program needs ~0.1-0.3 s for a whole task.
* Recursion limit is left at Python's default; the harness calls the function from stack depth 3, so about 997
  levels of user recursion are available (Collatz with n ~ 1e34 needs ~962).  `RecursionError` is an exception -> FAIL.
* Reproducibility (Q26): fixed test order, fixed hash seed, fixed RNG seeds, no repeats.  A truly nondeterministic
  submission is judged by one run.
* `verify` never raises: unknown task id, non-str code (bytes are UTF-8 decoded), code > 2 M chars, NUL bytes, lone
  surrogates, missing `tests.json`, any internal error -> `"FAIL"`.  Task ids are stripped and upper-cased.

## 2. Comparison rules

Expected and returned values use one encoding: `None`, `bool`, `int`, `float`, `str`, `list`, `tuple`.

* **Scalars: plain Python `==`** (exact rational comparison for int/float/bool/Fraction/Decimal/numpy scalars):
  `15.0` passes for `15`, `1`/`0` for `True`/`False`, `numpy.int64` for `int`.  `nan` never matches.  A string never
  equals a number, `None` only matches `None`.
* **Containers must match exactly in type and length**: `list` vs `tuple` is a mismatch both ways; generators,
  `filter`/`map` objects, `numpy.ndarray`, sets, dicts, list/str subclasses never match (returned list must be a real
  `list`).  Elements are compared recursively with the scalar rule.  `prod_signs([])` must return exactly `None`.
* Two tasks are not compared by equality: **P002** passes if the result is a finite real number within **1e-6**
  (absolute) of `x - int(x)`; **P032** passes if the result is a finite real number `x` with
  `abs(poly(xs, x)) <= 1e-4` where `poly` is the stub's `poly` (`sum(coeff * math.pow(x, i) ...)`, re-implemented in
  the grader -- the submission is *not* given `poly`); `OverflowError` -> FAIL; if all coefficients are 0 any finite
  number passes.

## 3. Per-task decisions

For every task: *valid inputs*, *expected semantics*, *what the tests contain*.  "Count" = number of test inputs.

**P000 has_close_elements** (403).  Valid: list of floats (0-40 items, incl. empty, single, duplicates, negatives),
float threshold > 0.  True iff some pair (distinct positions) has `abs(a - b) < threshold` with ordinary float
subtraction (strict).  Tests: docstring, exact boundary (`([1,2,3,4,5], 1.0)` -> False), float-rounding cases
(`3.0-2.9` vs `0.1`, `0.5-0.1` vs `0.4`, `0.3-0.2` vs `0.1`), for random lists the threshold set to the exact minimum float
difference (False) and its `nextafter` (True).  `<=`, Decimal/Fraction comparison, "adjacent in input order" fail.

**P002 truncate_number** (93).  Valid: positive floats up to ~2.9e9, incl. integer-valued (1.0, 1e9 -> 0.0) and tiny
ones whose `str()` has an exponent (5e-324, 1e-323, 1e-300, 1e-13, ...; expected = the number itself).  Tolerance 1e-6
(see 2).  String-splitting solutions die on the exponent notation; `round(.., 2)` fails.

**P006 parse_nested_parens** (59).  Valid: `''` (-> `[]`, not `[0]`) or balanced groups separated by single spaces,
<= 250 chars, depth up to 40.  Result: real `list` of ints.  Nothing else (extra spaces) is tested.

**P009 rolling_max** (58).  Valid: list of ints (0-40 items, empty -> `[]`, negatives, huge ints up to 1e30).  Result
must be a real `list`.

**P022 filter_integers** (64).  Valid: any list of JSON-like values (ints incl. negative/huge, floats incl.
integer-valued like `3.0`, bools, None, str, nested lists, dicts).  Keep exactly the elements whose type is `int`:
`True/False` dropped, `3.0` dropped, ints inside nested lists not extracted.  Result must be a real `list`.

**P023 strlen** (56).  Valid: any str incl. empty, whitespace, NUL, accented/CJK text, astral emoji, 300 chars.
Expected = `len()` in code points (not UTF-8 bytes).

**P032 find_zero** (101).  Valid: even-length (2..20) lists of **integers** (|c| <= 1.58e9, 43 of 101 have a
coefficient > 1000, ~half have several real roots), incl. lists whose top coefficients are 0 (20 cases, some with an
even effective degree, e.g. `[3, -5, 2, 0]`), plus `[0, 0]` and eight zeros.  Pass criterion in section 2.
Constraints I put on the generated polynomials so that a correct double-precision solver can always pass: every real
root is a sign change (no touching roots like `x^2`), a textbook symmetric-doubling bracket + bisection finds a root,
that solver's residual is <= 2e-5, and the residual of the stub `poly` is <= 2e-5 for the correctly rounded value of
*every* real root and its 4 neighbouring doubles on each side.  Consequences (all intended): the classic
`while end - begin > 1e-10` bisection fails (root accuracy, or an endless loop for roots > 5e5); solvers that assume
the signs at +-R differ (odd degree) fail on the even-effective-degree cases; dividing by `xs[-1]` fails; relying on
the stub's `poly` without defining it -> `NameError` -> FAIL.

**P039 prime_fib** (12).  n = 1..12 (12th is 99194853094755497, F83).  Needs a fast primality test: trial division
up to p fails from n = 10, up to sqrt(p) fails at n = 12 (4 s limit).

**P052 below_threshold** (64).  Valid: list of ints (0-40 items), int t (also negative).  `all(x < t)`; element == t is
not below; empty list -> True (t = 5, 0, -1 tested).

**P063 fibfib** (41).  n = 0..102 (0, 1, 2 are base cases; values up to ~1e29, exact ints).  Plain exponential
recursion times out; memoised recursion / loops pass.

**P076 is_simple_power** (308).  Valid: integers of any sign, |x|, |n| <= ~4.7e21.  True iff `x == n**k` for some
integer k >= 0 (so x == 1 is always True; `(0,0)` True via 0**1; `(0,2)` False; `(1,0)` True; `(-1,0)` False;
`(16,-2)` True; `(-2,-2)` True; `(-8,2)` False; `(3,1)` False; `(1,-1)` True).  The reference was cross-checked
against brute force over x in -70..129, n in -12..12.  Tests include powers/non-powers around 2**53, 3**33, 10**21,
2**72 and (125,5), (243,3).  Float-log solutions, and loops over the value, fail; the original HumanEval reference
(`power < x` loop) fails on `(0,0)`.

**P099 closest_integer** (205).  Valid: strings accepted by `float()` of the forms `-?digits(.digits?)?`, `-?.digits`,
leading/trailing zeros, `-0`, long digit strings; no `+`, exponent or whitespace.  Expected = round half away from zero
of `float(value)` (computed exactly on the float), as an int.  Ties (`14.5`, `-14.5`, `2.5`, ...) are tested, so
banker's `round()` fails.  7 numbers beyond 2**53 (e.g. `'39456789009000000001'` -> 39456789008999997440): exact
Decimal arithmetic FAILS, float-based passes.  I deliberately did not add inputs where common float tricks
(`floor(x + 0.5)`) misbehave (e.g. 0.49999999999999994) since the task statement does not ask for that.

**P102 choose_num** (92).  Valid: positive ints up to 1000001 (spans up to 12000, x > y included).  Largest even in
[x, y], else -1.

**P112 reverse_delete** (139).  Valid: any strings (s up to 300 chars, c possibly empty, s possibly empty).
Result must be a real **tuple** `(str, bool)`; `[..]` fails.  Empty result is a palindrome (True).

**P123 get_odd_collatz** (90).  Valid: positive ints up to ~1e34 (n = 1 -> `[1]`; n = 5 -> `[1, 5]`).  Exact integer
arithmetic required (`n / 2` breaks above 2**53).  The longest test has 961 Collatz steps; a one-frame-per-step
recursion passes, a two-frames-per-step recursion hits `RecursionError` -> FAIL.  Result: sorted real `list`.

**P124 valid_date** (207).  Strict `mm-dd-yyyy`: length 10, `-` at index 2 and 5, ASCII digits elsewhere, month 1..12,
day 1..31/30/29 by month (Feb 29 valid in every year), year value unchecked (`0000` fine).  One-digit parts, short/long
years, other separators, any surrounding whitespace incl. trailing `\n`, empty string -> False.  (`datetime.strptime`,
`.strip()`, `int()` splitting and `re.match(..$)` all fail.)  Non-ASCII digits are not tested.

**P126 is_sorted** (84).  Valid: lists of non-negative ints (0-40 items, empty -> True).  True iff non-decreasing and no
value occurs more than twice (`[1,2,2,3,3,4]` True, `[1,2,2,2,3,4]` False, `[1,1,1]` False, `[2,2]` True).

**P127 intersection** (118).  Valid: two 2-element **lists** of ints with start <= end (negatives allowed).  length =
`min(ends) - max(starts)`; "YES" iff length >= 2 and prime, else "NO" (also for disjoint, length 0 and 1).  Lengths up
to ~1.1e9 with large primes (1000000007, 1073741789 ...), squares of primes (4, 9, 25, 32749**2) and composites near
them.  Linear primality scans time out; `range(2, int(sqrt(n)))` off-by-one fails on squares.

**P128 prod_signs** (72).  Valid: lists of ints (0-40 items, zeros, negatives, huge).  `[]` -> exactly `None`; any 0 ->
0; else sign-product x sum of magnitudes.

**P135 can_arrange** (72).  Valid: lists of distinct ints (incl. negative, empty -> -1).  Largest i >= 1 with
`arr[i] < arr[i-1]`, else -1.

## 4. Things I was unsure about / judgement calls

* `__main__` block is skipped (see 1).  If a submission only defines its function inside that block it FAILs.
* Even-effective-degree polynomials with a trailing 0 in P032: included because of the owner's remark that solutions
  must not assume odd degree; I only kept those where a textbook symmetric-doubling bisection can bracket a root.
* P076 edge `(n = +-1)`: only `(1,-1)`, `(-1,1)`, `(x,1)` are tested, not `(-1,-1)` (mathematically True).
* A submission that returns a value of an exotic scalar type (`Fraction`, `Decimal`, numpy scalar) is compared by
  value; any other object (generator, ndarray, set, dict, custom class) never matches.
* No memory/process cap beyond `RLIMIT_AS`; no protection against a malicious submission that hunts for `tests.json`.
