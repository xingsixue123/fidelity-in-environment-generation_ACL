# DECISIONS — grader for tasks P000 … P135

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"`. It never raises (any internal problem → "FAIL").

## How a submission is run

* One fresh subprocess per `verify` call: `sys.executable -I runner.py …`, own temp dir as cwd, own process group
  (killed afterwards, so stray children/threads cannot linger), stdin = /dev/null, `RLIMIT_AS` 4 GiB, `RLIMIT_FSIZE` 32 MiB,
  single-threaded BLAS env vars.
* The submission is `exec`'d with `__name__ == "__solution__"` (so `if __name__ == "__main__":` blocks do not run), after
  stdout/stderr were redirected to /dev/null at fd level (prints, even from C, cannot corrupt the result channel; the
  runner keeps a private dup of the original stdout for its JSON result).
* The child only receives test **inputs** (pickled, a fresh copy for every call, so a function that mutates its argument
  cannot affect later calls). It sends back type-tagged JSON; all expected values and comparisons live in the parent.
* Limits: 5 s for defining the code (import time), per-call alarm (4 s; 3 s for P063; 10 s for P039), whole process wall
  clock 15 s (25 s for P039). Normal correct solutions finish in well under 1 s. Worst case for one `verify` ≈ 25 s.
* No fallbacks that guess: missing/non-callable function, syntax error, exception in any call, timeout, crash, `exit()`,
  non-UTF-8 source → FAIL. Code is used verbatim (no stripping of markdown fences, no pre-imported `typing` names).
* Functions are called positionally with the argument order of the task statement.

## Output comparison (strict types, except where a tolerance is natural)

`bool`, `int`, `str`, `list`, `tuple`, `None` must have exactly the expected type and value (`True` is not accepted for `1`,
`15.0` is not accepted for `15`, a list is not accepted where a tuple is required). numpy scalars are converted to the
python scalar they represent before comparing; numpy arrays are rejected. Float results (P002, P032) are compared with
tolerances (below).

## Per task

All random cases come from fixed seeds, so the grader is deterministic. "Docstring/HumanEval examples" are always included.

* **P000 has_close_elements** — strict `<` ("closer than"): exact-boundary cases with binary-exact floats (`[1.0,1.5],0.5` → False).
  Random lists (0–25 floats, various scales; a close pair is often far apart in index) with the threshold placed 10 %–400 %
  around the minimum gap, and cases whose threshold is within 1e-7 (relative) of the minimum gap are discarded so that
  decimal-vs-binary rounding ambiguity can never decide a verdict. One 2000-element list. Empty / one-element lists → False.
* **P002 truncate_number** — positive floats in [1e-3, 1e5]; compared to `x % 1.0` with absolute tolerance 1e-9 (int or float
  return accepted, bool not). Tiny numbers (< 1e-3, scientific notation) are not tested.
* **P006 parse_nested_parens** — well-formed groups separated by single spaces; no leading/trailing/multiple spaces and no
  empty input string (the statement does not define them). Deep nesting (100) and 500 groups included.
* **P009 rolling_max** — list of ints incl. negatives, empty list → `[]`, big ints, a 3000-element list (quadratic solutions OK).
* **P022 filter_integers** — only `type(v) is int` elements are expected. **`bool` values are never put in the inputs**: the
  statement does not say whether `True` counts as an integer (`isinstance(True,int)`), so both readings pass. Floats like `3.0`,
  numeric strings, None, containers, complex, bytes, inf are in the inputs and must be dropped; order preserved.
* **P023 strlen** — unicode, NUL, newlines, 100 000-char string; must return an `int` equal to `len`.
* **P032 find_zero** — valid inputs: even number of integer coefficients (|a| ≤ 1000) with a non-zero last coefficient
  (⇒ odd degree ⇒ a real root exists). Trailing-zero lists are excluded (they may have no real root). The result must be a
  finite real number `x`; it is checked with *exact* rational arithmetic (`Fraction`) on the original coefficients and accepted if
  any of: |p(x)| ≤ 1e-4 (HumanEval's own tolerance), or |p(x)| ≤ 1e-9·(1+Σ|a_i x^i|) (relative), or p changes sign within
  1e-6·(1+|x|) of x (root accurate to ~6 digits). Roots up to ±1000 are exercised (so a fixed ±100 bracket fails, an expanding
  bracket, a Cauchy-bound bracket or a fixed ±1e4 bracket pass; numpy is not installed in my sandbox so numpy-based solvers were not tried). Each call gets a fresh copy of `xs`.
  Whatever the submission's own `poly` does is irrelevant — the grader never calls it.
* **P039 prime_fib** — n = 1…11 (expected 2, 3, 5, 13, 89, 233, 1597, 28657, 514229, 433494437, 2971215073). Larger n are not
  tested (n=12 is 99194853094755497, needs a real primality test). Per-call limit 10 s: trial division up to √p is fine, `range(2, p)` is not.
* **P052 below_threshold** — strict `<` (element equal to `t` → False), empty list → True, negatives, a 20 000-element list.
* **P063 fibfib** — n = 0…40, 45, 50, 64, 80, 100, 150, 200 with exact big-int results. The statement asks for an *efficient*
  implementation, so exponential recursion (n ≥ 40) times out; memoised recursion up to depth 200 is fine.
* **P076 is_simple_power** — positive ints only (x ≥ 1, n ≥ 1); `x == 1` → True for every n (n⁰), `n == 1` → True only for x == 1.
  Full grid x ∈ 1…130 × n ∈ 1…12, plus large exact powers/neighbours up to 10¹⁸ (catches float-`log` solutions such as
  `log(125,5)`); must return a real `bool`. x ≤ 0, n ≤ 0 and negative bases are not tested (statement undefined).
* **P099 closest_integer** — string input; expected via `Decimal.quantize(ROUND_HALF_UP)` (ties away from zero). Ties like
  `14.5`, `-14.5`, `0.5`, `-0.5`, `1000000.5`, strings with trailing zeros, `-0.0`, 1–3 fractional digits. Must return `int`.
  No `+` signs, whitespace, exponents or huge digit strings.
* **P102 choose_num** — positive ints; −1 if x > y or no even number in range; grid 1…30², plus values up to 10⁶ (range ≤ 10⁶, so
  the linear-scan reference solution is fine). Floats are not tested.
* **P112 reverse_delete** — case-sensitive; result must be a **tuple** `(str, bool)`; empty `c`, empty `s`, empty result → `('', True)`.
* **P123 get_odd_collatz** — n = 1…300 and larger (837799, 2³⁰, 10⁹+7, …); strictly increasing list of ints, `[1]` for n = 1.
* **P124 valid_date** — the **statement** is authoritative, not calendars: Feb may have 29 days in *any* year (`02-29-2001` → True),
  April/June/Sept/Nov 30, others 31. Format is exactly `mm-dd-yyyy` with 2+2+4 ASCII digits and `-` separators.
  Not tested (ambiguous between "int()-parsing" and "strict format" readings): single-digit parts, whitespace, years that are
  not 4 digits, year 0000–0999, non-ASCII digits. Tested: full month × day grid around every boundary (0, 1, 28–32, 99),
  month 0 and 13, wrong separators, missing/extra parts, non-digit characters, empty string, `04-0-2040`, etc.
* **P126 is_sorted** — non-decreasing and no value occurring 3+ times (two copies are fine: `[1,2,2,3,3,4]` → True,
  `[1,2,2,2,3,4]` → False); `[]`/single element → True; non-negative ints; unsorted lists with duplicates; 3000-element lists.
* **P127 intersection** — closed intervals `(a, b)` as tuples, a ≤ b; length = min(b) − max(a) (so `(1,2),(2,3)` → length 0 → "NO");
  "YES" iff length is prime (1 is not prime, disjoint → "NO"); exact strings `"YES"`/`"NO"`. Lengths up to ~10⁶ (trial division).
* **P128 prod_signs** — `None` for `[]` (checked with strict `is None`), zeros give `0`, otherwise sign × Σ|a|; returns `int`.
* **P135 can_arrange** — arrays of distinct ints (incl. negatives); largest i ≥ 1 with `arr[i] < arr[i-1]`, else −1 (also for `[]`
  and one element). Up to 20 000 elements.

## Observations about the reference answers (`ref_A`)

The reference directory path given in the task (`<data>/correct_answers`) does not exist; the files
I used are in `<data>/correct_answers`. Run through this grader,
18 of the 20 pass. **Two are wrong with respect to their task statements and FAIL on purpose**:

* P032: `find_zero([1, 2])` returns 3 (statement/docstring: −0.5) — the "Horner" loop is not a root finder.
* P124: the day table has 29 days for April, so `valid_date('04-30-2020')` is False while the statement says April has up to 30 days.

The grader was written from the task statements, not tuned to the references.

## Self-tests performed

My own correct implementations of all 20 tasks pass (also 8 graders running concurrently); 90 variants written to be wrong: 85 FAIL, and the other 5 turned out on inspection to be correct programs (e.g. `<=` in P135, which is equivalent when there are no duplicates), so PASS is right
(`<=` vs `<`, banker's rounding, float-log power test, missing base cases, wrong types, exponential recursion, fixed-bracket root
finders, April = 29 days, `datetime`-based date validation, …) fail; hostile programs (infinite loop at import and in the function,
bare-`except` loops, `exit`/`os._exit`, `input()`, 10¹¹-byte allocation, infinite recursion, stdout flood, forged result markers on
stdout, closing fd 1, leftover threads / child processes, syntax errors, NUL bytes, missing function) all give the intended verdict.
