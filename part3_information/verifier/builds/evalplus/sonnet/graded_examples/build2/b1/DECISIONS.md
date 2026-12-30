# DECISIONS for `verifier.py`

## Mechanics (all tasks)

* `verify(task_id, code)` writes the code to a temp dir and starts a **fresh subprocess**
  (`sys.executable verifier.py --child ...`, own session, stdin/stdout/stderr = /dev/null, 4 GiB address-space
  limit, single-threaded BLAS env). The submission is never executed in the grader process.
  The child compiles + `exec`s the code in an empty namespace with `__name__ = "submission"`
  (so `if __name__ == "__main__":` blocks do not run; top-level prints are harmless). Nothing is injected into
  the namespace: a program that uses `List` without importing it is a FAIL (the reference does this too).
* The expected values are computed by my own reference implementations (inside `verifier.py`) *before*
  the submission is loaded. Inputs are deep-copied per call. All tests are deterministic (fixed seeds).
* Limits: **4 s per call** (same as the reference), 5 s for loading the program, 20 s wall clock for the whole
  child (parent kills the process group). A correct solution needs well under 1 s in total.
  Per-call time-outs use `SIGALRM`; a submission that swallows it is still killed by the wall-clock limit.
* PASS only if the child writes a verdict file containing a random token. Any crash, `sys.exit`, `os._exit`,
  syntax error, missing/non-callable function, exception, wrong value, time-out or grader-side error => FAIL.
  `verify` never raises.
* Output comparison: plain `==` semantics like the reference (e.g. `5.0 == 5` is accepted, as seen in
  the reference verdict for P123 sub 1 which only failed on huge inputs), plus sanity on the container type
  (a `list` is not accepted where a `tuple` is expected and vice versa, `None` must be `None`, a bool/str/list
  result must not be a different kind of object). Floats (P002) use `abs(diff) <= 1e-9 + 1e-9*|exp|`.
* I validated the grader on the 60 graded example submissions (all 60 verdicts reproduced, in most
  cases even the same "first failing call"), on ~25 correct programs of my own (different styles) and ~40
  deliberately wrong ones, and on robustness cases (syntax error, infinite loop, bare-except loop, `exit`,
  `os._exit`, `input()`, print floods, memory hog, fork).

## Per task

Valid inputs are those the docstring allows; where the docstring is ambiguous I **did not test** the ambiguous
input (listed as "not tested"). Where the examples show a reference choice I followed it.

* **P000 has_close_elements** – strict `<` (`[1,2,3,4,5], 1.0 -> False`, the reference's choice). Empty/1-element
  lists -> False, threshold 0 and negative thresholds, duplicates, ints and floats, lists up to 1000 elements.
  Random tests use binary-exact floats so that every correct formula agrees at the boundary.
* **P002 truncate_number** – positive floats only (no ints, no 0). Expected = `fmod(x, 1.0)` (exact). Includes
  `1e-323`, `5e-324` (string-splitting solutions crash), huge floats (`1e22`, `1e300`, `1e15+0.3`; solutions that
  work on `str(x)` fail), random floats. Tolerance 1e-9 abs + 1e-9 rel.
* **P006 parse_nested_parens** – groups are separated by whitespace; empty tokens are not groups (`'' -> []`,
  also leading/trailing/double spaces). Only balanced groups.
* **P009 rolling_max** – ints, negatives, `[]` -> `[]`, big ints, lists up to 2000 elements.
* **P022 filter_integers** – **bools are not integers** (reference verdict: `isinstance(x, int)` fails on
  `[True, False, None, 0, -10, ...]`). Floats like `2.0`, strings, nested containers, complex, bytes excluded.
* **P023 strlen** – `len` in code points; empty, unicode, NUL, 100k characters.
* **P032 find_zero** – even-length coefficient lists whose last coefficient is non-zero (HumanEval-style random
  polynomials, a few with zero coefficients, plus badly conditioned ones with constant term ~1e7).
  Oracle: `abs(poly(xs, out)) <= 1e-6` with `poly` evaluated **exactly** (Fractions), where `xs` is **the very list
  object handed to the submission, inspected after the call**.
  This is inferred from the reference verdicts, and it is *deliberately* faithful to them rather than "ideal":
  - the example that empties its input (`xs.reverse(); xs.pop()...`, returns garbage) is accepted by the
    reference, which is only explained by an oracle that reads the mutated list -> I reproduce that;
  - a 1e-10-tolerance bisection fails on `[9450000, 9, -7, 3, 2, 8, 2, -4, -10, 6, 5, -1]` (residual 1.3e-3);
  - a very precise 200-step bisection is **rejected** by the reference on
    `[9450000, 9, -7, 3, 2, 6, 1, -4, -10, 6, 17, -1]` although it returns the correctly rounded root (the slope
    there is 2.4e12, so no double has |poly| < 1e-6; the reference's pass/fail on this input is float-noise
    dependent). I kept this input, so **no honest solver passes P032**, only submissions whose argument ends up
    destroyed/emptied. This is a known, intentional divergence from mathematical correctness (documented
    here because a "fair" grader would accept the precise bisection).
  - the other badly conditioned inputs in my list (screened with `_well_posed`) are passable by an exact solver.
* **P039 prime_fib** – n = 1..13 (13th term has 28 digits), so trial-division solutions time out at n = 12 as in the
  reference; Miller-Rabin solutions pass.
* **P052 below_threshold** – strict `<` (`[5], 5 -> False`); empty list -> True; ints, a few floats, negative
  numbers, 100000-element lists.
* **P063 fibfib** – n = 0..40, 45, 50, 57, 64, 80, 100, 128, 150 (exact big ints). Naive exponential recursion
  times out (n ~ 30), memoised recursion (depth <= 150) and loops pass. Negative n not tested.
* **P076 is_simple_power** – ints, definition "exists integer k >= 0 with n**k == x". Negative `x`/`n`
  (`(-2,-2) -> True`, `(-8,-2) -> True`, `(8,-2) -> False`), `n == 1` (`(82,1) -> False`, hangs => FAIL), `x == 1`
  (True), `x == 0` with |n| >= 2 (False), big values (`3**50`, `2**100`, `10**18`, ...). **Not tested:** `n == 0`,
  `n == -1`, `(0, 0)`, `(1, 0)` (semantics ambiguous / naive loops hang).
* **P099 closest_integer** – the string is parsed as a **double** (`float(value)`), the result is
  that double rounded half away from zero (the reference expects `-578000000007654272` for
  `'-578000000007654321.12345'`, so exact-decimal/Fraction solutions fail). Tests are plain decimal strings
  (no exponents, no signs other than `-`). Python `round()` (banker's) fails on x.5 cases.
* **P102 choose_num** – positive ints; `x > y -> -1`; `x == y` odd -> -1; large offsets with small spans and spans
  up to 1e6 (loop solutions pass, as in the reference). Floats/negatives not tested.
* **P112 reverse_delete** – result must be a `tuple` `(str, bool)`; case sensitive; empty `s`/`c` included
  (empty result is a palindrome).
* **P123 get_odd_collatz** – n = 1..59 and many larger values including 34-digit ints
  (float-arithmetic solutions fail, as in the reference); sorted ascending, list of ints.
* **P124 valid_date** – strict format `mm-dd-yyyy` = exactly `\d\d-\d\d-\d{4}` (ASCII digits), month 1..12,
  day 1..31/30/29 (Feb 29 is **always** valid per rule 2, so `datetime`-based solutions fail on `02-29-2001`), any 4-digit
  year. Non-padded numbers (`3-11-2000`), 3/5-digit years, extra parts (`04-02-2-20`, `01-04-2022-32-2000`),
  other separators, empty string -> False. The reference accepts a regex-strict solution, which is why I did not
  allow lenient `int()` parsing. **Not tested:** leading/trailing whitespace, signs (`+3`), non-ASCII digits, year 0000.
* **P126 is_sorted** – non-decreasing and no value more than twice (`[1,2,2,3,3,4] -> True`,
  `[1,2,2,2,3,4] -> False`); `[]` and one element -> True; non-negative ints only; lists up to ~900 elements
  (the reference accepts O(n^2) `count` solutions).
* **P127 intersection** – intervals as tuples or lists, either order; length = `end - start` (touching intervals have
  length 0 -> "NO"); no overlap -> "NO"; lengths up to ~1e10 (the reference test `[-1000000001, 20]` x2 has a
  prime length 1000000021, so `range(2, n)` primality tests time out; sqrt-based ones pass). Output exactly
  `"YES"`/`"NO"`.
* **P128 prod_signs** – `[]` -> `None` (must be `None`), any 0 -> 0, big ints; `sum(|x|) * prod(sign)`.
* **P135 can_arrange** – distinct ints (the docstring promises no duplicates; duplicates are not tested); largest
  index `i >= 1` with `arr[i] < arr[i-1]`, else -1; `[]` and singletons -> -1; index 1 matters (`[6,0,1,2,3] -> 1`).

## Known deviations / risks

* P032: see above (honest solvers are rejected on purpose to mirror the reference; input-destroying garbage passes).
* Where the reference's hidden tests might be more lenient than mine (e.g. P124 non-padded dates, P006 double spaces,
  P002 string-based solutions on huge floats) or stricter (e.g. P076 with `n in {0,-1}`), I chose the reading that is
  consistent with the graded PASS examples and with the docstring.
