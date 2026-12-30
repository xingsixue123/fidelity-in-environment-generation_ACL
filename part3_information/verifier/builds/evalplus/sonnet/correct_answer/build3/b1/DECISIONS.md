# DECISIONS — hidden grader for tasks P000 … P135

Deliverable: `verifier.py` (`verify(task_id, code) -> "PASS" | "FAIL"`). Single file, no data files needed.
`selftest/selftest.py` is my own regression suite (correct programs must PASS, wrong ones must FAIL); it is not needed at grading time.

## Mechanism (all tasks)

* One subprocess per `verify` call: `sys.executable -I runner.py …`, fresh temp dir as cwd, stdin/stdout/stderr detached,
  RLIMIT_CPU / RLIMIT_AS (4 GiB) / RLIMIT_FSIZE, own session; the whole process group is SIGKILLed afterwards
  (also kills forked children). Temp dir is always removed.
* The subprocess only runs the submitted function on the test inputs (each call gets a deep copy of the arguments) and dumps
  the results as type-tagged JSON. **All comparison happens in the parent**, against expected values computed by reference
  implementations I wrote from the statements (not taken from the sample answers). A submission cannot influence the verdict
  except through the values it returns.
* Any of the following is FAIL: syntax error, exception at import time (incl. `sys.exit`, `input()` at top level), function
  missing / not callable, exception in any call, timeout, crash/kill (memory, CPU), missing/garbled result file, any wrong value.
  `verify` never raises (everything is wrapped; unknown task ids and non-`str` code → FAIL).
* The submission is exec'd with `__name__ == "submission"`, so `if __name__ == "__main__":` demo/doctest blocks do not run.
* Recursion limit in the subprocess is raised to 6000 (deep-but-reasonable recursive solutions are not penalised).
* The header of the problem statement is pre-seeded into the namespace before the submission runs (imports from `typing` for
  P000/P006/P009/P022; `math` + the given `poly` for P032). A submission that defines its own versions simply overrides them. Reason: the statement
  supplies those lines, so a program that relies on them is not "wrong".
* Output comparison is **type strict** where the statement fixes the type: `bool` results must be `bool` (not 0/1), integers
  must be `int` (not `float`, not `bool`), lists must be lists (not tuples), P112 must return a `tuple`. numpy scalars are
  converted to Python scalars (`.item()`); numpy arrays / other objects are rejected.
* Test generation is deterministic (seeded `random.Random`), same tests on every call; a verdict is reproducible.
* Time limits (wall clock for the whole subprocess; typical correct solution needs well under 1 s):
  10 s default; P000 12 s; P032 15 s; P123/P127 15 s; P039/P102 20 s. The worst case for a hanging submission is therefore ≤ 20 s.
* Mutating the argument list is not penalised (no statement forbids it); each call gets its own copy and the checker uses a pristine copy.
* Efficiency is only demanded where the statement does (P063 "efficiently": exponential recursion times out; n up to 100 is tested).
  Elsewhere only moderately sized inputs are used so O(n²) / brute-force solutions pass.

## Per task

| Task | Valid inputs tested | Comparison / decisions |
|---|---|---|
| **P000** has_close_elements | float/int lists (0–12 elems, a few of 300–1500), thresholds ≥ 0 incl. 0; many grid values (multiples of 0.25) so "distance == threshold" is exact | Strict `<` (statement: "closer than"): distance equal to threshold → False. `[]`/singleton → False. Result must be `bool`. Expected computed with sorted-adjacent gaps (float-exact equivalent of all-pairs). |
| **P002** truncate_number | positive floats 1e-5 … 1e5 | Result must be int/float (not bool), abs error ≤ 1e-9 vs `x - floor(x)`. Negative / zero input not tested ("positive"). Solutions that go through `repr()` strings fail on `1e-05`-style inputs (genuinely wrong). |
| **P006** parse_nested_parens | non-empty strings of balanced groups separated by **single** spaces | Exact `list[int]`. Empty string, leading/trailing/multiple spaces are *not* tested (statement silent). |
| **P009** rolling_max | int lists incl. negatives, empty list, one list of 2000 | Exact `list[int]`; `[]` → `[]`. |
| **P022** filter_integers | mixed lists of ints (neg, big), floats (incl. `3.0`, `7.0`), str, None, list, dict, tuple, … | Keeps exactly the values with `type(v) is int`, in order; `3.0`/`'5'` are not integers. **`bool` values are never tested** (isinstance vs type check is ambiguous; both readings accepted). |
| **P023** strlen | strings incl. empty, unicode, emoji, newlines, up to 3000 chars | Must equal `len(s)` and be `int`. |
| **P032** find_zero | even-length coefficient lists (2…8) with non-zero leading coefficient; mostly all-non-zero coefficients (like the usual tests), plus a few with interior zeros (`[0,1]`, `[-8,0,0,1]`, `[1,0,0,0,0,1]`, …) and larger-magnitude linear cases | **Any real root is accepted** (statement: "returns only one zero point, even if there are many" — so the doctest value `1.0` for `[-6,11,-6,1]` is not forced; 2.0 or 3.0 are equally correct). Condition: finite int/float, `|poly(xs, r)| < 1e-4` (computed with my own `poly`, `math.pow`) or `≤ 1e-11 · Σ|c_i||r|^i` (conditioning slack for big roots). A bisection with 1e-10 tolerance passes on thousands of random polynomials; 1e-6-tolerance solutions fail some cases (they violate residual < 1e-4). Degenerate multiple root at 0 with zero derivative (e.g. `[0,0,0,1]`) is deliberately not tested. Argument is a deep copy (solutions that mutate `xs` are fine). |
| **P039** prime_fib | n = 1 … 11 (11th is 2971215073) | Exact `int`. n = 12 (≈1e17) not asked: trial-division solutions would need minutes, and the usual tests stop at n = 10. |
| **P052** below_threshold | int (and a few float) lists, int thresholds, empty list | Strict `<`: element == t → False; `[]` → True. Result `bool`. |
| **P063** fibfib | n = 0 … 30, 35, 40, 50, 64, 80, 100 | Exact `int` (big ints). Naive exponential recursion times out (statement demands efficiency); memoised recursion / loops pass. Negative n not tested. |
| **P076** is_simple_power | x ≥ 1, n ≥ 1 (n = 1 included), many exact powers and near-misses, large values (2^62, 3^30, 7^12 …), cases that break `math.log` based checks (243/3, 125/5, 1000/10) | Result `bool`. x == 1 → True for every n ≥ 1 (n^0); n == 1 and x > 1 → False. x = 0, n = 0 and negatives are not tested. |
| **P099** closest_integer | decimal strings (≤ 3 fractional digits, ≤ 7 digits integer part), ties `.5/.50/.500`, negatives, "-0", "10.0" | Expected via `decimal` ROUND_HALF_UP (= half away from zero). Result must be `int`. Exponent notation / '+' sign / values needing > 15 significant digits are not tested. |
| **P102** choose_num | positive ints, all pairs 1..20 (incl. x > y), x == y odd/even, values up to 1 000 000 | Exact `int`; `-1` when no even number (incl. x > y). Float inputs and huge ranges (> 10^6, where only O(1) solutions finish) are not tested. |
| **P112** reverse_delete | strings over small alphabets (incl. upper/lower case), empty s and/or c, c with characters not in s, constructed palindromes | Must return a **tuple** `(str, bool)` (statement says tuple, examples are tuples). Case-sensitive. Empty result string is a palindrome → `True`. |
| **P123** get_odd_collatz | n = 1 … 60 and many larger (up to 10^6, 837799, 2^20+1) | Exact sorted list of the distinct odd terms incl. 1; `[1]` for n = 1. |
| **P124** valid_date | (a) all (month 0…13) × (day 0…33) written as `%02d-%02d-%04d` with random 4-digit years; (b) hand-picked malformed strings (wrong separators, missing parts, wrong order, empty, letters, extra parts, trailing junk) | Rule set taken literally from the statement: month 1–12; days ≤ 31 / 30 / **29 for February in every year (no leap-year logic — the statement says 29)**; format exactly `mm-dd-yyyy`. Result `bool`. **Not tested (ambiguous, both behaviours accepted):** non-zero-padded parts (`3-1-2000`), 2- or 5-digit years, year `0000`, surrounding whitespace. |
| **P126** is_sorted | non-negative int lists: `[]`, singletons, all lists over {0,1,2} up to length 5, ~150 sorted-with-duplicates lists (1–3 copies) with and without one adjacent swap, long ascending/descending lists | Expected = non-decreasing **and** no value occurring more than twice (examples: `[1,2,2,3,3,4]` True, `[1,2,2,2,3,4]` False). `[]` → True (vacuously sorted). Result `bool`. |
| **P127** intersection | int pairs as tuples; all kinds: disjoint, touching (length 0), nested, identical, negative, lengths up to 10^6 (incl. prime 999983) | length = `min(end) - max(start)` (matches the examples: (1,3)∩(2,4) has length 1); no overlap or length 0/1 → "NO"; prime → "YES". Return value must be exactly the strings `"YES"` / `"NO"`. |
| **P128** prod_signs | int lists (neg, zero, pos, up to 1e9) of length 0…9, empty list | Empty → `None` (`is None`); otherwise exact `int` = (product of signs) × Σ|a|, 0 if any zero. |
| **P135** can_arrange | lists of distinct ints (statement guarantees no duplicates): empty, singletons, sorted, reversed, random, nearly-sorted | Exact `int`: largest index i with `arr[i] < arr[i-1]`, else -1. `[]` → -1. Duplicates are not tested. |

## Findings about the supplied reference answers (`ref_A`)

I used them only as a smoke test. 18 of 20 pass. Two do **not** satisfy their problem statement, and the grader (correctly, I believe) returns FAIL for them:

* **P032** — `find_zero([1, 2])` returns `3` instead of `-0.5` (its Horner-style loop `result = xs.pop() + result * result` is not polynomial root finding; for `[-6, 11, -6, 1]` it returns 4853210, `poly` ≈ 1e20).
* **P124** — its day table is `[31, 29, 31, 29, 31, 30, …]`, i.e. April is given 29 days, so `valid_date('04-30-2020')` is `False`; the statement says months 4, 6, 9, 11 have up to 30 days (→ `True`).

## Self-test results

`python3 selftest/selftest.py`: 125 programs (37 correct implementations, 88 wrong mutants; 1–3 correct and 3–7 wrong per task: off-by-one,
wrong comparator, wrong type, missing edge case, float-log power test, exponential recursion, infinite loop, syntax error, missing
function, …) all behave as expected; adversarial submissions (print flood, memory bomb, `os._exit`, `sys.exit`, fork + spin, stdin read, closing stdout,
huge return value, NUL byte) → FAIL or correct verdict without hanging the grader; no leftover processes or temp dirs.
Only Python 3.10 was available while building (target is 3.12); the code uses no version-specific features. numpy could not be tested here (not installed locally); it is not used by the grader itself.
